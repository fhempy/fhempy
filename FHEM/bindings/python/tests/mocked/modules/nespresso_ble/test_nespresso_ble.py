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


@pytest.mark.asyncio
async def test_unreachable_machine_reconnects_on_advertisement(mocker):
    """While the machine is off the loop backs off (no 20s connect attempt
    every 5 minutes) and connects as soon as the shared Bluetooth scan
    receives an advertisement of it."""
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("nespresso_ble")

    import asyncio

    from fhempy.lib.core import ble_scanner
    from fhempy.lib.nespresso_ble import nespresso_ble as module

    scanner = mocker.Mock()
    mocker.patch.object(ble_scanner.BleScanner, "get_instance", return_value=scanner)

    device = module.nespresso_ble(logging.getLogger("nespresso_ble_adv"))
    device.hash = {"NAME": "nespresso"}
    device.mac = "aa:bb:cc:dd:ee:ff"
    device.nespressodetect = mocker.Mock()
    updates = []

    async def update_status():
        updates.append(1)
        try:
            raise TimeoutError("Timed out connecting")
        except TimeoutError:
            device._errors.failed("Coffee machine not reachable")

    device.update_status = update_status
    task = asyncio.ensure_future(device.update_status_task())
    await asyncio.sleep(0.05)
    assert updates == [1]
    # first retry after 30s at the earliest, not right away
    assert device._errors.retry_delay(module.UPDATE_INTERVAL) >= 27
    scanner.add_callback.assert_called_once_with(device._advertisement, proxies=False)

    # another device: nothing happens
    other = mocker.Mock(address="11:22:33:44:55:66")
    device._advertisement(other, None)
    await asyncio.sleep(0.05)
    assert updates == [1]

    # the machine advertises: connect right away
    machine = mocker.Mock(address="AA:BB:CC:DD:EE:FF")
    device._advertisement(machine, None)
    await asyncio.sleep(0.05)
    assert updates == [1, 1]
    # still off: it keeps watching, but an advertising machine which refuses
    # the connection is not retried with every advertisement
    scanner.remove_callback.assert_not_called()
    for _ in range(5):
        device._advertisement(machine, None)
        await asyncio.sleep(0.01)
    assert updates == [1, 1]

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    scanner.add_callback.assert_called_once()
    scanner.remove_callback.assert_called_once_with(device._advertisement)
