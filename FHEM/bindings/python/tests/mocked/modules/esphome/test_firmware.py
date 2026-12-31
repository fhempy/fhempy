import asyncio
import json
import logging

import pytest
from aiohttp import web
from tests.utils import mock_fhem

from fhempy.lib.core import notify


def devices(deployed):
    return {
        "configured": [
            {
                "name": "kitchen",
                "friendly_name": "Kitchen light",
                "configuration": "kitchen.yaml",
                "deployed_version": deployed,
                "current_version": "2026.10.2",
            },
            {
                "name": "garage",
                "friendly_name": "",
                "configuration": "garage.yaml",
                "deployed_version": "2026.10.2",
                "current_version": "2026.10.2",
            },
            {
                # never seen online: unknown version
                "name": "new",
                "configuration": "new.yaml",
                "deployed_version": "",
                "current_version": "2026.10.2",
            },
        ],
        "importable": [],
    }


def test_versions():
    from fhempy.lib.esphome import firmware

    assert firmware.is_older("2026.9.3", "2026.10.2")
    assert firmware.is_older("2026.10.0b1", "2026.10.0")
    assert not firmware.is_older("2026.10.0", "2026.10.0b1")
    assert not firmware.is_older("2026.10.2", "2026.10.2")
    # a newer dev build is no reason to flash again
    assert not firmware.is_older("2026.11.0-dev", "2026.10.2")
    assert not firmware.is_older("", "2026.10.2")
    found = firmware.outdated(devices("2026.9.3"))
    assert found == [
        {
            "name": "kitchen",
            "label": "Kitchen light",
            "configuration": "kitchen.yaml",
            "deployed": "2026.9.3",
            "current": "2026.10.2",
        }
    ]


@pytest.mark.asyncio
async def test_outdated_firmware_in_notification_center(mocker):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.esphome import esphome as esphome_module
    from fhempy.lib.esphome.esphome import esphome

    state = {"deployed": "2026.9.3", "uploads": []}

    async def get_devices(request):
        return web.json_response(devices(state["deployed"]))

    async def upload(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for msg in ws:
            data = json.loads(msg.data)
            state["uploads"].append((data["configuration"], data["port"]))
            await ws.send_json({"event": "line", "data": "INFO Successfully uploaded"})
            state["deployed"] = "2026.10.2"
            await ws.send_json({"event": "exit", "code": 0})
            break
        return ws

    app = web.Application()
    app.router.add_get("/devices", get_devices)
    app.router.add_get("/upload", upload)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    mocker.patch.object(esphome_module, "UPDATE_SETTLE", 0)

    sent = []

    async def listener(command):
        sent.append(command.split(" ")[0])

    notify._pending.clear()
    notify.register(listener)
    try:
        device = esphome(logging.getLogger(__name__))
        device.hash = {"NAME": "esp", "FHEMPYTYPE": "esphome"}
        device._attr_port_dashboard = str(port)
        assert await device.check_firmware() is None
        assert mock_fhem.readings["esp"]["firmware_outdated"] == "kitchen"
        item = notify.pending()["esp:firmware"]
        assert item["title"]["EN"] == "ESPHome 2026.10.2: 1 device with older firmware"
        assert item["message"] == "- Kitchen light: 2026.9.3 → 2026.10.2"
        assert item["actions"][0]["cmd"] == "set esp update_firmware"
        await device.check_firmware()
        assert sent == ["publish"]

        await device.update_firmware()
        assert state["uploads"] == [("kitchen.yaml", "OTA")]
        assert notify.pending()["esp:firmware"] is None
        assert mock_fhem.readings["esp"]["firmware_outdated"] == "none"
        # progress, then withdrawn
        assert sent == ["publish", "publish", "withdraw"]
    finally:
        notify.unregister(listener)
        await runner.cleanup()


@pytest.mark.asyncio
async def test_dashboard_not_running(mocker):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.esphome.esphome import esphome

    device = esphome(logging.getLogger(__name__))
    device.hash = {"NAME": "esp2", "FHEMPYTYPE": "esphome"}
    device._attr_port_dashboard = "1"
    assert await device.check_firmware()
    await asyncio.sleep(0)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "first,weblink,shown,links",
    [
        (True, False, True, 0),
        (True, False, False, 1),
        # an older installation keeps its weblink, nothing is defined unasked
        (True, True, False, 0),
        (False, False, False, 0),
    ],
)
async def test_page_or_weblink(mocker, first, weblink, shown, links):
    from fhempy.lib.esphome import esphome as module

    device = module.esphome(logging.getLogger(__name__))
    device.hash = {"NAME": "esp"}
    device._attr_port_dashboard = 6052
    mocker.patch("fhempy.lib.fhem.checkIfDeviceExists", return_value=weblink)
    show = mocker.patch.object(module.web_ui, "show", return_value=shown)
    create = mocker.patch.object(device, "create_weblink", mocker.AsyncMock())
    await device.show_page(first)
    show.assert_awaited_once_with(device.hash, 6052, create=bool(first and not weblink))
    assert create.await_count == links
