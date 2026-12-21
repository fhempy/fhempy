import asyncio
import json
import logging
import os
import struct

import aiohttp
import pytest
from aiohttp import web
from tests.utils import mock_fhem

from fhempy.lib.core import notify
from fhempy.lib.matter import clusters, server, system_check
from fhempy.lib.matter.matter import matter
from fhempy.lib.matter.client import MatterServerError
from fhempy.lib.matter.controller import (
    matter_controller,
    normalize_code,
    pairing_error,
)

logger = logging.getLogger(__name__)


def light_node(node_id=5, on=True):
    return {
        "node_id": node_id,
        "available": True,
        "is_bridge": False,
        "attributes": {
            "0/29/0": [{"0": 22, "1": 1}],
            "0/40/1": "Signify",
            "0/40/3": "Hue color lamp",
            "0/40/5": "Living room",
            "0/40/10": "1.2.3",
            "1/3/0": 0,
            "1/6/0": on,
            "1/8/0": 127,
            "1/768/7": 370,
            "1/768/65532": 16,
        },
    }


def bridge_node():
    return {
        "node_id": 7,
        "available": True,
        "is_bridge": True,
        "attributes": {
            "0/40/1": "IKEA",
            "0/40/3": "DIRIGERA",
            "1/29/0": [{"0": 14, "1": 1}],
            "1/29/3": [2, 3],
            "2/29/0": [{"0": 19, "1": 1}, {"0": 21, "1": 1}],
            "2/57/5": "Front door",
            "2/57/17": True,
            "2/69/0": False,
            "2/47/12": 100,
            "3/29/0": [{"0": 19, "1": 1}, {"0": 266, "1": 1}],
            "3/29/3": [4],
            "3/57/5": "Power strip",
            "3/57/17": True,
            "3/6/0": False,
            "4/29/0": [{"0": 266, "1": 1}],
            "4/6/0": True,
        },
    }


def test_light_readings_and_sets():
    attrs = light_node()["attributes"]
    model = clusters.DeviceModel(attrs, clusters.device_endpoints(attrs))
    values = dict(model.convert(p, v) for p, v in attrs.items() if model.convert(p, v))
    assert values["onoff"] == "on"
    assert values["pct"] == 50
    assert values["ct"] == 2703
    assert values["model"] == "Hue color lamp"
    # feature map without hue/saturation
    assert {"on", "off", "toggle", "pct", "ct", "identify"} <= set(model.sets)
    assert "hue" not in model.sets
    assert model.state(values) == "on"

    assert model.command_args("pct", "100") == {
        "kind": "command",
        "endpoint_id": 1,
        "cluster_id": 8,
        "command_name": "MoveToLevelWithOnOff",
        "payload": {
            "level": 254,
            "transitionTime": 0,
            "optionsMask": 0,
            "optionsOverride": 0,
        },
        "timed": False,
    }
    assert model.command_args("ct", "2700")["payload"]["colorTemperatureMireds"] == 370


def test_bridge_creates_device_per_bridged_endpoint():
    attrs = bridge_node()["attributes"]
    assert clusters.bridged_endpoints(attrs) == [2, 3]
    # the bridge itself doesn't contain the bridged devices
    assert clusters.device_endpoints(attrs) == [0, 1]

    door = clusters.DeviceModel(attrs, clusters.device_endpoints(attrs, 2))
    assert door.convert("2/69/0", False) == ("contact", "open")
    assert door.convert("2/57/5", "Front door") == ("label", "Front door")
    assert door.convert("2/47/12", 100) == ("batteryPercent", 50)

    strip = clusters.DeviceModel(attrs, clusters.device_endpoints(attrs, 3))
    assert strip.endpoints == [3, 4]
    assert {"on", "off", "on_4", "off_4"} <= set(strip.sets)
    assert strip.convert("4/6/0", True) == ("onoff_4", "on")
    assert strip.command_args("on_4", None)["endpoint_id"] == 4


def test_power_on_state():
    attrs = {
        "1/29/0": [{"0": 266, "1": 1}],
        "1/6/0": True,
        "1/6/16387": None,
        "2/29/0": [{"0": 266, "1": 1}],
        "2/6/0": False,
        "2/6/16387": 1,
    }
    model = clusters.DeviceModel(attrs, [1, 2])
    # null means: restore the last state
    assert model.convert("1/6/16387", None) == ("power_on_state", "last")
    assert model.convert("2/6/16387", 2) == ("power_on_state_2", "toggle")
    assert model.convert("1/6/16387", 0) == ("power_on_state", "off")
    assert model.sets["power_on_state"]["options"] == "off,on,toggle,last"
    assert model.command_args("power_on_state", "on") == {
        "kind": "write",
        "attribute_path": "1/6/16387",
        "value": 1,
    }
    assert model.command_args("power_on_state_2", "last")["value"] is None
    assert model.command_args("power_on_state", "off")["value"] == 0
    assert model.command_args("power_on_state", "toggle")["value"] == 2
    with pytest.raises(ValueError):
        model.command_args("power_on_state", "dim")
    # other attributes still ignore null values
    assert model.convert("1/6/0", None) is None

    # devices without StartUpOnOff don't get the set command
    plain = clusters.DeviceModel({"1/6/0": True}, [1])
    assert "on" in plain.sets
    assert "power_on_state" not in plain.sets


def test_default_icon():
    attrs = bridge_node()["attributes"]
    assert clusters.default_icon(attrs, clusters.device_endpoints(attrs, 2)) == (
        "fts_window_1w"
    )
    light = light_node()["attributes"]
    assert clusters.default_icon(light, clusters.device_endpoints(light)) == (
        "light_light"
    )
    assert clusters.default_icon(attrs, clusters.device_endpoints(attrs)) == (
        "mqtt_bridge_1"
    )
    sensor = {"1/29/0": [{"0": 770, "1": 1}], "1/1026/0": 2150}
    assert clusters.default_icon(sensor, [1]) == "temp_temperature"
    assert clusters.default_icon({"1/1026/0": 2150, "1/258/14": 0}, [1]) == (
        "fts_shutter"
    )
    assert clusters.default_icon({}, [0]) is None


def test_conversions():
    attrs = {
        "1/29/0": [{"0": 67, "1": 1}],
        "1/69/0": True,
        "1/258/14": 2500,
        "1/513/18": 2150,
        "1/513/28": 4,
        "1/1024/0": 30001,
    }
    model = clusters.DeviceModel(attrs, [1])
    assert model.convert("1/69/0", True) == ("water_leak", "leak")
    assert model.convert("1/258/14", 2500) == ("position", 75)
    assert model.convert("1/513/18", 2150) == ("desired-temp", 21.5)
    assert model.convert("1/513/28", 4) == ("mode", "heat")
    assert model.convert("1/1024/0", 30001) == ("illuminance", 1000.0)
    assert model.convert("1/513/18", None) is None
    assert model.command_args("desired-temp", "21.5")["value"] == 2150
    assert model.command_args("mode", "heat")["value"] == 4
    assert model.command_args("position", "75")["payload"] == {
        "liftPercent100thsValue": 2500
    }
    with pytest.raises(ValueError):
        model.command_args("mode", "dry")


def test_thread_and_wifi_diagnostics():
    parent = {"averageRssi": -62, "lastRssi": -60, "lqi": 3, "isChild": False}
    # matter.js sends struct fields by id
    router = {"5": 2, "6": None, "7": -75, "13": False}
    child = {"averageRssi": -40, "lqi": 3, "isChild": True}
    attrs = {
        "0/53/0": 15,
        "0/53/1": 2,
        "0/53/2": "MyHome",
        "0/53/7": [parent],
        "1/6/0": True,
    }
    model = clusters.DeviceModel(attrs, clusters.device_endpoints(attrs))
    values = dict(pair for p, v in attrs.items() for pair in model.convert_all(p, v))
    assert values["thread_channel"] == 15
    assert values["thread_network"] == "MyHome"
    assert values["thread_role"] == "sleepy_end_device"
    assert values["thread_device_type"] == "MTD"
    assert values["rssi"] == -62
    assert values["lqi"] == 3
    assert values["thread_neighbors"] == 1

    assert dict(model.convert_all("0/53/1", 5)) == {
        "thread_role": "router",
        "thread_device_type": "FTD",
    }
    end_device = dict(model.convert_all("0/53/1", 3))
    assert end_device["thread_device_type"] == "MTD or FTD"
    # router: best link to another router, children don't count
    assert dict(model.convert_all("0/53/7", [router, child, parent])) == {
        "thread_neighbors": 3,
        "rssi": -62,
        "lqi": 3,
    }
    assert dict(model.convert_all("0/53/7", [router])) == {
        "thread_neighbors": 1,
        "rssi": -75,
        "lqi": 2,
    }
    assert dict(model.convert_all("0/53/7", [])) == {"thread_neighbors": 0}
    assert model.convert_all("0/53/7", None) == []

    wifi = {"0/54/4": -55, "1/6/0": True}
    model = clusters.DeviceModel(wifi, clusters.device_endpoints(wifi))
    assert model.convert_all("0/54/4", -55) == [("rssi", -55)]
    assert model.convert_all("0/54/4", None) == []
    assert model.convert_all("1/6/0", True) == [("onoff", "on")]


def test_sensor_state():
    model = clusters.DeviceModel({}, [1])
    assert model.state({"temperature": 21.5, "humidity": 40.0}) == "T: 21.5 H: 40.0"
    assert model.state({"position": 100}) == "open"
    assert model.state({}) == "online"


def test_node_version(tmp_path):
    assert server.parse_node_version("v22.13.1\n") == (22, 13)
    assert server.parse_node_version("") is None
    assert server.needs_install(None)
    assert server.needs_install("1.3.9")
    assert not server.needs_install(server.MATTER_SERVER_VERSION)
    # a newer version installed with "set update" is kept
    assert not server.needs_install("99.0.0")

    node = tmp_path / "node"
    node.write_text("#!/bin/sh\necho v20.11.0\n")
    node.chmod(0o755)
    env = {"PATH": str(tmp_path)}
    with pytest.raises(server.NodeNotFound) as exc:
        server.find_node(env)
    assert exc.value.args[0] == (20, 11)

    node.write_text("#!/bin/sh\necho v24.1.0\n")
    assert server.find_node(env) == (str(node), (24, 1))
    assert server.env_for(str(node), env)["PATH"].startswith(str(tmp_path))


class FakeMatterServer:
    """Speaks the WebSocket API of the OHF Matter server"""

    def __init__(self, nodes):
        self.nodes = nodes
        self.commands = []
        self.clients = []

    async def handler(self, request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self.clients.append(ws)
        await ws.send_json(
            {
                "fabric_id": 1,
                "compressed_fabric_id": 1234,
                "schema_version": 11,
                "min_supported_schema_version": 9,
                "sdk_version": "matter.js 0.17.9",
                "wifi_credentials_set": False,
                "thread_credentials_set": False,
                "bluetooth_enabled": False,
            }
        )
        async for msg in ws:
            request_msg = json.loads(msg.data)
            self.commands.append(request_msg)
            command = request_msg["command"]
            args = request_msg["args"]
            if command == "start_listening":
                result = self.nodes
            elif command == "commission_with_code":
                if args["code"] != "34970112332":
                    await ws.send_json(
                        {
                            "message_id": request_msg["message_id"],
                            "error_code": 1,
                            "details": "Commissioning failed",
                        }
                    )
                    continue
                result = light_node(node_id=9, on=False)
                self.nodes.append(result)
            elif command == "open_commissioning_window":
                result = {
                    "setup_pin_code": 1234,
                    "setup_manual_code": "1234-567-8901",
                    "setup_qr_code": "MT:ABC",
                }
            else:
                result = None
            await ws.send_json(
                {"message_id": request_msg["message_id"], "result": result}
            )
        return ws

    async def send_event(self, event, data):
        for ws in self.clients:
            await ws.send_json({"event": event, "data": data})


async def wait_for(condition, timeout=5):
    for _ in range(int(timeout * 50)):
        if condition():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("condition not met")


@pytest.mark.asyncio
async def test_controller_and_device(mocker):
    mock_fhem.mock_module(mocker)
    mock_fhem.command_define.clear()
    for name in ("testmatter", "matter_5"):
        mock_fhem.readings.pop(name, None)

    fake = FakeMatterServer([light_node()])
    app = web.Application()
    app.router.add_get("/ws", fake.handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]

    controller = matter(logger)
    devices = {"testmatter": controller}
    mocker.patch("fhempy.lib.fhem_pythonbinding.getFhemPyDeviceByName", devices.get)
    try:
        ret = await controller.Define(
            {"NAME": "testmatter", "FHEMPYTYPE": "matter"},
            ["testmatter", "fhempy", "matter", f"ws://127.0.0.1:{port}/ws"],
            {},
        )
        assert ret is None
        readings = mock_fhem.readings["testmatter"]
        await wait_for(lambda: readings.get("state") == "connected")
        assert readings["nodes"] == "1" or readings["nodes"] == 1
        await wait_for(lambda: mock_fhem.command_define)
        assert mock_fhem.command_define[0] == "matter_5 fhempy matter testmatter 5"
        assert "matter_5 alias Living room" in mock_fhem.command_attr
        assert "matter_5 webCmd on:off:pct" in mock_fhem.command_attr
        # all Matter devices are in room Matter, with an icon of their type
        assert "matter_5 room Matter" in mock_fhem.command_attr
        assert "matter_5 icon light_light" in mock_fhem.command_attr

        # the FHEM device created by the controller
        dev = matter(logger)
        devices["matter_5"] = dev
        devhash = {"NAME": "matter_5", "FHEMPYTYPE": "matter"}
        await dev.Define(
            devhash, ["matter_5", "fhempy", "matter", "testmatter", "5"], {}
        )
        assert devhash["MATTER_ID"] == "5"
        devreadings = mock_fhem.readings["matter_5"]
        await wait_for(lambda: devreadings.get("state") == "on")
        assert devreadings["pct"] == 50
        assert "pct" in dev._conf_set and "on" in dev._conf_set

        # set command -> Matter command
        await dev.Set(devhash, ["matter_5", "off"], {})
        await wait_for(
            lambda: any(c["command"] == "device_command" for c in fake.commands)
        )
        cmd = [c for c in fake.commands if c["command"] == "device_command"][0]
        assert cmd["args"]["node_id"] == 5
        assert cmd["args"]["endpoint_id"] == 1
        assert cmd["args"]["cluster_id"] == 6
        assert cmd["args"]["command_name"] == "Off"

        # attribute update from the device
        await fake.send_event("attribute_updated", [5, "1/6/0", False])
        await wait_for(lambda: devreadings.get("state") == "off")

        # device not reachable
        offline = light_node()
        offline["available"] = False
        await fake.send_event("node_updated", offline)
        await wait_for(lambda: devreadings.get("state") == "offline")

        # a report from the device means it is reachable again, even if the
        # server sends no node_updated with available true
        await fake.send_event("attribute_updated", [5, "1/6/0", True])
        await wait_for(lambda: devreadings.get("state") == "on")
        assert controller.impl.nodes[5]["available"] is True

        offline = light_node()
        offline["available"] = False
        await fake.send_event("node_updated", offline)
        await wait_for(lambda: devreadings.get("state") == "offline")

        # share with another app
        await dev.Set(devhash, ["matter_5", "share"], {})
        await wait_for(lambda: devreadings.get("share_code") == "1234-567-8901")

        # pairing with a wrong and a correct code
        await controller.Set(
            {"NAME": "testmatter"}, ["testmatter", "pair", "1111-111-1111"], {}
        )
        await wait_for(lambda: readings.get("pairing", "").startswith("failed"))
        assert "Commissioning failed" in readings["pairing"]
        await controller.Set(
            {"NAME": "testmatter"}, ["testmatter", "pair", "3497-011-2332"], {}
        )
        await wait_for(lambda: readings.get("pairing") == "successful, node 9")
        assert "matter_9 fhempy matter testmatter 9" in mock_fhem.command_define
        assert readings["nodes"] in (2, "2")

        await dev.Undefine(devhash)
        await controller.Undefine({"NAME": "testmatter"})
    finally:
        await runner.cleanup()


@pytest.mark.asyncio
async def test_button_events(mocker):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.matter.device import matter_device

    node = {
        "node_id": 3,
        "available": True,
        "attributes": {"1/59/0": 0, "2/59/0": 0},
    }
    controller = mocker.Mock()
    controller.nodes = {3: node}
    fhemdev = mocker.Mock()
    fhemdev._attr_rawReadings = 0
    fhemdev._conf_set = {}
    fhemdev.set_set_config = mocker.AsyncMock()
    device = matter_device(logger, fhemdev)
    device.hash = {"NAME": "testbutton"}
    device.node_id = 3
    device.controller = controller
    mock_fhem.readings.pop("testbutton", None)
    await device.node_updated()

    await device.node_event(
        {"node_id": 3, "endpoint_id": 1, "cluster_id": 59, "event_id": 3, "data": {}}
    )
    assert mock_fhem.readings["testbutton"]["button"] == "short"
    await device.node_event(
        {
            "node_id": 3,
            "endpoint_id": 2,
            "cluster_id": 59,
            "event_id": 6,
            "data": {"totalNumberOfPressesCounted": 2},
        }
    )
    assert mock_fhem.readings["testbutton"]["button_2"] == "double"


def test_readme_exists():
    readme = os.path.join(os.path.dirname(clusters.__file__), "README.md")
    with open(readme, encoding="utf-8") as f:
        assert "set matter pair" in f.read()


@pytest.mark.asyncio
async def test_client_rejects_pending_commands_on_close():
    from fhempy.lib.matter.client import MatterClient

    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_json({"fabric_id": 1})
        async for msg in ws:
            # never answer, close instead
            await ws.close()
        return ws

    app = web.Application()
    app.router.add_get("/ws", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    try:
        client = MatterClient(f"ws://127.0.0.1:{port}/ws", logger, None)
        await client.connect()
        assert client.server_info == {"fabric_id": 1}
        listen = asyncio.create_task(client.listen())
        with pytest.raises((ConnectionError, aiohttp.ClientError)):
            await client.send_command("get_nodes", timeout=5)
        await listen
        assert not client.connected
    finally:
        await runner.cleanup()


@pytest.mark.asyncio
async def test_client_closes_connection_once(mocker):
    """Undefine and the end of listen() both close the client."""
    from fhempy.lib.matter.client import MatterClient

    client = MatterClient("ws://127.0.0.1:1/ws", logger, None)
    ws = mocker.AsyncMock()
    session = mocker.AsyncMock()
    client._ws = ws
    client._session = session
    await asyncio.gather(client.close(), client.close())
    ws.close.assert_awaited_once()
    session.close.assert_awaited_once()
    assert not client.connected


@pytest.mark.asyncio
async def test_controller_shows_fhem_in_other_apps(mocker):
    # matter-server 1.4.0 pins --default-fabric-label but still pairs with
    # "HomeAssistant", set_default_fabric_label works and renames old pairings
    start = mocker.patch.object(server.child_process, "start")
    server.start("/usr/bin/node", {}, 5580)
    assert "--default-fabric-label" not in start.call_args[0][0]

    client = mocker.Mock()
    client.send_command = mocker.AsyncMock(
        side_effect=[{"fabric_label": "HomeAssistant"}, None]
    )
    await matter_controller.set_fabric_label(
        mocker.Mock(logger=logger, external_url=None), client
    )
    client.send_command.assert_called_with("set_default_fabric_label", label="FHEM")

    client.send_command = mocker.AsyncMock(return_value={"fabric_label": "FHEM"})
    await matter_controller.set_fabric_label(
        mocker.Mock(logger=logger, external_url=None), client
    )
    client.send_command.assert_called_once_with("get_fabric_label")


def test_server_accepts_test_certificates_only_with_test_dcl(mocker):
    start = mocker.patch.object(server.child_process, "start")
    server.start("/usr/bin/node", {}, 5580)
    assert "--enable-test-net-dcl" not in start.call_args[0][0]

    server.start("/usr/bin/node", {}, 5580, test_dcl=True)
    args = start.call_args[0][0]
    assert args[args.index("--enable-test-net-dcl") + 1] == "true"


def test_server_sets_time_of_devices_by_default(mocker):
    start = mocker.patch.object(server.child_process, "start")
    env = {"PATH": "/usr/bin"}
    server.start("/usr/bin/node", env, 5580)
    assert start.call_args[1]["env"]["ENABLE_TIME_SYNC"] == "true"
    assert "ENABLE_TIME_SYNC" not in env

    server.start("/usr/bin/node", env, 5580, time_sync=False)
    assert start.call_args[1]["env"]["ENABLE_TIME_SYNC"] == "false"


def test_server_log_level(mocker):
    start = mocker.patch.object(server.child_process, "start")
    server.start("/usr/bin/node", {}, 5580)
    args = start.call_args[0][0]
    assert args[args.index("--log-level") + 1] == "info"

    server.start("/usr/bin/node", {}, 5580, log_level="warning")
    args = start.call_args[0][0]
    assert args[args.index("--log-level") + 1] == "warning"

    # invalid values (e.g. typo in the attribute) don't stop the server
    server.start("/usr/bin/node", {}, 5580, log_level="quiet")
    args = start.call_args[0][0]
    assert args[args.index("--log-level") + 1] == "info"


def test_pairing_error_tells_how_to_pair_test_certificates():
    exc = MatterServerError(
        1,
        "Commission failed: This device uses a test/development certificate. "
        'To commission it, enable the "Test DCL" option in the settings',
    )
    assert "attr test_dcl 1" in pairing_error(exc)


def _write(root, path, text):
    path = root / path.lstrip("/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _caps(*caps, effective=True):
    bits = 0
    for cap in caps:
        bits |= 1 << cap
    magic = 0x02000000 | (1 if effective else 0)
    return struct.pack("<IIIII", magic, bits, 0, 0, 0)


def test_bluetooth_check_finds_rfkill_adapter_and_node_rights(tmp_path):
    _write(tmp_path, "/sys/class/rfkill/rfkill0/type", "bluetooth\n")
    _write(tmp_path, "/sys/class/rfkill/rfkill0/soft", "1\n")
    _write(tmp_path, "/sys/class/rfkill/rfkill0/hard", "0\n")
    _write(tmp_path, "/sys/class/rfkill/rfkill1/type", "wlan\n")
    _write(tmp_path, "/sys/class/rfkill/rfkill1/soft", "1\n")
    (tmp_path / "sys/class/bluetooth/hci0").mkdir(parents=True)

    problems = system_check.bluetooth_problems(
        0,
        "/usr/bin/node",
        root=str(tmp_path),
        euid=1000,
        read_capabilities=lambda p: b"",
    )
    assert [p.fix for p in problems] == [
        "sudo rfkill unblock bluetooth",
        "sudo setcap cap_net_raw,cap_net_admin+eip "
        + os.path.realpath("/usr/bin/node"),
    ]

    # adapter 1 doesn't exist, rights ok, not blocked anymore
    _write(tmp_path, "/sys/class/rfkill/rfkill0/soft", "0\n")
    problems = system_check.bluetooth_problems(
        1,
        "/usr/bin/node",
        root=str(tmp_path),
        euid=1000,
        read_capabilities=lambda p: _caps(
            system_check.CAP_NET_RAW, system_check.CAP_NET_ADMIN
        ),
    )
    assert len(problems) == 1
    assert "hci1 not found" in problems[0].text
    assert "one of: 0" in problems[0].fix

    # capabilities without the effective flag don't work, root needs none
    assert system_check.node_capability_problems(
        "/usr/bin/node",
        euid=1000,
        read_capabilities=lambda p: _caps(
            system_check.CAP_NET_RAW, system_check.CAP_NET_ADMIN, effective=False
        ),
    )
    assert not system_check.node_capability_problems("/usr/bin/node", euid=0)
    # file system without extended attributes: can't tell, no false alarm
    assert not system_check.node_capability_problems(
        "/usr/bin/node", euid=1000, read_capabilities=lambda p: None
    )
    # no adapter configured: nothing to check
    assert system_check.bluetooth_problems(None, "/usr/bin/node") == []


IPV6_ROUTE_LAN = (
    "fe800000000000000000000000000000 40 00000000000000000000000000000000 00 "
    "00000000000000000000000000000000 00000100 00000001 00000000 00000001 eth0\n"
)
IPV6_ROUTE_THREAD = (
    "fd123456789a00010000000000000000 40 00000000000000000000000000000000 00 "
    "fe800000000000001234567890abcdef 00000400 00000001 00000000 00000003 eth0\n"
)


def test_thread_route_check(tmp_path):
    root = str(tmp_path)
    # IPv6 disabled: the server start already reports that
    assert system_check.thread_route_problems(root=root) == []

    _write(tmp_path, "/proc/net/route", "Iface\tDestination\nwlan0\t00000000\n")
    _write(tmp_path, "/proc/net/ipv6_route", IPV6_ROUTE_LAN)
    _write(tmp_path, "/proc/sys/net/ipv6/conf/wlan0/accept_ra", "1\n")
    _write(tmp_path, "/proc/sys/net/ipv6/conf/wlan0/forwarding", "0\n")
    _write(tmp_path, "/proc/sys/net/ipv6/conf/wlan0/accept_ra_rt_info_max_plen", "0\n")
    (problem,) = system_check.thread_route_problems(root=root)
    assert "no route to a Thread network" in problem.text
    assert "net.ipv6.conf.wlan0.accept_ra_rt_info_max_plen=64" in problem.fix
    assert "accept_ra=" not in problem.fix

    # Docker etc. enable forwarding, then accept_ra must be 2
    _write(tmp_path, "/proc/sys/net/ipv6/conf/eth1/forwarding", "1\n")
    _write(tmp_path, "/proc/sys/net/ipv6/conf/eth1/accept_ra", "1\n")
    (problem,) = system_check.thread_route_problems("eth1", root=root)
    assert "net.ipv6.conf.eth1.accept_ra=2" in problem.fix

    # Linux accepts the route, but no border router announces it here
    _write(tmp_path, "/proc/sys/net/ipv6/conf/wlan0/accept_ra_rt_info_max_plen", "64")
    (problem,) = system_check.thread_route_problems(root=root)
    assert "same network segment" in problem.fix

    _write(tmp_path, "/proc/net/ipv6_route", IPV6_ROUTE_LAN + IPV6_ROUTE_THREAD)
    assert system_check.thread_route_problems(root=root) == []


def test_pairing_code_is_normalized():
    assert normalize_code(' "MT:M7GA1S0.03.B8Z5Z910" ') == "MT:M7GA1S0.03.B8Z5Z910"
    assert normalize_code("mt:Y.K9042C00KA0648G00") == "MT:Y.K9042C00KA0648G00"
    assert normalize_code("„3497-011-2332“") == "34970112332"
    assert normalize_code("3497 011 2332") == "34970112332"


@pytest.mark.asyncio
async def test_failed_pairing_explains_bluetooth_and_thread_route(mocker):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("testmatter", None)
    ble = system_check.Problem(
        "Bluetooth is blocked (rfkill).", "sudo rfkill unblock bluetooth"
    )
    route = system_check.Problem("no route to a Thread network.", "sysctl ...")
    mocker.patch.object(system_check, "bluetooth_problems", return_value=[ble])
    mocker.patch.object(system_check, "thread_route_problems", return_value=[route])

    fhemdev = mocker.Mock(
        _attr_bluetooth_adapter="0", _attr_primary_interface="", _attr_port=5580
    )
    controller = matter_controller(logger, fhemdev)
    controller.hash = {"NAME": "testmatter"}
    controller.run_command = mocker.AsyncMock(
        side_effect=MatterServerError(1, "Commissioning failed")
    )
    controller.restart_server = mocker.AsyncMock()
    controller.wait_for_server = mocker.AsyncMock(return_value=True)
    await controller.commission('"MT:ABC"', network_only=False)
    readings = mock_fhem.readings["testmatter"]
    assert readings["bluetooth_check"].startswith("Bluetooth is blocked")
    assert "rfkill unblock bluetooth" in readings["pairing"]
    assert "no route to a Thread network" in readings["pairing"]
    assert controller.run_command.call_args.kwargs["code"] == "MT:ABC"

    # pairing via network: Bluetooth doesn't matter
    await controller.commission("3497-011-2332", network_only=True)
    assert "rfkill" not in readings["pairing"]
    assert "Thread network" in readings["pairing"]

    # next_step tells how to fix Bluetooth
    await controller.update_nodes_reading()
    assert readings["state"] == "connected, Bluetooth pairing not possible"
    assert "sudo rfkill unblock bluetooth" in readings["next_step"]


@pytest.mark.asyncio
async def test_pair_new_device_detects_bluetooth_adapter(mocker, tmp_path):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("testmatter", None)
    mock_fhem.command_attr.clear()
    mocker.patch.object(system_check, "bluetooth_adapters", return_value=[])

    fhemdev = mocker.Mock(
        _attr_bluetooth_adapter="",
        _attr_primary_interface="",
        _attr_port=5580,
        _attr_test_dcl=0,
        _attr_time_sync=1,
        _attr_server_log_level="info",
    )
    controller = matter_controller(logger, fhemdev)
    controller.hash = {"NAME": "testmatter"}
    controller.run_command = mocker.AsyncMock(return_value={"node_id": 3})
    readings = mock_fhem.readings

    # no adapter: clear message, nothing is paired
    await controller.commission("MT:ABC", network_only=False)
    assert "no Bluetooth adapter found" in readings["testmatter"]["pairing"]
    controller.run_command.assert_not_called()

    # adapter found but Node.js lacks rights: attribute set, fix shown
    mocker.patch.object(system_check, "bluetooth_adapters", return_value=[1, 2])
    lacking = system_check.Problem("Node.js has no rights.", "sudo setcap ...")
    mocker.patch.object(system_check, "bluetooth_problems", return_value=[lacking])
    await controller.commission("MT:ABC", network_only=False)
    assert mock_fhem.command_attr == ["testmatter bluetooth_adapter 1"]
    assert "sudo setcap" in readings["testmatter"]["pairing"]
    controller.run_command.assert_not_called()

    # all fine: restarts the server with Bluetooth, pairs, restarts it
    # without Bluetooth
    from fhempy.lib.core import hci_claims

    mocker.patch.object(system_check, "bluetooth_problems", return_value=[])
    mocker.patch.object(controller, "create_devices_for_node", mocker.AsyncMock())

    async def set_attr(hash, attrdef):
        mock_fhem.command_attr.append(attrdef)
        fhemdev._attr_bluetooth_adapter = attrdef.split()[-1]

    mocker.patch("fhempy.lib.fhem.CommandAttr", set_attr)
    restarts = []

    async def restart_server():
        restarts.append(controller._pairing_adapter)
        controller._started_with = controller.server_settings()
        controller.client = mocker.Mock(connected=True)

    controller.restart_server = restart_server
    during = []

    async def pairing(*args, **kwargs):
        during.append((controller.server_settings()[1], hci_claims.is_claimed(1)))
        return {"node_id": 3}

    controller.run_command = mocker.AsyncMock(side_effect=pairing)
    fhemdev._attr_bluetooth_adapter = ""
    await controller.commission("MT:ABC", network_only=False)
    assert readings["testmatter"]["pairing"] == "successful, node 3"
    assert controller.run_command.call_args.kwargs["network_only"] is False
    assert during == [(1, True)]
    assert restarts == [1, None]
    assert controller.server_settings()[1] is None
    assert not hci_claims.is_claimed(1)

    # attribute set: no detection anymore
    detect = mocker.patch.object(system_check, "bluetooth_adapters")
    await controller.commission("MT:ABC", network_only=False)
    detect.assert_not_called()


@pytest.mark.asyncio
async def test_firmware_update(mocker):
    mock_fhem.mock_module(mocker)
    notify._pending.clear()
    from fhempy.lib.matter.device import matter_device

    node = light_node(node_id=6)
    node["attributes"].update({"0/40/9": 15, "0/42/2": 1, "0/42/3": None})
    controller = mocker.Mock()
    controller.nodes = {6: node}
    update = {"software_version": 26, "software_version_string": "1.0.26"}
    controller.run_command = mocker.AsyncMock(return_value=update)
    fhemdev = mocker.Mock()
    fhemdev._attr_rawReadings = 0
    fhemdev._conf_set = {}
    fhemdev.set_set_config = mocker.AsyncMock()
    tasks = []
    fhemdev.create_async_task = lambda coro: tasks.append(asyncio.ensure_future(coro))
    device = matter_device(logger, fhemdev)
    device.hash = {"NAME": "testota"}
    device.node_id = 6
    device.controller = controller
    mock_fhem.readings.pop("testota", None)
    await device.node_updated()
    sets = fhemdev.set_set_config.call_args[0][0]
    assert "update_firmware" in sets and "check_firmware_update" in sets

    await device.check_firmware()
    controller.run_command.assert_called_with(
        "check_node_update", node_id=6, timeout=120
    )
    assert mock_fhem.readings["testota"]["firmware_update"] == "1.0.26 available"
    item = notify.pending()["testota:firmware"]
    assert item["title"]["EN"] == "Firmware 1.0.26 for testota"
    assert item["actions"][0]["cmd"] == "set testota update_firmware"
    assert item["revision"] == "1.0.26"

    await device.update_firmware()
    controller.run_command.assert_called_with(
        "update_node", node_id=6, software_version=26, timeout=300
    )
    assert notify.pending()["testota:firmware"]["progress"] is True
    node["attributes"]["0/42/2"] = 4
    node["attributes"]["0/42/3"] = 40
    await device.attribute_updated("0/42/3", 40)
    assert mock_fhem.readings["testota"]["firmware_update"] == "downloading 40%"

    # finished: new version, the server still answers with the cached update
    node["attributes"]["0/40/9"] = 26
    node["attributes"]["0/42/2"] = 1
    await device.attribute_updated("0/42/2", 1)
    await asyncio.gather(*tasks)
    assert mock_fhem.readings["testota"]["firmware_update"] == "up to date"
    assert device.available_firmware is None
    assert notify.pending()["testota:firmware"] is None

    # bridged devices are updated by their bridge
    device.endpoint = 1
    assert not device.supports_firmware_update()


def test_thread_ext_address():
    # matter.js: int64 as number, octet strings as base64
    assert clusters.ext_address(0x1A2B3C4D5E6F7081) == 0x1A2B3C4D5E6F7081
    assert clusters.ext_address("1885667171979194497") == 0x1A2B3C4D5E6F7081
    assert clusters.ext_address("Gis8TV5vcIE=") == 0x1A2B3C4D5E6F7081
    assert clusters.ext_address("AAECAwQF") is None  # 6 bytes: MAC, not Thread
    assert clusters.ext_address(None) is None
    assert clusters.ext_address(True) is None
    assert clusters.ext_address("not base64!") is None

    assert clusters.node_ext_address({"0/53/63": 5}) == 5
    interfaces = [
        {"0": "wlan0", "4": "AAECAwQF", "7": 1},
        {"name": "thread0", "hardwareAddress": "Gis8TV5vcIE=", "type": 4},
    ]
    assert clusters.node_ext_address({"0/51/0": interfaces}) == 0x1A2B3C4D5E6F7081
    assert clusters.node_ext_address({"0/51/0": interfaces[:1]}) is None
    assert clusters.node_ext_address({}) is None


def test_thread_neighbor_list():
    names = {1: "Kitchen plug"}
    neighbors = [
        {"0": 2, "6": -80, "13": True},
        {"extAddress": 1, "averageRssi": -48, "isChild": False},
        {"0": 0xABC, "7": -60, "13": False},
        {"0": 3},
    ]
    assert clusters.thread_neighbor_list(neighbors, names) == (
        "Kitchen plug (router, -48 dBm), 0000000000000abc (router, -60 dBm), "
        "0000000000000002 (child, -80 dBm), 0000000000000003 (router)"
    )
    assert clusters.thread_neighbor_list([], names) == "none"
    assert clusters.thread_neighbor_list(None, names) is None


@pytest.mark.asyncio
async def test_thread_neighbor_list_reading(mocker):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.matter.device import matter_device

    def thread_node(node_id, address, neighbors):
        node = light_node(node_id=node_id)
        node["attributes"].update(
            {"0/53/1": 5, "0/53/63": address, "0/53/7": neighbors}
        )
        return node

    plug = thread_node(10, 100, [{"0": 200, "6": -50, "13": False}])
    sensor = thread_node(11, 200, [{"0": 100, "6": -55, "13": False}])
    controller = mocker.Mock()
    controller.nodes = {10: plug, 11: sensor}
    controller.devices = []
    devices = {}
    for node_id, name in ((10, "matter_10"), (11, "matter_11")):
        fhemdev = mocker.Mock()
        fhemdev._attr_rawReadings = 0
        fhemdev._conf_set = {}
        fhemdev.set_set_config = mocker.AsyncMock()
        device = matter_device(logger, fhemdev)
        device.hash = {"NAME": name}
        device.node_id = node_id
        device.controller = controller
        controller.devices.append(device)
        devices[node_id] = device
        mock_fhem.readings.pop(name, None)
    mock_fhem.attributes.setdefault("matter_11", {})["alias"] = "Hallway sensor"

    await devices[10].node_updated()
    readings = mock_fhem.readings["matter_10"]
    assert readings["thread_neighbors"] == 1
    assert readings["thread_neighbor_list"] == "Hallway sensor (router, -50 dBm)"

    await devices[11].node_updated()
    assert (
        mock_fhem.readings["matter_11"]["thread_neighbor_list"]
        == "matter_10 (router, -55 dBm)"
    )

    neighbors = [{"0": 200, "6": -61, "13": False}, {"0": 300, "6": -70, "13": True}]
    plug["attributes"]["0/53/7"] = neighbors
    await devices[10].attribute_updated("0/53/7", neighbors)
    assert readings["thread_neighbor_list"] == (
        "Hallway sensor (router, -61 dBm), 000000000000012c (child, -70 dBm)"
    )
    mock_fhem.attributes["matter_11"].pop("alias")


@pytest.mark.asyncio
async def test_server_runs_without_bluetooth_outside_pairing(mocker):
    """attr bluetooth_adapter only selects the adapter for pair_new_device,
    the server resets the adapter when it starts with Bluetooth"""
    mock_fhem.mock_module(mocker)
    fhemdev = mocker.Mock(
        _attr_bluetooth_adapter="0",
        _attr_primary_interface="",
        _attr_port=5580,
        _attr_test_dcl=0,
        _attr_time_sync=1,
        _attr_server_log_level="info",
    )
    controller = matter_controller(logger, fhemdev)
    assert controller.server_settings()[1] is None
    controller.proc = object()
    controller._started_with = controller.server_settings()
    controller.fhemdev.create_async_task = mocker.Mock()
    fhemdev._attr_bluetooth_adapter = "1"
    await controller._settings_changed({})
    controller.fhemdev.create_async_task.assert_not_called()


@pytest.mark.asyncio
async def test_failed_bluetooth_start_frees_adapter(mocker):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.core import hci_claims

    fhemdev = mocker.Mock(
        _attr_bluetooth_adapter="0", _attr_primary_interface="", _attr_port=5580
    )
    controller = matter_controller(logger, fhemdev)
    controller.hash = {"NAME": "testmatter"}
    mocker.patch.object(system_check, "bluetooth_problems", return_value=[])
    controller.restart_server = mocker.AsyncMock()
    controller.wait_for_server = mocker.AsyncMock(return_value=False)
    controller.run_command = mocker.AsyncMock()
    await controller.commission("MT:ABC", network_only=False)
    controller.run_command.assert_not_called()
    assert "didn't start with Bluetooth" in mock_fhem.readings["testmatter"]["pairing"]
    assert controller.restart_server.await_count == 2
    assert not hci_claims.is_claimed(0)


@pytest.mark.asyncio
async def test_refresh_of_unreachable_device_sets_last_error(mocker):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.matter.device import matter_device

    controller = mocker.Mock()
    controller.run_command = mocker.AsyncMock(
        side_effect=MatterServerError(0, "Operation aborted")
    )
    fhemdev = mocker.Mock()
    tasks = []
    fhemdev.create_async_task = lambda coro: tasks.append(asyncio.ensure_future(coro))
    device = matter_device(logger, fhemdev)
    device.hash = {"NAME": "testrefresh"}
    device.node_id = 7
    device.controller = controller
    mock_fhem.readings.pop("testrefresh", None)

    await device.set_matter_refresh(device.hash, {})
    await asyncio.gather(*tasks)
    controller.run_command.assert_called_with("interview_node", node_id=7, timeout=300)
    assert mock_fhem.readings["testrefresh"]["lastError"] == "Operation aborted"

    controller.run_command.side_effect = None
    await device.refresh()
    assert mock_fhem.readings["testrefresh"]["lastError"] == "none"


@pytest.mark.asyncio
async def test_reset_energy(mocker):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.matter.device import matter_device

    fhemdev = mocker.Mock(_attr_rawReadings=0, _conf_set={})
    fhemdev.set_set_config = mocker.AsyncMock()
    device = matter_device(logger, fhemdev)
    device.hash = {"NAME": "testenergy"}
    mock_fhem.readings.pop("testenergy", None)
    attrs = {"1/6/0": True, "1/145/1": {"0": 1250000000}}
    device.model = clusters.DeviceModel(attrs, [1])
    await device.update_set_config()
    assert "resetEnergy" in fhemdev.set_set_config.call_args.args[0]

    assert "No energy" in await device.set_reset_energy(device.hash, {})
    await device.attribute_updated("1/145/1", {"0": 1250000000})
    assert mock_fhem.readings["testenergy"]["energy"] == 1250
    assert "energy_total" not in mock_fhem.readings["testenergy"]

    assert await device.set_reset_energy(device.hash, {}) == ""
    assert mock_fhem.readings["testenergy"]["energy"] == 0
    assert mock_fhem.readings["testenergy"]["energy_at_reset"] == 1250
    await device.attribute_updated("1/145/1", {"0": 1251500000})
    assert mock_fhem.readings["testenergy"]["energy"] == 1.5
    assert mock_fhem.readings["testenergy"]["energy_total"] == 1251.5

    # after a restart the offset comes from the reading (statefile)
    device = matter_device(logger, fhemdev)
    device.hash = {"NAME": "testenergy"}
    device.model = clusters.DeviceModel(attrs, [1])
    await device.attribute_updated("1/145/1", {"0": 1252000000})
    assert mock_fhem.readings["testenergy"]["energy"] == 2

    # the counter of the device starts again: offset cleared
    await device.attribute_updated("1/145/1", {"0": 3000000})
    assert mock_fhem.readings["testenergy"]["energy"] == 3
    assert mock_fhem.readings["testenergy"]["energy_at_reset"] == 0
