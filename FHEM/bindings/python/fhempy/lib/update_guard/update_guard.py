"""Update guard: checks after a fhempy update whether all devices still work,
and offers to connect them again or to go back to the previous version.

Before the update: the guard learns how often each device reports values
(one sample of all devices every 15 minutes, a single read in FHEM). Right
before fhempy installs an update (core/update_hooks) it takes a last sample
and copies the FHEM configuration. After the restart it notices the new
version and gives each device as long as it otherwise needs between two
values. Devices which are silent for many hours anyway (lamps, window
contacts) are only checked for a lost connection or an error. Devices which
didn't work already before aren't counted. After the start time the devices
still missing are watched by their events.

    define update_guard fhempy update_guard
"""

import asyncio
import datetime
import functools
import html
import json
import os
import re
import shutil
import time

from packaging.version import InvalidVersion, Version

from .. import fhem, generic, utils
from ..core import notify, startup_gate, update_hooks
from ..version import __version__
from . import watch

SAMPLE_INTERVAL = 900
# first sample after the start: the devices of a calm system are up by then
FIRST_SAMPLE = 120
# samples are written to disk at most this often (SD card)
SAVE_INTERVAL = 3600
# seconds after the start before devices are expected to report
GRACE = 300
# a staged start (busy system, core/startup_gate) takes up to 30 minutes
STAGED_GRACE = startup_gate.MAX_DURATION
# events are collected this long before the devices are read again
EVENT_DELAY = 5
# FHEM didn't answer: next try
RETRY_DELAY = 60
# devices listed in the notification
NOTIFY_NAMES = 10
# devices listed as waiting on the device page
WAITING_NAMES = 20
# copies of the FHEM configuration which are kept
BACKUPS = 3

TEXTS = {
    "DE": {
        "title": "Update-Wächter",
        "label_update": "Update auf fhempy {to}",
        "label_rollback": "Rückkehr zu fhempy {to}",
        "label_manual": "Prüfung",
        "learning": "Lernt, wie oft sich die Geräte melden. Das nächste Update "
        "wird geprüft.",
        "ready": "Bereit, das nächste Update wird geprüft. Geräte mit "
        "bekanntem Rhythmus: {n}.",
        "checking": "{label}: {ok} von {total} Geräten geprüft, warte auf die "
        "übrigen.",
        "ok": "{label}: alles in Ordnung. {reported} von {total} Geräten haben "
        "schon Werte geliefert, bei den anderen ist kein Fehler zu sehen.",
        "ok_all": "{label}: alles in Ordnung, alle geprüften Geräte melden sich ({total}).",
        "ok_watch": "{label}: bisher alles in Ordnung. {waiting} von {total} "
        "Geräten melden sich seltener und werden noch beobachtet.",
        "ok_none": "{label}: keine Geräte zu prüfen.",
        "problems_1": "{label}: 1 Gerät funktioniert nicht mehr.",
        "problems": "{label}: {n} Geräte funktionieren nicht mehr.",
        "reconnect": "Noch einmal verbinden",
        "rollback": "Zur vorigen Version {version}",
        "rollback_confirm": "fhempy {version} installieren und neu starten?",
        "check_now": "Jetzt prüfen",
        "show": "Ansehen",
        "device": "Gerät",
        "problem": "Problem",
        "silent": "liefert keine Werte mehr",
        "waiting": "Warte noch auf: {names}",
    },
    "EN": {
        "title": "Update guard",
        "label_update": "Update to fhempy {to}",
        "label_rollback": "Return to fhempy {to}",
        "label_manual": "Check",
        "learning": "Learning how often the devices report. The next update is "
        "checked.",
        "ready": "Ready, the next update is checked. Devices with a "
        "known rhythm: {n}.",
        "checking": "{label}: {ok} of {total} devices checked, waiting for the "
        "others.",
        "ok": "{label}: everything is fine. {reported} of {total} devices "
        "reported values already, the others show no error.",
        "ok_all": "{label}: everything is fine, all checked devices report ({total}).",
        "ok_watch": "{label}: everything is fine so far. {waiting} of {total} "
        "devices report less often and are still watched.",
        "ok_none": "{label}: no devices to check.",
        "problems_1": "{label}: 1 device doesn't work any more.",
        "problems": "{label}: {n} devices don't work any more.",
        "reconnect": "Connect again",
        "rollback": "Back to version {version}",
        "rollback_confirm": "Install fhempy {version} and restart?",
        "check_now": "Check now",
        "show": "Show",
        "device": "Device",
        "problem": "Problem",
        "silent": "reports no values any more",
        "waiting": "Still waiting for: {names}",
    },
}

# class and sign of the result on the device page
PHASE_LOOK = {"ok": ("ugOk", "✓"), "problems": ("ugBad", "!"), "ready": ("ugOk", "✓")}

# colours and sizes of Fresh UI, the values behind them are for the classic look
PAGE_STYLE = """<style>
.ugPage { max-width:720px; font-size:var(--fs-m,14px); }
.ugHead { display:flex; align-items:center; gap:12px; font-size:var(--fs-l,16px); font-weight:600; line-height:1.4; }
.ugSign { flex:none; width:32px; height:32px; border-radius:50%; display:grid; place-items:center; background:var(--surface-3,#e4e4e4); color:var(--text,#333); }
.ugOk .ugSign { background:var(--ok-soft,#d5f2de); color:var(--ok-text,#15713d); }
.ugBad .ugSign { background:var(--warn-soft,#ffdbcd); color:var(--on-warn-soft,#7a2c06); }
.ugRow { display:flex; flex-wrap:wrap; gap:2px 16px; padding:10px 0 10px 44px; border-bottom:1px solid var(--border,#ccc); text-decoration:none; }
.ugRow b { min-width:140px; font-weight:500; }
.ugRow span { color:var(--muted,inherit); overflow-wrap:anywhere; }
.ugNote { padding:8px 0 0 44px; color:var(--muted,inherit); overflow-wrap:anywhere; }
.ugButtons { display:flex; flex-wrap:wrap; gap:8px; padding-top:14px; }
#fhth .ugButtons button, .ugButtons button { min-height:42px; padding:8px 16px; border:1px solid var(--border,#999); border-radius:16px; background:var(--surface,#fff); color:var(--text,#222); font:inherit; font-weight:600; cursor:pointer; }
#fhth .ugButtons button.ugMain { border-color:transparent; background:var(--md-primary-container); color:var(--md-on-primary-container); }
.ugButtons button[disabled] { opacity:.55; cursor:default; }
@media (max-width:600px) { .ugButtons button { flex:1 1 100%; } }
</style>"""

PAGE_SCRIPT = """<script>(function(){
document.querySelectorAll('.ugPage').forEach(function(page){
if(page.dataset.ready)return;page.dataset.ready='1';
var dev=page.dataset.dev,body=page.querySelector('.ugBody'),timer=null;
function run(cmd,done){FW_cmd(FW_root+'?cmd='+encodeURIComponent(cmd)+'&XHR=1',done);}
function refresh(){timer=null;run('get '+dev+' page',function(r){
if(r&&r.indexOf('ugHead')>=0)body.innerHTML=r;});}
page.querySelectorAll('[informId]').forEach(function(n){
new MutationObserver(function(){if(!timer)timer=setTimeout(refresh,300);})
.observe(n,{childList:true,characterData:true,subtree:true});});
body.addEventListener('click',function(e){
var b=e.target.closest('button');if(!b)return;
if(b.dataset.confirm&&!window.confirm(b.dataset.confirm))return;
b.disabled=true;
run('set '+dev+' '+b.dataset.cmd,function(r){if(r)FW_okDialog(r);setTimeout(refresh,1500);});
});});})();</script>"""


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def both(key, **values):
    """text in both languages for the notification center"""
    return {lang: text(lang, key, **values) for lang in TEXTS}


def sample_command(names=None):
    """Perl code which returns {name: [time of the newest value, TYPE,
    STATE, only state, {connection/error readings}, disabled, FHEMPYTYPE]}
    as JSON; names: only these devices (None: all)"""
    reach = sorted(set(watch.REACH_READINGS) | set(watch.ERROR_READINGS))
    reach_list = ",".join(fhem.perlString(r) for r in reach)
    skip_list = ",".join(fhem.perlString(r) for r in watch.NOT_VALUES)
    if names is None:
        selection = "(keys %defs)"
    else:
        # "foreach my $d ()" is a syntax error in Perl
        selection = "(@{[" + ",".join(fhem.perlString(n) for n in names) + "]})"
    return (
        "my %x = map { $_ => 1 } (" + reach_list + ");"
        " my %s = map { $_ => 1 } (" + skip_list + "); my %r;"
        " foreach my $d " + selection + " { my $h = $defs{$d};"
        " next if (!$h || $h->{TEMPORARY} || defined($h->{SNIPPET}));"
        " my ($last, $st, %c) = ('', '');"
        " foreach my $k (keys %{$h->{READINGS} // {}}) { next if ($k =~ /^\\./);"
        " my $rd = $h->{READINGS}{$k}; my $t = $rd->{TIME} // '';"
        " $c{$k} = $rd->{VAL} // '' if ($x{$k});"
        " next if ($s{$k});"
        " if ($k eq 'state') { $st = $t }"
        " elsif ($t gt $last) { $last = $t } }"
        " my $only = $last eq '' ? 1 : 0; $last = $st if ($only);"
        " next if ($last eq '');"
        " $r{$d} = [time_str2num($last), $h->{TYPE} // '', $h->{STATE} // '',"
        " $only, \\%c, (AttrVal($d, 'disable', 0) ? 1 : 0),"
        " $h->{FHEMPYTYPE} // ''] }"
        " to_json(\\%r)"
    )


def parse_sample(answer):
    try:
        data = json.loads(answer)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    rows = {}
    for name, row in data.items():
        try:
            t, type_, state, only_state, reach, disabled, fhempy_type = row
            rows[str(name)] = {
                "t": round(float(t)),
                "type": str(type_),
                "state": str(state),
                "only_state": bool(int(only_state)),
                "reach": reach if isinstance(reach, dict) else {},
                "disabled": bool(int(disabled)),
                "fhempy": str(fhempy_type),
            }
        except (TypeError, ValueError):
            continue
    return rows


def check_label(check, lang):
    return text(lang, f"label_{check['kind']}", to=check["to"])


def time_text(epoch):
    return datetime.datetime.fromtimestamp(epoch).strftime("%Y-%m-%d %H:%M:%S")


def data_dir():
    return os.path.join(os.getcwd(), ".fhempy", "update_guard")


def copy_config(paths, version):
    """copies the FHEM configuration files before an update, the last
    BACKUPS are kept; returns the folder or None (configDB, other host)"""
    files = [p for p in paths if os.path.isfile(p)]
    if not files:
        return None
    base = os.path.join(data_dir(), "backup")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = os.path.join(base, f"{stamp}_fhempy-{version}")
    # there are passwords in the configuration
    os.makedirs(base, exist_ok=True)
    os.makedirs(target, mode=0o700, exist_ok=True)
    for path in files:
        shutil.copy2(path, os.path.join(target, os.path.basename(path)))
    for old in sorted(os.listdir(base))[:-BACKUPS]:
        shutil.rmtree(os.path.join(base, old), ignore_errors=True)
    return os.path.relpath(target)


class update_guard(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.learner = watch.Learner()
        self.check = None
        self.data = {}
        self.lang = "EN"
        self._wake = asyncio.Event()
        self._listening = set()
        self._last_save = 0
        # an open check goes on after a restart when the devices are up
        self._quiet_until = 0
        self._lock = asyncio.Lock()

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self.hash = hash
        if len(args) > 3:
            return "Usage: define <name> fhempy update_guard"
        language = await fhem.AttrVal("global", "language", "EN")
        self.lang = "DE" if str(language).upper() == "DE" else "EN"
        await self.set_attr_config(
            {
                "ignore": {
                    "default": "",
                    "help": "Regular expression of device names which aren't "
                    "checked, e.g. Test_.*|Lamp_Garden.",
                },
                "grace": {
                    "default": GRACE,
                    "format": "int",
                    "help": "Seconds after the start before devices are "
                    "expected to report (30 minutes if fhempy starts the "
                    "devices one by one on a busy system).",
                },
                "notifications": {
                    "default": "on",
                    "options": "on,off",
                    "help": "Devices which don't work any more in the "
                    "notification center (and on phones with push).",
                },
            }
        )
        await self.set_set_config(
            {
                "check": {
                    "help": "Checks from now on whether all devices work, e.g. "
                    "after a FHEM update."
                },
                "reconnect": {
                    "help": "Starts the fhempy devices again which don't work "
                    "since the update."
                },
                "rollback": {
                    "help": "Installs the fhempy version which ran before the "
                    "update and restarts fhempy. The guard never does this on "
                    "its own."
                },
            }
        )
        await self.set_get_config(
            {
                "report": {"help": "Result of each checked device."},
                "page": {"help": "The page (used by FHEMWEB)."},
                "learned": {
                    "help": "Longest time without values of each device "
                    "(last 7 days)."
                },
            }
        )
        await self.set_icon("security")
        await utils.run_blocking(functools.partial(self.load))
        self.start_after_restart(time.time())
        update_hooks.register(self.before_update)
        await self.save()
        await self.publish()
        self.create_async_task(self.learn_loop, restart=True)
        self.create_async_task(self.check_loop, restart=True)

    # FHEM FUNCTION
    async def Undefine(self, hash):
        update_hooks.unregister(self.before_update)
        for name in self._listening:
            fhem.unregister_event_listener(name, self.handle_event)
        self._listening = set()
        await super().Undefine(hash)
        await self.save()

    # FHEM FUNCTION
    @classmethod
    async def Delete(cls, hash):
        """the device is gone for good: what it learned too, the copies of
        the FHEM configuration stay"""
        path = os.path.join(data_dir(), f"{hash['NAME']}.json")
        for name in (path, path + ".tmp"):
            try:
                os.remove(name)
            except OSError:
                pass

    # --- storage -------------------------------------------------------------

    def data_path(self):
        return os.path.join(data_dir(), f"{self.hash['NAME']}.json")

    def load(self):
        try:
            with open(self.data_path(), encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError):
            self.logger.exception("Failed to read the update guard data")
            data = {}
        self.data = data if isinstance(data, dict) else {}
        self.learner = watch.Learner(self.data.get("devices"))
        check = self.data.get("check")
        self.check = check if isinstance(check, dict) else None

    def _write(self, content):
        path = self.data_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as file:
            file.write(content)
        os.replace(tmp, path)

    async def save(self):
        self.data["devices"] = self.learner.devices
        self.data["check"] = self.check
        content = json.dumps(self.data, ensure_ascii=False, separators=(",", ":"))
        self._last_save = time.monotonic()
        try:
            await utils.run_blocking(functools.partial(self._write, content))
        except OSError:
            self.logger.exception("Failed to save the update guard data")

    # --- before the update ---------------------------------------------------

    async def before_update(self, target):
        """fhempy installs target right after this (core/update_hooks)"""
        self.logger.info(f"Remember the devices before the update to {target}")
        await self.take_sample()
        await self.save()
        await self.backup_config()

    async def backup_config(self):
        cmd = (
            "to_json([grep { $_ ne '' && $_ ne 'configDB' }"
            " (AttrVal('global', 'configfile', ''),"
            " ResolveDateWildcards(AttrVal('global', 'statefile', ''),"
            " localtime()))])"
        )
        try:
            paths = json.loads(await fhem.sendCommandHash(self.hash, cmd))
            target = await utils.run_blocking(
                functools.partial(copy_config, paths, __version__)
            )
        except (OSError, TypeError, ValueError):
            self.logger.exception("Failed to copy the FHEM configuration")
            return
        if target:
            await fhem.readingsSingleUpdateIfChanged(
                self.hash, "last_backup", target, 1
            )

    async def read_devices(self, names=None):
        answer = await fhem.sendCommandHash(self.hash, sample_command(names))
        rows = parse_sample(answer)
        if rows is None:
            self.logger.warning(f"Unexpected answer of FHEM: {str(answer)[:300]}")
        return rows

    async def take_sample(self):
        rows = await self.read_devices()
        if rows is None:
            return False
        self.learner.add(rows, time.time())
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "learned_devices", self.learner.learned(), 1
        )
        return True

    async def learn_loop(self):
        await asyncio.sleep(FIRST_SAMPLE)
        while True:
            if await self.take_sample():
                if time.monotonic() - self._last_save >= SAVE_INTERVAL:
                    await self.save()
                if self.check is None:
                    await self.publish()
            await asyncio.sleep(SAMPLE_INTERVAL)

    # --- after the restart ---------------------------------------------------

    def start_after_restart(self, now):
        """a new fhempy version since the last start: check the devices"""
        stored = self.data.get("version")
        rollback = self.data.pop("rollback_to", None)
        self.data["version"] = __version__
        if self.check and not self.check["done"]:
            self._quiet_until = now + self.grace()
        if not stored or stored == __version__:
            return
        kind = "rollback" if rollback == __version__ else "update"
        self.start_check(now, kind, stored)

    def grace(self):
        grace = max(0, int(self._attr_grace or 0))
        if startup_gate.get().staged:
            grace = max(grace, STAGED_GRACE)
        return grace

    def ignore_re(self):
        value = str(self._attr_ignore or "").strip()
        if not value:
            return None
        try:
            return re.compile(value)
        except re.error:
            self.logger.error(f"attr ignore is no valid regular expression: {value}")
            return None

    def start_check(self, now, kind, from_version):
        # a check by hand: everything is running already
        grace = 0 if kind == "manual" else self.grace()
        planned = watch.plan(
            self.learner.devices, now, grace, SAMPLE_INTERVAL, self.ignore_re()
        )
        self.check = {
            "kind": kind,
            "from": from_version,
            "to": __version__,
            "started": round(now),
            "grace": grace,
            "done": False,
            **planned,
        }
        self._wake.set()

    def extend_grace(self):
        """the start turned out staged: give the devices the extra time"""
        extra = self.grace() - self.check["grace"]
        if self.check["kind"] == "manual" or extra <= 0:
            return
        self.check["grace"] += extra
        for item in self.check["devices"].values():
            item["deadline"] += extra

    async def check_loop(self):
        while True:
            check = self.check
            if check is None or check["done"]:
                await self._wake.wait()
                self._wake.clear()
            else:
                await self.check_step(check)

    async def check_step(self, check):
        # nothing is asked while the devices start
        quiet_until = max(check["started"] + check["grace"], self._quiet_until)
        start_time = quiet_until - time.time()
        if start_time > 0:
            await self.wait(start_time)
            if self.check is check:
                self.extend_grace()
            return
        if not await self.decide():
            await asyncio.sleep(RETRY_DELAY)
            return
        if self.check is not check or check["done"]:
            return
        now = time.time()
        if await self.wait(max(1, watch.next_wake(check, now) - now)):
            # several events at once: read and write once
            await asyncio.sleep(EVENT_DELAY)

    async def wait(self, seconds):
        """until something happened (True) or the time is over (False)"""
        try:
            await asyncio.wait_for(self._wake.wait(), seconds)
        except asyncio.TimeoutError:
            return False
        self._wake.clear()
        return True

    async def decide(self):
        """reads the devices which didn't report yet; False: no answer"""
        async with self._lock:
            check = self.check
            names = self.open_devices()
            if names:
                rows = await self.read_devices(names)
                if rows is None:
                    return False
                if self.check is not check:
                    return True
                watch.evaluate(check, rows, time.time(), names)
            check["done"] = watch.finished(check)
            await self.listen()
            await self.publish()
            await self.save()
            return True

    # --- events --------------------------------------------------------------

    def open_devices(self):
        return {n for n, d in self.check["devices"].items() if d["status"] != watch.OK}

    async def listen(self):
        """events of the devices which didn't report yet"""
        wanted = self.open_devices()
        if wanted == self._listening:
            return
        for name in self._listening - wanted:
            fhem.unregister_event_listener(name, self.handle_event)
        for name in wanted - self._listening:
            fhem.register_event_listener(name, self.handle_event)
        self._listening = wanted
        await fhem.setEventDevices(self.hash, sorted(wanted))

    def handle_event(self, device, reading, value):
        item = self.check["devices"].get(device) if self.check else None
        if item is None or item["status"] == watch.OK:
            return
        if watch.counts_as_value(reading, value, item["only_state"]):
            # decide() reads whether the device is really fine
            self._wake.set()
        elif item["status"] == watch.ERROR and reading in watch.REACH_READINGS:
            if not watch.is_bad({"reach": {reading: value}}):
                self._wake.set()

    # --- result --------------------------------------------------------------

    def result_text(self, lang):
        check = self.check
        if check is None:
            learned = self.learner.learned()
            return text(lang, "ready" if learned else "learning", n=learned)
        s = watch.summary(check)
        label = check_label(check, lang)
        phase = watch.phase(check)
        if phase == "problems":
            key = "problems_1" if s["problems"] == 1 else "problems"
            return text(lang, key, label=label, n=s["problems"])
        if phase == "ok":
            phase = self.ok_key(s)
        return text(lang, phase, label=label, **s)

    @staticmethod
    def ok_key(s):
        if not s["total"]:
            return "ok_none"
        if s["waiting"]:
            return "ok_watch"
        return "ok_all" if s["reported"] == s["total"] else "ok"

    def problem_names(self):
        if self.check is None:
            return []
        return sorted(
            n
            for n, d in self.check["devices"].items()
            if d["status"] in (watch.SILENT, watch.ERROR)
        )

    def problem_fhempy_devices(self):
        return [
            n
            for n in self.problem_names()
            if self.check["devices"][n]["type"] == "fhempy"
        ]

    def state_text(self):
        if self.check is None:
            return "ready" if self.learner.learned() else "learning"
        phase = watch.phase(self.check)
        if phase == "problems":
            return f"problems: {len(self.problem_names())}"
        return phase

    async def publish(self):
        values = {"result": self.result_text(self.lang)}
        check = self.check
        if check is not None:
            s = watch.summary(check)
            values.update(
                {
                    "update": f"{check['from']} -> {check['to']}",
                    "check_started": time_text(check["started"]),
                    "devices_total": s["total"],
                    "devices_ok": s["ok"],
                    "devices_waiting": s["waiting"],
                    "devices_problems": s["problems"],
                    "problem_devices": ",".join(self.problem_names()) or "none",
                }
            )
        values["state"] = self.state_text()
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for reading, value in values.items():
                await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
        await self.notify_result()

    def can_rollback(self):
        check = self.check
        if check is None or check["kind"] != "update":
            return False
        try:
            return Version(check["from"]) != Version(check["to"])
        except InvalidVersion:
            return False

    async def notify_result(self):
        """devices with a problem; the notification is gone when all of them
        work again or the next check starts"""
        check = self.check
        problems = self.problem_names()
        if not problems or self._attr_notifications == "off":
            if check is not None:
                check.pop("notified", None)
            await notify.resolved(self.hash, "result")
            return
        key = ["problems", *problems]
        if key == check.get("notified"):
            return
        check["notified"] = key
        name = self.hash["NAME"]
        actions = []
        if self.problem_fhempy_devices():
            actions.append(notify.action(both("reconnect"), f"set {name} reconnect"))
        # going back asks first, on the device page
        actions.append(notify.link(both("show"), f"?detail={name}"))
        await notify.publish(
            self.hash,
            "result",
            {lang: self.result_text(lang) for lang in TEXTS},
            {lang: self.problem_lines(problems, lang) for lang in TEXTS},
            level="warning",
            revision=f"{check['started']}:" + ",".join(key),
            actions=actions,
        )

    def problem_lines(self, problems, lang):
        lines = [
            f"- {d}: {self.check['devices'][d]['error'] or text(lang, 'silent')}"
            for d in problems[:NOTIFY_NAMES]
        ]
        if len(problems) > NOTIFY_NAMES:
            lines.append(f"- … +{len(problems) - NOTIFY_NAMES}")
        return "\n".join(lines)

    # --- commands ------------------------------------------------------------

    def set_check(self, hash, params):
        self.create_async_task(self.manual_check())

    async def manual_check(self):
        if await self.take_sample():
            self.start_check(time.time(), "manual", __version__)
            await self.publish()

    def set_reconnect(self, hash, params):
        names = self.problem_fhempy_devices()
        if not names:
            return "No fhempy device with a problem since the update."
        self.create_async_task(self.reconnect(names))

    async def reconnect(self, names):
        """fhempy loads the devices again (Define of a running device), their
        definition in FHEM isn't touched"""
        for name in names:
            quoted = fhem.perlString(name)
            cmd = (
                f"my $h = $defs{{{quoted}}}; ($h && $h->{{TYPE}} eq 'fhempy'"
                f" && $h->{{IODev}} && !IsDisabled({quoted}))"
                " ? (IOWrite($h, $h, 'Define', $h->{args}, $h->{argsh}) // '') : ''"
            )
            started = time.time()
            error = str(await fhem.sendCommandHash(self.hash, cmd) or "").strip()
            if error:
                self.logger.warning(f"{name} couldn't be started again: {error}")
            item = self.check["devices"].get(name)
            if item is not None and item["status"] != watch.OK:
                item["status"] = watch.WAITING
                item["deadline"] = round(started + watch.MIN_WAIT)
        await self.publish()
        self._wake.set()

    async def set_rollback(self, hash, params):
        if not self.can_rollback():
            return "There is no update to go back from."
        if not fhem.io_name:
            return "The BindingsIo device isn't known yet, try again later."
        target = self.check["from"]
        self.data["rollback_to"] = target
        await self.save()
        self.logger.warning(f"Going back to fhempy {target} (set rollback)")
        io = fhem.perlString(fhem.io_name)
        cmd = (
            # autoUpdate must not install the same version again at night
            f"readingsSingleUpdate($defs{{{io}}}, '.autoUpdateVersion',"
            f" {fhem.perlString(self.check['to'])}, 0);"
            f" CommandSet(undef, {fhem.perlString(f'{fhem.io_name} update {target}')})"
            " // ''"
        )
        self.create_async_task(fhem.sendCommandHash(self.hash, cmd))

    def get_report(self, hash, params):
        lines = [self.result_text(self.lang)]
        if self.check is None:
            return lines[0]
        for name, item in sorted(self.check["devices"].items()):
            line = f"{item['status']:8} {name}"
            if item["status"] == watch.WAITING:
                line += f" (until {time_text(item['deadline'])})"
            elif item["status"] == watch.OK and not item.get("reported"):
                line += " (no error, no new value yet)"
            if item["error"]:
                line += f": {item['error']}"
            lines.append(line)
        for name, reason in sorted(self.check["skipped"].items()):
            lines.append(f"{'skipped':8} {name} ({reason})")
        return "\n".join(lines)

    def get_learned(self, hash, params):
        lines = []
        for name, item in sorted(self.learner.devices.items()):
            if not watch.is_device(name, item):
                continue
            gap = watch.Learner.max_gap(item)
            value = "not learned yet" if gap is None else f"{round(gap / 60)} min"
            lines.append(f"{name}: {value}")
        return "\n".join(lines) or "nothing learned yet"

    # --- FHEMWEB -------------------------------------------------------------

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        # attr disable: Define wasn't called
        return (self.page() if hasattr(self, "hash") else "") + str(detail)

    def page_buttons(self):
        """[(set command, label, question before it runs)]"""
        lang = self.lang
        buttons = []
        if self.problem_fhempy_devices():
            buttons.append(("reconnect", text(lang, "reconnect"), ""))
        if self.problem_names() and self.can_rollback():
            version = self.check["from"]
            buttons.append(
                (
                    "rollback",
                    text(lang, "rollback", version=version),
                    text(lang, "rollback_confirm", version=version),
                )
            )
        buttons.append(("check", text(lang, "check_now"), ""))
        return buttons

    def get_page(self, hash, params):
        return self.page_content()

    def page_content(self):
        """what changes on the page: result, devices, buttons"""
        lang = self.lang
        esc = html.escape
        look, sign = PHASE_LOOK.get(self.state_text().split(":")[0], ("", "…"))
        parts = [
            f'<div class="ugHead {look}"><span class="ugSign">{sign}</span>'
            f"<span>{esc(self.result_text(lang))}</span></div>"
        ]
        for device in self.problem_names():
            error = self.check["devices"][device]["error"] or text(lang, "silent")
            parts.append(
                f'<a class="ugRow" href="?detail={esc(device)}"><b>{esc(device)}</b>'
                f"<span>{esc(error)}</span></a>"
            )
        waiting = self.waiting_names()
        if 0 < len(waiting) <= WAITING_NAMES:
            names = text(lang, "waiting", names=", ".join(waiting))
            parts.append(f'<div class="ugNote">{esc(names)}</div>')
        buttons = "".join(
            f'<button type="button" class="{"ugMain" if i == 0 else ""}"'
            f' data-cmd="{cmd}" data-confirm="{esc(question)}">{esc(label)}</button>'
            for i, (cmd, label, question) in enumerate(self.page_buttons())
        )
        parts.append(f'<div class="ugButtons">{buttons}</div>')
        return "".join(parts)

    def waiting_names(self):
        if self.check is None:
            return []
        return sorted(
            n for n, d in self.check["devices"].items() if d["status"] == watch.WAITING
        )

    def page(self):
        name = html.escape(self.hash["NAME"])
        # FHEMWEB keeps the hidden readings up to date: they tell the page when
        # to load its content again
        signals = "".join(
            f'<span hidden informId="{name}-{reading}"></span>'
            for reading in ("state", "result", "devices_ok")
        )
        return (
            f'{PAGE_STYLE}<div class="ugPage" data-dev="{name}">{signals}'
            f'<div class="ugBody">{self.page_content()}</div></div>{PAGE_SCRIPT}'
        )
