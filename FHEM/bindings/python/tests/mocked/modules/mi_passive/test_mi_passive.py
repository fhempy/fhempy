import asyncio
import logging

import pytest
import pytest_asyncio
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

logger = logging.getLogger(__name__)

MAC = "AA:BB:CC:DD:EE:FF"


def _mibeacon(mac, product_id, objects, counter=1):
    """Raw HCI LE advertising report with Xiaomi MiBeacon service data
    (unencrypted, version 2, MAC and object included)."""
    frame = bytes([0x50, 0x20]) + product_id.to_bytes(2, "little")
    frame += bytes([counter]) + bytes.fromhex(mac.replace(":", ""))[::-1]
    for obj_id, value in objects:
        frame += obj_id.to_bytes(2, "little") + bytes([len(value)]) + value
    service_data = bytes([0x95, 0xFE]) + frame
    payload = bytes([0x02, 0x01, 0x06])
    payload += bytes([len(service_data) + 1, 0x16]) + service_data
    body = (
        bytes([0x02, 0x01, 0x00, 0x00])
        + bytes.fromhex(mac.replace(":", ""))[::-1]
        + bytes([len(payload)])
        + payload
        + bytes([(-70) & 0xFF])
    )
    return bytes([0x04, 0x3E, len(body)]) + body


@pytest.mark.asyncio
async def test_parser_mi_temp_advertisement():
    """MJ_HT_V1 sends temperature, humidity and battery in advertisements."""
    await check_and_install_dependencies("mitemp")
    from fhempy.lib.ble_monitor.parser import FhempyBleParser

    parser = FhempyBleParser()
    th = (215).to_bytes(2, "little") + (456).to_bytes(2, "little")
    sensor, _ = parser.parse_raw_data(_mibeacon(MAC, 0x01AA, [(0x100D, th)]))
    assert sensor["type"] == "LYWSDCGQ"
    assert sensor["temperature"] == 21.5
    assert sensor["humidity"] == 45.6
    sensor, _ = parser.parse_raw_data(
        _mibeacon(MAC, 0x01AA, [(0x100A, bytes([87]))], counter=2)
    )
    assert sensor["battery"] == 87


@pytest.mark.asyncio
async def test_parser_mi_flora_advertisement():
    await check_and_install_dependencies("miflora")
    from fhempy.lib.ble_monitor.parser import FhempyBleParser

    parser = FhempyBleParser()
    values = {}
    objects = [
        (0x1004, (234).to_bytes(2, "little")),
        (0x1007, (1234).to_bytes(3, "little")),
        (0x1008, bytes([41])),
        (0x1009, (350).to_bytes(2, "little")),
    ]
    for counter, obj in enumerate(objects):
        sensor, _ = parser.parse_raw_data(
            _mibeacon(MAC, 0x0098, [obj], counter=counter + 1)
        )
        assert sensor["type"] == "HHCCJCY01"
        values.update(sensor)
    assert values["temperature"] == 23.4
    assert values["illuminance"] == 1234
    assert values["moisture"] == 41
    assert values["conductivity"] == 350


@pytest_asyncio.fixture
async def monitor(mocker):
    await check_and_install_dependencies("miflora")
    from fhempy.lib.ble_monitor import blemonitor

    class FakeThread:
        def __init__(self, logger, config, dataqueue):
            self.config = config

        def start(self):
            pass

        def is_alive(self):
            return False

    mocker.patch.object(blemonitor, "HCIdump", FakeThread)
    mocker.patch.object(blemonitor, "RESTART_DELAY", 0.01)
    mocker.patch.object(blemonitor.BLEmonitor, "_attach_shared")
    instance = blemonitor.BLEmonitor(logging.getLogger("test"))
    mocker.patch.object(
        blemonitor.BLEmonitor, "getInstance", staticmethod(lambda logger: instance)
    )
    yield instance
    instance.task_measuring.cancel()
    instance.task_tracker.cancel()


def _readings(name):
    return mock_fhem.readings.get(name, {})


@pytest.mark.asyncio
async def test_mitemp_readings_from_shared_scan(mocker, monitor):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.mitemp import mitemp as module

    device = module.mitemp(logger)
    hash = {"NAME": "mi_temp", "FHEMPYTYPE": "mitemp"}
    await device.Define(hash, ["mi_temp", "fhempy", "mitemp", MAC.lower()], {})
    assert hash["MAC"] == MAC
    # registered at the shared scan, no own scan or connection
    assert monitor.fhem_devices["aabbccddeeff"] == [device]
    assert device.scan() == "shared"
    assert device.hci() == 0

    await device.received_data(
        {
            "type": "LYWSDCGQ",
            "mac": "AABBCCDDEEFF",
            "rssi": -70,
            "temperature": 21.5,
            "humidity": 45.6,
        }
    )
    readings = _readings("mi_temp")
    assert readings["temperature"] == 21.5
    assert readings["humidity"] == 45.6
    assert readings["state"] == "online"
    assert readings["presence"] == "online"

    # within update_interval only collected, written in the next window
    await device.received_data({"temperature": 22.0, "battery": 87})
    assert _readings("mi_temp")["temperature"] == 21.5
    device._last_flush = None
    await device.received_data({"humidity": 50.0})
    readings = _readings("mi_temp")
    assert readings["temperature"] == 22.0
    assert readings["battery"] == 87
    assert readings["humidity"] == 50.0

    await device.Undefine(hash)
    assert monitor.fhem_devices["aabbccddeeff"] == []


@pytest.mark.asyncio
async def test_offline_without_advertisements(mocker, monitor):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.ble_monitor import passive_sensor
    from fhempy.lib.mitemp import mitemp as module

    mocker.patch.object(passive_sensor, "OFFLINE_MIN", 0.05)
    device = module.mitemp(logger)
    device.offline_after = lambda: 0.05
    hash = {"NAME": "mi_off", "FHEMPYTYPE": "mitemp"}
    await device.Define(hash, ["mi_off", "fhempy", "mitemp", MAC], {})
    await device.received_data({"temperature": 20.0})
    assert _readings("mi_off")["presence"] == "online"
    await asyncio.sleep(0.2)
    assert _readings("mi_off")["presence"] == "offline"
    assert _readings("mi_off")["state"] == "offline"
    await device.Undefine(hash)


@pytest.mark.asyncio
async def test_invalid_mac(mocker, monitor):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.mitemp import mitemp as module

    device = module.mitemp(logger)
    hash = {"NAME": "mi_bad", "FHEMPYTYPE": "mitemp"}
    ret = await device.Define(hash, ["mi_bad", "fhempy", "mitemp", "xyz"], {})
    assert ret.startswith("Usage")
    assert not monitor.fhem_devices


@pytest.mark.asyncio
async def test_miflora_readings_and_battery(mocker, monitor):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.miflora import miflora as module

    conn = mocker.Mock()
    conn.connect_once = mocker.AsyncMock()
    conn.disconnect = mocker.AsyncMock()
    conn.is_connected = True
    conn.client.read_gatt_char = mocker.AsyncMock(
        return_value=bytearray(b"\x63\x13" + b"3.2.2")
    )
    bt = mocker.patch.object(module.bluetoothle, "BluetoothLE", return_value=conn)

    device = module.miflora(logger)
    hash = {"NAME": "mi_plant", "FHEMPYTYPE": "miflora"}
    await device.Define(hash, ["mi_plant", "fhempy", "miflora", MAC], {})
    await device.received_data(
        {
            "type": "HHCCJCY01",
            "temperature": 23.4,
            "illuminance": 1234,
            "light": 0,
            "moisture": 41,
            "conductivity": 350,
        }
    )
    await asyncio.wait_for(device._battery_task, 2)
    readings = _readings("mi_plant")
    # old reading names stay
    assert readings["temperature"] == 23.4
    assert readings["light"] == 1234
    assert readings["moisture"] == 41
    assert readings["fertility"] == 350
    assert readings["battery"] == 99
    assert readings["firmware"] == "3.2.2"
    conn.client.read_gatt_char.assert_awaited_once_with(module.BATTERY_FIRMWARE_UUID)
    # best signal, also via proxies
    assert bt.call_args.kwargs["adapter"] is None
    conn.disconnect.assert_awaited()

    # battery is read once a day, not with every advertisement
    await device.received_data({"temperature": 23.5})
    assert device._battery_task.done()
    assert conn.connect_once.await_count == 1

    await device.Undefine(hash)


@pytest.mark.asyncio
async def test_miflora_manual_update(mocker, monitor):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.miflora import miflora as module

    device = module.miflora(logger)
    hash = {"NAME": "mi_manual", "FHEMPYTYPE": "miflora"}
    await device.Define(hash, ["mi_manual", "fhempy", "miflora", MAC], {})
    device._attr_poll_type = "manual"
    device._attr_battery_interval = 0
    await device.received_data({"moisture": 30})
    assert "moisture" not in _readings("mi_manual")
    await device.set_update(hash, {})
    assert _readings("mi_manual")["moisture"] == 30
    await device.Undefine(hash)


def test_parse_battery_firmware():
    from fhempy.lib.miflora.miflora import parse_battery_firmware

    assert parse_battery_firmware(b"\x50\x10" + b"3.3.5\x00\x00") == (80, "3.3.5")
