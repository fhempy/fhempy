import asyncio
import json
import logging
import os
import re
import subprocess
import sys

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.matter_bridge import devices, runtime
from fhempy.lib.pkg_installer import check_and_install_dependencies
from fhempy.lib.matter_bridge.matter_bridge import format_manual_code, matter_bridge

logger = logging.getLogger(__name__)


def info(name="Device1", sets="", readings=None, attrs=None, type_="dummy", alias=""):
    return {
        "NAME": name,
        "TYPE": type_,
        "alias": alias,
        "sets": sets,
        "readings": readings or {},
        "attrs": attrs or {},
    }


def test_detect_type():
    assert devices.detect_type(info(sets="on off")) == "switch"
    assert devices.detect_type(info(sets="on off", alias="Licht Küche")) == "light"
    assert devices.detect_type(info(sets="on off pct:slider,0,1,100")) == "dimmer"
    assert devices.detect_type(info(sets="on off pct up down stop")) == "blind"
    assert devices.detect_type(info(sets="desired-temp:4.5,5,30")) == "thermostat"
    assert devices.detect_type(info(sets="lock unlock")) == "lock"
    assert devices.detect_type(info(readings={"contact": "open"})) == "contact"
    assert devices.detect_type(info(readings={"motion": "motion"})) == "motion"
    assert devices.detect_type(info(readings={"temperature": "20"})) == "temperature"
    assert devices.detect_type(info(readings={"humidity": "50"})) == "humidity"
    assert devices.detect_type(info(readings={"battery": "ok"})) is None
    # genericDeviceType from homebridge/alexa/gassistant setups
    generic = {"genericDeviceType": "light"}
    assert devices.detect_type(info(sets="on off", attrs=generic)) == "light"
    assert devices.detect_type(info(sets="on off dim", attrs=generic)) == "dimmer"
    # matterType wins
    attrs = {"matterType": "outlet", "genericDeviceType": "light"}
    assert devices.detect_type(info(sets="on off", attrs=attrs)) == "outlet"


def test_endpoints():
    sensor = info(
        name="clima.bath",
        readings={"temperature": "21.5 °C", "humidity": "55"},
        alias="Bath",
    )
    # one FHEM device is one device in the apps, also with several sensors
    assert devices.endpoints(sensor) == [
        {
            "id": "clima_bath",
            "type": "temperature",
            "name": "Bath",
            "parts": ["humidity"],
        }
    ]
    assert devices.endpoint_state(devices.endpoints(sensor)[0], sensor) == {
        "temperature": 21.5,
        "humidity": 55,
    }
    heating = info(
        sets="desired-temp",
        readings={"measured-temp": "20", "humidity": "40", "contact": "open"},
    )
    assert devices.endpoints(heating)[0]["parts"] == ["contact", "humidity"]
    plug = info(sets="on off", readings={"state": "on", "temperature": "30"})
    assert devices.endpoints(plug)[0]["parts"] == ["temperature"]
    named = info(sets="on off", attrs={"matterName": "Kitchen"}, alias="x")
    assert devices.endpoints(named)[0]["name"] == "Kitchen"
    assert devices.endpoints(info(readings={})) == []


def test_state():
    assert devices.state("switch", info(readings={"state": "on"})) == {"on": True}
    assert devices.state("switch", info(readings={"state": "off"})) == {"on": False}
    assert devices.state("switch", info(readings={"state": "set_on"})) == {"on": None}
    dimmer = info(readings={"state": "dim50%", "pct": "50"})
    assert devices.state("dimmer", dimmer) == {"on": True, "level": 50}
    blind = info(readings={"pct": "30"})
    assert devices.state("blind", blind) == {"position": 30}
    rollo = info(readings={"position": "30"}, type_="ROLLO")
    assert devices.state("blind", rollo) == {"position": 70}
    inverted = info(readings={"pct": "30"}, attrs={"matterInvert": "1"})
    assert devices.state("blind", inverted) == {"position": 70}
    heating = info(readings={"measured-temp": "20.4", "desired-temp": "21.5"})
    assert devices.state("thermostat", heating) == {"current": 20.4, "target": 21.5}
    assert devices.state("lock", info(readings={"lock": "locked"})) == {"locked": True}
    assert devices.state("contact", info(readings={"state": "open"})) == {
        "closed": False
    }
    assert devices.state("contact", info(readings={"contact": "closed"})) == {
        "closed": True
    }
    # zigbee2mqtt: contact true = closed, false = open
    assert devices.state("contact", info(readings={"contact": "false"})) == {
        "closed": False
    }
    assert devices.state("contact", info(readings={"contact": "true"})) == {
        "closed": True
    }
    assert devices.state("motion", info(readings={"motion": "noMotion"})) == {
        "occupied": False
    }
    assert devices.state("temperature", info(readings={"temperature": "-3,5"})) == {
        "temperature": -3.5
    }


def test_fhem_commands():
    lamp = info(sets="on off pct:slider,0,1,100")
    assert devices.fhem_commands("dimmer", lamp, {"on": True, "level": 50}) == [
        "pct 50"
    ]
    assert devices.fhem_commands("dimmer", lamp, {"on": False}) == ["off"]
    assert devices.fhem_commands("dimmer", lamp, {"on": True}) == ["on"]
    assert devices.fhem_commands("switch", lamp, {"on": False}) == ["off"]
    blind = info(sets="pct up down stop", type_="ROLLO")
    assert devices.fhem_commands("blind", blind, {"position": 100}) == ["pct 0"]
    assert devices.fhem_commands("blind", blind, {"stop": True}) == ["stop"]
    heating = info(sets="desired-temp")
    assert devices.fhem_commands("thermostat", heating, {"target": 21.0}) == [
        "desired-temp 21"
    ]
    assert devices.fhem_commands("thermostat", heating, {"target": 21.5}) == [
        "desired-temp 21.5"
    ]
    assert devices.fhem_commands("lock", info(), {"locked": False}) == ["unlock"]


def test_pairing_settings(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    settings = runtime.pairing_settings("bridge")
    assert runtime.pairing_settings("bridge") == settings
    assert 0 <= settings["discriminator"] <= 4095
    assert settings["passcode"] not in runtime.INVALID_PASSCODES
    assert 0 < settings["passcode"] < 99999999
    runtime.erase("bridge")
    assert not os.path.exists(runtime.bridge_directory("bridge"))
    assert format_manual_code("34970112332") == "3497-011-2332"


def test_readme_exists():
    path = os.path.join(os.path.dirname(devices.__file__), "README.md")
    with open(path, encoding="utf-8") as f:
        assert "matterType" in f.read()


class FakeFhem:
    """Answers the Perl commands of the bridge like FHEM"""

    def __init__(self, infos, rooms):
        self.infos = infos
        self.rooms = rooms
        self.commands = []
        self.event_devices = None
        self.room_setup = None

    async def send(self, hash, cmd):
        if "fhempy_setEventDevices" in cmd:
            self.event_devices = re.findall(r"'([^']*)'\) // 'ok'", cmd)[0]
            return "ok"
        if cmd.startswith("CommandSet"):
            self.commands.append(re.findall(r"'(.*)'", cmd)[0])
            return None
        if "roomIcons" in cmd:
            self.room_setup = re.findall(r"my \$room = '([^']*)'", cmd)[0]
            return "ok"
        if "my $spec" in cmd:
            spec = re.findall(r"my \$spec = '([^']*)'", cmd)[0]
            room = re.findall(r"my \$room = '([^']*)'", cmd)[0]
            names = {n for n in spec.split(",") if n in self.infos}
            names |= {n for n, r in self.rooms.items() if room in r.split(",")}
            return ",".join(sorted(names))
        if "to_json" in cmd:
            names = re.findall(r"foreach my \$d \(([^)]*)\)", cmd)[0]
            names = [n.strip("'") for n in names.split(",")]
            return json.dumps(
                {
                    n: {**self.infos[n], "room": self.rooms.get(n, "")}
                    for n in names
                    if n in self.infos
                }
            )
        if "my %t;" in cmd:
            return ",".join(sorted({i["TYPE"] for i in self.infos.values()}))
        if "sort keys %defs" in cmd:
            return ",".join(sorted(self.infos))
        return ""


async def wait_for(condition, timeout=10):
    for _ in range(int(timeout * 50)):
        if condition():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("condition not met")


def received(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except OSError:
        return []


@pytest.mark.asyncio
async def test_bridge_module(mocker, tmp_path):
    # segno for the QR code
    await check_and_install_dependencies("matter_bridge")
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("bridge", None)
    # Lamp is in the room of the bridge, Plug in attribute devices
    mock_fhem.attributes["bridge"] = {"devices": "Plug"}
    mock_fhem.attributes["Lamp"] = {"room": "Livingroom,MatterBridge"}
    mock_fhem.attributes["Fan"] = {"room": "Kitchen"}
    fake = FakeFhem(
        {
            "Lamp": info(
                "Lamp",
                sets="on off pct:slider,0,1,100",
                readings={"state": "off", "pct": "0"},
                alias="Living room",
            ),
            "Plug": info("Plug", sets="on off", readings={"state": "on"}),
            "Logfile": info("Logfile"),
            "Fan": info("Fan", sets="on off", readings={"state": "off"}),
        },
        {"Lamp": "Livingroom,MatterBridge", "Fan": "Kitchen"},
    )
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "CommandAttr", mock_fhem.CommandAttr)
    mocker.patch(
        "fhempy.lib.matter.server.prepare_node",
        mocker.AsyncMock(return_value=("node", (22, 13), {})),
    )
    mocker.patch.object(
        runtime, "installed_version", return_value=runtime.MATTER_JS_VERSION
    )
    log = str(tmp_path / "received.jsonl")
    script = os.path.join(os.path.dirname(__file__), "fake_bridge.py")

    def start(node, env, name, port, bridge_name, log_level="notice", logger=None):
        assert port == 5550 and bridge_name == "FHEM"
        return subprocess.Popen(
            [sys.executable, script, log],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )

    mocker.patch.object(runtime, "start", start)

    bridge = matter_bridge(logger)
    hash = {"NAME": "bridge", "FHEMPYTYPE": "matter_bridge"}
    try:
        assert (
            await bridge.Define(hash, ["bridge", "fhempy", "matter_bridge"], {}) is None
        )
        readings = mock_fhem.readings["bridge"]
        await wait_for(lambda: readings.get("state") == "ready for pairing")
        assert readings["pairing_code"] == "3497-011-2332"
        assert readings["devices"] == "Lamp:dimmer,Plug:switch"
        assert fake.event_devices == "Lamp,Plug,global"
        # new bridge: put into its room, room and bridge get icons
        assert fake.room_setup == "MatterBridge"
        assert readings[".room_setup"] == "done"

        devices_msg = received(log)[0]
        assert devices_msg["cmd"] == "devices"
        assert devices_msg["devices"][0] == {
            "id": "Lamp",
            "type": "dimmer",
            "name": "Living room",
            "state": {"on": False, "level": 0},
            "parts": [],
        }

        # the Matter app switched the lamp on
        await wait_for(lambda: fake.commands)
        assert fake.commands == ["Lamp on"]

        # FHEM event -> Matter state
        await fhem.dispatch_event("Lamp", "pct: 40")
        await fhem.dispatch_event("Lamp", "on")
        await wait_for(lambda: len(received(log)) >= 3)
        assert received(log)[1:3] == [
            {"cmd": "state", "id": "Lamp", "state": {"level": 40}},
            {"cmd": "state", "id": "Lamp", "state": {"on": True}},
        ]
        # unchanged values aren't sent again
        count = len(received(log))
        await fhem.dispatch_event("Lamp", "pct: 40")
        await asyncio.sleep(0.2)
        assert len(received(log)) == count

        # set add only offers devices which aren't used yet
        assert bridge._conf_set["add"]["options"] == "Fan,Logfile"
        assert bridge._conf_set["add_type"]["options"] == "dummy"

        # device dialog: all candidates with detected type and source
        choose = await bridge.choose_list()
        by_name = {d["name"]: d for d in choose["devices"]}
        assert by_name["Lamp"]["via"] == "room" and by_name["Lamp"]["type"] == "dimmer"
        assert by_name["Plug"]["via"] == "list"
        assert by_name["Fan"]["via"] == "" and by_name["Fan"]["type"] == "switch"
        assert by_name["Logfile"]["type"] == ""
        assert "light" in choose["types"]

        # several devices at once, device:type sets matterType
        mock_fhem.command_attr.clear()
        assert await bridge.set_add(hash, {"device": "Logfile:outlet,Fan"}) is None
        assert "Logfile matterType outlet" in mock_fhem.command_attr
        assert "Logfile room MatterBridge" in mock_fhem.command_attr
        assert "Fan room Kitchen,MatterBridge" in mock_fhem.command_attr
        assert "Unknown type" in await bridge.set_add(hash, {"device": "Fan:fridge"})
        assert await bridge.set_add_type(hash, {"type": "EnOcean"}) is None
        assert "bridge devices Plug,TYPE=EnOcean" in mock_fhem.command_attr
        assert "Unknown module" in await bridge.set_add_type(hash, {"type": "a;b"})
        await bridge.show_choose_dialog()
        detail, js = mock_fhem.javascript[-1]
        assert detail == "bridge" and "fhempyMatterBridgeDevices" in js
        assert "Choose devices" in bridge.choose_button_html()
        assert "Can't detect" in await bridge.set_add(hash, {"device": "Logfile"})
        # set add puts the device into the room of the bridge
        assert await bridge.set_add(hash, {"device": "Fan"}) is None
        assert "Fan room Kitchen,MatterBridge" in mock_fhem.command_attr
        # set remove takes it out of the room or attribute devices
        assert await bridge.set_remove(hash, {"device": "Lamp"}) is None
        assert "Lamp room Livingroom" in mock_fhem.command_attr
        assert await bridge.set_remove(hash, {"device": "Plug"}) is None

        await bridge.set_pairing_mode(hash, {})
        await wait_for(lambda: readings.get("state", "").startswith("pairing mode"))
        # an app opened pairing mode with its own code already
        await bridge.handle_message({"event": "pairing_mode", "busy": True})
        assert readings["state"] == "pairing mode opened by an app"
        assert "Home Assistant" in readings["next_step"]

        # matter.js couldn't add a device (e.g. a value out of range): the
        # bridge is restarted without it, the other devices stay in the apps
        mocker.patch("fhempy.lib.matter_bridge.matter_bridge.FAILED_RESTART_DELAY", 0)
        restart = mocker.patch.object(bridge, "restart", mocker.AsyncMock())
        await bridge.reload_devices()
        assert "Lamp" in bridge.endpoints
        for _ in range(2):
            await bridge.handle_message(
                {
                    "event": "error",
                    "id": "Lamp",
                    "message": "Behaviors have errors",
                    "failed": True,
                }
            )
        await wait_for(lambda: restart.await_count == 1)
        assert "Lamp Behaviors have errors" in readings["lastError"]
        await bridge.reload_devices()
        assert readings["failed_devices"] == "Lamp"
        assert "Lamp:" not in readings["devices"]
        assert "Lamp" not in bridge.endpoints

        html = bridge.pairing_html()
        assert '<img src="data:image/png;base64,' in html and "3497-011-2332" in html
    finally:
        await bridge.Undefine(hash)
    assert "Lamp" not in fhem.event_listeners


def test_on_state_words():
    # on-for-timer and dim values are on, online (a reachable, switched off
    # speaker) is not
    assert devices._is_on("on") is True
    assert devices._is_on("on-for-timer 60") is True
    assert devices._is_on("dim50%") is True
    assert devices._is_on("online") is None
    assert devices._is_on("off") is False
    assert devices._is_on("offline") is False


CEILING_FAN_SETS = (
    "on off light:on,off brightness:slider,0,1,100 fan:on,off"
    " fan_speed:slider,0,1,31 fan_pct:slider,0,1,100 fan_mode:off,low,medium,high"
)


def test_fan_detect_type():
    assert devices.detect_type(info(sets="on off fan_pct")) == "fan"
    assert devices.detect_type(info(sets="fan_mode:off,low,medium,high")) == "fan"
    assert (
        devices.detect_type(info(sets="on off", attrs={"matterType": "fan"})) == "fan"
    )
    generic = {"genericDeviceType": "fan"}
    assert devices.detect_type(info(sets="on off pct", attrs=generic)) == "fan"
    # light with fan: the light is the main endpoint
    assert devices.detect_type(info(sets=CEILING_FAN_SETS)) == "dimmer"
    assert devices.detect_type(info(sets="on off fan_pct", alias="Lamp")) == "light"


def test_fan_endpoints():
    ceiling = info(name="Bedroom.Fan", sets=CEILING_FAN_SETS, alias="Bedroom")
    assert devices.endpoints(ceiling) == [
        {"id": "Bedroom_Fan", "type": "dimmer", "name": "Bedroom", "parts": []},
        {"id": "Bedroom_Fan-fan", "type": "fan", "name": "Bedroom fan", "parts": []},
    ]
    only_fan = info(sets="on off fan fan_pct fan_mode")
    assert [ep["type"] for ep in devices.endpoints(only_fan)] == ["fan"]
    only_light = info(sets="on off brightness")
    assert [ep["type"] for ep in devices.endpoints(only_light)] == ["dimmer"]


def test_fan_state():
    ceiling = info(
        sets=CEILING_FAN_SETS,
        readings={
            "state": "on",
            "brightness": "40",
            "fan": "on",
            "fan_pct": "52",
            "fan_mode": "medium",
        },
    )
    assert devices.state("dimmer", ceiling) == {"on": True, "level": 40}
    assert devices.state("fan", ceiling) == {"mode": "medium", "percent": 52}
    ceiling["readings"]["fan"] = "off"
    assert devices.state("fan", ceiling) == {"mode": "off", "percent": 0}
    # only percent or only mode
    assert devices.state("fan", info(sets="fan_pct", readings={"fan_pct": "20"})) == {
        "mode": "low",
        "percent": 20,
    }
    assert devices.state(
        "fan", info(sets="fan_mode", readings={"fan_mode": "high"})
    ) == {"mode": "high", "percent": 100}
    # a fan with pct and state on/off
    generic = info(
        sets="on off pct",
        attrs={"genericDeviceType": "fan"},
        readings={"state": "off", "pct": "70"},
    )
    assert devices.state("fan", generic) == {"mode": "off", "percent": 0}
    assert devices.state("fan", info()) == {"mode": None, "percent": None}


def test_fan_commands():
    ceiling = info(sets=CEILING_FAN_SETS)
    assert devices.fhem_commands("fan", ceiling, {"percent": 50}) == ["fan_pct 50"]
    assert devices.fhem_commands("fan", ceiling, {"mode": "low"}) == ["fan_mode low"]
    assert devices.fhem_commands("fan", ceiling, {"mode": "on"}) == ["fan_mode high"]
    assert devices.fhem_commands("fan", ceiling, {"mode": "off"}) == ["fan_mode off"]
    assert devices.fhem_commands("fan", ceiling, {"mode": "auto"}) == []
    # the brightness is not touched by the fan
    assert devices.fhem_commands("dimmer", ceiling, {"level": 30}) == ["brightness 30"]
    modes = info(sets="fan_mode:off,low,medium,high")
    assert devices.fhem_commands("fan", modes, {"percent": 80}) == ["fan_mode high"]
    assert devices.fhem_commands("fan", modes, {"percent": 0}) == ["fan_mode off"]
    percent = info(sets="on off pct", attrs={"matterType": "fan"})
    assert devices.fhem_commands("fan", percent, {"mode": "medium"}) == ["pct 66"]
    onoff = info(sets="on off", attrs={"matterType": "fan"})
    assert devices.fhem_commands("fan", onoff, {"percent": 10}) == ["on"]
    assert devices.fhem_commands("fan", onoff, {"mode": "off"}) == ["off"]


def test_bridge_knows_fan():
    script = open(runtime.SCRIPT, encoding="utf-8").read()
    assert "fan: { device: FanDevice }" in script
    assert "fan" in devices.TYPES


def test_bridge_keeps_values_in_range():
    # matter.js rejects the whole device for a value out of range
    script = open(runtime.SCRIPT, encoding="utf-8").read()
    assert "measuredValue: humidityValue(state.humidity)" in script
    assert "measuredValue: temperatureValue(state.temperature)" in script
    assert "localTemperature = temperatureValue(state.current)" in script
    assert "failed: true" in script


@pytest.mark.asyncio
async def test_no_listeners_after_delete(mocker):
    """deleted while the devices are still read from FHEM"""
    mock_fhem.mock_module(mocker)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    bridge = matter_bridge(logger)
    bridge.hash = {"NAME": "bridge", "FHEMPYTYPE": "matter_bridge"}
    reading = asyncio.Event()
    answered = asyncio.Event()

    async def resolve_devices():
        reading.set()
        await answered.wait()
        return ["Lamp"]

    async def stop_bridge():
        # FHEM answers while the process of the bridge is stopped, the tasks
        # are cancelled afterwards
        answered.set()
        await asyncio.sleep(0.05)

    mocker.patch.object(bridge, "resolve_devices", resolve_devices)
    mocker.patch.object(bridge, "fetch_infos", mocker.AsyncMock(return_value={}))
    mocker.patch.object(bridge, "stop_bridge", stop_bridge)
    await bridge.register_events(["Lamp"])
    assert bridge.handle_event in fhem.event_listeners["Lamp"]
    bridge.create_async_task(bridge.reload_devices())
    await reading.wait()
    await bridge.Undefine(bridge.hash)
    assert "Lamp" not in fhem.event_listeners
    assert bridge.handle_global_event not in fhem.event_listeners.get("global", [])
