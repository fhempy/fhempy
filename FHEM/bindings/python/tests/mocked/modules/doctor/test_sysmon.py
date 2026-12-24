import asyncio
import json
import logging
import re

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.doctor import doctor as doctor_module
from fhempy.lib.doctor import sysmon
from fhempy.lib.doctor.doctor import doctor

from .test_doctor import FakeFhem, assert_valid_perl, dev

logger = logging.getLogger(__name__)


def sysmon_dev(name, mode="local", multipliers="1 1 1 10", attrs=None, **extra):
    return dev(
        name,
        "SYSMON",
        sysmon={
            "MODE": mode,
            "INTERVAL_BASE": "60",
            "INTERVAL_MULTIPLIERS": multipliers,
            "eth0": "RX: 10.00 MB, TX: 2.00 MB, Total: 12 MB",
            "wlan0": "not available",
            "attrs": attrs or {},
        },
        **extra,
    )


def test_candidates_only_local():
    infos = {
        "sysmon": sysmon_dev("sysmon", multipliers="2 2 2 20"),
        "fritz": sysmon_dev("fritz", mode="telnet"),
        "lamp": dev("lamp"),
    }
    found = sysmon.candidates(infos)
    assert [d["name"] for d in found] == ["sysmon"]
    assert found[0]["interval"] == 120
    assert found[0]["network"] == ["eth0"]


def test_findings_say_cpu_and_notes():
    infos = {
        "sysmon": sysmon_dev(
            "sysmon",
            attrs={"user-defined": "x:1:y:cat z", "filesystems": "/boot,fs_root:/"},
            alias="System",
            disable="1",
        )
    }
    found = {f["id"]: f for f in sysmon.findings(infos, {}, "DE")}
    finding = found["sysmon:sysmon"]
    assert finding["title"].startswith("System:") and "CPU" in finding["title"]
    assert "abgeschaltet" in finding["title"]
    assert "Kopie" in finding["help"]
    assert "user-defined" in finding["detail"]
    assert "/boot" in finding["detail"] and "eth0" in finding["detail"]
    assert finding["fixes"][0]["fix"] == "sysmon:sysmon"
    done = sysmon.findings({"sysmon": dev("sysmon", "fhempy")}, {"sysmon": {}}, "EN")
    assert [f["id"] for f in done] == ["sysmon_done"]


def test_attributes():
    device = {
        "interval": 300,
        "disabled": True,
        "network": ["eth0"],
        "attrs": {
            "room": "System",
            "userattr": "myattr",
            "nonblocking": "1",
            "user-fn": "x",
            "disable": "1",
            "stateFormat": "cpu_temp °C",
        },
    }
    assert sysmon.copied_attrs(device) == [
        ("userattr", "myattr"),
        ("room", "System"),
        ("stateFormat", "cpu_temp °C"),
    ]
    # SYSMON without attribute filesystems has the reading root for /
    assert sysmon.module_attrs(device) == [
        ("interval", "300"),
        ("filesystems", "root:/"),
        ("network-interfaces", "eth0"),
        ("disable", "1"),
    ]
    assert sysmon.dropped_attrs(device) == ["user-fn"]
    own = dict(
        device, attrs={"filesystems": "fs_boot:/boot", "network-interfaces": "lan:eth1"}
    )
    assert ("filesystems", "fs_boot:/boot") in sysmon.module_attrs(own)
    assert ("network-interfaces", "lan:eth1") in sysmon.module_attrs(own)


class SysmonFhem(FakeFhem):
    def __init__(self):
        super().__init__()
        self.devices = {"sysmon": sysmon_dev("sysmon", multipliers="5 5 5 50")}
        self.devices["sysmon"]["DEF"] = "5 5 5 50"
        self.attrs = {"sysmon": {"room": "System", "nonblocking": "1"}}
        self.module_ready = False

    async def send(self, hash, cmd):
        if (
            "qw(MODE INTERVAL_BASE INTERVAL_MULTIPLIERS)" in cmd
            and "attrs =>" in cmd
            and "structChangeHist" not in cmd
        ):
            assert_valid_perl(cmd)
            name = re.search(r"\$defs\{'([^']+)'\}", cmd).group(1)
            info = self.devices.get(name)
            if info is None:
                return "{}"
            data = {k: v for k, v in (info.get("sysmon") or {}).items() if k != "attrs"}
            data.update(
                TYPE=info["TYPE"], DEF=info.get("DEF", ""), attrs=self.attrs[name]
            )
            return json.dumps(data)
        if "CommandDelete(undef" in cmd and "CommandDefine(undef" in cmd:
            assert_valid_perl(cmd)
            name = re.search(r"my \$d = '([^']+)'", cmd).group(1)
            definition = re.search(r"CommandDefine\(undef, '([^']+)'\)", cmd).group(1)
            words = definition.split(" ")[1:]
            if words[0] == "fhempy":
                self.devices[name] = dev(name, "fhempy", FHEMPYTYPE=words[1])
            else:
                self.devices[name] = sysmon_dev(name)
            self.devices[name]["DEF"] = " ".join(
                words[1:] if words[0] == "fhempy" else words[1:]
            )
            self.attrs[name] = {}
            return ""
        if cmd.startswith("CommandAttr(") or cmd.startswith("CommandDeleteAttr("):
            assert_valid_perl(cmd)
            name, attr, value = (cmd.split("'", 2)[1].split(" ", 2) + [""])[:3]
            info = self.devices[name]
            module_attr = attr in (
                "interval",
                "filesystems",
                "network-interfaces",
                "disable",
            )
            if info["TYPE"] == "fhempy" and module_attr and not self.module_ready:
                return f"{attr} not a valid attribute"
            self.attrs[name][attr] = value
            return ""
        if "structChangeHist" in cmd:
            assert_valid_perl(cmd)
        return await super().send(hash, cmd)


@pytest.mark.asyncio
async def test_switch_and_undo(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("doc", None)
    mock_fhem.attributes["doc"] = {}
    fake = SysmonFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    mocker.patch.object(doctor_module, "PRESENCE_ATTR_WAIT", 5)
    module = doctor(logger)
    hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    await module.Define(hash, ["doc", "fhempy", "doctor"], {})
    for _ in range(100):
        if module.checked:
            break
        await asyncio.sleep(0.05)
    ids = [f["id"] for f in json.loads(await module.get_findings(hash, {}))["findings"]]
    assert "sysmon:sysmon" in ids

    assert await module.set_fix(hash, {"id": "sysmon:sysmon"}) == ""
    assert fake.devices["sysmon"]["FHEMPYTYPE"] == "system_monitor"
    assert fake.attrs["sysmon"] == {"room": "System"}
    fake.module_ready = True
    for _ in range(100):
        if "interval" in fake.attrs["sysmon"]:
            break
        await asyncio.sleep(0.05)
    assert fake.attrs["sysmon"] == {
        "room": "System",
        "interval": "300",
        "filesystems": "root:/",
        "network-interfaces": "eth0",
    }
    found = {
        f["id"]: f for f in json.loads(await module.get_findings(hash, {}))["findings"]
    }
    assert "sysmon:sysmon" not in found and "sysmon_done" in found
    stored = json.loads((tmp_path / ".fhempy" / "doctor" / "doc.json").read_text())
    assert stored["sysmon_applied"]["sysmon"]["def"] == "5 5 5 50"

    assert await module.set_fix(hash, {"id": "sysmon_undo:all"}) == ""
    assert fake.devices["sysmon"]["TYPE"] == "SYSMON"
    assert fake.attrs["sysmon"] == {"room": "System", "nonblocking": "1"}
    assert module.sysmon_applied == {}
    await module.Undefine(hash)
