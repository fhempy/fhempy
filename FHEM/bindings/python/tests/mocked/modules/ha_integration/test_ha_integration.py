"""The integrations themselves need Home Assistant's Python and libraries, here
their process is replaced: events in, requests out."""

import asyncio
import base64
import json
import logging
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
import pytest_asyncio
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.core import device_pictures, ffmpeg, live
from fhempy.lib.core import pictures as core_pictures
from fhempy.lib.ha_integration import (
    ha_integration as module,
)
from fhempy.lib.ha_integration import (
    bluetooth,
    installer,
    pictures,
    process,
    translation,
)

logger = logging.getLogger(__name__)
REPO = Path(__file__).resolve().parents[7]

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
    """Integration without a process"""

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
    module._devices.clear()
    module._undefined_devices.clear()
    mocker.patch.object(core_pictures, "_server", core_pictures._Server())
    for name in ("offer", "withdraw", "get"):
        mocker.patch.object(core_pictures, name, getattr(core_pictures._server, name))
    FakeProcess.instances = []

    async def install(domain, progress, repo=None, update=False):
        await progress("installing")
        return ""

    mocker.patch.object(installer, "install", install)
    mocker.patch.object(process, "Integration", FakeProcess)
    rig = type("Rig", (), {"commands": [], "parts": []})()

    async def send(hash, cmd, fields=None):
        rig.commands.append(cmd)
        return "ok"

    mocker.patch.object(fhem, "sendCommandHash", send)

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
    [
        ([], False),
        (["wled"], True),
        (["wled", "abc"], True),
        (["quatsch"], False),
        # its login only works in Home Assistant
        (["netatmo"], False),
    ],
)
def test_define_arguments(args, ok):
    args = ["ha", "fhempy", "ha_integration", *args]
    error = module.ha_integration.validate_define(args, {})
    assert (error is None) == ok


@pytest.mark.asyncio
async def test_setup_dialog(hub, mocker):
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
    await apply({"action": "start", "entry": "1", "reconfigure": True})
    change = {"entry_id": "1", "source": "reconfigure"}
    assert proc.requests[-1] == ("flow_init", change)
    await apply({"action": "start", "entry": "1"})
    assert proc.requests[-1] == ("flow_init", {"entry_id": "1"})
    proc.answers["part_init"] = form
    answer = await apply({"action": "part", "entry": "1", "kind": "place"})
    assert answer == {"dialog": form}
    add = {"entry_id": "1", "kind": "place", "part_id": None}
    assert proc.requests[-1] == ("part_init", add)
    assert await apply({"action": "remove", "entry": "1", "part": "p"}) == {}
    assert proc.requests[-1] == ("remove", {"entry_id": "1", "part_id": "p"})
    proc.answers["flow_step"] = process.RequestError("no answer")
    answer = await apply({"action": "step", "flow": "f1", "data": {"host": "x"}})
    assert answer == {"error": "no answer"}
    assert proc.requests[-1] == ("flow_step", {"flow_id": "f1", "data": {"host": "x"}})
    failed = {**form, "errors": {"base": "check your logs"}, "cause": "code 3006"}
    proc.answers["flow_step"] = failed
    log = mocker.spy(device.part.logger, "error")
    assert await apply({"action": "step", "flow": "f1"}) == {"dialog": failed}
    log.assert_called_once_with("Setup of WLED failed: code 3006")
    code = {"name": "QR", "type": "qr_code", "data": "login"}
    proc.answers["flow_step"] = {**form, "fields": [code]}
    answer = await apply({"action": "step", "flow": "f1", "data": {}})
    assert answer["dialog"]["fields"][0]["image"].startswith("data:image/png")
    entry = {"id": "1", "title": "Regal", "state": "loaded", "reason": None}
    await proc.on_event({"event": "entries", "entries": [entry]})
    assert readings["state"] == "connected"


@pytest.mark.asyncio
async def test_integration_from_github(rig, hub, mocker):
    known = {"title": "Pump", "version": "v1"}
    mocker.patch.object(installer, "from_github", return_value={"pump": known})
    mocker.patch.object(process.host, "renew")
    newest = mocker.patch.object(installer, "newest_version", return_value="v2")
    device, hash = await rig.define("ha_pump", "pump", "owner/ha-pump")
    await until(lambda: device.part.ready)
    assert mock_fhem.readings["ha_pump"]["version"] == "v1"
    await device.get_status(hash, {})
    await until(lambda: device.part._newest)
    status = json.loads(await device.get_status(hash, {}))
    assert status["github"] == {
        "repo": "owner/ha-pump",
        "version": "v1",
        "newest": "v2",
    }
    # GitHub isn't asked again each time
    assert newest.call_count == 1

    async def install(domain, progress, repo, update):
        assert (domain, repo, update) == ("pump", "owner/ha-pump", True)
        known["version"] = "v2"
        return installer.CODE

    mocker.patch.object(installer, "install", install)
    assert not await device.set_update(hash, {})
    await until(lambda: process.host.renew.called)
    assert json.loads(await device.get_status(hash, {}))["github"]["newest"] is None

    async def refuse(*args):
        raise installer.NotPossible("needs more", "version", "2099.1")

    # the running version goes on
    mocker.patch.object(installer, "install", refuse)
    await device.set_update(hash, {})
    await until(lambda: device.part.reason)
    status = json.loads(await device.get_status(hash, {}))
    assert status["reason"] == ["version", "2099.1"]
    assert device.part.process is not None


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


CONNECTED = {"id": "1", "title": "WLED", "state": "loaded", "reason": None}


async def entries(proc, **changes):
    await proc.on_event({"event": "entries", "entries": [{**CONNECTED, **changes}]})


@pytest.fixture
def alone(rig, monkeypatch, mocker):
    """FHEM deletes devices, the setup is left quickly. Returns the deleted ones"""
    for name in ("PAGE_CLOSED", "CHECK_PAGE", "STOP_DELAY"):
        monkeypatch.setattr(module, name, 0.05)
    monkeypatch.setattr(module, "REMOVE_DELAY", 0.3)
    rig.left = "none"
    deleted = []

    async def send(hash, cmd, fields=None):
        if "devspec2array" in cmd:
            return rig.left
        if name := re.search(r"CommandDelete\(undef, [\"'](\w+)[\"']\)", cmd):
            deleted.append(name[1])
            for device, device_hash in rig.parts:
                if device_hash["NAME"] == name[1]:
                    await device.Undefine(device_hash)
                    await module.ha_integration.Delete(device_hash)
        return ""

    mocker.patch.object(fhem, "sendCommandHash", send)
    return deleted


@pytest_asyncio.fixture
async def lamp(alone, rig, hub):
    """only the device is left"""
    _, _, proc = hub
    await entries(proc)
    await proc.light()
    device, hash = await rig.define("shelf", "wled", "abc")
    await until(lambda: alone == ["ha_wled"])
    yield device, hash, proc
    running = module._hubs.get("wled")
    if running:
        await running.stop()


@pytest.mark.asyncio
async def test_only_the_devices_stay_in_fhem(alone, rig, hub):
    device, _, proc = hub
    await entries(proc)
    await proc.light()
    await asyncio.sleep(0.2)
    assert alone == []  # it has no device yet
    # somebody looks at its page
    for _ in range(10):
        await device.get_status(None, {})
        if _ == 1:
            await rig.define("shelf", "wled", "abc")
        await asyncio.sleep(0.02)
    assert alone == []
    await until(lambda: alone == ["ha_wled"])
    # the integration goes on
    assert not proc.stopped.is_set()
    readings = mock_fhem.readings["shelf"]
    await until(lambda: readings.get("integration") == "connected")
    await proc.state("light.shelf", "off", LIGHT_ON)
    await until(lambda: readings["state"] == "off")
    await module._hubs["wled"].stop()


@pytest.mark.asyncio
async def test_integration_on_the_page_of_its_device(lamp, rig):
    device, hash, proc = lamp
    assert "fhempyHaDevice" in device.part.page()
    status = json.loads(await answer_text(device.get_integration, {}))
    assert status["state"] == "connected"
    assert status["devices"][0]["device"] == "shelf"
    # another account
    proc.answers["flow_init"] = {"type": "form", "fields": [], "flow_id": "f"}
    data = base64.urlsafe_b64encode(b'{"action": "start", "rid": "1"}').decode()
    assert await device.get_integration_apply(hash, {"data": data.rstrip("=")}) == ""
    dialog = json.loads(await answer_text(device.get_reply, {"rid": "1"}))
    assert dialog["dialog"]["flow_id"] == "f"
    # a new login is needed
    await proc.on_event({"event": "reauth", "flows": ["r"]})
    readings = mock_fhem.readings["shelf"]
    await until(lambda: readings["integration"] == "login required")


async def answer_text(get, params):
    async with asyncio.timeout(5):
        while json.loads(text := await get(None, params)).get("pending"):
            await asyncio.sleep(0.01)
    return text


@pytest.mark.asyncio
async def test_integration_without_fhem_device_after_a_restart(lamp, rig, alone):
    device, hash, proc = lamp
    await device.Undefine(hash)
    await until(proc.stopped.is_set)
    assert "wled" not in module._hubs
    device, hash = await rig.define("shelf", "wled", "abc")
    await until(lambda: len(FakeProcess.instances) == 2)
    # set up again in the installer: the same integration
    face, _ = await rig.define("again", "wled")
    assert face.part is module._hubs["wled"]
    await until(lambda: alone == ["ha_wled", "again"])
    assert not FakeProcess.instances[1].stopped.is_set()
    # defmod
    await device.Undefine(hash)
    await rig.define("shelf", "wled", "abc")
    await asyncio.sleep(0.2)
    assert not FakeProcess.instances[1].stopped.is_set()


@pytest.mark.asyncio
@pytest.mark.parametrize("left, gone", [("none", True), ("other", False), ("", False)])
async def test_integration_goes_with_its_last_device(lamp, rig, tmp_path, left, gone):
    device, hash, proc = lamp
    folder = tmp_path / ".fhempy" / "ha" / "wled"
    assert folder.exists()
    rig.left = left  # e.g. a disabled device, "": FHEM didn't answer
    await device.Undefine(hash)
    await module.ha_integration.Delete(hash)
    await asyncio.sleep(0.6)
    assert folder.exists() != gone
    assert proc.stopped.is_set()


def test_main_values():
    """the page of the device shows neither settings nor diagnostics"""

    class Entity:
        def __init__(self, name, category=None, is_main=False, state="1"):
            self.name, self.is_main, self.state = name, is_main, state
            self.info = {"category": category}

        def readings(self):
            return {self.name: self.state} if self.state else {}

    entities = [
        Entity("light", is_main=True),
        Entity("power"),
        Entity("signal", "diagnostic"),
        Entity("led", "config"),
        Entity("gone", state=None),
    ]
    assert module.main_values(entities) == ["power"]


@pytest.mark.asyncio
async def test_undo_of_a_deletion_keeps_the_login(lamp, rig, tmp_path):
    device, hash, _ = lamp
    await device.Undefine(hash)
    await module.ha_integration.Delete(hash)
    await asyncio.sleep(0.1)
    await rig.define("shelf", "wled", "abc")
    await asyncio.sleep(0.5)
    assert (tmp_path / ".fhempy" / "ha" / "wled").exists()
    assert "wled" in module._hubs


@pytest.mark.asyncio
async def test_set_up_again_on_the_page_of_a_device(alone, rig):
    """the user deleted the integration, its device stayed"""
    device, hash = await rig.define("shelf", "wled", "abc")
    await asyncio.sleep(0.1)
    assert json.loads(await device.get_integration(hash, {}))["state"] == "removed"
    data = base64.urlsafe_b64encode(b'{"action": "begin", "rid": "1"}').decode()
    await device.get_integration_apply(hash, {"data": data.rstrip("=")})
    await until(lambda: FakeProcess.instances)
    await module._hubs["wled"].stop()


@pytest.mark.asyncio
async def test_hidden_by_the_last_version(rig, tmp_path):
    folder = tmp_path / ".fhempy" / "ha" / "wled"
    folder.mkdir(parents=True)
    (folder / "devices.json").write_text(
        '{"names": {}, "created": [], "room": "Attic", "keep_room": false}'
    )
    mock_fhem.attributes["ha_wled"] = {"room": "hidden", "group": "WLED"}
    device, hash = await rig.define("ha_wled", "wled")
    assert "ha_wled room Attic" in mock_fhem.command_attr
    await device.Undefine(hash)


@pytest.mark.asyncio
async def test_readings_and_set_commands_of_a_device(rig, hub):
    _, _, proc = hub
    await proc.light()
    device, hash = await rig.define("shelf", "wled", "abc")
    readings = mock_fhem.readings["shelf"]
    await until(lambda: "signal_strength" in readings)
    assert readings["state"] == "on"
    assert readings["connection"] == "online"
    assert "fhempyHaDevice" in device.part.page()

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
    await until(lambda: not folder.parent.exists())


# --- cameras --------------------------------------------------------------------


def entity(domain, name, **info):
    return {
        "entity_id": f"{domain}.gate_{name}",
        "domain": domain,
        "unique": f"{domain}-{name}",
        "name": name.capitalize(),
        "main": False,
        "category": None,
        "device": "cam",
        **info,
    }


async def camera(proc):
    await proc.on_event({"event": "device", "key": "cam", "name": "Gate"})
    fluent = entity("camera", "fluent", label="Flüssig", motion_detection=True)
    for info in (
        fluent,
        entity("binary_sensor", "motion", label="Bewegung"),
        entity("binary_sensor", "sd_card", category="diagnostic"),
        entity("light", "floodlight"),
    ):
        await proc.on_event({"event": "entity", **info})
    attributes = {"motion_detection": True, "supported_features": 2}
    await proc.state("camera.gate_fluent", "idle", attributes)
    await proc.state("binary_sensor.gate_motion", "off", {"device_class": "motion"})
    await proc.state("binary_sensor.gate_sd_card", "on", {})
    await proc.state("light.gate_floodlight", "off", {})
    image = base64.b64encode(b"picture").decode()
    small = base64.b64encode(b"small").decode()
    proc.answers["picture"] = {"type": "image/jpeg", "data": image, "small": small}


async def answer(get):
    """the page asks again until the picture is there"""
    async with asyncio.timeout(5):
        while (data := json.loads(await get())).get("pending"):
            await asyncio.sleep(0.01)
    return data


@pytest.mark.asyncio
async def test_pictures_of_a_camera(rig, hub):
    _, _, proc = hub
    await camera(proc)
    device, hash = await rig.define("gate", "wled", "cam")
    readings = mock_fhem.readings["gate"]
    await until(lambda: "pictures" in readings)
    assert readings["pictures"] == "fluent"
    assert readings["fluent"] == "idle"
    # the light belongs to the camera, not the other way round
    assert readings["state"] == "online"
    assert readings["floodlight"] == "off"
    assert "fhempyHaPictures" in device.part.page()

    params = {"name": "", "width": 480}
    data = await answer(lambda: device.get_picture(hash, params))
    assert data["image"] == "data:image/jpeg;base64,cGljdHVyZQ=="
    assert proc.requests[-1] == (
        "picture",
        {"entity_id": "camera.gate_fluent", "width": 480},
    )
    status = json.loads(await device.get_status(hash, {}))
    assert status["pictures"] == {
        "fluent": {"label": "Flüssig", "camera": True, "live": True}
    }
    assert status["triggers"] == {"motion": "Bewegung"}
    assert status["saved"] == []

    params = {"cmd": "fluent_motion_detection", "value": "off"}
    assert await device.set_command(hash, params) == ""
    assert proc.requests[-1][1]["service"] == "disable_motion_detection"

    proc.answers["picture"] = process.RequestError("camera is asleep")
    params = {"name": "fluent", "width": 0}
    data = await answer(lambda: device.get_picture(hash, params))
    assert data == {"error": "camera is asleep"}


@pytest.mark.asyncio
async def test_live_picture(rig, hub, mocker):
    _, _, proc = hub
    await camera(proc)
    device, hash = await rig.define("gate", "wled", "cam")
    await until(lambda: "pictures" in mock_fhem.readings["gate"])
    source = "rtsp://admin:secret@192.168.1.9/stream"
    asked = []

    async def answer_offer(logger, key, *args):
        asked.append(args)
        if len(asked) == 1:
            raise live.LiveError(f"dial {source}: refused")
        return "sdp answer", False

    mocker.patch.object(live, "answer", answer_offer)
    offer = base64.urlsafe_b64encode(b"sdp offer").decode().rstrip("=")
    params = {"name": "fluent", "offer": offer}
    proc.answers["live"] = {"source": source, "ffmpeg": "/bin/ffmpeg"}
    data = await answer(lambda: device.get_live(hash, params))
    # the address contains the password
    assert data == {"error": "dial the stream: refused"}
    data = await answer(lambda: device.get_live(hash, params))
    assert data == {"answer": "sdp answer", "talk": False}
    assert asked[-1] == (source, "sdp offer", "/bin/ffmpeg")

    # e.g. Ring connects to the browser itself
    proc.answers["live"] = {"answer": "sdp of ring", "talk": True}
    data = await answer(lambda: device.get_live(hash, params))
    assert data == {"answer": "sdp of ring", "talk": True}
    assert len(asked) == 2


def encoded(text):
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


@pytest.mark.asyncio
async def test_recordings(rig, hub, mocker):
    _, _, proc = hub
    await camera(proc)
    device, hash = await rig.define("gate", "wled", "cam")
    await until(lambda: "pictures" in mock_fhem.readings["gate"])
    # only integrations with a library offer them
    assert json.loads(await device.get_status(hash, {}))["recordings"] is False
    mocker.patch.dict(installer.catalog()["wled"], recordings=True)
    assert json.loads(await device.get_status(hash, {}))["recordings"] is True
    assert "recordings" in device.part.pictures.get_config()

    folder = {"title": "Gate", "items": [{"id": "DAY|1", "title": "2026/12/28"}]}
    proc.answers["recordings"] = folder
    params = {"folder": encoded("CAM|1")}
    assert await answer(lambda: device.get_recordings(hash, params)) == folder
    assert proc.requests[-1] == (
        "recordings",
        {"entity_id": "camera.gate_fluent", "folder": "CAM|1"},
    )
    proc.answers["recording_picture"] = {"type": "image/jpeg", "data": "cGljdHVyZQ=="}
    params = {"id": encoded("/api/small.jpg")}
    data = await answer(lambda: device.get_recording_picture(hash, params))
    assert data == {"image": "data:image/jpeg;base64,cGljdHVyZQ=="}


@pytest.mark.asyncio
async def test_play_a_recording(rig, hub, mocker):
    _, _, proc = hub
    await camera(proc)
    device, hash = await rig.define("gate", "wled", "cam")
    await until(lambda: "pictures" in mock_fhem.readings["gate"])
    url = "http://127.0.0.1:1/secret/list.m3u8"
    played = []

    async def play(logger, key, *args):
        played.append(args)
        if len(played) == 3:
            raise live.LiveError(f"dial {args[0]}: refused")
        return "sdp answer"

    async def duration(path, address):
        return 24.0

    mocker.patch.object(live, "play", play)
    mocker.patch.object(ffmpeg, "duration", duration)
    found = {"url": url, "type": "application/x-mpegURL", "ffmpeg": "/bin/ffmpeg"}
    proc.answers["recording"] = found
    proc.answers["recording_part"] = {"url": url + "?skip=2", "start": 2}

    async def ask(start, offer):
        params = {"id": encoded("FILE|1"), "start": start, "offer": encoded(offer)}
        return await answer(lambda: device.get_play(hash, params))

    assert await ask(0, "") == {"duration": 24.0}
    assert await ask(0, "one") == {"answer": "sdp answer"}
    assert played[-1] == (url, 0, "one", "/bin/ffmpeg")
    # another position: the integration doesn't have to prepare it again
    assert await ask(14, "two") == {"answer": "sdp answer"}
    assert played[-1] == (url + "?skip=2", 2, "two", "/bin/ffmpeg")
    assert [cmd for cmd, _ in proc.requests].count("recording") == 1
    assert await ask(14, "three") == {"error": "dial the recording: refused"}
    assert await ask(14, "four") == {"answer": "sdp answer"}
    assert [cmd for cmd, _ in proc.requests].count("recording") == 2

    proc.answers["recording"] = {"type": "image/jpeg", "data": "cGljdHVyZQ=="}
    data = await answer(
        lambda: device.get_play(hash, {"id": "eA", "start": 0, "offer": ""})
    )
    assert data == {"image": "data:image/jpeg;base64,cGljdHVyZQ=="}


@pytest.mark.asyncio
async def test_pictures_are_stored_at_events(rig, hub, monkeypatch, tmp_path):
    monkeypatch.setattr(device_pictures, "KEEP", 2)
    _, _, proc = hub
    await camera(proc)
    device, hash = await rig.define("gate", "wled", "cam")
    readings = mock_fhem.readings["gate"]
    await until(lambda: "pictures" in readings)
    folder = tmp_path / ".fhempy" / "ha" / "pictures" / "wled_cam"

    async def motion(state):
        attributes = {"device_class": "motion"}
        await proc.state("binary_sensor.gate_motion", state, attributes)
        await until(lambda: readings["motion"] == state)

    await motion("on")
    await motion("off")
    assert not folder.exists()

    device._attr_save_pictures_on = "person, motion"
    await motion("on")
    await until(lambda: "last_picture" in readings)
    name = readings["last_picture"]
    assert name.endswith("_motion.jpg")
    params = {"id": name, "small": "1"}
    saved = json.loads(await device.get_saved(hash, params))
    assert saved["image"] == "data:image/jpeg;base64,c21hbGw="
    for wrong in ("../config/secret.jpg", "20260101-000000_motion.jpg"):
        saved = json.loads(await device.get_saved(hash, {"id": wrong, "small": ""}))
        assert "error" in saved

    # only the last ones stay
    for old in ("20250101-000000_motion.jpg", "20250102-000000_motion.jpg"):
        (folder / old).write_bytes(b"")
    await device.set_save_picture(hash, {})
    await until(lambda: readings["last_picture"].endswith("_manual.jpg"))
    names = [path.name for path in folder.glob("*.jpg")]
    assert sorted(names) == sorted([name, readings["last_picture"]])

    await device.Undefine(hash)
    assert folder.exists()
    await module.ha_integration.Delete(hash)
    assert not folder.exists()


# --- catalog and buttons of web pages ---------------------------------------------------


def test_catalog():
    catalog = installer.catalog()
    assert len(catalog) > 900
    tested = [domain for domain, info in catalog.items() if info.get("tested")]
    assert "wled" in tested
    parts = {"bluetooth", "camera", "ffmpeg", "ssdp", "web_rtc", "zone"}
    assert all(installer.is_offered(domain) for domain in tested)
    for info in catalog.values():
        assert info["title"]
        assert set(info.get("needs", ())) <= {*catalog, *parts}
    assert installer.uses_bluetooth("bthome")
    assert not installer.uses_bluetooth("wled")
    # they wait until their device was found in the network
    for domain in ("braviatv", "dlna_dmr", "samsungtv", "sonos", "upnp"):
        assert "ssdp" in installer.info(domain)["needs"]
    assert all(map(installer.is_offered, ("reolink", "onvif", "generic")))


@pytest.mark.skipif(shutil.which("perl") is None, reason="needs Perl")
@pytest.mark.parametrize(
    "path, target",
    [
        (
            "/_my_redirect/config_flow_start?domain=wled",
            "/fhem?detail=io&fhempy_ha=wled",
        ),
        (
            "/_my_redirect/config_flow_start/?a=b&domain=wled",
            "/fhem?detail=io&fhempy_ha=wled",
        ),
        ("/_my_redirect/config_flow_start?domain=<b>", "/fhem?detail=io&fhempy_ha="),
        (
            "/_my_redirect/hacs_repository/?owner=me&repository=ha-x.y&category=a",
            "/fhem?detail=io&fhempy_ha=me/ha-x.y",
        ),
        ("/_my_redirect/hacs_repository?owner=me", "/fhem?detail=io&fhempy_ha="),
        ("/_my_redirect/blueprint_import?domain=wled", "/fhem?detail=io&fhempy_ha="),
        ("/", "/fhem"),
        ("/other", "/fhem"),
    ],
)
def test_redirect_in_fhemweb(path, target):
    source = (REPO / "FHEM" / "10_BindingsIo.pm").read_text(encoding="utf-8")
    code = re.search(r"^sub\nBindingsIo_haButton.*?^}$", source, re.M | re.S)[0]
    script = (
        "use strict; use warnings; our $FW_ME = '/fhem';"
        "sub InternalVal { 1 } sub devspec2array { 'io' } sub FW_redirect { print $_[0] }"
        f"{code}\nBindingsIo_haButton('/fhempy_ha' . $ARGV[0]);"
    )
    result = subprocess.run(
        ["perl", "-e", script, path], capture_output=True, text=True, check=True
    )
    assert result.stdout == target
    assert not result.stderr


# --- installer ----------------------------------------------------------------------


def test_only_the_needed_files_are_extracted(tmp_path):
    wheel = tmp_path / "ha.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for name in (
            "homeassistant/core.py",
            "homeassistant/helpers/entity.py",
            "homeassistant/components/wled/light.py",
            "homeassistant/components/hue/light.py",
            "homeassistant/components/wled/brand/icon.png",
            "homeassistant/components/wled/translations/fr.json",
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
    assert not (target / "homeassistant/components/wled/brand").exists()
    assert not (target / "homeassistant/components/wled/translations").exists()
    assert not (tmp_path / "evil.py").exists()
    # another integration is added later
    installer._extract(str(wheel), str(target), ["hue", "light"])
    assert (target / "homeassistant/components/hue/light.py").exists()
    assert installer._installed_info(target)["domains"] == ["hue", "light", "wled"]


@pytest.mark.asyncio
async def test_libraries_added_by_an_update_of_fhempy(tmp_path, monkeypatch):
    """The integration was installed before fhempy knew that they are needed"""
    monkeypatch.chdir(tmp_path)
    reqs = [f"{name}==1" for name in installer.BASE_PACKAGES]
    wheel = tmp_path / installer._wheel_path()
    wheel.parent.mkdir(parents=True)
    with zipfile.ZipFile(wheel, "w") as archive:
        metadata = "".join(f"Requires-Dist: {req}\n" for req in reqs)
        archive.writestr("homeassistant-1.dist-info/METADATA", metadata)
        archive.writestr("homeassistant/components/moon/manifest.json", "{}")

    async def progress(phase):
        pass

    assert await installer._install_src("moon", progress) == reqs
    path = tmp_path / installer.src_dir() / "installed.json"
    info = json.loads(path.read_text())
    info["pins"].remove("astral==1")
    path.write_text(json.dumps(info))
    assert await installer._install_src("moon", progress) == reqs
    assert "astral==1" in installer._requirements("moon", reqs)


def test_libraries_the_manifest_does_not_mention():
    parts = {"bluetooth", "camera"}
    assert all(map(installer.is_offered, set(installer.PART_PACKAGES) - parts))


# --- the shared process ---------------------------------------------------------------

# answers like kernel/ha_host.py, "crash" ends it
KERNEL = """
import json, os, sys
def send(**message):
    print(json.dumps(message), flush=True)
send(event="started")
for line in sys.stdin:
    request = json.loads(line)
    name, cmd = request["integration"], request["cmd"]
    if cmd == "crash":
        os._exit(1)
    if cmd == "start":
        send(event="ready", integration=name, ok=True)
    if cmd == "wrong":
        send(id=request["id"], error="refused")
    else:
        send(id=request["id"], result=[os.getpid(), request.get("domain")])
"""


@pytest_asyncio.fixture
async def shared(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    host = process.HostProcess()
    host.command = lambda: [sys.executable, "-c", KERNEL]
    monkeypatch.setattr(process, "host", host)
    parts, tasks = [], []

    async def add(domain):
        events = []

        async def on_event(event):
            events.append(event)

        async def on_down():
            events.append("down")

        part = process.Integration(logger, domain, {}, "de", on_event, on_down)
        part.events = events
        parts.append(part)
        tasks.append(asyncio.create_task(part.run()))
        await until(lambda: events, 10)
        return part

    host.add_part = add
    yield host
    for part in parts:
        await part.stop()
    await asyncio.gather(*tasks)


@pytest.mark.asyncio
async def test_all_integrations_share_one_process(shared):
    wled = await shared.add_part("wled")
    tado = await shared.add_part("tado")
    assert wled.events == tado.events == [{"event": "ready", "ok": True}]
    pid, domain = await wled.request("call", domain="light")
    assert domain == "light"
    assert (await tado.request("call"))[0] == pid
    with pytest.raises(process.RequestError, match="refused"):
        await tado.request("wrong")
    # the other one goes on
    await tado.stop()
    assert (await wled.request("call"))[0] == pid
    await wled.stop()
    with pytest.raises(process.RequestError):
        await wled.request("call")


@pytest.mark.asyncio
async def test_all_integrations_come_back_after_a_crash(shared):
    parts = [await shared.add_part("wled"), await shared.add_part("tado")]
    shared._backoff.next_delay = lambda: 0
    with pytest.raises(process.RequestError):
        await parts[0].request("crash")
    ready = {"event": "ready", "ok": True}
    for part in parts:
        await until(lambda part=part: part.events == [ready, "down", ready], 10)


@pytest.fixture
def venv(tmp_path, monkeypatch, mocker):
    """an environment in which uv only creates folders"""
    monkeypatch.chdir(tmp_path)
    site = tmp_path / ".fhempy/ha/venv/lib/python3.14/site-packages"
    commands = []

    async def run(args):
        commands.append(args)
        if args[1] == "venv":
            python = tmp_path / ".fhempy/ha/venv/bin/python"
            python.parent.mkdir(parents=True)
            python.touch()
        for package in venv.packages:
            (site / f"{package}.dist-info").mkdir(parents=True, exist_ok=True)

    async def install_src(domain, progress):
        return ["aiohttp"]

    async def progress(phase):
        pass

    mocker.patch.object(installer, "_run", run)
    mocker.patch.object(installer, "_install_src", install_src)
    mocker.patch.object(installer.pkg_installer, "find_uv", return_value="uv")
    mocker.patch.object(
        installer, "_requirements", lambda domain, pins: [*pins, f"lib-{domain}"]
    )
    venv = type("Venv", (), {"commands": commands, "packages": [], "site": site})()
    venv.install = lambda domain: installer.install(domain, progress)
    return venv


@pytest.mark.asyncio
async def test_libraries_of_all_integrations_fit_together(venv):
    venv.packages = ["lib-1"]
    assert not await venv.install("wled")
    count = len(venv.commands)
    assert not await venv.install("wled")
    assert len(venv.commands) == count
    # a new library doesn't disturb the running integrations, another version does
    venv.packages = ["lib-1", "tado-1"]
    assert not await venv.install("tado")
    assert {"aiohttp", "lib-wled", "lib-tado"} <= set(venv.commands[-2])
    # not left to the running process
    assert "compileall" in venv.commands[-1]
    (venv.site / "lib-1.dist-info").rmdir()
    (venv.site / "old-1.dist-info").mkdir()

    async def upgrade(args):
        if "pip" in args:
            (venv.site / "old-1.dist-info").rmdir()

    installer._run = upgrade
    assert await venv.install("daikin") == installer.LIBRARIES


@pytest.mark.asyncio
async def test_uninstall_keeps_the_other_integrations(venv, tmp_path):
    await venv.install("wled")
    await venv.install("tado")
    storage = tmp_path / ".fhempy/ha/config/.storage"
    storage.mkdir(parents=True)
    entries = [{"domain": "wled"}, {"domain": "tado"}]
    path = storage / "core.config_entries"
    path.write_text(json.dumps({"data": {"entries": entries}}))
    (storage / "wled_cert.pem").touch()
    await installer.uninstall("wled", False)
    assert json.loads(path.read_text())["data"]["entries"] == [{"domain": "tado"}]
    assert not (storage / "wled_cert.pem").exists()
    await installer.uninstall("tado", False)
    assert not storage.parent.exists()
    assert not (tmp_path / ".fhempy/ha/venv").exists()


@pytest.mark.asyncio
async def test_devices_find_the_integration_which_was_added_again(rig, hub, mocker):
    old, old_hash, proc = hub
    await proc.light()
    device, _ = await rig.define("shelf", "wled", "abc")
    readings = mock_fhem.readings["shelf"]
    await until(lambda: readings.get("connection") == "online")
    await old.Undefine(old_hash)
    await until(lambda: readings["connection"] == "offline")
    sleep = asyncio.sleep
    mocker.patch.object(module.asyncio, "sleep", lambda t: sleep(min(t, 0.01)))
    new, _ = await rig.define("ha_wled", "wled")
    await until(lambda: len(FakeProcess.instances) == 2)
    count = len(mock_fhem.command_define)
    await FakeProcess.instances[1].light("off")
    await until(lambda: readings["state"] == "off")
    assert readings["connection"] == "online"
    await until(lambda: new.part._data["created"] == ["abc"])
    assert len(mock_fhem.command_define) == count


# --- Bluetooth --------------------------------------------------------------------------


class FakeScanner:
    scanning = "passive"

    def __init__(self):
        self.callbacks = []
        self.refreshed = 0

    def add_callback(self, callback):
        self.callbacks.append(callback)

    def remove_callback(self, callback):
        self.callbacks.remove(callback)

    def refresh_names(self):
        self.refreshed += 1

    def receive(self, data, address="aa:bb:cc:dd:ee:ff"):
        advertisement = SimpleNamespace(
            local_name="Sensor",
            rssi=-60,
            service_uuids=[],
            service_data={"fcd2": data},
            manufacturer_data={76: b"\x02\x15"},
            tx_power=None,
        )
        for callback in list(self.callbacks):
            callback(SimpleNamespace(address=address), advertisement)


@pytest.fixture
def scanner(monkeypatch):
    """the shared scan, bleak isn't installed here"""
    fake = FakeScanner()
    core = ModuleType("ble_scanner")
    core.BleScanner = SimpleNamespace(get_instance=lambda logger: fake)
    monkeypatch.setitem(sys.modules, "fhempy.lib.core.ble_scanner", core)
    monkeypatch.setattr("fhempy.lib.core.ble_scanner", core, raising=False)
    return fake


@pytest.mark.asyncio
async def test_repeated_advertisements_are_not_sent_again(scanner, monkeypatch):
    sent = []

    async def send(advertisements):
        sent.append(advertisements)

    feed = bluetooth.Feed(send)
    feed.refresh_names()
    assert feed.problem is None
    feed.start()
    feed.start()
    assert len(scanner.callbacks) == 1
    for data in (b"\x40\x01", b"\x40\x01", b"\x40\x02"):
        scanner.receive(data)
    await until(lambda: sent)
    assert [a["services"]["fcd2"] for a in sent[0]] == ["4001", "4002"]
    assert sent[0][0]["address"] == "AA:BB:CC:DD:EE:FF"
    assert sent[0][0]["manufacturer"] == {"76": "0215"}
    assert sent[0][0]["rssi"] == -60
    # after a while the integrations need to know that it is still there
    monkeypatch.setattr(bluetooth, "REPEAT_TIME", 0)
    scanner.receive(b"\x40\x02")
    await until(lambda: len(sent) == 2)
    feed.refresh_names()
    assert scanner.refreshed == 1
    scanner.scanning = "no adapter"
    assert feed.problem == "no adapter"
    await feed.stop()
    await feed.stop()
    assert scanner.callbacks == []


@pytest.mark.asyncio
async def test_only_bluetooth_integrations_use_the_scan(scanner, shared):
    await shared.add_part("wled")
    assert scanner.callbacks == []
    sensor = await shared.add_part("bthome")
    beacon = await shared.add_part("ibeacon")
    assert len(scanner.callbacks) == 1
    scanner.receive(b"\x40\x01")
    await sensor.stop()
    assert len(scanner.callbacks) == 1
    await beacon.stop()
    assert scanner.callbacks == []


@pytest.mark.asyncio
async def test_only_what_changed_is_calculated_again(rig, hub, mocker):
    _, _, proc = hub
    await proc.light()
    device, _ = await rig.define("shelf", "wled", "abc")
    readings = mock_fhem.readings["shelf"]
    await until(lambda: readings.get("connection") == "online")
    entities = device.part.entry["device"].entities
    light, signal = entities["light.shelf"], entities["sensor.shelf_signal"]
    before = light.readings()
    commands = device.part.entry["device"].commands()
    # the process leaves out attributes which are the same
    event = {"event": "state", "entity_id": "sensor.shelf_signal", "state": "-70"}
    await proc.on_event(event)
    await until(lambda: readings["signal_strength"] == "-70")
    assert signal.attributes["unit_of_measurement"] == "dBm"
    assert light.readings() is before
    assert device.part.entry["device"].commands() is commands
    # new attributes may mean new commands
    await proc.state("light.shelf", "on", {**LIGHT_ON, "brightness": 255})
    await until(lambda: readings["pct"] == "100")
    assert device.part.entry["device"].commands() is not commands
    # nothing changed, nothing to do
    write = mocker.spy(device.part, "_write")
    await proc.on_event(event)
    await asyncio.sleep(0.1)
    assert write.call_count == 0


def test_commands_follow_the_attributes_and_the_state():
    device = translation.Device()
    entity = device.add({**LIGHT, "entity_id": "light.a"})
    assert device.commands() == {}
    entity.update("on", {"supported_color_modes": ["onoff"]})
    assert "pct" not in device.commands()
    entity.update("on", LIGHT_ON)
    assert "pct" in device.commands()
    # the name of a second light is not the one of the first
    device.add({**LIGHT, "entity_id": "light.b", "unique": "a", "main": False})
    assert device.main is entity
    device.remove("light.a")
    assert device.commands() == {}


def test_country_of_the_time_zone(tmp_path):
    table = tmp_path / "zone.tab"
    table.write_text("#code\nAT\t+4813+01620\tEurope/Vienna\nCA\t+1\tA/B\tEast\n")
    assert module.country_of("Europe/Vienna", table) == "AT"
    assert module.country_of("A/B", table) == "CA"
    assert module.country_of("UTC", table) is None
    assert module.country_of("UTC", tmp_path / "missing") is None
