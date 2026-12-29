import asyncio
import json
import logging
import random
import time

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.habits import conditions, importer, model, stats, twins
from fhempy.lib.habits import habits as habits_module
from fhempy.lib.habits.habits import definition, habits, notify_regexp, perl_condition
from fhempy.lib.habits.history import History
from fhempy.lib.habits.miner import (
    Miner,
    Observations,
    Rule,
    normalize_action,
    presence_off,
    trigger_value,
)
from fhempy.lib.habits.store import Store
from fhempy.lib.timeline.store import Store as TimelineStore

logger = logging.getLogger(__name__)

START = time.mktime((2026, 11, 2, 0, 0, 0, 0, 0, -1))


def dark(timestamp):
    hour = time.localtime(timestamp).tm_hour
    return hour >= 17 or hour < 7


def stored(m):
    """what the store writes and reads"""
    text = json.dumps(m.to_json(), default=lambda value: value.to_json())
    return json.loads(text)


def make_miner():
    m = Miner(now=START)
    m.started = START - 7 * 86400
    m.is_dark = dark
    m.device_info = {
        "light": {"sets": ["on", "off"], "actuator": True},
        "motion": {},
        "lux": {},
        "doif": {"automation": True},
    }
    m.handle_event(START, "light", "state", "off")
    return m


def evening(m, day, user=True, lux="5", act=True):
    """motion in the evening, the user (or an automation) switches on"""
    t = START + day * 86400 + 19 * 3600 + day * 60
    m.handle_event(t - 10, "lux", "illuminance", lux)
    m.handle_event(t, "motion", "motion", "on")
    if act:
        m.handle_set(t + 4, "light", "on", user)
        m.handle_event(t + 5, "light", "state", "on")
    m.advance(t + 100)
    m.handle_set(t + 3600, "light", "off", user)
    m.handle_event(t + 3601, "light", "state", "off")
    m.handle_event(t + 3700, "motion", "motion", "off")
    m.advance(t + 3800)


def noon(m, day, lux="500"):
    """motion at noon, nobody switches the light"""
    t = START + day * 86400 + 12 * 3600
    m.handle_event(t - 10, "lux", "illuminance", lux)
    m.handle_event(t, "motion", "motion", "on")
    m.advance(t + 70)
    m.handle_event(t + 200, "motion", "motion", "off")
    m.advance(t + 300)


def event_suggestions(m):
    return [r for r in m.suggestions() if r.kind == "event"]


def test_stats():
    assert stats.entropy(1, 2) == pytest.approx(1.0)
    assert stats.entropy(3, 3) == pytest.approx(0)
    assert stats.information_gain(3, 3, 3, 6) == pytest.approx(1.0)
    low, high = stats.wilson(3, 3)
    assert 0.4 < low < 0.5 and high == pytest.approx(1.0)
    assert stats.binomial_tail(3, 3, 0.1) == pytest.approx(0.001)
    assert stats.binomial_tail(0, 3, 0.1) == pytest.approx(1.0)
    assert stats.circular_mean_minutes([1430, 10]) == 0
    assert stats.minutes_apart(1430, 10) == 20


def test_split_with_missing_values():
    """the side above a threshold has another gain than the side below when
    some observations have no value"""
    observations = [
        (1, {"x:lux": 900.0}),
        (1, {"x:lux": 800.0}),
        (0, {"x:lux": 10.0}),
        (0, {"x:lux": 20.0}),
        (0, {}),
        (0, {}),
    ]
    split = conditions.feature_splits(observations)[0]
    assert (split["op"], split["v"], split["hits"], split["n"]) == (">", 400, 2, 2)
    assert split["gain"] == pytest.approx(stats.entropy(2, 6))


def test_normalize():
    assert normalize_action("on") == "on"
    assert normalize_action("pct 47") == "pct 50"
    assert normalize_action("desired-temp 21.3") == "desired-temp 21.5"
    assert normalize_action("toggle") is None
    assert normalize_action("statusRequest") is None
    assert normalize_action('on"; {system("x")}') is None
    assert trigger_value("on") == "on"
    assert trigger_value("21.5") is None
    assert trigger_value("1") == "1"
    assert trigger_value("T: 21.5 H: 50") is None
    assert trigger_value("set_on") is None


def test_conditions_find_lux():
    observations = [
        (1, {"x:lux": 5.0, "@weekend": "no"}),
        (1, {"x:lux": 20.0, "@weekend": "yes"}),
        (0, {"x:lux": 300.0, "@weekend": "no"}),
        (1, {"x:lux": 12.0, "@weekend": "no"}),
        (0, {"x:lux": 800.0, "@weekend": "yes"}),
    ]
    learned = conditions.learn(observations)
    assert learned == [{"f": "x:lux", "op": "<=", "v": 200}]
    # with 5 observations nearly any value would be linked
    assert conditions.dependencies(observations) == []
    deps = conditions.dependencies(observations * 3)
    assert deps[0]["f"] == "x:lux" and deps[0]["strength"] == pytest.approx(1.0)
    # weekend doesn't separate them, chance explains it
    assert [d["f"] for d in deps] == ["x:lux"]
    # nothing to separate: no condition
    assert conditions.learn([(1, {"x:lux": 5.0})] * 3) == []


def test_motion_light_is_suggested_with_condition():
    m = make_miner()
    # 2 days to learn the condition, 3 days in a row it has to be right
    for day in range(4):
        noon(m, day)
        evening(m, day)
    assert event_suggestions(m) == []
    for day in range(4, 5):
        noon(m, day)
        evening(m, day)
    rules = event_suggestions(m)
    assert [r.key for r in rules] == ["event|motion|motion|on|>|light|on"]
    rule = rules[0]
    assert rule.suggestion is not None
    # noon misses and evening hits: brightness or darkness explains it
    assert rule.conditions[0]["f"] in ("@dark", "lux:illuminance", "@time")
    analysis = m.analyse(rule, START + 5 * 86400, details=True)
    assert analysis["streak"] >= 3
    assert analysis["confidence"] == pytest.approx(1.0)
    assert analysis["p_value"] < 1e-6
    assert analysis["lift"] > 100
    # linked values need more observations
    for day in range(5, 9):
        noon(m, day)
        evening(m, day)
    analysis = m.analyse(rule, START + 9 * 86400, details=True)
    assert {d["f"] for d in analysis["dependencies"]} >= {"lux:illuminance", "@dark"}


def test_dates_and_times_are_no_values():
    assert trigger_value("2026-11-30T18:17:30.000+0100") is None
    assert trigger_value("18:17") is None
    assert trigger_value("on") == "on"
    m = make_miner()
    m.handle_event(START + 10, "tram", "departure", "2026-11-30T18:17:30")
    m.handle_event(START + 10, "tram", "serverTime", "1764523050")
    m.handle_event(START + 10, "lux", "illuminance", "300")
    assert "tram:departure" not in m.features
    assert "tram:serverTime" not in m.features
    assert "lux:illuminance" in m.features
    # stored before: not used any more
    m.load_history(
        [
            ("lux:illuminance", START, 300.0),
            ("tram:departure", START, "2026-11-30T18:17:30"),
            ("tram:serverTime", START, 1764523050.0),
        ]
    )
    assert m.history.names() == ["lux:illuminance"]


def test_not_before_three_in_a_row():
    m = make_miner()
    evening(m, 0)
    evening(m, 1)
    assert event_suggestions(m) == []
    # a miss in the evening breaks the streak
    evening(m, 2, act=False)
    evening(m, 3)
    evening(m, 4)
    assert event_suggestions(m) == []
    evening(m, 5)
    assert len(event_suggestions(m)) == 1


def test_automation_is_not_learned():
    m = make_miner()
    for day in range(5):
        evening(m, day, user=False)
    assert m.suggestions() == []
    assert m.user_actions == 0


def test_changes_caused_by_automations_are_no_wall_switch():
    m = make_miner()
    for day in range(5):
        t = START + day * 86400 + 19 * 3600
        m.handle_event(t, "motion", "motion", "on")
        # e.g. a DOIF publishes to MQTT, the light reports on without set
        m.handle_set(t + 1, "mqtt", "publish light/set ON", False)
        m.handle_event(t + 2, "light", "state", "on")
        m.handle_event(t + 3000, "light", "state", "off")
        m.advance(t + 3100)
    assert m.user_actions == 5  # only the "off" at the wall
    assert event_suggestions(m) == []


def test_automations_of_other_devices_dont_hide_wall_switches():
    """a busy FHEM: an automation switches some device every second, a lamp
    switched at the wall right then is still a user action"""
    m = make_miner()
    m.device_info["fan"] = {"sets": ["on", "off"], "actuator": True}
    m.device_info["mqtt"] = {"automation": True}
    t = START + 19 * 3600
    m.handle_set(t, "fan", "on", False)
    m.handle_event(t + 1, "light", "state", "ON")
    m.advance(t + 10)
    assert m.user_actions == 1
    # but a command to the MQTT broker might have switched any device
    m.handle_set(t + 100, "mqtt", "publish light/set OFF", False)
    m.handle_event(t + 101, "light", "state", "OFF")
    assert m.user_actions == 1


def test_wall_switch_is_learned():
    m = make_miner()
    for day in range(3):
        t = START + day * 86400 + 19 * 3600 + day * 60
        m.handle_event(t, "motion", "motion", "on")
        # zigbee2mqtt reports ON and OFF
        m.handle_event(t + 3, "light", "state", "ON")
        m.advance(t + 100)
        m.handle_event(t + 3000, "light", "state", "OFF")
        m.handle_event(t + 3100, "motion", "motion", "off")
        m.advance(t + 3200)
    assert [r.key for r in event_suggestions(m)] == [
        "event|motion|motion|on|>|light|on"
    ]


def test_channel_of_a_device_and_no_sensors():
    m = make_miner()
    m.device_info["relay"] = {"sets": ["state_l1", "state_l2"]}
    m.device_info["dummy_motion"] = {"sets": ["on", "off"], "sensor": True}
    m.handle_event(START, "relay", "state_l1", "OFF")
    m.handle_event(START, "dummy_motion", "state", "off")
    for day in range(3):
        t = START + day * 86400 + 19 * 3600 + day * 60
        m.handle_event(t, "motion", "motion", "on")
        m.handle_event(t + 2, "dummy_motion", "state", "on")
        # by hand, a few seconds later
        m.handle_event(t + 6, "relay", "state_l1", "ON")
        m.advance(t + 100)
        m.handle_event(t + 3000, "relay", "state_l1", "OFF")
        m.handle_event(t + 3001, "dummy_motion", "state", "off")
        m.advance(t + 3200)
    # the sensor is a trigger (the closest one), never an action
    assert [r.action for r in event_suggestions(m)] == [("relay", "state_l1 ON")]
    assert not any(r.action[0] == "dummy_motion" for r in m.rules.values())


def test_blind_moved_by_hand_and_media():
    m = make_miner()
    m.device_info["blind"] = {"sets": ["pct", "up", "down"]}
    m.device_info["radio"] = {"sets": ["play", "pause", "stop"]}
    m.handle_event(START, "blind", "pct", "0")
    m.handle_event(START, "radio", "state", "stopped")
    t = START + 8 * 3600
    # moved by hand: only the final position is the action
    for i, pct in enumerate((10, 40, 70, 100)):
        m.handle_event(t + i, "blind", "pct", str(pct))
    m.advance(t + 20)
    assert m.last_action == "blind pct 100"
    assert m.action_counts[("blind", "pct 100")] == 1
    # moved by FHEM: the changes while it moves are no user action
    m.handle_set(t + 100, "blind", "pct 0", False)
    for i, pct in enumerate((70, 40, 10, 0)):
        m.handle_event(t + 103 + i * 4, "blind", "pct", str(pct))
    m.advance(t + 200)
    assert m.user_actions == 1
    m.handle_event(t + 300, "radio", "state", "playing")
    m.advance(t + 310)
    assert m.last_action == "radio play"


def test_scene_is_no_habit():
    """a scene, script or group switches many devices within seconds: none
    of them is a habit, single lamps right before and after still are"""
    m = make_miner()
    lamps = [f"lamp{i}" for i in range(5)]
    for lamp in lamps:
        m.device_info[lamp] = {"sets": ["on", "off"], "actuator": True}
        m.handle_event(START, lamp, "state", "off")
    for day in range(5):
        t = START + day * 86400 + 19 * 3600 + day * 60
        m.handle_event(t, "motion", "motion", "on")
        # e.g. a scene in the app of the lights, one after another
        for i, lamp in enumerate(lamps):
            m.handle_event(t + 2 + i * 1.5, lamp, "state", "on")
        assert m.next_deadline(t + 9) <= t + 2 + 4 * 1.5 + 5
        m.advance(t + 100)
        for lamp in lamps:
            m.handle_event(t + 3000, lamp, "state", "off")
        m.advance(t + 3100)
        m.handle_event(t + 3200, "motion", "motion", "off")
    assert m.user_actions == 0
    assert m.scenes == 10
    assert event_suggestions(m) == []
    # three lamps switched together are still single actions
    t = START + 10 * 86400
    for lamp in lamps[:3]:
        m.handle_event(t, lamp, "state", "on")
    m.advance(t + 10)
    assert m.user_actions == 3


def test_action_after_action_only_when_dark():
    """kitchen light on by hand, then the radio, but only while it is dark:
    the context which separates hits and misses is learned, others not"""
    m = make_miner()
    m.device_info["kitchen"] = {"sets": ["on", "off"]}
    m.device_info["radio"] = {"sets": ["play", "stop"]}
    m.device_info["temp"] = {}
    m.handle_event(START, "kitchen", "state", "off")
    m.handle_event(START, "radio", "state", "stopped")
    for day in range(5):
        for hour, radio in ((6, True), (13, False)):
            t = START + day * 86400 + hour * 3600 + day * 300
            # the temperature varies, but has nothing to do with it
            m.handle_event(
                t - 30, "temp", "temperature", str(18 + (day * 7 + hour) % 5)
            )
            m.handle_set(t, "kitchen", "on", True)
            m.handle_event(t + 1, "kitchen", "state", "on")
            if radio:
                m.handle_set(t + 20, "radio", "play", True)
                m.handle_event(t + 21, "radio", "state", "playing")
            m.advance(t + 100)
            m.handle_set(t + 1800, "kitchen", "off", True)
            m.handle_event(t + 1801, "kitchen", "state", "off")
            m.handle_set(t + 1800, "radio", "stop", True)
            m.handle_event(t + 1802, "radio", "state", "stopped")
            m.advance(t + 1900)
    rules = [r for r in event_suggestions(m) if r.action == ("radio", "play")]
    assert [r.trigger for r in rules] == [("kitchen", "state", "on")]
    assert rules[0].conditions == [{"f": "@dark", "op": "==", "v": "yes"}]


def test_any_reading_can_be_the_condition():
    """not only built-in context: any reading of any device, here a text
    reading of a device with many other unrelated readings"""
    m = make_miner()
    m.device_info["tv"] = {"sets": ["on", "off"]}
    m.handle_event(START, "tv", "state", "off")
    for i in range(30):
        m.handle_event(START, f"noise{i}", "value", str(i))
    for day in range(6):
        for hour, mode in ((10, "cinema"), (16, "normal")):
            t = START + day * 86400 + hour * 3600
            for i in range(30):
                m.handle_event(
                    t - 60, f"noise{i}", "value", str((day * 13 + i * 7 + hour) % 50)
                )
            # long before: context, not trigger
            m.handle_event(t - 600, "beamer", "mode", mode)
            m.handle_event(t, "motion", "motion", "on")
            if mode == "cinema":
                m.handle_set(t + 5, "tv", "on", True)
                m.handle_event(t + 6, "tv", "state", "on")
            m.advance(t + 100)
            m.handle_set(t + 1800, "tv", "off", True)
            m.handle_event(t + 1801, "tv", "state", "off")
            m.handle_event(t + 1900, "motion", "motion", "off")
            m.advance(t + 2000)
    rules = [r for r in event_suggestions(m) if r.action == ("tv", "on")]
    assert [r.trigger for r in rules] == [("motion", "motion", "on")]
    assert rules[0].conditions[0]["f"] in ("beamer:mode", "@time")


def test_busy_reading_is_kept_for_old_observations():
    """lux changes every minute, far more often than the history keeps per
    reading: its value at the time of each observation must survive"""
    m = make_miner()
    # same time every day, only the brightness then decides
    days = [(0, True), (1, False), (2, True), (3, False), (4, True), (5, True)]
    days += [(6, True)]
    for day, bright_evening in days:
        start = START + day * 86400
        t = start + 19 * 3600
        for minute in range(0, 1440, 2):
            at = start + minute * 60
            if abs(at - t) < 300:
                value = 5 if bright_evening else 900
            else:
                value = 300 + (minute % 7) * 40
            m.handle_event(at, "lux", "illuminance", str(value))
            if at < t <= at + 120:
                m.handle_event(t, "motion", "motion", "on")
                if bright_evening:
                    m.handle_set(t + 4, "light", "on", True)
                    m.handle_event(t + 5, "light", "state", "on")
                m.advance(t + 100)
                m.handle_set(t + 1800, "light", "off", True)
                m.handle_event(t + 1801, "light", "state", "off")
                m.handle_event(t + 1900, "motion", "motion", "off")
        m.advance(start + 86399)
    assert len(m.history.series["lux:illuminance"][0]) > 400
    rules = [r for r in event_suggestions(m) if r.action == ("light", "on")]
    assert [r.trigger for r in rules] == [("motion", "motion", "on")]
    condition = rules[0].conditions[0]
    assert (condition["f"], condition["op"]) == ("lux:illuminance", "<=")
    assert 5 <= condition["v"] < 900


def test_times_of_observations_are_kept_up_to_date():
    m = make_miner()
    assert m._pinned_times() == []
    for day in range(4):
        noon(m, day)
        evening(m, day)
    expected = {o[2] for r in m.rules.values() for o in r.observations}
    assert m._pinned_times() == sorted(expected)


def test_store_keeps_series_and_rules(tmp_path):
    m = make_miner()
    for day in range(5):
        noon(m, day)
        evening(m, day)
    store = Store(str(tmp_path / "habits" / "habits.db"))
    store.open()
    assert not store.merge_due()
    cleared, inserted = m.history.take_changes()
    assert cleared
    store.write(inserted, m.to_json(), m.history.snapshot())
    # thinned out values are left out when they are loaded
    for i in range(500):
        m.handle_event(START + 6 * 86400 + i * 60, "power", "power", str(i * 10))
    cleared, inserted = m.history.take_changes()
    assert not cleared and inserted
    store.write(inserted)
    store.close()

    store = Store(str(tmp_path / "habits" / "habits.db"))
    store.open()
    state, rows = store.load()
    rows = list(rows)
    store.close()
    loaded = make_miner()
    loaded.load(state)
    loaded.load_history(rows)
    assert loaded.history.series == m.history.series
    assert isinstance(loaded.history.series["lux:illuminance"][1][0], float)
    assert sorted(loaded.rules) == sorted(m.rules)
    assert [r.key for r in event_suggestions(loaded)] == [
        r.key for r in event_suggestions(m)
    ]


def _value(day, k):
    """deterministic values between 0 and 1"""
    state = (day * 1000 + k + 1) * 2654435761 % 2**32
    for _ in range(4):
        state ^= (state << 13) % 2**32
        state ^= state >> 17
        state ^= (state << 5) % 2**32
    return round(state / 2**32, 3)


def test_many_values_together_give_a_model():
    """the light is switched when at least five of six values are on, no two
    hard conditions describe that: a model over all values"""
    m = make_miner()
    names = [f"v{k}:value" for k in range(6)]
    for day in range(200):
        t = START + day * 86400 + 19 * 3600
        values = [1.0 if _value(day, k) > 0.5 else 0.0 for k in range(6)]
        for k, value in enumerate(values):
            m.handle_event(t - 300, f"v{k}", "value", str(value))
        for i in range(10):
            m.handle_event(t - 300, f"noise{i}", "value", str(_value(day, 10 + i)))
        m.handle_event(t, "motion", "motion", "on")
        if sum(values) >= 5:
            m.handle_set(t + 4, "light", "on", True)
            m.handle_event(t + 5, "light", "state", "on")
        m.advance(t + 100)
        m.handle_set(t + 1800, "light", "off", True)
        m.handle_event(t + 1801, "light", "state", "off")
        m.handle_event(t + 1900, "motion", "motion", "off")
        m.advance(t + 2000)
    rules = [r for r in event_suggestions(m) if r.action == ("light", "on")]
    assert [r.trigger for r in rules] == [("motion", "motion", "on")]
    rule = rules[0]
    assert rule.model is not None and rule.conditions == []
    used = {item["f"] for item in rule.model["features"]}
    # the values which matter, hardly any noise
    assert len(used & set(names)) >= 5
    noise = sum(
        item["share"] for item in model.importance(rule.model) if item["f"] not in names
    )
    assert noise < 0.25
    # the automation asks habits, the model can't be a notify condition
    assert definition(rule, "hb_1", "hb") == (
        "hb_1 notify motion:motion:.on set hb decide hb_1"
    )
    assert model.predicts(rule.model, dict.fromkeys(names, 1.0))
    assert not model.predicts(rule.model, dict.fromkeys(names, 0.0))
    shares = model.importance(rule.model)
    assert sum(item["share"] for item in shares) == pytest.approx(1.0)


def test_sensor_twins_are_merged():
    """one motion sensor in two integrations: learned only once"""
    m = make_miner()
    m.handle_event(START, "motion2", "occupancy", "off")
    for day in range(6):
        t = START + day * 86400 + 19 * 3600 + day * 60
        m.handle_event(t, "motion", "motion", "on")
        m.handle_event(t + 0.5, "motion2", "occupancy", "ON")
        m.handle_event(t + 3, "light", "state", "on")
        m.advance(t + 100)
        m.handle_event(t + 3000, "light", "state", "off")
        m.handle_event(t + 3100, "motion", "motion", "off")
        m.handle_event(t + 3100.4, "motion2", "occupancy", "OFF")
        m.advance(t + 3200)
    assert m.twins.twins == {"motion:motion": "motion2:occupancy"}
    # the one which changed more often stays (the first motion had no
    # value before)
    assert not any(
        r.trigger[0] == "motion" for r in m.rules.values() if r.kind == "event"
    )
    assert [r.key for r in event_suggestions(m)] == [
        "event|motion2|occupancy|ON|>|light|on"
    ]
    # persistence
    copy = Miner(now=START)
    copy.load(stored(m))
    assert copy.twins.twin_of("motion:motion") == "motion2:occupancy"
    assert copy.twins.split("motion:motion")
    assert copy.twins.twin_of("motion:motion") is None


def _lamps(m, other, echo, days=6):
    """light is switched by FHEM, other changes at the same time"""
    m.handle_event(START, other, "state", "off")
    for day in range(days):
        t = START + day * 86400 + 12 * 3600
        for i, value in enumerate(("on", "off")):
            m.handle_set(t + i * 600, "light", value, True)
            m.handle_event(t + i * 600 + 0.5, "light", "state", value)
            if echo:
                # the same lamp in a second integration reports without set
                m.handle_event(t + i * 600 + 1, other, "state", value.upper())
            else:
                # a lamp of a group: set at the same time by the group
                m.handle_set(t + i * 600, other, value, False)
                m.handle_event(t + i * 600 + 1, other, "state", value.upper())
            m.advance(t + i * 600 + 100)


def test_lamp_twin_needs_an_echo_of_a_set():
    m = make_miner()
    m.device_info["lamp2"] = {"sets": ["ON", "OFF"], "actuator": True}
    _lamps(m, "lamp2", echo=True)
    assert m.twins.twin_of("lamp2:state") == "light:state"
    assert m.twins.device("lamp2") == "light"
    # a set to the twin is an action at the one which stays
    before = m.action_counts[("light", "on")]
    t = START + 10 * 86400
    m.handle_set(t, "lamp2", "ON", True)
    m.advance(t + 10)
    assert m.action_counts[("light", "on")] == before + 1
    assert not any(r.action[0] == "lamp2" for r in m.rules.values())
    # "if light on then lamp2 ON" is never suggested: lamp2 follows by
    # itself within a second, before and after they are twins
    assert not [r for r in m.suggestions() if r.action[0] == "lamp2"]


def test_lamps_of_a_group_are_no_twins():
    m = make_miner()
    m.device_info["lamp2"] = {"sets": ["ON", "OFF"], "actuator": True}
    _lamps(m, "lamp2", echo=False)
    assert m.twins.twin_of("lamp2:state") is None
    assert m.twins.twin_of("light:state") is None


def test_rarely_together_are_no_twins():
    m = make_miner()
    m.handle_event(START, "door", "state", "closed")
    m.handle_event(START, "window", "state", "closed")
    for day in range(30):
        t = START + day * 86400 + 8 * 3600
        value = "open" if day % 2 == 0 else "closed"
        m.handle_event(t, "door", "state", value)
        if day < 12:
            # opened together the first days
            m.handle_event(t + 1, "window", "state", value)
        else:
            m.handle_event(t + 300, "window", "state", value)
        if day == 11:
            assert m.twins.twins == {"window:state": "door:state"}
    assert m.twins.twins == {}


def test_pairs_of_readings_are_limited(monkeypatch):
    """readings which only happen to have the same value at the same time"""
    monkeypatch.setattr(twins, "MAX_PAIRS", 200)
    learned = twins.Twins()
    learned.together[("a:x", "b:x")] = -100
    rnd = random.Random(1)
    now = START
    for step in range(20000):
        now += 0.3
        learned.observe(now, f"dev{rnd.randrange(60)}", "state", rnd.choice("ab"))
        if step % 400 == 0:
            # the same door in two integrations between all the others
            learned.observe(now, "door", "contact", f"v{step}")
            learned.observe(now + 0.1, "door2", "state", f"v{step}")
        assert len(learned.together) <= 200
    assert set(*learned.twins.items()) == {"door2:state", "door:contact"}
    # split by the user, stays known
    assert learned.together[("a:x", "b:x")] == -100
    assert learned.together[("door2:state", "door:contact")] == 50

    # a file of an older version with too many pairs
    data = learned.to_json()
    data["together"] += [[[f"o{i}:s", "p:s"], 1] for i in range(500)]
    loaded = twins.Twins()
    loaded.load(data)
    assert len(loaded.together) == 100
    assert loaded.together[("door2:state", "door:contact")] == 50


def test_already_on_is_no_miss():
    m = make_miner()
    for day in range(3):
        evening(m, day)
        # light already on at the second motion: nothing to observe
        t = START + day * 86400 + 19 * 3600 + 600
        m.handle_set(t - 100, "light", "on", False)
        m.handle_event(t - 99, "light", "state", "on")
        m.handle_event(t, "motion", "motion", "off")
        m.handle_event(t + 1, "motion", "motion", "on")
        m.advance(t + 100)
        m.handle_set(t + 200, "light", "off", False)
        m.handle_event(t + 201, "light", "state", "off")
    assert len(event_suggestions(m)) == 1


def test_time_rule_and_reject_and_persistence():
    m = make_miner()
    for day in range(4):
        t = START + day * 86400 + 22 * 3600 + 30 * 60 + day * 120
        m.handle_event(t - 3600, "light", "state", "on")
        m.handle_set(t, "light", "off", True)
        m.handle_event(t + 1, "light", "state", "off")
        m.advance(t + 3600)
    # the "on" at the wall an hour before is a habit too
    assert {r.action for r in m.suggestions() if r.kind == "time"} == {
        ("light", "on"),
        ("light", "off"),
    }
    rules = [r for r in m.suggestions() if r.action == ("light", "off")]
    assert 22 * 60 + 30 <= rules[0].trigger[1] <= 22 * 60 + 36
    restored = Miner()
    restored.load(stored(m))
    assert restored.by_suggestion(rules[0].suggestion).key == rules[0].key
    restored.reject(restored.by_suggestion(rules[0].suggestion))
    assert rules[0].key in restored.ignored
    restored.reset()
    assert restored.rules == {} and rules[0].key in restored.ignored


def test_definitions():
    m = make_miner()
    for day in range(5):
        noon(m, day)
        evening(m, day)
    rule = event_suggestions(m)[0]
    rule.conditions = [{"f": "lux:illuminance", "op": "<=", "v": 40.0}]
    assert definition(rule, "habits_1") == (
        'habits_1 notify motion:motion:.on {if (ReadingsNum("lux","illuminance",1e9)'
        ' <= 40) {fhem("set light on")}}'
    )
    rule.conditions = []
    assert (
        definition(rule, "habits_1") == "habits_1 notify motion:motion:.on set light on"
    )
    assert notify_regexp(("door", "state", "open")) == "door:open"
    assert notify_regexp(("rgr", "state", "gone home")) == "rgr:gone.home"
    assert (
        perl_condition(
            [
                {"f": "@dark", "op": "==", "v": "yes"},
                {"f": "@weekend", "op": "!=", "v": "yes"},
                {"f": "@time", "op": "<=", "v": 1049},
                {"f": "rgr:state", "op": "==", "v": "home"},
            ]
        )
        == '!isday() && !$we && $hms lt "17:30" && ReadingsVal("rgr","state","") eq "home"'
    )


class FakeFhem:
    def __init__(self):
        self.commands = []

    async def send(self, hash, cmd, fields=None):
        self.commands.append(cmd)
        if "fhempy_habitsDevices" in cmd:
            return {
                "light": ["HUEDevice", "light", "", "Hallway light", "on off"],
                "motion": ["MQTT2_DEVICE", "", "", "Hallway motion", ""],
                "lux": ["MQTT2_DEVICE", "", "", "Garden", ""],
                "tablets": ["fhempy", "", "dashboard", "", ""],
                "hb": ["fhempy", "", "habits", "", ""],
            }
        if "fhempy_habitsSnapshot" in cmd:
            return {"light": {"state": "off"}, "lux": {"illuminance": "500"}}
        if "sunrise_abs" in cmd:
            return "07:00:00,17:00:00"
        if "fhempy_habitsCovered" in cmd:
            return ""
        if "$defs{" in cmd:
            return 0
        if "keys %defs" in cmd:
            return 0
        return "ok"


@pytest.mark.asyncio
async def test_habits_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("hb", None)
    mock_fhem.attributes["hb"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mock_fhem.command_define.clear()
    mock_fhem.command_attr.clear()

    module = habits(logger)
    hash = {"NAME": "hb", "FHEMPYTYPE": "habits"}
    assert await module.Define(hash, ["hb", "fhempy", "habits"], {}) is None
    for _ in range(100):
        if mock_fhem.readings["hb"].get("state") == "learning":
            break
        await asyncio.sleep(0.05)
    assert mock_fhem.readings["hb"]["state"] == "learning"
    assert any("fhempy_setSetRecorder('hb', 1)" in c for c in fake.commands)
    # nothing learned yet: the history is read first (here there is none)
    for _ in range(100):
        if "history" in mock_fhem.readings["hb"]:
            break
        await asyncio.sleep(0.05)
    assert mock_fhem.readings["hb"]["history"].startswith("learned from 0 ")

    module.miner.started = time.time() - 30 * 86400
    base = time.time() - 3 * 86400
    for day in range(3):
        t = base + day * 86400
        await fhem.dispatch_recorded_events(
            "hb",
            [
                [[f"{t:.3f}", "motion", "motion: on"], [f"{t + 5:.3f}", "light", "on"]],
                {},
                # tapped on the dashboard: a user action
                [[f"{t + 4:.3f}", "light", "on", "fhempy", "tablets"]],
            ],
        )
        # the counter is shown right away, not only with a suggestion
        assert mock_fhem.readings["hb"]["user_actions"] == module.miner.user_actions
        assert module.miner.user_actions >= 1
        assert "user actions, last: light on" in await module.get_candidates(hash, {})
        assert module.get_twins(hash, {}).startswith("No twins")
        assert "no twin" in await module.set_separate(hash, {"reading": "a:b"})
        await fhem.dispatch_recorded_events(
            "hb",
            [
                [
                    [f"{t + 3600:.3f}", "light", "off"],
                    [f"{t + 3700:.3f}", "motion", "motion: off"],
                ],
                {},
                [[f"{t + 3599:.3f}", "light", "off", "user", "FHEMWEB"]],
            ],
        )
    # the analysis runs in the background
    await module._evaluation
    assert mock_fhem.readings["hb"]["suggestions"] >= 1
    text = await module.Get(hash, ["hb", "suggestions"], {})
    assert "When Hallway motion: motion on" in text
    number = module.miner.by_suggestion(1).suggestion
    details = await module.Get(hash, ["hb", "rule", str(number)], {})
    assert "p-value" in details and "Wilson" in details
    html = module.suggestions_html()
    assert "set hb accept 1" in html

    # DOIF switching is no user action
    assert not module.is_user("auto", "DOIF")
    assert not module.is_user("fhempy", "hb")
    assert module.is_user("user", "telnet")

    result = await module.Set(hash, ["hb", "accept", "1"], {})
    assert result.startswith("Created hb_1")
    assert mock_fhem.command_define[-1].startswith("hb_1 notify motion:motion:.on")
    assert "hb_1 room Habits" in mock_fhem.command_attr
    assert "suggestion_1" not in mock_fhem.readings["hb"]
    assert await module.Set(hash, ["hb", "accept", "1"], {}) == "Unknown suggestion 1"

    # an automation with a model over many values asks habits
    rule = module.miner.by_suggestion(None) or next(
        r for r in module.miner.rules.values() if r.status == "accepted"
    )
    rule.model = {
        "bias": -2.0,
        "threshold": 0.5,
        "features": [
            {
                "f": "lux:illuminance",
                "kind": "num",
                "mean": 300.0,
                "std": 100.0,
                "w": -3.0,
            }
        ],
    }
    assert "Garden illuminance ↓" in module.describe_model(rule.model)
    module.miner.handle_event(time.time(), "light", "state", "off")
    module.miner.handle_event(time.time(), "lux", "illuminance", "500")
    fake.commands.clear()
    assert await module.Set(hash, ["hb", "decide", "hb_1"], {}) == ""
    assert not any("CommandSet" in c for c in fake.commands)
    assert "not switched" in mock_fhem.readings["hb"]["last_decision"]
    module.miner.handle_event(time.time(), "lux", "illuminance", "5")
    assert await module.Set(hash, ["hb", "decide", "hb_1"], {}) == ""
    assert any("CommandSet(undef, 'light on')" in c for c in fake.commands)
    assert await module.Set(hash, ["hb", "decide", "other"], {}) == (
        "other is no automation of hb"
    )

    await module.Undefine(hash)
    store = Store(str(tmp_path / ".fhempy" / "habits" / "hb.db"))
    store.open()
    saved, rows = store.load()
    rows = list(rows)
    store.close()
    assert rows
    assert any(r["status"] == "accepted" for r in saved["rules"])


def test_store_sorts_the_new_values_once_a_day(tmp_path, monkeypatch):
    """Sorting every value into the table of the series right away wrote more
    than a gigabyte a day"""
    history = History()
    store = Store(str(tmp_path / "habits.db"))
    store.open()

    def count(table):
        return store._db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    history.take_changes()
    for i in range(500):
        history.record("power:power", START + i, float(1000 * (i % 7)))
        history.record("lamp:state", START + i, "on" if i % 2 else "off")
    store.write(history.take_changes()[1])
    assert (count("series"), count("pending")) == (0, 1000)
    now = time.time()
    monkeypatch.setattr("time.time", lambda: now + 86401)
    assert store.merge_due()
    history.record("power:power", START + 500, 12345.0)
    inserted = history.take_changes()[1]
    store.write(inserted, None, history.snapshot())
    assert not store.merge_due()
    assert (count("series"), count("pending")) == (history.total, 0)
    store.close()

    store.open()
    assert not store.merge_due()
    _, rows = store.load()
    rows = list(rows)
    store.close()
    loaded = History()
    loaded.load_rows(rows)
    assert loaded.series == history.series


def test_series_stored_too_long_are_thinned_out_when_loaded():
    pins = [START + 3]
    history = History(lambda: pins)
    history.load_rows([("power:power", START + i, float(i * 10)) for i in range(5000)])
    times, values = history.series["power:power"]
    assert len(times) == 400 == history.total
    # still known: the value of the observation
    assert history.at(START + 3)["power:power"] == 30.0
    assert values[-1] == 49990.0


def test_parse_logged_events():
    t = time.mktime((2026, 11, 30, 8, 0, 0, 0, 0, -1))
    assert importer.parse_filelog_line("2026-11-30_08:00:00 lamp on\n") == (
        t,
        "lamp",
        "state",
        "on",
    )
    assert importer.parse_filelog_line(
        "2026-11-30_08:00:00.250 lamp brightness: 50"
    ) == (t + 0.25, "lamp", "brightness", "50")
    assert importer.parse_filelog_line("garbage") is None
    assert importer.parse_dblog_row("2026-11-30 08:00:00\tlamp\tstate\ton") == (
        t,
        "lamp",
        "state",
        "on",
    )
    # the same event in the timeline and in a FileLog only once
    merged = importer.merge(
        [(t + 0.3, "lamp", "state", "on")],
        [(t, "lamp", "state", "on"), (t + 5, "lamp", "state", "off")],
    )
    assert [e[3] for e in merged] == ["on", "off"]
    ranges = importer.days(t, 3)
    assert len(ranges) == 3 and ranges[-1][1] == t and ranges[0][0] < ranges[1][0]


def test_filelog_is_read_day_by_day(tmp_path):
    path = tmp_path / "lamp-2026.log"
    path.write_text(
        "2026-11-28_19:00:00 lamp on\n"
        "2026-11-28_20:00:00 lamp off\n"
        "2026-11-29_19:00:00 lamp on\n"
        "2026-11-30_19:00:00 lamp on\n"
    )
    assert importer.filelog_files([str(tmp_path / "lamp-%Y.log")]) == [str(path)]
    now = time.mktime((2026, 11, 30, 23, 0, 0, 0, 0, -1))
    source = importer.FileLogSource([str(path)], 0)
    counts = [len(source.day(start, end)) for start, end in importer.days(now, 4)]
    source.close()
    assert counts == [0, 2, 1, 1]


def _history_evening(day):
    """logged: motion, then the light at the wall, without set commands"""
    t = START + day * 86400 + 19 * 3600 + day * 60
    return [
        (t, "motion", "motion", "on"),
        (t + 5, "light", "state", "on"),
        (t + 3600, "light", "state", "off"),
        (t + 3700, "motion", "motion", "off"),
    ]


def test_log_of_a_gateway_is_no_trigger():
    m = make_miner()
    m.device_info["bridge"] = {}
    for day in range(5):
        t = START + day * 86400 + 19 * 3600 + day * 60
        m.handle_event(t - 1, "bridge", "log_level", "info")
        m.handle_set(t, "light", "on", True)
        m.handle_event(t + 1, "light", "state", "on")
        m.advance(t + 100)
        m.handle_set(t + 3600, "light", "off", True)
        m.handle_event(t + 3601, "light", "state", "off")
        m.advance(t + 3700)
    assert m.user_actions == 10
    assert not [r for r in m.rules.values() if r.trigger[0] == "bridge"]


def test_hub_reporting_the_actions_of_many_devices_is_no_trigger():
    m = make_miner()
    m.device_info.update(
        {
            "hub": {},
            "lamp2": {"sets": ["on", "off"]},
            "lamp3": {"sets": ["on", "off"]},
        }
    )
    for device in ("lamp2", "lamp3"):
        m.handle_event(START, device, "state", "off")
    for day in range(6):
        for index, device in enumerate(("light", "lamp2", "lamp3")):
            t = START + day * 86400 + 19 * 3600 + index * 900
            # reported right before and after the command
            m.handle_event(t - 0.5, "hub", "report", "busy")
            m.handle_set(t, device, "on", True)
            m.handle_event(t + 0.5, device, "state", "on")
            m.handle_event(t + 1, "hub", "report", "idle")
            m.advance(t + 100)
            m.handle_set(t + 300, device, "off", True)
            m.handle_event(t + 300.5, device, "state", "off")
            m.advance(t + 400)
    assert ("hub", "report") in m.relays
    assert not [r for r in m.rules.values() if r.trigger[0] == "hub"]
    # learned again after a restart
    other = Miner(now=START)
    other.load(stored(m))
    assert ("hub", "report") in other.relays


def _stay(m, day, gap=180, leave=True):
    """evening in the room: light on by hand, motion every few minutes, then
    off by hand when leaving (the motion sensor stays quiet)"""
    t = START + day * 86400 + 19 * 3600
    m.handle_event(t, "motion", "motion", "on")
    m.handle_set(t + 4, "light", "on", True)
    m.handle_event(t + 5, "light", "state", "on")
    moment = t
    while moment + gap < t + 3600:
        moment += gap
        m.handle_event(moment, "motion", "motion", "on")
        m.handle_event(moment + 60, "motion", "motion", "off")
        m.advance(moment + 61)
    # walking out
    m.handle_event(moment + 100, "motion", "motion", "on")
    m.handle_set(moment + 105, "light", "off", True)
    m.handle_event(moment + 106, "light", "state", "off")
    m.handle_event(moment + 160, "motion", "motion", "off")
    m.advance(moment + 200)
    m.advance(moment + 700)
    return t


def test_leaving_the_room_teaches_no_motion_then_off():
    m = make_miner()
    for day in range(6):
        _stay(m, day)
    keys = [r.key for r in m.suggestions()]
    # the last motion was someone walking out: no "motion, then off"
    assert "event|motion|motion|on|>|light|off" not in keys
    rule = m.rules["idle|motion|motion|on|>|light|off"]
    assert rule.status == "suggested"
    analysis = m.analyse(rule)
    # quiet up to 3 minutes while someone was there
    assert analysis["minutes"] == 4
    assert analysis["hits"] == 6 and analysis["wrong"] == 0
    text = definition(rule, "habits_1")
    assert text == (
        "habits_1 notify motion:motion:.on "
        "defmod habits_1_timer at +00:04:00 set light off"
    )
    # saved and loaded
    other = Miner(now=START)
    other.load(stored(m))
    loaded = other.rules[rule.key]
    assert loaded.kind == "idle" and loaded.gaps == rule.gaps


def test_motion_again_after_switching_off_is_no_leaving():
    m = make_miner()
    for day in range(6):
        t = START + day * 86400 + 19 * 3600
        m.handle_event(t, "motion", "motion", "on")
        m.handle_set(t + 10, "light", "off", True)
        m.handle_event(t + 11, "light", "state", "off")
        # still in the room, e.g. switched off to watch TV
        m.handle_event(t + 120, "motion", "motion", "on")
        m.advance(t + 1000)
    assert not [r for r in m.rules.values() if r.kind == "idle"]


def _off_after_motion(m, sensor="motion"):
    for day in range(10):
        t = START + day * 86400 + (15 + (day * 5) % 8) * 3600
        m.handle_event(t - 1000, "light", "state", "on")
        m.advance(t - 900)
        m.handle_event(t, sensor, "occupancy", "true")
        m.handle_set(t + 30, "light", "off", True)
        m.handle_event(t + 31, "light", "state", "off")
        m.advance(t + 60)
        m.handle_event(t + 100, sensor, "occupancy", "false")
        # motion again, nobody left
        m.handle_event(t + 400, sensor, "occupancy", "true")
        m.advance(t + 1000)
    return m.rules[f"event|{sensor}|occupancy|true|>|light|off"]


def test_switching_off_when_someone_is_in_the_room_is_no_habit():
    m = make_miner()
    m.device_info["motion"] = {"sensor": True, "type": "PIR", "rooms": ["Bath"]}
    m.device_info["light"] = {"type": "Lamp", "rooms": ["Bath", "Lights"]}
    rule = _off_after_motion(m)
    hits = rule.observations.hits
    assert hits == 10 and rule.leaves == 0
    # someone is in the bathroom: switching its light off is no habit
    assert rule.status == "candidate"


def test_motion_in_another_room_may_switch_off():
    m = make_miner()
    m.device_info["motion"] = {"sensor": True, "type": "PIR", "rooms": ["Living"]}
    m.device_info["light"] = {"type": "Lamp", "rooms": ["Bath"]}
    # moved to the living room, bathroom light off
    assert _off_after_motion(m).status == "suggested"


def test_rooms_named_like_a_type_say_nothing():
    m = make_miner()
    m.device_info["motion"] = {"type": "MQTT2_DEVICE", "rooms": ["MQTT2_DEVICE"]}
    m.device_info["light"] = {
        "type": "MQTT2_DEVICE",
        "rooms": ["MQTT2_DEVICE", "hidden"],
    }
    assert m.rooms("light") == set()
    # no rooms: the sensor which switches the light on is in its area
    trigger = ("motion", "occupancy", "true")
    assert not m.same_area(trigger, "light")
    on = Rule("event", trigger, ("light", "on"), START)
    on.observations = Observations([[START + i * 3600, 1, 0] for i in range(3)])
    m._add_rule(on)
    assert m.same_area(trigger, "light")


def test_presence_off_only_for_presence_and_off():
    def rule(trigger, action):
        return Rule("event", trigger, action, START)

    assert presence_off(rule(("pir", "occupancy", "true"), ("lamp", "off")))
    assert presence_off(rule(("pir", "state", "motion"), ("lamp", "off")))
    assert not presence_off(rule(("pir", "occupancy", "false"), ("lamp", "off")))
    assert not presence_off(rule(("pir", "occupancy", "true"), ("lamp", "on")))
    # window open, then heating off is a real habit
    assert not presence_off(rule(("window", "state", "open"), ("heater", "off")))
    assert not presence_off(Rule("idle", ("pir", "motion", "on"), ("lamp", "off"), 0))


def test_old_suggestion_switching_off_when_someone_is_there_is_withdrawn():
    m = make_miner()
    rule = Rule("event", ("pir", "occupancy", "true"), ("lamp", "off"), START)
    rule.status = "suggested"
    rule.suggestion = 7
    m._add_rule(rule)
    m.devices_loaded(full=True)
    # rooms not known: kept
    assert rule.status == "suggested"
    m.device_info["pir"] = {"rooms": ["Bath"]}
    m.device_info["lamp"] = {"rooms": ["Bath"]}
    m.devices_loaded(full=True)
    assert rule.status == "candidate" and rule.suggestion is None
    assert m.withdrawn == [7]


def test_conditions_need_more_than_three_hits():
    enough = Miner._enough_evidence
    assert enough({"conditions": [], "model": None, "wilson": (0.44, 1.0)})
    # 3 of 3 under conditions picked out of many values
    assert not enough({"conditions": [1], "model": None, "wilson": (0.44, 1.0)})
    assert not enough({"conditions": [], "model": "fit", "wilson": (0.44, 1.0)})
    # 4 of 4
    assert enough({"conditions": [1], "model": None, "wilson": (0.51, 1.0)})


@pytest.mark.asyncio
async def test_candidates_answer_before_fhem_gives_up(monkeypatch):
    module = habits(logger)
    module.hash = {"NAME": "hb"}
    m = make_miner()
    # misses and hits, not enough yet for a suggestion
    for day in range(2):
        noon(m, day)
        evening(m, day)
    module.miner = m
    slow = []
    analyse = module._analyse

    async def slow_analyse(rule, details, fit):
        slow.append(rule.key)
        await asyncio.sleep(0.2)
        return await analyse(rule, details, fit)

    monkeypatch.setattr(module, "_analyse", slow_analyse)
    began = time.monotonic()
    first = await module.get_candidates(module.hash, {})
    # statistics right away, the linked values follow
    assert time.monotonic() - began < 0.1
    assert "When motion: motion on" in first
    assert "being computed" in first
    await module._details_task
    second = await module.get_candidates(module.hash, {})
    assert "being computed" not in second
    assert len(slow) == len(set(slow))

    # get rule: the analysis goes on after FHEM gave up, the next get has it
    monkeypatch.setattr(habits_module, "ANSWER_SECONDS", 0.05)

    async def compute():
        await asyncio.sleep(0.2)
        return "result"

    assert "still computing" in await module._answer("x", compute)
    await asyncio.sleep(0.3)
    assert await module._answer("x", compute) == "result"


def test_device_following_another_by_itself_is_no_habit():
    m = make_miner()
    m.device_info.update(
        {
            "lamp_a": {"sets": ["on", "off", "color_temp"]},
            "lamp_b": {"sets": ["on", "off", "color_temp"]},
        }
    )
    m.handle_event(START, "lamp_a", "color_mode", "xy")
    m.handle_event(START, "lamp_b", "color_temp", "300")
    for day in range(6):
        t = START + day * 86400 + 20 * 3600
        # a group or a bridge: lamp b follows lamp a within a fraction of
        # a second, without set command
        m.handle_event(t, "lamp_a", "color_mode", "color_temp")
        m.handle_event(t + 0.3, "lamp_b", "color_temp", "186")
        m.advance(t + 100)
        m.handle_event(t + 3600, "lamp_a", "color_mode", "xy")
        m.handle_event(t + 3600.3, "lamp_b", "color_temp", "300")
        m.advance(t + 3700)
    assert m.user_actions >= 6
    rule = m.rules["event|lamp_a|color_mode|color_temp|>|lamp_b|color_temp 186"]
    assert rule.coupled >= 5
    # neither "when lamp a, then lamp b" nor "every day at 20:00"
    assert m.suggestions() == []
    other = Miner(now=START)
    other.load(stored(m))
    assert other.coupled_actions[("lamp_b", "color_temp 186")] == 6


def test_suggestion_as_doif_draft_for_the_editor():
    from fhempy.lib.doif_editor import parser
    from fhempy.lib.habits.habits import doif_draft
    from fhempy.lib.habits.miner import Rule

    rule = Rule("event", ("motion", "motion", "on"), ("light", "on"), START)
    rule.conditions = [
        {"f": "lux:illuminance", "op": "<=", "v": 200.0},
        {"f": "@dark", "op": "==", "v": "yes"},
        {"f": "@time", "op": ">", "v": 1019},
    ]
    draft = doif_draft(rule)
    assert draft["def"] == (
        '([motion:motion] eq "on" and [?lux:illuminance] <= 200 and '
        "[?{sunset()}-{sunrise()}] and [?17:00-23:59]) (set light on)"
    )
    idle = Rule("idle", ("motion", "motion", "on"), ("light", "off"), START)
    idle.minutes = [4]
    assert doif_draft(idle) == {
        "def": '(["^motion$:^motion: on$"]) (set light off)',
        "attrs": {"wait": "240", "do": "always resetwait"},
    }
    timed = Rule("time", ("@time", 450, ""), ("blind", "up"), START)
    assert doif_draft(timed)["def"] == "([07:30]) (set blind up)"
    # the editor understands all of them as building blocks
    for item in (draft, doif_draft(idle), doif_draft(timed)):
        model = parser.parse_rule(item["def"], item["attrs"])
        assert model["error"] == ""
        assert parser.generate_definition(model) == item["def"]
    # a model over many values only habits can decide
    rule.model = {"features": []}
    assert doif_draft(rule) is None


@pytest.mark.asyncio
async def test_suggestion_saved_in_the_editor_counts_as_accepted(mocker):
    mock_fhem.mock_module(mocker)
    module = habits(logger)
    module.hash = {"NAME": "hb"}
    m = make_miner()
    for day in range(5):
        noon(m, day)
        evening(m, day)
    module.miner = m
    rule = event_suggestions(m)[0]
    draft = json.loads(
        await module.get_draft(module.hash, {"suggestion": rule.suggestion})
    )
    assert draft["editable"] and draft["def"].endswith("(set light on)")
    # the detail page of habits links to the editor
    assert f"#habit=hb:{rule.suggestion}" in module.suggestions_html("automations")
    assert "#habit=" not in module.suggestions_html("")

    async def send(hash, cmd, fields=None):
        return "1" if "di_motion" in cmd else "0"

    mocker.patch.object(fhem, "sendCommandHash", send)
    mocker.patch.object(module, "save", mocker.AsyncMock())
    mocker.patch.object(module, "update_readings", mocker.AsyncMock())
    number = rule.suggestion
    assert "doesn't exist" in await module.set_adopted(
        module.hash, {"suggestion": number, "automation": "missing"}
    )
    result = await module.set_adopted(
        module.hash, {"suggestion": number, "automation": "di_motion"}
    )
    assert "di_motion" in result
    assert rule.status == "accepted" and rule.accepted == "di_motion"
    assert rule.suggestion is None


def test_history_is_replayed():
    m = make_miner()
    m.start_replay(START)
    events = [(START, "light", "state", "off")]
    for day in range(4):
        events.extend(_history_evening(day))
    m.replay(events)
    m.advance(START + 5 * 86400)
    assert m.user_actions == 8
    # evaluated once at the end of a day, not after each action
    assert event_suggestions(m) == []
    assert m.deferred
    while m.evaluate_deferred(START + 5 * 86400):
        pass
    m.finish_replay(START + 5 * 86400)
    assert m.deferred is None
    assert [r.key for r in event_suggestions(m)] == [
        "event|motion|motion|on|>|light|on"
    ]


def test_history_of_an_automation_is_no_user_action():
    m = make_miner()
    m.start_replay(START)
    events = [(START, "light", "state", "off")]
    for day in range(4):
        t = START + day * 86400 + 19 * 3600
        events.extend(
            [
                (t, "motion", "motion", "on"),
                # a DOIF switched the light
                (t + 1, "doif", "state", "cmd_1"),
                (t + 2, "light", "state", "on"),
            ]
        )
    m.replay(events)
    m.advance(START + 5 * 86400)
    assert m.user_actions == 0
    assert m.suggestions() == []


def _replay_with_automations(day_events):
    m = make_miner()
    m.device_info.update(
        {"night_at": {"automation": True}, "motion_notify": {"automation": True}}
    )
    m.set_automations(
        {
            "doif": "([motion:motion] eq 'on') (set light on)",
            "motion_notify": "motion:motion:.on set light on",
            "night_at": "*22:30 set light off",
            "unrelated": "set other on",
        }
    )
    m.start_replay(START)
    events = [(START, "light", "state", "off")]
    for day in range(4):
        events.extend(day_events(START + day * 86400 + 19 * 3600))
    events.sort()
    m.replay_day(events)
    m.replay(events)
    m.advance(START + 5 * 86400)
    return m


def test_history_doif_writes_its_readings_after_the_command():
    m = _replay_with_automations(
        lambda t: [
            (t + 300, "light", "state", "on"),
            (t + 300.2, "doif", "state", "cmd_1"),
            (t + 3600, "light", "state", "off"),
            (t + 3600.1, "doif", "state", "cmd_2"),
        ]
    )
    assert m.user_actions == 0
    assert m.automated_changes == 8


def test_history_notify_has_no_event_but_its_trigger():
    m = _replay_with_automations(
        lambda t: [
            (t, "motion", "motion", "on"),
            (t + 1.5, "light", "state", "on"),
            # 22:30 of the at
            (t + 3.5 * 3600 + 20, "light", "state", "off"),
        ]
    )
    assert m.user_actions == 0
    assert m.suggestions() == []


def test_history_hand_switched_device_of_an_automation_is_learned():
    m = _replay_with_automations(
        lambda t: [
            (t + 600, "light", "state", "on"),
            (t + 3600, "light", "state", "off"),
        ]
    )
    assert m.user_actions == 8
    assert m.automated_changes == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("with_timeline", [True, False])
async def test_habits_module_starts_with_history(
    mocker, tmp_path, monkeypatch, with_timeline
):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("hh", None)
    mock_fhem.attributes["hh"] = {}
    now = time.time()
    events = []
    for day in range(1, 5):
        t = now - day * 86400
        events.extend(
            [
                (t, "motion", "motion", "on", "story"),
                (t + 5, "light", "state", "on", "tech"),
                (t + 3600, "light", "state", "off", "tech"),
                (t + 3700, "motion", "motion", "off", "story"),
            ]
        )
    log = tmp_path / "log" / "all.log"
    log.parent.mkdir()
    if with_timeline:
        # the timeline has all events: FileLog and DbLog aren't read
        def write_timeline():
            timeline = TimelineStore(str(tmp_path / ".fhempy" / "timeline" / "tl.db"))
            timeline.open()
            timeline.add([(*e, "light") for e in events], {}, {})
            timeline.close()

        # like the timeline module: a slow disk doesn't block the event loop
        await asyncio.to_thread(write_timeline)
        log.write_text("")
    else:
        lines = [
            time.strftime("%Y-%m-%d_%H:%M:%S", time.localtime(t))
            + (f" {d} {v}" if r == "state" else f" {d} {r}: {v}")
            for t, d, r, v, _ in events
        ]
        log.write_text("\n".join(sorted(lines)) + "\n")
    fake = FakeFhem()

    async def send(hash, cmd, fields=None):
        if cmd == habits_module.HISTORY_SOURCES:
            assert not with_timeline
            return f"FileLog\t{log}\t{log}"
        return await fake.send(hash, cmd, fields)

    mocker.patch.object(fhem, "sendCommandHash", send)
    module = habits(logger)
    hash = {"NAME": "hh", "FHEMPYTYPE": "habits"}
    assert await module.Define(hash, ["hh", "fhempy", "habits"], {}) is None
    for _ in range(200):
        if "history" in mock_fhem.readings.get("hh", {}):
            break
        await asyncio.sleep(0.05)
    assert mock_fhem.readings["hh"]["history"].startswith("learned from 16 ")
    # the first "on" has no value before it
    assert module.miner.user_actions == 7
    assert "When Hallway motion: motion on" in module.get_suggestions(hash, {})
    # the current values of FHEM count again after the history
    assert module.miner.state[("lux", "illuminance")] == "500"
    # while the history is replayed in another thread nothing reads it
    module._importing = []
    assert "still learning" in module.get_suggestions(hash, {})
    assert "still learning" in await module.set_accept(hash, {"suggestion": 1})
    module._importing = None
    await module.Undefine(hash)


def test_big_filelog_starts_at_the_first_day(tmp_path):
    """years in one log file: the lines before the first day aren't read"""
    path = tmp_path / "big.log"
    start = time.mktime((2025, 1, 1, 0, 0, 0, 0, 0, -1))
    with open(path, "w") as handle:
        for i in range(60000):
            stamp = time.strftime("%Y-%m-%d_%H:%M:%S", time.localtime(start + i * 600))
            handle.write(f"{stamp} sensor temperature: {i % 30}\n")
    since = start + 50000 * 600
    offset = importer._start(str(path), since)
    assert 0 < offset < path.stat().st_size
    with open(path) as handle:
        handle.seek(offset)
        first = importer.parse_filelog_line(handle.readline())
    # at most 64 kB of lines before since are read
    assert first[0] <= since
    assert offset > path.stat().st_size * 0.8
    source = importer.FileLogSource([str(path)], since)
    events = source.day(since, since + 86400)
    source.close()
    assert len(events) == 144
    assert events[0][0] == since


def test_all_texts_exist_in_every_language():
    """The history import failed with KeyError 'reading' when FHEM's
    language was DE."""
    texts = habits_module.TEXTS
    for lang in texts:
        assert set(texts[lang]) == set(texts["EN"]), lang
    for lang in texts:
        for phase in ("reading", "replaying", "evaluating"):
            line = texts[lang]["importing"].format(
                percent=5, day=1, days=30, phase=texts[lang][phase], left=""
            )
            assert texts[lang][phase] in line


@pytest.mark.asyncio
async def test_stored_history_is_loaded_outside_the_event_loop(
    mocker, tmp_path, monkeypatch
):
    """Loading a long stored history blocked the event loop (and FHEM) for
    seconds at every start on a Raspberry Pi."""
    import threading

    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("hl", None)
    mock_fhem.attributes["hl"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    module = habits(logger)
    loop_thread = threading.get_ident()
    threads = []
    release = threading.Event()

    def load_history(rows):
        threads.append(threading.get_ident())
        release.wait(5)

    mocker.patch.object(module.miner, "load_history", side_effect=load_history)
    hash = {"NAME": "hl", "FHEMPYTYPE": "habits"}
    assert await module.Define(hash, ["hl", "fhempy", "habits"], {}) is None
    for _ in range(100):
        if threads:
            break
        await asyncio.sleep(0.02)
    assert threads and threads[0] != loop_thread
    # while loading, gets and sets answer "busy" instead of reading half
    # loaded data
    assert await module.Get(hash, ["hl", "candidates"], {}) == module.text("busy")
    release.set()
    for _ in range(100):
        if module._loaded:
            break
        await asyncio.sleep(0.02)
    assert module._loaded
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_suggestions_in_the_notification_center(mocker):
    from fhempy.lib.core import notify

    mock_fhem.mock_module(mocker)
    module = habits(logger)
    module.hash = {"NAME": "hb"}
    m = make_miner()
    for day in range(5):
        noon(m, day)
        evening(m, day)
    module.miner = m
    rules = [r for r in m.suggestions() if r.status == "suggested"]
    assert rules
    sent = []

    async def listener(command):
        sent.append(command.split(" ")[0])

    notify._pending.clear()
    notify.register(listener)
    try:
        await module.notify_suggestions(rules[:1])
        item = notify.pending()["hb:suggestions"]
        number = rules[0].suggestion
        assert item["title"]["EN"] == "New automation suggested"
        assert item["message"].startswith("- ") and "set light on" in item["message"]
        assert item["actions"][0]["cmd"] == f"set hb accept {number}"
        assert item["actions"][1]["cmd"] == f"set hb reject {number}"
        assert item["actions"][2]["url"] == "?detail=hb"
        # unchanged: not sent again
        await module.notify_suggestions(rules[:1])
        assert sent == ["publish"]
        await module.notify_suggestions([])
        assert notify.pending()["hb:suggestions"] is None
        assert sent == ["publish", "withdraw"]
    finally:
        notify.unregister(listener)


def test_evaluation_continues_in_the_next_rounds(monkeypatch):
    """with no time left in a round, the touched rules are evaluated in the
    next rounds and lead to the same suggestion"""
    from fhempy.lib.habits import miner as miner_module

    monkeypatch.setattr(miner_module, "EVAL_BUDGET", 0)
    m = make_miner()
    for day in range(5):
        noon(m, day)
        evening(m, day)
    # each advance() evaluates at most one rule beyond the budget
    assert m._eval_queue or event_suggestions(m)
    now = START + 6 * 86400
    if m._eval_queue:
        assert m.next_deadline(now) == now
    for _ in range(200):
        if not m._eval_queue:
            break
        m.advance(now)
    assert not m._eval_queue
    rules = event_suggestions(m)
    assert [r.key for r in rules] == ["event|motion|motion|on|>|light|on"]


def test_evaluation_in_the_background_suggests_the_same():
    m = make_miner()
    m.background = True
    for day in range(5):
        noon(m, day)
        evening(m, day)
        # nothing is analysed by advance() and no timer is needed for it
        assert m.has_evaluations() and not event_suggestions(m)
        while (job := m.next_evaluation()) is not None:
            group, rule = job
            m.finish_evaluation(group, rule, m.analyse(rule, START + day * 86400))
        if event_suggestions(m):
            break
    assert [r.key for r in event_suggestions(m)] == [
        "event|motion|motion|on|>|light|on"
    ]


def test_background_result_of_a_changed_rule_is_dropped():
    """a new observation while the rule is analysed: analysed again"""
    m = make_miner()
    m.background = True
    for day in range(4):
        noon(m, day)
        evening(m, day)
    group, rule = m.next_evaluation()
    m._evaluate_soon([rule], START + 5 * 86400)
    m.finish_evaluation(group, rule, m.analyse(rule, START + 5 * 86400))
    assert all(item[0] is not rule for item in group["items"])
    assert rule.key in group["rules"]


def test_history_drop_keeps_pinned_values_fast():
    """values valid at pinned times and the ones before stay, the oldest
    others are dropped; with many pins it must not check all of them"""
    import random

    from fhempy.lib.habits import history

    rnd = random.Random(5)
    for _ in range(200):
        times = sorted(rnd.sample(range(10000), rnd.randint(2, 60)))
        pins = sorted(rnd.sample(range(-100, 10100), rnd.randint(0, 30)))
        expected = set()
        for pin in pins:
            if pin < times[0]:
                continue
            index = sum(1 for t in times if t <= pin) - 1
            expected.add(index)
            if index > 0:
                expected.add(index - 1)
        kept = {i for i in range(len(times)) if pins and history._kept(times, pins, i)}
        assert kept == expected

    h = history.History(lambda: list(range(0, 2_000_000, 7)))
    for i in range(history.MAX_PER_SERIES + 1):
        h.record("power", 1_000_000 + i * 10.0, float(i))
    started = time.monotonic()
    h._drop("power", 40, h.pinned())
    assert time.monotonic() - started < 0.05


def test_observations_are_kept_as_numbers():
    observations = Observations([[START, 1, START - 1]])
    copied = observations.copy()
    observations.append((START + 60, 0, START + 59))
    assert list(copied) == [(START, 1, START - 1)]
    assert list(observations)[1] == (START + 60, 0, START + 59)
    assert (observations.hits, observations.last_time) == (1, START + 60)
    assert list(observations.contexts) == [START - 1, START + 59]
    for i in range(200):
        observations.append((START + 100 + i, i % 2, START))
    assert len(observations) == 150
    assert next(iter(observations))[0] == START + 150
    assert (Observations().hits, Observations().last_time) == (0, 0)


def test_memory_of_the_history():
    """Each reading keeps hundreds of values, thousands of readings fit into a
    few megabytes only if the values are shared"""
    history = History()
    for i in range(10):
        # equal texts, but different objects like from FHEM
        history.record("door:state", START + i, "".join(["op", "en"[: 1 + i % 2]]))
    values = history.series["door:state"][1]
    assert values[0] is values[2]
    first, second = history.at(START + 3), history.at(START + 4)
    assert {id(name) for name in first} == {id(name) for name in second}


def test_contexts_are_read_again_when_they_were_forgotten():
    m = make_miner()
    for day in range(4):
        evening(m, day)
    m.context(START + 86400)
    assert m._contexts
    m.forget_contexts()
    assert not m._contexts
    before = m.context(START + 86400)
    m.forget_contexts()
    assert m.context(START + 86400) == before


def test_a_damaged_rule_does_not_lose_the_others(tmp_path):
    m = make_miner()
    for day in range(4):
        evening(m, day)
    state = stored(m)
    assert len(state["rules"]) > 1
    state["rules"][0]["observations"] = [[None, 1]]
    store = Store(str(tmp_path / "habits.db"))
    store.open()
    store.write([], state)
    loaded = make_miner()
    loaded.load(store.load()[0])
    store.close()
    assert len(loaded.rules) == len(state["rules"]) - 1
