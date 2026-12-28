"""Health check: finds what is wrong in FHEM and says it in plain language.

Batteries, devices which went quiet or are unreachable, rules and devices
with errors, unsaved changes, security notices of FHEM and errors in the
FHEM log (grouped, explained). The log is not polled: FHEM hands every log
line of level 0-2 to this device (%logInform) and tells fhempy with one
event at most every 2 seconds. Devices are checked again after changes in
FHEM (global events) and once an hour (whether a device went quiet is a
question of time).
"""

import asyncio
import base64
import binascii
import datetime
import functools
import hashlib
import json
import os
import re
import socket
import time

import aiohttp

from .. import fhem, generic, utils
from ..core import notify
from ..core.replace_device import switch_over
from . import (
    checks,
    envs,
    events,
    history,
    json_backend,
    load,
    plots,
    presence,
    shelly,
    spikes,
    storage,
    sysmon,
    zigbee,
)

CHECK_INTERVAL = 3600
GLOBAL_DELAY = 5
# plots without data: log files are read once a day, not while FHEM starts
PLOT_DELAY = 120
PLOT_INTERVAL = 86400
LOG_TAIL_BYTES = 300000
LOG_TAIL_LINES = 1000
TOOL_FHEMPY = {
    "dashboard",
    "doif_editor",
    "habits",
    "timeline",
    "search",
    "home_organizer",
    "doctor",
    "autodiscovery",
    "remote_access",
    "push",
    "notifications",
    "mcp_server",
    "system_update",
    "update_guard",
    "github_backup",
    "github_restore",
    "wireguard",
    "heating_control",
    "fhem_forum",
    "xiaomi_tokens",
}
LEVELS = ("error", "warning", "info")
# errors listed in the notification
NOTIFY_TITLES = 5
# a log error which didn't come again for this long is over: it stays in the
# list of the page, but not in the notification
NOTIFY_LOG_HOURS = 24
# readings which show that an error of a device or rule is solved
SOLVED_READINGS = ("connection", "error")
HISTORY_SAVE_DELAY = 60
NOTHING_TO_CHANGE = "nothing to change"
# log messages remembered as read
MAX_LOG_READ = 500
# seconds the attributes of switched PRESENCE devices are tried (fhempy
# defines the new device a little later)
PRESENCE_ATTR_WAIT = 90


def decode(token):
    text = str(token or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]*", text):
        raise ValueError("invalid data")
    try:
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
        return json.loads(raw.decode("utf-8"))
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"invalid data: {exc}") from exc


def dumps(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


class doctor(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.ignored = set()
        # marked as read: hidden while the problem lasts, shown again when it
        # is gone and comes back (log entries: when the message comes again)
        self.read = set()
        # log messages marked as read: {log id: time of the last line read},
        # lines up to then aren't counted again (log file read at start)
        self.log_read = {}
        self.log_groups = {}
        self.findings = []
        # error ids of the last notification (None: not sent since start)
        self._notified = None
        # [error ids, revision] of the notification, also after a restart
        self.notified = None
        # devices with errors, their events tell when an error is solved
        self._watched = set()
        self.history = history.new()
        self._history_task = None
        self.checked = None
        self.logfile = ""
        self.editor = ""
        self.version = 0
        self._global_task = None
        # devices of the last check and names changed since (global events)
        self._devices = None
        self._changed = set()
        self._stopping = False
        self._lock = asyncio.Lock()
        self._log_lock = asyncio.Lock()
        # event diet: counts of the last 24 hours (one per hour), the last
        # evaluation and the devices changed by it (old attributes)
        self.event_buckets = []
        self.event_report = None
        self.event_applied = {}
        self._events_lock = asyncio.Lock()
        self._event_task = None
        # PRESENCE devices switched to fhempy: {name: old definition and
        # attributes} (undo) and what went wrong at the last switch
        self.presence_applied = {}
        self.presence_errors = []
        # SYSMON devices switched to system_monitor, the same way
        self.sysmon_applied = {}
        self.sysmon_errors = []
        # Zigbee2MQTT: settings of the running ones, devices naming last_seen,
        # what was changed {bridge: {setting: [old, new]}}, changes in
        # progress {bridge: {"wanted", "old"}} and why the last one failed
        self.zigbee_bridges = {}
        self.zigbee_devices = set()
        self.zigbee_usage = None
        self.zigbee_applied = {}
        self.zigbee_pending = {}
        self.zigbee_errors = {}
        # Shellys found by their MQTT topics {MAC: ...}, changed ones {MAC:
        # {"device", "ip", "old", "new"}} and why a change failed
        self.shellies = {}
        self.shelly_applied = {}
        self.shelly_errors = {}
        self._shelly_lock = asyncio.Lock()
        # cloud devices turned off because they also exist locally {name: old
        # value of the attribute disable}
        self.twin_applied = {}
        self.twin_errors = {}
        self.twin_users = {}
        # BOSEST speakers switched over to bose_soundtouch since fhempy runs,
        # the page shows their steps, and why one failed {name: text}
        self.bosest_switched = []
        self.bosest_errors = {}
        self._bosest_lock = asyncio.Lock()
        # the governor holds the highest clock long (load.ondemand)
        self.ondemand = None
        # load spikes per device: the last measurement, end of the running one
        self.spike_report = None
        self.spikes_until = 0
        self._spike_task = None
        # installation of Cpanel::JSON::XS (json_backend)
        self.json_xs_running = False
        self.json_xs_error = ""
        # all device names of FHEM (also snippets, which aren't checked)
        self._names = set()
        # own Python environments of worker groups without devices (scanned
        # with every full check, sizes take a while)
        self.envs = []
        # plots without data {name: DEF}
        self.empty_plots = {}
        # FileLogs which write nothing any more {name: {DEF, last, written}}
        self.quiet_logs = {}
        self._plot_lock = asyncio.Lock()
        # disks which are almost full
        self.storage = storage.Watch()

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_set_config(
            {
                "check": {"help": "Checks everything again now."},
                "ignore": {
                    "args": ["id"],
                    "text": True,
                    "help": "Hides a finding for good (id from get findings).",
                },
                "unignore_all": {"help": "Shows all hidden findings again."},
                "mark_all_read": {
                    "help": "Marks all errors, warnings and notes as read. They "
                    "come back when the problem is gone and comes again (log "
                    "entries when the message appears again)."
                },
                "unread_all": {"help": "Shows the findings marked as read again."},
                "events_measure": {
                    "help": "Evaluates the events counted so far now (top "
                    "list, readings which repeat the same value)."
                },
                "spikes_measure": {
                    "help": "Measures for 5 minutes which devices cause load "
                    "spikes in FHEM."
                },
                "delete": {
                    "args": ["name"],
                    "help": "Deletes a device or rule which is unused for "
                    "months (see attr unused_days), a device which refers "
                    "to devices that don't exist or a plot or FileLog without data "
                    "(only those listed). Save "
                    "afterwards to keep it deleted.",
                },
                "fix": {
                    "args": ["id"],
                    "text": True,
                    "help": "Runs the fix of a finding: save (unsaved changes), "
                    "motd (hide the security notice), log:... (forget a log "
                    "message until it comes again), events:<device> or "
                    "events:all (event-on-change-reading for the readings "
                    "no rule uses), events_undo:<device> or events_undo:all, "
                    "zigbee:<bridge>/<setting> or zigbee:<bridge>/all (settings "
                    "of Zigbee2MQTT), zigbee_undo:<bridge>, "
                    "messages:<device> or messages:all (no events for readings "
                    "which change with every message), shelly:<MAC> or "
                    "shelly:all (send all values every 5 minutes), shelly_undo, "
                    "twin:<device> (turn off a cloud device which also exists "
                    "locally), twin_undo, "
                    "remove_env:<group> (Python environment of fhempy modules "
                    "without devices).",
                },
            }
        )
        await self.set_get_config(
            {
                "findings": {"args": [], "help": "All findings as JSON."},
                "page": {"args": [], "help": "The page (used by FHEMWEB)."},
                "history": {
                    "args": ["unit"],
                    "options": "hour,day",
                    "help": "Errors and warnings per hour (last 48 hours) or "
                    "per day (last 30 days) as JSON.",
                },
                "history_of": {
                    "args": ["unit", "id"],
                    "help": "Like history, with the count of one log message "
                    "(id log:... from get findings) as k.",
                },
                "events": {
                    "args": [],
                    "help": "Top list of the events of the last 24 hours as JSON.",
                },
                "spikes": {
                    "args": [],
                    "help": "Devices which caused load spikes in FHEM during "
                    "the last measurement as JSON.",
                },
                "history_detail": {
                    "args": ["unit", "key"],
                    "help": "What came in an hour (2026-12-05T10) or on a day "
                    "(2026-12-05) as JSON.",
                },
            }
        )
        await self.set_attr_config(
            {
                "stale_hours": {
                    "default": "12",
                    "format": "int",
                    "help": "A weather or solar forecast which wasn't updated "
                    "for this many hours is shown as outdated (0: off).",
                },
                "dead_days": {
                    "default": "7",
                    "format": "int",
                    "help": "A device which didn't report for this many days "
                    "is shown as quiet.",
                },
                "unused_days": {
                    "default": "90",
                    "format": "int",
                    "help": "A device or rule without any new reading for "
                    "this many days is listed as unused and can be deleted "
                    "from the list (0: off).",
                },
                "read_log": {
                    "default": "1",
                    "options": "0,1",
                    "help": "1: errors of the FHEM log are shown, grouped and "
                    "explained.",
                },
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language, default from attr global language.",
                },
                "event_stats": {
                    "default": "1",
                    "options": "0,1",
                    "help": "1: FHEM counts the events of all devices (top "
                    "list, readings which repeat the same value).",
                },
                "spike_stats": {
                    "default": "1",
                    "options": "0,1",
                    "help": "1: FHEM measures every 6 hours for 5 minutes "
                    "which devices cause load spikes.",
                },
            }
        )
        await self.set_icon("message_attention")
        await utils.run_blocking(functools.partial(self.load))
        names = ["global", self.hash["NAME"]]
        for name in names:
            fhem.register_event_listener(name, self.handle_event)
        await fhem.setEventDevices(self.hash, names)
        await fhem.readingsSingleUpdate(self.hash, "state", "starting", 1)
        self.create_async_task(self.start())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        for name in {"global", self.hash["NAME"]} | self._watched:
            fhem.unregister_event_listener(name, self.handle_event)
        await self.event_stats(0)
        await self.log_hook(False)
        await self.save_history()
        await super().Undefine(hash)

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        name = json.dumps(self.hash["NAME"]).replace("<", generic._JS_ESCAPED_LT)
        return (
            '<div id="fhempyDoctor"></div><script>'
            'jQuery.getScript(FW_root+"/fhempy/doctor.js",'
            f"function(){{fhempyDoctor({name})}})</script>"
        )

    def get_page(self, hash, params):
        return self.page()

    # --- storage ------------------------------------------------------------

    def data_path(self):
        return os.path.join(
            os.getcwd(), ".fhempy", "doctor", f"{self.hash['NAME']}.json"
        )

    def _read_json(self, path):
        try:
            with open(path, encoding="utf-8") as file:
                data = json.load(file)
            return data if isinstance(data, dict) else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            self.logger.exception(f"Failed to read {path}")
            return {}

    def load(self):
        data = self._read_json(self.data_path())
        self.ignored = {str(i) for i in data.get("ignored", [])}
        self.read = {str(i) for i in data.get("read", [])}
        log_read = data.get("log_read")
        self.log_read = (
            {str(k): str(v) for k, v in log_read.items()}
            if isinstance(log_read, dict)
            else {}
        )
        notified = data.get("notified")
        self.notified = (
            notified if isinstance(notified, list) and len(notified) == 2 else None
        )
        self.history = history.clean(self._read_json(self.history_path()))
        applied = data.get("event_applied")
        self.event_applied = applied if isinstance(applied, dict) else {}
        applied = data.get("presence_applied")
        self.presence_applied = applied if isinstance(applied, dict) else {}
        applied = data.get("sysmon_applied")
        self.sysmon_applied = applied if isinstance(applied, dict) else {}
        applied = data.get("zigbee_applied")
        self.zigbee_applied = applied if isinstance(applied, dict) else {}
        applied = data.get("shelly_applied")
        self.shelly_applied = applied if isinstance(applied, dict) else {}
        applied = data.get("twin_applied")
        self.twin_applied = applied if isinstance(applied, dict) else {}
        stored = self._read_json(self.events_path())
        buckets = stored.get("buckets")
        self.event_buckets = buckets if isinstance(buckets, list) else []
        report = stored.get("report")
        self.event_report = report if isinstance(report, dict) else None
        report = stored.get("spikes")
        self.spike_report = report if isinstance(report, dict) else None

    def events_path(self):
        return self.data_path()[: -len(".json")] + "_events.json"

    def history_path(self):
        return self.data_path()[: -len(".json")] + "_history.json"

    def _write(self, text, path=None):
        path = path or self.data_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(tmp, path)

    async def save(self):
        text = json.dumps(
            {
                "ignored": sorted(self.ignored),
                "read": sorted(self.read),
                "log_read": self.log_read,
                "notified": self.notified,
                "event_applied": self.event_applied,
                "presence_applied": self.presence_applied,
                "sysmon_applied": self.sysmon_applied,
                "zigbee_applied": self.zigbee_applied,
                "shelly_applied": self.shelly_applied,
                "twin_applied": self.twin_applied,
            },
            ensure_ascii=False,
        )
        await utils.run_blocking(functools.partial(self._write, text))

    async def save_history(self):
        history.prune(self.history, datetime.datetime.now())
        text = json.dumps(self.history, ensure_ascii=False, separators=(",", ":"))
        await utils.run_blocking(
            functools.partial(self._write, text, self.history_path())
        )

    def history_changed(self):
        """stores the history at most once a minute"""
        self._history_task = self.later(
            self._history_task, HISTORY_SAVE_DELAY, self.save_history
        )

    def later(self, task, delay, func):
        """runs func after delay unless task (the last one) still waits"""
        if task is not None and not task.done():
            return task

        async def run():
            await asyncio.sleep(delay)
            await func()

        return self.create_async_task(run())

    # --- start --------------------------------------------------------------

    async def start(self):
        if str(self._attr_read_log) == "1":
            await self.log_hook(True)
            await self.add_log(await self.log_tail())
        await self.sample_storage()
        await self.check()
        self.create_async_task(self.storage_loop, restart=True)
        self.create_async_task(self.check_loop, restart=True)
        self._event_task = self.create_async_task(self.event_loop, restart=True)
        self.create_async_task(self.plot_loop, restart=True)
        self.create_async_task(self.shelly_loop, restart=True)
        self._spike_task = self.create_async_task(self.spike_loop, restart=True)

    async def sample_storage(self):
        """whether a disk started or stopped being low"""
        try:
            return await utils.run_blocking(functools.partial(self.storage.sample))
        except OSError:
            self.logger.debug("Storage not readable", exc_info=True)
            return False

    async def storage_loop(self):
        while not self._stopping:
            await asyncio.sleep(storage.SAMPLE_INTERVAL)
            if await self.sample_storage():
                await self.check([])

    async def plot_loop(self):
        await asyncio.sleep(PLOT_DELAY)
        while not self._stopping:
            await self.check_plots()
            await asyncio.sleep(PLOT_INTERVAL)

    async def read_log_files(self, names, command, key, evaluate):
        """asks FHEM about the devices names in batches (command), evaluate
        reads the log files in a thread"""
        days = self.unused_days()
        if not days:
            return {}
        found = {}
        for i in range(0, len(names), plots.BATCH):
            cmd = command(names[i : i + plots.BATCH])
            data = self._json(await fhem.sendCommandHash(self.hash, cmd), None)
            if data and data.get(key):
                found.setdefault("cwd", data["cwd"])
                found.setdefault(key, {}).update(data[key])
        if not found:
            return {}
        return await utils.run_blocking_thread(functools.partial(evaluate, found, days))

    async def find_empty_plots(self, names):
        """{name: DEF} of the plots among names without data"""
        return await self.read_log_files(names, plots.command, "plots", plots.empty)

    async def find_quiet_logs(self, names):
        """the FileLogs among names which write nothing any more"""
        return await self.read_log_files(
            names, plots.filelog_command, "logs", plots.quiet_logs
        )

    def names_of_type(self, type_):
        return sorted(
            name
            for name, info in (self._devices or {}).items()
            if info.get("TYPE") == type_
        )

    async def check_plots(self):
        """reads the log files of all plots and FileLogs, the page is updated
        when the result changed"""
        if self._plot_lock.locked():
            return
        async with self._plot_lock:
            quiet = await self.find_quiet_logs(self.names_of_type("FileLog"))
            empty = await self.find_empty_plots(self.names_of_type("SVG"))
            if self._stopping or (quiet, empty) == (self.quiet_logs, self.empty_plots):
                return
            self.quiet_logs = quiet
            self.empty_plots = empty
        await self.check([])

    async def check_loop(self):
        while not self._stopping:
            await asyncio.sleep(CHECK_INTERVAL)
            await self.check()

    async def set_attr_read_log(self, hash):
        if self._stopping or self.checked is None:
            return
        enable = str(self._attr_read_log) == "1"
        await self.log_hook(enable)
        if not enable:
            self.log_groups = {}
        await self.check()

    async def language(self):
        lang = str(getattr(self, "_attr_language", "") or "")
        if not lang:
            cmd = "AttrVal('global', 'language', 'EN')"
            lang = str(await fhem.sendCommandHash(self.hash, cmd))
        return "DE" if lang.upper() == "DE" else "EN"

    # --- log ----------------------------------------------------------------

    async def log_hook(self, enable):
        """FHEM hands every log line to this device (like the event monitor
        of FHEMWEB), lines of level 0-2 are collected and announced with the
        reading log_new at most every 2 seconds"""
        name = fhem.perlString(self.hash["NAME"])
        if not enable:
            await fhem.sendCommandHash(self.hash, f"delete $logInform{{{name}}}; ''")
            return
        cmd = (
            "$logInform{" + name + "} = sub { my ($me, $msg) = @_;"
            " return if ($msg !~ /^\\S+ \\S+ [0-2]: /);"
            " my $h = $defs{$me}; return if (!$h);"
            " my $l = ($h->{'.doctorLog'} //= []); push(@$l, $msg);"
            " splice(@$l, 0, @$l - 500) if (@$l > 500);"
            " return if ($h->{'.doctorTimer'}); $h->{'.doctorTimer'} = 1;"
            " InternalTimer(gettimeofday() + 2, sub { $h->{'.doctorTimer'} = 0;"
            " readingsSingleUpdate($h, 'log_new', scalar(@{$h->{'.doctorLog'}"
            " // []}), 1) }, undef) }; ''"
        )
        await fhem.sendCommandHash(self.hash, cmd)

    async def log_tail(self):
        """level 0-2 lines at the end of the current log file"""
        cmd = (
            "my $f = ResolveDateWildcards(AttrVal('global', 'logfile', ''),"
            " localtime()); my @r;"
            " if ($f ne '' && $f ne '-' && open(my $fh, '<', $f)) {"
            " my $size = -s $f; if ($size > " + str(LOG_TAIL_BYTES) + ") {"
            " seek($fh, $size - " + str(LOG_TAIL_BYTES) + ", 0); <$fh> }"
            " while (my $line = <$fh>) { push(@r, $line)"
            " if ($line =~ /^\\S+ \\S+ [0-2]: /) } close($fh) }"
            " splice(@r, 0, @r - " + str(LOG_TAIL_LINES) + ") if (@r > "
            "" + str(LOG_TAIL_LINES) + "); to_json(\\@r)"
        )
        return self._json(await fhem.sendCommandHash(self.hash, cmd), [])

    async def log_new(self):
        name = fhem.perlString(self.hash["NAME"])
        cmd = (
            f"my $h = $defs{{{name}}}; my $l = $h->{{'.doctorLog'}} // [];"
            f" $h->{{'.doctorLog'}} = []; to_json($l)"
        )
        return self._json(await fhem.sendCommandHash(self.hash, cmd), [])

    async def add_log(self, lines):
        """Groups the log lines in a thread: the regular expressions took
        almost a second for the log tail on a Raspberry Pi."""
        if not lines:
            return
        async with self._log_lock:
            groups = self.log_groups
            before = set(groups)
            copy = {key: dict(group) for key, group in groups.items()}
            result, entries = await utils.run_blocking(
                functools.partial(
                    checks.group_log_lines, lines, copy, dict(self.log_read)
                )
            )
            if history.add_log(self.history, entries):
                self.history_changed()
            if self.log_groups is groups:
                # not reset meanwhile (attribute read_log 0); entries removed
                # meanwhile (fix log:...) stay removed
                self.log_groups = {
                    key: group
                    for key, group in result.items()
                    if key in groups or key not in before
                }

    # --- events -------------------------------------------------------------

    async def handle_own_event(self, reading):
        if reading == "log_new":
            await self.add_log(await self.log_new())
            await self.publish()
        elif reading == "spikes_measured":
            await self.spikes_measured()

    async def handle_event(self, device, reading, value):
        if device == self.hash["NAME"]:
            await self.handle_own_event(reading)
            return
        if device != "global":
            if reading in ("zigbee_settings", "zigbee_settings_error"):
                await self.zigbee_event(reading, value)
                return
            if reading in SOLVED_READINGS:
                self.schedule_check([device])
            return
        words = str(value).split(" ")
        if words[0] in ("DEFINED", "DELETED", "RENAMED", "MODIFIED", "ATTR"):
            if len(words) < 2 or words[1].endswith("_doif_editor_check"):
                return
            # RENAMED old new
            names = words[1:3] if words[0] == "RENAMED" else words[1:2]
            self.schedule_check(names)
        elif words[0] in ("SAVE", "UNDEFINED"):
            self.schedule_check()

    def schedule_check(self, names=()):
        """check after GLOBAL_DELAY, reading only the devices of names again
        (all devices: ~0.3s for FHEM on a Raspberry Pi 2, after every
        modified DOIF)"""
        self._changed.update(names)
        self._global_task = self.later(
            self._global_task, GLOBAL_DELAY, self.check_changed
        )

    async def check_changed(self):
        changed, self._changed = self._changed, set()
        await self.check(changed)

    # --- event diet ---------------------------------------------------------

    async def event_stats(self, seconds):
        """FHEM counts the events of all devices for seconds (0: stop).
        False if the FHEM modules are too old."""
        name = fhem.perlString(self.hash["NAME"])
        cmd = (
            "defined(&fhempy_setEventStats) ? "
            f"(fhempy_setEventStats({name}, {int(seconds)}) // 'ok') : 'old'"
        )
        result = await fhem.sendCommandHash(self.hash, cmd)
        return str(result) == "ok"

    def event_stats_on(self):
        return str(getattr(self, "_attr_event_stats", "1")) == "1"

    async def event_loop(self):
        """counts are collected every hour, the first look after FIRST_DELAY"""
        if not self.event_stats_on():
            await self.event_stats(0)
            return
        if not await self.event_stats(events.STATS_ALIVE):
            self.logger.info("FHEM modules too old for the event top list")
            return
        await asyncio.sleep(events.FIRST_DELAY)
        await self.evaluate_events(reset=False)
        await asyncio.sleep(events.COLLECT_INTERVAL - events.FIRST_DELAY)
        while not self._stopping:
            await self.evaluate_events(reset=True)
            await asyncio.sleep(events.COLLECT_INTERVAL)

    async def set_attr_event_stats(self, hash):
        if self._stopping or self.checked is None:
            return
        if self._event_task is not None:
            self._event_task.cancel()
        self._event_task = self.create_async_task(self.event_loop, restart=True)

    async def read_event_counts(self, reset):
        name = fhem.perlString(self.hash["NAME"])
        cmd = (
            "defined(&fhempy_eventStats) ? "
            f"to_json(fhempy_eventStats({name}, {1 if reset else 0}) // {{}}) : '{{}}'"
        )
        return self._json(await fhem.sendCommandHash(self.hash, cmd), {})

    async def fetch_event_users(self, names):
        if not names:
            return {"devices": {}, "users": {}}
        cmd = (
            "defined(&fhempy_eventUsers) ? to_json(fhempy_eventUsers("
            + fhem.perlString(",".join(names))
            + ")) : '{}'"
        )
        data = self._json(await fhem.sendCommandHash(self.hash, cmd), {})
        return {
            "devices": data.get("devices") or {},
            "users": data.get("users") or {},
        }

    async def evaluate_events(self, reset):
        """the counts of the last 24 hours -> top list and readings which can
        leave out repeated events, checked against the rules"""
        async with self._events_lock:
            if self.event_stats_on():
                # renewed every hour, FHEM stops by itself without fhempy
                await self.event_stats(events.STATS_ALIVE)
            counts = await self.read_event_counts(reset)
            now = datetime.datetime.now()
            if reset:
                events.add_bucket(self.event_buckets, counts, now)
                total = events.aggregate(self.event_buckets)
            else:
                total = events.aggregate(self.event_buckets, counts)
            infos = dict(self._devices or {})
            self.mark_tools(infos)
            found = events.candidates(total, infos)[: events.MAX_DEVICES]
            top = events.top_readings(total)
            noisy = events.message_candidates(total, infos)[: events.MAX_DEVICES]
            names = sorted({c["name"] for c in found + noisy} | {row[0] for row in top})
            data = await self.fetch_event_users(names)
            checked = {}
            for name in names:
                device = data["devices"].get(name)
                if device is None:
                    continue
                readings = sorted(device.get("readings") or {})
                checked[name] = events.check_device(device, readings, data["users"])
            factor = 3600.0 / total["seconds"] if total["seconds"] else 0
            rows = []
            for name, reading, count, repeated in top:
                status, used = events.reading_status(
                    name, reading, count, repeated, factor, checked, self.event_applied
                )
                rows.append(
                    {
                        "device": name,
                        "label": (infos.get(name) or {}).get("alias") or name,
                        "reading": reading,
                        "events": count,
                        "repeated": repeated,
                        "status": status,
                        "used_by": used,
                    }
                )
            self.event_report = {
                "measured": now.isoformat(timespec="seconds"),
                "seconds": total["seconds"],
                "total": sum(
                    c[0] for r in total["devices"].values() for c in r.values()
                ),
                "total_per_hour": events.total_per_hour(total),
                "devices": events.checked_devices(found, checked),
                "messages": events.message_plans(noisy, data),
                "bursts": load.bursts(total, infos),
                "top": rows,
            }
            await self.save_events()
        await self.check()

    async def save_events(self):
        text = json.dumps(
            {
                "buckets": self.event_buckets,
                "report": self.event_report,
                "spikes": self.spike_report,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        await utils.run_blocking(
            functools.partial(self._write, text, self.events_path())
        )

    async def set_attr_quietly(self, name, attr, value):
        if value:
            cmd = f"CommandAttr(undef, {fhem.perlString(f'{name} {attr} {value}')})"
        else:
            cmd = f"CommandDeleteAttr(undef, {fhem.perlString(f'{name} {attr}')})"
        return str(await fhem.sendCommandHash(self.hash, cmd) or "").strip()

    async def apply_events(self, names):
        """event-on-change-reading for the readings no rule uses, checked
        right before against FHEM; the old attributes are kept for undo"""
        report = self.event_report or {}
        wanted = {d["name"]: d for d in report.get("devices", [])}
        names = [n for n in names if n in wanted and n not in self.event_applied]
        if not names:
            return NOTHING_TO_CHANGE
        data = await self.fetch_event_users(names)
        errors = []
        for name in names:
            device = data["devices"].get(name)
            if device is None:
                continue
            result = events.check_device(
                device, list(wanted[name]["readings"]), data["users"]
            )
            eocr, eour = device.get("eocr", ""), device.get("eour", "")
            plan = events.plan_attrs(eocr, eour, result["safe"])
            if plan is None:
                continue
            new_eocr, new_eour = plan
            error = await self.set_attr_quietly(
                name, "event-on-change-reading", new_eocr
            )
            if not error and new_eour != eour:
                error = await self.set_attr_quietly(
                    name, "event-on-update-reading", new_eour
                )
            if error:
                errors.append(f"{name}: {error}")
                await self.set_attr_quietly(name, "event-on-change-reading", eocr)
                continue
            self.event_applied[name] = {
                "eocr": eocr,
                "eour": eour,
                "readings": result["safe"],
                "time": events.now_text(),
            }
            self.logger.info(
                f"{name}: event-on-change-reading for {', '.join(result['safe'])}"
            )
        await self.save()
        await self.check(names)
        return "\n".join(errors)

    def message_devices(self):
        """devices whose readings change with every message, without those
        which Zigbee2MQTT doesn't send any more (soon)"""
        covered = zigbee.covered_readings(
            self.zigbee_bridges, self.zigbee_usage, self.ignored | self.read
        )
        return events.message_devices(self.event_report, self.event_applied, covered)

    async def apply_messages(self, target):
        """no events for readings which change with every message, checked
        right before against FHEM; undo is the one of the event diet"""
        names = [d["name"] for d in self.message_devices()]
        if target != "all":
            names = [n for n in names if n == target]
        if not names:
            return NOTHING_TO_CHANGE
        data = await self.fetch_event_users(names)
        errors = []
        for name in names:
            device = data["devices"].get(name)
            plan = device and events.plan_messages(device, data["users"])
            if not plan:
                continue
            error = await self.set_attr_quietly(
                name, "event-on-change-reading", plan["eocr"]
            )
            if error:
                errors.append(f"{name}: {error}")
                continue
            self.event_applied[name] = {
                "eocr": device.get("eocr", ""),
                "eour": device.get("eour", ""),
                "readings": plan["readings"],
                "time": events.now_text(),
            }
            self.logger.info(f"{name}: no events for {', '.join(plan['readings'])}")
        await self.save()
        await self.check(names)
        return "\n".join(errors)

    async def undo_events(self, names):
        errors = []
        for name in names:
            old = self.event_applied.pop(name, None)
            if old is None:
                continue
            for attr, key in (
                ("event-on-change-reading", "eocr"),
                ("event-on-update-reading", "eour"),
            ):
                error = await self.set_attr_quietly(name, attr, old.get(key, ""))
                if error:
                    errors.append(f"{name}: {error}")
        await self.save()
        await self.check(names)
        return "\n".join(errors)

    # --- Shelly: period of all values -----------------------------------------

    async def shelly_loop(self):
        await asyncio.sleep(shelly.DELAY)
        while not self._stopping:
            await self.check_shellies()
            await asyncio.sleep(shelly.INTERVAL)

    async def check_shellies(self):
        """asks the Shellys FHEM knows how often they send everything"""
        async with self._shelly_lock:
            answer = await fhem.sendCommandHash(self.hash, shelly.QUERY)
            entries = shelly.addresses(self._json(answer, {}))
            found = {}
            if entries:
                async with aiohttp.ClientSession() as session:
                    found = await shelly.scan(session, entries)
                await self.shelly_users(found)
            if self._stopping or found == self.shellies:
                return
            self.shellies = found
            # changed by hand since
            for mac, old in list(self.shelly_applied.items()):
                if mac in found and found[mac]["period"] != old["new"]:
                    del self.shelly_applied[mac]
        await self.check([])

    async def shelly_users(self, found):
        """what uses the measured values of the Shellys: rules reacting on
        them and fhempy devices naming the Shelly (appliance_monitor ...)"""
        names = sorted({n for s in found.values() for n in s["devices"]})
        data = await self.fetch_event_users(names)
        for entry in found.values():
            used = set()
            for name in entry["devices"]:
                device = data["devices"].get(name)
                if device is None:
                    continue
                measured = [
                    r for r in device.get("readings") or {} if shelly.MEASURED.search(r)
                ]
                checked = events.check_device(device, measured, data["users"])
                for users in checked["risky"].values():
                    used.update(users)
                used.update(
                    u["NAME"]
                    for u in data["users"].values()
                    if u.get("TYPE") == "fhempy"
                    and checks.uses(str(u.get("DEF") or ""), name)
                )
            entry["used"] = sorted(used)

    async def change_shelly(self, session, mac, ip, period, lang):
        """error or ''"""
        try:
            if not await shelly.change(session, ip, mac, period):
                return shelly.text(lang, "ignored")
        except TimeoutError:
            return shelly.text(lang, "gone", ip=ip)
        except shelly.ShellyError as exc:
            self.logger.info(f"Shelly {ip} not changed: {exc}")
            return shelly.text(lang, "gone", ip=ip)
        return ""

    async def apply_shelly(self, target):
        lang = await self.language()
        macs = shelly.suggested(self.shellies, self.shelly_applied)
        if target == "all":
            macs = shelly.safe(self.shellies, self.shelly_applied)
        elif target in macs:
            macs = [target]
        else:
            return NOTHING_TO_CHANGE
        async with self._shelly_lock, aiohttp.ClientSession() as session:
            for mac in macs:
                entry = self.shellies[mac]
                error = await self.change_shelly(
                    session, mac, entry["ip"], shelly.PERIOD, lang
                )
                if error:
                    self.shelly_errors[mac] = error
                    continue
                self.shelly_errors.pop(mac, None)
                self.shelly_applied[mac] = {
                    "device": entry["devices"][0],
                    "ip": entry["ip"],
                    "old": entry["period"],
                    "new": shelly.PERIOD,
                }
                entry["period"] = shelly.PERIOD
        await self.save()
        await self.check([])
        return ""

    async def undo_shelly(self):
        lang = await self.language()
        async with self._shelly_lock, aiohttp.ClientSession() as session:
            for mac, old in list(self.shelly_applied.items()):
                # the address may have changed since
                ip = (self.shellies.get(mac) or old)["ip"]
                error = await self.change_shelly(session, mac, ip, old["old"], lang)
                if error:
                    self.shelly_errors[mac] = error
                    continue
                self.shelly_errors.pop(mac, None)
                del self.shelly_applied[mac]
                if mac in self.shellies:
                    self.shellies[mac]["period"] = old["old"]
        await self.save()
        await self.check([])
        return ""

    # --- the same Tuya device twice -------------------------------------------

    async def twin_usage(self, found):
        """{name: what uses it} of the devices which could be turned off, {}
        if FHEM didn't answer: then nothing is offered"""
        names = [t["name"] for t in found]
        if not names:
            return {}
        answer = await fhem.sendCommandHash(self.hash, load.usage_command(names))
        named = self._json(answer, None)
        if not isinstance(named, dict):
            return {}
        data = await self.fetch_event_users(names)
        return {
            n: load.twin_usage(n, named, data) for n in names if n in data["devices"]
        }

    async def twin_findings(self, infos, lang, full):
        # turned on again or deleted by hand since
        for name in list(self.twin_applied):
            if str((infos.get(name) or {}).get("disable", "0")) != "1":
                del self.twin_applied[name]
        found = load.twins(infos)
        # FHEM looks through all definitions and attributes: not after every
        # change, the button asks again anyway
        if full or {t["name"] for t in found} - set(self.twin_users):
            self.twin_users = await self.twin_usage(found)
        return load.twin_findings(
            found,
            self.twin_users,
            self.twin_applied,
            lang,
            infos,
            self.twin_errors,
        )

    async def apply_twin(self, name):
        """turns the cloud device off, only if nothing uses it right now and
        the other one still works"""
        await self.check()
        found = [t for t in load.twins(self._devices or {}) if t["name"] == name]
        usage = await self.twin_usage(found)
        if name not in usage or usage[name]["used"]:
            return NOTHING_TO_CHANGE
        error = await self.set_attr_quietly(name, "disable", "1")
        if error:
            self.twin_errors[name] = error
        else:
            self.twin_errors.pop(name, None)
            # was off or not set, the same for FHEM
            self.twin_applied[name] = ""
            self.logger.info(f"{name}: turned off, same device as {found[0]['keep']}")
        await self.save()
        await self.check([name])
        return ""

    async def undo_twins(self):
        names = list(self.twin_applied)
        for name in names:
            error = await self.set_attr_quietly(
                name, "disable", self.twin_applied[name]
            )
            if error:
                self.twin_errors[name] = error
            else:
                self.twin_errors.pop(name, None)
                del self.twin_applied[name]
        await self.save()
        await self.check(names)
        return ""

    # --- BOSEST -> bose_soundtouch --------------------------------------------

    async def switch_bosest(self, name):
        """the same switch over as in autodiscovery. bose_soundtouch does the
        rest and the page shows its steps"""
        async with self._bosest_lock:
            await self.check()
            infos = self._devices or {}
            if name not in load.bosest_speakers(infos):
                return NOTHING_TO_CHANGE
            device_id = str(infos[name]["DEVICEID"])
            error = await switch_over(
                self.hash,
                name,
                "BOSEST",
                device_id,
                f"fhempy {load.BOSE} {device_id}",
                self.logger,
            )
            if error:
                self.bosest_errors[name] = error
            else:
                self.bosest_errors.pop(name, None)
                self.bosest_switched.append(name)
                # the steps are shown although an earlier result was hidden
                self.ignored.discard(load.BOSEST_DONE)
                self.read.discard(load.BOSEST_DONE)
                await self.save()
            # the last switch over deletes the main device as well
            await self.check()
        return ""

    # --- PRESENCE -> bt_presence / arp_presence -------------------------------

    async def read_presence(self, name):
        """the PRESENCE device right now: definition, internals, attributes"""
        cmd = (
            f"my $h = $defs{{{fhem.perlString(name)}}};"
            " return to_json({}) if (!$h);"
            " to_json({TYPE => $h->{TYPE}, DEF => ($h->{DEF} // ''),"
            " (map { $_ => ($h->{$_} // '') }"
            " qw(MODE ADDRESS INTERVAL_NORMAL INTERVAL_PRESENT)),"
            f" attrs => ($attr{{{fhem.perlString(name)}}} // {{}})}})"
        )
        return self._json(await fhem.sendCommandHash(self.hash, cmd), {})

    async def presence_target(self, device, lang):
        """address for the fhempy module or (None, reason)"""
        address = device["address"]
        if device["module"] != "arp_presence":
            return address, None
        ip = address
        if not presence.is_ip(ip):
            try:
                infos = await asyncio.get_running_loop().getaddrinfo(
                    address, None, family=socket.AF_INET
                )
                ip = infos[0][4][0]
            except (OSError, IndexError):
                return None, presence.text(lang, "no_ip", h=address)
        # arp_presence reads the neighbour table of the fhempy host: only
        # addresses of its own networks are in there
        try:
            proc = await asyncio.create_subprocess_exec(
                "ip",
                "-4",
                "route",
                "get",
                ip,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            output, _ = await asyncio.wait_for(proc.communicate(), 10)
            route = output.decode(errors="replace")
        except (OSError, asyncio.TimeoutError):
            # no ip command: try it, the old device comes back with undo
            route = None
        if route is not None and not presence.route_is_local(route):
            return None, presence.text(lang, "not_local", ip=ip)
        return ip, None

    async def switch_presence(self, names):
        """one click: every PRESENCE device is deleted and defined again under
        the same name as fhempy bt_presence/arp_presence with its attributes"""
        lang = await self.language()
        errors, switched = [], []
        for name in names:
            device = await self.switch_one_presence(name, lang, errors)
            if device is not None:
                switched.append(device)
        self.presence_errors = errors
        await self.save()
        if switched:
            # the module's own attributes exist once fhempy defined the device
            self.create_async_task(self.presence_module_attrs(switched, lang))
        await self.check()
        return ""

    async def switch_one_presence(self, name, lang, errors):
        """switched device or None (reason added to errors)"""
        data = await self.read_presence(name)
        info = {
            "TYPE": data.get("TYPE"),
            "disable": (data.get("attrs") or {}).get("disable", "0"),
            "presence": data,
        }
        found = presence.candidates({name: info})
        if not found:
            reason = presence.text(lang, "changed")
            errors.append(presence.text(lang, "failed", d=name, e=reason))
            return None
        device = dict(found[0], attrs=data.get("attrs") or {})
        target, reason = await self.presence_target(device, lang)
        if target is None:
            errors.append(presence.text(lang, "failed", d=name, e=reason))
            return None
        error = await self.redefine(
            name, f"fhempy {device['module']} {target}", device["attrs"]
        )
        if error:
            errors.append(presence.text(lang, "failed", d=name, e=error))
            return None
        for attr, value in presence.copied_attrs(device):
            error = await self.set_attr_quietly(name, attr, value)
            if error:
                text = presence.text(lang, "attr_failed", a=attr, e=error)
                errors.append(f"{name}: {text}")
        self.presence_applied[name] = {
            "module": device["module"],
            "address": target,
            "def": data.get("DEF", ""),
            "attrs": device["attrs"],
            "time": events.now_text(),
        }
        self.logger.info(f"{name}: PRESENCE switched to {device['module']} {target}")
        return device

    async def redefine(self, name, definition, attrs):
        """delete + define under the same name, the old one back on errors"""
        quoted = fhem.perlString(name)
        restore = "".join(
            f" CommandAttr(undef, {fhem.perlString(f'{name} {a} {v}')});"
            for a, v in sorted(attrs.items(), key=lambda x: x[0] != "userattr")
        )
        # structure (and others) drop a deleted member from their DEF: their
        # DEF is put back after the new device exists
        cmd = (
            f"my $d = {quoted}; my $h = $defs{{$d}}; return 'gone' if (!$h);"
            " my $old = $h->{TYPE} . ' ' . ($h->{DEF} // '');"
            " my %before = map { $_ => $defs{$_}{DEF} } grep { $_ ne $d"
            " && defined($defs{$_}{DEF}) && $defs{$_}{DEF} =~ /\\b\\Q$d\\E\\b/ }"
            " keys %defs;"
            " my $e = CommandDelete(undef, $d); return $e if ($e);"
            f" $e = CommandDefine(undef, {fhem.perlString(f'{name} {definition}')});"
            f" if ($e) {{ CommandDefine(undef, $d . ' ' . $old);{restore} }}"
            " foreach my $o (sort keys %before) { next if (!$defs{$o}"
            " || ($defs{$o}{DEF} // '') eq $before{$o});"
            ' CommandModify(undef, "$o $before{$o}") }'
            " return $e // ''"
        )
        return str(await fhem.sendCommandHash(self.hash, cmd) or "").strip()

    async def presence_module_attrs(self, devices, lang):
        pending = {
            d["name"]: presence.module_attrs(d)
            + ([("disable", "1")] if d["disabled"] else [])
            for d in devices
        }
        await self.module_attrs_later(
            pending,
            self.presence_errors,
            presence.text(lang, "attr_failed", a="{a}", e="{e}"),
        )

    async def module_attrs_later(self, pending, errors, template):
        """attributes of a new fhempy device exist once fhempy defined it:
        tried again every second up to PRESENCE_ATTR_WAIT, what's still
        refused goes to errors (template with {a} and {e})"""
        deadline = time.monotonic() + PRESENCE_ATTR_WAIT
        last = {}
        while pending:
            for name in list(pending):
                left = await self.try_attrs(name, pending[name], last)
                if left:
                    pending[name] = left
                else:
                    del pending[name]
            if not pending or time.monotonic() > deadline:
                break
            await asyncio.sleep(1)
        for name, left in pending.items():
            for attr, _ in left:
                errors.append(
                    f"{name}: "
                    + template.replace("{a}", attr).replace(
                        "{e}", str(last[f"{name} {attr}"])
                    )
                )
        await self.check()

    async def try_attrs(self, name, attrs, last):
        """attributes FHEM refused (yet), their errors in last"""
        left = []
        for attr, value in attrs:
            error = await self.set_attr_quietly(name, attr, value)
            if error:
                left.append((attr, value))
                last[f"{name} {attr}"] = error
        return left

    async def undo_presence(self, names):
        errors = []
        for name in names:
            old = self.presence_applied.get(name)
            if old is None:
                continue
            error = await self.redefine(name, f"PRESENCE {old.get('def', '')}", {})
            if error:
                errors.append(f"{name}: {error}")
                continue
            del self.presence_applied[name]
            for attr, value in sorted(
                (old.get("attrs") or {}).items(), key=lambda x: x[0] != "userattr"
            ):
                error = await self.set_attr_quietly(name, attr, value)
                if error:
                    errors.append(f"{name} {attr}: {error}")
        self.presence_errors = []
        await self.save()
        await self.check()
        return "\n".join(errors)

    # --- SYSMON -> system_monitor ---------------------------------------------

    async def read_sysmon(self, name):
        """the SYSMON device right now: definition, internals, attributes"""
        cmd = (
            f"my $h = $defs{{{fhem.perlString(name)}}};"
            " return to_json({}) if (!$h);"
            " to_json({TYPE => $h->{TYPE}, DEF => ($h->{DEF} // ''),"
            " (map { $_ => ($h->{$_} // '') }"
            " qw(MODE INTERVAL_BASE INTERVAL_MULTIPLIERS)),"
            f" (map {{ $_ => ReadingsVal({fhem.perlString(name)}, $_, '') }}"
            " qw(eth0 wlan0)),"
            f" attrs => ($attr{{{fhem.perlString(name)}}} // {{}})}})"
        )
        return self._json(await fhem.sendCommandHash(self.hash, cmd), {})

    async def switch_sysmon(self, names):
        """one click: SYSMON is deleted and defined again under the same name
        as fhempy system_monitor with its attributes"""
        lang = await self.language()
        errors, switched = [], []
        for name in names:
            device = await self.switch_one_sysmon(name, lang, errors)
            if device is not None:
                switched.append(device)
        self.sysmon_errors = errors
        await self.save()
        if switched:
            pending = {d["name"]: sysmon.module_attrs(d) for d in switched}
            self.create_async_task(
                self.module_attrs_later(
                    pending,
                    self.sysmon_errors,
                    sysmon.text(lang, "attr_failed", a="{a}", e="{e}"),
                )
            )
        await self.check()
        return ""

    async def switch_one_sysmon(self, name, lang, errors):
        """switched device or None (reason added to errors)"""
        data = await self.read_sysmon(name)
        attrs = data.get("attrs") or {}
        info = {
            "TYPE": data.get("TYPE"),
            "disable": attrs.get("disable", "0"),
            "sysmon": dict(data, attrs=attrs),
        }
        found = sysmon.candidates({name: info})
        if not found:
            reason = sysmon.text(lang, "changed")
            errors.append(sysmon.text(lang, "failed", d=name, e=reason))
            return None
        device = found[0]
        error = await self.redefine(name, f"fhempy {sysmon.MODULE}", attrs)
        if error:
            errors.append(sysmon.text(lang, "failed", d=name, e=error))
            return None
        for attr, value in sysmon.copied_attrs(device):
            error = await self.set_attr_quietly(name, attr, value)
            if error:
                text = sysmon.text(lang, "attr_failed", a=attr, e=error)
                errors.append(f"{name}: {text}")
        self.sysmon_applied[name] = {
            "def": data.get("DEF", ""),
            "attrs": attrs,
            "time": events.now_text(),
        }
        self.logger.info(f"{name}: SYSMON switched to {sysmon.MODULE}")
        return device

    async def undo_sysmon(self, names):
        errors = []
        for name in names:
            old = self.sysmon_applied.get(name)
            if old is None:
                continue
            error = await self.redefine(name, f"SYSMON {old.get('def', '')}", {})
            if error:
                errors.append(f"{name}: {error}")
                continue
            del self.sysmon_applied[name]
            for attr, value in sorted(
                (old.get("attrs") or {}).items(), key=lambda x: x[0] != "userattr"
            ):
                error = await self.set_attr_quietly(name, attr, value)
                if error:
                    errors.append(f"{name} {attr}: {error}")
        self.sysmon_errors = []
        await self.save()
        await self.check()
        return "\n".join(errors)

    async def get_events(self, hash, params):
        lang = await self.language()
        report = self.event_report or {}
        rows = [
            (
                dict(r, status="applied")
                if r["device"] in self.event_applied
                and r["reading"] in self.event_applied[r["device"]].get("readings", [])
                else r
            )
            for r in report.get("top", [])
        ]
        return dumps(
            {
                "lang": lang,
                "on": self.event_stats_on(),
                "measured": report.get("measured", ""),
                "seconds": report.get("seconds", 0),
                "total": report.get("total", 0),
                "top": rows,
            }
        )

    async def set_events_measure(self, hash, params):
        await self.evaluate_events(reset=False)
        return ""

    # --- load spikes per device ------------------------------------------------

    async def spike_loop(self):
        await asyncio.sleep(spikes.DELAY)
        while not self._stopping and str(self._attr_spike_stats) == "1":
            await self.measure_spikes()
            await asyncio.sleep(spikes.INTERVAL)

    def set_attr_spike_stats(self, hash):
        if self._stopping or self.checked is None:
            return
        if self._spike_task is not None:
            self._spike_task.cancel()
        self._spike_task = self.create_async_task(self.spike_loop, restart=True)

    async def measure_spikes(self):
        """FHEM measures and sets the reading spikes_measured at the end"""
        name = fhem.perlString(self.hash["NAME"])
        cmd = (
            "defined(&fhempy_measureSpikes) ? "
            f"(fhempy_measureSpikes({name}, {spikes.MEASURE}) // 'ok') : 'old'"
        )
        result = str(await fhem.sendCommandHash(self.hash, cmd))
        if result == "ok":
            self.spikes_until = time.time() + spikes.MEASURE
        elif result != "running":
            self.logger.info(f"Load spikes can't be measured: {result}")
            return f"Load spikes can't be measured: {result}"
        # the page shows that it is running
        await self.publish()
        return ""

    async def spikes_measured(self):
        cmd = (
            "defined(&fhempy_spikeResult) ? to_json(fhempy_spikeResult() // {}) : '{}'"
        )
        result = self._json(await fhem.sendCommandHash(self.hash, cmd), {})
        now = datetime.datetime.now().isoformat(timespec="seconds")
        self.spikes_until = 0
        report = spikes.report(result, now)
        if report is None:
            return
        self.spike_report = report
        await self.save_events()
        await self.check([])

    async def set_spikes_measure(self, hash, params):
        return await self.measure_spikes()

    async def get_spikes(self, hash, params):
        lang = await self.language()
        last = self.spike_report or {}
        rows = spikes.rows(
            last, spikes.covered(self.findings), self._devices or {}, lang
        )
        return dumps(
            {
                "lang": lang,
                "on": str(self._attr_spike_stats) == "1",
                # seconds until the running measurement ends
                "running": max(0, round(self.spikes_until - time.time())),
                "measured": last.get("measured", ""),
                "seconds": last.get("seconds", 0),
                "cpu": last.get("cpu", 0),
                "spikes": last.get("spikes", 0),
                "web": last.get("web", 0),
                "top": rows,
            }
        )

    # --- settings of Zigbee2MQTT ----------------------------------------------

    async def zigbee_findings(self, data, infos, lang):
        found = zigbee.bridges(data)
        self.zigbee_bridges = found
        self.zigbee_devices = set(data.get("zigbee") or {})
        self.zigbee_usage = None
        if zigbee.needs_usage(found):
            answer = await fhem.sendCommandHash(self.hash, zigbee.usage_command())
            self.zigbee_usage = self._json(answer, None)
        changed = zigbee.forget_changed(found, self.zigbee_applied)
        finished = [
            bridge
            for bridge, pending in self.zigbee_pending.items()
            if bridge in found
            and pending["wanted"].items() <= found[bridge]["settings"].items()
        ]
        for bridge in finished:
            pending = self.zigbee_pending.pop(bridge)
            if not pending["undo"]:
                applied = self.zigbee_applied.setdefault(bridge, {})
                for name, value in pending["wanted"].items():
                    applied[name] = [pending["old"][name], value]
                changed = True
            self.logger.info(f"Zigbee2MQTT {bridge}: changed {pending['wanted']}")
        if changed:
            await self.save()
        return zigbee.findings(
            found,
            self.zigbee_usage,
            self.zigbee_applied,
            lang,
            hidden=self.ignored | self.read,
            running=self.zigbee_pending,
            errors=self.zigbee_errors,
        ) + zigbee.key_findings(await self.zigbee_default_key(infos), lang)

    async def zigbee_default_key(self, infos):
        """zigbee2mqtt device whose configuration has the public key or None"""
        for name, info in infos.items():
            if info.get("FHEMPYTYPE") == "zigbee2mqtt":
                path = os.path.join(os.getcwd(), *zigbee.CONFIG_FILE)
                if await utils.run_blocking(
                    functools.partial(zigbee.read_default_key, path)
                ):
                    return name
                return None
        return None

    async def zigbee_event(self, reading, value):
        """the autodiscovery device tells about new settings or an error"""
        if reading == "zigbee_settings_error":
            if value in ("", "-") or not self.zigbee_pending:
                return
            for bridge in sorted(self.zigbee_pending):
                self.zigbee_failed(bridge, str(value))
        await self.check([])

    def zigbee_failed(self, bridge, error):
        if self.zigbee_pending.pop(bridge, None) is not None:
            self.zigbee_errors[bridge] = error
            self.logger.warning(f"Zigbee2MQTT {bridge}: settings not changed: {error}")

    async def change_zigbee(self, target):
        """target: <bridge>/<setting> or <bridge>/all"""
        bridge, _, setting = target.rpartition("/")
        info = self.zigbee_bridges.get(bridge)
        if info is None:
            return zigbee.text(await self.language(), "gone")
        wanted = zigbee.suggestions(info, self.zigbee_usage)
        if setting == "all":
            hidden = self.ignored | self.read
            wanted = {
                name: value
                for name, value in wanted.items()
                if zigbee.setting_id(bridge, name) not in hidden
            }
        else:
            wanted = {n: v for n, v in wanted.items() if n == setting}
        await self.start_zigbee_change(bridge, info, wanted, undo=False)
        return ""

    async def undo_zigbee(self, bridge):
        info = self.zigbee_bridges.get(bridge)
        if info is None:
            return zigbee.text(await self.language(), "gone")
        applied = self.zigbee_applied.get(bridge, {})
        wanted = {name: old for name, (old, _) in applied.items()}
        await self.start_zigbee_change(bridge, info, wanted, undo=True)
        return ""

    async def start_zigbee_change(self, bridge, info, wanted, undo):
        """changes in the background, Zigbee2MQTT can take longer than FHEM
        waits for a set"""
        if not wanted or bridge in self.zigbee_pending:
            return
        old = {name: info["settings"].get(name) for name in wanted}
        pending = {"wanted": wanted, "old": old, "undo": undo}
        self.zigbee_pending[bridge] = pending
        self.zigbee_errors.pop(bridge, None)
        self.create_async_task(
            self._change_zigbee(info["device"], bridge, wanted, pending)
        )
        await self.check([])

    async def _change_zigbee(self, device, bridge, wanted, pending):
        cmd = zigbee.set_command(device, bridge, wanted)
        error = str(await fhem.sendCommandHash(self.hash, cmd) or "").strip()
        if not error:
            # normally the event of the new settings ends it before
            await asyncio.sleep(zigbee.CHANGE_TIMEOUT)
            error = zigbee.text(await self.language(), "no_answer")
        if self.zigbee_pending.get(bridge) is pending:
            self.zigbee_failed(bridge, error)
            await self.check([])

    # --- checks -------------------------------------------------------------

    def _json(self, answer, default):
        try:
            return json.loads(answer)
        except (TypeError, ValueError):
            self.logger.error(f"Unexpected answer of FHEM: {str(answer)[:300]}")
            return default

    async def fetch(self, devices=None):
        """devices: names to read (None: all)"""
        wanted = set(checks.BATTERY_READINGS) | set(checks.REACH_READINGS)
        wanted |= {"error"}
        names = ",".join(fhem.perlString(r) for r in sorted(wanted))
        reach = ",".join(fhem.perlString(r) for r in sorted(checks.REACH_READINGS))
        refs = ",".join(fhem.perlString(a) for a in checks.REF_ATTRS)
        def_types = "|".join(checks.RULE_TYPES + checks.REF_DEF_TYPES + ("FileLog",))
        if devices is None:
            selection = "(keys %defs)"
        else:
            # "foreach my $d ()" is a syntax error in Perl, an empty list
            # (SAVE, UNDEFINED: only the global values) must be written so
            selection = "(@{[" + ",".join(fhem.perlString(d) for d in devices) + "]})"
        cmd = (
            "my %w = map { $_ => 1 } (" + names + "); my %r;"
            " my %x = map { $_ => 1 } (" + reach + ");"
            " foreach my $d " + selection + " { my $h = $defs{$d};"
            " next if (!$h || $h->{TEMPORARY} || defined($h->{SNIPPET}));"
            " my (%rd, $last, $other); $last = ''; $other = '';"
            " foreach my $k (keys %{$h->{READINGS} // {}}) { next if ($k =~ /^\\./);"
            " my $t = $h->{READINGS}{$k}{TIME} // ''; $last = $t if ($t gt $last);"
            " $other = $t if (!$x{$k} && $t gt $other);"
            " $rd{$k} = $h->{READINGS}{$k}{VAL} if ($w{$k}) }"
            " $r{$d} = {NAME => $d, TYPE => $h->{TYPE},"
            " FHEMPYTYPE => ($h->{FHEMPYTYPE} // ''), STATE => ($h->{STATE} // ''),"
            " alias => AttrVal($d, 'alias', ''), disable => AttrVal($d, 'disable', 0),"
            " DEVICEID => (!ref($h->{DEVICEID}) ? $h->{DEVICEID} : undef),"
            " presence => ($h->{TYPE} eq 'PRESENCE' ? +{map { $_ => ($h->{$_} // '') }"
            " qw(MODE ADDRESS INTERVAL_NORMAL INTERVAL_PRESENT)} : undef),"
            " sysmon => ($h->{TYPE} eq 'SYSMON' ? +{(map { $_ => ($h->{$_} // '') }"
            " qw(MODE INTERVAL_BASE INTERVAL_MULTIPLIERS)),"
            " (map { $_ => ReadingsVal($d, $_, '') } qw(eth0 wlan0)),"
            " attrs => {map { $_ => $attr{$d}{$_} } grep { defined($attr{$d}{$_}) }"
            " qw(filesystems network-interfaces user-defined user-fn user-fn2"
            " exclude)}} : undef),"
            " readings => \\%rd, last => $last, last_other => $other,"
            " refs => {map { $_ => $attr{$d}{$_} }"
            " grep { defined($attr{$d}{$_}) } (" + refs + ")},"
            " DEF => ($h->{TYPE} =~ /^(?:" + def_types + ")$/"
            " ? ($h->{DEF} // '') : '') } }"
            " my $me = $defs{" + fhem.perlString(self.hash["NAME"]) + "};"
            " my ($ed) = grep { ($defs{$_}{FHEMPYTYPE} // '') eq 'doif_editor' }"
            " sort keys %defs;"
            " my $lf = ResolveDateWildcards(AttrVal('global', 'logfile', ''),"
            " localtime()); $lf =~ s,.*/,,;"
            " $lf = '' if (!$defs{Logfile} || $defs{Logfile}{TYPE} ne 'FileLog');"
            " to_json({devices => \\%r, unsaved => scalar(@structChangeHist),"
            " names => [grep { !$defs{$_}{TEMPORARY} } keys %defs],"
            " logfile => $lf,"
            " motd => AttrVal('global', 'motd', ''), editor => ($ed // ''),"
            " json_slow => [grep { ($defs{$_}{TYPE} // '') eq 'BindingsIo'"
            " && ($defs{$_}{JSON_BACKEND} // '') =~ /PP/ } keys %defs],"
            " json_local => ($me && $me->{IODev} && $me->{IODev}{localBinding}"
            " ? 1 : 0), zigbee => " + zigbee.SETTINGS_PERL + "})"
        )
        return self._json(await fhem.sendCommandHash(self.hash, cmd), None)

    async def check(self, changed=None):
        """changed: names of the devices which changed since the last check,
        None: read all devices"""
        async with self._lock:
            if changed is None or self._devices is None:
                data = await self.fetch()
                if data is None:
                    return
                self._devices = data.get("devices", {})
            else:
                data = await self.fetch(sorted(changed))
                if data is None:
                    return
                fresh = data.get("devices", {})
                devices = dict(self._devices)
                for name in changed:
                    if name in fresh:
                        devices[name] = fresh[name]
                    else:
                        devices.pop(name, None)
                self._devices = devices
            data["devices"] = self._devices
            if isinstance(data.get("names"), list):
                self._names = set(data["names"])
            lang = await self.language()
            infos = data.get("devices", {})
            self.mark_tools(infos)
            self.editor = data.get("editor", "")
            used_types = {i.get("FHEMPYTYPE") for i in infos.values()} - {"", None}
            if changed is None:
                self.envs = await self.scan_envs(used_types)
            findings = checks.device_findings(
                infos,
                lang,
                dead_days=int(self._attr_dead_days or checks.DEAD_DAYS),
                editor=self.editor,
                unused_days=self.unused_days(),
                stale_hours=self.stale_hours(),
                names=self._names,
            )
            if self.unused_days():
                findings += checks.quiet_log_findings(self.quiet_logs, infos, lang)
                findings += checks.no_data_findings(
                    self.empty_plots, infos, self._names | set(infos), lang
                )
            findings += storage.findings(self.storage, lang)
            findings += checks.global_findings(data, lang)
            findings += json_backend.findings(
                data, lang, self.json_xs_running, self.json_xs_error
            )
            findings += await self.zigbee_findings(data, infos, lang)
            findings += checks.module_findings(self.envs, used_types, lang)
            findings += events.message_findings(self.message_devices(), lang, infos)
            findings += events.findings(
                self.event_report, self.event_applied, lang, infos
            )
            findings += await self.load_findings(infos, lang, changed is None)
            # switched devices which were deleted or changed by hand since
            for name in list(self.presence_applied):
                info = infos.get(name)
                if info is None or info.get("FHEMPYTYPE") != self.presence_applied[
                    name
                ].get("module"):
                    del self.presence_applied[name]
            findings += presence.findings(
                infos, self.presence_applied, lang, self.presence_errors
            )
            for name in list(self.sysmon_applied):
                info = infos.get(name)
                if info is None or info.get("FHEMPYTYPE") != sysmon.MODULE:
                    del self.sysmon_applied[name]
            findings += sysmon.findings(
                infos, self.sysmon_applied, lang, self.sysmon_errors
            )
            findings += spikes.findings(
                self.spike_report, spikes.covered(findings), lang, infos
            )
            self.findings = findings
            history.add_open(self.history, findings, datetime.datetime.now())
            self.history_changed()
            # a problem which is gone is shown again when it comes back
            current = {f["id"] for f in findings}
            if self.read - current:
                self.read &= current
                await self.save()
            self.logfile = data.get("logfile", "")
            self.checked = time.time()
            await self.watch_errors()
            await self.publish()

    async def load_findings(self, infos, lang, full):
        """what makes FHEM or the CPU busy for a moment again and again"""
        if full:
            self.ondemand = await utils.run_blocking(functools.partial(load.ondemand))
        for found in (self.shellies, self.shelly_applied):
            for mac, entry in list(found.items()):
                names = entry.get("devices") or [entry["device"]]
                if not any(n in infos for n in names):
                    del found[mac]
        own = {n for s in self.shellies.values() for n in s["devices"]}
        # deleted or a BOSEST device again
        self.bosest_switched = [
            n
            for n in self.bosest_switched
            if (infos.get(n) or {}).get("FHEMPYTYPE") == load.BOSE
        ]
        return [
            *shelly.findings(
                self.shellies, self.shelly_applied, lang, infos, self.shelly_errors
            ),
            *load.burst_findings(
                (self.event_report or {}).get("bursts"), own, lang, infos
            ),
            *await self.twin_findings(infos, lang, full),
            *load.bosest_findings(
                infos, lang, self.bosest_switched, self.bosest_errors
            ),
            *load.ondemand_findings(self.ondemand, lang),
        ]

    async def watch_errors(self):
        """events of the devices with errors: a solved one is gone right
        away, not with the next check in an hour"""
        own = {"global", self.hash["NAME"]}
        wanted = {
            f["device"]
            for f in self.findings
            if f["level"] == "error" and f.get("device")
        }
        # changed settings of Zigbee2MQTT are shown right away
        wanted |= self.zigbee_devices
        wanted -= own
        if wanted == self._watched or self._stopping:
            return
        for name in self._watched - wanted:
            fhem.unregister_event_listener(name, self.handle_event)
        for name in wanted - self._watched:
            fhem.register_event_listener(name, self.handle_event)
        self._watched = wanted
        await fhem.setEventDevices(self.hash, sorted(own | wanted))

    def mark_tools(self, infos):
        for info in infos.values():
            info["TOOL"] = info.get("FHEMPYTYPE") in TOOL_FHEMPY
        if self.hash["NAME"] in infos:
            infos[self.hash["NAME"]]["TOOL"] = True

    async def scan_envs(self, used_types):
        try:
            return await utils.run_blocking(functools.partial(envs.scan, used_types))
        except Exception:
            self.logger.debug("Worker environments not readable", exc_info=True)
            return []

    def stale_hours(self):
        try:
            return max(0, int(self._attr_stale_hours))
        except (TypeError, ValueError):
            return checks.STALE_HOURS

    def unused_days(self):
        try:
            return max(0, int(self._attr_unused_days))
        except (TypeError, ValueError):
            return checks.UNUSED_DAYS

    def visible(self, lang):
        log = (
            checks.log_findings(self.log_groups, lang, self._devices or {})
            if self.log_groups
            else []
        )
        hidden = self.ignored | self.read
        items = [f for f in self.findings + log if f["id"] not in hidden]
        return sorted(items, key=lambda f: LEVELS.index(f["level"]))

    async def publish(self):
        lang = await self.language()
        items = self.visible(lang)
        counts = {level: sum(f["level"] == level for f in items) for level in LEVELS}
        if counts["error"]:
            state = f"{counts['error']} errors, {counts['warning']} warnings"
        elif counts["warning"]:
            state = f"{counts['warning']} warnings"
        else:
            state = "ok"
        await fhem.readingsBeginUpdate(self.hash)
        for level in LEVELS:
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, level + "s", counts[level]
            )
        await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        await fhem.readingsEndUpdate(self.hash, 1)
        # time of the log lines, e.g. 2026.12.05 10:00:01
        limit = datetime.datetime.now() - datetime.timedelta(hours=NOTIFY_LOG_HOURS)
        limit = limit.strftime("%Y.%m.%d %H:%M:%S")
        errors = [
            f
            for f in items
            if f["level"] == "error"
            and not (f["kind"] == "log" and f["last"].replace("-", ".") < limit)
        ]
        await self.notify_errors(errors, lang)
        # the page waits for a new version after a set: FHEM answers a set
        # empty when fhempy needs longer than 50 ms
        self.version += 1
        return items

    async def notify_errors(self, errors, lang):
        """open errors as one notification in the notification center; a new
        error brings it back after it was dismissed"""
        ids = sorted(f["id"] for f in errors)
        if ids == self._notified:
            return
        self._notified = ids
        # a solved error doesn't bring a dismissed notification back
        known, revision = self.notified or [[], ""]
        if not revision or not set(ids) <= set(known):
            revision = hashlib.sha256("\n".join(ids).encode()).hexdigest()[:12]
        self.notified = [ids, revision] if ids else None
        await self.save()
        if not ids:
            await notify.withdraw(self.hash, "errors")
            return
        n = len(ids)
        de = lang == "DE"
        if de:
            title = "1 Fehler in FHEM" if n == 1 else f"{n} Fehler in FHEM"
        else:
            title = "1 error in FHEM" if n == 1 else f"{n} errors in FHEM"
        lines = [f"- {f['title']}" for f in errors[:NOTIFY_TITLES]]
        if n > NOTIFY_TITLES:
            more = n - NOTIFY_TITLES
            lines.append(f"- … {more} weitere" if de else f"- … {more} more")
        await notify.publish(
            self.hash,
            "errors",
            title,
            "\n".join(lines),
            level="error",
            revision=revision,
            actions=[
                notify.link(
                    {"DE": "Ansehen", "EN": "Show"}, f"?detail={self.hash['NAME']}"
                )
            ],
        )

    # --- commands -----------------------------------------------------------

    async def get_findings(self, hash, params):
        lang = await self.language()
        items = self.visible(lang)
        checked = (
            datetime.datetime.fromtimestamp(self.checked).strftime("%H:%M")
            if self.checked
            else ""
        )
        return dumps(
            {
                "lang": lang,
                "findings": items,
                "ignored": len(self.ignored),
                "read": len(self.read - self.ignored),
                "checked": checked,
                "version": self.version,
                "log": str(self._attr_read_log) == "1",
                "logfile": self.logfile,
                "editor": self.editor,
            }
        )

    async def get_history(self, hash, params):
        now = datetime.datetime.now()
        unit = "day" if str(params.get("unit", "")) == "day" else "hour"
        return dumps(
            {
                "unit": unit,
                "buckets": history.series(self.history, unit, now),
                "trend": history.trend(self.history, now),
                "since": min(self.history["hours"], default=""),
            }
        )

    def get_history_of(self, hash, params):
        now = datetime.datetime.now()
        unit = "day" if str(params.get("unit", "")) == "day" else "hour"
        message = str(params.get("id", ""))
        return dumps(
            {
                "unit": unit,
                "id": message,
                "buckets": history.series(self.history, unit, now, message),
                "trend": history.trend(self.history, now),
                "since": min(self.history["hours"], default=""),
            }
        )

    async def get_history_detail(self, hash, params):
        lang = await self.language()
        unit = "day" if str(params.get("unit", "")) == "day" else "hour"
        key = str(params.get("key", ""))
        return dumps(history.detail(self.history, unit, key, lang))

    async def set_check(self, hash, params):
        await self.sample_storage()
        await self.check()
        # takes longer, the page gets the result with the next version
        self.create_async_task(self.check_plots())
        self.create_async_task(self.check_shellies())
        return ""

    async def set_ignore(self, hash, params):
        id_ = str(params["id"])
        self.ignored.add(id_)
        await self.save()
        if id_.startswith(zigbee.PREFIX):
            # the summary doesn't list hidden settings
            await self.check([])
        else:
            await self.publish()
        return ""

    async def set_unignore_all(self, hash, params):
        self.ignored = set()
        await self.save()
        await self.publish()
        return ""

    async def set_mark_all_read(self, hash, params):
        self.read |= {f["id"] for f in self.findings}
        # log entries are forgotten until the message comes again
        groups, self.log_groups = self.log_groups, {}
        for key, group in groups.items():
            self.remember_read(key, group["last"])
        await self.save()
        await self.publish()
        return ""

    async def set_unread_all(self, hash, params):
        self.read = set()
        await self.save()
        await self.publish()
        return ""

    async def set_delete(self, hash, params):
        """deletes a device or rule which is listed as unused or which refers
        to devices that don't exist or a plot or FileLog without data; FHEM
        is asked again right before, so nothing which became active or was corrected
        meanwhile is deleted"""
        name = str(params["name"])
        async with self._lock:
            data = await self.fetch([name])
            infos = dict(self._devices or {})
            fresh = (data or {}).get("devices", {})
            if name in fresh:
                infos[name] = fresh[name]
            info = fresh.get(name)
            found = None
            if info is not None:
                self.mark_tools(infos)
                found = checks.unused_finding(
                    name,
                    info,
                    "EN",
                    datetime.datetime.now(),
                    self.unused_days(),
                    infos,
                )
                if found is None and info.get("TYPE") not in checks.RULE_TYPES:
                    names = (data or {}).get("names")
                    names = set(names) if isinstance(names, list) else self._names
                    found = checks.missing_ref_finding(
                        name, info, names | set(infos), "EN"
                    )
                if found is None and name in self.quiet_logs:
                    quiet = await self.find_quiet_logs([name])
                    found = next(
                        iter(checks.quiet_log_findings(quiet, infos, "EN")), None
                    )
                if found is None and name in self.empty_plots:
                    empty = await self.find_empty_plots([name])
                    found = next(
                        iter(checks.no_data_findings(empty, infos, names, "EN")), None
                    )
            if found is None:
                return (
                    f"{name} is not unused, refers to no missing device and is"
                    " no plot or FileLog without data, not deleted"
                )
            result = await fhem.sendCommandHash(
                hash, f"CommandDelete(undef, {fhem.perlString(name)})"
            )
        result = str(result or "").strip()
        if result:
            return result
        if found["kind"] == "unused":
            self.logger.info(f"Deleted {name}, unused since {info.get('last', '')}")
        elif found["kind"] == "no_data":
            self.logger.info(f"Deleted {name}, {info.get('TYPE')} without data")
        else:
            self.logger.info(f"Deleted {name}, it referred to {found['detail']}")
        await self.check([name])
        return ""

    async def remove_env(self, group):
        """only an environment listed as not needed, checked again right
        before (a device of the module may have been defined meanwhile)"""
        async with self._lock:
            used = {i.get("FHEMPYTYPE") for i in (self._devices or {}).values()} - {
                "",
                None,
            }
            current = await self.scan_envs(used)
            if not any(e["group"] == group for e in current):
                return f"{group} is in use or has no environment, not removed"
            result = await utils.run_blocking(functools.partial(envs.remove, group))
        if result:
            return result
        self.logger.info(f"Removed the Python environment of worker group {group}")
        await self.check()
        return ""

    def remember_read(self, key, last):
        """log lines of the group up to last are not counted again, also
        after a restart: the count starts at 0"""
        self.log_read[checks.log_id(key)] = last
        if len(self.log_read) > MAX_LOG_READ:
            oldest = sorted(self.log_read, key=self.log_read.get)
            for id_ in oldest[: len(self.log_read) - MAX_LOG_READ]:
                del self.log_read[id_]

    async def install_json_xs(self):
        """installs Cpanel::JSON::XS in the background (apt can take minutes,
        FHEM doesn't wait that long for set) and lets BindingsIo use it"""
        lang = await self.language()
        command = json_backend.install_command()
        if command is None:
            return json_backend.text(lang, "no_apt", p=json_backend.PACKAGE)
        if self.json_xs_running:
            return ""
        self.json_xs_running = True
        self.json_xs_error = ""
        self.create_async_task(self._install_json_xs(command, lang))
        await self.check()
        return ""

    async def _install_json_xs(self, command, lang):
        try:
            self.logger.info(f"Installing {json_backend.PACKAGE}")
            error = await json_backend.install(command)
            if error:
                self.logger.warning(
                    f"Installing {json_backend.PACKAGE} failed: {error}"
                )
                self.json_xs_error = json_backend.text(
                    lang, "failed", e=error, c=json_backend.MANUAL_COMMAND
                )
                return
            await fhem.sendCommandHash(self.hash, json_backend.RELOAD_PERL)
            await asyncio.sleep(json_backend.RELOAD_WAIT)
            result = str(
                await fhem.sendCommandHash(self.hash, json_backend.BACKEND_PERL) or ""
            )
            if "XS" not in result:
                self.json_xs_error = json_backend.text(
                    lang, "reload_failed", e=result or "?"
                )
                return
            self.logger.info(f"BindingsIo uses {result} now")
        finally:
            self.json_xs_running = False
            await self.check()

    async def set_fix(self, hash, params):
        fix = str(params["id"])
        if fix == "save":
            result = str(
                await fhem.sendCommandHash(hash, "CommandSave(undef, undef)") or ""
            )
            await self.check()
            return "" if result.startswith("Wrote configuration") else result
        if fix == "motd":
            result = await fhem.sendCommandHash(
                hash, "CommandAttr(undef, 'global motd none')"
            )
            await self.check()
            return str(result or "")
        if fix == "json_xs":
            return await self.install_json_xs()
        if fix.startswith("events:"):
            target = fix[len("events:") :]
            if target == "all":
                names = [
                    d["name"]
                    for d in (self.event_report or {}).get("devices", [])
                    if d.get("safe")
                ]
            else:
                names = [target]
            return await self.apply_events(names)
        if fix.startswith("messages:"):
            return await self.apply_messages(fix[len("messages:") :])
        if fix.startswith(shelly.PREFIX):
            return await self.apply_shelly(fix[len(shelly.PREFIX) :])
        if fix == "shelly_undo":
            return await self.undo_shelly()
        if fix.startswith(load.TWIN):
            return await self.apply_twin(fix[len(load.TWIN) :])
        if fix == "twin_undo":
            return await self.undo_twins()
        if fix.startswith(load.BOSEST):
            return await self.switch_bosest(fix[len(load.BOSEST) :])
        if fix == "bosest_keep":
            self.bosest_switched = []
            await self.check([])
            return ""
        if fix in ("shelly_keep", "twin_keep"):
            if fix == "shelly_keep":
                self.shelly_applied = {}
            else:
                self.twin_applied = {}
            await self.save()
            await self.check([])
            return ""
        if fix.startswith("events_undo:"):
            target = fix[len("events_undo:") :]
            names = list(self.event_applied) if target == "all" else [target]
            return await self.undo_events(names)
        if fix.startswith("presence:"):
            target = fix[len("presence:") :]
            if target == "all":
                names = [d["name"] for d in presence.candidates(self._devices or {})]
            else:
                names = [target]
            return await self.switch_presence(names)
        if fix.startswith("presence_undo:"):
            target = fix[len("presence_undo:") :]
            names = list(self.presence_applied) if target == "all" else [target]
            return await self.undo_presence(names)
        if fix.startswith("sysmon:"):
            target = fix[len("sysmon:") :]
            if target == "all":
                names = [d["name"] for d in sysmon.candidates(self._devices or {})]
            else:
                names = [target]
            return await self.switch_sysmon(names)
        if fix.startswith("sysmon_undo:"):
            target = fix[len("sysmon_undo:") :]
            names = list(self.sysmon_applied) if target == "all" else [target]
            return await self.undo_sysmon(names)
        if fix == "sysmon_keep":
            self.sysmon_applied = {}
            self.sysmon_errors = []
            await self.save()
            await self.check()
            return ""
        if fix.startswith(zigbee.PREFIX):
            return await self.change_zigbee(fix[len(zigbee.PREFIX) :])
        if fix.startswith("zigbee_undo:"):
            return await self.undo_zigbee(fix[len("zigbee_undo:") :])
        if fix.startswith("zigbee_keep:"):
            self.zigbee_applied.pop(fix[len("zigbee_keep:") :], None)
            await self.save()
            await self.check([])
            return ""
        if fix == "presence_keep":
            self.presence_applied = {}
            self.presence_errors = []
            await self.save()
            await self.check()
            return ""
        if fix.startswith("remove_env:"):
            return await self.remove_env(fix[len("remove_env:") :])
        if fix == "events_measure":
            await self.evaluate_events(reset=False)
            return ""
        if fix == "spikes_measure":
            return await self.measure_spikes()
        if fix.startswith("log:"):
            for key in [k for k in self.log_groups if checks.log_id(k) == fix]:
                self.remember_read(key, self.log_groups.pop(key)["last"])
            await self.save()
            await self.publish()
            return ""
        return f"unknown fix {fix}"
