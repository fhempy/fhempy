import base64
import json
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.device_replace import perl, plan
from fhempy.lib.device_replace.device_replace import device_replace

logger = logging.getLogger(__name__)


def test_readings_with_other_names_are_matched():
    new = {"ENERGY_Power": "12", "ENERGY_Total": "0.5", "ENERGY_Voltage": "230"}
    assert plan.match_reading("power", "50", new) == ("ENERGY_Power", True)
    assert plan.match_reading("energy", "1234", new) == ("ENERGY_Total", True)
    assert plan.match_reading("voltage", "231", new) == ("ENERGY_Voltage", True)
    assert plan.match_reading("temperature", "21", {"temp": "20.5"}) == ("temp", True)
    assert plan.match_reading("Humidity", "40", {"humidity": "41"}) == (
        "humidity",
        True,
    )
    # a word is no temperature
    assert plan.match_reading("temperature", "21", {"temp": "high"}) == ("", False)
    assert plan.match_reading("power", "1", {"brightness": "100"}) == ("", False)
    # two equally good ones: the user decides
    target, sure = plan.match_reading("battery", "90", {"batt": "1", "bat": "2"})
    assert target in ("batt", "bat") and not sure


def test_uses_finds_names_patterns_and_readings():
    devices = {
        "n1": {"TYPE": "notify", "DEF": "Plug:power:.* set Lamp on", "attrs": {}},
        "n2": {"TYPE": "notify", "DEF": "Plu.*:on {}", "attrs": {}},
        "n3": {"TYPE": "notify", "DEF": "Plugger:on {}", "attrs": {}},
        "d1": {
            "TYPE": "DOIF",
            "DEF": '([Plug:energy] > 1 and ReadingsVal("Plug","voltage",0)) '
            "(set Plug pct 20)",
            "attrs": {},
        },
        "rg": {"TYPE": "readingsGroup", "DEF": "x", "attrs": {"mapping": "Plug"}},
        "all": {"TYPE": "FileLog", "DEF": "./log/all.log .*", "attrs": {}},
        "FileLog_Plug": {"TYPE": "FileLog", "DEF": "./log/p.log Plug:.*"},
        "SVG_Plug": {"TYPE": "SVG", "DEF": "FileLog_Plug:SVG_Plug:CURRENT"},
    }
    found = dict(plan.uses("Plug", devices))
    assert found == {
        "n1": "name",
        "n2": "pattern",
        "d1": "name",
        "rg": "name",
        "FileLog_Plug": "name",
        "SVG_Plug": "log",
    }
    texts = [d["DEF"] for d in devices.values()]
    assert plan.used_readings("Plug", texts) >= {"power", "energy", "voltage"}
    assert plan.used_commands("Plug", texts) == {"pct"}
    assert plan.kind_of_use("FileLog") == "history"


def test_attributes_and_bridges():
    old = {
        "NAME": "Plug",
        "TYPE": "HUEDevice",
        "attrs": {
            "alias": "Coffee",
            "room": "Kitchen,Hue",
            "webCmd": "on:off:pct",
            "stateFormat": "power W",
            "userattr": "myAttr",
            "myAttr": "x",
            "IODev": "bridge",
            "userReadings": "kWh {ReadingsNum($name,'energy',0)/1000}",
        },
    }
    new = {
        "NAME": "MQTT2_zigbee_0x12",
        "TYPE": "MQTT2_DEVICE",
        "attrs": {"room": "MQTT2_DEVICE", "IODev": "m2s"},
        "sets": "ON OFF dim:slider,0,1,100",
    }
    attrs = plan.attr_changes(
        old, new, {"power": "ENERGY_Power"}, "/ON:on/OFF:off/", {"pct": "dim"}
    )
    assert attrs["alias"] == "Coffee"
    assert attrs["room"] == "Kitchen,Hue,MQTT2_DEVICE"
    assert attrs["webCmd"] == "on:off:dim"
    assert attrs["stateFormat"] == "power W"
    assert attrs["eventMap"] == "/ON:on/OFF:off/"
    assert attrs["myAttr"] == "x" and "myAttr" in attrs["userattr"]
    assert "IODev" not in attrs
    lines = plan.split_user_readings(attrs["userReadings"])
    assert lines[0] == 'power:ENERGY_Power:.* {ReadingsVal($name,"ENERGY_Power","")}'
    assert lines[1].startswith("kWh ")
    assert plan.user_reading_names(attrs["userReadings"]) == ["power", "kWh"]


def test_state_map_and_command_rewrite():
    assert plan.state_map("on", "ON", {"ON", "OFF"}) == "/ON:on/OFF:off/"
    assert plan.state_map("on", "on", {"on", "off"}) == ""
    assert plan.state_map("21.5", "22", set()) == ""
    assert plan.match_command("pct", ["ON", "dim"]) == "dim"
    assert plan.match_command("on", ["ON", "OFF"]) == "ON"
    text = "(set Plug pct 20) (set Plug,Lamp pct 30) (set Plugger pct 1)"
    assert plan.rewrite_commands("Plug", text, {"pct": "dim"}) == (
        "(set Plug dim 20) (set Plug,Lamp dim 30) (set Plugger pct 1)"
    )
    devices = {
        "d1": {"TYPE": "DOIF", "DEF": text},
        "fl": {"TYPE": "FileLog", "DEF": "set Plug pct"},
    }
    assert list(plan.rule_changes("Plug", devices, {"pct": "dim"})) == ["d1"]


def test_the_newly_paired_device_is_suggested_first():
    old = {"NR": 10, "TYPE": "HUEDevice", "readings": {"power": "1", "state": "on"}}
    paired = {
        "NR": 50,
        "TYPE": "MQTT2_DEVICE",
        "attrs": {"room": "MQTT2_DEVICE"},
        "readings": {"ENERGY_Power": "3", "state": "ON"},
        "age": 30,
    }
    lamp = {"NR": 40, "TYPE": "HUEDevice", "attrs": {"room": "Bad"}, "readings": {}}
    sensor = {"NR": 5, "TYPE": "dummy", "attrs": {"room": "Kitchen"}, "readings": {}}
    scores = [plan.candidate_score(old, d, 50) for d in (paired, lamp, sensor)]
    assert scores[0] > scores[1] > scores[2]
    assert not plan.is_device({"TYPE": "notify", "readings": {"state": "active"}})
    assert not plan.is_device(
        {"TYPE": "fhempy", "FHEMPYTYPE": "doctor", "readings": {"state": "ok"}}
    )


def test_perl_code_quotes_values():
    record = {
        "old": {
            "NAME": "Plug",
            "TYPE": "dummy",
            "DEF": "",
            "attrs": {"alias": "it's"},
            "readings": {"power": ["5", "2026-01-01 10:00:00"]},
        },
        "new": {"NAME": "N", "TYPE": "dummy", "attrs": {}, "readings": []},
        "attrs": {"alias": "it's"},
        "bridged": {"power": "ENERGY_Power"},
        "rules": {"d1": ["(set Plug pct 1)", "(set Plug dim 1)"]},
        "followers": ["s2"],
    }
    code = perl.undo(record)
    assert "'Plug alias it\\'s'" in code
    assert "CommandDeleteReading(undef, 'Plug power')" in code
    assert "'s2' => 1" in code
    code = perl.replace("Plug", "N", {"alias": "it's"}, {"power": "5"}, {})
    assert "CommandRename(undef, 'N Plug')" in code
    assert code.index("CommandDelete(undef, 'Plug')") < code.index("CommandRename")


class FakeFhem:
    """answers the Perl code of the module like FHEM would"""

    def __init__(self):
        self.devices = {
            "Plug": {
                "NAME": "Plug",
                "TYPE": "HUEDevice",
                "NR": 10,
                "DEF": "5",
                "attrs": {"alias": "Coffee", "room": "Kitchen"},
                "readings": {
                    "power": {"v": "40", "t": "2026-12-20 10:00:00"},
                    "state": {"v": "on", "t": "2026-12-20 10:00:00"},
                },
                "sets": "on off pct:slider,0,1,100",
                "age": 400000,
            },
            "MQTT2_zigbee_0x12": {
                "NAME": "MQTT2_zigbee_0x12",
                "TYPE": "MQTT2_DEVICE",
                "NR": 80,
                "DEF": "zigbee_0x12",
                "attrs": {"room": "MQTT2_DEVICE"},
                "readings": {
                    "ENERGY_Power": {"v": "12", "t": "2026-12-25 10:00:00"},
                    "state": {"v": "ON", "t": "2026-12-25 10:00:00"},
                },
                "sets": "ON OFF dim:slider,0,1,100",
                "age": 20,
            },
            "d1": {
                "NAME": "d1",
                "TYPE": "DOIF",
                "NR": 20,
                "DEF": "([Plug:power] > 100) (set Plug pct 20)",
                "attrs": {},
                "readings": {"state": {"v": "cmd_1", "t": ""}},
                "age": 10,
            },
        }
        self.cmds = []

    async def send(self, hash, cmd, fields=None):
        self.cmds.append(cmd)
        if cmd.startswith("AttrVal('global', 'language'"):
            return "DE"
        if "getAllSets" in cmd:
            return json.dumps(
                {n: d for n, d in self.devices.items() if f"'{n}'" in cmd}
            )
        if "time_str2num" in cmd:
            return json.dumps(
                {
                    n: dict(d, readings={k: v["v"] for k, v in d["readings"].items()})
                    for n, d in self.devices.items()
                }
            )
        if "CommandRename(undef, 'MQTT2_zigbee_0x12 Plug')" in cmd:
            self.old = self.devices.pop("Plug")
            self.devices["Plug"] = self.devices.pop("MQTT2_zigbee_0x12")
            self.devices["d1"]["DEF"] = "([Plug:power] > 100) (set Plug dim 20)"
            return json.dumps(
                {"errors": [], "stage": "done", "followers": [], "rules": ["d1"]}
            )
        if "CommandRename(undef, 'Plug MQTT2_zigbee_0x12')" in cmd:
            self.devices["MQTT2_zigbee_0x12"] = self.devices.pop("Plug")
            self.devices["Plug"] = self.old
            return json.dumps({"errors": [], "stage": "done"})
        return ""


def b64(data):
    raw = json.dumps(data).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


@pytest.mark.asyncio
async def test_replace_and_undo(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("ersetzen", None)
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    hash = {"NAME": "ersetzen", "FHEMPYTYPE": "device_replace"}
    module = device_replace(logger)
    await module.Define(hash, ["ersetzen", "fhempy", "device_replace"], {})
    assert mock_fhem.readings["ersetzen"]["state"] == "ready"
    assert "fhempyReplace" in module.get_page(hash, {})

    devices = json.loads(await module.get_devices(hash, {}))
    assert devices["lang"] == "DE"
    # the silent one first, no DOIF
    assert [d["name"] for d in devices["devices"]] == ["Plug", "MQTT2_zigbee_0x12"]
    assert devices["devices"][0]["offline"]

    cands = json.loads(await module.get_candidates(hash, {"old": "Plug"}))
    assert cands["candidates"][0]["name"] == "MQTT2_zigbee_0x12"

    view = json.loads(
        await module.get_preview(hash, {"old": "Plug", "new": "MQTT2_zigbee_0x12"})
    )
    assert view["readings"][0]["old"] == "power"
    assert view["readings"][0]["new"] == "ENERGY_Power"
    assert view["readings"][0]["used"]
    assert view["commands"] == [{"old": "pct", "new": "dim"}]
    assert view["event_map"] == "/ON:on/OFF:off/"
    assert view["uses"][0]["name"] == "d1"
    assert "error" in json.loads(
        await module.get_preview(hash, {"old": "Plug", "new": "d1"})
    )

    answer = json.loads(
        await module.set_apply(
            hash,
            {
                "data": b64(
                    {
                        "old": "Plug",
                        "new": "MQTT2_zigbee_0x12",
                        "readings": {"power": "ENERGY_Power"},
                        "rid": "r1",
                    }
                )
            },
        )
    )
    assert answer["done"] and answer["history"][0]["old"] == "Plug"
    assert json.loads(await module.get_reply(hash, {"rid": "r1"}))["done"]
    code = [c for c in fake.cmds if "CommandRename" in c][-1]
    assert "power:ENERGY_Power:.*" in code
    assert "Plug eventMap /ON:on/OFF:off/" in code
    assert "Plug alias Coffee" in code
    assert "'d1 ([Plug:power] > 100) (set Plug dim 20)'" in code
    assert mock_fhem.readings["ersetzen"]["state"] == "MQTT2_zigbee_0x12 replaced Plug"
    saved = json.loads(
        (tmp_path / ".fhempy" / "device_replace" / "ersetzen.json").read_text()
    )
    assert saved["history"][0]["rules"]["d1"][1].endswith("(set Plug dim 20)")

    assert await module.set_undo(hash, {"id": ""}) == ""
    code = fake.cmds[-1] if "CommandDefine" in fake.cmds[-1] else fake.cmds[-2]
    assert "CommandDefine(undef, 'Plug HUEDevice 5')" in code
    assert "Plug 2026-12-20 10:00:00 power 40" in code
    assert module.history == []
    assert mock_fhem.readings["ersetzen"]["state"] == "ready"
    assert await module.set_undo(hash, {"id": ""}) == "Nothing to undo"


def test_undo_goes_on_when_a_rule_was_changed_meanwhile():
    code = perl.undo(
        {
            "old": {"NAME": "Plug", "TYPE": "dummy", "attrs": {}, "readings": {}},
            "new": {"NAME": "N", "TYPE": "dummy", "attrs": {}, "readings": []},
            "rules": {"d1": ["a", "b"]},
        }
    )
    # a warning about a rule must not keep the old device from coming back
    assert "if (!$r) { $r = CommandDefine(undef, 'Plug dummy')" in code
    assert "!@e" not in code


def test_rules_which_read_the_state_directly_are_named():
    devices = {
        "ok": {"TYPE": "DOIF", "DEF": '([Plug] eq "on") (set Lamp on)'},
        "a": {"TYPE": "DOIF", "DEF": '([Plug:state] eq "on") (set Lamp on)'},
        "b": {"TYPE": "at", "DEF": '+1 {ReadingsVal("Plug","state","") eq "on"}'},
    }
    assert plan.state_conditions("Plug", devices) == ["a", "b"]


def test_a_later_replacement_is_undone_first():
    module = device_replace(logger)

    def record(id_, old, new):
        return {"id": id_, "time": "", "old": {"NAME": old}, "new": {"NAME": new}}

    module.history = [
        record("1", "Plug", "New1"),
        record("2", "Lamp", "New2"),
        record("3", "Plug", "New3"),
    ]
    assert [(h["id"], h["undo"]) for h in module.history_view()] == [
        ("3", True),
        ("2", True),
        ("1", False),
    ]


@pytest.mark.asyncio
async def test_names_which_are_no_plain_names_never_reach_perl(
    mocker, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    fake = FakeFhem()
    evil = 'x","");system("id");("'
    fake.devices["MQTT2_zigbee_0x12"]["readings"][evil] = {"v": "1", "t": ""}
    fake.devices["MQTT2_zigbee_0x12"]["sets"] += " a;b"
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    module = device_replace(logger)
    module.hash = {"NAME": "ersetzen", "FHEMPYTYPE": "device_replace"}
    record, _, saved = await module.replace(
        "Plug", "MQTT2_zigbee_0x12", {"power": evil}, {"pct": "a;b"}
    )
    assert not saved
    assert record["bridged"] == {} and record["rules"] == {}
    assert not any("system(" in c for c in fake.cmds)
