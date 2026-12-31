"""Timeline: records the events of all FHEM devices and shows on the detail
page what happened, as readable story per day (e.g. during the holidays).

FHEM sends the events once per second (fhempy_setEventRecorder in
10_fhempy.pm), they are classified (classify.py), stored in SQLite (store.py)
and summarized when the page asks for them (story.py, www/fhempy/timeline.js).
"""

import asyncio
import collections
import datetime
import functools
import json
import os
import re
import shutil
import time

from .. import fhem, generic, utils
from ..core import fhemweb, notify
from ..fhem_modules import UPDATE_HINT
from . import away, classify, running, search, story, why
from .store import CARRY_DAYS, Store, day_of, day_start

# every write costs the SD card about 80 kB, no matter how few events it has
# (whole pages, journal of the file system): collect them for this long (s) ...
FLUSH_INTERVAL = 300
# ... or until there are this many
FLUSH_EVENTS = 5000
LOOP_INTERVAL = 60
READINGS_INTERVAL = 60
# the reading last_story tells open pages about new events, at most once in
# this time (s)
STORY_DELAY = 2
CLEANUP_INTERVAL = 6 * 3600
# seconds between two chunks of the cleanup
CLEANUP_PAUSE = 0.05
# pause between the chunks of the migration (s)
MIGRATE_PAUSE = 0.05
# VACUUM after the migration only if it gives back at least this (bytes)
COMPACT_MIN_FREED = 50 * 1024 * 1024
INFO_RELOAD_DELAY = 5
# story readings changing more often become tech (not security/presence,
# their repeats are bundled)
FREQUENT_PER_HOUR = 60
# they are shown again when they didn't change that often for this long (s)
FREQUENT_QUIET = 3 * 86400
DEFAULT_DAYS = 7
# get find: entries by default and at most
FIND_ENTRIES = 100
FIND_MAX_ENTRIES = 2000
MAX_DAYS = 31
# get history: at most this many events are read one by one for more than a
# week, hourly values otherwise
HISTORY_DETAILS_DAYS = 8
HISTORY_MAX_EVENTS = 5000
# values of a curve, more are thinned out to the extremes
HISTORY_MAX_VALUES = 1500
CARRY_SECONDS = CARRY_DAYS * 86400
# FHEM is frozen while it waits for the answer of a get: an answer not ready
# after this long is prepared in the background (s), see answer
ANSWER_WAIT = 0.3
# longest wait of other modules for a prepared answer (s)
COMPLETE_TIMEOUT = 60
# prepared answers of ranges up to now are this old at most (s), older ranges
# only change with the rules or the cleanup
ANSWER_MAX_AGE = 60
ANSWER_MAX_AGE_PAST = 3600
ANSWERS_KEPT = 24
# absences of at least this long are offered as periods, e.g. holidays
PERIOD_MIN_SECONDS = 20 * 3600
AWAY_SUMMARY_HOURS = 20
ROOM = "Timeline"
ROOM_ICON = "time_calendar"
DEVICE_ICON = "time_calendar"
# attributes of other devices which change their text or classification
INFO_ATTRS = ("alias", "room", "genericDeviceType", classify.ON_CHANGE_ATTR)
# FHEM only counts these events, they are never shown and would only cost
# traffic and space ("device:reading: value")
SKIP_EVENTS = f"^[^:]+:(?i:{classify.TECH_READINGS}): "

HIDDEN_HELP = (
    "Readings which are never shown in the timeline, e.g. "
    "<code>Hallway_motion:motion Sensor1:*</code>. With a value only these "
    "values, e.g. <code>Router:status:booting|reconnecting</code>. Each part "
    "is a regexp. Set by the <i>Hide from story</i> button."
)
ALWAYS_SHOW_HELP = (
    "Readings which are always shown in the timeline, even if fhempy "
    "thinks they are technical, e.g. <code>Washer:program</code>. "
    "Set by the <i>Always show</i> button."
)


def _rule_part(text, flags=0):
    """regexp of one part of device:reading:value, None for any"""
    if text in ("", "*", ".*"):
        return None
    try:
        return re.compile(text, flags)
    except re.error:
        return re.compile(re.escape(text), flags)


def parse_rules(text):
    """device:reading or device:reading:value, each part a regexp"""
    rules = []
    for word in str(text or "").split():
        device, _, rest = word.partition(":")
        reading, _, value = rest.partition(":")
        if device:
            rules.append(
                (
                    _rule_part(device),
                    _rule_part(reading),
                    _rule_part(value, re.IGNORECASE),
                )
            )
    return rules


def _part_matches(regexp, text):
    return regexp is None or regexp.fullmatch(text) is not None


def matches(rules, device, reading, value=""):
    return any(
        _part_matches(d, device)
        and _part_matches(r, reading)
        and _part_matches(v, str(value).strip())
        for d, r, v in rules
    )


def changed_since(events, hourly, hidden, actions):
    """the oldest time a flush wrote something for, None if nothing"""
    times = [row[0] for row in events]
    times += [row[0] for row in actions]
    times += [hour for hour, _, _ in hourly]
    times += [day_start(day) for day in hidden]
    return min(times) if times else None


def dumps(data):
    # several hundred kB a week, every byte goes through FHEM
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def thin_out(rows, limit=HISTORY_MAX_VALUES):
    """[(ts, value)] with at most about limit rows: numbers keep the lowest
    and highest, other values the first and last one of each time slot"""
    if len(rows) <= limit:
        return rows
    start = rows[0][0]
    width = (rows[-1][0] - start) / (limit // 2) or 1
    slots = {}
    for row in rows:
        slots.setdefault(int((row[0] - start) / width), []).append(row)
    result = []
    for slot in slots.values():
        numbers = [(classify.number(value), ts, value) for ts, value in slot]
        if any(number is None for number, _, _ in numbers):
            keep = {slot[0], slot[-1]}
        else:
            keep = {min(numbers)[1:], max(numbers)[1:]}
        result += sorted(keep)
    return result


def visible_rows(rules, rows):
    """story rows (ts, device, reading, value, ...) not hidden by rules, each
    device, reading and value checked only once"""
    if not rules:
        return rows
    hidden = {}
    result = []
    for row in rows:
        key = row[1:4]
        if key not in hidden:
            hidden[key] = matches(rules, *key)
        if not hidden[key]:
            result.append(row)
    return result


# changes of a device get why explains
WHY_CHANGES = 5


class timeline(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.store = None
        self.infos = {}
        self._pending = []
        self._pending_actions = []
        # time of the last write (monotonic)
        self.flushed = time.monotonic()
        self._hourly = {}
        self._hidden = collections.Counter()
        self._recent = {}
        # (device, reading) -> when it last changed too often
        self._frequent = {}
        self._hidden_rules = set()
        self._show_rules = set()
        self._flush_lock = asyncio.Lock()
        self._reload_task = None
        self._stopping = False
        self._today = ""
        self._story_today = 0
        self._hidden_today = 0
        self._last_story = ""
        self._story_task = None
        self._open_error = None
        # get key -> (time prepared, end of the range, JSON answer)
        self._answers = collections.OrderedDict()
        # get key -> future of the answer prepared right now
        self._preparing = {}
        # keys answered with "loading": reading prepared tells timeline.js
        self._announce = set()
        # oldest story event or set command not written yet: the prepared
        # answers of ranges after it don't show it
        self._story_pending_since = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_set_config(
            {
                "hide": {
                    "args": ["reading"],
                    "help": "Never show device:reading (or device:* for all "
                    "readings) in the timeline.",
                },
                "show": {
                    "args": ["reading"],
                    "help": "Always show device:reading in the timeline.",
                },
                "ignore": {
                    "args": ["reading"],
                    "help": "Ignore device:reading (or device:* for all "
                    "readings, device:reading:value for some values) "
                    "completely: adds it to the attribute skip_events, FHEM "
                    "doesn't send these events anymore.",
                },
                "prune": {
                    "help": "Delete the stored events which match the "
                    "attribute skip_events, e.g. after Stop recording.",
                },
                "auto": {
                    "args": ["reading"],
                    "help": "Let fhempy decide again whether device:reading is shown.",
                },
                "on_change": {
                    "args": ["reading"],
                    "help": "Add the reading of device:reading to the "
                    "attribute event-on-change-reading of the device, so "
                    "FHEM only creates events when its value changes.",
                },
            }
        )
        await self.set_get_config(
            {
                "entries": {
                    "args": ["from", "to"],
                    "params": {
                        "from": {"optional": True},
                        "to": {"optional": True},
                    },
                    "help": "Timeline as JSON, from/to as YYYY-MM-DD "
                    "(default: last 7 days). Used by the detail page.",
                },
                "find": {
                    "args": ["limit", "text"],
                    "text": True,
                    "help": "Newest entries (at most limit) of the whole story "
                    "which match all words of the text, e.g. <code>100 terrace "
                    "door open</code>, as JSON like entries. Used by the search of "
                    "the detail page.",
                },
                "trends": {
                    "args": ["day"],
                    "help": "Curves of a day (YYYY-MM-DD) as JSON. Used by the "
                    "detail page when the curves of a day are shown.",
                },
                "device": {
                    "args": ["device", "days"],
                    "params": {"days": {"optional": True}},
                    "help": "History of one device of the last days (default "
                    "7) as JSON. Used by the popup of the detail page.",
                },
                "curve": {
                    "args": ["reading", "day", "days"],
                    "params": {
                        "day": {"optional": True},
                        "days": {"optional": True},
                    },
                    "help": "Hourly values of device:reading of the days "
                    "(default 1) up to day (YYYY-MM-DD, default today) as "
                    "JSON. Used by the curve popup of the detail page.",
                },
                "recorded": {
                    "args": ["device"],
                    "help": "Readings of a device with a history as JSON, "
                    "skip: regexp of the events which are not recorded. Used "
                    "by Fresh UI.",
                },
                "history": {
                    "args": ["reading", "from", "to"],
                    "help": "Values of device:reading between two times (Unix "
                    "seconds) as JSON: values with their time, for longer or "
                    "older ranges min, max and average per hour. Used by the "
                    "curves of Fresh UI.",
                },
                "details": {
                    "args": ["day"],
                    "help": "Hidden events of a day (YYYY-MM-DD) as JSON.",
                },
                "why": {
                    "args": ["device", "format"],
                    "help": "Why a device did what it did: its last changes with "
                    "who switched it (you in FHEMWEB, a DOIF/notify/at with what "
                    "started it, the dashboard, ...), followed back over "
                    "several steps. Add 'json' for the detail page.",
                    "params": {"format": {"optional": True}},
                },
                "noisy": {
                    "args": ["day"],
                    "params": {"day": {"optional": True}},
                    "help": "Readings with the most hidden events of a day "
                    "(YYYY-MM-DD, default today) as JSON, to find what fills "
                    "the database. Stop recording them with set ignore.",
                },
            }
        )
        await self.set_attr_config(
            {
                "hidden": {"default": "", "help": HIDDEN_HELP},
                "always_show": {"default": "", "help": ALWAYS_SHOW_HELP},
                "skip_events": {
                    "default": "",
                    "help": "Regexp of events (device:reading: value) FHEM "
                    "doesn't send to the timeline at all, e.g. "
                    "<code>^Weatherstation:.*</code>.",
                },
                "keep_days": {
                    "default": 730,
                    "format": "int",
                    "help": "Days the story and the daily curves are kept.",
                },
                "away_summary": {
                    "default": AWAY_SUMMARY_HOURS,
                    "format": "int",
                    "help": "After an absence of at least this many hours a "
                    "notification (module notifications) and the reading "
                    "away_summary tell what was unusual meanwhile, 0: never. "
                    "Needs a RESIDENTS device.",
                },
                "keep_details_days": {
                    "default": 14,
                    "format": "int",
                    "help": "Days the hidden (technical) events are kept.",
                },
            }
        )
        self._hidden_rules = parse_rules(self._attr_hidden)
        self._show_rules = parse_rules(self._attr_always_show)
        await fhem.readingsSingleUpdate(self.hash, "state", "starting", 1)
        self.create_async_task(self.run())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        running.remove(self)
        fhem.unregister_recorder_listener(self.hash["NAME"], self.handle_events)
        try:
            await fhem.set_command_recorder(self.hash, False)
        except Exception:
            self.logger.debug("Failed to stop the set recorder", exc_info=True)
        try:
            await fhem.setEventRecorder(self.hash, False)
        except Exception:
            self.logger.debug("Failed to stop the event recorder", exc_info=True)
        await super().Undefine(hash)
        if self.store is not None:
            await self.flush()
            await utils.run_blocking(functools.partial(self.store.close))

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        name = json.dumps(self.hash["NAME"]).replace("<", generic._JS_ESCAPED_LT)
        return (
            '<div id="fhempyTimeline"></div><script>'
            'jQuery.getScript(FW_root+"/fhempy/timeline.js",'
            f"function(){{fhempyTimeline({name})}})</script>" + str(detail)
        )

    # --- recording ---

    def db_path(self):
        return os.path.join(
            os.getcwd(), ".fhempy", "timeline", f"{self.hash['NAME']}.db"
        )

    async def run(self):
        store = Store(self.db_path())
        try:
            await utils.run_blocking(functools.partial(store.open))
            self._frequent = await utils.run_blocking(functools.partial(store.frequent))
        except Exception as exc:
            self.logger.exception("Failed to open the timeline database")
            self._open_error = utils.describe_exception(exc)
            await fhem.readingsSingleUpdate(
                self.hash, "state", f"error: {self._open_error}", 1
            )
            return
        if self._stopping:
            await utils.run_blocking(functools.partial(store.close))
            return
        # the gets answer "starting" until the database is open
        self.store = store
        # stays in room fhempy like all fhempy devices, there as usual row
        await fhemweb.setup_room(
            self.hash, ROOM, ROOM_ICON, DEVICE_ICON, keep_fhempy=True
        )
        await self.reload_infos()
        await self.update_absence(time.time())
        if not await self.start_recorder():
            return
        await fhem.readingsSingleUpdate(self.hash, "state", "recording", 1)
        running.add(self)
        self.create_async_task(self.flush_loop, restart=True)
        self.create_async_task(self.cleanup_loop, restart=True)
        self.create_async_task(self.migrate())

    def skip_regexp(self):
        if self._attr_skip_events:
            return f"{SKIP_EVENTS}|{self._attr_skip_events}"
        return SKIP_EVENTS

    async def start_recorder(self):
        fhem.register_recorder_listener(
            self.hash["NAME"], self.handle_events, with_sets=True
        )
        result = await fhem.setEventRecorder(self.hash, True, self.skip_regexp())
        if result == "old":
            await fhem.readingsSingleUpdate(
                self.hash,
                "state",
                f"FHEM update needed: {UPDATE_HINT}",
                1,
            )
            return False
        if result != "ok":
            await fhem.readingsSingleUpdate(self.hash, "state", f"error: {result}", 1)
            return False
        # who switched what: optional, older FHEM modules don't have it
        result = await fhem.set_command_recorder(self.hash, True)
        if result != "ok":
            self.logger.info(f"Set commands are not recorded: {result}")
        return True

    async def set_attr_skip_events(self, hash):
        if self.store is not None and not self._stopping:
            if await self.start_recorder():
                await fhem.readingsSingleUpdate(self.hash, "state", "recording", 1)

    async def set_attr_hidden(self, hash):
        self._hidden_rules = parse_rules(self._attr_hidden)
        self.invalidate()

    async def set_attr_always_show(self, hash):
        self._show_rules = parse_rules(self._attr_always_show)
        self.invalidate()

    async def reload_infos(self):
        attrs = ",".join(fhem.perlString(attr) for attr in INFO_ATTRS)
        cmd = (
            "my %r; foreach my $d (keys %defs) { my $h = $defs{$d};"
            " next if ($h->{TEMPORARY} || defined($h->{SNIPPET}));"
            " $r{$d} = { TYPE => $h->{TYPE}, FHEMPYTYPE => ($h->{FHEMPYTYPE} // ''),"
            " map { $_ => AttrVal($d, $_, '') } (" + attrs + ") } }"
            " to_json(\\%r)"
        )
        result = await fhem.sendCommandHash(self.hash, cmd)
        try:
            infos = json.loads(result)
            if infos != self.infos:
                self.infos = infos
                self.invalidate()
        except (TypeError, ValueError):
            self.logger.error(f"Failed to read the FHEM devices: {result}")

    def schedule_reload(self):
        if self._reload_task is not None and not self._reload_task.done():
            return

        async def reload_later():
            await asyncio.sleep(INFO_RELOAD_DELAY)
            await self.reload_infos()

        self._reload_task = self.create_async_task(reload_later())

    def handle_global(self, value):
        words = value.split(" ")
        if len(words) < 2:
            return
        if words[0] in ("DEFINED", "DELETED", "RENAMED"):
            self.schedule_reload()
        elif words[0] in ("ATTR", "DELETEATTR") and len(words) > 2:
            if words[2] in INFO_ATTRS:
                self.schedule_reload()

    def layer_of(self, ts, device, reading, value, info):
        if matches(self._hidden_rules, device, reading, value):
            return classify.TECH, classify.DEVICES
        layer, category = classify.classify(info, reading, value)
        if matches(self._show_rules, device, reading, value):
            if layer != classify.STORY and category == classify.DEVICES:
                category = classify.device_category(info)
            return classify.STORY, category
        # security and presence: their repeats are bundled
        if (
            layer == classify.STORY
            and category not in (classify.SECURITY, classify.PRESENCE)
            and self.check_frequent(ts, device, reading)
        ):
            return classify.TECH, category
        return layer, category

    def check_frequent(self, ts, device, reading):
        """counts the changes of a story reading, returns True if it changes
        too often to be shown"""
        key = (device, reading)
        busy = self._frequent.get(key)
        recent = self._recent.setdefault(key, collections.deque())
        recent.append(ts)
        while recent and recent[0] < ts - 3600:
            recent.popleft()
        if len(recent) > FREQUENT_PER_HOUR:
            # starts counting again: written at most once per 60 changes
            recent.clear()
            self._frequent[key] = ts
            self.create_async_task(
                utils.run_blocking(
                    functools.partial(self.store.add_frequent, device, reading, ts)
                )
            )
            if busy is None:
                self.logger.info(
                    f"{device}:{reading} changes more than {FREQUENT_PER_HOUR} times "
                    "per hour, it is hidden in the timeline until it changes less "
                    f"often for {FREQUENT_QUIET // 86400} days "
                    f"(set {self.hash['NAME']} show {device}:{reading} to always "
                    "show it)"
                )
            return True
        if busy is None:
            return False
        if ts - busy < FREQUENT_QUIET:
            return True
        del self._frequent[key]
        self.logger.info(
            f"{device}:{reading} doesn't change that often anymore, it is shown "
            "in the timeline again"
        )
        self.create_async_task(
            utils.run_blocking(
                functools.partial(self.store.forget_frequent, device, reading)
            )
        )
        return False

    async def handle_events(self, events, skipped, sets=()):
        if self.store is None or self._stopping:
            return
        for record in sets:
            ts, device, args, source, module, *rest = list(record) + ["", ""]
            self.story_pending(float(ts))
            self._pending_actions.append(
                (
                    float(ts),
                    str(device),
                    str(args)[:200],
                    str(source),
                    str(module or ""),
                    str(rest[0] or ""),
                    str(rest[1] or "")[:200],
                )
            )
        today = day_of(time.time())
        if today != self._today:
            self._today = today
            self._story_today = 0
            self._hidden_today = 0
        skipped_count = sum(int(n) for n in skipped.values())
        if skipped_count:
            self._hidden[today] += skipped_count
            self._hidden_today += skipped_count
        for ts, device, reading, value in events:
            if device == "global":
                self.handle_global(value)
            else:
                self.record(ts, device, reading, value)

    def record(self, ts, device, reading, value):
        info = self.infos.get(device)
        if info is None:
            self.schedule_reload()
            info = {"NAME": device}
        layer, category = self.layer_of(ts, device, reading, value, info)
        self._pending.append((ts, device, reading, value, layer, category))
        if layer != classify.TREND and classify.is_setpoint(reading):
            # also a curve, together with the measured temperature
            self.aggregate(ts, device, reading, value, classify.CLIMATE)
        if layer == classify.STORY:
            self.story_pending(ts)
            self._story_today += 1
            self._last_story = story.entry_text(self.infos, device, reading, value)
            self.tell_story()
            if info.get("TYPE") == classify.RESIDENTS_TYPE and reading == "state":
                self.create_async_task(self.update_absence(ts, value))
            return
        self._hidden[day_of(ts)] += 1
        self._hidden_today += 1
        if layer == classify.TREND:
            self.aggregate(ts, device, reading, value, category)

    def tell_story(self):
        """last_story right away: a notify can use it and open pages show the
        new event. Several events at once are one update"""
        if self._story_task is not None and not self._story_task.done():
            return

        async def tell_later():
            await asyncio.sleep(STORY_DELAY)
            await fhem.readingsSingleUpdate(
                self.hash, "last_story", self._last_story, 1
            )

        self._story_task = self.create_async_task(tell_later())

    def story_pending(self, ts):
        if self._story_pending_since is None or ts < self._story_pending_since:
            self._story_pending_since = ts

    def aggregate(self, ts, device, reading, value, category):
        number = classify.number(value)
        if number is None:
            return
        key = (int(ts // 3600 * 3600), device, reading)
        values = self._hourly.get(key)
        if values is None:
            self._hourly[key] = [category, number, number, number, 1, number]
        else:
            values[1] = min(values[1], number)
            values[2] = max(values[2], number)
            values[3] += number
            values[4] += 1
            values[5] = number

    async def update_absence(self, ts, state=None):
        if state is None:
            residents = [
                name
                for name, info in self.infos.items()
                if info.get("TYPE") == classify.RESIDENTS_TYPE
            ]
            if not residents:
                return
            state = await fhem.ReadingsVal(sorted(residents)[0], "state", "")
            if not state:
                return
        absent = state in classify.ABSENT_STATES
        start = await utils.run_blocking(
            functools.partial(self.store.absence_changed, ts, absent)
        )
        self.invalidate()
        hours = self._attr_away_summary
        if start is not None and hours > 0 and ts - start >= hours * 3600:
            try:
                await self.publish_away(start, ts)
            except Exception:
                # also called at the start, recording is more important
                self.logger.exception("Failed to summarize the absence")

    async def publish_away(self, start, end):
        """somebody is at home again: what was unusual meanwhile"""
        await self.flush()
        texts, alert = await utils.run_blocking(
            functools.partial(self.away_texts, start, end)
        )
        language = str(await fhem.AttrVal("global", "language", "EN")).upper()
        title, text = texts["DE" if language == "DE" else "EN"]
        await fhem.readingsSingleUpdate(
            self.hash, "away_summary", f"{title}. {text}", 1
        )
        await notify.publish(
            self.hash,
            "away",
            {lang: texts[lang][0] for lang in away.LANGUAGES},
            {lang: texts[lang][1] for lang in away.LANGUAGES},
            level="warning" if alert else "info",
            revision=str(int(start)),
            actions=[
                notify.link(
                    {"DE": "Timeline öffnen", "EN": "Open the timeline"},
                    f"?detail={self.hash['NAME']}",
                )
            ],
        )

    def away_texts(self, start, end):
        rows = visible_rows(self._hidden_rules, self.store.story(start, end))
        entries = story.build_entries(rows, self.infos, [(start, end)], end)
        found = away.alerts(entries)
        for entry in found:
            entry["label"] = story.label(self.infos, entry["device"])
        texts = {lang: away.summary(found, start, end, lang) for lang in away.LANGUAGES}
        return texts, bool(found)

    async def flush(self):
        async with self._flush_lock:
            self.flushed = time.monotonic()
            if (
                not self._pending
                and not self._hourly
                and not self._hidden
                and not self._pending_actions
            ):
                return
            events, self._pending = self._pending, []
            actions, self._pending_actions = self._pending_actions, []
            hourly, self._hourly = self._hourly, {}
            hidden, self._hidden = self._hidden, collections.Counter()
            self._story_pending_since = None
            try:
                await utils.run_blocking(
                    functools.partial(
                        self.store.add, events, hourly, dict(hidden), actions
                    )
                )
            except Exception:
                self.logger.exception("Failed to write the timeline database")
            self.invalidate(changed_since(events, hourly, hidden, actions))

    def flush_due(self):
        return (
            time.monotonic() - self.flushed >= FLUSH_INTERVAL
            or len(self._pending) >= FLUSH_EVENTS
        )

    async def flush_loop(self):
        last_readings = 0
        while not self._stopping:
            await asyncio.sleep(LOOP_INTERVAL)
            if self.flush_due():
                await self.flush()
            if self.store.merge_due():
                await self.merge()
            if time.time() - last_readings >= READINGS_INTERVAL:
                last_readings = time.time()
                await self.update_readings()

    async def merge(self):
        """a few times a day: the new events into the sorted tables"""
        try:
            await utils.run_blocking(functools.partial(self.store.merge))
        except Exception:
            # they are kept and shown, the next merge tries again
            self.logger.exception("Failed to sort the new events of the timeline")

    async def update_readings(self):
        size = await utils.run_blocking(functools.partial(self.store.size))
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "story_events_today", self._story_today
        )
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "hidden_events_today", self._hidden_today
        )
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "database_size", f"{size / 1e6:.1f} MB"
        )
        await fhem.readingsEndUpdate(self.hash, 1)

    async def migrate(self):
        """moves the events of a database of an older version into the tables
        of this version, in chunks with pauses: the timeline works meanwhile and
        shows old and moved events"""
        store = self.store
        moved = await self.migrate_with(store.needs_migration, store.migrate_step)
        moved = await self.migrate_with(store.needs_move, store.move_step) or moved
        if moved and not self._stopping:
            await self.compact_if_possible()

    async def migrate_with(self, needed, step):
        """runs step until it is done -> True if there was something to do"""
        if not await utils.run_blocking(functools.partial(needed)):
            return False
        self.logger.info(
            "Moving the timeline events into the compact format in the"
            " background, on large databases this takes a while"
        )
        started = time.monotonic()
        while not self._stopping:
            chunk = time.monotonic()
            if not await utils.run_blocking(functools.partial(step)):
                break
            # half of the time for the others, also on a slow computer
            await asyncio.sleep(max(MIGRATE_PAUSE, time.monotonic() - chunk))
        if not self._stopping:
            self.logger.info(
                "Timeline events moved into the compact format"
                f" ({time.monotonic() - started:.0f} s)"
            )
        return True

    async def compact_if_possible(self):
        """VACUUM once after the migration if the disk has room for it: the
        file shrinks to the size the events need now"""
        store = self.store
        free, page_size = await utils.run_blocking(functools.partial(store.free_pages))
        freed = free * page_size
        size = await utils.run_blocking(functools.partial(store.size))
        if freed < COMPACT_MIN_FREED or freed < size * 0.2:
            return
        disk = await utils.run_blocking(
            functools.partial(shutil.disk_usage, os.path.dirname(self.db_path()))
        )
        # VACUUM writes a copy of the used part next to the file
        if disk.free < (size - freed) * 1.2 + COMPACT_MIN_FREED:
            self.logger.info(
                f"Timeline database has {freed / 1e6:.0f} MB unused space, not"
                " enough room on the disk to give it back now"
            )
            return
        self.logger.info(
            f"Giving {freed / 1e6:.0f} MB unused space of the timeline database"
            " back to the disk, the timeline is loading meanwhile"
        )
        started = time.monotonic()
        await utils.run_blocking(functools.partial(store.compact))
        size_after = await utils.run_blocking(functools.partial(store.size))
        self.logger.info(
            f"Timeline database compacted: {size / 1e6:.0f} -> "
            f"{size_after / 1e6:.0f} MB ({time.monotonic() - started:.0f} s)"
        )

    async def cleanup_loop(self):
        while not self._stopping:
            try:
                await self.cleanup()
            except Exception:
                self.logger.exception("Failed to clean up the timeline database")
            await asyncio.sleep(CLEANUP_INTERVAL)

    async def cleanup(self):
        """delete old events in small chunks, the gets of the detail page
        get the database in between"""
        deleted = 0
        while not self._stopping:
            count = await utils.run_blocking(
                functools.partial(
                    self.store.cleanup_step,
                    self._attr_keep_details_days,
                    self._attr_keep_days,
                )
            )
            if not count:
                break
            deleted += count
            await asyncio.sleep(CLEANUP_PAUSE)
        if deleted:
            self.logger.info(f"Deleted {deleted} old timeline entries")
            self.invalidate()
        return deleted

    def not_ready(self):
        """JSON answer of the gets while the database isn't open yet"""
        if self._open_error:
            return json.dumps({"error": f"Database error: {self._open_error}"})
        # the detail page waits for the event of the reading state
        return json.dumps({"error": "The timeline is starting", "starting": True})

    # --- sets ---

    async def change_rules(self, target, hide, show):
        device, _, rest = target.partition(":")
        reading, _, value = rest.partition(":")
        if not device:
            return "Use device:reading, device:reading:value or device:*"
        key = f"{device}:{reading or '*'}" + (f":{value}" if value else "")
        rules = {}
        for attr, add in (("hidden", hide), ("always_show", show)):
            words = [w for w in getattr(self, "_attr_" + attr).split() if w != key]
            if add:
                words.append(key)
            rules[attr] = " ".join(words)
        for attr, text in rules.items():
            if text:
                await fhem.CommandAttr(self.hash, f"{self.hash['NAME']} {attr} {text}")
            elif getattr(self, "_attr_" + attr):
                await fhem.CommandDeleteAttr(self.hash, f"{self.hash['NAME']} {attr}")
            setattr(self, "_attr_" + attr, text)
        self._hidden_rules = parse_rules(self._attr_hidden)
        self._show_rules = parse_rules(self._attr_always_show)
        self.invalidate()
        if (device, reading) in self._frequent:
            del self._frequent[(device, reading)]
            self._recent.pop((device, reading), None)
            await utils.run_blocking(
                functools.partial(self.store.forget_frequent, device, reading)
            )
        return None

    async def set_hide(self, hash, params):
        return await self.change_rules(params["reading"], True, False)

    async def set_show(self, hash, params):
        return await self.change_rules(params["reading"], False, True)

    async def set_auto(self, hash, params):
        return await self.change_rules(params["reading"], False, False)

    async def set_ignore(self, hash, params):
        device, _, rest = params["reading"].partition(":")
        reading, _, value = rest.partition(":")
        if not device or not reading:
            return "Use device:reading, device:reading:value or device:*"
        # reading names never contain ":", so "^device:reading:" matches exactly
        rule = f"^{re.escape(device)}:"
        if reading != "*":
            rule += f"{re.escape(reading)}:"
        if value:
            # FHEM events are "device:reading: value"
            rule += f" (?:{value})$"
            try:
                re.compile(rule)
            except re.error:
                return f"Invalid regexp {value}"
        current = self._attr_skip_events
        if rule in current.split("|"):
            return None
        value = f"{current}|{rule}" if current else rule
        await fhem.CommandAttr(self.hash, f"{self.hash['NAME']} skip_events {value}")
        self._attr_skip_events = value
        return None

    async def set_prune(self, hash, params):
        if self.store is None:
            return "The timeline is starting"
        if not self._attr_skip_events:
            return "The attribute skip_events is empty, nothing to delete"
        try:
            skip = re.compile(self._attr_skip_events)
        except re.error as err:
            return f"skip_events is no Python regexp: {err}"
        await self.flush()
        events, hours = await utils.run_blocking(
            functools.partial(self.store.prune, skip)
        )
        self.invalidate()
        message = f"Deleted {events} events and {hours} hourly values"
        await fhem.readingsSingleUpdate(self.hash, "last_prune", message, 1)
        return message

    async def set_on_change(self, hash, params):
        device, _, reading = params["reading"].partition(":")
        if device not in self.infos or not classify.READING_NAME_RE.match(reading):
            return "Use device:reading of an existing device"
        attr = classify.ON_CHANGE_ATTR
        current = await fhem.AttrVal(device, attr, "")
        info = self.infos[device]
        info[attr] = current
        if classify.on_change(info, reading):
            return None
        value = f"{current},{reading}" if current else reading
        await fhem.CommandAttr(self.hash, f"{device} {attr} {value}")
        info[attr] = value
        self.invalidate()
        return None

    # --- answers of the gets ---

    async def answer(self, key, end, build):
        """JSON answer of a get of the detail page.

        FHEM is frozen while it waits for the answer of a get: a week of a
        database of several GB took seconds on a Raspberry Pi, the first one
        after a while up to half a minute. The answer is prepared in the
        background and kept until new events of its range arrive. If it isn't
        ready within ANSWER_WAIT, the get answers {"loading": key}; the
        reading prepared changes to key once it is, timeline.js asks again
        then. end: the answer only depends on events before end.
        build: coroutine function returning the JSON text"""
        cached = self._answers.get(key)
        pending = self._story_pending_since
        if (
            cached is not None
            and self.answer_valid(cached)
            and (pending is None or pending >= end)
        ):
            self._answers.move_to_end(key)
            return cached[2]
        done = self._preparing.get(key)
        if done is None:
            done = asyncio.get_running_loop().create_future()
            self._preparing[key] = done
            self.create_async_task(self.prepare(key, end, build, done))
        try:
            return await asyncio.wait_for(asyncio.shield(done), ANSWER_WAIT)
        except asyncio.TimeoutError:
            self._announce.add(key)
            return json.dumps({"loading": key})

    async def complete(self, get, params):
        """the whole answer of a get as dict for other modules, e.g. the
        dashboard: waits until it is prepared, FHEM isn't waiting for it.
        get: get_entries, get_trends or get_device"""
        async with asyncio.timeout(COMPLETE_TIMEOUT):
            while True:
                data = json.loads(await get(self.hash, params))
                if not isinstance(data, dict) or "loading" not in data:
                    return data
                done = self._preparing.get(data["loading"])
                if done is not None:
                    await asyncio.shield(done)

    @staticmethod
    def answer_valid(cached):
        prepared, end, _ = cached
        max_age = ANSWER_MAX_AGE_PAST if end <= prepared else ANSWER_MAX_AGE
        return time.time() - prepared < max_age

    async def prepare(self, key, end, build, done):
        prepared = time.time()
        try:
            text = await build()
        except asyncio.CancelledError:
            # Undefine
            self._preparing.pop(key, None)
            done.cancel()
            raise
        except Exception as exc:
            self.logger.exception(f"Failed to load the timeline ({key})")
            text = json.dumps({"error": utils.describe_exception(exc)})
        self._preparing.pop(key, None)
        self._answers[key] = (prepared, end, text)
        self._answers.move_to_end(key)
        while len(self._answers) > ANSWERS_KEPT:
            self._answers.popitem(last=False)
        done.set_result(text)
        if key in self._announce:
            self._announce.discard(key)
            await fhem.readingsSingleUpdate(self.hash, "prepared", key, 1)

    def invalidate(self, since=None):
        """forget the prepared answers of ranges ending after since, all
        without since (rules, devices or old events deleted)"""
        if since is None:
            self._answers.clear()
            return
        for key in [k for k, v in self._answers.items() if v[1] > since]:
            del self._answers[key]

    # --- gets ---

    @staticmethod
    def parse_day(text, default):
        if not text:
            return default
        return datetime.datetime.strptime(str(text), "%Y-%m-%d").date()

    async def get_entries(self, hash, params):
        if self.store is None:
            return self.not_ready()
        today = datetime.date.today()
        try:
            last = self.parse_day(params.get("to"), today)
            first = self.parse_day(
                params.get("from"), last - datetime.timedelta(days=DEFAULT_DAYS - 1)
            )
        except ValueError:
            return "Use YYYY-MM-DD for from and to"
        first = max(first, last - datetime.timedelta(days=MAX_DAYS - 1))
        start = day_start(first.isoformat())
        end = day_start(last.isoformat()) + 86400
        return await self.answer(
            f"entries {first} {last}",
            # something still on at the end may be switched off the day after
            end + 86400,
            functools.partial(self.entries_answer, start, end, first, last),
        )

    async def entries_answer(self, start, end, first, last):
        await self.flush()
        # thousands of events a week: reading and building the story would
        # block fhempy and FHEM for seconds on a Raspberry Pi
        return await utils.run_blocking(
            functools.partial(self.entries_json, start, end, first, last, time.time())
        )

    def entries_json(self, start, end, first, last, now):
        today = datetime.date.fromtimestamp(now)
        data, days = self.query_days(start, end, first, last, now)
        return dumps(
            {
                "from": first.isoformat(),
                "to": last.isoformat(),
                "first": day_of(data["first"]) if data["first"] else today.isoformat(),
                "today": today.isoformat(),
                "days": days,
                "periods": [
                    {"start": day_of(s), "end": day_of(e if e is not None else now)}
                    for s, e in data["periods"]
                ],
                "categories": list(classify.CATEGORIES),
            }
        )

    def query_days(self, start, end, first, last, now):
        data = self.query(start, end, first, last)
        # the curves are loaded with get trends when a day shows them: hourly
        # values of hundreds of readings were most of the time and the size
        days = story.build(
            first.isoformat(),
            last.isoformat(),
            data["story"],
            [],
            data["hidden"],
            data["absences"],
            self.infos,
            now,
            actions=data["actions"],
        )
        for day in days:
            del day["trends"]
        return data, days

    def query(self, start, end, first, last):
        return {
            "story": self.with_context(self.store.story(start, end), start, end),
            "hidden": self.store.hidden(first.isoformat(), last.isoformat()),
            "absences": self.store.absences(start - 86400, end),
            "periods": self.store.long_absences(PERIOD_MIN_SECONDS),
            "first": self.store.first_ts(),
            "actions": self.store.actions(start - why.MATCH_BEFORE, end),
        }

    async def get_find(self, hash, params):
        if self.store is None:
            return self.not_ready()
        words = search.words_of(params.get("text"))
        try:
            limit = min(max(int(params.get("limit")), 1), FIND_MAX_ENTRIES)
        except (TypeError, ValueError):
            limit = 0
        if not words or not limit:
            return json.dumps({"error": f"Use find {FIND_ENTRIES} <words>"})

        async def build():
            await self.flush()
            return await utils.run_blocking(
                functools.partial(self.find_json, words, limit, time.time())
            )

        end = day_start(datetime.date.today().isoformat()) + 86400
        return await self.answer(f"find {limit} {' '.join(words)}", end, build)

    def find_json(self, words, limit, now):
        found = search.find_series(words, self.store.story_series(), self.infos)
        rows = {}
        for key, rest in found.items():
            newest, more = self.store.newest_story(
                *key, search.rows_needed(rest, limit)
            )
            rows[key] = (visible_rows(self._hidden_rules, newest), more)
        absences = self.store.absences(0, now)
        entries, more = search.find_entries(
            found, rows, limit, (self.infos, absences, now)
        )
        if entries:
            devices = {entry["device"] for entry in entries}
            first = entries[0]["ts"] - why.MATCH_BEFORE
            why.attach(entries, self.store.actions(first, now, devices), self.infos)
        days = {}
        for entry in reversed(entries):
            days.setdefault(day_of(entry["ts"]), []).insert(0, entry)
        return dumps(
            {
                "count": len(entries),
                "more": more,
                "days": [
                    {
                        "day": day,
                        "entries": day_entries,
                        "hidden": 0,
                        "trends": [],
                        "absent": False,
                    }
                    for day, day_entries in days.items()
                ],
            }
        )

    def with_context(self, rows, start, end):
        """visible story rows with the events around the period which belong to
        them: a light on from 23:00 to 0:30 has its duration on both days"""
        rows = visible_rows(self._hidden_rules, rows)
        ended, active = story.context_keys(rows)
        before, after = [], []
        for key in ended:
            found = visible_rows(
                self._hidden_rules, self.store.story_around(*key, start, False)
            )
            before += story.until_inactive(found)
        for key in active:
            found = visible_rows(
                self._hidden_rules, self.store.story_around(*key, end, True)
            )
            after += story.until_inactive(found)
        return sorted(before) + rows + sorted(after)

    async def get_trends(self, hash, params):
        if self.store is None:
            return self.not_ready()
        try:
            day = self.parse_day(params.get("day"), None)
        except ValueError:
            day = None
        if day is None:
            return json.dumps({"error": "Use YYYY-MM-DD"})
        start = day_start(day.isoformat())
        end = day_start((day + datetime.timedelta(days=1)).isoformat())

        async def build():
            await self.flush()
            trends = await utils.run_blocking(
                functools.partial(self.query_trends, start, end, time.time())
            )
            return dumps(
                {"day": day.isoformat(), "trends": trends.get(day.isoformat(), [])}
            )

        return await self.answer(f"trends {day}", end, build)

    def query_trends(self, start, end, now):
        rows = self.store.hourly(start, end)
        # the value before the day of the readings drawn, not of all readings
        carry = self.store.values_before(start, {row[1] for row in rows})
        return story.build_trends(rows, self.infos, carry, now)

    async def get_device(self, hash, params):
        if self.store is None:
            return self.not_ready()
        device = params["device"]
        if device not in self.infos:
            return json.dumps({"error": f"Unknown device {device}"})
        try:
            days = int(params.get("days") or DEFAULT_DAYS)
        except ValueError:
            return json.dumps({"error": "days must be a number"})
        days = min(max(days, 1), MAX_DAYS)
        end = day_start(datetime.date.today().isoformat()) + 86400
        return await self.answer(
            f"device {device} {days}",
            end,
            functools.partial(self.device_answer, device, end - days * 86400, end),
        )

    async def device_answer(self, device, start, end):
        await self.flush()
        return await utils.run_blocking(
            functools.partial(self.device_json, device, start, end, time.time())
        )

    def device_json(self, device, start, end, now):
        data = self.query_device(device, start, end)
        rows = self.with_context(data["story"], start, end)
        entries = story.build_entries(
            rows, self.infos, data["absences"], now, start, end
        )
        why.attach(entries, data["actions"], self.infos)
        activity = story.build_activity(data["story"], self.infos, now)
        entries.reverse()
        info = self.infos.get(device, {})
        return json.dumps(
            {
                "device": device,
                "text": story.label(self.infos, device),
                "type": info.get("TYPE", ""),
                "room": info.get("room", ""),
                "from": start,
                "to": end,
                "entries": entries,
                "activity": activity,
                "trends": story.build_device_trends(
                    data["hourly"], self.infos, data["carry"], start, end, now
                ),
            },
            ensure_ascii=False,
        )

    async def hourly_values(self, readings, start, end):
        """hourly rows of readings for other modules, e.g. the energy of the
        dashboard. readings: (device, reading) pairs.
        Returns {(device, reading): {"carry": value before start or None,
        "rows": [(hour, sum, n, last, max), ...]}}"""
        if self.store is None:
            return None
        await self.flush()
        wanted = set(readings)
        devices = {device for device, _ in wanted}
        data = await utils.run_blocking(
            functools.partial(self.query_hourly, devices, start, end)
        )
        result = {key: {"carry": None, "rows": []} for key in wanted}
        for row in data["carry"]:
            if (row[1], row[2]) in result:
                result[(row[1], row[2])]["carry"] = row[8]
        for row in data["hourly"]:
            if (row[1], row[2]) in result:
                result[(row[1], row[2])]["rows"].append(
                    (row[0], row[6], row[7], row[8], row[5])
                )
        return result

    def query_hourly(self, devices, start, end):
        hourly = []
        for device in sorted(devices):
            hourly.extend(self.store.device_hourly(device, start, end))
        return {"hourly": hourly, "carry": self.store.values_before(start, devices)}

    async def get_curve(self, hash, params):
        if self.store is None:
            return self.not_ready()
        device, _, reading = str(params.get("reading", "")).partition(":")
        if device not in self.infos or not classify.READING_NAME_RE.match(reading):
            return json.dumps({"error": "Use device:reading of an existing device"})
        today = datetime.date.today()
        try:
            last = min(self.parse_day(params.get("day"), today), today)
            days = min(max(int(params.get("days") or 1), 1), MAX_DAYS)
        except ValueError:
            return json.dumps({"error": "Use YYYY-MM-DD and a number of days"})
        start = day_start((last - datetime.timedelta(days=days - 1)).isoformat())
        end = day_start((last + datetime.timedelta(days=1)).isoformat())

        async def build():
            await self.flush()
            return await utils.run_blocking(
                functools.partial(
                    self.curve_json, device, reading, (start, end, last, today)
                )
            )

        return await self.answer(f"curve {device}:{reading} {last} {days}", end, build)

    def curve_json(self, device, reading, span):
        start, end, _, _ = span
        data = self.query_curve(device, start, end)
        rows = collections.defaultdict(list)
        for row in data["hourly"]:
            rows[row[2]].append(row)
        carry = {row[2]: row[8] for row in data["carry"]}
        readings = story.curve_readings(reading, set(rows) | set(carry))
        return json.dumps(
            story.build_curve(
                device, readings, {"rows": rows, "carry": carry}, self.infos, span
            ),
            ensure_ascii=False,
        )

    async def get_recorded(self, hash, params):
        if self.store is None:
            return self.not_ready()
        # waits for the lock of the database: not in the event loop
        readings = await utils.run_blocking(
            functools.partial(self.store.recorded_readings, params["device"])
        )
        readings |= {row[2] for row in self._pending if row[1] == params["device"]}
        return dumps({"readings": sorted(readings), "skip": self.skip_regexp()})

    async def get_history(self, hash, params):
        if self.store is None:
            return self.not_ready()
        device, _, reading = str(params.get("reading", "")).partition(":")
        try:
            # full hours: the same answer for all who look at the curve now
            start = int(float(params["from"])) // 3600 * 3600
            end = -(-int(float(params["to"])) // 3600) * 3600
        except (ValueError, OverflowError):
            start = end = 0
        if not device or not reading or end <= start:
            return json.dumps({"error": "Use device:reading and two times"})

        async def build():
            await self.flush()
            return await utils.run_blocking(
                functools.partial(self.history_json, device, reading, start, end)
            )

        return await self.answer(
            f"history {device}:{reading} {start} {end}", end, build
        )

    def history_json(self, device, reading, start, end):
        first, first_hour, count = self.store.reading_span(device, reading, start, end)
        # single events as far back as they are kept, before hourly values
        details = start
        if first_hour is not None:
            if first is None or (
                end - start > HISTORY_DETAILS_DAYS * 86400
                and count > HISTORY_MAX_EVENTS
            ):
                details = end
            elif first > start and first_hour < first:
                details = min(end, -(-first // 3600) * 3600)
        values = []
        if details < end:
            values = thin_out(self.store.reading_events(device, reading, details, end))
        hours = []
        if details > start:
            hours = self.store.reading_hourly(
                device, reading, start - CARRY_SECONDS, details
            )
            older = [row for row in hours if row[0] < start]
            hours = older[-1:] + [row for row in hours if row[0] >= start]
            # the event before details is part of the last hour
            values = [row for row in values if row[0] >= details]
        known = [ts for ts in (first, first_hour) if ts is not None]
        if len(known) == 2 and first // 3600 * 3600 == first_hour:
            # nothing recorded in the first minutes of this hour
            known = [first]
        return dumps(
            {
                "since": min(known) if known else None,
                "values": [[round(ts), value] for ts, value in values],
                "hours": [
                    [hour, round(low, 3), round(high, 3), round(mean, 3)]
                    for hour, low, high, mean in hours
                ],
            }
        )

    def query_curve(self, device, start, end):
        return {
            "hourly": self.store.device_hourly(device, start, end),
            "carry": self.store.values_before(start, device),
        }

    def query_device(self, device, start, end):
        return {
            "story": visible_rows(
                self._hidden_rules, self.store.device_story(device, start, end)
            ),
            "hourly": self.store.device_hourly(device, start, end),
            "carry": self.store.values_before(start, device),
            "absences": self.store.absences(start - 86400, end),
            "actions": self.store.actions(start - why.MATCH_BEFORE, end, [device]),
        }

    async def get_why(self, hash, params):
        if self.store is None:
            return self.not_ready()
        device = params.get("device", "")
        if device not in self.infos:
            await self.reload_infos()
        if device not in self.infos:
            return f"Unknown device {device}"
        await self.flush()
        result = await utils.run_blocking(
            functools.partial(self.query_why, device, time.time())
        )
        if params.get("format") == "json":
            return json.dumps(result, ensure_ascii=False, separators=(",", ":"))
        if not result["changes"]:
            return f"No changes of {device} recorded yet."
        lines = []
        for change in result["changes"]:
            stamp = datetime.datetime.fromtimestamp(change["ts"]).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            lines.append(f"{stamp} {change['text']}")
            for step in change["steps"]:
                lines.append(f"  <- {step['text']}")
        return "\n".join(lines)

    def query_why(self, device, now, limit=WHY_CHANGES):
        store = self.store

        def find_action(name, ts, value):
            rows = store.actions(ts - why.MATCH_BEFORE, ts + why.MATCH_AFTER, [name])
            return why.find(why.index(rows), name, ts, value)

        def find_change(name, before):
            rows = store.last_events(name, before, 1, story_only=False)
            return rows[0] if rows else None

        changes = []
        for ts, reading, value in store.last_events(device, now, limit):
            changes.append(
                {
                    "ts": ts,
                    "reading": reading,
                    "value": value,
                    "text": story.entry_text(self.infos, device, reading, value),
                    "steps": why.chain(
                        device, ts, find_action, find_change, self.infos, value
                    ),
                }
            )
        return {"device": device, "changes": changes}

    async def get_noisy(self, hash, params):
        if self.store is None:
            return self.not_ready()
        try:
            day = self.parse_day(params.get("day"), datetime.date.today())
        except ValueError:
            return "Use YYYY-MM-DD"
        name = day.isoformat()
        start = day_start(name)

        async def build():
            await self.flush()
            return await utils.run_blocking(
                functools.partial(self.noisy_json, name, start)
            )

        return await self.answer(f"noisy {name}", start + 86400, build)

    def noisy_json(self, name, start):
        stored, rows = self.store.noisy(start, start + 86400)
        hidden = self.store.hidden(name, name)
        total = max(hidden.get(name, 0), stored)
        return json.dumps(
            {
                "day": name,
                "hidden": total,
                # signal strength, last seen and skip_events: FHEM only counts them
                "counted": total - stored,
                "readings": [
                    {
                        "device": device,
                        "reading": reading,
                        "count": count,
                        "value": value,
                        "text": f"{story.label(self.infos, device)}: {reading}",
                        # hidden because it changes too often
                        "frequent": (device, reading) in self._frequent,
                        "on_change": classify.on_change(
                            self.infos.get(device, {}), reading
                        ),
                    }
                    for device, reading, count, value in rows
                ],
            },
            ensure_ascii=False,
        )

    async def get_details(self, hash, params):
        if self.store is None:
            return self.not_ready()
        try:
            day = self.parse_day(params.get("day"), None)
        except ValueError:
            day = None
        if day is None:
            return "Use YYYY-MM-DD"
        start = day_start(day.isoformat())

        async def build():
            await self.flush()
            return await utils.run_blocking(functools.partial(self.details_json, start))

        return await self.answer(f"details {day}", start + 86400, build)

    def details_json(self, start):
        rows = self.store.details(start, start + 86400)
        return json.dumps(
            [
                {
                    "ts": ts,
                    "device": device,
                    "reading": reading,
                    "value": value,
                    "layer": layer,
                    "text": story.entry_text(self.infos, device, reading, value),
                    "on_change": classify.on_change(
                        self.infos.get(device, {}), reading
                    ),
                }
                for ts, device, reading, value, layer in rows
            ],
            ensure_ascii=False,
        )
