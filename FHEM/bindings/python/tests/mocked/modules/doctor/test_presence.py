import asyncio
import json
import logging
import re

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.doctor import doctor as doctor_module
from fhempy.lib.doctor import presence
from fhempy.lib.doctor.doctor import doctor

from .test_doctor import FakeFhem, assert_valid_perl, dev

logger = logging.getLogger(__name__)


def presence_dev(name, mode, address, normal="15", present="", **extra):
    return dev(
        name,
        "PRESENCE",
        presence={
            "MODE": mode,
            "ADDRESS": address,
            "INTERVAL_NORMAL": normal,
            "INTERVAL_PRESENT": present or normal,
        },
        **extra,
    )


def test_candidates():
    infos = {
        "phone": presence_dev("phone", "lan-ping", "192.168.1.20"),
        "watch": presence_dev(
            "watch", "local-bluetooth", "AA:BB:CC:DD:EE:FF", "30", "90"
        ),
        "box": presence_dev("box", "fritzbox", "phone2"),
        "ev": presence_dev("ev", "event", ""),
        "lamp": dev("lamp"),
    }
    found = presence.candidates(infos)
    assert [(d["name"], d["module"]) for d in found] == [
        ("phone", "arp_presence"),
        ("watch", "bt_presence"),
    ]
    assert found[1]["normal"] == 30 and found[1]["present"] == 90


def test_findings_say_cpu_and_offer_one_click():
    infos = {
        "phone": presence_dev("phone", "lan-ping", "handy.fritz.box", alias="Handy"),
        "watch": presence_dev(
            "watch", "local-bluetooth", "AA:BB:CC:DD:EE:FF", disable="1"
        ),
    }
    found = {f["id"]: f for f in presence.findings(infos, {}, "DE")}
    summary = found["presence"]
    assert "CPU" in summary["title"] and "CPU" in summary["help"]
    assert summary["fixes"][0]["fix"] == "presence:all"
    phone = found["presence:phone"]
    assert phone["title"].startswith("Handy:") and "arp_presence" in phone["title"]
    assert "handy.fritz.box" in phone["detail"]
    assert "abgeschaltet" in found["presence:watch"]["title"]
    done = presence.findings({"phone": dev("phone", "fhempy")}, {"phone": {}}, "EN")
    assert [f["id"] for f in done] == ["presence_done"]


def test_attributes():
    device = {
        "module": "bt_presence",
        "normal": 15,
        "present": 60,
        "attrs": {
            "room": "Flur",
            "userattr": "myattr",
            "absenceThreshold": "3",
            "pingCount": "2",
            "disable": "1",
            "powerCmd": "set x on",
        },
    }
    assert presence.copied_attrs(device) == [("userattr", "myattr"), ("room", "Flur")]
    assert presence.module_attrs(device) == [
        ("absentInterval", "15"),
        ("presentInterval", "60"),
        ("absentThreshold", "3"),
    ]
    assert presence.dropped_attrs(device) == ["powerCmd"]
    arp = dict(device, module="arp_presence")
    assert presence.module_attrs(arp) == [("interval", "15")]
    assert presence.dropped_attrs(arp) == ["absenceThreshold", "powerCmd"]


def test_route_is_local():
    assert presence.route_is_local(
        "192.168.1.20 dev eth0 src 192.168.1.2 uid 1000 \n    cache"
    )
    assert not presence.route_is_local(
        "8.8.8.8 via 192.168.1.1 dev eth0 src 192.168.1.2 uid 1000"
    )
    assert not presence.route_is_local("local 192.168.1.2 dev lo table local")
    assert not presence.route_is_local("RTNETLINK answers: Network is unreachable")
    assert not presence.route_is_local("")


class PresenceFhem(FakeFhem):
    def __init__(self):
        super().__init__()
        self.devices = {
            "phone": presence_dev("phone", "lan-ping", "192.168.1.20", "20", "60"),
            "watch": presence_dev(
                "watch", "local-bluetooth", "AA:BB:CC:DD:EE:FF", disable="1"
            ),
            "far": presence_dev("far", "lan-ping", "10.9.9.9"),
        }
        self.attrs = {
            "phone": {"room": "Flur", "alias": "Handy", "pingCount": "3"},
            "watch": {"disable": "1", "absenceThreshold": "2"},
            "far": {},
        }
        self.devices["phone"]["DEF"] = "lan-ping 192.168.1.20 20 60"
        # fhempy defines the device a moment later: attributes of the module
        # are refused until then
        self.module_ready = False

    def define(self, name, definition):
        words = definition.split()
        if words[0] == "fhempy":
            self.devices[name] = dev(name, "fhempy", FHEMPYTYPE=words[1])
            self.devices[name]["DEF"] = " ".join(words[1:])
        else:
            mode, address = words[1], words[2]
            self.devices[name] = presence_dev(name, mode, address)
            self.devices[name]["DEF"] = " ".join(words[1:])
        self.attrs[name] = {}

    async def send(self, hash, cmd):
        if (
            "qw(MODE ADDRESS INTERVAL_NORMAL INTERVAL_PRESENT)" in cmd
            and "attrs =>" in cmd
            and "structChangeHist" not in cmd
        ):
            assert_valid_perl(cmd)
            self.commands.append(cmd)
            name = re.search(r"\$defs\{'([^']+)'\}", cmd).group(1)
            info = self.devices.get(name)
            if info is None:
                return "{}"
            data = dict(info.get("presence") or {})
            data.update(
                TYPE=info["TYPE"],
                DEF=info.get("DEF", f"{data.get('MODE')} {data.get('ADDRESS')}"),
                attrs=self.attrs.get(name, {}),
            )
            return json.dumps(data)
        if "CommandDelete(undef" in cmd and "CommandDefine(undef" in cmd:
            assert_valid_perl(cmd)
            self.commands.append(cmd)
            name = re.search(r"my \$d = '([^']+)'", cmd).group(1)
            definition = re.search(r"CommandDefine\(undef, '([^']+)'\)", cmd).group(1)
            self.devices.pop(name)
            self.define(name, definition.split(" ", 1)[1])
            return ""
        if cmd.startswith("CommandAttr(") or cmd.startswith("CommandDeleteAttr("):
            assert_valid_perl(cmd)
            self.commands.append(cmd)
            name, attr, value = (cmd.split("'", 2)[1].split(" ", 2) + [""])[:3]
            info = self.devices[name]
            module_attr = attr in (
                "interval",
                "absentInterval",
                "presentInterval",
                "absentThreshold",
                "disable",
            )
            if info["TYPE"] == "fhempy" and module_attr and not self.module_ready:
                return f"{attr} not a valid attribute"
            if attr == "disable":
                info["disable"] = value
            self.attrs[name][attr] = value
            return ""
        if "structChangeHist" in cmd:
            assert_valid_perl(cmd)
        return await super().send(hash, cmd)


@pytest.mark.asyncio
async def test_switch_all_and_undo(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("doc", None)
    mock_fhem.attributes["doc"] = {}
    fake = PresenceFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))

    async def route(self, device, lang):
        if device["address"].startswith("10."):
            return None, presence.text(lang, "not_local", ip=device["address"])
        return device["address"], None

    mocker.patch.object(doctor, "presence_target", route)
    mocker.patch.object(doctor_module, "PRESENCE_ATTR_WAIT", 5)
    module = doctor(logger)
    hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    await module.Define(hash, ["doc", "fhempy", "doctor"], {})
    for _ in range(100):
        if module.checked:
            break
        await asyncio.sleep(0.05)
    ids = [f["id"] for f in json.loads(await module.get_findings(hash, {}))["findings"]]
    assert "presence" in ids and "presence:phone" in ids

    assert await module.set_fix(hash, {"id": "presence:all"}) == ""
    # same names, new type, attributes taken over at once
    assert fake.devices["phone"]["FHEMPYTYPE"] == "arp_presence"
    assert fake.devices["phone"]["DEF"] == "arp_presence 192.168.1.20"
    assert fake.devices["watch"]["DEF"] == "bt_presence AA:BB:CC:DD:EE:FF"
    assert fake.attrs["phone"] == {"room": "Flur", "alias": "Handy"}
    assert fake.devices["far"]["TYPE"] == "PRESENCE"
    assert any("10.9.9.9" in e for e in module.presence_errors)
    # the module's own attributes once fhempy defined the device
    fake.module_ready = True
    for _ in range(100):
        if "interval" in fake.attrs["phone"] and "disable" in fake.attrs["watch"]:
            break
        await asyncio.sleep(0.05)
    assert fake.attrs["phone"]["interval"] == "20"
    assert fake.attrs["watch"] == {
        "absentInterval": "15",
        "presentInterval": "15",
        "absentThreshold": "2",
        "disable": "1",
    }
    found = {
        f["id"]: f for f in json.loads(await module.get_findings(hash, {}))["findings"]
    }
    assert "presence:phone" not in found and "presence_done" in found
    stored = json.loads((tmp_path / ".fhempy" / "doctor" / "doc.json").read_text())
    assert stored["presence_applied"]["phone"]["def"] == "lan-ping 192.168.1.20 20 60"

    assert await module.set_fix(hash, {"id": "presence_undo:all"}) == ""
    assert fake.devices["phone"]["TYPE"] == "PRESENCE"
    assert fake.devices["phone"]["DEF"] == "lan-ping 192.168.1.20 20 60"
    assert fake.attrs["phone"] == {"room": "Flur", "alias": "Handy", "pingCount": "3"}
    assert fake.attrs["watch"] == {"disable": "1", "absenceThreshold": "2"}
    assert module.presence_applied == {}
    await module.Undefine(hash)
