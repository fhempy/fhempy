import asyncio
import json
import logging
import shutil
import subprocess

import pytest
import pytest_asyncio
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.doctor import zigbee
from fhempy.lib.doctor.doctor import doctor

from .test_doctor import FakeFhem, assert_valid_perl, dev

logger = logging.getLogger(__name__)
BRIDGE = "zigbee2mqtt@127.0.0.1:1883"
SETTINGS = {
    "availability": "off",
    "homeassistant": "on",
    "log_level": "info",
    "mqtt_log": "info",
    "last_seen": "epoch",
    "elapsed": "off",
}


def info(**changes):
    return {
        "device": "disc",
        "base": "zigbee2mqtt",
        "adapter": "zStack3x0",
        "channel": 15,
        "settings": {**SETTINGS, **changes},
    }


def test_suggestions():
    assert zigbee.suggestions(info(), {}) == {
        "availability": "on",
        "mqtt_log": "warning",
        "last_seen": "disable",
    }
    # used in FHEM, or not known whether it is
    assert "last_seen" not in zigbee.suggestions(info(), {"last_seen": 1})
    assert "last_seen" not in zigbee.suggestions(info(), None)
    assert zigbee.suggestions(info(log_level="debug", elapsed="on"), {}) == {
        "availability": "on",
        "log_level": "info",
        "mqtt_log": "warning",
        "last_seen": "disable",
        "elapsed": "off",
    }
    good = info(availability="on", mqtt_log="warning", last_seen="disable")
    assert zigbee.suggestions(good, {}) == {}
    assert zigbee.findings({BRIDGE: good}, {}, {}, "DE") == []


@pytest.mark.parametrize("lang", ["DE", "EN"])
def test_findings(lang):
    weak = dict(
        info(homeassistant="off", log_level="debug", elapsed="on"),
        adapter="zStack12",
        channel=11,
    )
    found = {f["id"]: f for f in zigbee.findings({BRIDGE: weak}, {}, {}, lang)}
    assert len(found) == 8
    assert found[f"zigbee:{BRIDGE}"]["fixes"] == [
        {"fix": f"zigbee:{BRIDGE}/all", "label": "zigbeeAll"}
    ]
    availability = found[f"zigbee:{BRIDGE}/availability"]
    assert "CC2531" in availability["detail"]
    assert "set disc recreateAll" in availability["help"]
    # changing the channel can mean pairing again: only a hint
    assert found[f"zigbee_channel:{BRIDGE}"]["fixes"] == []


def test_hidden_settings_and_running_change():
    hidden = {zigbee.setting_id(BRIDGE, "availability")}
    ids = [
        f["id"] for f in zigbee.findings({BRIDGE: info()}, {}, {}, "EN", hidden=hidden)
    ]
    assert f"zigbee:{BRIDGE}" in ids
    hidden.add(zigbee.setting_id(BRIDGE, "mqtt_log"))
    ids = [
        f["id"] for f in zigbee.findings({BRIDGE: info()}, {}, {}, "EN", hidden=hidden)
    ]
    assert f"zigbee:{BRIDGE}" not in ids
    running = zigbee.findings({BRIDGE: info()}, {}, {}, "EN", running=[BRIDGE])
    assert all(f["fixes"] == [] and "Changing" in f["detail"] for f in running)


def test_default_key():
    keys = ", ".join(str(k) for k in zigbee.DEFAULT_KEY)
    block = "\n".join(f"    - {k}" for k in zigbee.DEFAULT_KEY)
    mqtt = "mqtt:\n  server: x\nadvanced:\n"
    assert zigbee.has_default_key(mqtt)
    assert zigbee.has_default_key(mqtt + f"  network_key: [{keys}] # old\n")
    assert zigbee.has_default_key(mqtt + f"  network_key:\n{block}\n  channel: 11\n")
    assert zigbee.has_default_key(mqtt + "  # network_key: GENERATE\n")
    own = block.replace("- 13", "- 14")
    assert not zigbee.has_default_key(mqtt + f"  network_key:\n{own}\n")
    assert not zigbee.has_default_key(mqtt + "  network_key: GENERATE\n")
    assert not zigbee.has_default_key(
        mqtt + "  network_key: '!secret.yaml network_key'\n"
    )
    assert not zigbee.has_default_key("")


def test_usage_command():
    perl = shutil.which("perl")
    if perl is None:
        pytest.skip("no perl")

    def used(definition, attrs):
        setup = (
            "use JSON::PP; sub to_json { JSON::PP->new->encode($_[0]) }"
            f" our %defs = (a => {{DEF => {fhem.perlString(definition)}}});"
            " our %attr = (a => {"
            + ",".join(
                f"{fhem.perlString(k)} => {fhem.perlString(v)}"
                for k, v in attrs.items()
            )
            + "}); sub x { "
        )
        code = setup + zigbee.usage_command() + " } print x();"
        result = subprocess.run([perl, "-e", code], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    assert used("0x01", {"readingList": "x:last_seen", "room": "Bad"}) == {}
    assert used("([lamp:last_seen]) (set x on)", {}) == {"last_seen": 1}
    assert used("", {"stateFormat": "seen last_seen"}) == {"last_seen": 1}
    assert used("my $elapsed = 1", {}) == {"elapsed": 1}
    assert used("last_seen_by elapsedTime", {}) == {}


class ZigbeeFhem(FakeFhem):
    """FHEM with an autodiscovery device, changes arrive as event"""

    def __init__(self):
        super().__init__()
        self.devices["disc"] = dev("disc", "fhempy", FHEMPYTYPE="autodiscovery")
        self.info = info()
        self.module = None
        self.error = ""
        self.changes = []

    async def send(self, hash, cmd):
        if "structChangeHist" in cmd:
            assert_valid_perl(cmd)
            data = json.loads(await super().send(hash, cmd))
            data["zigbee"] = {"disc": json.dumps({BRIDGE: self.info})}
            return json.dumps(data)
        if "elapsed" in cmd:
            return "{}"
        if "CommandSet(" in cmd:
            assert_valid_perl(cmd)
            name, command, bridge, settings = cmd.split("'")[1].split(" ")
            assert (name, command, bridge) == ("disc", "zigbeeSettings", BRIDGE)
            wanted = dict(s.split(":") for s in settings.split(","))
            self.changes.append(wanted)
            if self.error:
                asyncio.create_task(
                    self.module.handle_event(
                        "disc", "zigbee_settings_error", self.error
                    )
                )
                return ""
            self.info["settings"].update(wanted)
            asyncio.create_task(
                self.module.handle_event("disc", "zigbee_settings", "changed")
            )
            return ""
        return await super().send(hash, cmd)


@pytest_asyncio.fixture
async def running(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("doc", None)
    mock_fhem.attributes["doc"] = {}
    fake = ZigbeeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    module = doctor(logger)
    fake.module = module
    hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    await module.Define(hash, ["doc", "fhempy", "doctor"], {})
    for _ in range(100):
        if module.checked:
            break
        await asyncio.sleep(0.05)
    yield module, hash, fake, tmp_path
    await module.Undefine(hash)


async def current(module, hash):
    findings = json.loads(await module.get_findings(hash, {}))["findings"]
    return {f["id"]: f for f in findings if f["kind"] == "zigbee"}


async def idle(module):
    for _ in range(100):
        if not module.zigbee_pending:
            # the check which noticed it still has to finish its findings
            async with module._lock:
                return
        await asyncio.sleep(0.02)
    raise AssertionError("change still pending")


@pytest.mark.asyncio
async def test_change_all_and_undo(running):
    module, hash, fake, tmp_path = running
    assert "disc" in module._watched
    # hidden settings are left alone
    await module.set_ignore(hash, {"id": f"zigbee:{BRIDGE}/last_seen"})
    assert await module.set_fix(hash, {"id": f"zigbee:{BRIDGE}/all"}) == ""
    await idle(module)
    assert fake.changes == [{"availability": "on", "mqtt_log": "warning"}]
    done = f"zigbee_done:{BRIDGE}"
    assert list(await current(module, hash)) == [done]
    stored = json.loads((tmp_path / ".fhempy/doctor/doc.json").read_text())
    assert stored["zigbee_applied"][BRIDGE]["availability"] == ["off", "on"]

    assert await module.set_fix(hash, {"id": f"zigbee_undo:{BRIDGE}"}) == ""
    await idle(module)
    assert fake.changes[-1] == {"availability": "off", "mqtt_log": "info"}
    found = await current(module, hash)
    assert done not in found and f"zigbee:{BRIDGE}/availability" in found


@pytest.mark.asyncio
async def test_single_change_keep_and_error(running):
    module, hash, fake, _ = running
    fake.error = "Zigbee2MQTT didn't answer"
    fix = f"zigbee:{BRIDGE}/mqtt_log"
    assert await module.set_fix(hash, {"id": fix}) == ""
    await idle(module)
    for _ in range(50):
        finding = (await current(module, hash))[fix]
        if finding["fixes"]:
            break
        await asyncio.sleep(0.02)
    assert "didn't answer" in finding["help"] and finding["fixes"]
    assert module.zigbee_applied == {}

    fake.error = ""
    assert await module.set_fix(hash, {"id": fix}) == ""
    await idle(module)
    assert fake.changes[-1] == {"mqtt_log": "warning"}
    assert f"zigbee_done:{BRIDGE}" in await current(module, hash)
    await module.set_fix(hash, {"id": f"zigbee_keep:{BRIDGE}"})
    found = await current(module, hash)
    assert f"zigbee_done:{BRIDGE}" not in found and fix not in found
    # Zigbee2MQTT stopped meanwhile
    module.zigbee_bridges = {}
    assert "isn't running" in await module.set_fix(hash, {"id": fix})
