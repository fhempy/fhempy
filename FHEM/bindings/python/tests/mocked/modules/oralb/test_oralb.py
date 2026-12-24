import asyncio
import datetime
import logging
import time

import pytest
import pytest_asyncio
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

MAC = "24:7F:3C:12:34:56"
NAME = "toothbrush"


def adv(state=2, minutes=0, seconds=0, mode=0, progress=0, status=0, protocol=8):
    # protocol, model (iO), firmware, state, status, time, mode, progress,
    # sector timer, sectors
    return bytes([protocol, 49, 88, state, status, minutes, seconds, mode, progress, 0, 4])


# --- protocol ---


def test_parse_advertisement_while_brushing():
    from fhempy.lib.oralb import protocol

    values = protocol.parse_advertisement(
        adv(state=3, minutes=1, seconds=5, mode=4, progress=0x0A, status=0x80)
    )
    assert values["state"] == "running"
    assert values["brushing_time"] == 65
    assert values["mode"] == "intense"
    assert values["pressure"] == "high"
    assert values["sector"] == 2
    assert values["smiley"] == "standard"
    assert values["sectors"] == 4
    assert protocol.model_name(values["model"]) == "iO"


def test_parse_advertisement_idle_and_legacy():
    from fhempy.lib.oralb import protocol

    values = protocol.parse_advertisement(adv(state=4, mode=1, protocol=3))
    assert values["state"] == "charging"
    assert values["pressure"] == "none"
    assert values["sector"] == "none"
    assert values["mode"] == "daily_clean"
    assert protocol.parse_advertisement(b"\x00" * 11) is None
    assert protocol.parse_advertisement(b"\x01\x02") is None


def test_battery_formats():
    from fhempy.lib.oralb import protocol

    assert protocol.parse_battery(bytes([80]), 3) == {"battery": 80}
    data = bytes([64]) + (1800).to_bytes(2, "little") + (3900).to_bytes(2, "little")
    data += (-120).to_bytes(2, "little", signed=True) + bytes([25])
    assert protocol.parse_battery(data, 8) == {
        "battery": 64,
        "battery_runtime": 30,
        "battery_voltage": 3.9,
        "battery_temperature": 25,
    }
    # protocol 6: 0 means unknown
    assert protocol.parse_battery(bytes([50, 0, 0]), 6) == {"battery": 50}
    assert protocol.parse_battery(bytes([0xFF]), 8) == {}


def test_settings_round_trip():
    from fhempy.lib.oralb import protocol

    assert protocol.parse_modes(bytes([0, 1, 4, 0xFF, 0xFF])) == [0, 1, 4]
    assert protocol.build_modes([4, 0], bytes([0, 1, 4, 0xFF, 0xFF])) == bytes(
        [4, 0, 0xFF, 0xFF, 0xFF]
    )
    # off (7) isn't a brushing mode, it stays in the list of the brush
    assert protocol.build_modes([4], bytes([0, 1, 7, 0xFF])) == bytes(
        [4, 7, 0xFF, 0xFF]
    )
    with pytest.raises(ValueError):
        protocol.build_modes([4, 0, 1], bytes([0, 1, 7]))
    current = bytes([30, 30, 30, 30, 0, 0, 0, 0])
    assert protocol.parse_pacer(current) == [30, 30, 30, 30]
    assert protocol.build_pacer([40, 40, 40], current) == bytes(
        [40, 40, 40, 0, 0, 0, 0, 0]
    )
    assert protocol.split_brushing_time(150, 4) == [37, 37, 38, 38]
    with pytest.raises(ValueError):
        protocol.build_pacer([30] * 9, current)
    with pytest.raises(ValueError):
        protocol.split_brushing_time(600, 2)

    assert protocol.parse_ring_color(bytes.fromhex("B2091A00")) == "pink"
    assert protocol.parse_ring_color(bytes.fromhex("01020300")) == "#010203"
    assert protocol.build_ring_color("blue", bytes.fromhex("44CF6307")) == bytes.fromhex(
        "0F5BCC07"
    )
    assert protocol.build_ring_color("#A0B0C0", b"") == bytes.fromhex("A0B0C000")

    refill = bytes([0]) + (60).to_bytes(2, "little") + (3600).to_bytes(2, "little")
    assert protocol.parse_refill(refill) == {
        "brush_head_reminder": "on",
        "brush_head_days_left": 60,
        "brush_head_minutes_left": 60,
    }
    assert protocol.build_refill(protocol.REFILL_OFF, refill)[0] == 0xFF


def test_clock_and_session():
    from fhempy.lib.oralb import protocol

    now = datetime.datetime(2026, 12, 21, 7, 30, tzinfo=datetime.timezone.utc)
    assert protocol.parse_clock(protocol.build_clock(now)) == now
    assert protocol.build_timezone(datetime.timedelta(hours=1)) == bytes([4])
    assert protocol.build_timezone(datetime.timedelta(hours=-2)) == bytes([0xF8])

    start = int((now - protocol.CLOCK_EPOCH).total_seconds())
    data = start.to_bytes(4, "little")
    data += (17 | (1 << 13)).to_bytes(2, "little")  # session 17, user 1
    data += (120 | (4 << 13)).to_bytes(2, "little")  # target 120 s, 4 sectors
    data += (131).to_bytes(2, "little")  # duration
    data += (85).to_bytes(2, "little") + (20).to_bytes(2, "little")
    data += bytes([10, 30, 3, 1, 1, 2, 75, 0, 0])
    session = protocol.parse_session(data, 8)
    assert session == {
        "start": now,
        "id": 17,
        "target": 120,
        "sectors": 4,
        "duration": 131,
        "high_pressure": 8,
        "low_pressure": 2,
        "high_pressure_events": 3,
        "mode": "gum_care",
        "battery": 75,
    }
    assert protocol.parse_session(data, 6) is None
    assert protocol.parse_session(b"\xff" * 23, 8) is None
    assert protocol.parse_session(bytes(23), 8) is None


# --- module ---


class FakeCharacteristic:
    def __init__(self, uuid):
        self.uuid = uuid


class FakeService:
    def __init__(self, uuids):
        self.characteristics = [FakeCharacteristic(uuid) for uuid in uuids]


class FakeClient:
    def __init__(self, values, accept=True):
        self.values = dict(values)
        self.services = [FakeService(list(self.values))]
        self.writes = []
        self.accept = accept
        self.is_connected = True

    async def read_gatt_char(self, uuid):
        return bytearray(self.values[uuid])

    async def write_gatt_char(self, uuid, data, response=False):
        self.writes.append((uuid, bytes(data)))
        if self.accept and uuid in self.values:
            self.values[uuid] = bytes(data)


def brush_values():
    from fhempy.lib.oralb import protocol

    return {
        # other versions than in the advertisement (8, 88)
        protocol.MODEL_ID: bytes([49, 7, 82]),
        protocol.BATTERY: bytes([90]) + (2400).to_bytes(2, "little"),
        protocol.AVAILABLE_MODES: bytes([0, 1, 4, 7, 0xFF, 0xFF]),
        protocol.SESSION: bytes(23),
        protocol.PACER: bytes([30, 30, 30, 30, 0, 0, 0, 0]),
        protocol.RING_COLOR: bytes.fromhex("44CF6300"),
        protocol.REFILL: bytes([0, 30, 0, 0x10, 0x0E]),
        protocol.ACCESS_CONTROL: b"",
        protocol.CONTROL: b"",
    }


class FakeAdvertisement:
    def __init__(self, data, rssi=-60):
        self.manufacturer_data = {0x00DC: data}
        self.rssi = rssi


class FakeDevice:
    def __init__(self, address=MAC):
        self.address = address


@pytest_asyncio.fixture
async def module(mocker):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    await check_and_install_dependencies("oralb")
    from fhempy.lib.oralb import oralb

    scanner = mocker.MagicMock()
    mocker.patch.object(
        oralb.ble_scanner.BleScanner, "get_instance", return_value=scanner
    )
    mocker.patch.object(oralb, "READ_DELAY", 0)
    mocker.patch.object(oralb, "SESSION_END_DELAY", 0)
    device = oralb.oralb(logging.getLogger(__name__))
    hash = {"NAME": NAME, "FHEMPYTYPE": "oralb"}
    assert await device.Define(hash, [NAME, "fhempy", "oralb", MAC], {}) is None
    device._scanner_mock = scanner
    yield device
    await device.Undefine(hash)


async def settle():
    for _ in range(10):
        await asyncio.sleep(0)


def readings():
    return mock_fhem.readings[NAME]


def attach(module, mocker, client):
    """connect_once 'connects' the fake client."""

    async def connect_once(timeout, max_retries):
        module._conn._client = client

    mocker.patch.object(module._conn, "connect_once", side_effect=connect_once)

    async def disconnect():
        module._conn._client = None

    mocker.patch.object(module._conn, "disconnect", side_effect=disconnect)


@pytest.mark.asyncio
async def test_define_usage():
    await check_and_install_dependencies("oralb")
    from fhempy.lib.oralb import oralb

    device = oralb.oralb(logging.getLogger(__name__))
    hash = {"NAME": NAME, "FHEMPYTYPE": "oralb"}
    result = await device.Define(hash, ["x", "fhempy", "oralb", "nomac"], {})
    assert result.startswith("Usage:")


@pytest.mark.asyncio
async def test_live_values_without_connection(module, mocker):
    module._scanner_mock.add_callback.assert_called_once_with(module._advertisement)
    client = FakeClient(brush_values())
    attach(module, mocker, client)
    # everything read once, no connection while brushing
    module._read_due = False
    module._last_read = 1e12

    module._advertisement(FakeDevice("11:22:33:44:55:66"), FakeAdvertisement(adv()))
    module._advertisement(FakeDevice(MAC.lower()), FakeAdvertisement(adv(state=3)))
    await settle()
    assert readings()["state"] == "running"
    assert readings()["model"] == "iO"

    module._advertisement(
        FakeDevice(MAC), FakeAdvertisement(adv(state=3, minutes=2, seconds=1))
    )
    await settle()
    assert readings()["brushing_time"] == 121
    module._conn.connect_once.assert_not_called()

    # done (state 9 = off after the session): session counted, after
    # READ_DELAY battery/session/settings read
    module._advertisement(
        FakeDevice(MAC), FakeAdvertisement(adv(state=9, minutes=2, seconds=1))
    )
    await asyncio.sleep(0.01)
    await settle()
    await module._task
    assert readings()["state"] == "off"
    assert readings()["sessions_today"] == 1
    assert readings()["batteryPercent"] == 90
    assert (readings()["protocol"], readings()["firmware"]) == (8, 88)
    assert readings()["sector"] == "none"
    assert "last_session_start" not in readings()
    assert readings()["battery_runtime"] == 40
    assert readings()["brushing_modes"] == "daily_clean,sensitive,intense"
    assert readings()["pacer"] == "30,30,30,30"
    assert readings()["brushing_target"] == 120
    assert readings()["ring_color"] == "white"
    assert readings()["brush_head_days_left"] == 30
    assert module._conn._client is None
    # the unlock of newer firmware
    assert client.writes == [(module_protocol().ACCESS_CONTROL, b"MGS")]


def module_protocol():
    from fhempy.lib.oralb import protocol

    return protocol


@pytest.mark.asyncio
async def test_setting_waits_for_brush(module, mocker):
    protocol = module_protocol()
    client = FakeClient(brush_values())
    attach(module, mocker, client)

    assert await module.set_ring_color(module.hash, {"color": "pink"}) is None
    assert await module.set_brushing_time(
        module.hash, {"seconds": 150, "sectors": None}
    ) is None
    await settle()
    assert readings()["pending_settings"] == "ring_color pink, brushing_time 150 s"
    module._conn.connect_once.assert_not_called()

    module._advertisement(FakeDevice(MAC), FakeAdvertisement(adv(state=4)))
    await settle()
    await module._task
    assert client.values[protocol.RING_COLOR] == bytes.fromhex("B2091A00")
    assert client.values[protocol.PACER] == bytes([37, 37, 38, 38, 0, 0, 0, 0])
    assert readings()["pending_settings"] == "none"
    assert readings()["last_setting"] == "brushing_time 150 s: ok"
    assert readings()["ring_color"] == "pink"
    assert readings()["brushing_target"] == 150


@pytest.mark.asyncio
async def test_setting_not_accepted(module, mocker):
    protocol = module_protocol()
    client = FakeClient(brush_values(), accept=False)
    attach(module, mocker, client)
    module._last_seen = time.monotonic()

    await module.set_brushing_modes(module.hash, {"modes": [4, 0]})
    await settle()
    await module._task
    assert readings()["last_setting"] == "brushing_modes intense,daily_clean: " + (
        "not accepted by the brush"
    )
    # plain write, then with the selector of older firmware
    assert (protocol.CONTROL, bytes([0x29])) in client.writes
    assert readings()["brushing_modes"] == "daily_clean,sensitive,intense"


@pytest.mark.asyncio
async def test_set_validation(module):
    from fhempy.lib import utils

    result = await utils.handle_set(
        module._conf_set, module, module.hash, [NAME, "brushing_modes", "dance"], {}
    )
    assert "unknown mode" in result
    result = await utils.handle_set(
        module._conf_set, module, module.hash, [NAME, "pacer", "30,0"], {}
    )
    assert "Invalid value" in result
    result = await utils.handle_set(
        module._conf_set, module, module.hash, [NAME, "ring_color", "Blue"], {}
    )
    assert result is None
    assert module._pending["ring_color"][0] == "blue"


def test_discovery_offers_oralb_only():
    from fhempy.lib.autodiscovery import catalog

    entries = catalog.load()
    found = list(
        catalog.match_ble(entries, "Oral-B Toothbrush", {220: adv()}, set(), -70)
    )
    assert [entry["module"] for entry, _ in found] == ["oralb"]


@pytest.mark.asyncio
async def test_short_stop_is_the_same_session(module, mocker):
    client = FakeClient(brush_values())
    attach(module, mocker, client)
    module._attr_read_after_brushing = "off"
    for state, seconds in ((3, 40), (9, 40), (3, 41), (3, 90), (2, 90)):
        module._advertisement(
            FakeDevice(MAC), FakeAdvertisement(adv(state=state, seconds=seconds))
        )
        await asyncio.sleep(0.01)
        await settle()
    assert readings()["sessions_today"] == 1


@pytest.mark.asyncio
async def test_weak_signal_reported(module, mocker):
    mocker.patch.object(module._conn, "connect_once", mocker.AsyncMock())
    await module.set_sync_time(module.hash, {})
    module._advertisement(FakeDevice(MAC), FakeAdvertisement(adv(), rssi=-96))
    await settle()
    await module._task
    assert "signal -96 dBm" in readings()["last_setting"]
    assert "ESPHome Bluetooth proxy" in readings()["last_setting"]
    assert readings()["pending_settings"] == "sync_time now"


def stored_session(end, duration=120):
    protocol = module_protocol()
    start = end - datetime.timedelta(seconds=duration)
    data = protocol.build_clock(start) + bytes([5, 0, 120, 0x80])
    return data + duration.to_bytes(2, "little") + bytes([0] * 9 + [0, 80, 0, 0])


@pytest.mark.asyncio
async def test_missed_session_is_counted_once(module, mocker):
    # noon: independent of the time of day the test runs
    noon = datetime.datetime.now().astimezone().replace(hour=12, minute=0, second=0)
    protocol = module_protocol()
    assert readings()["sessions_today"] == 0

    client = FakeClient(brush_values())
    client.values[protocol.SESSION] = stored_session(noon)
    await module._read_all(client)
    await module._read_all(client)
    assert readings()["sessions_today"] == 1
    assert readings()["last_brushed"].endswith("12:00:00")

    # seen in the advertisements and read from the brush afterwards
    later = noon + datetime.timedelta(hours=1)
    module._last_brushed = later.replace(tzinfo=None) + datetime.timedelta(seconds=12)
    await module._count_session(1)
    client.values[protocol.SESSION] = stored_session(later)
    await module._read_all(client)
    assert readings()["sessions_today"] == 2

    # yesterday's session doesn't count
    module._last_brushed = None
    client.values[protocol.SESSION] = stored_session(noon - datetime.timedelta(days=1))
    await module._read_all(client)
    assert readings()["sessions_today"] == 2
