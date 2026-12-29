"""The habits learner, without FHEM: it gets the set commands with who
issued them (user or automation) and the events of all devices.

User actions are set commands of a user (FHEMWEB, telnet, apps, dashboard)
and changes without any set command (e.g. a wall switch). Set commands of
DOIF, notify, at and other modules are automations and never learned.

For every user action the events of the seconds before (e.g. motion: on)
become candidate rules "trigger -> action", times of day become candidate
rules "at 07:00 -> action". Each later trigger is an observation: hit if
the user did the action within the window, miss if not, nothing if the
target already was in that state (the automation wouldn't have changed
anything) or an automation switched it. Every reading of every device is
context (history.py keeps all changes, plus dark, weekend, time of day),
conditions.learn() finds the condition under which the rule holds, learned
before and validated on the last min_streak hits. A rule is suggested when it would have been right the last
min_streak times in a row (under its condition), its hit rate is high and
chance alone can't explain it (binomial test against the rate of the
action)."""

import array
import bisect
import collections
import copy
import math
import re
import time

from ..timeline import classify
from . import conditions, model, stats
from .history import History
from .twins import Twins

WINDOW = 60
# trigger device of time rules and the time of day feature
TIME_FEATURE = "@time"
TIME_TOLERANCE = 20
MIN_STREAK = 3
MIN_CONFIDENCE = 0.8
MAX_P_VALUE = 0.01
# decay of old observations for the hit rate
HALF_LIFE_DAYS = 30
# enough for a model over many values
MAX_OBSERVATIONS = 150
# a model over many values needs more data than a few conditions
MODEL_MIN_OBSERVATIONS = 40
MODEL_MIN_MISSES = 4
MODEL_FITS_PER_ROUND = 1
MAX_RULES = 3000
# readings used as context (all non technical readings of all devices)
MAX_FEATURES = 5000
# contexts of observation times kept in memory for the analysis
CONTEXT_CACHE = 200
# while the logs are read: all rules are analysed again for every day
CONTEXT_CACHE_REPLAY = 500
# seconds of rule evaluation per round while fhempy runs: the context of
# every observation is read from the history of all readings, many touched
# rules blocked the event loop for seconds on a Raspberry Pi. The rest is
# evaluated in the next rounds (advance), shortly after.
EVAL_BUDGET = 0.2
# new candidate rules of one action, the latest triggers
MAX_NEW_TRIGGERS = 25
# set commands and the events they cause belong together
SET_ECHO_SECONDS = 5
# a change without set command shortly after a command of an automation
# might be caused by it (e.g. a DOIF publishing to MQTT): not a user action
AUTOMATION_GUARD_SECONDS = 3
# readings of messages and logs (e.g. the log of a gateway) are no triggers
# and no conditions, they report what happened elsewhere
_NOISE_READING = re.compile(
    r"^(.*log|log.*|.*message.*|.*_?msg|notification.*|.*response.*|"
    r"error.*|.*_error|warning.*|.*request.*|transaction.*)$",
    re.IGNORECASE,
)
# a trigger which happens around the user actions of many devices reports
# them (a gateway, a hub) instead of causing them: it comes up to
# ECHO_SECONDS before or after actions of RELAY_DEVICES devices, for at
# least RELAY_SHARE of its occurrences
ECHO_SECONDS = 2
RELAY_DEVICES = 3
RELAY_MIN_ECHOES = 5
RELAY_SHARE = 0.3
# logged history has no set commands. A change of a device which an
# automation switches (its definition names the device) belongs to it when
# another device of the definition had an event up to TRIGGER_SECONDS
# before, the automation itself had an event (a DOIF writes its readings
# after its commands) or it is a time of the definition
TRIGGER_SECONDS = 5
AUTOMATION_TIME_SECONDS = 90
# device names and times (07:30, 22:15:00) in definitions of automations
_NAME = re.compile(r"[\w.\-]+")
_TIME = re.compile(r"(?<![\d:])(\d\d?):(\d\d)(?::(\d\d))?(?![\d:])")
# leaving a room: the user switches off and the sensor which reported just
# before (motion, presence) stays quiet afterwards. That last motion is the
# person walking out, no trigger for switching off. Such switch offs teach
# rules "no motion for N minutes, then off" (kind idle) instead: the
# sensor reported up to LEAVE_WINDOW before and not for LEAVE_CONFIRM after
LEAVE_WINDOW = 120
LEAVE_CONFIRM = 300
LEAVE_SENSORS = 3
# values of a sensor which mean nothing is going on
INACTIVE_VALUES = {
    "off",
    "false",
    "0",
    "clear",
    "closed",
    "close",
    "no_motion",
    "nomotion",
    "absent",
    "idle",
    "none",
    "vacant",
    "unoccupied",
}
# commands which switch something off
OFF_COMMANDS = {"off", "stop", "pause"}
# someone is there: motion, occupancy or presence reported. Switching off
# a device in the same area because of that is no habit, the person walking
# out triggered the sensor (an idle rule "no motion for N minutes, then off"
# fits) or it was chance. Motion in another room can be one (moved to the
# living room, bathroom light off)
_PRESENCE_READING = re.compile(
    r"(?i)^(motion|occupancy|occupied|presence|present|person|people|bewegung)"
)
PRESENCE_VALUES = {"motion", "presence", "present", "occupied", "detected"}
# rooms which say nothing about where a device is
GENERIC_ROOMS = {"", "hidden", "unsorted", "everything", "habits", "automations"}
# a rule which needs conditions (or a model) to be right picked them out of
# thousands of values: its hits under the conditions need a lower bound of
# the 95% Wilson interval of at least this, 3 of 3 (44%) is too few
MIN_CONDITIONAL_WILSON = 0.5
# N of an idle rule in whole minutes: the shortest which would have switched
# off wrongly (while the sensor was quiet but someone was there) for at most
# 1 - min_confidence of the cases
IDLE_MIN_MINUTES = 2
IDLE_MAX_MINUTES = 60
# hits and observed quiet times while switched on before an idle rule is
# suggested
IDLE_MIN_HITS = 5
IDLE_MIN_QUIET = 20
# quiet times shorter than this never matter
IDLE_MIN_GAP = 60
MAX_GAPS = 300
# a device which changes by itself (no set command) within COUPLED_SECONDS
# after the trigger follows it: a group, a binding, a bridge or an
# automation outside FHEM. A person doesn't react that fast, and it is
# automated already: no habit when most hits are like that
COUPLED_SECONDS = 1.5
# the same trigger value again counts as new occurrence after this time
REPEAT_SECONDS = 600
# hits of a streak must be apart, switching on and off 3 times in a minute
# is no habit
MIN_HIT_DISTANCE = 1800

# states reported by devices and the set command which causes them
STATE_COMMANDS = {
    "opened": "open",
    "closed": "close",
    "locked": "lock",
    "unlocked": "unlock",
    "playing": "play",
    "paused": "pause",
    "stopped": "stop",
}
# a blind or a volume moves through several values: the action is the value
# it stays at for this long
SETTLE_SECONDS = 5
# replayed history: seconds between the calls of advance()
REPLAY_STEP = 30
# a scene, script or group: this many devices switched within BURST_SECONDS
# of each other are no habit of the user
BURST_DEVICES = 4
BURST_SECONDS = 4
# commands which are no actions to learn
SKIP_COMMANDS = {
    "toggle",
    "statusrequest",
    "refresh",
    "update",
    "reset",
    "clear",
    "reread",
    "attrtemplate",
    "rename",
    "inactive",
    "active",
    "reopen",
    "reconnect",
    "restart",
    "getconfig",
}
SAFE_ARGS = re.compile(r"^[\w .,:%+#/-]{1,60}$")
_NUMBER = re.compile(r"^-?\d+(?:[.,]\d+)?$")
_DISCRETE = re.compile(r"^[\w .:/+-]{1,30}$")
_COMMAND_ECHO = re.compile(r"^set[ _]", re.IGNORECASE)
# dates and times (departure times, server time, last update) change all the
# time: no trigger and no condition, their age neither
_DATE_TIME = re.compile(r"\d{4}-\d\d-\d\d|\d\d?:\d\d")
# seconds since 1970 and similar counters are no measurement
MAX_NUMBER = 1e9


def _number(value):
    text = str(value).strip().split(" ")[0]
    if not _NUMBER.match(text):
        return None
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return None


def normalize_action(args):
    """the action of set arguments ("pct 47" -> "pct 50"), None for commands
    which are no actions"""
    words = str(args).split()
    if not words:
        return None
    command = words[0]
    if command.lower() in SKIP_COMMANDS or command.startswith("?"):
        return None
    if not SAFE_ARGS.match(str(args).strip()):
        return None
    if len(words) == 2:
        value = _number(words[1])
        if value is not None:
            if 0 <= value <= 100 and "temp" not in command.lower():
                value = round(value / 10) * 10
            else:
                value = round(value * 2) / 2
            text = f"{value:g}"
            return f"{command} {text}"
    return " ".join(words)


def _mostly_leaving(rule, hits):
    """most hits of an event rule were someone leaving the room"""
    return rule.kind == "event" and hits > 0 and rule.leaves * 2 >= hits


def _mostly_automatic(rule, hits):
    """the device followed the trigger by itself in most hits"""
    return rule.kind == "event" and hits > 0 and rule.coupled * 2 >= hits


def presence_off(rule):
    """an event rule which switches off when someone is reported"""
    if rule.kind != "event":
        return False
    if rule.action[1].split(" ")[0].lower() not in OFF_COMMANDS:
        return False
    _, reading, value = rule.trigger
    value = str(value).lower()
    if value in INACTIVE_VALUES:
        return False
    return value in PRESENCE_VALUES or bool(_PRESENCE_READING.match(reading))


def _usable(name, value):
    """a stored value of the history which is still a feature"""
    reading = name.partition(":")[2]
    if _NOISE_READING.match(reading):
        return False
    if isinstance(value, str):
        return not _DATE_TIME.search(value)
    return not isinstance(value, (int, float)) or abs(value) < MAX_NUMBER


def trigger_value(value):
    """value of a discrete event usable as trigger, None for measurements"""
    text = str(value).strip()
    if not text or not _DISCRETE.match(text) or _COMMAND_ECHO.match(text):
        return None
    if _DATE_TIME.search(text):
        return None
    if ": " in text:
        return None
    number = _number(text)
    if number is not None and text not in ("0", "1"):
        return None
    return text


def _streak(selected):
    """hits in a row at the end, at least MIN_HIT_DISTANCE apart"""
    streak = 0
    last_hit = None
    for raw, (outcome, _) in reversed(selected):
        if not outcome:
            break
        if last_hit is None or last_hit - raw[0] >= MIN_HIT_DISTANCE:
            streak += 1
            last_hit = raw[0]
    return streak


def _decayed_rate(selected, now):
    """hit rate, older observations count less (half-life)"""
    weight_hits = 0.0
    weight_all = 0.0
    for raw, (outcome, _) in selected:
        weight = 0.5 ** ((now - raw[0]) / 86400 / HALF_LIFE_DAYS)
        weight_all += weight
        weight_hits += weight * outcome
    return weight_hits / weight_all if weight_all else 0.0


class Observations:
    """(time, outcome, time of the context) of a rule, oldest first. There are
    up to MAX_RULES * MAX_OBSERVATIONS of them, as numbers in an array they take
    a sixth of the memory of lists."""

    __slots__ = ("_data",)

    def __init__(self, items=()):
        self._data = array.array(
            "d",
            (value for at, hit, context in items for value in (at, hit, context)),
        )

    def __len__(self):
        return len(self._data) // 3

    def __iter__(self):
        values = iter(self._data)
        return ((at, int(hit), context) for at, hit, context in zip(*[values] * 3))

    def append(self, item):
        self._data.extend(item)
        del self._data[: -3 * MAX_OBSERVATIONS]

    def copy(self):
        copied = Observations()
        copied._data = self._data[:]
        return copied

    def to_json(self):
        return [list(item) for item in self]

    @property
    def hits(self):
        return int(sum(self._data[1::3]))

    @property
    def last_time(self):
        """0 if there is none"""
        return self._data[-3] if self._data else 0

    @property
    def contexts(self):
        return self._data[2::3]


def compact(data):
    """object_hook for the stored rules: the lists of one rule are gone before the
    next one is read, all of them together would leave holes in the memory"""
    if "observations" in data:
        try:
            data["observations"] = Observations(data["observations"])
        except (TypeError, ValueError):
            # damaged: only this rule is left out, see Miner.load
            pass
    return data


class Rule:
    """trigger -> action with its observations"""

    def __init__(self, kind, trigger, action, created):
        # "event", "time" or "idle" (the trigger didn't come for minutes)
        self.kind = kind
        self.trigger = tuple(
            trigger
        )  # (device, reading, value) or (TIME_FEATURE, minute, "")
        self.action = tuple(action)  # (device, command)
        self.created = created
        self.observations = Observations()
        self.delays = []
        self.minutes = []  # time rules: minutes of day of the hits
        self.status = "candidate"
        self.suggestion = None
        self.conditions = []
        # many values at once (model.py) when a few conditions aren't enough
        self.model = None
        self.covered = ""
        self.accepted = ""
        self.last_seen = created
        self.last_eval_day = 0
        self.last_hit_day = 0
        # event rules: hits which were leaving the room, hits where the
        # device followed the trigger by itself within COUPLED_SECONDS
        self.leaves = 0
        self.coupled = 0
        # idle rules: quiet times of the sensor (seconds, from IDLE_MIN_GAP)
        # while the device was on and someone came back, number of all
        self.gaps = []
        self.quiet = 0

    @property
    def key(self):
        return rule_key(self.kind, self.trigger, self.action)

    def to_json(self):
        return {
            "kind": self.kind,
            "trigger": list(self.trigger),
            "action": list(self.action),
            "created": self.created,
            "observations": self.observations.copy(),
            "delays": self.delays,
            "minutes": self.minutes,
            "status": self.status,
            "suggestion": self.suggestion,
            "conditions": self.conditions,
            "model": self.model,
            "covered": self.covered,
            "accepted": self.accepted,
            "last_seen": self.last_seen,
            "last_eval_day": self.last_eval_day,
            "last_hit_day": self.last_hit_day,
            "leaves": self.leaves,
            "coupled": self.coupled,
            "gaps": self.gaps,
            "quiet": self.quiet,
        }

    @classmethod
    def from_json(cls, data):
        rule = cls(data["kind"], data["trigger"], data["action"], data["created"])
        observations = data.get("observations", ())
        if not isinstance(observations, Observations):
            observations = Observations(observations)
        rule.observations = observations
        for name in (
            "delays",
            "minutes",
            "status",
            "suggestion",
            "conditions",
            "model",
            "covered",
            "accepted",
            "last_seen",
            "last_eval_day",
            "last_hit_day",
            "leaves",
            "coupled",
            "gaps",
            "quiet",
        ):
            if name in data:
                setattr(rule, name, data[name])
        return rule


def rule_key(kind, trigger, action):
    return "|".join([kind, *[str(t) for t in trigger], ">", *action])


def local_day(timestamp):
    lt = time.localtime(timestamp)
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))


def minute_of_day(timestamp):
    lt = time.localtime(timestamp)
    return lt.tm_hour * 60 + lt.tm_min


def day_number(timestamp):
    return int(local_day(timestamp) // 86400 + 1)


class Miner:
    def __init__(self, now=None):
        now = time.time() if now is None else now
        self.window = WINDOW
        self.time_tolerance = TIME_TOLERANCE
        self.min_streak = MIN_STREAK
        self.min_confidence = MIN_CONFIDENCE
        self.max_p_value = MAX_P_VALUE
        self.physical = True
        # True: the owner evaluates the touched rules (next_evaluation,
        # finish_evaluation), e.g. in another thread
        self.background = False
        # is_dark(timestamp) -> True/False/None
        self.is_dark = lambda timestamp: None
        # device -> info dict (TYPE, genericDeviceType, sets)
        self.device_info = {}
        self._type_names = None
        self.ignored = set()  # keys of rejected rules
        self.state = {}  # (device, reading) -> value
        self.features = {}  # "device:reading" -> True if numeric
        # automations and what their definitions name:
        # name -> {"devices": set, "times": [seconds of the day]}
        self.automations = {}
        self.automated_by = {}  # device -> names of automations naming it
        self._clear(now)

    def _clear(self, now):
        """everything learned"""
        self.started = now
        self.rules = {}
        self.by_trigger = collections.defaultdict(set)
        self.by_action = collections.defaultdict(set)
        self.by_target = collections.defaultdict(set)
        self.time_rules = set()  # keys of the rules of a time of day
        # next time a time rule has to be checked, None: not known
        self._time_deadline = None
        self.action_counts = collections.Counter()
        # actions which followed a change of another device by itself
        self.coupled_actions = collections.Counter()
        self.user_devices = set()
        self.changed = {}  # (device, reading) -> time of the last change
        self._pins = None
        self.history = History(self._pinned_times)
        self._contexts = collections.OrderedDict()
        self._models = {}  # rule key -> (observations signature, model)
        self._model_budget = None
        # action -> {"rules": {key: rule}, "items": [(rule, analysis)], "now"}
        self._eval_queue = collections.OrderedDict()
        self.recent = collections.deque()  # (time, trigger, context time)
        self.pending = {}  # rule key -> (time, context time)
        self.last_sets = {}  # device -> (time, source)
        # device -> time until its changes belong to the last set command
        self.echo_until = {}
        # (device, reading) -> [first change, set command, value, last change]
        self.moving = {}
        self.last_automation = 0.0
        # replayed history: device -> time of its last event, automation ->
        # times of its events of the replayed day, changes caused by them
        self._last_event = {}
        self._automation_events = {}
        self.automated_changes = 0
        # replayed history: rule key -> rule which still has to be evaluated
        self.deferred = None
        self._replayed = now
        self.twins = Twins()
        self.next_id = 1
        self.new_suggestions = []
        # numbers of suggestions which are gone, e.g. of the second of twins
        self.withdrawn = []
        self.user_actions = 0
        self.last_action = ""
        # user actions of the last seconds, maybe a scene: (time, device, command)
        self.burst = []
        self.scenes = 0
        # trigger -> time it last came (every time, also unchanged values)
        self.fired = {}
        # switch offs which may be leaving a room:
        # (time, action, trigger, time of the trigger, context time)
        self.leave_checks = []
        # rules of switch offs which wait for the leave checks: (time, rules)
        self.held = []
        # (device, reading) of triggers -> occurrences, occurrences around
        # user actions, devices of these actions
        self.trigger_counts = collections.Counter()
        self.echoes = {}
        self.relays = set()

    # --- persistence ---

    def to_json(self):
        return {
            "version": 3,
            "started": self.started,
            "rules": [rule.to_json() for rule in self.rules.values()],
            "action_counts": [[list(k), v] for k, v in self.action_counts.items()],
            "coupled_actions": [[list(k), v] for k, v in self.coupled_actions.items()],
            "user_devices": sorted(self.user_devices),
            "ignored": sorted(self.ignored),
            "next_id": self.next_id,
            "user_actions": self.user_actions,
            "scenes": self.scenes,
            "twins": self.twins.to_json(),
            "echoes": [
                [list(key), self.trigger_counts[key], count, sorted(devices)]
                for key, (count, devices) in self.echoes.items()
            ],
        }

    def load(self, data):
        if not data or data.get("version") != 3:
            return
        self.started = data.get("started", self.started)
        for item in data.get("rules", []):
            try:
                self._add_rule(Rule.from_json(item))
            except (KeyError, TypeError, ValueError):
                continue
        for key, count in data.get("action_counts", []):
            self.action_counts[tuple(key)] = count
        for key, count in data.get("coupled_actions", []):
            self.coupled_actions[tuple(key)] = count
        self.user_devices = set(data.get("user_devices", []))
        self.ignored = set(data.get("ignored", []))
        self._pins = None
        self.next_id = data.get("next_id", 1)
        self.user_actions = data.get("user_actions", 0)
        self.scenes = data.get("scenes", 0)
        self.twins.load(data.get("twins"))
        for item in data.get("echoes", []):
            try:
                key, occurrences, count, devices = item
                key = tuple(key)
                self.trigger_counts[key] = int(occurrences)
                self.echoes[key] = [int(count), set(devices)]
                self._check_relay(key)
            except (TypeError, ValueError):
                continue

    def load_history(self, rows):
        """the time series of the store; values which aren't used any more
        (dates, times, logs) are left out"""
        self.history.load_rows(row for row in rows if _usable(row[0], row[2]))
        self.features.update(dict.fromkeys(self.history.names(), True))
        self._contexts.clear()

    # --- rules ---

    def _add_rule(self, rule):
        key = rule.key
        self.rules[key] = rule
        self.by_trigger[rule.trigger].add(key)
        self.by_action[rule.action].add(key)
        self.by_target[rule.action[0]].add(key)
        if rule.kind == "time":
            self.time_rules.add(key)
            self._time_deadline = None
        return rule

    def _remove_rule(self, key):
        rule = self.rules.pop(key, None)
        if rule is None:
            return
        self.by_trigger[rule.trigger].discard(key)
        self.time_rules.discard(key)
        self.by_action[rule.action].discard(key)
        self.by_target[rule.action[0]].discard(key)
        self.pending.pop(key, None)
        self._models.pop(key, None)

    def _prune(self):
        if len(self.rules) <= MAX_RULES:
            return
        candidates = [
            r for r in self.rules.values() if r.status in ("candidate", "redundant")
        ]
        candidates.sort(key=lambda r: (r.observations.hits, r.last_seen))
        for rule in candidates[: len(self.rules) - int(MAX_RULES * 0.9)]:
            self._remove_rule(rule.key)

    def suggestions(self):
        return sorted(
            (r for r in self.rules.values() if r.suggestion is not None),
            key=lambda r: r.suggestion,
        )

    def by_suggestion(self, number):
        for rule in self.rules.values():
            if rule.suggestion == number:
                return rule
        return None

    # --- context ---

    def _builtin_features(self, timestamp):
        lt = time.localtime(timestamp)
        features = {
            "@weekend": "yes" if lt.tm_wday >= 5 else "no",
            TIME_FEATURE: float(lt.tm_hour * 60 + lt.tm_min),
        }
        dark = self.is_dark(timestamp)
        if dark is not None:
            features["@dark"] = "yes" if dark else "no"
        return features

    def _feature_allowed(self, device, reading, value):
        info = self.device_info.get(device, {})
        if info.get("automation") or info.get("own"):
            return None
        if classify.is_tech_reading(reading) or _NOISE_READING.match(reading):
            return None
        number = _number(value)
        if number is not None:
            return number if abs(number) < MAX_NUMBER else None
        return trigger_value(value)

    def snapshot(self, timestamp):
        """the context of an observation now: all values are in the history,
        the time is enough to read them back"""
        return round(timestamp, 1)

    def context(self, timestamp):
        """all values of all readings at that time and the built-in ones
        (dark, weekend, time of day)"""
        cached = self._contexts.get(timestamp)
        if cached is not None:
            self._contexts.move_to_end(timestamp)
            return cached
        features = self.history.at(timestamp)
        features.update(self._builtin_features(timestamp))
        self._contexts[timestamp] = features
        replay = self.deferred is not None
        if len(self._contexts) > (CONTEXT_CACHE_REPLAY if replay else CONTEXT_CACHE):
            self._contexts.popitem(last=False)
        return features

    def forget_contexts(self):
        """after an analysis: each of them holds the values of all readings, the
        next one reads what it needs from the history again"""
        self._contexts.clear()

    def _remember_feature(self, timestamp, device, reading, value):
        name = f"{device}:{reading}"
        if name not in self.features and len(self.features) >= MAX_FEATURES:
            return
        parsed = self._feature_allowed(device, reading, value)
        if parsed is None:
            return
        self.features[name] = True
        self.history.record(name, timestamp, parsed)

    def set_initial_state(self, readings, timestamp):
        """{device: {reading: value}} of FHEM when the learner starts"""
        for device, values in readings.items():
            for reading, value in values.items():
                self.state[(device, reading)] = str(value)
                self._remember_feature(timestamp, device, reading, str(value))

    # --- input ---

    def _twin_group(self, device):
        """the device and its twins"""
        stays = self.twins.device(device)
        group = {device, stays}
        group.update(d for d, s in self.twins.devices.items() if s == stays)
        return group

    def _switchable(self, device):
        info = self.device_info.get(device, {})
        return bool(info.get("sets")) and not info.get("sensor")

    def _last_set(self, device):
        last = self.last_sets.get(device)
        return last[0] if last else None

    def handle_set(self, timestamp, device, args, user):
        """a set command, user False for automations"""
        self.last_sets[device] = (timestamp, user)
        for member in self._twin_group(device):
            # the twin reports the same change without set command
            self.echo_until[member] = timestamp + SET_ECHO_SECONDS
        if not user:
            info = self.device_info.get(device)
            if info is None or info.get("automation"):
                # e.g. a DOIF publishes with the MQTT broker: any device might
                # report the result, without knowing which one
                self.last_automation = timestamp
            # someone else switched it: the open observations of the target
            # tell nothing
            for key in self.by_target.get(device, ()):
                self.pending.pop(key, None)
            return
        action = normalize_action(args)
        if action is None:
            return
        device, action = self._to_twin(device, action)
        self.user_devices.add(device)
        self._user_action(timestamp, device, action)

    def _to_twin(self, device, action):
        """an action at the second of twins is an action at the one which
        stays, if FHEM can switch that one the same way"""
        stays = self.twins.device(device)
        if stays == device:
            return device, action
        sets = {s.lower(): s for s in self.device_info.get(stays, {}).get("sets") or ()}
        word, _, rest = action.partition(" ")
        command = sets.get(word.lower())
        if command is None:
            return device, action
        return stays, f"{command} {rest}".strip()

    def _merge_twins(self, merged):
        """forget what was learned at the second of new twins, from now on
        it is learned at the one which stays"""
        for _, goes in merged:
            device, _, reading = goes.partition(":")
            mapped = self.twins.device(device) != device
            self.recent = collections.deque(
                item for item in self.recent if tuple(item[1][:2]) != (device, reading)
            )
            for key in list(self.rules):
                rule = self.rules[key]
                if rule.status not in ("candidate", "redundant", "suggested"):
                    continue
                if (
                    rule.kind == "event"
                    and tuple(rule.trigger[:2]) == (device, reading)
                ) or (mapped and rule.action[0] == device):
                    if rule.suggestion is not None:
                        self.withdrawn.append(rule.suggestion)
                    self._remove_rule(key)

    def handle_event(self, timestamp, device, reading, value):
        key = (device, reading)
        old = self.state.get(key)
        self.state[key] = value
        self._remember_feature(timestamp, device, reading, value)
        info = self.device_info.get(device, {})
        if info.get("own"):
            return
        changed = old != value
        last_change = self.changed.get(key, 0)
        if changed:
            self.changed[key] = timestamp
        if changed and old is not None and not classify.is_tech_reading(reading):
            merged = self.twins.observe(
                timestamp,
                device,
                reading,
                value,
                set_at=self._last_set,
                actuator=self._switchable,
            )
            if merged:
                self._merge_twins(merged)
        if self.twins.twin_of(f"{device}:{reading}"):
            # the same device twice: its twin learns
            return
        if changed and old is not None and self.physical and not info.get("automation"):
            self._physical(timestamp, device, reading, value)
        if info.get("automation") or classify.is_tech_reading(reading):
            return
        if _NOISE_READING.match(reading):
            return
        trigger = trigger_value(value)
        if trigger is None:
            return
        self._activity(timestamp, (device, reading, trigger))
        if not changed and timestamp - last_change < REPEAT_SECONDS:
            return
        if not changed:
            self.changed[key] = timestamp
        self._trigger(timestamp, (device, reading, trigger))

    def _physical(self, timestamp, device, reading, value):
        """a change without set command, e.g. a light switched at the wall,
        by its own button or an app outside FHEM: a user action if FHEM can
        cause it with a set command"""
        if timestamp <= self.echo_until.get(device, 0):
            # still the result of the last set command, e.g. a moving blind
            self.echo_until[device] = timestamp + SET_ECHO_SECONDS
            return
        key = (device, reading)
        if key in self.moving:
            self.moving[key][2:] = [value, timestamp]
            return
        if timestamp - self.last_automation <= AUTOMATION_GUARD_SECONDS:
            return
        if self.deferred is not None and self._by_automation(timestamp, device):
            self.automated_changes += 1
            return
        info = self.device_info.get(device, {})
        if info.get("sensor"):
            return
        # zigbee2mqtt reports ON, the set command is on
        sets = {s.lower(): s for s in info.get("sets") or ()}
        word = str(value).split(" ")[0]
        if reading == "state":
            lower = word.lower()
            command = sets.get(lower) or sets.get(STATE_COMMANDS.get(lower, ""))
        elif reading.lower() in sets:
            if _number(word) is not None:
                # position, brightness, volume: wait until it settled
                self.moving[key] = [timestamp, sets[reading.lower()], value, timestamp]
                return
            # channels of a device, e.g. state_l1 ON -> set dev state_l1 ON
            command = f"{sets[reading.lower()]} {word}"
        else:
            command = None
        action = normalize_action(command) if command else None
        if action is not None:
            self._user_action(timestamp, device, action)

    def _settled(self, now):
        settled = [
            (key, item)
            for key, item in self.moving.items()
            if now - item[3] >= SETTLE_SECONDS
        ]
        for key, (first, command, value, _) in settled:
            del self.moving[key]
            action = normalize_action(f"{command} {str(value).split(' ')[0]}")
            if action is not None:
                self._user_action(first, key[0], action)

    def _trigger(self, timestamp, trigger):
        self.trigger_counts[trigger[:2]] += 1
        sid = self.snapshot(timestamp)
        self.recent.append((timestamp, trigger, sid))
        self._trim_recent(timestamp)
        for key in self.by_trigger.get(trigger, ()):
            rule = self.rules[key]
            if rule.kind != "event" or rule.status in (
                "rejected",
                "accepted",
                "covered",
            ):
                continue
            if self.in_state(rule.action):
                self.pending.pop(key, None)
                continue
            self.pending[key] = (timestamp, sid)

    def _trim_recent(self, now):
        while self.recent and now - self.recent[0][0] > self.window:
            self.recent.popleft()

    def in_state(self, action):
        """True if the device already is as the action would set it"""
        device, command = action
        words = command.split(" ")
        if len(words) == 1:
            state = self.state.get((device, "state"))
            return state is not None and state.split(" ")[0].lower() == words[0].lower()
        current = self.state.get((device, words[0]))
        if current is None:
            return False
        wanted = _number(words[1])
        have = _number(current)
        if wanted is None or have is None:
            return current.strip().lower() == " ".join(words[1:]).lower()
        if 0 <= wanted <= 100 and "temp" not in words[0].lower():
            # brightness, position: like the buckets of normalize_action
            return abs(wanted - have) <= 5
        return abs(wanted - have) < 0.25

    def _user_action(self, timestamp, device, command):
        """learned once it is clear that it was no scene: nothing else
        switched for BURST_SECONDS"""
        if self.burst and timestamp - self.burst[-1][0] > BURST_SECONDS:
            self._flush_burst()
        self.burst.append((timestamp, device, command))

    def _flush_burst(self):
        burst, self.burst = self.burst, []
        if len({device for _, device, _ in burst}) >= BURST_DEVICES:
            # a scene, a script or a group of the user: the scene is the
            # habit, not each of its devices
            self.scenes += 1
            self.last_action = f"scene ({len(burst)} devices)"
            return
        for timestamp, device, command in burst:
            self._apply_action(timestamp, device, command)

    def _apply_action(self, timestamp, device, command):
        action = (device, command)
        self.user_actions += 1
        self.action_counts[action] += 1
        self.last_action = f"{device} {command}"
        self._trim_recent(timestamp)
        self._note_echoes(timestamp, device)
        # no set command: the device changed by itself
        physical = (
            timestamp - self.last_sets.get(device, (-1e12,))[0] > SET_ECHO_SECONDS
        )
        if physical and any(
            0 <= timestamp - occurred <= COUPLED_SECONDS and trigger[0] != device
            for occurred, trigger, _ in self.recent
        ):
            # followed another device by itself
            self.coupled_actions[action] += 1
            if self._automatic_action(action):
                self._withdraw_action(action)
        touched = self._resolve_pending(timestamp, action, physical)
        touched.extend(self._new_candidates(timestamp, action, physical))
        touched.extend(self._time_action(timestamp, action))
        if self._maybe_leaving(timestamp, action) and self.deferred is None:
            # maybe leaving the room: suggested once that is clear, a
            # suggestion which is withdrawn minutes later only confuses
            self.held.append((timestamp, touched))
        elif self.deferred is not None:
            # replayed history: evaluated once per day, not per action
            self.deferred.update((rule.key, rule) for rule in touched)
        else:
            self._evaluate_soon(touched, timestamp)
        self._prune()

    def _note_echoes(self, timestamp, device):
        """triggers right before or after a user action (the action is
        applied after BURST_SECONDS, later triggers are known already)"""
        seen = set()
        for occurred, trigger, _ in self.recent:
            key = trigger[:2]
            if (
                abs(occurred - timestamp) > ECHO_SECONDS
                or trigger[0] == device
                or key in seen
            ):
                continue
            seen.add(key)
            entry = self.echoes.setdefault(key, [0, set()])
            entry[0] += 1
            if len(entry[1]) < RELAY_DEVICES * 4:
                entry[1].add(device)
            self._check_relay(key)

    def _check_relay(self, key):
        if key in self.relays:
            return
        count, devices = self.echoes.get(key, (0, ()))
        occurrences = max(self.trigger_counts[key], count)
        if (
            len(devices) < RELAY_DEVICES
            or count < RELAY_MIN_ECHOES
            or count < RELAY_SHARE * occurrences
        ):
            return
        self.relays.add(key)
        for rule in list(self.rules.values()):
            if rule.kind != "event" or rule.trigger[:2] != key:
                continue
            if rule.suggestion is not None:
                self.withdrawn.append(rule.suggestion)
                rule.suggestion = None
            if rule.status in ("candidate", "suggested", "redundant"):
                self._remove_rule(rule.key)
                self._release_redundant(rule.action)

    # --- leaving a room ---

    def _activity(self, timestamp, trigger):
        """a sensor reported something: the quiet time before it, while a
        device of an idle rule was on, is a time someone was there without
        the sensor noticing"""
        if str(trigger[2]).lower() in INACTIVE_VALUES:
            return
        last = self.fired.get(trigger)
        self.fired[trigger] = timestamp
        for key in self.by_trigger.get(trigger, ()):
            rule = self.rules[key]
            if rule.kind != "idle" or rule.status in ("rejected", "covered"):
                continue
            if self.in_state(rule.action):
                continue
            rule.quiet += 1
            # quiet since the trigger came or the device was switched on
            since = max(
                last or timestamp, self.changed.get((rule.action[0], "state"), 0)
            )
            if timestamp - since >= IDLE_MIN_GAP:
                rule.gaps = (rule.gaps + [round(timestamp - since)])[-MAX_GAPS:]

    def _maybe_leaving(self, timestamp, action):
        """a switch off right after a sensor reported: leaving, if the
        sensor stays quiet (checked after LEAVE_CONFIRM)"""
        if action[1].split(" ")[0].lower() not in OFF_COMMANDS:
            return False
        sensors = sorted(
            (
                (fired, trigger)
                for trigger, fired in self.fired.items()
                if 0 <= timestamp - fired <= LEAVE_WINDOW
                and self._leave_sensor(trigger, action[0])
            ),
            reverse=True,
        )[:LEAVE_SENSORS]
        sid = self.snapshot(timestamp)
        for fired, trigger in sensors:
            self.leave_checks.append((timestamp, action, trigger, fired, sid))
        return bool(sensors)

    def _leave_sensor(self, trigger, target):
        device = trigger[0]
        if device == target or trigger[:2] in self.relays:
            return False
        info = self.device_info.get(device, {})
        return bool(info.get("sensor") or not info.get("sets"))

    def _check_leaving(self, now):
        if not self.leave_checks or now - self.leave_checks[0][0] < LEAVE_CONFIRM:
            return
        self._leaving_checks(now)
        held = [item for item in self.held if now - item[0] >= LEAVE_CONFIRM]
        if held:
            self.held = [item for item in self.held if now - item[0] < LEAVE_CONFIRM]
            self._evaluate_soon(
                [rule for _, rules in held for rule in rules if rule.key in self.rules],
                now,
            )

    def _leaving_checks(self, now):
        waiting = []
        for check in self.leave_checks:
            timestamp, action, trigger, fired, sid = check
            if now - timestamp < LEAVE_CONFIRM:
                waiting.append(check)
            elif self.fired.get(trigger, 0) <= timestamp:
                # nothing since the switch off: someone left
                self._left(timestamp, action, trigger, fired, sid, now)
        self.leave_checks = waiting

    def _left(self, timestamp, action, trigger, fired, sid, now):
        event = self.rules.get(rule_key("event", trigger, action))
        if event is not None:
            event.leaves += 1
            hits = event.observations.hits
            if event.status == "suggested" and _mostly_leaving(event, hits):
                # the last motion was someone walking out
                self.withdrawn.append(event.suggestion)
                event.suggestion = None
                event.status = "candidate"
                self._release_redundant(event.action)
        key = rule_key("idle", trigger, action)
        if key in self.ignored:
            return
        rule = self.rules.get(key)
        if rule is None:
            rule = self._add_rule(Rule("idle", trigger, action, timestamp))
        rule.delays = (rule.delays + [round(timestamp - fired, 1)])[-20:]
        self._observe(rule, timestamp, 1, sid)
        self._evaluate_idle(rule, now)

    def idle_minutes(self, rule, hits=None):
        """minutes without the trigger before switching off: the shortest
        which wouldn't have switched off wrongly too often"""
        if hits is None:
            hits = rule.observations.hits
        for minutes in range(IDLE_MIN_MINUTES, IDLE_MAX_MINUTES + 1):
            wrong = sum(1 for gap in rule.gaps if gap > minutes * 60)
            if hits and hits / (hits + wrong) >= self.min_confidence:
                # a margin: quiet times just below it are likely as well
                return min(IDLE_MAX_MINUTES, math.ceil(minutes * 1.25))
        return IDLE_MAX_MINUTES

    def idle_analysis(self, rule):
        hits = rule.observations.hits
        minutes = self.idle_minutes(rule, hits)
        wrong = sum(1 for gap in rule.gaps if gap > minutes * 60)
        total = hits + wrong
        confidence = hits / total if total else 0.0
        low, high = stats.wilson(hits, total)
        return {
            "streak": hits,
            "hits": hits,
            "total": total,
            "all_hits": hits,
            "all_total": total,
            "confidence": round(confidence, 3),
            "wilson": (round(low, 3), round(high, 3)),
            "support": round(hits / max(self.user_actions, 1), 4),
            "coverage": round(hits / max(self.action_counts.get(rule.action, 0), 1), 3),
            "chance": 0.5,
            "lift": round(confidence / 0.5, 1),
            "p_value": stats.binomial_tail(hits, total, 0.5),
            "delay": stats.median(rule.delays),
            "conditions": [],
            "model": None,
            "dependencies": [],
            "minutes": minutes,
            "wrong": wrong,
            "quiet": rule.quiet,
        }

    def _evaluate_idle(self, rule, now):
        if rule.status != "candidate":
            return
        analysis = self.idle_analysis(rule)
        rule.minutes = [analysis["minutes"]]
        if (
            analysis["hits"] < IDLE_MIN_HITS
            or rule.quiet < IDLE_MIN_QUIET
            or analysis["confidence"] < self.min_confidence
        ):
            return
        if self._has_suggestion(rule.action, "idle"):
            rule.status = "redundant"
            return
        rule.status = "suggested"
        rule.suggestion = self.next_id
        self.next_id += 1
        self.new_suggestions.append(rule)

    def _automatic_action(self, action):
        """the device does it mostly by itself, following other devices"""
        return self.coupled_actions[action] * 2 >= max(self.action_counts[action], 1)

    def _withdraw_action(self, action):
        for key in list(self.by_action.get(action, ())):
            rule = self.rules[key]
            if rule.status == "suggested":
                self.withdrawn.append(rule.suggestion)
                rule.suggestion = None
                rule.status = "candidate"

    def _hit(self, rule, timestamp, occurred, physical):
        delay = round(timestamp - occurred, 1)
        rule.delays = (rule.delays + [delay])[-20:]
        if physical and delay <= COUPLED_SECONDS:
            rule.coupled += 1
            hits = rule.observations.hits + 1
            if rule.status == "suggested" and _mostly_automatic(rule, hits):
                # it follows the trigger by itself, e.g. a group
                self.withdrawn.append(rule.suggestion)
                rule.suggestion = None
                rule.status = "candidate"
                self._release_redundant(rule.action)

    def _resolve_pending(self, timestamp, action, physical=False):
        """observations of existing rules of the device: hit or miss"""
        touched = []
        for key in self.by_target.get(action[0], ()):
            pending = self.pending.get(key)
            if pending is None or timestamp - pending[0] > self.window:
                continue
            del self.pending[key]
            rule = self.rules[key]
            occurred, sid = pending
            if rule.action == action:
                self._hit(rule, timestamp, occurred, physical)
                self._observe(rule, occurred, 1, sid)
                touched.append(rule)
            else:
                self._observe(rule, occurred, 0, sid)
        return touched

    def _new_candidates(self, timestamp, action, physical=False):
        """new rules from the triggers just before the action"""
        touched = []
        seen = set()
        for occurred, trigger, sid in reversed(self.recent):
            if trigger[0] == action[0] or trigger in seen:
                continue
            if trigger[:2] in self.relays:
                continue
            seen.add(trigger)
            if len(seen) > MAX_NEW_TRIGGERS:
                break
            key = rule_key("event", trigger, action)
            if key in self.rules or key in self.ignored:
                continue
            rule = self._add_rule(Rule("event", trigger, action, timestamp))
            self._hit(rule, timestamp, occurred, physical)
            self._observe(rule, occurred, 1, sid)
            touched.append(rule)
        return touched

    def _time_action(self, timestamp, action):
        minute = minute_of_day(timestamp)
        day = day_number(timestamp)
        touched = []
        found = False
        # _move_time_rule changes the keys
        for key in sorted(self.by_action.get(action, ())):
            rule = self.rules[key]
            if rule.kind != "time":
                continue
            if stats.minutes_apart(rule.trigger[1], minute) > self.time_tolerance:
                continue
            found = True
            if rule.last_hit_day == day:
                continue
            rule.last_hit_day = day
            rule.last_eval_day = day
            rule.minutes = (rule.minutes + [minute])[-10:]
            self._move_time_rule(rule, stats.circular_mean_minutes(rule.minutes))
            rule = self.rules[rule.key]
            self._observe(rule, timestamp, 1, self.snapshot(timestamp))
            touched.append(rule)
        if not found:
            key = rule_key("time", (TIME_FEATURE, minute, ""), action)
            if key not in self.rules and key not in self.ignored:
                rule = self._add_rule(
                    Rule("time", (TIME_FEATURE, minute, ""), action, timestamp)
                )
                rule.minutes = [minute]
                rule.last_hit_day = day
                rule.last_eval_day = day
                self._observe(rule, timestamp, 1, self.snapshot(timestamp))
                touched.append(rule)
        return touched

    def _move_time_rule(self, rule, minute):
        if minute == rule.trigger[1]:
            return
        new_key = rule_key("time", (TIME_FEATURE, minute, ""), rule.action)
        if new_key in self.rules:
            return
        self._remove_rule(rule.key)
        rule.trigger = (TIME_FEATURE, minute, "")
        self._add_rule(rule)

    def _pinned_times(self):
        """times of all observations, the history keeps their values. Times
        of observations which are gone stay until the next start."""
        if self._pins is None:
            self._pins = sorted(
                {
                    at
                    for rule in self.rules.values()
                    for at in rule.observations.contexts
                }
            )
        return self._pins

    def _observe(self, rule, timestamp, outcome, sid):
        rule.last_seen = timestamp
        if self._pins is not None:
            # collecting all of them again for each observation is slow
            index = bisect.bisect_left(self._pins, sid)
            if index == len(self._pins) or self._pins[index] != sid:
                self._pins.insert(index, sid)
        rule.observations.append((round(timestamp, 1), outcome, sid))

    # --- time ---

    def advance(self, now):
        """resolve the observations whose window ended: misses"""
        self._evaluate_queued()
        self._settled(now)
        self._check_leaving(now)
        if self.burst:
            if now - self.burst[-1][0] <= BURST_SECONDS:
                # the actions of the burst may still be hits
                return
            self._flush_burst()
        expired = [
            (key, value)
            for key, value in self.pending.items()
            if now - value[0] > self.window + 2
        ]
        for key, (occurred, sid) in expired:
            del self.pending[key]
            rule = self.rules.get(key)
            if rule is not None:
                self._observe(rule, occurred, 0, sid)
        if self._time_deadline is None or now >= self._time_deadline:
            self._check_time_rules(now)
        self._trim_recent(now)

    def _check_time_rules(self, now):
        """resolve the rules of a time of day which has passed: misses"""
        self._time_deadline = None
        today = day_number(now)
        start = local_day(now)
        for rule in map(self.rules.get, self.time_rules):
            if rule.kind != "time" or rule.status in (
                "rejected",
                "accepted",
                "covered",
            ):
                continue
            if rule.last_eval_day >= today:
                continue
            deadline = start + (rule.trigger[1] + self.time_tolerance) * 60
            if now < deadline:
                continue
            rule.last_eval_day = today
            if self.in_state(rule.action):
                continue
            self._observe(rule, deadline, 0, self.snapshot(now))

    def next_deadline(self, now):
        """time of the next advance() which changes something"""
        times = [occurred + self.window + 2.5 for occurred, _ in self.pending.values()]
        if self._eval_queue and not self.background:
            # evaluation of touched rules continues
            times.append(now)
        times.extend(m[3] + SETTLE_SECONDS + 0.5 for m in self.moving.values())
        if self.burst:
            times.append(self.burst[-1][0] + BURST_SECONDS + 0.5)
        if self.leave_checks:
            times.append(self.leave_checks[0][0] + LEAVE_CONFIRM + 0.5)
        if self._time_deadline is None:
            self._time_deadline = self._next_time_rule(now)
        times.append(max(self._time_deadline, now + 1))
        return min(times)

    def _next_time_rule(self, now):
        """when the next time of day is over, the start of the next day at
        the latest"""
        today = day_number(now)
        start = local_day(now)
        times = [start + 86400]
        for rule in map(self.rules.get, self.time_rules):
            if rule.kind != "time" or rule.status in (
                "rejected",
                "accepted",
                "covered",
            ):
                continue
            if rule.last_eval_day >= today:
                deadline = start + 86400 + (rule.trigger[1] + self.time_tolerance) * 60
            else:
                deadline = start + (rule.trigger[1] + self.time_tolerance) * 60
            times.append(deadline)
        return min(times)

    # --- statistics ---

    def _excluded(self, rule):
        excluded = [f"{rule.action[0]}:"]
        if rule.kind == "event":
            excluded.append(f"{rule.trigger[0]}:{rule.trigger[1]}")
        else:
            # the time of a time rule is its trigger
            excluded.append(TIME_FEATURE)
        return excluded

    def observations(self, rule):
        """(outcome, features) of the observations with context"""
        return [(outcome, self.context(at)) for _, outcome, at in rule.observations]

    def base_rate(self, rule, now):
        """probability that the user does the action by chance within the
        window of the rule"""
        seconds = max(now - self.started, 3600.0)
        rate = self.action_counts.get(rule.action, 0) / seconds
        window = self.window if rule.kind == "event" else 2 * self.time_tolerance * 60
        return stats.chance(rate, window)

    def analyse(self, rule, now=None, details=False, observations=None, fit=True):
        """statistics of the rule under the conditions it needs: a few hard
        conditions if they are enough, otherwise a model over many values.
        observations: self.observations(rule) if already known; fit False
        uses a model only if it was fitted before. With both and a copy of
        the rule (copy_rule) it runs in another thread: it reads nothing
        else which changes."""
        now = time.time() if now is None else now
        if rule.kind == "idle":
            return self.idle_analysis(rule)
        if observations is None:
            observations = self.observations(rule)
        excluded = self._excluded(rule)
        training = self._training(observations, excluded)
        learned = self._learn_conditions(training, excluded)
        analysis = self._statistics(
            rule,
            observations,
            [conditions.matches_all(learned, f) for _, f in observations],
            now,
        )
        analysis["conditions"] = learned
        analysis["model"] = None
        if not self.qualifies(analysis):
            learned_model = self._learn_model(rule, training, excluded, fit)
            if learned_model is not None:
                with_model = self._statistics(
                    rule,
                    observations,
                    [model.predicts(learned_model, f) for _, f in observations],
                    now,
                )
                if self.qualifies(with_model) or not learned:
                    analysis = with_model
                    analysis["conditions"] = []
                    analysis["model"] = learned_model
        analysis["dependencies"] = (
            conditions.dependencies(observations, excluded) if details else []
        )
        return analysis

    def quick_analysis(self, rule, now=None):
        """statistics without conditions and linked values: reads no values
        of the history, fast enough for thousands of rules"""
        now = time.time() if now is None else now
        if rule.kind == "idle":
            return self.idle_analysis(rule)
        outcomes = [(o[1], None) for o in rule.observations]
        analysis = self._statistics(rule, outcomes, [True] * len(outcomes), now)
        analysis["conditions"] = []
        analysis["model"] = None
        analysis["dependencies"] = []
        return analysis

    def _statistics(self, rule, observations, mask, now):
        selected = [
            (o, obs) for o, obs, ok in zip(rule.observations, observations, mask) if ok
        ]
        streak = _streak(selected)
        confidence = _decayed_rate(selected, now)
        hits = sum(outcome for _, (outcome, _) in selected)
        total = len(selected)
        p0 = self.base_rate(rule, now)
        p_value = stats.binomial_tail(hits, total, p0)
        low, high = stats.wilson(hits, total)
        all_hits = sum(o for o, _ in observations)
        return {
            "streak": streak,
            "hits": hits,
            "total": total,
            "all_hits": all_hits,
            "all_total": len(observations),
            "confidence": round(confidence, 3),
            "wilson": (round(low, 3), round(high, 3)),
            "support": round(all_hits / max(self.user_actions, 1), 4),
            "coverage": round(
                all_hits / max(self.action_counts.get(rule.action, 0), 1), 3
            ),
            "chance": p0,
            "lift": round(confidence / p0, 1) if p0 > 0 else math.inf,
            "p_value": p_value,
            "delay": stats.median(rule.delays),
        }

    def _training(self, observations, excluded):
        """(training, validation, splits): the observations before the last
        min_streak hits, the ones from there on and the best split of each
        value in the training observations (computed once, the conditions
        and the model use it); None if there are too few hits"""
        hit_positions = [i for i, (outcome, _) in enumerate(observations) if outcome]
        if len(hit_positions) < self.min_streak:
            return None
        cut = hit_positions[-self.min_streak]
        training = observations[:cut]
        hits = sum(y for y, _ in training)
        # nothing a condition or a model could explain
        if len(training) - hits < conditions.MIN_EXPLAINED or hits < 2:
            return training, observations[cut:], []
        return (
            training,
            observations[cut:],
            conditions.feature_splits(training, excluded),
        )

    def _learn_conditions(self, training, excluded):
        """with thousands of context values some separate hits and misses by
        chance: the condition is learned from the observations before the
        last min_streak hits and has to predict these (forward validation),
        so "3 times in a row" are 3 times on new data"""
        if training is None or not training[2]:
            return []
        return conditions.learn(training[0], excluded, min_hits=2, splits=training[2])

    @staticmethod
    def copy_rule(rule):
        """a copy whose observations don't change while it is analysed"""
        copied = copy.copy(rule)
        copied.observations = rule.observations.copy()
        copied.conditions = list(rule.conditions or [])
        return copied

    def _learn_model(self, rule, training, excluded, fit=True):
        """the model over many values, learned like the conditions on the
        observations before the last min_streak hits; cached until the rule
        gets a new observation"""
        signature = (
            len(rule.observations),
            rule.observations.last_time,
        )
        cached = self._models.get(rule.key)
        if cached is not None and cached[0] == signature:
            return cached[1]
        if not fit:
            return cached[1] if cached else None
        if training is None or not training[2]:
            return None
        observations, validation, splits = training
        misses = sum(1 for y, _ in observations if not y)
        if len(observations) < MODEL_MIN_OBSERVATIONS or misses < MODEL_MIN_MISSES:
            return None
        if self._model_budget is not None:
            # a fit takes up to a second on a Pi: one per user action, the
            # others the next time
            if self._model_budget <= 0:
                return cached[1] if cached else None
            self._model_budget -= 1
        learned = model.learn(observations, validation, excluded, splits)
        self._models[rule.key] = (signature, learned)
        return learned

    def qualifies(self, analysis):
        return (
            analysis["streak"] >= self.min_streak
            and analysis["confidence"] >= self.min_confidence
            and analysis["p_value"] <= self.max_p_value
        )

    def _evaluate(self, rules, now):
        # several triggers before the same action (door, then motion): the
        # best one, the others are redundant while it is suggested
        by_action = {}
        self._model_budget = MODEL_FITS_PER_ROUND
        try:
            self._qualified(rules, now, by_action)
        finally:
            self._model_budget = None
        for action, items in by_action.items():
            self._suggest_best(action, items)

    def _evaluate_soon(self, rules, now):
        """like _evaluate, but at most EVAL_BUDGET seconds now, the rest in
        the next rounds. All rules of an action are analysed before the best
        of them is suggested, like in one round."""
        for rule in rules:
            group = self._eval_queue.setdefault(
                rule.action, {"rules": collections.OrderedDict(), "items": []}
            )
            group["now"] = now
            # touched again: analysed again with its new observation
            group["items"] = [item for item in group["items"] if item[0] is not rule]
            group["rules"][rule.key] = rule
        self._evaluate_queued()

    def has_evaluations(self):
        return bool(self._eval_queue)

    def next_evaluation(self):
        """(group, rule) of the next touched rule to analyse, None if there
        is none. finish_evaluation() has to be called with the analysis."""
        while self._eval_queue:
            action, group = next(iter(self._eval_queue.items()))
            while group["rules"]:
                _, rule = group["rules"].popitem(last=False)
                if rule.key in self.rules and self._may_suggest(rule):
                    return group, rule
            del self._eval_queue[action]
            self._suggest_group(action, group["items"])
        return None

    def finish_evaluation(self, group, rule, analysis):
        """the result of next_evaluation(). Dropped if the rule got a new
        observation meanwhile: it is queued again then."""
        if (
            self._eval_queue.get(rule.action) is group
            and rule.key not in group["rules"]
            and self._enough_evidence(analysis)
            and self.qualifies(analysis)
        ):
            group["items"].append((rule, analysis))

    def _evaluate_queued(self, budget=None):
        if self.background:
            return
        budget = EVAL_BUDGET if budget is None else budget
        deadline = time.monotonic() + budget
        self._model_budget = MODEL_FITS_PER_ROUND
        try:
            # at least one rule per round, so it always goes on
            first = True
            while self._eval_queue:
                action, group = next(iter(self._eval_queue.items()))
                if not self._analyse_group(group, deadline, first):
                    return
                first = False
                del self._eval_queue[action]
                self._suggest_group(action, group["items"])
        finally:
            self._model_budget = None

    def _analyse_group(self, group, deadline, first):
        """analyses the queued rules of an action until the deadline; True
        if all of them are done"""
        rules = group["rules"]
        while rules:
            if not first and time.monotonic() > deadline:
                return False
            first = False
            _, rule = rules.popitem(last=False)
            if rule.key not in self.rules or not self._may_suggest(rule):
                continue
            analysis = self.analyse(rule, group["now"])
            if self._enough_evidence(analysis) and self.qualifies(analysis):
                group["items"].append((rule, analysis))
        return True

    def _suggest_group(self, action, items):
        # rejected, accepted or deleted while the others were analysed
        items = [
            item
            for item in items
            if item[0].key in self.rules and item[0].status == "candidate"
        ]
        if items:
            self._suggest_best(action, items)

    def _qualified(self, rules, now, by_action):
        for rule in rules:
            if not self._may_suggest(rule):
                continue
            analysis = self.analyse(rule, now)
            if self._enough_evidence(analysis) and self.qualifies(analysis):
                by_action.setdefault(rule.action, []).append((rule, analysis))

    def _may_suggest(self, rule):
        """checks before the statistics: enough hits, no leaving, nothing
        which follows by itself and no switch off while someone is there"""
        if rule.status != "candidate" or rule.kind == "idle":
            return False
        hits = rule.observations.hits
        if hits < self.min_streak or _mostly_leaving(rule, hits):
            return False
        if _mostly_automatic(rule, hits) or self._automatic_action(rule.action):
            return False
        return not self.off_while_there(rule)

    # --- someone is there ---

    def rooms(self, device):
        """rooms of a device which say where it is: no generic ones and none
        named like a TYPE (autocreate puts all devices of a type there)"""
        types = self._types()
        return {
            room
            for room in self.device_info.get(device, {}).get("rooms", ())
            if room.lower() not in GENERIC_ROOMS and room not in types
        }

    def _types(self):
        if self._type_names is None:
            self._type_names = {
                info.get("type") for info in self.device_info.values()
            } - {None, ""}
        return self._type_names

    def same_area(self, trigger, device):
        """the sensor of the trigger watches the area of the device: a
        common room, or without rooms by behaviour (it switches the device
        on, or someone left with it)"""
        sensor_rooms = self.rooms(trigger[0])
        device_rooms = self.rooms(device)
        if sensor_rooms and device_rooms:
            return bool(sensor_rooms & device_rooms)
        for key in self.by_trigger.get(tuple(trigger), ()):
            rule = self.rules[key]
            if rule.action[0] != device or rule.kind != "event":
                continue
            if rule.leaves:
                return True
            command = rule.action[1].split(" ")[0].lower()
            hits = rule.observations.hits
            if command not in OFF_COMMANDS and hits >= self.min_streak:
                return True
        return False

    def off_while_there(self, rule):
        """switches a device off when its own area reports someone"""
        return presence_off(rule) and self.same_area(rule.trigger, rule.action[0])

    def devices_loaded(self, full):
        """device_info changed; with all devices the rooms are known:
        suggestions which switch off while someone is there go away"""
        self._type_names = None
        if full:
            self.withdraw_contrary()

    def withdraw_contrary(self):
        """suggestions which switch off while someone is there (older
        versions made them, or the rooms are known only now)"""
        for rule in self.rules.values():
            if rule.status == "suggested" and self.off_while_there(rule):
                self.withdrawn.append(rule.suggestion)
                rule.suggestion = None
                rule.status = "candidate"
                self._release_redundant(rule.action)

    @staticmethod
    def _enough_evidence(analysis):
        """conditions or a model picked out of many values need more hits
        than a rule which is right without them"""
        if not analysis.get("conditions") and not analysis.get("model"):
            return True
        return analysis["wilson"][0] >= MIN_CONDITIONAL_WILSON

    def _has_suggestion(self, action, kind):
        return any(
            self.rules[k].status in ("suggested", "accepted")
            and self.rules[k].kind == kind
            for k in self.by_action.get(action, ())
        )

    def _suggest_best(self, action, items):
        if self._has_suggestion(action, items[0][0].kind):
            for rule, _ in items:
                rule.status = "redundant"
            return
        items.sort(
            key=lambda item: (
                -item[1]["confidence"],
                item[1]["p_value"],
                item[1]["delay"] if item[1]["delay"] is not None else 0,
            )
        )
        best, analysis = items[0]
        best.status = "suggested"
        best.conditions = analysis["conditions"]
        best.model = analysis["model"]
        best.suggestion = self.next_id
        self.next_id += 1
        self.new_suggestions.append(best)
        for rule, _ in items[1:]:
            rule.status = "redundant"

    # --- user decisions ---

    def reject(self, rule):
        rule.status = "rejected"
        rule.suggestion = None
        self.ignored.add(rule.key)
        self._release_redundant(rule.action)

    def accept(self, rule, device):
        rule.status = "accepted"
        rule.accepted = device

    def cover(self, rule, names):
        """an existing automation does this already"""
        rule.status = "covered"
        rule.covered = names
        rule.suggestion = None
        self._release_redundant(rule.action)

    def _release_redundant(self, action):
        for key in self.by_action.get(action, ()):
            if self.rules[key].status == "redundant":
                self.rules[key].status = "candidate"

    def start_replay(self, start):
        """learn from logged history from start on: everything learned before
        is forgotten (rejected rules stay rejected)"""
        self._clear(start)
        self.state = {}
        self.features = {}
        self.deferred = {}

    def evaluate_deferred(self, now):
        """evaluate the rules of one action which got new observations in the
        replayed history; returns how many rules are left (call it again
        until 0, there is time for other work in between)"""
        if not self.deferred:
            return 0
        action = next(iter(self.deferred.values())).action
        rules = [
            rule
            for key, rule in list(self.deferred.items())
            if rule.action == action and self.deferred.pop(key) is rule
        ]
        self._evaluate([rule for rule in rules if rule.key in self.rules], now)
        return len(self.deferred)

    def finish_replay(self, now):
        while self.evaluate_deferred(now):
            pass
        self.deferred = None

    def set_automations(self, definitions):
        """definitions of the automations of FHEM (name -> DEF): which
        devices and times they name"""
        known = set(self.device_info)
        self.automations = {}
        self.automated_by = {}
        for name, definition in definitions.items():
            definition = str(definition or "")
            devices = set(_NAME.findall(definition)) & known
            devices.discard(name)
            times = sorted(
                int(h) * 3600 + int(m) * 60 + int(s or 0)
                for h, m, s in _TIME.findall(definition)
                if int(h) < 24
            )
            if not devices:
                continue
            self.automations[name] = {"devices": devices, "times": times}
            for device in devices:
                self.automated_by.setdefault(device, []).append(name)

    def replay_day(self, events):
        """before replay() of the events of one day: the events of the
        automations, a DOIF writes them after its commands"""
        self._automation_events = {}
        for event in events:
            if event[1] in self.automations:
                self._automation_events.setdefault(event[1], []).append(event[0])

    def _by_automation(self, timestamp, device):
        """an automation which names device probably caused its change"""
        return any(
            self._own_event_near(name, timestamp)
            or self._trigger_before(name, timestamp, device)
            or self._time_near(name, timestamp)
            for name in self.automated_by.get(device, ())
        )

    def _own_event_near(self, name, timestamp):
        times = self._automation_events.get(name, ())
        index = bisect.bisect_left(times, timestamp - AUTOMATION_GUARD_SECONDS)
        return (
            index < len(times) and times[index] <= timestamp + AUTOMATION_GUARD_SECONDS
        )

    def _trigger_before(self, name, timestamp, device):
        return any(
            0 <= timestamp - self._last_event.get(other, -1e12) <= TRIGGER_SECONDS
            for other in self.automations[name]["devices"]
            if other != device
        )

    def _time_near(self, name, timestamp):
        local = time.localtime(timestamp)
        second = local.tm_hour * 3600 + local.tm_min * 60 + local.tm_sec
        for moment in self.automations[name]["times"]:
            diff = abs(second - moment)
            if min(diff, 86400 - diff) <= AUTOMATION_TIME_SECONDS:
                return True
        return False

    def replay(self, events):
        """logged events (time, device, reading, value), sorted: like live
        events, but without set commands"""
        for timestamp, device, reading, value in events:
            self._advance_until(timestamp)
            if self.device_info.get(device, {}).get("automation"):
                # an automation did something, the changes right after it
                # might be caused by it
                self.last_automation = timestamp
            self.handle_event(timestamp, device, reading, value)
            self._last_event[device] = timestamp

    def _advance_until(self, timestamp):
        """advance() as the timer would have done it, every REPLAY_STEP
        seconds (open observations end 60 s after their trigger at the
        earliest, times of day are checked up to REPLAY_STEP later)"""
        if timestamp >= self._replayed + REPLAY_STEP:
            self.advance(timestamp)
            self._replayed = timestamp

    def reset(self):
        """forget everything learned, rejected rules stay rejected"""
        self._clear(time.time())
