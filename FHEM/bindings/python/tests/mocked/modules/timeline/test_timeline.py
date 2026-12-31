import asyncio
import datetime
import json
import logging
import os
import random
import re
import sqlite3
import time

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.timeline import away, classify, running, search, story, why
from fhempy.lib.timeline import timeline as timeline_module
from fhempy.lib.timeline.store import (
    MERGE_SECONDS,
    Store,
    add_hour,
    day_of,
    day_start,
    events_source,
    hourly_source,
)
from fhempy.lib.timeline.timeline import (
    FREQUENT_PER_HOUR,
    FREQUENT_QUIET,
    SKIP_EVENTS,
    matches,
    parse_rules,
    thin_out,
    timeline,
    visible_rows,
)

logger = logging.getLogger(__name__)

INFOS = {
    "door": {"TYPE": "dummy", "room": "Hall", "alias": "Terrace door"},
    "hall": {"TYPE": "MQTT2_DEVICE", "room": "Hall", "alias": "Hallway"},
    "rgr": {"TYPE": "RESIDENTS", "room": "Residents"},
    "light1": {"TYPE": "HUEDevice", "room": "Living", "alias": "Light sofa"},
    "light2": {"TYPE": "HUEDevice", "room": "Living", "alias": "Light table"},
    "light3": {"TYPE": "HUEDevice", "room": "Living", "alias": "Light corner"},
    "smoke": {"TYPE": "dummy", "room": "Hall"},
    "trv": {"TYPE": "MQTT2_DEVICE", "room": "Living", "alias": "Heizung Wohnzimmer"},
}


def test_classify():
    c = classify.classify
    hall = INFOS["hall"]
    assert c(INFOS["door"], "state", "open") == ("story", "security")
    assert c(hall, "contact", "open") == ("story", "security")
    assert c(hall, "occupancy", "true") == ("story", "presence")
    assert c(hall, "linkquality", "120") == ("tech", "devices")
    assert c(hall, "last_seen", "2026-10-26 10:00") == ("tech", "devices")
    assert c(hall, "battery", "87") == ("tech", "devices")
    trv = INFOS["trv"]
    assert c(trv, "desired-temp", "20") == ("story", "climate")
    # the echo of "set trv desired-temp 20" and settings of the thermostat
    assert c(trv, "desired-temp", "set desired-temp 20") == ("tech", "devices")
    assert c(trv, "child_lock", "UNLOCK") == ("tech", "devices")
    assert c(trv, "window", "CLOSED") == ("story", "climate")
    assert c(INFOS["door"], "window", "closed") == ("story", "security")
    assert c(hall, "battery", "low") == ("story", "devices")
    assert c(hall, "temperature", "21.5 °C") == ("trend", "climate")
    assert c(hall, "power", "1,5 W") == ("trend", "energy")
    assert c(hall, "desired-temp", "21") == ("story", "climate")
    # stateFormat summaries and pending commands
    assert c(hall, "state", "T: 21.5 H: 50") == ("tech", "devices")
    assert c(hall, "state", "set_on") == ("tech", "devices")
    assert c(INFOS["light1"], "state", "on") == ("story", "light")
    assert c(INFOS["rgr"], "state", "absent") == ("story", "presence")
    # the fan of a ceiling fan with light, its speed is a curve
    assert c(hall, "fan", "on") == ("story", "devices")
    assert c(hall, "fan_pct", "40") == ("trend", "devices")
    assert c({"TYPE": "notify", "room": "x"}, "state", "active")[0] == "tech"
    # helper dummies without room and devices in room hidden
    assert c({"TYPE": "dummy"}, "state", "on")[0] == "tech"
    assert c({"TYPE": "HUEDevice", "room": "hidden"}, "state", "on")[0] == "tech"
    # unknown text readings are details
    assert c(hall, "action", "single")[0] == "tech"
    generic = {"TYPE": "MQTT2_DEVICE", "room": "x", "genericDeviceType": "light"}
    assert classify.device_category(generic) == "light"


def test_on_change():
    attr = "event-on-change-reading"
    assert classify.on_change({attr: ".*"}, "temperature")
    assert classify.on_change({attr: "battery,temp.*:0.5"}, "temperature")
    assert not classify.on_change({attr: "battery"}, "temperature")
    assert not classify.on_change({attr: "(broken"}, "temperature")
    assert not classify.on_change({}, "temperature")


def test_skip_events_regexp():
    # FHEM uses the same regexp (Perl) for "device:reading: value"
    skip = re.compile(SKIP_EVENTS)
    assert skip.match("hall:linkquality: 120")
    assert skip.match("hall:RSSI: -70")
    assert skip.match("hall:last_seen: 2026-10-26T10:00:00")
    assert not skip.match("hall:state: on")
    assert not skip.match("hall:contact: open")
    # never matches across the reading name
    assert not skip.match("hall:state: T: 21 voltage: 3")


def test_hidden_rules_with_values():
    rules = parse_rules("Router:status:booting|reconnecting Sensor.*:* door:state")
    assert matches(rules, "Router", "status", "booting")
    assert matches(rules, "Router", "status", " Reconnecting ")
    assert not matches(rules, "Router", "status", "online")
    assert not matches(rules, "Router", "uptime", "booting")
    assert matches(rules, "Sensor1", "battery", "ok")
    assert matches(rules, "door", "state", "open")
    assert not matches(rules, "door2", "state", "open")
    # a value may contain ":", an invalid regexp is taken literally
    assert matches(parse_rules("clock:time:12:30"), "clock", "time", "12:30")
    assert matches(parse_rules("dev:r:a(b"), "dev", "r", "a(b")
    story_rows = [
        (1, "Router", "status", "booting", "devices"),
        (2, "Router", "status", "online", "devices"),
        (3, "Router", "status", "booting", "devices"),
    ]
    assert visible_rows(rules, story_rows) == [story_rows[1]]
    assert visible_rows([], story_rows) is story_rows
    # the rule the "only this value" buttons build
    assert matches(parse_rules("d:r:set\\sto\\s21\\.5\\x3b"), "d", "r", "set to 21.5;")


def at(seconds):
    return 1_790_000_000 + seconds


def build(rows, absences=(), now=None):
    return story.build_entries(
        [(at(s), d, r, v, c) for s, d, r, v, c in rows],
        INFOS,
        [(at(s), at(e) if e is not None else None) for s, e in absences],
        now or at(100_000),
    )


def test_curve_changed():
    # GPS coordinates moving in the 4th decimal, a reading staying the same
    assert not story.changed(47.5012, 47.5018)
    assert not story.changed(21.0, 21.0)
    assert not story.changed(1013.2, 1013.6)
    assert story.changed(20.4, 20.6)
    assert story.changed(1013, 1015)
    # small values still count
    assert story.changed(0.012, 0.018)
    assert story.changed(-0.5, 0.5)
    assert not story.changed(None, None)


def test_story_durations_and_bundling():
    entries = build(
        [
            (0, "door", "state", "open", "security"),
            (300, "door", "state", "closed", "security"),
            (400, "hall", "occupancy", "true", "presence"),
            (460, "hall", "occupancy", "false", "presence"),
            (600, "hall", "occupancy", "true", "presence"),
            (660, "hall", "occupancy", "false", "presence"),
            (900, "hall", "motion", "nomotion", "presence"),
        ]
    )
    assert [e["text"] for e in entries] == ["Terrace door open", "Hallway true"]
    door, hall = entries
    assert door["end"] == at(300) and door["count"] == 1 and not door["running"]
    assert hall["count"] == 2 and hall["end"] == at(660)
    assert not door["alert"]


def test_story_repeated_states():
    # devices which report their state again (e.g. Alexa) don't split entries
    entries = build(
        [
            (0, "light1", "state", "off", "light"),
            (0, "light1", "state", "on", "light"),
            (2760, "light1", "state", "on", "light"),
            (2760, "light1", "state", "off", "light"),
            (11_640, "light1", "state", "off", "light"),
            (11_640, "light1", "state", "on", "light"),
            (15_240, "light1", "state", "on", "light"),
        ],
        now=at(20_000),
    )
    assert [(e["value"], e["ts"], e["end"], e["running"]) for e in entries] == [
        ("off", at(0), None, False),
        ("on", at(0), at(2760), False),
        ("on", at(11_640), None, True),
    ]
    assert entries[1]["count"] == 1 and entries[2]["count"] == 1


def test_story_over_midnight(tmp_path):
    """each day on its own shows how long the light was on"""
    module = timeline(logger)
    module.infos = INFOS
    module.store = Store(str(tmp_path / "t.db"))
    module.store.open()
    midnight = day_start("2026-01-06")
    on, again, off = midnight - 3600, midnight - 1800, midnight + 1800
    module.store.add(
        [
            (on - 7200, "light1", "state", "off", "story", "light"),
            (on, "light1", "state", "on", "story", "light"),
            (again, "light1", "state", "on", "story", "light"),
            (off, "light1", "state", "off", "story", "light"),
            # on again shortly after: an own entry of the new day
            (off + 60, "light1", "state", "on", "story", "light"),
            (off + 7200, "light1", "state", "off", "story", "light"),
            # already closed the day before
            (on + 1, "door", "state", "closed", "story", "security"),
            (off, "door", "state", "closed", "story", "security"),
            # the end of motion is no entry
            (midnight - 60, "hall", "motion", "motion", "story", "presence"),
            (midnight + 60, "hall", "motion", "nomotion", "story", "presence"),
        ],
        {},
        {},
    )

    def day(start):
        rows = module.with_context(
            module.store.story(start, start + 86400), start, start + 86400
        )
        entries = story.build_entries(
            rows, INFOS, [], midnight + 36000, start, start + 86400
        )
        return [
            (e["text"], e["ts"], e.get("since"), e["end"], e["running"])
            for e in entries
        ]

    assert day(midnight - 86400) == [
        ("Light sofa off", on - 7200, None, None, False),
        ("Light sofa on", on, None, off, False),
        ("Terrace door closed", on + 1, None, None, False),
        ("Hallway motion", midnight - 60, None, midnight + 60, False),
    ]
    assert day(midnight) == [
        ("Light sofa off", off, on, None, False),
        ("Light sofa on", off + 60, None, off + 7200, False),
    ]
    module.store.close()


def test_story_off_again_is_no_change():
    # off, a hidden or ignored "initializing" after a reconnect, off again
    entries = build(
        [
            (0, "light1", "state", "Off", "light"),
            (300, "light1", "state", "Off", "light"),
            (4000, "light1", "state", "Off", "light"),
            (90_000, "light1", "state", "off", "light"),
        ],
        now=at(100_000),
    )
    assert [(e["value"], e["count"], e["end"]) for e in entries] == [("Off", 1, None)]
    # a button pressed twice still is pressed twice
    entries = build(
        [
            (0, "hall", "action", "single", "devices"),
            (4000, "hall", "action", "single", "devices"),
        ],
        now=at(5000),
    )
    assert len(entries) == 2


def test_thermostat_story():
    entries = build(
        [
            (0, "trv", "desired-temp", "21", "climate"),
            (100, "trv", "desired-temp", "20", "climate"),
            # FHEM reports the same target again
            (5000, "trv", "desired-temp", "20", "climate"),
            (6000, "trv", "window", "CLOSED", "climate"),
        ]
    )
    assert [(e["text"], e["short"]) for e in entries] == [
        ("Heizung Wohnzimmer set to 21 °C", "Set to 21 °C"),
        ("Heizung Wohnzimmer set to 20 °C", "Set to 20 °C"),
        ("Heizung Wohnzimmer: window closed", "Window closed"),
    ]
    assert entries[1]["count"] == 1
    assert story.reading_label("boost_heating_countdown") == "boost heating countdown"
    assert story.reading_label("measured-temp") == "temperature"


def test_device_activity():
    rows = [
        (at(0), "door", "state", "open", "security"),
        (at(300), "door", "state", "closed", "security"),
        (at(5000), "door", "state", "open", "security"),
        (at(5060), "door", "state", "closed", "security"),
    ]
    (state,) = story.build_activity(rows, INFOS, at(9000))
    assert state["name"] == "" and state["what"] == "Open"
    assert state["count"] == 2 and state["total"] == 360 and state["longest"] == 300
    assert state["segments"][0] == [at(0), at(300), "Open"]
    assert state["current"] == {"text": "closed", "since": at(5060)}
    rows = [
        (at(6000), "hall", "action", "single", "devices"),
        (at(7000), "hall", "action", "double", "devices"),
    ]
    (action,) = story.build_activity(rows, INFOS, at(9000))
    assert action["name"] == "action" and action["count"] == 2
    assert [s[1:] for s in action["segments"]] == [
        [None, "Action single"],
        [None, "Action double"],
    ]
    assert action["current"] == {"text": "double", "since": at(7000)}


def test_device_activity_mixed_state():
    # a gate opener: relay pulses (on/off) and the contact (open/closed)
    # both as state, "ready" in between
    rows = [
        (at(0), "gate", "state", "on", "security"),
        (at(1), "gate", "state", "off", "security"),
        (at(20), "gate", "state", "open", "security"),
        (at(25), "gate", "state", "ready", "security"),
        (at(600), "gate", "state", "on", "security"),
        (at(601), "gate", "state", "off", "security"),
        (at(620), "gate", "state", "closed", "security"),
        (at(700), "gate", "state", "closed", "security"),
        (at(3000), "gate", "state", "open", "security"),
    ]
    opened, relay = story.build_activity(rows, INFOS, at(3600))
    assert opened["what"] == "Open"
    # how often and how long the door was open, not the relay
    assert opened["count"] == 2 and opened["total"] == 600 + 600
    assert opened["segments"] == [
        [at(20), at(620), "Open"],
        [at(3000), at(3600), "Open"],
    ]
    assert opened["current"] == {"text": "open", "since": at(3000)}
    # one second relay pulses are moments
    assert relay["what"] == "On" and relay["count"] == 2 and relay["total"] == 0
    assert [s[1] for s in relay["segments"]] == [None, None]
    assert relay["current"] == {"text": "off", "since": at(601)}
    # a command "close" ends "open", a closing event lost a day ago ends at it
    rows = [
        (at(0), "gate", "control", "open", "security"),
        (at(100), "gate", "control", "close", "security"),
        (at(200), "gate", "control", "open", "security"),
    ]
    (control,) = story.build_activity(rows, INFOS, at(200 + 2 * 86400))
    assert control["count"] == 2
    # the name of the reading is shown in front, "close" reads "closed"
    assert control["name"] == "control" and control["what"] == "Open"
    assert control["current"]["text"] == "open"
    assert story.value_text("control", "close") == "closed"
    # a doorbell only rings
    rows = [
        (at(0), "bell", "state", "ring", "security"),
        (at(60), "bell", "state", "ring", "security"),
    ]
    (bell,) = story.build_activity(rows, INFOS, at(100))
    assert bell["count"] == 2 and [s[1] for s in bell["segments"]] == [None, None]
    assert control["segments"][0][:2] == [at(0), at(100)]
    assert control["segments"][1][:2] == [at(200), None]


def test_thermostat_trends():
    start = day_start("2026-01-05")
    hour = int(start)

    def row(h, reading, value):
        return (
            hour + h * 3600,
            "trv",
            reading,
            "climate",
            value,
            value,
            value,
            1,
            value,
        )

    rows = [row(0, "temperature", 20.0), row(1, "temperature", 20.5)]
    rows += [row(5, "temperature", 21.0), row(2, "desired-temp", 22.0)]
    carry = [row(-30, "desired-temp", 21.0)]
    days = story.build_trends(rows, INFOS, carry, now=start + 86400)
    (trend,) = days["2026-01-05"]
    assert trend["reading"] == "temperature" and trend["unit"] == "°C"
    # hours without an event keep the last value
    assert trend["points"][:6] == [20.0, 20.5, 20.5, 20.5, 20.5, 21.0]
    assert trend["points"][23] == 21.0
    assert trend["target"]["points"][:3] == [21.0, 21.0, 22.0]
    assert trend["target"]["points"][23] == 22.0
    assert trend["target"]["name"] == "target temperature"
    # no new target the next day: the curve still shows the one set before
    rows = [row(24, "temperature", 19.0)]
    days = story.build_trends(rows, INFOS, carry + [row(2, "desired-temp", 22.0)])
    (trend,) = days["2026-01-06"]
    assert trend["target"]["points"][0] == 22.0

    trends = story.build_device_trends(
        rows, INFOS, carry + [row(5, "temperature", 21.0)], start, start + 2 * 86400
    )
    assert [t["reading"] for t in trends] == ["temperature"]
    assert trends[0]["points"][0] == [hour, 21.0]
    assert trends[0]["target"]["points"][0] == [hour, 21.0]
    assert story.curve_readings("desired-temp", {"desired-temp", "temperature"}) == [
        "temperature",
        "desired-temp",
    ]


def test_story_groups_scenes():
    entries = build(
        [
            (0, "light1", "state", "on", "light"),
            (0.5, "light2", "state", "on", "light"),
            (1, "light3", "state", "on", "light"),
            (60, "door", "state", "open", "security"),
        ],
        now=at(120),
    )
    assert entries[0]["text"] == "3 lights on"
    assert [c["text"] for c in entries[0]["children"]] == [
        "Light sofa on",
        "Light table on",
        "Light corner on",
    ]
    assert entries[1]["text"] == "Terrace door open"
    assert entries[1]["running"]


def test_story_alerts_while_away():
    absences = [(0, 10_000)]
    entries = build(
        [
            (0, "rgr", "state", "absent", "presence"),
            (500, "door", "state", "open", "security"),
            (600, "door", "state", "closed", "security"),
            # 5 minutes before somebody is detected at home: no alert
            (9_700, "hall", "motion", "motion", "presence"),
            (20_000, "smoke", "smoke", "smoke", "security"),
        ],
        absences,
    )
    texts = {e["text"]: e["alert"] for e in entries}
    assert texts == {
        "Everybody left": False,
        "Terrace door open": True,
        "Hallway motion": False,
        "smoke: smoke smoke": True,
    }


def test_store(tmp_path):
    store = Store(str(tmp_path / "timeline" / "t.db"))
    store.open()
    now = time.time()
    hour = int(now // 3600 * 3600)
    store.add(
        [(now, "door", "state", "open", "story", "security")],
        {(hour, "hall", "temperature"): ["climate", 20.0, 22.0, 42.0, 2, 22.0]},
        {day_of(now): 3},
    )
    store.add(
        [(now - 30 * 86400, "hall", "temperature", "1", "trend", "climate")],
        {(hour, "hall", "temperature"): ["climate", 19.0, 21.0, 20.0, 1, 20.0]},
        {day_of(now): 2},
    )
    assert store.story(now - 10, now + 10) == [
        (now, "door", "state", "open", "security")
    ]
    assert store.hourly(hour, hour + 1) == [
        (hour, "hall", "temperature", "climate", 19.0, 22.0, 62.0, 3, 20.0)
    ]
    # the value a reading still has after its last event
    assert store.values_before(hour + 7200) == store.hourly(hour, hour + 1)
    assert store.values_before(hour + 7200, "door") == []
    # looked up per device and reading: the same rows as for all devices
    store.add(
        [],
        {
            (hour - 3600, "hall", "humidity"): ["climate", 50.0, 50.0, 50.0, 1, 50.0],
            (hour - 7200, "hall", "humidity"): ["climate", 40.0, 40.0, 40.0, 1, 40.0],
            (hour - 10800, "cellar", "temperature"): ["climate", 9.0, 9.0, 9.0, 1, 9.0],
        },
        {},
    )
    assert sorted(store.values_before(hour + 7200, {"hall", "cellar"})) == sorted(
        store.values_before(hour + 7200)
    )
    assert [row[2] for row in store.values_before(hour, {"hall"})] == ["humidity"]
    assert store.values_before(hour - 7200, {"hall"}) == []
    assert store.first_ts() == now - 30 * 86400
    assert store.hidden(day_of(now), day_of(now)) == {day_of(now): 5}
    store.absence_changed(now - 100_000, True)
    store.absence_changed(now - 100_000 + 50, True)
    store.absence_changed(now - 10, False)
    assert store.long_absences(3600) == [(now - 100_000, now - 10)]
    assert store.absences(now - 1000, now) == [(now - 100_000, now - 10)]
    store.add_frequent("hall", "action", 5.0)
    store.add_frequent("hall", "action", 7.0)
    assert store.frequent() == {("hall", "action"): 7.0}
    store.cleanup(14, 730)
    assert store.first_ts() == now
    store.add(
        [
            (now, "router", "status", "booting", "story", "devices"),
            (now, "router", "status", "online", "story", "devices"),
        ],
        {},
        {},
    )
    # a rule with a value deletes only these events, not the curves
    skip = re.compile("^router:status: (?:booting)$|^hall:temperature:")
    assert store.prune(skip) == (1, 1)
    assert [row[3] for row in store.story(now - 10, now + 10)] == ["open", "online"]
    assert store.hourly(hour, hour + 1) == []
    assert store.prune(skip) == (0, 0)
    store.close()


def test_cleanup_in_chunks(tmp_path):
    store = Store(str(tmp_path / "t.db"))
    store.open()
    now = time.time()
    old = (now // 86400 - 20) * 86400 + 100
    store.add(
        [
            (old + i, "hall", f"rssi{r}", str(i), "tech", "devices")
            for i in range(2)
            for r in range(3)
        ]
        + [(old, "hall", "temperature", "20", "trend", "climate")]
        + [(old, "door", "state", "open", "story", "security")]
        + [(now, "hall", "rssi1", "1", "tech", "devices")],
        {},
        {},
    )
    # a few readings per step, the lock is free in between
    steps = [store.cleanup_step(14, 730, limit=3) for _ in range(4)]
    assert steps == [1, 4, 2, 0]
    # the story of 20 days ago stays, only the hidden events are gone
    assert [row[3] for row in store.story(0, now + 10)] == ["open"]
    assert store.details(0, now + 10) == [(now, "hall", "rssi1", "1", "tech")]
    assert store._days == {"trend": [], "tech": [int(now // 86400)]}
    # a day is deleted when its last event is old enough
    assert store.cleanup_step(0, 730) == 0
    store.close()


def test_merge_changes_no_answer(tmp_path):
    """events are appended, merged into the sorted tables, after a restart or a
    failed merge: always the same answers"""
    path = str(tmp_path / "t.db")
    store = Store(path)
    store.open()
    midnight = time.time() // 86400 * 86400
    now = midnight + 7200
    rng = random.Random(1)
    readings = [
        ("hall", "temperature", "trend", "climate"),
        ("hall", "rssi", "tech", "devices"),
        ("hall", "motion", "story", "presence"),
        ("door", "state", "story", "security"),
        ("door", "power", "trend", "energy"),
    ]
    events, everything = [], []
    for i in range(600):
        ts = now - 4 * 86400 + i * 576 + rng.random()
        device, reading, layer, category = rng.choice(readings)
        events.append((ts, device, reading, str(i), layer, category))

    def answers():
        return (
            store.story(0, now),
            store.story(midnight - 90000, midnight),
            store.device_story("door", midnight - 90000, now),
            store.story_around("door", "state", midnight, True, 3),
            store.story_around("door", "state", midnight, False, 3),
            store.newest_story("door", "state", 5),
            store.last_events("hall", midnight + 60, 7, story_only=False),
            store.last_events("door", now, 7),
            store.details(midnight - 7200, now, 20),
            store.noisy(midnight - 7200, now),
            store.reading_span("hall", "temperature", midnight - 90000, midnight),
            store.reading_events("hall", "temperature", midnight - 90000, midnight),
            store.reading_hourly("hall", "temperature", 0, now),
            sorted(store.hourly(midnight - 90000, now)),
            sorted(store.device_hourly("door", 0, now)),
            sorted(store.values_before(midnight)),
            sorted(store.values_before(midnight, {"hall"})),
            store.first_ts(),
        )

    def view():
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        rows = db.execute(
            f"SELECT ts, device, reading, value, layer, category"
            f" FROM {events_source(db)} ORDER BY ts"
        ).fetchall()
        hours = db.execute(
            "SELECT device, reading, hour, MIN(min), MAX(max), SUM(n)"
            f" FROM {hourly_source(db)} GROUP BY 1, 2, 3"
        ).fetchall()
        db.close()
        return rows, hours

    for start in range(0, 600, 50):
        chunk = events[start : start + 50]
        hours = {}
        for ts, device, reading, value, layer, category in chunk:
            if layer == "trend":
                number = float(value)
                add_hour(
                    hours,
                    (int(ts // 3600 * 3600), device, reading),
                    [category, number, number, number, 1, number],
                )
        store.add(chunk, hours, {})
        everything += chunk
        seen = answers(), view()
        assert seen[1][0] == everything
        if start % 100 == 50:
            store.merge()
            assert store._recent_count == 0
            assert (answers(), view()) == seen
        if start % 150 == 100:
            store.close()
            store = Store(path)
            store.open()
            assert (answers(), view()) == seen
    assert seen[0][0] == [
        (ts, d, r, v, c) for ts, d, r, v, layer, c in events if layer == "story"
    ]

    store.add([(now, "door", "state", "x", "story", "security")], {}, {})
    seen = answers(), view()
    hours, store._merge_hours = store._merge_hours, lambda: 1 / 0
    with pytest.raises(ZeroDivisionError):
        store.merge()
    assert (answers(), view()) == seen
    store._merge_hours = hours
    store.merge()
    assert (answers(), view()) == seen
    store.close()


def test_merge_due(tmp_path, monkeypatch):
    store = Store(str(tmp_path / "t.db"))
    store.open()
    now = time.time()
    assert not store.merge_due(now)
    store.add([(now, "door", "state", "open", "story", "security")], {}, {})
    assert not store.merge_due(now + 60)
    assert store.merge_due(now + MERGE_SECONDS)
    monkeypatch.setattr("fhempy.lib.timeline.store.MERGE_ROWS", 1)
    assert store.merge_due(now + 60)
    store.close()


def test_few_writes(tmp_path):
    """hundreds of readings: a flush appends, it doesn't write a page of the
    sorted tables for each reading"""
    store = Store(str(tmp_path / "t.db"))
    store.open()
    now = time.time() // 3600 * 3600

    def add(minute):
        ts = now + minute * 60
        rows = [
            (ts, f"dev{i}", "temperature", "20", "trend", "climate") for i in range(300)
        ]
        hours = {
            (int(now), f"dev{i}", "temperature"): ["climate", 20, 20, 20, 1, 20]
            for i in range(300)
        }
        store.add(rows, hours, {})

    for minute in range(5):
        add(minute)
        store.merge()
    store._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    add(6)
    # pages of 4 kB: 300 rows of about 20 and 40 bytes
    assert os.path.getsize(store.path + "-wal") < 20 * 4096
    store.close()


SERIES_SCHEMA = [
    statement
    for layer in ("story", "trend", "tech")
    for statement in (
        f"CREATE TABLE ev_{layer} ("
        " ts REAL NOT NULL, series INTEGER NOT NULL, value TEXT NOT NULL)",
        f"CREATE INDEX ev_{layer}_ts ON ev_{layer} (ts)",
        f"CREATE INDEX ev_{layer}_series_ts ON ev_{layer} (series, ts)",
    )
] + [
    "CREATE TABLE series ("
    " id INTEGER PRIMARY KEY, device TEXT NOT NULL, reading TEXT NOT NULL,"
    " layer TEXT NOT NULL, category TEXT NOT NULL,"
    " UNIQUE (device, reading, layer, category))",
]


def test_hidden_events_of_older_versions_are_copied(tmp_path):
    path = str(tmp_path / "t.db")
    now = time.time()
    db = sqlite3.connect(path)
    for statement in SERIES_SCHEMA:
        db.execute(statement)
    series = [
        (1, "hall", "rssi", "tech", "devices"),
        (2, "hall", "temperature", "trend", "climate"),
        (3, "door", "state", "story", "security"),
    ]
    db.executemany("INSERT INTO series VALUES (?, ?, ?, ?, ?)", series)
    for sid, layer in ((1, "tech"), (2, "trend"), (3, "story")):
        db.executemany(
            f"INSERT INTO ev_{layer} VALUES (?, ?, ?)",
            [(now - 200_000 + i * 20_000, sid, str(i)) for i in range(10)],
        )
    db.commit()
    db.close()

    def view():
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        rows = db.execute("SELECT * FROM all_events ORDER BY ts, device").fetchall()
        db.close()
        return sorted(rows)

    store = Store(path)
    store.open()
    assert store.needs_move()
    store.add([(now, "hall", "rssi", "new", "tech", "devices")], {}, {})
    store.merge()
    before = all_queries(store, now), view()
    assert len(before[1]) == 31
    assert before[0][3][0] == 21
    steps = 0
    while store.move_step(limit=4):
        steps += 1
        assert (all_queries(store, now), view()) == before
        if steps == 2:
            # interrupted
            store.close()
            store = Store(path)
            store.open()
            assert (all_queries(store, now), view()) == before
    assert steps >= 4
    assert not store.needs_move()
    assert (all_queries(store, now), view()) == before
    store.close()
    db = sqlite3.connect(path)
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_master")}
    assert "ev_tech" not in names and "ev_story" in names
    # an older version was used again meanwhile
    db.execute("CREATE TABLE ev_tech (ts REAL, series INTEGER, value TEXT)")
    db.execute("INSERT INTO ev_tech VALUES (?, 1, 'older version')", (now + 5,))
    db.commit()
    db.close()
    store = Store(path)
    store.open()
    assert len(view()) == 32
    while store.move_step():
        pass
    assert len(view()) == 32
    store.close()


LEGACY_SCHEMA = (
    "CREATE TABLE events ("
    " ts REAL NOT NULL, device TEXT NOT NULL, reading TEXT NOT NULL,"
    " value TEXT NOT NULL, layer TEXT NOT NULL, category TEXT NOT NULL)",
    "CREATE INDEX events_layer_ts ON events (layer, ts)",
    "CREATE INDEX events_device_ts ON events (device, ts)",
    "CREATE INDEX events_story ON events"
    " (ts, device, reading, value, category) WHERE layer = 'story'",
    "CREATE INDEX events_story_device ON events"
    " (device, ts, reading, value, category) WHERE layer = 'story'",
)


def legacy_db(path, events):
    """a database of a version before 2.28"""
    import sqlite3

    db = sqlite3.connect(path)
    for statement in LEGACY_SCHEMA:
        db.execute(statement)
    db.executemany("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)", events)
    db.commit()
    db.close()


def all_queries(store, now):
    return (
        store.story(0, now + 10),
        store.device_story("door", 0, now + 10),
        store.details(0, now + 10),
        store.noisy(0, now + 10),
        store.last_events("hall", now + 10, 3, story_only=False),
        store.last_events("door", now + 10, 3),
        store.first_ts(),
    )


def test_old_database_is_moved_in_chunks(tmp_path):
    path = str(tmp_path / "old.db")
    now = time.time()
    old_events = [
        (now - 100 + i, "hall", "rssi", str(i), "tech", "devices") for i in range(5)
    ] + [
        (now - 50, "hall", "temperature", "20", "trend", "climate"),
        (now - 40, "door", "state", "open", "story", "security"),
        (now - 30, "door", "state", "closed", "story", "security"),
    ]
    legacy_db(path, old_events)
    store = Store(path)
    store.open()
    assert store.needs_migration()
    # new events go into the series tables right away
    store.add(
        [
            (now - 20, "door", "state", "open", "story", "security"),
            (now - 10, "hall", "rssi", "9", "tech", "devices"),
        ],
        {},
        {},
    )
    before = all_queries(store, now)
    assert [row[3] for row in before[0]] == ["open", "closed", "open"]
    assert before[3] == (
        7,
        [("hall", "rssi", 6, "9"), ("hall", "temperature", 1, "20")],
    )
    assert before[4][0] == (now - 10, "rssi", "9")

    # a few rows per step, the answers stay the same meanwhile
    # other modules (doif_editor history, habits import) read the view
    def other_module():
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        table = events_source(db)
        rows = db.execute(
            f"SELECT ts, device, reading, value, layer FROM {table} ORDER BY ts"
        ).fetchall()
        db.close()
        return table, rows

    seen = other_module()
    assert seen[0] == "all_events" and len(seen[1]) == 10
    steps = []
    while True:
        steps.append(store.migrate_step(limit=3))
        assert all_queries(store, now) == before
        assert other_module() == seen
        if not steps[-1]:
            break
    assert steps == [3, 3, 2, 0]
    assert not store.needs_migration()
    tables = {row[0] for row in store._db.execute("SELECT name FROM sqlite_master")}
    assert "events" not in tables and "events_story" not in tables
    store.compact()
    assert all_queries(store, now) == before
    store.close()
    # opened again: series known, nothing to move
    again = Store(path)
    again.open()
    assert not again.needs_migration()
    assert all_queries(again, now) == before
    again.close()


@pytest.mark.asyncio
async def test_module_moves_an_old_database(tmp_path, monkeypatch):
    """the module itself, not only the store, moves both older formats"""
    monkeypatch.setattr("fhempy.lib.timeline.timeline.MIGRATE_PAUSE", 0)
    path = str(tmp_path / "old.db")
    now = time.time()
    events = [
        (now - 9 + i, "hall", "rssi", str(i), "tech", "devices") for i in range(5)
    ]
    legacy_db(path, events)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE ev_trend (ts REAL, series INTEGER, value TEXT)")
    db.commit()
    db.close()
    module = timeline(logging.getLogger("timeline"))
    module.store = Store(path)
    module.store.open()
    assert module.store.needs_migration() and module.store.needs_move()
    before = all_queries(module.store, now)
    await module.migrate()
    assert not module.store.needs_migration() and not module.store.needs_move()
    assert all_queries(module.store, now) == before
    assert not await module.migrate_with(
        module.store.needs_migration, module.store.migrate_step
    )
    module.store.close()


def test_series_tables_are_half_the_size(tmp_path):
    import os
    import random

    rng = random.Random(1)
    now = time.time()
    events = [
        (
            now - 100000 + i * 0.1,
            f"MQTT2_zigbee_sensor_{rng.randrange(60):02d}",
            rng.choice(["temperature", "humidity", "linkquality", "battery"]),
            f"{rng.uniform(0, 100):.1f}",
            "tech",
            "devices",
        )
        for i in range(20000)
    ]
    legacy_db(str(tmp_path / "old.db"), events)
    new = Store(str(tmp_path / "new.db"))
    new.open()
    new.add(events, {}, {})
    new.close()
    old_size = os.path.getsize(tmp_path / "old.db")
    new_size = os.path.getsize(tmp_path / "new.db") + (
        os.path.getsize(tmp_path / "new.db-wal")
        if os.path.exists(tmp_path / "new.db-wal")
        else 0
    )
    assert new_size < old_size * 0.6, (old_size, new_size)


def test_gets_while_starting():
    module = timeline(logger)
    module.hash = {"NAME": "tl"}
    assert json.loads(module.not_ready()) == {
        "error": "The timeline is starting",
        "starting": True,
    }
    module._open_error = "disk I/O error"
    assert json.loads(module.not_ready()) == {"error": "Database error: disk I/O error"}


class FakeFhem:
    def __init__(self):
        self.recorder = None
        self.residents_state = "absent"

    async def send(self, hash, cmd):
        if "fhempy_setEventRecorder" in cmd:
            self.recorder = cmd
            return "ok"
        if "to_json" in cmd:
            return json.dumps(INFOS)
        return ""


@pytest.mark.asyncio
async def test_timeline_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("tl", None)
    mock_fhem.attributes["tl"] = {}
    mock_fhem.readings["rgr"] = {"state": "absent"}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "CommandAttr", mock_fhem.CommandAttr)
    mocker.patch.object(fhem, "CommandDeleteAttr", mocker.AsyncMock())
    mock_fhem.command_attr.clear()

    module = timeline(logger)
    hash = {"NAME": "tl", "FHEMPYTYPE": "timeline"}
    assert await module.Define(hash, ["tl", "fhempy", "timeline"], {}) is None
    for _ in range(100):
        if mock_fhem.readings["tl"].get("state") == "recording":
            break
        await asyncio.sleep(0.05)
    assert mock_fhem.readings["tl"]["state"] == "recording"
    assert "'tl', 1, " in fake.recorder
    assert (tmp_path / ".fhempy" / "timeline" / "tl.db").exists()

    now = time.time()
    batch = [
        [f"{now - 60:.3f}", "door", "state: open"],
        [f"{now - 50:.3f}", "hall", "temperature: 21.5"],
        [f"{now - 40:.3f}", "hall", "action: single"],
        [f"{now - 30:.3f}", "global", "ATTR door alias Front door"],
    ]
    await fhem.dispatch_recorded_events("tl", [batch, {"hall": 7}])
    data = json.loads(await module.Get(hash, ["tl", "entries"], {}))
    today = data["days"][0]
    assert today["day"] == data["today"]
    assert [e["text"] for e in today["entries"]] == ["Terrace door open"]
    # RESIDENTS was absent at the start
    assert len(module.store.absences(now - 100, now)) == 1
    # temperature, action and the 7 events FHEM only counted
    assert today["hidden"] == 9
    # the curves are loaded separately per day
    assert "trends" not in today
    curves = json.loads(await module.Get(hash, ["tl", "trends", data["today"]], {}))
    assert curves["day"] == data["today"]
    assert curves["trends"][0]["text"] == "Hallway: temperature"
    assert curves["trends"][0]["label"] == "Hallway"
    assert "error" in json.loads(await module.Get(hash, ["tl", "trends", "x"], {}))

    details = json.loads(await module.Get(hash, ["tl", "details", data["today"]], {}))
    assert [d["text"] for d in details] == [
        "Hallway: action single",
        "Hallway: temperature 21.5 °C",
    ]

    # the readings with the most hidden events, the ones FHEM only counted apart
    await fhem.dispatch_recorded_events(
        "tl", [[[f"{now - 20:.3f}", "hall", "action: long"]], {}]
    )
    noisy = json.loads(await module.Get(hash, ["tl", "noisy"], {}))
    assert noisy["day"] == data["today"]
    assert noisy["hidden"] == 10
    assert noisy["counted"] == 7
    assert [(r["text"], r["count"], r["value"]) for r in noisy["readings"]] == [
        ("Hallway: action", 2, "long"),
        ("Hallway: temperature", 1, "21.5"),
    ]
    assert noisy["readings"][0]["device"] == "hall"
    assert noisy["readings"][0]["reading"] == "action"
    same = json.loads(await module.Get(hash, ["tl", "noisy", data["today"]], {}))
    assert same == noisy
    assert await module.Get(hash, ["tl", "noisy", "x"], {}) == "Use YYYY-MM-DD"

    # "Hide from story" and "Always show"
    assert await module.Set(hash, ["tl", "hide", "door:state"], {}) is None
    assert "tl hidden door:state" in mock_fhem.command_attr
    data = json.loads(await module.Get(hash, ["tl", "entries"], {}))
    assert data["days"][0]["entries"] == []
    assert await module.Set(hash, ["tl", "show", "hall:action"], {}) is None
    assert "tl always_show hall:action" in mock_fhem.command_attr
    await fhem.dispatch_recorded_events(
        "tl", [[[f"{time.time():.3f}", "hall", "action: double"]], {}]
    )
    data = json.loads(await module.Get(hash, ["tl", "entries"], {}))
    assert [e["text"] for e in data["days"][0]["entries"]] == ["Hallway: action double"]

    # "Stop recording" adds the reading to skip_events
    assert await module.Set(hash, ["tl", "ignore", "hall:link-quality"], {}) is None
    assert "tl skip_events ^hall:link\\-quality:" in mock_fhem.command_attr
    assert await module.Set(hash, ["tl", "ignore", "smoke:*"], {}) is None
    assert "tl skip_events ^hall:link\\-quality:|^smoke:" in mock_fhem.command_attr
    mock_fhem.command_attr.clear()
    assert await module.Set(hash, ["tl", "ignore", "smoke:*"], {}) is None
    assert mock_fhem.command_attr == []
    skip = re.compile(f"{SKIP_EVENTS}|{module._attr_skip_events}")
    assert skip.match("hall:link-quality: 80")
    assert not skip.match("hall:link-quality2: 80")
    assert skip.match("smoke:state: alarm")
    assert not skip.match("smoker:state: alarm")

    # history of one device for the popup
    history = json.loads(await module.Get(hash, ["tl", "device", "hall"], {}))
    assert history["text"] == "Hallway"
    # action single came before "Always show"
    assert [e["text"] for e in history["entries"]] == ["Hallway: action double"]
    assert [t["reading"] for t in history["trends"]] == ["temperature"]
    assert history["trends"][0]["points"][0][1] == 21.5
    assert history["to"] - history["from"] == 7 * 86400
    history = json.loads(await module.Get(hash, ["tl", "device", "hall", "99"], {}))
    assert history["to"] - history["from"] == 31 * 86400
    assert json.loads(await module.Get(hash, ["tl", "device", "nodevice"], {})) == {
        "error": "Unknown device nodevice"
    }

    # one curve for the curve popup
    curve = json.loads(await module.Get(hash, ["tl", "curve", "hall:temperature"], {}))
    assert curve["label"] == "Hallway" and curve["category"] == "climate"
    # the value is 50 s old: shortly after a full hour it is held into the new one
    assert [p[1:] for p in curve["points"]] in (
        [[21.5, 21.5, 21.5]],
        [[21.5, 21.5, 21.5]] * 2,
    )
    assert curve["min"] == curve["max"] == curve["avg"] == 21.5
    assert curve["day"] == curve["today"]
    assert curve["to"] - curve["from"] in (82800, 86400, 90000)
    week = json.loads(
        await module.Get(
            hash, ["tl", "curve", "hall:temperature", "2000-01-07", "7"], {}
        )
    )
    assert week["points"] == [] and week["avg"] is None and week["day"] == "2000-01-07"
    assert json.loads(await module.Get(hash, ["tl", "curve", "hall:a;b"], {})) == {
        "error": "Use device:reading of an existing device"
    }

    # thermostat: target temperature as story and as curve with the temperature
    t = time.time()
    await fhem.dispatch_recorded_events(
        "tl",
        [
            [
                [f"{t:.3f}", "trv", "desired-temp: set desired-temp 21"],
                [f"{t:.3f}", "trv", "desired-temp: 21"],
                [f"{t:.3f}", "trv", "temperature: 20.5"],
            ],
            {},
        ],
    )
    history = json.loads(await module.Get(hash, ["tl", "device", "trv"], {}))
    assert [e["short"] for e in history["entries"]] == ["Set to 21 °C"]
    (trend,) = history["trends"]
    assert trend["reading"] == "temperature" and trend["target"]["max"] == 21
    curve = json.loads(await module.Get(hash, ["tl", "curve", "trv:desired-temp"], {}))
    assert curve["reading"] == "temperature" and curve["name"] == "temperature"
    assert curve["target"]["points"][-1][1] == 21

    # events only on change, curves which changed
    trend = json.loads(await module.Get(hash, ["tl", "trends", data["today"]], {}))[
        "trends"
    ][0]
    assert trend["changed"] is False and trend["on_change"] is False
    mock_fhem.attributes["hall"] = {"event-on-change-reading": "battery"}
    assert await module.Set(hash, ["tl", "on_change", "hall:temperature"], {}) is None
    assert "hall event-on-change-reading battery,temperature" in mock_fhem.command_attr
    data = json.loads(await module.Get(hash, ["tl", "entries"], {}))
    curves = json.loads(await module.Get(hash, ["tl", "trends", data["today"]], {}))
    assert curves["trends"][0]["on_change"] is True
    assert data["days"][0]["entries"][0]["on_change"] is False
    assert await module.Set(hash, ["tl", "on_change", "hall:action"], {}) is None
    data = json.loads(await module.Get(hash, ["tl", "entries"], {}))
    assert data["days"][0]["entries"][0]["on_change"] is True
    mock_fhem.command_attr.clear()
    mock_fhem.attributes["hall"] = {"event-on-change-reading": "battery,temperature"}
    assert await module.Set(hash, ["tl", "on_change", "hall:temperature"], {}) is None
    assert mock_fhem.command_attr == []
    assert await module.Set(hash, ["tl", "on_change", "hall:a;b"], {}) == (
        "Use device:reading of an existing device"
    )
    assert await module.Set(hash, ["tl", "on_change", "nodevice:state"], {}) == (
        "Use device:reading of an existing device"
    )

    # "Hide from story" and "Stop recording" for one value only
    assert await module.Set(hash, ["tl", "auto", "door:state"], {}) is None
    assert await module.Set(hash, ["tl", "hide", "door:state:open"], {}) is None
    assert module._attr_hidden == "door:state:open"
    await fhem.dispatch_recorded_events(
        "tl", [[[f"{time.time():.3f}", "door", "state: closed"]], {}]
    )
    history = json.loads(await module.Get(hash, ["tl", "device", "door"], {}))
    assert [e["text"] for e in history["entries"]] == ["Terrace door closed"]
    assert await module.Set(hash, ["tl", "ignore", "door:state:open"], {}) is None
    assert module._attr_skip_events.endswith("|^door:state: (?:open)$")
    skip = re.compile(module._attr_skip_events)
    assert skip.search("door:state: open") and not skip.search("door:state: opened")
    assert await module.Set(hash, ["tl", "ignore", "door:state:a("], {}) == (
        "Invalid regexp a("
    )
    message = await module.Set(hash, ["tl", "prune"], {})
    assert message.startswith("Deleted 1 events")
    assert mock_fhem.readings["tl"]["last_prune"] == message
    rows = module.store.story(0, time.time() + 10)
    assert ("door", "state", "open") not in [row[1:4] for row in rows]

    mock_fhem.attributes.pop("hall")
    assert await module.Get(hash, ["tl", "entries", "26.10.2026"], {}) == (
        "Use YYYY-MM-DD for from and to"
    )
    await module.Undefine(hash)
    assert "'tl', 0, " in fake.recorder


@pytest.mark.asyncio
async def test_frequent_readings_are_hidden(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.attributes["tl2"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    module = timeline(logger)
    hash = {"NAME": "tl2", "FHEMPYTYPE": "timeline"}
    await module.Define(hash, ["tl2", "fhempy", "timeline"], {})
    for _ in range(100):
        if mock_fhem.readings["tl2"].get("state") == "recording":
            break
        await asyncio.sleep(0.05)
    start = time.time() - 1000
    if start % 3600 > 3600 - 70:
        # the limit is per hour: all 70 events within one hour
        start -= 70
    batch = [
        [f"{start + i:.3f}", "light1", "state: " + ("on" if i % 2 else "off")]
        for i in range(70)
    ]
    await fhem.dispatch_recorded_events("tl2", [batch, {}])
    assert ("light1", "state") in module._frequent
    data = json.loads(await module.Get(hash, ["tl2", "entries"], {}))
    # shortly after midnight the events are on the day before
    entries = [e for day in data["days"] for e in day["entries"]]
    # stored as story (bundled) until the limit was reached
    assert max(e["count"] for e in entries) > 1
    assert sum(day["hidden"] for day in data["days"]) == 70 - FREQUENT_PER_HOUR
    day = day_of(start + 69)
    noisy = json.loads(await module.Get(hash, ["tl2", "noisy", day], {}))
    assert [r["frequent"] for r in noisy["readings"]] == [True]

    info = INFOS["light1"]

    def layer(ts, value="on", device="light1"):
        return module.layer_of(ts, device, "state", value, info)[0]

    # still hidden on quiet days, shown again after three of them
    busy = module._frequent[("light1", "state")]
    assert layer(busy + 86400) == "tech"
    assert layer(busy + FREQUENT_QUIET + 1) == "story"
    assert module._frequent == {}
    # often again: the time is counted from the last busy hour
    times = [busy + 10 * 86400 + i for i in range(FREQUENT_PER_HOUR + 1)]
    assert [layer(ts) for ts in times][-1] == "tech"
    times = [ts + 2 * 86400 for ts in times]
    assert {layer(ts) for ts in times} == {"tech"}
    assert layer(times[0] + FREQUENT_QUIET - 10) == "tech"
    # Always show wins, however often it changes
    module._show_rules = parse_rules("light2:state")
    assert {layer(busy + i, device="light2") for i in range(200)} == {"story"}
    await module.Undefine(hash)


def test_frequent_of_old_databases(tmp_path):
    """hidden for good by an older version: shown again after quiet days"""
    path = str(tmp_path / "t.db")
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE frequent (device TEXT NOT NULL, reading TEXT NOT NULL,"
        " PRIMARY KEY (device, reading))"
    )
    db.execute("INSERT INTO frequent VALUES ('light1', 'state')")
    db.commit()
    db.close()
    store = Store(path)
    store.open()
    assert store.frequent()[("light1", "state")] == pytest.approx(time.time(), abs=60)
    store.close()


@pytest.mark.asyncio
async def test_hourly_values_for_other_modules(tmp_path):
    module = timeline(logger)
    assert await module.hourly_values([("pv", "power")], 0, 1) is None
    module.store = Store(str(tmp_path / "t.db"))
    module.store.open()
    hour = int(time.time() // 3600 * 3600) - 3 * 3600
    module.store.add(
        [],
        {
            (hour - 3600, "pv", "power"): ["energy", 100.0, 300.0, 400.0, 2, 300.0],
            (hour, "pv", "power"): ["energy", 500.0, 700.0, 1200.0, 2, 700.0],
            (hour, "pv", "voltage"): ["energy", 230.0, 230.0, 230.0, 1, 230.0],
            (hour, "plug", "power"): ["energy", 50.0, 50.0, 50.0, 1, 50.0],
        },
        {},
    )
    found = await module.hourly_values(
        [("pv", "power"), ("plug", "power"), ("gone", "power")], hour, hour + 7200
    )
    assert found[("pv", "power")] == {
        "carry": 300.0,
        "rows": [(hour, 1200.0, 2, 700.0, 700.0)],
    }
    assert found[("plug", "power")]["carry"] is None
    assert found[("gone", "power")] == {"carry": None, "rows": []}
    module.store.close()


def test_why_find_and_text():
    doif = (100.0, "light1", "on", "auto", "DOIF", "di_hall", "hall: motion")
    web = (200.0, "light1", "off", "user", "FHEMWEB", "WEB_1", "192.0.2.5")
    dash = (300.0, "light2", "on", "fhempy", "dashboard", "tablet", "")
    timer = (400.0, "light3", "off", "auto", "at", "at_night", "timer")
    indexed = why.index([web, doif, dash, timer])
    # the device confirms the set command a moment later
    assert why.find(indexed, "light1", 101) == doif
    assert why.find(indexed, "light1", 99) == doif  # clocks differ a little
    assert why.find(indexed, "light1", 150) is None  # too late: by the device
    assert why.find(indexed, "light1", 205) == web
    assert why.find(indexed, "door", 205) is None
    assert why.text(doif, INFOS) == "by DOIF di_hall, started by Hallway: motion"
    assert why.text(web, INFOS) == "by hand (FHEMWEB, 192.0.2.5)"
    assert why.text(dash, INFOS) == "by tablet"
    assert why.text(timer, INFOS) == "by at at_night, started by time"
    old = (1.0, "light1", "on", "auto", "", "", "")
    assert why.text(old, {}).startswith("by a command without client")
    item = why.cause(doif, INFOS)
    assert item["by"] == "di_hall" and item["trigger_device"] == "hall"
    assert item["trigger_label"] == "Hallway: motion"
    assert why.cause(None) is None


def test_why_find_quick_commands():
    off = (100.0, "light1", "off", "user", "FHEMWEB", "WEB", "")
    on = (101.0, "light1", "on", "auto", "notify", "n_hall", "hall: motion")
    dim = (110.0, "light1", "pct 50", "auto", "at", "at_dim", "timer")
    indexed = why.index([off, on, dim])
    # not the command which came after the change
    assert why.find(indexed, "light1", 100.01) == off
    # a slow device confirms both after the second command
    assert why.find(indexed, "light1", 102, "off") == off
    assert why.find(indexed, "light1", 103, "on") == on
    assert why.find(indexed, "light1", 111, "dimmed") == dim


def test_why_attach_and_chain():
    doif = (100.0, "light1", "on", "auto", "DOIF", "di_hall", "hall: motion")
    entries = [
        {"ts": 101.0, "device": "light1"},
        {"ts": 500.0, "device": "light2"},
        {
            "ts": 101.0,
            "children": [
                {"ts": 101.0, "device": "light1"},
                {"ts": 101.5, "device": "light3"},
            ],
        },
    ]
    doif3 = (100.5, "light3", "on", "auto", "DOIF", "di_hall", "hall: motion")
    why.attach(entries, [doif, doif3], INFOS)
    assert entries[0]["cause"]["by"] == "di_hall"
    assert "cause" not in entries[1]
    # a scene: all children started by the same rule
    assert entries[2]["cause"]["by"] == "di_hall"
    assert entries[2]["children"][1]["cause"]["args"] == "on"

    # the hall motion itself was switched by another rule, from the door
    actions = {
        "light1": doif,
        "hall": (90.0, "hall", "motion", "auto", "notify", "n_door", "door: open"),
    }
    changes = {"hall": (91.0, "state", "motion"), "door": (80.0, "state", "open")}
    steps = why.chain(
        "light1",
        101.0,
        lambda d, ts, value: actions.get(d),
        lambda d, before: changes.get(d) if changes.get(d)[0] < before else None,
        INFOS,
    )
    assert [s["device"] for s in steps] == ["light1", "hall", "door"]
    assert steps[0]["text"].startswith("Light sofa: set on by DOIF di_hall")
    assert steps[2]["cause"] is None
    assert "reported by the device itself" in steps[2]["text"]


def test_store_actions(tmp_path):
    store = Store(str(tmp_path / "t.db"))
    store.open()
    now = time.time()
    old = now - 800 * 86400
    store.add(
        [
            (now - 5, "light1", "state", "on", "story", "light"),
            (now - 4, "light1", "brightness", "50", "tech", "devices"),
            (old, "light1", "state", "off", "story", "light"),
        ],
        {},
        {},
        [
            (now - 6, "light1", "on", "user", "FHEMWEB", "WEB", "1.2.3.4"),
            (now - 3, "light2", "off", "auto", "DOIF", "di", "timer"),
            (old, "light1", "off", "auto", "at", "a", "timer"),
        ],
    )
    assert [a[1] for a in store.actions(now - 10, now)] == ["light1", "light2"]
    assert store.actions(now - 10, now, ["light2"])[0][5] == "di"
    assert [a[2] for a in store.last_actions("light1", now)] == ["on", "off"]
    assert store.last_events("light1", now, 5) == [
        (now - 5, "state", "on"),
        (old, "state", "off"),
    ]
    assert store.last_events("light1", now, 1, story_only=False) == [
        (now - 4, "brightness", "50")
    ]
    store.cleanup(14, 730)
    assert [a[2] for a in store.last_actions("light1", now)] == ["on"]
    store.close()


@pytest.mark.asyncio
async def test_why_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("tlw", None)
    mock_fhem.attributes["tlw"] = {}
    fake = FakeFhem()
    sent = []

    async def send(hash, cmd):
        sent.append(cmd)
        return await fake.send(hash, cmd)

    mocker.patch.object(fhem, "sendCommandHash", send)
    module = timeline(logger)
    hash = {"NAME": "tlw", "FHEMPYTYPE": "timeline"}
    assert await module.Define(hash, ["tlw", "fhempy", "timeline"], {}) is None
    for _ in range(100):
        if mock_fhem.readings["tlw"].get("state") == "recording":
            break
        await asyncio.sleep(0.05)
    assert any("fhempy_setSetRecorder('tlw', 1)" in c for c in sent)

    now = time.time()
    await fhem.dispatch_recorded_events(
        "tlw",
        [
            [
                [f"{now - 61:.3f}", "hall", "motion: motion"],
                [f"{now - 59:.3f}", "light1", "state: on"],
                [f"{now - 30:.3f}", "light2", "state: on"],
            ],
            {},
            [
                [
                    f"{now - 60:.3f}",
                    "light1",
                    "on",
                    "auto",
                    "DOIF",
                    "di",
                    "hall: motion",
                ],
                # old FHEM modules send only 5 fields
                [f"{now - 31:.3f}", "light2", "on", "user", "FHEMWEB"],
            ],
        ],
    )
    data = json.loads(await module.Get(hash, ["tlw", "entries"], {}))
    causes = {e["device"]: e.get("cause") for e in data["days"][0]["entries"]}
    assert causes["light1"]["by"] == "di"
    assert causes["light1"]["trigger_label"] == "Hallway: motion"
    assert causes["light2"]["text"] == "by hand (FHEMWEB)"
    history = json.loads(await module.Get(hash, ["tlw", "device", "light1"], {}))
    assert history["entries"][0]["cause"]["module"] == "DOIF"

    text = await module.Get(hash, ["tlw", "why", "light1"], {})
    lines = text.splitlines()
    assert lines[0].endswith("Light sofa on")
    assert lines[1] == "  <- Light sofa: set on by DOIF di, started by Hallway: motion"
    assert "Hallway: reported by the device itself" in lines[2]
    result = json.loads(await module.Get(hash, ["tlw", "why", "light1", "json"], {}))
    assert [s["device"] for s in result["changes"][0]["steps"]] == ["light1", "hall"]
    assert await module.Get(hash, ["tlw", "why", "nodevice"], {}) == (
        "Unknown device nodevice"
    )
    assert await module.Get(hash, ["tlw", "why", "smoke"], {}) == (
        "No changes of smoke recorded yet."
    )
    await module.Undefine(hash)
    assert any("fhempy_setSetRecorder('tlw', 0)" in c for c in sent)


def test_story_reads_only_its_table(tmp_path):
    store = Store(str(tmp_path / "t.db"))
    store.open()
    store.add([(1.0, "door", "state", "open", "story", "security")], {}, {})
    for sql, args in (
        ("SELECT ts, series, value FROM ev_story WHERE ts >= ? AND ts < ?", (0, 2)),
        (
            "SELECT ts, series, value FROM ev_story"
            " WHERE series = ? AND ts >= ? AND ts < ?",
            (1, 0, 2),
        ),
    ):
        plan = " ".join(
            str(row[-1]) for row in store._db.execute("EXPLAIN QUERY PLAN " + sql, args)
        )
        # the rows of the story only, not every page of the file
        assert "USING INDEX ev_story_" in plan, plan
    store.close()


def test_why_find_many_actions():
    actions = [
        (float(i), "light1", "on", "auto", "DOIF", "di", "timer")
        for i in range(0, 200000, 20)
    ]
    indexed = why.index(reversed(actions))
    start = time.perf_counter()
    for ts in range(0, 200000, 7):
        why.find(indexed, "light1", ts)
    # was a list of all times of the device per lookup: minutes
    assert time.perf_counter() - start < 5
    assert why.find(indexed, "light1", 101)[0] == 100.0
    assert why.find(indexed, "light1", 199999 + 100) is None


@pytest.mark.asyncio
async def test_slow_gets_are_prepared_in_background(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("tls", None)
    mock_fhem.attributes["tls"] = {}
    mocker.patch.object(fhem, "sendCommandHash", FakeFhem().send)
    module = timeline(logger)
    hash = {"NAME": "tls", "FHEMPYTYPE": "timeline"}
    assert await module.Define(hash, ["tls", "fhempy", "timeline"], {}) is None
    for _ in range(100):
        if mock_fhem.readings["tls"].get("state") == "recording":
            break
        await asyncio.sleep(0.05)

    now = time.time()
    await fhem.dispatch_recorded_events(
        "tls", [[[f"{now - 60:.3f}", "door", "state: open"]], {}]
    )
    original = module.entries_json
    release = asyncio.Event()
    calls = []

    def slow(*args):
        calls.append(args)
        # a big database on a Raspberry Pi
        asyncio.run_coroutine_threadsafe(release.wait(), loop).result()
        return original(*args)

    loop = asyncio.get_running_loop()
    mocker.patch.object(module, "entries_json", slow)
    started = time.perf_counter()
    first = json.loads(await module.Get(hash, ["tls", "entries"], {}))
    # FHEM doesn't wait for it
    assert time.perf_counter() - started < 1
    key = first["loading"]
    assert key.startswith("entries ")
    # a second get while it is prepared doesn't start another one
    assert json.loads(await module.Get(hash, ["tls", "entries"], {})) == first
    assert mock_fhem.readings["tls"].get("prepared") != key
    release.set()
    for _ in range(100):
        if mock_fhem.readings["tls"].get("prepared") == key:
            break
        await asyncio.sleep(0.02)
    # the event timeline.js waits for
    assert mock_fhem.readings["tls"]["prepared"] == key
    data = json.loads(await module.Get(hash, ["tls", "entries"], {}))
    assert [e["text"] for e in data["days"][0]["entries"]] == ["Terrace door open"]
    assert len(calls) == 1
    # kept until something of its range changes
    await module.Get(hash, ["tls", "entries"], {})
    assert len(calls) == 1
    await fhem.dispatch_recorded_events(
        "tls", [[[f"{time.time():.3f}", "door", "state: closed"]], {}]
    )
    data = json.loads(await module.Get(hash, ["tls", "entries"], {}))
    assert len(calls) == 2
    assert data["days"][0]["entries"][0]["end_value"] == "closed"
    # a past range isn't prepared again for new events
    old = (datetime.date.today() - datetime.timedelta(days=10)).isoformat()
    await module.Get(hash, ["tls", "entries", old, old], {})
    assert len(calls) == 3
    await fhem.dispatch_recorded_events(
        "tls", [[[f"{time.time():.3f}", "door", "state: open"]], {}]
    )
    await module.flush()
    await module.Get(hash, ["tls", "entries", old, old], {})
    assert len(calls) == 3
    # rules change all answers
    assert await module.Set(hash, ["tls", "hide", "door:state"], {}) is None
    await module.Get(hash, ["tls", "entries", old, old], {})
    assert len(calls) == 4
    await module.Undefine(hash)


def test_thin_out():
    few = [(i, str(i)) for i in range(10)]
    assert thin_out(few) == few
    # a short peak stays
    many = [(i, "500" if i == 7777 else str(i % 3)) for i in range(20_000)]
    thin = thin_out(many, 100)
    assert len(thin) <= 102
    assert (7777, "500") in thin
    assert thin == sorted(thin)
    words = [(i, "on" if i % 2 else "off") for i in range(20_000)]
    thin = thin_out(words, 100)
    assert len(thin) <= 102
    assert thin[0] == words[0]
    assert thin[-1] == words[-1]
    assert len(thin_out([(5, "1")] * 3000)) == 1


@pytest.mark.asyncio
async def test_history_for_curves(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("tlh", None)
    mock_fhem.attributes["tlh"] = {"skip_events": "^hall:humidity:.*"}
    mocker.patch.object(fhem, "sendCommandHash", FakeFhem().send)
    module = timeline(logger)
    hash = {"NAME": "tlh", "FHEMPYTYPE": "timeline"}

    async def history(reading, start, end):
        args = ["tlh", "history", reading, str(start), str(end)]
        for _ in range(100):
            data = json.loads(await module.Get(hash, args, {}))
            if "loading" not in data:
                return data
            await asyncio.sleep(0.05)
        raise AssertionError("no answer")

    await module.Define(hash, ["tlh", "fhempy", "timeline"], {})
    for _ in range(100):
        if mock_fhem.readings["tlh"].get("state") == "recording":
            break
        await asyncio.sleep(0.05)
    now = int(time.time())
    hour = now // 3600 * 3600
    day = 86400
    event = "hall", "temperature"
    # 40 days of hourly values, single events of the last 14 days
    hourly = {
        (hour - i * 3600, *event): ["climate", 20, 22, 84, 4, 21]
        for i in range(40 * 24)
    }
    events = [
        (hour - i * 3600 + 60, *event, "21.5", "trend", "climate")
        for i in range(14 * 24)
    ]
    events += [
        (now - 20 * day, "door", "state", "open", "story", "security"),
        (now - 10 * day, "door", "state", "closed", "story", "security"),
    ]
    module.store.add(events, hourly, {})
    recorded = json.loads(await module.Get(hash, ["tlh", "recorded", "hall"], {}))
    assert recorded["readings"] == ["temperature"]
    assert re.search(recorded["skip"], "hall:humidity: 50")
    assert not re.search(recorded["skip"], "hall:temperature: 21")

    # a day: single values and the one before, no hours
    data = await history("hall:temperature", now - day, now)
    assert data["hours"] == []
    assert 24 <= len(data["values"]) <= 27
    assert data["values"][0][0] < now - day
    assert data["since"] == hour - (40 * 24 - 1) * 3600
    # 30 days: hours with min, max and average, then the single values
    data = await history("hall:temperature", now - 30 * day, now)
    assert data["hours"][0][1:] == [20, 22, 21]
    assert data["hours"][-1][0] < data["values"][0][0]
    assert len(data["hours"]) + len(data["values"]) == pytest.approx(720, abs=3)
    # states are kept as long as the story
    data = await history("door:state", now - 15 * day, now)
    assert [value for _, value in data["values"]] == ["open", "closed"]
    assert data["hours"] == []
    assert await history("door:other", now - day, now) == {
        "since": None,
        "values": [],
        "hours": [],
    }
    assert "error" in await history("door:state", "x", now)
    assert "error" in await history("door", now - day, now)
    # too many events for a month: the hours of all days
    many = [(now - 3 * day + i, *event, "21", "trend", "climate") for i in range(6000)]
    module.store.add(many, {}, {})
    module.invalidate()
    data = await history("hall:temperature", now - 30 * day, now)
    assert data["values"] == []
    assert len(data["hours"]) >= 720
    await module.Undefine(hash)


def test_search_whole_story(tmp_path):
    module = timeline(logger)
    module.hash = {"NAME": "tl"}
    module.infos = INFOS
    module.store = store = Store(str(tmp_path / "t.db"))
    store.open()
    now = time.time()
    old = now - 400 * 86400
    events = [
        (old, "door", "state", "open", "story", "security"),
        (old + 600, "door", "state", "closed", "story", "security"),
        (now - 7200, "light1", "state", "on", "story", "light"),
        (now - 7199.5, "light2", "state", "on", "story", "light"),
        (now - 7199, "light3", "state", "on", "story", "light"),
        (now - 3600, "light1", "state", "off", "story", "light"),
        (now - 50, "hall", "status", "booting", "story", "devices"),
    ]
    store.add(events, {}, {}, [(old - 1, "door", "open", "user", "WEB", "WEB", "")])

    def find(text, limit=100):
        data = json.loads(module.find_json(search.words_of(text), limit, now))
        found = [e for day in data["days"] for e in reversed(day["entries"])]
        assert data["count"] == len(found)
        return [e["text"] for e in found], data

    texts, data = find("Terrace offen")
    assert texts == ["Terrace door open"]
    (day,) = data["days"]
    assert day["day"] == day_of(old)
    assert day["entries"][0]["end"] == old + 600
    assert day["entries"][0]["cause"]["source"] == "user"
    # also by room and by the value which ended it
    assert find("hall closed")[0] == ["Terrace door open"]
    assert find("door on")[0] == []
    # devices switched together are found one by one, newest first
    assert find("living an")[0] == [
        "Light corner on",
        "Light table on",
        "Light sofa on",
    ]
    texts, data = find("living an", 2)
    assert texts == ["Light corner on", "Light table on"]
    assert data["more"]
    # no device has this name: looked for in the values
    assert find("booting")[0] == ["Hallway: status booting"]
    assert find("nonsense")[0] == []
    module._hidden_rules = parse_rules("door:state")
    assert find("terrace")[0] == []
    # only the newest rows of a reading are read: older entries of others
    # aren't shown as if nothing was missing in between
    module._hidden_rules = []
    store.add(
        [
            (now - 1000 + i * 2, "light1", "state", v, "story", "light")
            for i, v in enumerate(["on", "off"] * 100)
        ],
        {},
        {},
    )
    texts, data = find("light", 10)
    assert set(texts) == {"Light sofa on"}
    assert data["more"]
    store.close()


@pytest.mark.asyncio
async def test_get_find(tmp_path):
    module = timeline(logger)
    module.hash = {"NAME": "tl"}
    module.infos = INFOS
    module.store = Store(str(tmp_path / "t.db"))
    module.store.open()
    module._pending.append((time.time(), "door", "state", "open", "story", "security"))
    data = json.loads(
        await module.get_find(None, {"limit": "5", "text": "Terrace Open"})
    )
    assert data["count"] == 1
    assert "error" in json.loads(
        await module.get_find(None, {"limit": "x", "text": "a"})
    )
    assert "error" in json.loads(await module.get_find(None, {"limit": "5"}))
    module.store.close()


@pytest.mark.asyncio
async def test_last_story_right_away(mocker, monkeypatch, tmp_path):
    """open pages and notifies get a new event within seconds, a burst of
    events only once"""
    monkeypatch.setattr("fhempy.lib.timeline.timeline.STORY_DELAY", 0.05)
    told = mocker.patch.object(fhem, "readingsSingleUpdate", mocker.AsyncMock())
    module = timeline(logger)
    module.hash = {"NAME": "tl"}
    module.infos = INFOS
    module.store = Store(str(tmp_path / "t.db"))
    module.store.open()
    now = time.time()
    await module.handle_events(
        [(now, "light1", "state", "on"), (now, "door", "state", "open")], {}
    )
    # no story
    await module.handle_events([(now, "hall", "temperature", "20")], {})
    await asyncio.sleep(0.2)
    told.assert_awaited_once_with(module.hash, "last_story", "Terrace door open", 1)
    await module.handle_events([(now, "hall", "temperature", "21")], {})
    await asyncio.sleep(0.1)
    assert told.await_count == 1
    await module.handle_events([(now + 1, "door", "state", "closed")], {})
    await asyncio.sleep(0.1)
    assert told.await_args.args[2] == "Terrace door closed"
    module.store.close()


@pytest.mark.asyncio
async def test_complete_waits_for_prepared_answers(monkeypatch):
    """other modules (dashboard) never get {"loading": ...}, which looked like
    a day without entries"""
    module = timeline(logger)
    module.hash = {"NAME": "tl"}
    calls = []

    async def build():
        await asyncio.sleep(0.5)
        calls.append(1)
        return json.dumps({"days": [{"entries": ["door"]}]})

    async def get(hash, params):
        return await module.answer("entries x", time.time() - 10, build)

    async def announce(*args):
        pass

    module._announce = set()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(fhem, "readingsSingleUpdate", announce)
        assert json.loads(await get(None, {})) == {"loading": "entries x"}
        assert await module.complete(get, {}) == {"days": [{"entries": ["door"]}]}
        assert calls == [1]

        async def never(hash, params):
            module._preparing["x"] = asyncio.get_running_loop().create_future()
            return '{"loading": "x"}'

        monkeypatch.setattr("fhempy.lib.timeline.timeline.COMPLETE_TIMEOUT", 0.05)
        with pytest.raises(TimeoutError):
            await module.complete(never, {})


@pytest.mark.asyncio
async def test_summary_after_absence(mocker, tmp_path):
    published = mocker.patch(
        "fhempy.lib.timeline.timeline.notify.publish", mocker.AsyncMock()
    )
    told = mocker.patch.object(fhem, "readingsSingleUpdate", mocker.AsyncMock())
    mocker.patch.object(fhem, "AttrVal", mocker.AsyncMock(return_value="DE"))
    module = timeline(logger)
    module.hash = {"NAME": "tl"}
    module.infos = INFOS
    module._attr_away_summary = 20
    module.store = store = Store(str(tmp_path / "t.db"))
    store.open()
    end = day_start("2026-08-20") + 43200
    start = end - 14 * 86400

    await module.update_absence(start, "absent")
    await module.update_absence(start + 3600, "home")
    # a short absence
    published.assert_not_awaited()

    await module.update_absence(start + 7200, "gone")
    await module.update_absence(end, "home")
    title = published.await_args.args[2]
    assert title == {
        "DE": "14 Tage weg: alles ruhig",
        "EN": "14 days away: everything quiet",
    }
    assert published.await_args.kwargs["level"] == "info"

    motions = [
        (start + 90000 + i * 3600, "hall", "motion", v, "story", "presence")
        for i, v in enumerate(["motion", "nomotion"] * 3)
    ]
    store.add(
        [
            (start + 86400, "door", "state", "open", "story", "security"),
            (start + 86700, "door", "state", "closed", "story", "security"),
            (start + 90000, "light1", "state", "on", "story", "light"),
            # coming home: no alert
            (end - 60, "door", "state", "open", "story", "security"),
            *motions,
        ],
        {},
        {},
    )
    await module.update_absence(start + 7201, "gone")
    await module.update_absence(end, "home")
    title, text = published.await_args.args[2:4]
    assert title["DE"] == "14 Tage weg: Terrace door offen 1× und mehr"
    assert text["DE"] == (
        "Terrace door offen, 07.08. 12:00 · Hallway Bewegung, 3×. Sonst ruhig."
    )
    assert text["EN"] == (
        "Terrace door open, Aug 07, 12:00 · Hallway motion, 3×. Otherwise quiet."
    )
    assert published.await_args.kwargs["level"] == "warning"
    assert told.await_args.args[1:3] == ("away_summary", f"{title['DE']}. {text['DE']}")

    published.reset_mock()
    module._attr_away_summary = 0
    await module.update_absence(start + 7202, "gone")
    await module.update_absence(end, "home")
    published.assert_not_awaited()
    store.close()


def test_summary_alarm_first_and_short():
    def entry(i, reading, value, category):
        name = f"Sensor {i}"
        return {
            "device": f"d{i}",
            "label": name,
            "reading": reading,
            "value": value,
            "category": category,
            "text": f"{name}: {reading} {value}",
            "alert": True,
            "count": 1,
            "ts": i,
        }

    entries = [entry(i, "motion", "motion", "presence") for i in range(7)]
    entries.append(entry(9, "smoke", "smoke", "security"))
    title, text = away.summary(entries, 0, 30 * 3600, "DE")
    assert title == "30 Stunden weg: Sensor 9 Rauch 1× und mehr"
    assert text.startswith("Sensor 9 Rauch, ")
    assert text.endswith(" · 3 weitere. Sonst ruhig.")


@pytest.mark.asyncio
async def test_events_are_collected_but_other_modules_see_them(mocker):
    module = timeline(logger)
    module.flush = mocker.AsyncMock()
    assert not module.flush_due()
    module._pending = [None] * timeline_module.FLUSH_EVENTS
    assert module.flush_due()
    module._pending = [None]
    running.add(module)
    try:
        # e.g. doif_editor computes values every minute
        await running.flush()
        module.flush.assert_not_awaited()
        module.flushed -= running.MAX_AGE
        assert not module.flush_due()
        await running.flush()
        module.flush.assert_awaited_once()
        module.flushed -= timeline_module.FLUSH_INTERVAL
        assert module.flush_due()
    finally:
        running.remove(module)
