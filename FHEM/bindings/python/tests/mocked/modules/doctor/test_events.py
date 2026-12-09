import datetime

from fhempy.lib.doctor import events


def stats(seconds=3600, **devices):
    return {"seconds": seconds, "devices": devices}


def test_candidates_only_repeated_readings():
    counts = stats(
        sensor={
            "rssi": [600, 590],
            "temperature": [600, 100],
            "battery": [10, 9],
            "action": [500, 500],
        },
        quiet={"rssi": [40, 39]},
        rule={"state": [900, 900]},
    )
    infos = {"sensor": {"TYPE": "MQTT2_DEVICE"}, "rule": {"TYPE": "DOIF"}}
    found = events.candidates(counts, infos)
    assert [c["name"] for c in found] == ["sensor"]
    # temperature changes, battery too rare, action: a repeat is a new press
    assert list(found[0]["readings"]) == ["rssi"]
    assert found[0]["repeated_per_hour"] == 590


def test_candidates_scaled_to_an_hour():
    found = events.candidates(stats(600, plug={"voltage": [100, 100]}))
    assert found[0]["readings"]["voltage"] == [600, 600]


def user(name, type_, DEF="", notifydev="", **regexps):
    return {
        "NAME": name,
        "TYPE": type_,
        "DEF": DEF,
        "NOTIFYDEV": notifydev,
        "REGEXP": regexps,
    }


def device(users, readings=None):
    return {
        "NAME": "sensor",
        "readings": readings or {"rssi": "-60", "temperature": "21.5", "state": "on"},
        "users": users,
    }


def test_doif_using_one_reading_blocks_only_that():
    doif = user(
        "di_heat", "DOIF", "([sensor:temperature] < 20) (set heat on)", "sensor"
    )
    result = events.check_device(device([doif]), ["rssi", "temperature"])
    assert result["safe"] == ["rssi"]
    assert result["risky"] == {"temperature": ["di_heat"]}


def test_doif_device_without_reading_means_state():
    doif = user("di_x", "DOIF", '([sensor] eq "on") (set lamp on)', "sensor")
    result = events.check_device(device([doif]), ["rssi", "state"])
    assert result["safe"] == ["rssi"]
    assert result["risky"] == {"state": ["di_x"]}


def test_notify_regexp_of_the_device_blocks_all():
    notify = user(
        "n_all", "notify", "sensor {Log 1, $EVENT}", "sensor", REGEXP="sensor"
    )
    result = events.check_device(device([notify]), ["rssi", "temperature"])
    assert result["safe"] == []


def test_notify_regexp_of_other_reading_is_fine():
    notify = user(
        "n_t",
        "notify",
        "sensor:temperature.* {...}",
        "sensor",
        REGEXP="sensor:temperature.*",
    )
    result = events.check_device(device([notify]), ["rssi", "temperature"])
    assert result["safe"] == ["rssi"]
    assert result["risky"] == {"temperature": ["n_t"]}


def test_watchdog_with_wildcard_blocks_all():
    dog = user("w", "watchdog", "sensor:.* 01:00 SAME {alarm}", "sensor")
    result = events.check_device(device([dog]), ["rssi", "temperature"])
    assert set(result["risky"]) == {"rssi", "temperature"}


def test_logs_and_displays_dont_block():
    log = user(
        "FileLog_sensor",
        "FileLog",
        "./log/sensor.log sensor:.*",
        "sensor",
        REGEXP="sensor:.*",
    )
    web = user("WEB", "FHEMWEB")
    group = user("rg", "readingsGroup", "sensor:rssi")
    result = events.check_device(device([log, web, group]), ["rssi"])
    assert result["safe"] == ["rssi"]
    assert result["logged"] == ["FileLog_sensor"]


def test_unreadable_regexp_blocks():
    notify = user("n", "notify", "x", "", REGEXP="sensor:(?<=\\w+)rssi")
    result = events.check_device(device([notify]), ["rssi"])
    assert result["safe"] == []


def test_listener_on_device_without_naming_it_blocks():
    other = user("bridge", "SomeBridge", "", "sensor")
    assert events.check_device(device([other]), ["rssi"])["safe"] == []


def test_global_listener_without_mention_is_a_note():
    other = user("bridge", "SomeBridge", "", "")
    result = events.check_device(device([other]), ["rssi"])
    assert result["safe"] == ["rssi"]
    assert result["listens"] == ["bridge"]


def test_users_by_name():
    doif = user("di", "DOIF", "([sensor:rssi] < -90) (set x on)", "sensor")
    data = device(["di"])
    assert events.check_device(data, ["rssi"], {"di": doif})["risky"] == {
        "rssi": ["di"]
    }


def test_mention_needs_whole_name():
    assert (
        list(events.mentions("([sensor2:rssi] < -90) (set sensor.x on)", "sensor"))
        == []
    )
    assert list(events.mentions("[sensor:rssi] and [sensor]", "sensor")) == [
        "rssi",
        None,
    ]


def test_plan_attrs_without_attributes_keeps_other_events():
    eocr, eour = events.plan_attrs("", "", ["rssi", "link_quality"])
    assert eocr == "rssi,link_quality"
    assert eour == "(?!(?:rssi|link_quality)$).*"
    import re

    others = re.compile("^" + eour + "$")
    assert others.match("temperature")
    assert not others.match("rssi")
    assert others.match("rssi2")


def test_plan_attrs_existing_eocr_only_adds():
    assert events.plan_attrs("temperature:0.5", "", ["rssi"]) == (
        "temperature:0.5,rssi",
        "",
    )


def test_plan_attrs_eour_forcing_reading():
    assert events.plan_attrs("", ".*", ["rssi"]) is None
    assert events.plan_attrs("", "battery", ["rssi"]) == (
        "rssi",
        "battery,(?!(?:rssi)$).*",
    )


def test_plan_attrs_escapes_dots():
    eocr, eour = events.plan_attrs("", "", ["power.total"])
    assert eocr == "power\\.total"


def test_buckets_keep_24_hours():
    now = datetime.datetime(2026, 12, 9, 12, 0, 0)
    buckets = []
    events.add_bucket(
        buckets, stats(3600, a={"rssi": [10, 9]}), now - datetime.timedelta(hours=25)
    )
    events.add_bucket(
        buckets, stats(3600, a={"rssi": [20, 18]}), now - datetime.timedelta(hours=1)
    )
    events.add_bucket(
        buckets, stats(3600, a={"rssi": [5, 5]}, b={"power": [7, 0]}), now
    )
    assert len(buckets) == 2
    total = events.aggregate(buckets, stats(600, a={"rssi": [1, 1]}))
    assert total["seconds"] == 7800
    assert total["devices"]["a"]["rssi"] == [26, 24]
    assert events.top_readings(total) == [("a", "rssi", 26, 24), ("b", "power", 7, 0)]


def test_reading_status():
    checked = {"s": {"safe": ["rssi"], "risky": {"temperature": ["di"]}}}
    applied = {"p": {"readings": ["voltage"]}}
    assert events.reading_status("s", "rssi", 100, 95, 1, checked, applied) == (
        "safe",
        [],
    )
    assert events.reading_status("s", "temperature", 100, 95, 1, checked, applied) == (
        "used",
        ["di"],
    )
    assert events.reading_status("s", "action", 100, 95, 1, checked, applied) == (
        "repeat",
        [],
    )
    assert events.reading_status("p", "voltage", 100, 95, 1, checked, applied) == (
        "applied",
        [],
    )
    assert events.reading_status("s", "rssi", 100, 10, 1, checked, applied) == (
        "ok",
        [],
    )


def test_findings():
    report = {
        "measured": "2026-12-09T12:00:00",
        "seconds": 7200,
        "total_per_hour": 2000,
        "devices": [
            {
                "name": "sensor",
                "repeated_per_hour": 1000,
                "readings": {"rssi": [600, 590], "temperature": [500, 410]},
                "safe": ["rssi"],
                "risky": {"temperature": ["di_heat"]},
                "logged": ["FileLog_sensor"],
                "listens": [],
            },
            {
                "name": "plug",
                "repeated_per_hour": 100,
                "readings": {"voltage": [100, 100]},
                "safe": [],
                "risky": {"voltage": ["n_volt"]},
                "logged": [],
                "listens": [],
            },
        ],
    }
    found = {
        f["id"]: f
        for f in events.findings(report, {}, "DE", {"sensor": {"alias": "Sensor Bad"}})
    }
    assert set(found) == {"events", "events:sensor", "events:plug"}
    assert found["events"]["title"].startswith("2 Geräte")
    assert "55 %" in found["events"]["title"]
    assert {"fix": "events:all", "label": "eventsAll"} in found["events"]["fixes"]
    sensor = found["events:sensor"]
    assert sensor["title"] == "Sensor Bad: ≈ 1.000 Events/Stunde ohne Änderung"
    assert "temperature" in sensor["help"] and "rssi" in sensor["help"]
    assert "verwendet in di_heat" in sensor["detail"]
    assert {"fix": "events:sensor", "label": "events"} in sensor["fixes"]
    assert [l["name"] for l in sensor["links"]] == ["sensor", "di_heat"]
    # nothing safe: only open
    assert found["events:plug"]["fixes"] == [{"open": "plug"}]

    applied = {"sensor": {"eocr": "", "eour": "", "readings": ["rssi"]}}
    found = {f["id"]: f for f in events.findings(report, applied, "EN")}
    assert "events:sensor" not in found
    assert found["events_done"]["fixes"] == [
        {"fix": "events_undo:all", "label": "eventsUndoAll"}
    ]
