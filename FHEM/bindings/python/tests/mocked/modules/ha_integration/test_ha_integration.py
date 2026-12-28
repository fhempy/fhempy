"""The integrations themselves need Home Assistant's Python and libraries, here
their process is replaced: events in, requests out."""

import asyncio
import base64
import json
import logging
import re
import shutil
import subprocess
import zipfile

import pytest
import pytest_asyncio
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.ha_integration import (
    ha_integration as module,
)
from fhempy.lib.ha_integration import (
    installer,
    overview,
    process,
    translation,
)

logger = logging.getLogger(__name__)

LIGHT = {
    "entity_id": "light.shelf",
    "domain": "light",
    "unique": "light-1",
    "name": None,
    "main": True,
    "category": None,
    "device": "abc",
}
SENSOR = {
    "entity_id": "sensor.shelf_signal",
    "domain": "sensor",
    "unique": "sensor-1",
    "name": "Signal strength",
    "main": False,
    "category": "diagnostic",
    "device": "abc",
}
LIGHT_ON = {
    "supported_features": 0,
    "supported_color_modes": ["rgb"],
    "color_mode": "rgb",
    "brightness": 128,
    "rgb_color": [255, 0, 0],
}


class FakeProcess:
    """HostProcess without a process"""

    instances = []

    def __init__(self, logger, domain, settings, language, on_event, on_down):
        self.domain, self.settings, self.language = domain, settings, language
        self.on_event, self.on_down = on_event, on_down
        self.requests = []
        self.answers = {}
        self.stopped = asyncio.Event()
        FakeProcess.instances.append(self)

    async def run(self):
        await self.on_event({"event": "ready", "ok": True})
        await self.stopped.wait()

    async def stop(self):
        self.stopped.set()

    async def request(self, cmd, **params):
        self.requests.append((cmd, params))
        answer = self.answers.get(cmd)
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def light(self, state="on", **attributes):
        """the device with its two entities"""
        await self.on_event({"event": "device", "key": "abc", "name": "Regal Küche"})
        await self.on_event({"event": "entity", **LIGHT})
        await self.on_event({"event": "entity", **SENSOR})
        await self.state("light.shelf", state, {**LIGHT_ON, **attributes})
        await self.state(
            "sensor.shelf_signal",
            "-61",
            {"unit_of_measurement": "dBm", "state_class": "measurement"},
        )

    async def state(self, entity_id, state, attributes):
        await self.on_event(
            {
                "event": "state",
                "entity_id": entity_id,
                "state": state,
                "attributes": attributes,
            }
        )


async def until(condition, timeout=5):
    async with asyncio.timeout(timeout):
        while not condition():
            await asyncio.sleep(0.01)


@pytest.fixture
def rig(mocker, tmp_path, monkeypatch):
    mock_fhem.mock_module(mocker)
    monkeypatch.chdir(tmp_path)
    for store in (mock_fhem.readings, mock_fhem.attributes, mock_fhem.internals):
        store.clear()
    mock_fhem.command_define.clear()
    mock_fhem.command_attr.clear()
    module._hubs.clear()
    module._undefined.clear()
    FakeProcess.instances = []

    async def install(domain, progress):
        await progress("installing")

    mocker.patch.object(installer, "install", install)
    mocker.patch.object(process, "HostProcess", FakeProcess)
    rig = type("Rig", (), {"commands": [], "instances": "WEB off", "parts": []})()

    async def send(hash, cmd, fields=None):
        rig.commands.append(cmd)
        return rig.instances if cmd == overview.INSTANCES else "ok"

    async def delete_attr(hash, definition):
        rig.commands.append(f"deleteattr {definition}")

    mocker.patch.object(fhem, "sendCommandHash", send)
    mocker.patch.object(fhem, "CommandDeleteAttr", delete_attr)

    async def define(name, *args):
        device = module.ha_integration(logger)
        hash = {"NAME": name, "FHEMPYTYPE": "ha_integration"}
        for store in (mock_fhem.readings, mock_fhem.attributes, mock_fhem.internals):
            store.setdefault(name, {})
        definition = [name, "fhempy", "ha_integration", *args]
        assert await device.Define(hash, definition, {}) is None
        rig.parts.append((device, hash))
        return device, hash

    rig.define = define
    return rig


@pytest_asyncio.fixture
async def hub(rig):
    device, hash = await rig.define("ha_wled", "wled")
    await until(lambda: FakeProcess.instances)
    yield device, hash, FakeProcess.instances[0]
    for part, part_hash in rig.parts:
        if part.part is not None:
            await part.Undefine(part_hash)


# --- translation ----------------------------------------------------------------


def shelf():
    device = translation.Device()
    device.add(LIGHT).update("on", LIGHT_ON)
    device.add(SENSOR).update("-61", {"unit_of_measurement": "dBm"})
    return device


def test_readings_of_the_main_entity_have_no_prefix():
    device = shelf()
    light = device.entities["light.shelf"]
    readings = light.readings()
    assert readings["state"] == "on"
    assert readings["pct"] == "50"
    assert readings["rgb"] == "FF0000"
    assert device.entities["sensor.shelf_signal"].readings() == {
        "signal_strength": "-61"
    }


def test_names_stay_when_the_integration_renames_an_entity():
    names = {}
    device = translation.Device(names)
    device.add(LIGHT)
    device.add(SENSOR)
    again = translation.Device(names)
    again.add(LIGHT)
    entity = again.add({**SENSOR, "name": "RSSI"})
    assert entity.name == "signal_strength"


def test_commands_check_their_values():
    entity, command = shelf().commands()["pct"]
    assert command.options.startswith("slider,0,")
    domain, service, data = entity.call("pct", "40")
    assert (domain, service) == ("light", "turn_on")
    assert data["brightness_pct"] == 40
    for wrong in ("200", "viel", None):
        with pytest.raises(translation.CommandError):
            entity.call("pct", wrong)


def test_times_and_long_numbers():
    assert re.fullmatch(
        r"2026-12-2[78] \d\d:\d\d:00", translation.local_time("2026-12-28T00:00:00Z")
    )
    assert translation.rounded("21.123456") == "21.123"
    assert translation.rounded("21.5") == "21.5"


# --- integration and devices --------------------------------------------------------


@pytest.mark.parametrize(
    "args, ok",
    [([], True), (["wled"], True), (["wled", "abc"], True), (["quatsch"], False)],
)
def test_define_arguments(args, ok):
    args = ["ha", "fhempy", "ha_integration", *args]
    error = module.ha_integration.validate_define(args, {})
    assert (error is None) == ok


@pytest.mark.asyncio
async def test_setup_dialog(hub):
    device, hash, proc = hub
    readings = mock_fhem.readings["ha_wled"]
    await until(lambda: readings.get("state") == "setup required")
    form = {"type": "form", "flow_id": "f1", "step": "user", "fields": []}
    proc.answers["flow_init"] = form

    async def apply(data):
        text = base64.urlsafe_b64encode(json.dumps({**data, "rid": "r"}).encode())
        assert await device.set_apply(hash, {"data": text.decode().rstrip("=")}) == ""
        replies = device.part._replies
        await until(lambda: "r" in replies)
        return json.loads(await device.get_reply(hash, {"rid": "r"}))

    assert await apply({"action": "start"}) == {"dialog": form}
    proc.answers["flow_step"] = process.RequestError("no answer")
    answer = await apply({"action": "step", "flow": "f1", "data": {"host": "x"}})
    assert answer == {"error": "no answer"}
    assert proc.requests[-1] == ("flow_step", {"flow_id": "f1", "data": {"host": "x"}})
    entry = {"id": "1", "title": "Regal", "state": "loaded", "reason": None}
    await proc.on_event({"event": "entries", "entries": [entry]})
    assert readings["state"] == "connected"


@pytest.mark.asyncio
async def test_device_is_created_once(hub, mocker):
    device, hash, proc = hub
    sleep = asyncio.sleep
    mocker.patch.object(module.asyncio, "sleep", lambda t: sleep(min(t, 0.01)))
    await proc.light()
    created = device.part._data["created"]
    await until(lambda: created)
    definition = mock_fhem.command_define[-1]
    name = definition.split()[0]
    assert re.fullmatch(r"[A-Za-z0-9_.]+", name)
    assert definition.endswith(" fhempy ha_integration wled abc")
    count = len(mock_fhem.command_define)
    # deleted by the user: it doesn't come back by itself
    await device.part._create_soon("abc")
    assert len(mock_fhem.command_define) == count


@pytest.mark.asyncio
async def test_readings_and_set_commands_of_a_device(rig, hub):
    _, _, proc = hub
    await proc.light()
    device, hash = await rig.define("shelf", "wled", "abc")
    readings = mock_fhem.readings["shelf"]
    await until(lambda: "signal_strength" in readings)
    assert readings["state"] == "on"
    assert readings["connection"] == "online"
    assert 'href="?detail=ha_wled"' in device.part.page()

    assert await device.set_command(hash, {"cmd": "pct", "value": "40"}) == ""
    cmd, params = proc.requests[-1]
    assert (cmd, params["entity_id"], params["service"]) == (
        "call",
        "light.shelf",
        "turn_on",
    )
    count = len(proc.requests)
    error = await device.set_command(hash, {"cmd": "pct", "value": "200"})
    assert "200" in error
    assert len(proc.requests) == count

    proc.answers["call"] = process.RequestError("offline")
    error = await device.set_command(hash, {"cmd": "off", "value": None})
    assert error == "off failed: offline"
    assert readings["last_error"] == error

    await proc.state("light.shelf", "off", {**LIGHT_ON, "brightness": None})
    await until(lambda: readings["state"] == "off")
    await proc.on_down()
    await until(lambda: readings["connection"] == "offline")


@pytest.mark.asyncio
async def test_delete_removes_login_and_libraries(hub, tmp_path):
    device, hash, proc = hub
    folder = tmp_path / ".fhempy" / "ha" / "wled" / "config"
    folder.mkdir(parents=True)
    # restart or modify: everything stays
    await device.Undefine(hash)
    assert proc.stopped.is_set()
    assert folder.exists()
    await module.ha_integration.Delete(hash)
    assert not folder.parent.exists()


# --- overview and buttons of web pages ------------------------------------------------


@pytest.mark.asyncio
async def test_overview_adds_an_integration(rig):
    device, hash = await rig.define("home")
    status = json.loads(await device.get_status(hash, {}))
    if status.get("pending"):
        await asyncio.sleep(0.2)
        status = json.loads(await device.get_status(hash, {}))
    assert {i["domain"] for i in status["integrations"]} == set(installer.catalog())
    assert status["web"] == {"WEB": "off"}
    assert await device.set_add(hash, {"integration": "wled"}) is None
    assert mock_fhem.command_define == ["ha_wled fhempy ha_integration wled"]
    assert await device.set_add(hash, {"integration": "quatsch"})


@pytest.mark.asyncio
async def test_buttons_only_use_a_free_attribute(rig):
    device, hash = await rig.define("home")
    rig.instances = "WEB off WEBphone other"
    assert await device.set_my_button(hash, {"state": "on"}) is None
    assert mock_fhem.command_attr[-1] == "WEB redirectTo fhempy_ha"
    count = len(mock_fhem.command_attr)
    rig.instances = "WEB other"
    assert await device.set_my_button(hash, {"state": "on"})
    assert len(mock_fhem.command_attr) == count
    # deleted: FHEMWEB is as before
    rig.instances = "WEB on WEBphone other"
    await device.Undefine(hash)
    await module.ha_integration.Delete(hash)
    await until(lambda: any(c.startswith("delete $data") for c in rig.commands))
    deleted = [c for c in rig.commands if c.startswith("deleteattr")]
    assert deleted == ["deleteattr WEB redirectTo"]


@pytest.mark.skipif(shutil.which("perl") is None, reason="needs Perl")
@pytest.mark.parametrize(
    "path, target",
    [
        (
            "/_my_redirect/config_flow_start?domain=wled",
            "/fhem?detail=home&ha_my=config_flow_start&domain=wled",
        ),
        (
            "/_my_redirect/config_flow_start/?domain=wled",
            "/fhem?detail=home&ha_my=config_flow_start&domain=wled",
        ),
        ("/_my_redirect/blueprint_import?u=<b>", "/fhem"),
        ("/", "/fhem"),
        ("/other", "/fhem"),
    ],
)
def test_redirect_in_fhemweb(path, target):
    code = overview.FWEXT_CODE % {"key": fhem.perlString(overview.FWEXT_KEY)}
    script = (
        "our (%data, %defs, $FW_ME, $to); $FW_ME = '/fhem'; %defs = (home => 1);"
        "sub devspec2array { 'home' } sub FW_redirect { print $_[0] }"
        f"{code}; $data{{FWEXT}}{{'/fhempy_ha'}}{{FUNC}}->('/fhempy_ha' . $ARGV[0]);"
    )
    result = subprocess.run(
        ["perl", "-e", script, path], capture_output=True, text=True, check=True
    )
    assert result.stdout == target


# --- installer ----------------------------------------------------------------------


def test_only_the_needed_files_are_extracted(tmp_path):
    wheel = tmp_path / "ha.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for name in (
            "homeassistant/core.py",
            "homeassistant/helpers/entity.py",
            "homeassistant/components/wled/light.py",
            "homeassistant/components/hue/light.py",
            "homeassistant/components/light/__init__.py",
            "homeassistant/../../evil.py",
        ):
            archive.writestr(name, "x")
        archive.writestr("homeassistant-1.dist-info/METADATA", "Name: homeassistant\n")
    target = tmp_path / "src"
    installer._extract(str(wheel), str(target), ["wled", "light"])
    files = {str(f.relative_to(target)) for f in target.rglob("*.py")}
    assert "homeassistant/components/wled/light.py" in files
    assert "homeassistant/components/light/__init__.py" in files
    assert "homeassistant/components/hue/light.py" not in files
    assert not (tmp_path / "evil.py").exists()
