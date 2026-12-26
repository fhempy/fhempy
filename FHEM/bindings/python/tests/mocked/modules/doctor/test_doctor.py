import asyncio
import datetime
import json
import logging
import shutil
import subprocess

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.doctor import checks, history
from fhempy.lib.doctor.doctor import doctor

logger = logging.getLogger(__name__)
NOW = datetime.datetime(2026, 12, 5, 12, 0, 0)


def assert_valid_perl(cmd):
    """compiles the command like FHEM's eval, without running it"""
    perl = shutil.which("perl")
    if perl is None:
        return
    result = subprocess.run(
        [perl, "-c", "-e", "sub x { " + cmd + " }"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def dev(name, type_="MQTT2_DEVICE", readings=None, last="2026-12-05 11:00:00", **extra):
    info = {
        "NAME": name,
        "TYPE": type_,
        "STATE": extra.pop("state", "ok"),
        "alias": extra.pop("alias", ""),
        "readings": readings if readings is not None else {"state": "on"},
        "last": last,
    }
    info.update(extra)
    return info


def infos():
    items = [
        dev("Fenster", readings={"battery": "8"}, alias="Fenster Bad"),
        dev("Rauch", readings={"battery": "low"}),
        dev("Volt", readings={"battery": "2.9"}),
        dev("Voll", readings={"battery": "100", "batteryState": "ok"}),
        dev("Alt", last="2026-11-20 10:00:00"),
        dev("Plug", readings={"state": "unreachable"}, last="2026-11-01 10:00:00"),
        dev("Zigbee", readings={"availability": "offline"}),
        dev("di_test", "DOIF", readings={"error": "syntax error in condition"}),
        dev("di_ok", "DOIF", readings={"error": ""}),
        dev("Var", "dummy", last="2020-01-01 00:00:00"),
        dev("Aus", last="2020-01-01 00:00:00", disable="1"),
        dev("Hue", "HUEBridge", state="Error: connect failed"),
        dev("Tool", "fhempy", last="2020-01-01 00:00:00", TOOL=True),
    ]
    return {i["NAME"]: i for i in items}


def test_device_findings():
    found = {
        f["id"]: f
        for f in checks.device_findings(infos(), "DE", NOW, editor="automations")
    }
    assert set(found) == {
        "battery:Fenster",
        "battery:Rauch",
        "dead:Alt",
        "offline:Plug",
        "offline:Zigbee",
        "rule:di_test",
        "state:Hue",
        "unused:Aus",
    }
    assert found["unused:Aus"]["title"] == "Aus ist seit 6 Jahren deaktiviert"
    assert {"delete": "Aus"} in found["unused:Aus"]["fixes"]
    assert found["battery:Fenster"]["links"] == [
        {"name": "Fenster", "label": "Fenster Bad", "type": "MQTT2_DEVICE"}
    ]
    assert found["battery:Fenster"]["title"] == "Batterie von Fenster Bad schwach (8 %)"
    assert found["dead:Alt"]["title"] == "Alt meldet sich seit 15 Tagen nicht"
    assert found["offline:Plug"]["title"].endswith("(state: unreachable)")
    assert found["rule:di_test"]["fixes"][0] == {
        "editor": "automations",
        "rule": "di_test",
    }
    assert found["rule:di_test"]["level"] == "error"


def test_unused_devices_and_rules():
    items = {
        i["NAME"]: i
        for i in [
            dev("Sensor", readings={"battery": "5"}, last="2026-08-01 10:00:00"),
            dev("Sensor2", last="2026-11-01 10:00:00"),
            dev(
                "di_old",
                "DOIF",
                last="2026-07-01 10:00:00",
                DEF="([Sensor:temperature] > 25) (set Fan on)",
            ),
            dev("n_new", "notify", DEF="Sensor:on set Lamp on"),
            dev("n_other", "notify", DEF="Sensor2.x:on set Sensor20 on"),
            dev("at_old", "at", last="2026-01-01 10:00:00", DEF="*10:00 set x on"),
            dev("Tool", "fhempy", last="2020-01-01 00:00:00", TOOL=True),
            dev("Dummy", "dummy", last="2020-01-01 00:00:00"),
            dev("Empty", readings={}, last=""),
        ]
        + [dev(n) for n in ("Fan", "Lamp", "x", "Sensor20", "Sensor2_x")]
    }
    found = {
        f["id"]: f
        for f in checks.device_findings(items, "EN", NOW, editor="automations")
    }
    assert set(found) == {"unused:Sensor", "unused:di_old", "dead:Sensor2"}
    sensor = found["unused:Sensor"]
    assert sensor["level"] == "info"
    assert sensor["title"] == "Sensor unused for 4 months"
    assert "2026-08-01" in sensor["help"]
    assert sensor["fixes"] == [{"open": "Sensor"}, {"delete": "Sensor"}]
    assert [u["name"] for u in sensor["used_by"]] == ["di_old", "n_new"]
    rule = found["unused:di_old"]
    assert rule["title"] == "Rule di_old hasn't done anything for 5 months"
    assert rule["fixes"][0] == {"editor": "automations", "rule": "di_old"}
    assert rule["used_by"] == []
    # off
    found = checks.device_findings(items, "EN", NOW, unused_days=0)
    assert "unused:Sensor" not in {f["id"] for f in found}
    assert "battery:Sensor" in {f["id"] for f in found}


def test_rule_uses_device_name_only_as_whole_word():
    assert checks.uses("([lamp:state] eq 'on')", "lamp")
    assert checks.uses("lamp:on set x off", "lamp")
    assert checks.uses("(set lamp on)", "lamp")
    assert not checks.uses("set lamp2 on", "lamp")
    assert not checks.uses("set lamp.1 on", "lamp")
    assert not checks.uses("set my_lamp on", "lamp")
    assert checks.uses("set lamp.1 on", "lamp.1")


def test_log_findings_link_devices():
    groups = checks.group_log(
        checks.parse_log(
            [
                "2026.12.05 10:00:01 1: Sensor: set on failed, global error\n",
                "2026.12.05 10:00:02 2: Unknown command xyz\n",
            ]
        )
    )
    found = checks.log_findings(groups, "EN", {"Sensor": dev("Sensor", alias="Bad")})
    links = {f["title"]: f["links"] for f in found}
    assert next(v for k, v in links.items() if "Sensor" in k) == [
        {"name": "Sensor", "label": "Bad", "type": "MQTT2_DEVICE"}
    ]
    assert next(v for k, v in links.items() if "xyz" in k) == []


def test_expired_login():
    items = {
        "car": dev(
            "car",
            "fhempy",
            readings={
                "connection": "auth_error",
                "connection_error": "Volvo login refused or expired",
            },
        ),
        "inverter": dev("inverter", "fhempy", readings={"connection": "offline"}),
        "plug": dev("plug", "fhempy", readings={"connection": "online"}),
    }
    found = {f["id"]: f for f in checks.device_findings(items, "EN", NOW, editor="")}
    assert set(found) == {"login:car", "offline:inverter"}
    assert found["login:car"]["title"] == "Login of car expired"
    assert found["login:car"]["level"] == "error"
    assert "Volvo" in found["login:car"]["detail"]


def test_battery():
    assert checks.battery_low({"battery": "12 %"}) == ("battery", "12 %")
    assert checks.battery_low({"battery": "3"}) == ("battery", "3 %")
    assert checks.battery_low({"battery": "3.0"}) is None
    assert checks.battery_low({"battery_low": "true"}) == ("battery_low", "true")
    assert checks.battery_low({"battery_low": "false"}) is None
    assert checks.battery_low({"batteryState": "ok"}) is None
    assert checks.battery_low({"batteryState": "critical"}) is not None


def test_global_findings():
    found = checks.global_findings(
        {"unsaved": 3, "motd": "SecurityCheck:\n  WEB is not password protected"}, "EN"
    )
    assert [f["id"] for f in found] == ["unsaved", "motd"]
    assert found[0]["title"] == "3 changes are not saved"
    assert checks.global_findings({"unsaved": 0, "motd": "none"}) == []


LOG = [
    "2026.12.05 10:00:01 1: Cannot load module MAX\n",
    "2026.12.05 10:00:02 2: PERL WARNING: Use of uninitialized value in concatenation at ./FHEM/99_myUtils.pm line 12.\n",
    "2026.12.05 10:05:02 2: PERL WARNING: Use of uninitialized value in concatenation at ./FHEM/99_myUtils.pm line 15.\n",
    "2026.12.05 10:06:00 3: just info\n",
    "2026.12.05 10:07:00 2: HttpUtils: connect to http://192.168.1.20:80 timed out\n",
    "2026.12.05 10:08:00 2: HttpUtils: connect to http://192.168.1.21:80 timed out\n",
]


def test_log_groups():
    groups = checks.group_log(checks.parse_log(LOG))
    assert len(groups) == 3
    found = checks.log_findings(groups, "DE")
    by_count = sorted((f["count"], f["level"]) for f in found)
    assert by_count == [(1, "error"), (2, "warning"), (2, "warning")]
    timeout = next(f for f in found if "timed out" in f["title"])
    assert "antwortet nicht" in timeout["help"]
    module = next(f for f in found if "MAX" in f["title"])
    assert "MAX" in module["help"] and module["id"].startswith("log:")
    assert " " not in module["id"] and "=" not in module["id"]


class FakeFhem:
    def __init__(self):
        self.commands = []
        # the module checks with the real time: move the times along
        shift = datetime.datetime.now() - NOW
        self.devices = infos()
        for info in self.devices.values():
            last = checks.parse_time(info["last"])
            info["last"] = str(last + shift)[:19]
        self.deleted = []
        self.unsaved = 2
        self.buffer = []

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if "structChangeHist" in cmd:
            return json.dumps(
                {
                    "devices": self.devices,
                    "unsaved": self.unsaved,
                    "motd": "none",
                    "editor": "",
                    "logfile": "fhem-2026-12.log",
                }
            )
        if "open(my $fh" in cmd:
            return json.dumps(LOG[:3])
        if "'.doctorLog'} = []" in cmd:
            lines, self.buffer = self.buffer, []
            return json.dumps(lines)
        if "CommandDelete" in cmd:
            name = cmd.split("'")[1]
            self.deleted.append(name)
            self.devices.pop(name)
            self.unsaved += 1
            return ""
        if "CommandSave" in cmd:
            self.unsaved = 0
            return ""
        if "AttrVal('global', 'language'" in cmd:
            return "EN"
        return ""


@pytest.mark.asyncio
async def test_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("doc", None)
    mock_fhem.attributes["doc"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    events = mocker.patch.object(
        fhem, "setEventDevices", mocker.AsyncMock(return_value=True)
    )
    module = doctor(logger)
    hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    await module.Define(hash, ["doc", "fhempy", "doctor"], {})
    for _ in range(100):
        if mock_fhem.readings["doc"].get("state") not in (None, "starting"):
            break
        await asyncio.sleep(0.05)
    # the rule with an error too: solved right away
    assert events.call_args[0][1] == ["di_test", "doc", "global"]
    assert any("$logInform{'doc'}" in c for c in fake.commands)
    data = json.loads(await module.get_findings(hash, {}))
    ids = [f["id"] for f in data["findings"]]
    assert "unsaved" in ids and "battery:Fenster" in ids
    assert sum(i.startswith("log:") for i in ids) == 2
    assert data["logfile"] == "fhem-2026-12.log"
    readings = mock_fhem.readings["doc"]
    assert readings["errors"] == 2  # rule and Cannot load module
    assert readings["state"].startswith("2 errors")

    # new log lines come with an event
    fake.buffer = [LOG[4], LOG[5]]
    await module.handle_event("doc", "log_new", "2")
    data = json.loads(await module.get_findings(hash, {}))
    assert sum(f["id"].startswith("log:") for f in data["findings"]) == 3

    # fixes and hiding
    await module.set_fix(hash, {"id": "save"})
    assert "unsaved" not in [
        f["id"] for f in json.loads(await module.get_findings(hash, {}))["findings"]
    ]
    log_id = next(f["id"] for f in data["findings"] if "timed out" in f["title"])
    await module.set_fix(hash, {"id": log_id})
    await module.set_ignore(hash, {"id": "battery:Fenster"})
    data = json.loads(await module.get_findings(hash, {}))
    ids = [f["id"] for f in data["findings"]]
    assert log_id not in ids and "battery:Fenster" not in ids and data["ignored"] == 1
    stored = json.loads((tmp_path / ".fhempy" / "doctor" / "doc.json").read_text())
    assert stored["ignored"] == ["battery:Fenster"]
    await module.set_unignore_all(hash, {})

    # history of errors and warnings
    hist = json.loads(await module.get_history(hash, {"unit": "day"}))
    assert hist["unit"] == "day" and len(hist["buckets"]) == 30
    assert hist["buckets"][-1]["open"] is not None
    of = json.loads(module.get_history_of(hash, {"unit": "hour", "id": "log:x"}))
    assert of["id"] == "log:x" and all(b["k"] == 0 for b in of["buckets"])
    detail = json.loads(
        await module.get_history_detail(hash, {"unit": "hour", "key": "2026-12-05T10"})
    )
    assert detail["e"] == 1 and len(detail["messages"]) == 3
    await module.save_history()
    stored = json.loads(
        (tmp_path / ".fhempy" / "doctor" / "doc_history.json").read_text()
    )
    assert "2026-12-05T10" in stored["hours"] or stored["hours"] == {}

    # mark all as read: hidden while the problem lasts
    await module.set_mark_all_read(hash, {})
    data = json.loads(await module.get_findings(hash, {}))
    assert data["findings"] == [] and data["read"] > 0
    assert mock_fhem.readings["doc"]["state"] == "ok"
    stored = json.loads((tmp_path / ".fhempy" / "doctor" / "doc.json").read_text())
    assert "battery:Fenster" in stored["read"]
    # lines read before (log file read again at a restart) stay read
    stored = json.loads((tmp_path / ".fhempy" / "doctor" / "doc.json").read_text())
    assert len(stored["log_read"]) == 3
    fake.buffer = [LOG[4]]
    await module.handle_event("doc", "log_new", "1")
    assert json.loads(await module.get_findings(hash, {}))["findings"] == []
    # a log message which comes again is shown again, counted from 0
    fake.buffer = [LOG[4].replace("10:07:00", "11:07:00")]
    await module.handle_event("doc", "log_new", "1")
    found = json.loads(await module.get_findings(hash, {}))["findings"]
    assert len(found) == 1 and found[0]["id"].startswith("log:")
    assert found[0]["count"] == 1
    assert found[0]["times"] == ["2026.12.05 11:07:00"]
    ids = [f["id"] for f in found]
    # a problem which is gone and comes back is shown again
    module.read.add("battery:Gone")
    await module.check()
    assert "battery:Gone" not in module.read and "battery:Fenster" in module.read
    await module.set_unread_all(hash, {})
    ids = [f["id"] for f in json.loads(await module.get_findings(hash, {}))["findings"]]
    assert "battery:Fenster" in ids
    assert "unknown fix" in await module.set_fix(hash, {"id": "nope"})

    # deleting: only what is listed as unused
    assert "unused:Aus" in [f["id"] for f in module.findings]
    answer = await module.set_delete(hash, {"name": "Fenster"})
    assert "not unused" in answer and fake.deleted == []
    assert await module.set_delete(hash, {"name": "Aus"}) == ""
    assert fake.deleted == ["Aus"]
    assert any(c == "CommandDelete(undef, 'Aus')" for c in fake.commands)
    ids = [f["id"] for f in module.findings]
    assert "unused:Aus" not in ids and "unsaved" in ids
    assert "not unused" in await module.set_delete(hash, {"name": "Aus"})
    # deleting: a device which refers to a device that doesn't exist
    fake.devices["plot"] = dev("plot", "SVG", DEF="FileLog_gone:temp:CURRENT")
    await module.check(["plot"])
    plot = next(f for f in module.findings if f["id"] == "missing_ref:plot")
    assert {"delete": "plot"} in plot["fixes"]
    assert await module.set_delete(hash, {"name": "plot"}) == ""
    assert fake.deleted == ["Aus", "plot"]

    # global changes check again
    count = sum("structChangeHist" in c for c in fake.commands)
    mocker.patch("fhempy.lib.doctor.doctor.GLOBAL_DELAY", 0)
    await module.handle_event("global", "", "DEFINED x_doif_editor_check")
    await module.handle_event("global", "", "DELETED Alt")
    await asyncio.sleep(0.1)
    assert sum("structChangeHist" in c for c in fake.commands) == count + 1
    # only the changed device was read, not all devices of FHEM
    last = [c for c in fake.commands if "structChangeHist" in c][-1]
    assert "foreach my $d (@{['Alt']})" in last
    assert "keys %defs" not in last.split("my ($ed)")[0]
    assert "battery:Fenster" in [f["id"] for f in module.findings]
    # save: no device changed, only the global values are read again
    await module.handle_event("global", "", "SAVE")
    await asyncio.sleep(0.1)
    last = [c for c in fake.commands if "structChangeHist" in c][-1]
    assert "foreach my $d (@{[]})" in last
    assert_valid_perl(last)
    assert "battery:Fenster" in [f["id"] for f in module.findings]

    await module.Undefine(hash)
    assert "delete $logInform{'doc'}" in fake.commands[-1]


def test_harmless_log_lines():
    lines = [
        "2026.01.01 10:00:00 0: Server started with 6 defined entities",
        "2026.01.01 10:00:00 1: Including fhem.cfg",
        "2026.01.01 10:00:01 1: ws:127.0.0.1:15733 reappeared (io)",
        "2026.01.01 10:00:02 1: ws:127.0.0.1:15733 disconnected, waiting to reappear (io)",
        "2026.01.01 10:00:03 1: PERL WARNING: Use of uninitialized value",
        "2026.01.01 10:00:04 1: lamp: unknown command",
    ]
    entries = checks.parse_log(lines)
    assert [(e[1], e[2][:10]) for e in entries] == [
        (2, "ws:127.0.0"),
        (2, "PERL WARNI"),
        (1, "lamp: unkn"),
    ]


def test_rule_uses_missing_device():
    infos = {
        "Lamp": {"NAME": "Lamp", "TYPE": "MQTT2_DEVICE", "readings": {}},
        "Door": {"NAME": "Door", "TYPE": "MQTT2_DEVICE", "readings": {}},
        "r1": {
            "NAME": "r1",
            "TYPE": "DOIF",
            "DEF": '([Gone:state] eq "on" and [08:00]) (set Lamp on) (set Old_Lamp off)',
            "readings": {},
        },
        "n1": {
            "NAME": "n1",
            "TYPE": "notify",
            "DEF": "Door:open set Lamp on",
            "readings": {},
        },
    }
    found = [f for f in checks.device_findings(infos, "EN") if f["kind"] == "missing"]
    assert [f["device"] for f in found] == ["r1"]
    assert "Gone, Old_Lamp" in found[0]["title"]


def test_automations_using_devices_which_dont_exist():
    names = {"Lamp", "Door", "Sensor", "global", "Heater"}

    def rule(type_, definition):
        return checks.missing_devices({"TYPE": type_, "DEF": definition}, names)

    # DOIF event triggers, Perl functions, set with several devices,
    # setreading/trigger/get
    assert rule(
        "DOIF",
        '(["Gone_Button:short"] or ["^Door$:open"]) '
        "(set Lamp,Old_Lamp on, setreading Old_Dummy x 1) "
        'DOELSEIF ({ReadingsVal("Old_Sensor", "temperature", 0) > 20}) '
        "(trigger Old_Trigger on;; get Old_Get status)",
    ) == [
        "Gone_Button",
        "Old_Sensor",
        "Old_Lamp",
        "Old_Dummy",
        "Old_Trigger",
        "Old_Get",
    ]
    # notify: trigger device as plain name, regexps can't be checked
    assert rule("notify", "Old_Door:open set Lamp on") == ["Old_Door"]
    assert rule("notify", "^Old_Door$ set Lamp on") == ["Old_Door"]
    assert rule("notify", "(Door|Old_Door):open set Lamp on") == []
    assert rule("notify", "Door_.*:open set Lamp on") == []
    assert rule("notify", 'global:INITIALIZED {fhem("set Old_Heater on")}') == [
        "Old_Heater"
    ]
    # watchdog: both regexps, SAME, command
    assert rule("watchdog", "Old_Sensor 00:30 SAME set Old_Alarm on") == [
        "Old_Sensor",
        "Old_Alarm",
    ]
    assert rule("watchdog", "Sensor 00:30 Old_Reset:.* set Lamp on") == ["Old_Reset"]
    # at: the time is no device
    assert rule("at", "*08:00:00 set Old_Lamp on") == ["Old_Lamp"]
    # words in texts, devspecs, $SELF, regexps and times are no devices
    assert (
        rule(
            "DOIF",
            '([08:00-10:00] and [$SELF:x] eq "on" and [Sensor:state] =~ /[a-z0-9]/) '
            '(set TYPE=dummy off, set $SELF on, {Log 1, "please set the lamp on"}, '
            "set room=Kitchen off, set Lamp_% on)",
        )
        == []
    )


def test_please_define_links_the_rules():
    infos = {
        "Lamp": {"NAME": "Lamp", "TYPE": "MQTT2_DEVICE", "readings": {}},
        "r1": {"NAME": "r1", "TYPE": "DOIF", "DEF": "([Lamp]) (set Gone on)"},
        "n1": {"NAME": "n1", "TYPE": "notify", "DEF": "Lamp:on set Lamp off"},
    }
    links = checks.log_links("Please define Gone first", infos)
    assert [l["name"] for l in links] == ["r1"]
    assert [l["name"] for l in checks.log_links("Lamp: unknown", infos)] == ["Lamp"]


def test_long_log_message_is_cut_before_grouping():
    huge = "Dump " + "x 1 " * 200000
    assert len(checks.normalize(huge)) <= 200
    assert checks.normalize("Error 12 in a") == checks.normalize("Error 13 in a")


@pytest.mark.asyncio
async def test_add_log_groups_in_thread_and_keeps_removed_entries_removed(mocker):
    module = doctor(logger)
    line = "2026.12.05 10:00:01 1: Cannot load module MAX\n"
    await module.add_log([line])
    assert list(module.log_groups) == ["Cannot load module MAX"]

    # an entry fixed while the next lines are grouped stays removed
    original = checks.group_log_lines

    def slow(lines, groups, read=None):
        module.log_groups.pop("Cannot load module MAX", None)
        return original(lines, groups, read)

    mocker.patch.object(checks, "group_log_lines", slow)
    await module.add_log(["2026.12.05 10:00:02 1: Other problem\n"])
    assert list(module.log_groups) == ["Other problem"]
    await module.add_log([])
    assert list(module.log_groups) == ["Other problem"]
    # the history counts the lines too
    assert module.history["hours"]["2026-12-05T10"]["e"] == 2


def test_history():
    from fhempy.lib.doctor import history

    data = history.new()
    assert history.add_log(data, checks.parse_log(LOG)) == 5
    # the same lines read again after a restart are not counted twice
    assert history.add_log(data, checks.parse_log(LOG)) == 0
    hour = data["hours"]["2026-12-05T10"]
    assert (hour["e"], hour["w"]) == (1, 4)
    assert len(hour["m"]) == 3

    findings = checks.device_findings(infos(), "EN", NOW)
    history.add_open(data, findings, NOW)
    assert data["hours"]["2026-12-05T12"]["open"] == [1, 6]
    assert "battery:Fenster" in data["days"]["2026-12-05"]

    hours = history.series(data, "hour", NOW)
    assert len(hours) == history.HOURS_SHOWN and hours[-1]["key"] == "2026-12-05T12"
    ten = next(b for b in hours if b["key"] == "2026-12-05T10")
    assert (ten["e"], ten["w"], ten["open"]) == (1, 4, None)
    days = history.series(data, "day", NOW)
    assert days[-1] == {"key": "2026-12-05", "e": 1, "w": 4, "open": [1, 6]}
    assert history.trend(data, NOW) == {"week": 5, "before": 0}

    detail = history.detail(data, "hour", "2026-12-05T10", "DE")
    assert [(m["level"], m["count"]) for m in detail["messages"]] == [
        ("error", 1),
        ("warning", 2),
        ("warning", 2),
    ]
    assert "MAX" in detail["messages"][0]["help"]
    assert any(f["id"] == "battery:Fenster" for f in detail["open"])
    assert history.detail(data, "day", "2026-12-05")["e"] == 1

    history.prune(data, NOW + datetime.timedelta(days=31))
    assert data == {"last": data["last"], "hours": {}, "days": {}, "msgs": {}}
    assert history.clean("broken") == history.new()


@pytest.mark.asyncio
async def test_errors_in_notification_center(mocker):
    from fhempy.lib.core import notify

    mock_fhem.mock_module(mocker)
    module = doctor(logger)
    module.hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    mocker.patch.object(module, "save", mocker.AsyncMock())
    sent = []

    async def listener(command):
        sent.append(command.split(" ")[0])

    def err(n):
        return {"id": f"rule:d{n}", "level": "error", "title": f"Rule d{n} broken"}

    notify._pending.clear()
    notify.register(listener)
    try:
        errors = [err(n) for n in range(7)]
        await module.notify_errors(errors, "DE")
        item = notify.pending()["doc:errors"]
        assert item["title"] == "7 Fehler in FHEM" and item["level"] == "error"
        assert "Rule d4 broken" in item["message"]
        assert "Rule d5" not in item["message"] and "2 weitere" in item["message"]
        assert item["actions"][0]["url"] == "?detail=doc"
        revision = item["revision"]
        # same errors: nothing sent again
        await module.notify_errors(list(errors), "DE")
        assert sent == ["publish"]
        # a new error changes the revision (shown again after dismiss)
        await module.notify_errors([*errors, err(9)], "EN")
        item = notify.pending()["doc:errors"]
        assert item["title"] == "8 errors in FHEM" and item["revision"] != revision
        # a solved error doesn't bring a dismissed notification back, also
        # after a restart
        revision = item["revision"]
        module._notified = None
        await module.notify_errors(errors, "EN")
        item = notify.pending()["doc:errors"]
        assert item["title"] == "7 errors in FHEM" and item["revision"] == revision
        await module.notify_errors([], "EN")
        assert sent == ["publish", "publish", "publish", "withdraw"]
        assert module.notified is None
        assert notify.pending()["doc:errors"] is None
    finally:
        notify.unregister(listener)


def test_period():
    now = datetime.datetime(2026, 12, 5)
    assert checks.period("DE", datetime.datetime(2026, 9, 1), now) == "3 Monaten"
    assert checks.period("EN", datetime.datetime(2026, 9, 6), now) == "2 months"
    assert checks.period("DE", datetime.datetime(2026, 11, 1), now) == "einem Monat"
    assert checks.period("EN", datetime.datetime(2024, 1, 1), now) == "2 years"


def test_unreachable_for_months_can_be_deleted():
    items = {
        # availability is refreshed by the bridge, nothing else came
        "Gone": dev(
            "Gone",
            readings={"availability": "offline"},
            last="2026-12-05 11:00:00",
            last_other="2026-07-10 08:00:00",
        ),
        "Short": dev(
            "Short",
            readings={"availability": "offline"},
            last_other="2026-11-20 08:00:00",
        ),
        "Old": dev(
            "Old", readings={"state": "unreachable"}, last="2026-06-01 10:00:00"
        ),
    }
    found = {f["id"]: f for f in checks.device_findings(items, "DE", NOW)}
    assert set(found) == {"unused:Gone", "offline:Short", "unused:Old"}
    gone = found["unused:Gone"]
    assert gone["title"] == "Gone seit 4 Monaten nicht erreichbar"
    assert "2026-07-10" in gone["help"] and {"delete": "Gone"} in gone["fixes"]
    assert found["unused:Old"]["title"] == "Old seit 6 Monaten nicht erreichbar"


def test_history_of_one_message():
    data = history.new()
    lines = [
        "2026.12.05 10:00:01 1: Cannot load module MAX\n",
        "2026.12.05 10:30:01 1: Cannot load module MAX\n",
        "2026.12.05 11:00:01 2: Other problem\n",
    ]
    _, entries = checks.group_log_lines(lines, {})
    history.add_log(data, entries)
    message = checks.log_id("Cannot load module MAX")
    now = datetime.datetime(2026, 12, 5, 12, 0, 0)
    hours = {b["key"]: b for b in history.series(data, "hour", now, message)}
    assert hours["2026-12-05T10"]["k"] == 2 and hours["2026-12-05T11"]["k"] == 0
    assert "k" not in history.series(data, "day", now)[-1]
    assert history.series(data, "day", now, message)[-1]["k"] == 2


def test_log_times_and_read():
    lines = [f"2026.12.05 10:0{n}:00 1: Cannot load module MAX\n" for n in range(3)]
    groups, _ = checks.group_log_lines(lines, {})
    group = groups["Cannot load module MAX"]
    assert group["times"] == [
        "2026.12.05 10:00:00",
        "2026.12.05 10:01:00",
        "2026.12.05 10:02:00",
    ]
    read = {checks.log_id("Cannot load module MAX"): "2026.12.05 10:01:00"}
    groups, entries = checks.group_log_lines(lines, {}, read)
    assert groups["Cannot load module MAX"]["count"] == 1
    # the history still counts all of them
    assert len(entries) == 3
    many = [f"2026.12.05 10:{n:02d}:00 1: Cannot load module MAX\n" for n in range(30)]
    groups, _ = checks.group_log_lines(many, {})
    times = groups["Cannot load module MAX"]["times"]
    assert len(times) == checks.MAX_TIMES and times[-1] == "2026.12.05 10:29:00"


class EventFhem(FakeFhem):
    """FHEM with event counting (fhempy_setEventStats in 10_fhempy.pm)"""

    def __init__(self):
        super().__init__()
        self.devices["Sensor"] = dev("Sensor", alias="Sensor Bad")
        self.attrs = {}
        self.stats_calls = []

    async def send(self, hash, cmd):
        if "fhempy_setEventStats" in cmd:
            self.stats_calls.append(cmd)
            return "ok"
        if "fhempy_eventStats" in cmd:
            return json.dumps(
                {
                    "seconds": 3600,
                    "devices": {
                        "Sensor": {
                            "rssi": [700, 690],
                            "temperature": [600, 590],
                            "humidity": [50, 10],
                        },
                        "Zigbee": {"linkquality": [100, 100]},
                    },
                }
            )
        if "fhempy_eventUsers" in cmd:
            assert_valid_perl(cmd)
            return json.dumps(
                {
                    "devices": {
                        "Sensor": {
                            "NAME": "Sensor",
                            "eocr": self.attrs.get(
                                "Sensor event-on-change-reading", ""
                            ),
                            "eour": self.attrs.get(
                                "Sensor event-on-update-reading", ""
                            ),
                            "readings": {
                                "rssi": "-60",
                                "temperature": "21",
                                "humidity": "50",
                            },
                            "users": ["di_heat", "WEB"],
                        },
                        "Zigbee": {
                            "NAME": "Zigbee",
                            "eocr": "",
                            "eour": "",
                            "readings": {"linkquality": "100"},
                            "users": [],
                        },
                    },
                    "users": {
                        "di_heat": {
                            "NAME": "di_heat",
                            "TYPE": "DOIF",
                            "NOTIFYDEV": "Sensor",
                            "DEF": "([Sensor:temperature] < 20) (set heat on)",
                            "REGEXP": {},
                        },
                        "WEB": {
                            "NAME": "WEB",
                            "TYPE": "FHEMWEB",
                            "NOTIFYDEV": "",
                            "DEF": "8083",
                            "REGEXP": {},
                        },
                    },
                }
            )
        if cmd.startswith("CommandAttr(") or cmd.startswith("CommandDeleteAttr("):
            assert_valid_perl(cmd)
            words = cmd.split("'", 2)[1].split(" ", 2)
            key = f"{words[0]} {words[1]}"
            if cmd.startswith("CommandAttr("):
                self.attrs[key] = words[2].replace("\\\\", "\\")
            else:
                self.attrs.pop(key, None)
            return ""
        return await super().send(hash, cmd)


@pytest.mark.asyncio
async def test_event_diet(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("doc", None)
    mock_fhem.attributes["doc"] = {}
    fake = EventFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    module = doctor(logger)
    hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    await module.Define(hash, ["doc", "fhempy", "doctor"], {})
    for _ in range(100):
        if fake.stats_calls and module.checked:
            break
        await asyncio.sleep(0.05)
    assert "fhempy_setEventStats('doc', 10800)" in fake.stats_calls[0]

    await module.evaluate_events(reset=True)
    top = json.loads(await module.get_events(hash, {}))
    assert [(r["device"], r["reading"], r["status"]) for r in top["top"][:3]] == [
        ("Sensor", "rssi", "safe"),
        ("Sensor", "temperature", "used"),
        ("Zigbee", "linkquality", "safe"),
    ]
    assert top["top"][1]["used_by"] == ["di_heat"]
    assert top["total"] == 1450
    found = {
        f["id"]: f for f in json.loads(await module.get_findings(hash, {}))["findings"]
    }
    assert found["events:Sensor"]["title"].startswith("Sensor Bad")
    assert "di_heat" in found["events:Sensor"]["detail"]

    # one click: only rssi, temperature is used by a rule
    assert await module.set_fix(hash, {"id": "events:all"}) == ""
    assert fake.attrs["Sensor event-on-change-reading"] == "rssi"
    assert fake.attrs["Sensor event-on-update-reading"] == "(?!(?:rssi)$).*"
    assert fake.attrs["Zigbee event-on-change-reading"] == "linkquality"
    found = {
        f["id"]: f for f in json.loads(await module.get_findings(hash, {}))["findings"]
    }
    assert "events:Sensor" not in found and "events_done" in found
    stored = json.loads((tmp_path / ".fhempy" / "doctor" / "doc.json").read_text())
    assert stored["event_applied"]["Sensor"]["readings"] == ["rssi"]
    top = json.loads(await module.get_events(hash, {}))
    assert top["top"][0]["status"] == "applied"

    assert await module.set_fix(hash, {"id": "events_undo:all"}) == ""
    assert fake.attrs == {}
    assert module.event_applied == {}
    await module.Undefine(hash)
    assert "fhempy_setEventStats('doc', 0)" in fake.stats_calls[-1]


def test_missing_references():
    items = {
        "lamp": dev("lamp"),
        "s_all": dev("s_all", "structure", DEF="light lamp gone_lamp room=Kitchen"),
        "scene": dev("scene", "LightScene", DEF="lamp old_lamp"),
        "proxy": dev("proxy", "readingsProxy", DEF="old_sensor:temperature"),
        "plot": dev("plot", "SVG", DEF="FileLog_old:temp:CURRENT"),
        "rg": dev(
            "rg",
            "readingsGroup",
            DEF="<Temperature> lamp:state,pct TYPE=CUL_HM:battery Temp.* gone:x",
        ),
        "plug": dev("plug", refs={"IODev": "old_gateway"}),
        "bridge": dev(
            "bridge",
            "fhempy",
            FHEMPYTYPE="matter_bridge",
            refs={"devices": "lamp,renamed_lamp,room=Living", "hidden_devices": ""},
        ),
        "ok_struct": dev("ok_struct", "structure", DEF="light lamp"),
    }
    names = set(items) | {"snippet_dev"}
    found = {
        f["device"]: f
        for f in checks.device_findings(items, "EN", now=NOW, names=names)
        if f["kind"] == "missing_ref"
    }
    assert set(found) == {"s_all", "scene", "proxy", "plot", "rg", "plug", "bridge"}
    assert found["s_all"]["title"] == "s_all refers to gone_lamp, which doesn't exist"
    assert found["s_all"]["detail"] == "DEF: gone_lamp"
    assert found["rg"]["detail"] == "DEF: gone"
    assert found["plug"]["detail"] == "attr IODev: old_gateway"
    assert found["bridge"]["detail"] == "attr devices: renamed_lamp"
    assert found["plug"]["level"] == "warning"
    assert found["plug"]["fixes"] == [{"open": "plug"}, {"delete": "plug"}]
    # a device which exists only as name (snippet) is no missing reference
    items["snippet_user"] = dev("snippet_user", refs={"IODev": "snippet_dev"})
    assert not [
        f
        for f in checks.device_findings(items, "EN", now=NOW, names=names)
        if f["device"] == "snippet_user"
    ]
    de = checks.missing_ref_finding("scene", items["scene"], names, "DE")
    assert de["title"] == "scene verweist auf old_lamp, das es nicht gibt"


def test_stale_forecast():
    items = {
        "weather": dev("weather", "Weather", last="2026-12-04 20:00:00"),
        "omw": dev(
            "omw", "fhempy", FHEMPYTYPE="openmeteo_weather", last="2026-12-05 06:00:00"
        ),
        "fresh": dev("fresh", "DWD_OpenData", last="2026-12-05 10:00:00"),
        "old": dev("old", "PROPLANTA", last="2026-11-20 10:00:00"),
        "sensor": dev("sensor", last="2026-12-04 20:00:00"),
    }
    found = checks.device_findings(items, "EN", now=NOW)
    stale = {f["device"]: f for f in found if f["kind"] == "stale"}
    assert set(stale) == {"weather"}
    assert stale["weather"]["title"] == "Forecast of weather is 16 hours old"
    # quiet for days: the device is dead, not only the forecast outdated
    assert "dead:old" in [f["id"] for f in found]
    found = checks.device_findings(items, "DE", now=NOW, stale_hours=4)
    stale = {f["device"]: f for f in found if f["kind"] == "stale"}
    assert set(stale) == {"weather", "omw"}
    assert stale["omw"]["title"] == "Vorhersage von omw ist 6 Stunden alt"
    assert not [
        f
        for f in checks.device_findings(items, "EN", now=NOW, stale_hours=0)
        if f["kind"] == "stale"
    ]


class FakeAssigner:
    def __init__(self, groups):
        # group -> modules
        self.groups = groups

    def assigned_group(self, module):
        return next((g for g, m in self.groups.items() if module in m), None)

    def families_in(self, group):
        return list(self.groups.get(group, []))

    def families(self):
        return self

    def members(self, key):
        return [key]


def test_unused_worker_envs(tmp_path):
    from fhempy.lib.doctor import envs

    for group, size in (("esphome", 2048), ("gree_climate", 1024), ("tuya", 10)):
        venv = tmp_path / group / "venv" / "lib"
        venv.mkdir(parents=True)
        (venv / "pkg.py").write_bytes(b"x" * size)
    (tmp_path / "esphome.sock").write_text("")
    assigner = FakeAssigner(
        {"esphome": ["esphome"], "gree_climate": ["gree_climate", "gree_ac"]}
    )
    found = envs.scan({"esphome", "tuya"}, tmp_path, assigner)
    assert [e["group"] for e in found] == ["gree_climate"]
    assert found[0]["modules"] == ["gree_ac", "gree_climate"]
    assert found[0]["size"] == 1024
    assert envs.scan({"gree_ac", "esphome", "tuya"}, tmp_path, assigner) == []
    assert envs.scan(set(), tmp_path / "missing", assigner) == []

    findings = checks.module_findings(found, {"esphome"}, "EN")
    assert findings[0]["id"] == "module:gree_climate"
    assert findings[0]["title"] == (
        "Python environment of gree_ac, gree_climate is no longer needed (1 MB)"
    )
    assert findings[0]["fixes"] == [
        {"fix": "remove_env:gree_climate", "label": "removeEnv"}
    ]
    # a device of the module was defined again
    assert checks.module_findings(found, {"gree_ac"}, "EN") == []
    assert checks.size_text(3 * 1024**3) == "3.0 GB"

    assert "invalid" in envs.remove("../x", tmp_path)
    assert "no environment" in envs.remove("nope", tmp_path)
    assert envs.remove("gree_climate", tmp_path) == ""
    assert not (tmp_path / "gree_climate" / "venv").exists()


@pytest.mark.asyncio
async def test_remove_env_fix(mocker, tmp_path, monkeypatch):
    from fhempy.lib.doctor import envs

    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("doc", None)
    mock_fhem.attributes["doc"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    unused = [{"group": "gree_climate", "modules": ["gree_climate"], "size": 5}]
    scan = mocker.patch.object(envs, "scan", return_value=unused)
    remove = mocker.patch.object(envs, "remove", return_value="")
    module = doctor(logger)
    hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    await module.Define(hash, ["doc", "fhempy", "doctor"], {})
    for _ in range(100):
        if mock_fhem.readings["doc"].get("state") not in (None, "starting"):
            break
        await asyncio.sleep(0.05)
    assert "module:gree_climate" in [f["id"] for f in module.findings]
    assert "in use" in await module.set_fix(hash, {"id": "remove_env:esphome"})
    remove.assert_not_called()
    assert await module.set_fix(hash, {"id": "remove_env:gree_climate"}) == ""
    remove.assert_called_once_with("gree_climate")
    scan.return_value = []
    await module.check()
    assert "module:gree_climate" not in [f["id"] for f in module.findings]
    last = [c for c in fake.commands if "structChangeHist" in c][-1]
    assert "refs => {map" in last and "names => [grep" in last
    assert_valid_perl(last)
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_old_log_errors_leave_the_notification(mocker):
    mock_fhem.mock_module(mocker)
    module = doctor(logger)
    module.hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    mocker.patch.object(module, "language", mocker.AsyncMock(return_value="EN"))
    notified = mocker.patch.object(module, "notify_errors", mocker.AsyncMock())
    now = datetime.datetime.now()
    old = (now - datetime.timedelta(hours=25)).strftime("%Y-%m-%d %H:%M:%S")
    new = (now - datetime.timedelta(hours=1)).strftime("%Y.%m.%d %H:%M:%S")
    await module.add_log([f"{old} 1: Old error\n", f"{new} 1: New error\n"])
    items = await module.publish()
    # the page still lists both
    assert len(items) == 2
    (errors, _), _ = notified.call_args
    assert ["New error" in f["title"] for f in errors] == [True]


@pytest.mark.asyncio
async def test_events_of_devices_with_errors(mocker):
    mock_fhem.mock_module(mocker)
    set_devices = mocker.patch.object(
        fhem, "setEventDevices", mocker.AsyncMock(return_value=True)
    )
    module = doctor(logger)
    module.hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    checked = mocker.patch.object(module, "schedule_check")
    module.findings = [
        {"level": "error", "device": "Cloud"},
        {"level": "warning", "device": "Sensor"},
        {"level": "error"},
    ]
    await module.watch_errors()
    assert set_devices.call_args.args[1] == ["Cloud", "doc", "global"]
    await module.handle_event("Cloud", "power", "5")
    checked.assert_not_called()
    await module.handle_event("Cloud", "connection", "online")
    checked.assert_called_once_with(["Cloud"])
    # solved: not needed any more
    module.findings = []
    await module.watch_errors()
    assert set_devices.call_args.args[1] == ["doc", "global"]
    assert "Cloud" not in fhem.event_listeners
