import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies


@pytest.mark.asyncio
async def test_unreachable_machine_is_a_warning_and_retried(mocker, caplog):
    """A switched off machine was logged as several errors (pygatt connect
    timeout, get_info, discover sensors) at every update"""
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("nespresso_ble")

    from pygatt.exceptions import NotConnectedError

    from fhempy.lib.nespresso_ble import nespresso_ble as module
    from fhempy.lib.nespresso_ble.nespresso import NespressoDetect

    detect = NespressoDetect("00", "AA:BB:CC:DD:EE:FF")
    detect.set_keep_connected(True)
    detect.adapter = mocker.Mock()
    detect.adapter.connect.side_effect = NotConnectedError("Timed out connecting")
    get_sensors = mocker.spy(detect, "get_sensors")

    device = module.nespresso_ble(logging.getLogger("nespresso_ble"))
    device.hash = {"NAME": "nespresso"}
    device.nespressodetect = detect
    with caplog.at_level(logging.DEBUG):
        await device.update_status()
        await device.update_status()
    # get_info failed: no second 20s connect attempt for the sensors
    assert get_sensors.call_count == 0
    assert detect.adapter.connect.call_count == 2
    assert [r.levelname for r in caplog.records if r.levelno >= logging.WARNING] == [
        "WARNING"
    ]
    assert "not reachable" in caplog.text

    # reachable again
    dev = mocker.Mock()
    dev.char_read.return_value = b"Nespresso"
    dev.discover_characteristics.return_value = {}
    detect.adapter.connect.side_effect = None
    detect.adapter.connect.return_value = dev
    caplog.clear()
    with caplog.at_level(logging.INFO):
        await device.update_status()
    assert "Works again" in caplog.text
    assert device.device_info["AA:BB:CC:DD:EE:FF"].device_name == "Nespresso"
