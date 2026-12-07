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
import json
import os
import re
import time

from .. import fhem, generic, utils
from . import checks, history

CHECK_INTERVAL = 3600
GLOBAL_DELAY = 5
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
    "mcp_server",
    "system_update",
    "github_backup",
    "github_restore",
    "wireguard",
    "heating_control",
    "fhem_forum",
    "xiaomi_tokens",
}
LEVELS = ("error", "warning", "info")
HISTORY_SAVE_DELAY = 60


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
        self.log_groups = {}
        self.findings = []
        self.history = history.new()
        self._history_task = None
        self.checked = None
        self.logfile = ""
        self.version = 0
        self._global_task = None
        self._stopping = False
        self._lock = asyncio.Lock()
        self._log_lock = asyncio.Lock()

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
                "fix": {
                    "args": ["id"],
                    "text": True,
                    "help": "Runs the fix of a finding: save (unsaved changes), "
                    "motd (hide the security notice), log:... (forget a log "
                    "message until it comes again).",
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
                "history_detail": {
                    "args": ["unit", "key"],
                    "help": "What came in an hour (2026-12-05T10) or on a day "
                    "(2026-12-05) as JSON.",
                },
            }
        )
        await self.set_attr_config(
            {
                "dead_days": {
                    "default": "7",
                    "format": "int",
                    "help": "A device which didn't report for this many days "
                    "is shown as quiet.",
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
        for name in ("global", self.hash["NAME"]):
            fhem.unregister_event_listener(name, self.handle_event)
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

    def load(self):
        try:
            with open(self.data_path(), encoding="utf-8") as file:
                data = json.load(file)
            self.ignored = {str(i) for i in data.get("ignored", [])}
            self.read = {str(i) for i in data.get("read", [])}
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            self.logger.exception("Failed to read the hidden findings")
        try:
            with open(self.history_path(), encoding="utf-8") as file:
                self.history = history.clean(json.load(file))
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            self.logger.exception("Failed to read the history")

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
            {"ignored": sorted(self.ignored), "read": sorted(self.read)},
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
        if self._history_task is not None and not self._history_task.done():
            return

        async def later():
            await asyncio.sleep(HISTORY_SAVE_DELAY)
            await self.save_history()

        self._history_task = self.create_async_task(later())

    # --- start --------------------------------------------------------------

    async def start(self):
        if str(self._attr_read_log) == "1":
            await self.log_hook(True)
            await self.add_log(await self.log_tail())
        await self.check()
        self.create_async_task(self.check_loop())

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
                functools.partial(checks.group_log_lines, lines, copy)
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

    async def handle_event(self, device, reading, value):
        if device == self.hash["NAME"]:
            if reading == "log_new":
                await self.add_log(await self.log_new())
                await self.publish()
            return
        words = str(value).split(" ")
        if words[0] in ("DEFINED", "DELETED", "RENAMED", "MODIFIED", "ATTR"):
            if len(words) > 1 and words[1].endswith("_doif_editor_check"):
                return
            self.schedule_check()
        elif words[0] in ("SAVE", "UNDEFINED"):
            self.schedule_check()

    def schedule_check(self):
        if self._global_task is not None and not self._global_task.done():
            return

        async def later():
            await asyncio.sleep(GLOBAL_DELAY)
            await self.check()

        self._global_task = self.create_async_task(later())

    # --- checks -------------------------------------------------------------

    def _json(self, answer, default):
        try:
            return json.loads(answer)
        except (TypeError, ValueError):
            self.logger.error(f"Unexpected answer of FHEM: {str(answer)[:300]}")
            return default

    async def fetch(self):
        wanted = set(checks.BATTERY_READINGS) | set(checks.REACH_READINGS)
        wanted |= {"error"}
        names = ",".join(fhem.perlString(r) for r in sorted(wanted))
        cmd = (
            "my %w = map { $_ => 1 } (" + names + "); my %r;"
            " foreach my $d (keys %defs) { my $h = $defs{$d};"
            " next if (!$h || $h->{TEMPORARY} || defined($h->{SNIPPET}));"
            " my (%rd, $last); $last = '';"
            " foreach my $k (keys %{$h->{READINGS} // {}}) { next if ($k =~ /^\\./);"
            " my $t = $h->{READINGS}{$k}{TIME} // ''; $last = $t if ($t gt $last);"
            " $rd{$k} = $h->{READINGS}{$k}{VAL} if ($w{$k}) }"
            " $r{$d} = {NAME => $d, TYPE => $h->{TYPE},"
            " FHEMPYTYPE => ($h->{FHEMPYTYPE} // ''), STATE => ($h->{STATE} // ''),"
            " alias => AttrVal($d, 'alias', ''), disable => AttrVal($d, 'disable', 0),"
            " readings => \\%rd, last => $last,"
            " DEF => ($h->{TYPE} =~ /^(?:DOIF|notify|at|watchdog)$/"
            " ? ($h->{DEF} // '') : '') } }"
            " my ($ed) = grep { ($defs{$_}{FHEMPYTYPE} // '') eq 'doif_editor' }"
            " sort keys %defs;"
            " my $lf = ResolveDateWildcards(AttrVal('global', 'logfile', ''),"
            " localtime()); $lf =~ s,.*/,,;"
            " $lf = '' if (!$defs{Logfile} || $defs{Logfile}{TYPE} ne 'FileLog');"
            " to_json({devices => \\%r, unsaved => scalar(@structChangeHist),"
            " logfile => $lf,"
            " motd => AttrVal('global', 'motd', ''), editor => ($ed // '')})"
        )
        return self._json(await fhem.sendCommandHash(self.hash, cmd), None)

    async def check(self):
        async with self._lock:
            data = await self.fetch()
            if data is None:
                return
            lang = await self.language()
            infos = data.get("devices", {})
            for info in infos.values():
                info["TOOL"] = info.get("FHEMPYTYPE") in TOOL_FHEMPY
            if self.hash["NAME"] in infos:
                infos[self.hash["NAME"]]["TOOL"] = True
            findings = checks.device_findings(
                infos,
                lang,
                dead_days=int(self._attr_dead_days or checks.DEAD_DAYS),
                editor=data.get("editor", ""),
            )
            findings += checks.global_findings(data, lang)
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
            await self.publish()

    def visible(self, lang):
        log = checks.log_findings(self.log_groups, lang) if self.log_groups else []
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
        # the page waits for a new version after a set: FHEM answers a set
        # empty when fhempy needs longer than 50 ms
        self.version += 1
        return items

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

    async def get_history_detail(self, hash, params):
        lang = await self.language()
        unit = "day" if str(params.get("unit", "")) == "day" else "hour"
        key = str(params.get("key", ""))
        return dumps(history.detail(self.history, unit, key, lang))

    async def set_check(self, hash, params):
        await self.check()
        return ""

    async def set_ignore(self, hash, params):
        self.ignored.add(str(params["id"]))
        await self.save()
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
        self.log_groups = {}
        await self.save()
        await self.publish()
        return ""

    async def set_unread_all(self, hash, params):
        self.read = set()
        await self.save()
        await self.publish()
        return ""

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
        if fix.startswith("log:"):
            for key in [k for k in self.log_groups if checks.log_id(k) == fix]:
                del self.log_groups[key]
            await self.publish()
            return ""
        return f"unknown fix {fix}"
