"""habits: learns what users switch by hand and suggests it as automation.

FHEM sends every set command with who issued it (fhempy_setSetRecorder in
10_fhempy.pm) and the events of all devices (fhempy_setEventRecorder). The
learner (miner.py) finds trigger -> action rules and the conditions they
need (conditions.py). After min_streak times in a row the module suggests
the rule in FHEM, set accept creates a notify (or at for times of day)
which then switches automatically, also when fhempy is not running."""

import asyncio
import functools
import glob
import html
import json
from urllib.parse import quote
import math
import os
import re
import time

from .. import fhem, generic, utils
from ..core import memory, notify
from ..fhem_modules import UPDATE_HINT
from ..timeline import classify, running
from . import importer
from . import miner as miner_mod
from .miner import Miner
from .model import importance, probability
from .store import Store

# new values of the time series are written to the database this often
# every write costs the SD card about 70 kB, no matter how few values it has
FLUSH_INTERVAL = 300
# the learned rules (up to some MB), not too often on SD cards
SAVE_INTERVAL = 6 * 3600
# suggestions listed in the notification
NOTIFY_SUGGESTIONS = 3
# readings candidates and suggestions are updated at least this often
COUNTERS_INTERVAL = 60
# fhempy modules people use to switch devices, their set commands are user
# actions (FHEMPYTYPE)
USER_MODULES = "dashboard,matter_bridge,mcp_server"
# devices people switch, by genericDeviceType
ACTUATOR_TYPES = {
    "light",
    "switch",
    "outlet",
    "blind",
    "shutter",
    "dimmer",
    "fan",
    "media",
    "lock",
    "scene",
    "valve",
}
# sensors are never switched by people, even if FHEM can set them (dummy)
SENSOR_TYPES = {
    "motion",
    "contact",
    "sensor",
    "window",
    "door",
    "smoke",
    "water",
    "presence",
    "temperature",
    "humidity",
    "button",
}
# automations and infrastructure, their changes are never triggers
AUTOMATION_TYPES = (
    classify.TECH_TYPES
    - {"Weather", "PROPLANTA", "Twilight", "Astro", "dewpoint", "Calendar"}
) | {"WeekdayTimer", "Heating_Control", "THRESHOLD", "LightScene", "structure"}
SKIP_EVENTS = f"^[^:]+:(?i:{classify.TECH_READINGS}): "
# automations whose definitions name the devices they switch
DEFINED_AUTOMATIONS = (
    "notify",
    "DOIF",
    "at",
    "watchdog",
    "WeekdayTimer",
    "Heating_Control",
    "THRESHOLD",
    "sequence",
)
AUTOMATION_DEFS = (
    "do { my %r; foreach my $d (keys %defs) { my $h = $defs{$d}; "
    "next if ($h->{TEMPORARY} || !defined($h->{DEF}) || IsDisabled($d)); "
    "next if (($h->{TYPE} // '') !~ /^("
    + "|".join(DEFINED_AUTOMATIONS)
    + ")$/); $r{$d} = $h->{DEF}; } \\%r }"
)
ROOM = "Habits"

TEXTS = {
    "EN": {
        "if": "When",
        "edit": "edit",
        "draft_title": "Habit {n}",
        "no_automation": "{name} doesn't exist",
        "idle": "When {sensor} reports no {value} for {minutes} minutes, then: "
        "{command}. {hits}x left the room and switched off, would have "
        "switched off too early {wrong}x while someone was there.",
        "then": "then",
        "at": "Every day at",
        "and": "and",
        "only": "only if",
        "dark": "it is dark",
        "bright": "it is bright",
        "weekend": "it is the weekend",
        "workday": "it is a workday",
        "before": "before",
        "after": "after",
        "stats": "{streak}x in a row right, hit rate {rate} %, {lift}x more often "
        "than by chance",
        "learning": "learning",
        "suggestions": "{n} suggestion(s)",
        "none": "No suggestions yet. habits learns from what you switch by hand.",
        "accept": "Accept",
        "reject": "Reject",
        "details": "Details",
        "accepted": "Created {name}: it switches automatically from now on.",
        "rejected": "Suggestion {n} won't come again.",
        "unknown": "Unknown suggestion {n}",
        "title": "Suggested automations",
        "not": "not",
        "linked": "linked values",
        "model": "depends on {n} values: {top}",
        "decided": "{name}: {p} % for set {device} {command}, {result}",
        "switched": "switched",
        "not_switched": "not switched",
        "busy": "habits is still learning from the history, try again later",
        "computing": "habits is still computing this, ask again in a few seconds",
        "computing_linked": "(linked values of the best candidates are being "
        "computed, ask again in a minute)",
        "importing": "learning from the history: {percent} % (day {day} of "
        "{days}, {phase}{left})",
        "reading": "reading the logs",
        "replaying": "replaying",
        "evaluating": "evaluating",
        "time_left": ", about {minutes} min left",
        "imported": "learned from {n} logged events of {days} days",
        "no_twin": "{reading} is no twin (see get twins)",
        "no_twins": "No twins found (no device appears twice).",
        "summary": "{actions} user actions, last: {last}. {rules} candidates, "
        "{once} of them seen once so far (shown from 2 hits on). {scenes} "
        "scenes (4 or more devices within seconds) not learned.",
    },
    "DE": {
        "if": "Wenn",
        "edit": "bearbeiten",
        "draft_title": "Gewohnheit {n}",
        "no_automation": "{name} gibt es nicht",
        "idle": "Wenn {sensor} {minutes} Minuten lang kein {value} meldet, "
        "dann: {command}. {hits}x beim Verlassen ausgeschaltet, hätte {wrong}x "
        "zu früh ausgeschaltet, während jemand da war.",
        "then": "dann",
        "at": "Jeden Tag um",
        "and": "und",
        "only": "nur wenn",
        "dark": "es dunkel ist",
        "bright": "es hell ist",
        "weekend": "Wochenende ist",
        "workday": "ein Werktag ist",
        "before": "vor",
        "after": "nach",
        "stats": "{streak}x hintereinander richtig, Trefferquote {rate} %, "
        "{lift}x häufiger als zufällig",
        "learning": "lernt",
        "suggestions": "{n} Vorschlag/Vorschläge",
        "none": "Noch keine Vorschläge. habits lernt aus dem, was du von Hand "
        "schaltest.",
        "accept": "Annehmen",
        "reject": "Ablehnen",
        "details": "Details",
        "accepted": "{name} angelegt: ab jetzt wird automatisch geschaltet.",
        "rejected": "Vorschlag {n} kommt nicht wieder.",
        "unknown": "Unbekannter Vorschlag {n}",
        "title": "Vorgeschlagene Automatismen",
        "not": "nicht",
        "linked": "verknüpfte Werte",
        "model": "hängt von {n} Werten ab: {top}",
        "decided": "{name}: {p} % für set {device} {command}, {result}",
        "switched": "geschaltet",
        "not_switched": "nicht geschaltet",
        "busy": "habits lernt noch aus der Historie, bitte später nochmal",
        "computing": "habits rechnet noch, bitte in ein paar Sekunden nochmal fragen",
        "computing_linked": "(verknüpfte Werte der besten Kandidaten werden "
        "berechnet, bitte in einer Minute nochmal fragen)",
        "importing": "lernt aus der Historie: {percent} % (Tag {day} von "
        "{days}, {phase}{left})",
        "reading": "liest die Logs",
        "replaying": "spielt nach",
        "evaluating": "wertet aus",
        "time_left": ", noch etwa {minutes} min",
        "imported": "aus {n} protokollierten Events von {days} Tagen gelernt",
        "no_twin": "{reading} ist kein Zwilling (siehe get twins)",
        "no_twins": "Keine Zwillinge gefunden (kein Gerät ist doppelt da).",
        "summary": "{actions} Benutzeraktionen, zuletzt: {last}. {rules} "
        "Kandidaten, davon {once} bisher einmal gesehen (angezeigt ab 2 Treffern). "
        "{scenes} Szenen (4 oder mehr Geräte in Sekunden) nicht gelernt.",
    },
}


def _hhmm(minutes):
    minutes = int(round(minutes)) % 1440
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _perl_dq(text):
    """content of a Perl double quoted string"""
    return re.sub(r'([\\"$@])', r"\\\1", str(text))


def _perl_part(condition):
    name, op, value = condition["f"], condition["op"], condition["v"]
    if name == "@dark":
        dark = (value == "yes") == (op == "==")
        return "!isday()" if dark else "isday()"
    if name == "@weekend":
        weekend = (value == "yes") == (op == "==")
        return "$we" if weekend else "!$we"
    if name == "@time":
        # <= 17:29 is before 17:30, > 17:29 from 17:30
        limit = _hhmm(value + 1)
        return f'$hms lt "{limit}"' if op == "<=" else f'$hms ge "{limit}"'
    device, _, reading = name.partition(":")
    device, reading = _perl_dq(device), _perl_dq(reading)
    if op in ("<=", ">"):
        default = "1e9" if op == "<=" else "-1e9"
        return f'ReadingsNum("{device}","{reading}",{default}) {op} {value:g}'
    perl_op = "eq" if op == "==" else "ne"
    return f'ReadingsVal("{device}","{reading}","") {perl_op} "{_perl_dq(value)}"'


def perl_condition(conditions):
    """Perl expression of learned conditions for notify/at"""
    return " && ".join(_perl_part(c) for c in conditions)


def _doif_reading(device, reading, check=False):
    mark = "?" if check else ""
    if reading == "state":
        return f"[{mark}{device}]"
    return f"[{mark}{device}:{reading}]"


def _doif_value(value):
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _doif_condition(condition):
    """a learned condition as DOIF condition (only checked, no trigger)"""
    name, op, value = condition["f"], condition["op"], condition["v"]
    if name == "@dark":
        dark = (value == "yes") == (op == "==")
        return "[?{sunset()}-{sunrise()}]" if dark else "[?{sunrise()}-{sunset()}]"
    if name == "@weekend":
        weekend = (value == "yes") == (op == "==")
        return "$we" if weekend else "!$we"
    if name == "@time":
        limit = _hhmm(value + 1)
        return f"[?00:00-{limit}]" if op == "<=" else f"[?{limit}-23:59]"
    device, _, reading = name.partition(":")
    left = _doif_reading(device, reading, check=True)
    if op in ("<=", ">"):
        return f"{left} {op} {value:g}"
    return f"{left} {'eq' if op == '==' else 'ne'} {_doif_value(value)}"


def doif_draft(rule):
    """DOIF definition and attributes of a suggestion, to be changed in the
    automations editor before it is saved; None for a rule with a model
    over many values (only habits can decide it)"""
    if rule.model:
        return None
    device, command = rule.action
    action = f"(set {device} {command})"
    attrs = {}
    if rule.kind == "time":
        trigger = f"[{_hhmm(rule.trigger[1])}]"
    elif rule.kind == "idle":
        # every report starts the waiting time again
        trig_dev, reading, value = rule.trigger
        event = value if reading == "state" else f"{reading}: {value}"
        pattern = re.escape(event).replace("\\ ", " ")
        trigger = f'["^{re.escape(trig_dev)}$:^{pattern}$"]'
        attrs["wait"] = str((rule.minutes or [10])[0] * 60)
        attrs["do"] = "always resetwait"
    else:
        trig_dev, reading, value = rule.trigger
        trigger = f"{_doif_reading(trig_dev, reading)} eq {_doif_value(value)}"
    parts = [trigger] + [_doif_condition(c) for c in rule.conditions or []]
    return {"def": f"({' and '.join(parts)}) {action}", "attrs": attrs}


def notify_regexp(trigger):
    """notify regexp of the event device:reading: value"""
    device, reading, value = trigger
    escaped = re.escape(value).replace("\\ ", ".")
    if reading == "state":
        return f"{device}:{escaped}"
    return f"{device}:{re.escape(reading)}:.{escaped}"


def definition(rule, name, own="habits"):
    """FHEM define of an accepted rule (notify for events, at for times). A
    rule with a model over many values asks habits (set <own> decide), the
    model can't be written as condition."""
    device, command = rule.action
    command_text = f"set {device} {command}"
    condition = perl_condition(rule.conditions)
    if rule.model:
        command_text = f"set {own} decide {name}"
    elif condition:
        command_text = f'{{if ({condition}) {{fhem("{_perl_dq(command_text)}")}}}}'
    if rule.kind == "time":
        return f"{name} at *{_hhmm(rule.trigger[1])}:00 {command_text}"
    if rule.kind == "idle":
        # every report of the sensor starts the time again
        minutes = (rule.minutes or [10])[0]
        delay = f"{minutes // 60:02d}:{minutes % 60:02d}:00"
        return (
            f"{name} notify {notify_regexp(rule.trigger)} "
            f"defmod {name}_timer at +{delay} {command_text}"
        )
    return f"{name} notify {notify_regexp(rule.trigger)} {command_text}"


class _Progress:
    """state while the history is replayed: percent and time left, at most
    every PROGRESS_SECONDS"""

    def __init__(self, module, days):
        self.module = module
        self.days = days
        self.started = time.monotonic()
        self.shown = 0.0

    async def show(self, day, part, phase, force=False):
        now = time.monotonic()
        if not force and now - self.shown < PROGRESS_SECONDS:
            return
        self.shown = now
        done = (day + part) / self.days
        elapsed = now - self.started
        if done > 0.01 and elapsed > 10:
            left = self.module.text(
                "time_left", minutes=max(1, round(elapsed / done * (1 - done) / 60))
            )
        else:
            left = ""
        await fhem.readingsSingleUpdate(
            self.module.hash,
            "state",
            self.module.text(
                "importing",
                percent=int(done * 100),
                day=day + 1,
                days=self.days,
                phase=self.module.text(phase),
                left=left,
            ),
            1,
        )


# seconds between two updates of the progress
PROGRESS_SECONDS = 5
# replayed events between two breaks for the other modules
REPLAY_CHUNK = 200
# FHEM waits 3 s for the answer of a get: a longer analysis goes on and the
# next get within ANSWER_KEEP seconds after it finished returns its result
ANSWER_SECONDS = 2.0
ANSWER_KEEP = 120
# values of observations read from the history between two breaks
CONTEXT_STEP = 10
# candidates whose linked values are computed in the background
CANDIDATE_DETAILS = 5
# the device of the automations editor (doif_editor), "" without
EDITOR_DEVICE = (
    "(grep { ($defs{$_}{FHEMPYTYPE} // '') eq 'doif_editor' } sort keys %defs)[0] // ''"
)
# FileLog patterns and current files, DbLog devices: one line each
HISTORY_SOURCES = (
    "do { require File::Spec; my $l = AttrVal('global', 'logdir', './log'); "
    "join(\"\\n\", (map { my $d = $defs{$_}; my $p = (split(' ', $d->{DEF} // ''))[0]"
    " // ''; $p =~ s/%L/$l/g; join(\"\\t\", 'FileLog', File::Spec->rel2abs($p), "
    "File::Spec->rel2abs($d->{currentlogfile} // $p)) } grep { $defs{$_} } "
    "devspec2array('TYPE=FileLog')), (map { \"DbLog\\t$_\" } grep { $defs{$_} } "
    "devspec2array('TYPE=DbLog'))) }"
)


def _device_values(values):
    """TYPE, genericDeviceType, FHEMPYTYPE, alias, set commands and rooms
    of fhempy_habitsDevices; older 10_fhempy.pm send no rooms"""
    try:
        dev_type, generic_type, fhempy_type, alias, sets, *rest = values
    except (TypeError, ValueError):
        return None
    rooms = str(rest[0] or "") if rest else ""
    rooms = [room.strip() for room in rooms.split(",") if room.strip()]
    return dev_type, generic_type, fhempy_type, alias, sets, rooms


class habits(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.miner = Miner()
        # the analysis takes up to seconds on a Pi, the event loop goes on
        self.miner.background = True
        # open suggestions of the last notification (None: none sent yet)
        self._notified = None
        self._stopping = False
        self._timer = None
        self._dirty = False
        self._store = None
        self._shown_actions = None
        self._counters_updated = 0.0
        self._write_lock = asyncio.Lock()
        self._evaluation = None
        self._sun = {}
        self._aliases = {}
        self._fhempy_types = {}
        self._lang = "EN"
        self._ignore_re = None
        self._loaded = False
        self._loading = False
        # live records while the history is replayed
        self._importing = None
        # name of a get -> (task computing its answer, time it finished)
        self._answers = {}
        # rule key -> (number of observations, analysis with linked values)
        self._details = {}
        self._details_task = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_set_config(
            {
                "accept": {
                    "args": ["suggestion"],
                    "params": {"suggestion": {"format": "int"}},
                    "help": "Create the suggested automation (notify or at), it "
                    "switches automatically from now on.",
                },
                "adopted": {
                    "args": ["suggestion", "automation"],
                    "params": {"suggestion": {"format": "int"}},
                    "help": "The suggestion was saved as automation (e.g. "
                    "changed in the automations editor): it counts as "
                    "accepted.",
                },
                "reject": {
                    "args": ["suggestion"],
                    "params": {"suggestion": {"format": "int"}},
                    "help": "Never suggest this automation again.",
                },
                "decide": {
                    "args": ["automation"],
                    "help": "Used by the automations which depend on many "
                    "values: habits decides with the model whether to switch "
                    "now.",
                },
                "import_history": {
                    "args": ["days"],
                    "params": {
                        "days": {"default": importer.DAYS, "format": "int"},
                    },
                    "help": "Forget what was learned and learn again from the "
                    "events FHEM logged (timeline module, FileLog, DbLog) of "
                    "the last days. Done once automatically after define.",
                },
                "separate": {
                    "args": ["reading"],
                    "help": "device:reading of get twins: they are no twins, "
                    "learn them separately again.",
                },
                "reset": {
                    "help": "Forget everything learned (rejected suggestions "
                    "stay rejected).",
                },
            }
        )
        await self.set_get_config(
            {
                "suggestions": {"help": "All suggestions as text."},
                "rule": {
                    "args": ["suggestion"],
                    "params": {"suggestion": {"format": "int"}},
                    "help": "Statistics of a suggestion: hits, misses, hit "
                    "rate with Wilson interval, lift, p-value and how strongly "
                    "each context value (lux, temperature, weather, presence, "
                    "time, ...) is linked with it (information gain).",
                },
                "candidates": {
                    "help": "The best candidates which are still learned.",
                },
                "draft": {
                    "args": ["suggestion"],
                    "params": {"suggestion": {"format": "int"}},
                    "help": "A suggestion as DOIF (JSON with def and attrs), "
                    "the automations editor opens it to be changed before it "
                    "is saved.",
                },
                "twins": {
                    "help": "Readings recognised as the same device twice "
                    "(e.g. one lamp in two integrations): habits learns only "
                    "at the first one.",
                },
            }
        )
        await self.set_attr_config(
            {
                "window": {
                    "default": miner_mod.WINDOW,
                    "format": "int",
                    "help": "Seconds between trigger (e.g. motion) and the "
                    "action of the user which still belong together.",
                },
                "min_streak": {
                    "default": miner_mod.MIN_STREAK,
                    "format": "int",
                    "help": "Times in a row the automation must have been "
                    "right before it is suggested.",
                },
                "min_confidence": {
                    "default": int(miner_mod.MIN_CONFIDENCE * 100),
                    "format": "int",
                    "help": "Minimum hit rate in percent (recent observations "
                    "count more).",
                },
                "max_p_value": {
                    "default": miner_mod.MAX_P_VALUE,
                    "format": "float",
                    "help": "Highest probability that the hits are chance "
                    "(binomial test against how often you do the action "
                    "anyway).",
                },
                "physical": {
                    "default": 1,
                    "format": "int",
                    "options": "0,1",
                    "help": "Learn changes without set command too, e.g. wall "
                    "switches, buttons on the device or other apps (all "
                    "devices FHEM can switch the same way, except sensors).",
                },
                "user_modules": {
                    "default": USER_MODULES,
                    "help": "fhempy modules (comma separated) whose set "
                    "commands come from people, e.g. taps on the dashboard. "
                    "Set commands of all other fhempy modules are automations.",
                },
                "ignore_devices": {
                    "default": "",
                    "help": "Regexp of devices which are never learned.",
                },
                "automation_room": {
                    "default": ROOM,
                    "help": "Room of the automations created by accept.",
                },
                "push": {
                    "default": 1,
                    "format": "int",
                    "options": "0,1",
                    "help": "Send new suggestions to the phones of the fhempy "
                    "push module, if there is one.",
                },
            }
        )
        self.apply_settings()
        await fhem.readingsSingleUpdate(self.hash, "state", "starting", 1)
        self.create_async_task(self.run())

    async def Undefine(self, hash):
        self._stopping = True
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        fhem.unregister_recorder_listener(self.hash["NAME"], self.handle_records)
        for stop in (
            functools.partial(fhem.set_command_recorder, self.hash, False),
            functools.partial(fhem.setEventRecorder, self.hash, False),
        ):
            try:
                await stop()
            except Exception:
                self.logger.debug("Failed to stop the recorder", exc_info=True)
        await super().Undefine(hash)
        if self._loaded:
            await self.save()
        if self._store is not None:
            await utils.run_blocking(functools.partial(self._store.close))
            self._store = None

    # --- settings ---

    def apply_settings(self):
        m = self.miner
        m.window = max(5, int(self._attr_window))
        m.min_streak = max(2, int(self._attr_min_streak))
        m.min_confidence = min(1.0, max(0.1, int(self._attr_min_confidence) / 100))
        m.max_p_value = float(self._attr_max_p_value)
        m.physical = bool(int(self._attr_physical))
        try:
            self._ignore_re = (
                re.compile(self._attr_ignore_devices)
                if self._attr_ignore_devices
                else None
            )
        except re.error:
            self._ignore_re = None
        m.is_dark = self.is_dark

    def set_attr_window(self, hash):
        self.apply_settings()

    set_attr_min_streak = set_attr_window
    set_attr_min_confidence = set_attr_window
    set_attr_max_p_value = set_attr_window
    set_attr_physical = set_attr_window

    async def set_attr_ignore_devices(self, hash):
        self.apply_settings()
        if self._loaded:
            await self.load_devices()

    def text(self, key, **fields):
        # a text missing in one language must not break the caller
        texts = TEXTS.get(self._lang, TEXTS["EN"])
        return texts.get(key, TEXTS["EN"][key]).format(**fields)

    # --- start ---

    def path(self):
        return os.path.join(os.getcwd(), ".fhempy", "habits", f"{self.hash['NAME']}.db")

    async def _write(self, with_state):
        if self._store is None:
            # nothing to write to: don't keep the changes
            self.miner.history.take_changes()
            return
        async with self._write_lock:
            state = self.miner.to_json() if with_state else None
            history = self.miner.history
            cleared, inserted = history.take_changes()
            series = None
            if cleared or self._store.merge_due():
                series = history.snapshot()
            try:
                await utils.run_blocking(
                    functools.partial(self._store.write, inserted, state, series)
                )
            except Exception:
                # values which got lost are part of the next snapshot
                history.cleared = history.cleared or cleared
                raise
        if with_state:
            self._dirty = False

    async def save(self):
        """new values and the learned rules"""
        await self._write(True)

    async def flush(self):
        """only the new values of the time series"""
        await self._write(False)

    async def Get(self, hash, args, argsh):
        # the miner is loaded in a thread, reading it meanwhile could see
        # half loaded dicts
        if self._loading and len(args) > 1 and args[1] != "?":
            return self.text("busy")
        return await super().Get(hash, args, argsh)

    async def Set(self, hash, args, argsh):
        if self._loading and len(args) > 1 and args[1] != "?":
            return self.text("busy")
        return await super().Set(hash, args, argsh)

    def _load_miner(self, state, rows):
        self.miner.load(state)
        self.miner.load_history(rows)

    async def run(self):
        language = str(await fhem.AttrVal("global", "language", "EN")).upper()
        self._lang = "DE" if language == "DE" else "EN"
        state = None
        try:
            store = Store(self.path())
            await utils.run_blocking(functools.partial(store.open))
            self._store = store
            state, rows = await utils.run_blocking(functools.partial(store.load))
            state = state or None
            # building the model from the stored history blocked the event
            # loop (and FHEM) for seconds on a Raspberry Pi; nothing uses the
            # miner before _loaded is set
            self._loading = True
            try:
                await utils.run_blocking(
                    functools.partial(self._load_miner, state, rows)
                )
            finally:
                self._loading = False
            await self._free_memory()
        except Exception:
            self.logger.exception("Failed to load what habits learned, starting new")
        self._loaded = True
        # nothing learned yet: start with what FHEM already logged
        fresh = state is None and self._store is not None
        await self.load_devices()
        snapshot = await fhem.sendCommandHash(
            self.hash,
            "defined(&fhempy_habitsSnapshot) ? "
            f"fhempy_habitsSnapshot({fhem.perlString(SKIP_EVENTS)}) : {{}}",
        )
        if isinstance(snapshot, dict):
            own = self.hash["NAME"]
            snapshot.pop(own, None)
            self.miner.set_initial_state(snapshot, time.time())
        if self._stopping:
            return
        fhem.register_recorder_listener(
            self.hash["NAME"], self.handle_records, with_sets=True
        )
        result = await fhem.setEventRecorder(self.hash, True, SKIP_EVENTS)
        if result == "ok":
            result = await fhem.set_command_recorder(self.hash, True)
        if result == "old":
            await fhem.readingsSingleUpdate(
                self.hash,
                "state",
                f"FHEM update needed: {UPDATE_HINT}",
                1,
            )
            return
        if result != "ok":
            await fhem.readingsSingleUpdate(self.hash, "state", f"error: {result}", 1)
            return
        await self.update_readings()
        self.schedule()
        self.create_async_task(self.save_loop, restart=True)
        if fresh:
            self.create_async_task(self.import_history(importer.DAYS))

    async def save_loop(self):
        last_save = time.monotonic()
        while not self._stopping:
            await asyncio.sleep(FLUSH_INTERVAL)
            if self._stopping:
                return
            if self._importing is not None:
                # the history is replayed in another thread
                continue
            try:
                if self._dirty and time.monotonic() - last_save >= SAVE_INTERVAL:
                    last_save = time.monotonic()
                    await self.save()
                else:
                    await self.flush()
            except Exception:
                self.logger.exception("Failed to write what habits learned")

    async def load_devices(self, only=None):
        arg = fhem.perlString(only) if only else ""
        result = await fhem.sendCommandHash(
            self.hash,
            f"defined(&fhempy_habitsDevices) ? fhempy_habitsDevices({arg}) : {{}}",
        )
        if not isinstance(result, dict):
            return
        own = self.hash["NAME"]
        for device, values in result.items():
            parsed = _device_values(values)
            if parsed is None:
                continue
            dev_type, generic_type, fhempy_type, alias, sets, rooms = parsed
            ignored = bool(self._ignore_re and self._ignore_re.search(device))
            self.miner.device_info[device] = {
                "own": device == own or ignored,
                "automation": dev_type in AUTOMATION_TYPES
                or (dev_type == "fhempy" and fhempy_type in ("habits", "timeline")),
                "actuator": str(generic_type).lower() in ACTUATOR_TYPES,
                "sensor": str(generic_type).lower() in SENSOR_TYPES,
                "sets": str(sets or "").split(),
                "type": dev_type,
                "rooms": rooms,
            }
            self._fhempy_types[device] = fhempy_type if dev_type == "fhempy" else ""
            self._aliases[device] = alias or device
        self.miner.devices_loaded(full=not only)

    # --- history ---

    async def history_sources(self, since):
        """timeline databases, FileLog files and DbLog devices of FHEM"""
        timeline = glob.glob(os.path.join(os.getcwd(), ".fhempy", "timeline", "*.db"))
        if timeline:
            await running.flush()
            # the timeline module stores all events of FHEM, FileLog and
            # DbLog only a part of them (and big DbLog queries make FHEM wait)
            return timeline, [], []
        result = await fhem.sendCommandHash(
            self.hash,
            HISTORY_SOURCES,
        )
        patterns, dblogs = [], []
        for line in str(result or "").splitlines():
            parts = line.split("\t")
            if parts[0] == "FileLog" and len(parts) == 3:
                patterns.extend(parts[1:])
            elif parts[0] == "DbLog" and len(parts) == 2 and parts[1]:
                dblogs.append(parts[1])
        files = importer.filelog_files(patterns)
        return timeline, files, dblogs

    async def import_history(self, days):
        """replay the logged events of the last days"""
        if self._importing is not None:
            return
        self._importing = []
        m = self.miner
        timeline_source = filelog_source = None
        try:
            now = time.time()
            ranges = importer.days(now, max(1, int(days)))
            timeline, files, dblogs = await self.history_sources(ranges[0][0])
            timeline_source = await utils.run_blocking(
                functools.partial(importer.TimelineSource, timeline)
            )
            filelog_source = await utils.run_blocking(
                functools.partial(importer.FileLogSource, files, ranges[0][0])
            )
            await fhem.CommandDeleteReading(
                self.hash, f"{self.hash['NAME']} suggestion_.*"
            )
            m.start_replay(ranges[0][0])
            definitions = await fhem.sendCommandHash(self.hash, AUTOMATION_DEFS)
            m.set_automations(definitions if isinstance(definitions, dict) else {})
            total = 0
            progress = _Progress(self, len(ranges))
            for index, (start, end) in enumerate(ranges):
                if self._stopping:
                    return
                await progress.show(index, 0.0, "reading", force=True)
                began = time.monotonic()
                sources = [
                    await utils.run_blocking(
                        functools.partial(timeline_source.day, start, end)
                    ),
                    await utils.run_blocking(
                        functools.partial(filelog_source.day, start, end)
                    ),
                ]
                for name in dblogs:
                    rows = await fhem.sendCommandHash(
                        self.hash, importer.dblog_query(name, start, end)
                    )
                    sources.append(
                        filter(
                            None,
                            map(importer.parse_dblog_row, str(rows or "").splitlines()),
                        )
                    )
                events = await utils.run_blocking(
                    functools.partial(importer.merge, *sources)
                )
                total += len(events)
                read = time.monotonic()
                # nothing else changes what habits learned meanwhile (live
                # events wait in self._importing), FHEM doesn't have to wait
                status = {"part": 0.0, "phase": "replaying"}
                work = asyncio.ensure_future(
                    utils.run_blocking(
                        functools.partial(self._replay_day, events, end, status)
                    )
                )
                while not work.done():
                    await progress.show(index, status["part"], status["phase"])
                    await asyncio.wait({work}, timeout=PROGRESS_SECONDS)
                first, replayed = work.result()
                if self._stopping:
                    return
                self.logger.info(
                    f"History day {index + 1} of {len(ranges)}: {len(events)} "
                    f"events, read in {read - began:.1f} s, replayed in "
                    f"{replayed - read:.1f} s, {first} rules evaluated in "
                    f"{time.monotonic() - replayed:.1f} s"
                )
            await utils.run_blocking(functools.partial(m.finish_replay, time.time()))
            m.advance(time.time())
            self.logger.info(
                f"Learned from {total} logged events of {len(ranges)} days: "
                f"{m.user_actions} user actions, {m.automated_changes} changes "
                f"left out as done by {len(m.automations)} automations"
            )
            await fhem.readingsSingleUpdate(
                self.hash,
                "history",
                self.text("imported", n=total, days=len(ranges)),
                1,
            )
        except Exception:
            self.logger.exception("Failed to learn from the history")
        finally:
            for source in (timeline_source, filelog_source):
                if source is not None:
                    source.close()
            await self._after_import()
            await self._free_memory()

    def _replay_day(self, events, end, status):
        """runs in a worker thread: replays the events of one day, then
        evaluates the rules which got new observations; status gets the
        progress (share of the day, step)"""
        m = self.miner
        m.replay_day(events)
        for chunk in range(0, len(events), REPLAY_CHUNK):
            if self._stopping:
                return 0, time.monotonic()
            m.replay(events[chunk : chunk + REPLAY_CHUNK])
            # replaying is about 3/4 of a day, evaluating the rest
            status["part"] = 0.75 * chunk / max(1, len(events))
        replayed = time.monotonic()
        status["phase"] = "evaluating"
        left = first = len(m.deferred)
        while left and not self._stopping:
            left = m.evaluate_deferred(end)
            status["part"] = 0.75 + 0.25 * (1 - left / first)
        return first, replayed

    def busy(self):
        """text while the history is replayed in another thread: what
        habits learned must not be read or changed meanwhile"""
        if self._importing is None:
            return None
        return self.text("busy")

    async def _after_import(self):
        buffered, self._importing = self._importing or [], None
        snapshot = await fhem.sendCommandHash(
            self.hash,
            "defined(&fhempy_habitsSnapshot) ? "
            f"fhempy_habitsSnapshot({fhem.perlString(SKIP_EVENTS)}) : {{}}",
        )
        if isinstance(snapshot, dict):
            snapshot.pop(self.hash["NAME"], None)
            self.miner.set_initial_state(snapshot, time.time())
        # suggestions of the history: no push for each of them
        await self.process_suggestions(push=False)
        for records in buffered:
            await self.handle_records(*records)
        self._dirty = True
        await self.save()
        await self.update_readings()
        self.schedule()

    # --- sun ---

    def is_dark(self, timestamp):
        day = time.strftime("%Y-%m-%d", time.localtime(timestamp))
        sun = self._sun.get(day) or self._sun.get("last")
        if not sun:
            return None
        minute = miner_mod.minute_of_day(timestamp)
        return minute < sun[0] or minute >= sun[1]

    async def update_sun(self):
        day = time.strftime("%Y-%m-%d")
        if day in self._sun:
            return
        result = await fhem.sendCommandHash(
            self.hash,
            "defined(&sunrise_abs) ? sunrise_abs() . ',' . sunset_abs() : ''",
        )
        parts = str(result or "").split(",")
        try:
            rise, sunset = (int(p[:2]) * 60 + int(p[3:5]) for p in parts)
        except ValueError:
            return
        self._sun = {day: (rise, sunset), "last": (rise, sunset)}

    # --- records ---

    def is_user(self, source, detail):
        if source == "user":
            return True
        if source == "fhempy":
            modules = {m.strip() for m in str(self._attr_user_modules).split(",")}
            return self._fhempy_types.get(detail, "") in modules
        return False

    async def handle_records(self, events, skipped, sets):
        if self._stopping:
            return
        if self._importing is not None:
            self._importing.append((events, skipped, sets))
            return
        await self.update_sun()
        unknown = {e[1] for e in events} | {s[1] for s in sets}
        unknown -= set(self.miner.device_info)
        for device in unknown:
            await self.load_devices(device)
        records = [(s[0], 0, s) for s in sets] + [(e[0], 1, e) for e in events]
        records.sort(key=lambda item: (item[0], item[1]))
        m = self.miner
        for _, kind, record in records:
            if kind == 0:
                timestamp, device, args, source, detail = record[:5]
                if m.device_info.get(device, {}).get("own"):
                    continue
                m.handle_set(timestamp, device, args, self.is_user(source, detail))
            else:
                timestamp, device, reading, value = record
                m.handle_event(timestamp, device, reading, value)
        m.advance(time.time())
        self._dirty = True
        self.evaluate_rules()
        await self.process_suggestions()
        await self.update_counters()
        self.schedule()

    def evaluate_rules(self):
        """analyse the touched rules in the background, one after the other"""
        if not self.miner.has_evaluations():
            return
        if self._evaluation is None or self._evaluation.done():
            self._evaluation = self.create_async_task(self._evaluate_rules())

    async def _evaluate_rules(self):
        while not self._stopping and self._importing is None:
            job = self.miner.next_evaluation()
            if job is None:
                break
            group, rule = job
            try:
                analysis = await self._analyse(rule, False, True)
            except Exception:
                self.logger.exception(f"Failed to evaluate {rule.key}")
                continue
            self.miner.finish_evaluation(group, rule, analysis)
        await self._free_memory()
        await self.process_suggestions()

    async def _free_memory(self):
        """after an analysis or the start: both need a lot for a moment"""
        self.miner.forget_contexts()
        await utils.run_blocking(functools.partial(memory.trim))

    async def update_counters(self):
        """user actions right away, the number of candidates once a minute"""
        now = time.monotonic()
        if (
            self.miner.user_actions != self._shown_actions
            or now - self._counters_updated >= COUNTERS_INTERVAL
        ):
            self._shown_actions = self.miner.user_actions
            self._counters_updated = now
            await self.update_readings()

    def schedule(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._stopping:
            return
        now = time.time()
        deadline = self.miner.next_deadline(now)
        if deadline is None:
            return
        delay = min(max(deadline - now, 1.0), 6 * 3600)
        self._timer = asyncio.get_running_loop().call_later(delay, self._on_timer)

    def _on_timer(self):
        self._timer = None
        self.create_async_task(self.tick())

    async def tick(self):
        if self._stopping or self._importing is not None:
            # the history is replayed, it schedules again when it is done
            return
        await self.update_sun()
        self.miner.advance(time.time())
        self._dirty = True
        self.evaluate_rules()
        await self.process_suggestions()
        await self.update_counters()
        self.schedule()

    # --- suggestions ---

    async def process_suggestions(self, push=True):
        new = self.miner.new_suggestions
        self.miner.new_suggestions = []
        changed = False
        withdrawn, self.miner.withdrawn = self.miner.withdrawn, []
        for number in withdrawn:
            changed = True
            await fhem.CommandDeleteReading(
                self.hash, f"{self.hash['NAME']} suggestion_{number}"
            )
        for rule in new:
            covered = await self.covered_by(rule)
            if covered:
                self.logger.info(f"{rule.key} is already automated by {covered}")
                self.miner.cover(rule, covered)
                continue
            changed = True
            text = self.describe(rule)
            await fhem.readingsSingleUpdate(
                self.hash, f"suggestion_{rule.suggestion}", text, 1
            )
            if push and int(self._attr_push):
                await self.push(text)
        if new or changed:
            await self.update_readings()

    async def covered_by(self, rule):
        target = rule.action[0]
        if rule.kind == "time":
            args = f"'', '', {fhem.perlString(target)}, {fhem.perlString(_hhmm(rule.trigger[1]))}"
        else:
            device, reading, value = rule.trigger
            event = value if reading == "state" else f"{reading}: {value}"
            args = ", ".join(fhem.perlString(x) for x in (device, event, target))
        result = await fhem.sendCommandHash(
            self.hash,
            f"defined(&fhempy_habitsCovered) ? fhempy_habitsCovered({args}) : ''",
        )
        return str(result or "")

    async def push(self, text):
        exists = await fhem.sendCommandHash(
            self.hash,
            "(grep { ($defs{$_}{TYPE} // '') eq 'fhempy' && "
            "($defs{$_}{FHEMPYTYPE} // '') eq 'push' } keys %defs) ? 1 : 0",
        )
        if str(exists) != "1":
            return
        await fhem.sendCommandHash(
            self.hash, f"fhempy_push({fhem.perlString(text)}, 'habits')"
        )

    def alias(self, device):
        return self._aliases.get(device, device)

    def describe_condition(self, condition):
        name, op, value = condition["f"], condition["op"], condition["v"]
        if name == "@dark":
            dark = (value == "yes") == (op == "==")
            return self.text("dark" if dark else "bright")
        if name == "@weekend":
            weekend = (value == "yes") == (op == "==")
            return self.text("weekend" if weekend else "workday")
        if name == "@time":
            word = "before" if op == "<=" else "after"
            return f"{self.text(word)} {_hhmm(value + 1)}"
        device, _, reading = name.partition(":")
        label = self.alias(device) + ("" if reading == "state" else f" {reading}")
        symbol = {"<=": "≤", ">": ">", "==": "=", "!=": "≠"}[op]
        shown = f"{value:g}" if isinstance(value, float) else value
        return f"{label} {symbol} {shown}"

    def describe_value(self, item):
        """a value of the model with the direction it pushes to"""
        name = item["f"]
        if item["kind"] == "eq":
            text = self.describe_condition({"f": name, "op": "==", "v": item["v"]})
            return text if item["w"] > 0 else f"{self.text('not')} {text}"
        arrow = "↑" if item["w"] > 0 else "↓"
        if name == "@time":
            return f"{arrow} time"
        device, _, reading = name.partition(":")
        label = self.alias(device) + ("" if reading == "state" else f" {reading}")
        return f"{label} {arrow}"

    def describe_model(self, rule_model, limit=3):
        top = ", ".join(
            f"{self.describe_value(item)} {item['share']:.0%}"
            for item in importance(rule_model, limit)
        )
        return self.text("model", n=len(rule_model["features"]), top=top)

    def describe(self, rule, analysis=None):
        analysis = analysis or self.miner.analyse(rule)
        device, command = rule.action
        if rule.kind == "idle":
            return self._describe_idle(rule, analysis)
        if rule.kind == "time":
            text = f"{self.text('at')} {_hhmm(rule.trigger[1])}"
        else:
            trig_dev, reading, value = rule.trigger
            if reading == "state":
                text = f"{self.text('if')} {self.alias(trig_dev)} {value}"
            else:
                text = f"{self.text('if')} {self.alias(trig_dev)}: {reading} {value}"
        rule_model = analysis.get("model") or rule.model
        if rule_model:
            text += f" ({self.describe_model(rule_model)})"
        elif rule.conditions:
            text += (
                f" ({self.text('only')} "
                + f" {self.text('and')} ".join(
                    self.describe_condition(c) for c in rule.conditions
                )
                + ")"
            )
        text += f", {self.text('then')}: set {device} {command}. "
        lift = analysis["lift"]
        text += self.text(
            "stats",
            streak=analysis["streak"],
            rate=round(analysis["confidence"] * 100),
            lift="∞" if math.isinf(lift) else f"{lift:g}",
        )
        return text

    def _describe_idle(self, rule, analysis):
        trig_dev, reading, value = rule.trigger
        sensor = self.alias(trig_dev) + ("" if reading == "state" else f": {reading}")
        device, command = rule.action
        return self.text(
            "idle",
            sensor=sensor,
            value=value,
            minutes=analysis.get("minutes") or (rule.minutes or [10])[0],
            command=f"set {device} {command}",
            hits=analysis["hits"],
            wrong=analysis.get("wrong", 0),
        )

    async def update_readings(self):
        open_rules = [r for r in self.miner.suggestions() if r.status == "suggested"]
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "suggestions", len(open_rules)
        )
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "user_actions", self.miner.user_actions
        )
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "candidates", len(self.miner.rules)
        )
        if self.miner.last_action:
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "last_user_action", self.miner.last_action
            )
        state = (
            self.text("suggestions", n=len(open_rules))
            if open_rules
            else self.text("learning")
        )
        await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        await fhem.readingsEndUpdate(self.hash, 1)
        await self.notify_suggestions(open_rules)

    async def notify_suggestions(self, open_rules):
        """open suggestions in the notification center: one entry, back
        after dismiss when a new suggestion comes"""
        numbers = [r.suggestion for r in open_rules]
        if numbers == self._notified:
            return
        self._notified = numbers
        if not numbers:
            await notify.withdraw(self.hash, "suggestions")
            return
        name = self.hash["NAME"]
        n = len(numbers)
        if n == 1:
            title = {
                "DE": "Neue Automation vorgeschlagen",
                "EN": "New automation suggested",
            }
        else:
            title = {
                "DE": f"{n} Automationen vorgeschlagen",
                "EN": f"{n} automations suggested",
            }
        lines = [f"- {self.describe(r)}" for r in open_rules[:NOTIFY_SUGGESTIONS]]
        if n > NOTIFY_SUGGESTIONS:
            lines.append(f"- … +{n - NOTIFY_SUGGESTIONS}")
        actions = []
        if n == 1:
            number = numbers[0]
            actions = [
                notify.action(
                    {"DE": "Übernehmen", "EN": "Accept"}, f"set {name} accept {number}"
                ),
                notify.action(
                    {"DE": "Ablehnen", "EN": "Reject"}, f"set {name} reject {number}"
                ),
            ]
        actions.append(notify.link({"DE": "Ansehen", "EN": "Show"}, f"?detail={name}"))
        await notify.publish(
            self.hash,
            "suggestions",
            title,
            "\n".join(lines),
            level="info",
            revision=max(numbers),
            actions=actions,
        )

    # --- set / get ---

    def _rule(self, number):
        rule = self.miner.by_suggestion(int(number))
        if rule is None or rule.status != "suggested":
            return None
        return rule

    async def set_accept(self, hash, params):
        if self.busy():
            return self.busy()
        number = params["suggestion"]
        rule = self._rule(number)
        if rule is None:
            return self.text("unknown", n=number)
        own = self.hash["NAME"]
        name = f"{own}_{number}"
        exists = await fhem.sendCommandHash(
            self.hash, f"defined($defs{{{fhem.perlString(name)}}}) ? 1 : 0"
        )
        if str(exists) == "1":
            name = f"{own}_{number}_{int(time.time())}"
        result = await fhem.CommandDefine(self.hash, definition(rule, name, own))
        if result:
            return str(result)
        text = self.describe(rule)
        await fhem.CommandAttr(self.hash, f"{name} room {self._attr_automation_room}")
        await fhem.CommandAttr(self.hash, f"{name} comment {own}: {text}")
        self.miner.accept(rule, name)
        rule.suggestion = None
        await fhem.CommandDeleteReading(self.hash, f"{own} suggestion_{number}")
        self._dirty = True
        await self.save()
        await self.update_readings()
        return self.text("accepted", name=name)

    async def get_draft(self, hash, params):
        if self.busy():
            return self.busy()
        number = params["suggestion"]
        rule = self._rule(number)
        if rule is None:
            return json.dumps({"error": self.text("unknown", n=number)})
        draft = doif_draft(rule)
        own = self.hash["NAME"]
        data = {
            "device": own,
            "n": int(number),
            "title": self.text("draft_title", n=number),
            "comment": f"{own}: {self.describe(rule)}",
            "editable": draft is not None,
        }
        if draft is not None:
            data.update(draft)
        return json.dumps(data)

    async def set_adopted(self, hash, params):
        if self.busy():
            return self.busy()
        number = params["suggestion"]
        rule = self._rule(number)
        if rule is None:
            return self.text("unknown", n=number)
        name = str(params.get("automation") or "").strip()
        exists = await fhem.sendCommandHash(
            self.hash, f"defined($defs{{{fhem.perlString(name)}}}) ? 1 : 0"
        )
        if not name or str(exists) != "1":
            return self.text("no_automation", name=name)
        self.miner.accept(rule, name)
        rule.suggestion = None
        await fhem.CommandDeleteReading(
            self.hash, f"{self.hash['NAME']} suggestion_{number}"
        )
        self._dirty = True
        await self.save()
        await self.update_readings()
        return self.text("accepted", name=name)

    async def set_reject(self, hash, params):
        if self.busy():
            return self.busy()
        number = params["suggestion"]
        rule = self._rule(number)
        if rule is None:
            return self.text("unknown", n=number)
        self.miner.reject(rule)
        await fhem.CommandDeleteReading(
            self.hash, f"{self.hash['NAME']} suggestion_{number}"
        )
        self._dirty = True
        await self.save()
        await self.update_readings()
        return self.text("rejected", n=number)

    async def set_decide(self, hash, params):
        """an automation with a model over many values was triggered: switch
        if the model says the user would do it now"""
        if self.busy():
            return self.busy()
        name = params["automation"]
        rule = next(
            (
                r
                for r in self.miner.rules.values()
                if r.status == "accepted" and r.accepted == name and r.model
            ),
            None,
        )
        if rule is None:
            return f"{name} is no automation of {self.hash['NAME']}"
        device, command = rule.action
        chance = probability(rule.model, self.miner.context(time.time()))
        switch = chance >= rule.model.get("threshold", 0.5) and not self.miner.in_state(
            rule.action
        )
        if switch:
            await fhem.sendCommandHash(
                self.hash,
                f"CommandSet(undef, {fhem.perlString(f'{device} {command}')})",
            )
        text = self.text(
            "decided",
            name=name,
            p=round(chance * 100),
            device=device,
            command=command,
            result=self.text("switched" if switch else "not_switched"),
        )
        await fhem.readingsSingleUpdate(self.hash, "last_decision", text, 1)
        return ""

    async def set_import_history(self, hash, params):
        if self._importing is not None:
            return self.text("busy")
        self.create_async_task(self.import_history(params.get("days", importer.DAYS)))
        return ""

    async def set_separate(self, hash, params):
        if self.busy():
            return self.busy()
        reading = params["reading"]
        if not self.miner.twins.split(reading):
            return self.text("no_twin", reading=reading)
        self._dirty = True
        await self.save()
        return ""

    def get_twins(self, hash, params):
        if self.busy():
            return self.busy()
        twins = sorted(self.miner.twins.twins.items(), key=lambda item: item[1])
        lines = [f"{goes} = {stays}" for goes, stays in twins]
        return "\n".join(lines) or self.text("no_twins")

    async def set_reset(self, hash, params):
        if self._importing is not None:
            return self.text("busy")
        self.miner.reset()
        await fhem.CommandDeleteReading(self.hash, f"{self.hash['NAME']} suggestion_.*")
        self._dirty = True
        await self.save()
        await self.update_readings()
        return ""

    def get_suggestions(self, hash, params):
        if self.busy():
            return self.busy()
        lines = [
            f"{r.suggestion}: {self.describe(r)}"
            for r in self.miner.suggestions()
            if r.status == "suggested"
        ]
        return "\n".join(lines) or self.text("none")

    def _analysis_text(self, rule, analysis):
        low, high = analysis["wilson"]
        delay = analysis["delay"]
        lines = [
            self.describe(rule, analysis),
            "",
            "definition: "
            + definition(
                rule, f"{self.hash['NAME']}_{rule.suggestion}", self.hash["NAME"]
            ),
            f"status: {rule.status}",
            f"hits/observations (condition): {analysis['hits']}/{analysis['total']}",
            f"hits/observations (all): {analysis['all_hits']}/{analysis['all_total']}",
            f"hit rate: {analysis['confidence']:.0%} "
            f"(95% Wilson interval {low:.0%}-{high:.0%})",
            f"chance of the action anyway: {analysis['chance']:.4f}, lift "
            f"{analysis['lift']}, p-value {analysis['p_value']:.2g}",
            f"coverage of the action: {analysis['coverage']:.0%}",
        ]
        if delay is not None:
            lines.append(f"median delay: {delay:g} s")
        rule_model = analysis.get("model") or rule.model
        if rule_model:
            lines.append("")
            lines.append(
                f"model over {len(rule_model['features'])} values (share of "
                "the decision, weight of the standardized value):"
            )
            for item in importance(rule_model):
                lines.append(
                    f"  {item['share']:.0%}  {self.describe_value(item)}"
                    f"  (w={item['w']:+.2f})"
                )
        if analysis["dependencies"]:
            lines.append("")
            lines.append("dependency on context values (information gain):")
            for dep in analysis["dependencies"]:
                lines.append(
                    f"  {dep['strength']:.0%}  {self.describe_condition(dep)}"
                    f"  ({dep['gain']:.2f} bit)"
                )
        return "\n".join(lines)

    async def _analyse(self, rule, details, fit):
        """analysis of a rule in a worker thread: the statistics of all
        values take seconds on a Pi, FHEM must not wait meanwhile. The
        values of the observations are read from the history in small
        steps, other events are handled in between."""
        copied = Miner.copy_rule(rule)
        observations = []
        for index, (_, outcome, at) in enumerate(copied.observations):
            observations.append((outcome, self.miner.context(at)))
            if index % CONTEXT_STEP == CONTEXT_STEP - 1:
                await asyncio.sleep(0)
        return await utils.run_blocking(
            functools.partial(
                self.miner.analyse,
                copied,
                time.time(),
                details,
                observations,
                fit,
            )
        )

    async def _answer(self, name, compute):
        """FHEM waits ANSWER_SECONDS for the answer of a get, with thousands
        of readings the analysis takes longer: it goes on and the next get
        returns its result"""
        task, finished = self._answers.get(name, (None, 0.0))
        if task is None or (task.done() and time.monotonic() - finished > ANSWER_KEEP):
            task = asyncio.ensure_future(compute())
            self._answers[name] = (task, 0.0)

            def done(task, name=name):
                if self._answers.get(name, (None,))[0] is task:
                    self._answers[name] = (task, time.monotonic())

            task.add_done_callback(done)
        await asyncio.wait({task}, timeout=ANSWER_SECONDS)
        if not task.done():
            return self.text("computing")
        if task.exception() is not None:
            self._answers.pop(name, None)
            self.logger.error(f"get {name} failed", exc_info=task.exception())
            return f"error: {task.exception()}"
        return task.result()

    async def get_rule(self, hash, params):
        if self.busy():
            return self.busy()
        rule = self.miner.by_suggestion(int(params["suggestion"]))
        if rule is None:
            return self.text("unknown", n=params["suggestion"])

        async def compute():
            analysis = await self._analyse(rule, True, True)
            await self._free_memory()
            return self._analysis_text(rule, analysis)

        return await self._answer(f"rule {rule.key}", compute)

    async def get_candidates(self, hash, params):
        """answers right away with the statistics of each candidate; the
        linked values of the best ones need the statistics of all values
        (seconds per rule on a Pi, longer than FHEM waits): they are
        computed in the background and shown from the next get on"""
        if self.busy():
            return self.busy()
        rules = [
            r
            for r in self.miner.rules.values()
            if r.status in ("candidate", "redundant")
        ]
        scored = []
        once = 0
        for rule in rules:
            hits = rule.observations.hits
            if hits >= 2:
                scored.append((hits, rule))
            else:
                once += 1
        scored.sort(key=lambda item: -item[0])
        lines = [
            self.text(
                "summary",
                actions=self.miner.user_actions,
                last=self.miner.last_action or "-",
                rules=len(rules),
                once=once,
                scenes=self.miner.scenes,
            )
        ]
        missing = []
        now = time.time()
        for index, (_, rule) in enumerate(scored[:15]):
            detail = self._details.get(rule.key)
            if detail is not None and detail[0] == len(rule.observations):
                analysis = detail[1]
            else:
                analysis = self.miner.quick_analysis(rule, now)
                if index < CANDIDATE_DETAILS:
                    missing.append(rule)
            lines.append(self._candidate_line(rule, analysis))
        if missing:
            if self._details_task is None or self._details_task.done():
                self._details_task = self.create_async_task(
                    self._compute_details(missing)
                )
            lines.append(self.text("computing_linked"))
        return "\n".join(lines)

    def _candidate_line(self, rule, analysis):
        rule_conditions = rule.conditions
        rule.conditions = analysis["conditions"]
        try:
            line = (
                f"[{rule.status}] {self.describe(rule, analysis)} "
                f"(p={analysis['p_value']:.2g})"
            )
        finally:
            rule.conditions = rule_conditions
        if not analysis["model"] and analysis["dependencies"]:
            texts = {
                self.describe_condition(dep): dep["strength"]
                for dep in reversed(analysis["dependencies"])
            }
            linked = ", ".join(
                f"{text} {strength:.0%}"
                for text, strength in sorted(texts.items(), key=lambda t: -t[1])[:3]
            )
            line += f" {self.text('linked')}: {linked}"
        return line

    async def _compute_details(self, rules):
        for rule in rules:
            if self._stopping or self.busy():
                return
            if rule.key not in self.miner.rules:
                continue
            count = len(rule.observations)
            # no new model fits here: they come with the next user action
            analysis = await self._analyse(rule, True, False)
            self._details[rule.key] = (count, analysis)
        await self._free_memory()
        if len(self._details) > 200:
            # only the latest ones
            for key in list(self._details)[:-100]:
                del self._details[key]

    # --- detail page ---

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        if self.busy():
            return f"<div>{html.escape(self.busy())}</div><br>" + str(detail or "")
        editor = await fhem.sendCommandHash(self.hash, EDITOR_DEVICE)
        return self.suggestions_html(str(editor or "")) + str(detail or "")

    def suggestions_html(self, editor=""):
        """editor: a device of the automations editor, the suggestions can be
        changed there before they are saved"""
        name = self.hash["NAME"]
        rows = []
        for rule in self.miner.suggestions():
            if rule.status != "suggested":
                continue
            number = rule.suggestion
            buttons = []
            for command, label in (("accept", "accept"), ("reject", "reject")):
                cmd = html.escape(json.dumps(f"set {name} {command} {number}"))
                buttons.append(
                    f'<button class="fhemButton" onclick=\'FW_cmd(FW_root+"?cmd="+'
                    f'encodeURIComponent({cmd})+"&XHR=1",function(r){{'
                    f"if(r)FW_okDialog(r);setTimeout(function(){{location.reload()}},500)}})'>"
                    f"{html.escape(self.text(label))}</button>"
                )
            if editor and not rule.model:
                url = json.dumps(
                    f"?detail={quote(editor)}#habit={quote(name)}:{number}"
                )
                buttons.insert(
                    0,
                    f'<button class="fhemButton" onclick=\'location.href=FW_root+'
                    f"{html.escape(url)}'>{html.escape(self.text('edit'))}</button>",
                )
            rows.append(
                f"<tr><td>{number}</td><td>{html.escape(self.describe(rule))}</td>"
                f"<td style='white-space:nowrap'>{' '.join(buttons)}</td></tr>"
            )
        body = "".join(rows) or (f"<tr><td>{html.escape(self.text('none'))}</td></tr>")
        return (
            f"<div class='makeTable wide'><span class='mkTitle'>"
            f"{html.escape(self.text('title'))}</span>"
            f"<table class='block wide'>{body}</table></div><br>"
        )
