import logging
from types import SimpleNamespace

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

NAME = "testtuyaclouddev"

SPEC = {
    "success": True,
    "result": {
        "functions": [{"code": "switch_1", "type": "Boolean", "values": "{}"}],
        "status": [{"code": "switch_1", "type": "Boolean", "values": "{}"}],
    },
}
INFO = {
    "success": True,
    "result": {"category": "cz", "product_id": "abc", "online": True},
}
STATUS = {"success": True, "result": [{"code": "switch_1", "value": True}]}


async def create_device(mocker, manager):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_cloud")
    from fhempy.lib.tuya_cloud import tuya_cloud_device

    mock_fhem.readings.pop(NAME, None)
    fhemdev = mocker.MagicMock()
    fhemdev.hash = {"NAME": NAME, "FHEMPYTYPE": "tuya_cloud"}
    dev = tuya_cloud_device.tuya_cloud_device(logging.getLogger(__name__), fhemdev)
    dev._t_deviceid = "dev1"
    dev._t_setupdev = "setup"
    dev.default_code = None
    dev.energy = 0
    dev.last_energy_ts = None
    dev.last_energy_value = 0
    setup = mocker.MagicMock()
    setup.ready = True
    setup.device_manager = manager

    async def send_commands(deviceid, commands):
        return manager.send_commands(deviceid, commands)

    setup.send_commands = send_commands
    dev.tuyaiot = setup
    sleeps = []

    async def no_sleep(delay):
        sleeps.append(delay)

    mocker.patch.object(tuya_cloud_device.asyncio, "sleep", no_sleep)
    mocker.patch.object(dev, "_generate_set", mocker.AsyncMock())
    return dev, sleeps


@pytest.mark.asyncio
async def test_failed_load_after_restart_is_retried(mocker):
    import requests

    manager = mocker.MagicMock()
    manager.get_device_specification.return_value = SPEC
    # 1st attempt: network error, 2nd: status refused, 3rd works
    manager.get_device_info.side_effect = [
        requests.exceptions.ConnectionError("reset by peer"),
        INFO,
        INFO,
    ]
    manager.get_device_status.side_effect = [
        {"success": False, "code": 1010, "msg": "token invalid"},
        STATUS,
    ]
    dev, sleeps = await create_device(mocker, manager)

    await dev._init_device()

    assert len(sleeps) == 2
    assert dev._t_status == STATUS["result"]
    assert mock_fhem.readings[NAME]["switch_1"] == "on"
    assert mock_fhem.readings[NAME]["online"] == "on"
    dev._generate_set.assert_awaited_once()


@pytest.mark.asyncio
async def test_refused_command_is_reported(mocker):
    manager = mocker.MagicMock()
    manager.send_commands.return_value = {
        "success": False,
        "code": 2001,
        "msg": "device is offline",
    }
    dev, _ = await create_device(mocker, manager)

    ret = await dev.set_boolean(
        dev.hash, {"cmd": "on", "function_param": {"code": "switch_1"}}
    )

    assert "device is offline" in ret
    manager.send_commands.return_value = {"success": True, "result": True}
    ret = await dev.set_boolean(
        dev.hash, {"cmd": "off", "function_param": {"code": "switch_1"}}
    )
    assert ret is None


@pytest.mark.asyncio
async def test_offline_event_sets_online_reading(mocker):
    dev, _ = await create_device(mocker, mocker.MagicMock())
    dev._t_specification = SPEC["result"]
    dev._t_info = INFO["result"]

    await dev.update(SimpleNamespace(online=False, status={"switch_1": False}))

    assert mock_fhem.readings[NAME]["online"] == "off"
    assert mock_fhem.readings[NAME]["switch_1"] == "off"


@pytest.mark.asyncio
async def test_only_changed_values_are_reported(mocker):
    dev, _ = await create_device(mocker, mocker.MagicMock())
    from fhempy.lib.tuya_cloud import tuya_cloud_device

    dev._t_specification = SPEC["result"]
    dev._t_info = INFO["result"]
    always = mocker.spy(tuya_cloud_device.fhem, "readingsBulkUpdate")
    changed = mocker.spy(tuya_cloud_device.fhem, "readingsBulkUpdateIfChanged")

    # the SDK keeps one dictionary per device and changes it in place
    device = SimpleNamespace(online=True, status={"switch_1": False, "mode": "a"})
    await dev.update(device)
    device.status["switch_1"] = True
    await dev.update(device)

    assert mock_fhem.readings[NAME]["switch_1"] == "on"
    assert changed.call_count == 4
    assert always.call_count == 0

    # nothing new: FHEM isn't asked at all
    await dev.update(device)
    assert changed.call_count == 4
