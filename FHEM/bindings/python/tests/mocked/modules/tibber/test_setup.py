import asyncio
import datetime
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies


def _demo_home():
    """a home like the one of the Tibber demo account, without network"""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    from tibber.live_events import LiveMeasurement

    home = MagicMock()
    today = datetime.datetime.now().astimezone().replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    home.prices = [
        SimpleNamespace(
            start=today + datetime.timedelta(minutes=15 * i),
            consumption_price=0.2 + (i % 96) / 1000,
        )
        for i in range(2 * 96)
    ]
    home.current_price_data.return_value = (0.25, today, 3)
    home.info = {
        "viewer": {
            "home": {
                "currentSubscription": {
                    "priceInfo": {
                        "current": {
                            "energy": 0.15,
                            "tax": 0.1,
                            "total": 0.25,
                            "startsAt": today.isoformat(),
                            "level": "NORMAL",
                        }
                    }
                }
            }
        }
    }
    home.address1 = "Winterfell Castle 1"
    home.has_active_subscription = True
    home.has_production = False
    home.home_id = "68e6938b-91a6-4199-a0d4-f24c22be87bb"
    home.month_cons = 100.0
    home.month_cost = 25.0
    home.name = "Winterfell"
    home.peak_hour = 3.0
    home.update_info = AsyncMock()
    home.fetch_consumption_data = AsyncMock()

    home.update_live_event_devices = AsyncMock(return_value=[MagicMock()])

    async def subscribe_live_measurements(callback, on_error=None, max_devices=5):
        callback(
            LiveMeasurement(
                device_id="pulse",
                timestamp=datetime.datetime.now(datetime.timezone.utc),
                power=1200,
                power_production=0,
                current_l3=2.5,
            )
        )

    home.subscribe_live_measurements = subscribe_live_measurements
    return home


@pytest.mark.asyncio
async def test_setup(mocker):
    """the whole setup with a connection like the demo account; the live
    demo api isn't used, it fails now and then (html instead of json)"""
    from unittest.mock import AsyncMock, MagicMock

    mock_fhem.mock_module(mocker)
    # readings are global, drop the ones other tests wrote for testdevice
    mock_fhem.readings.pop("testdevice", None)
    testhash = {
        "NAME": "testdevice",
        "FHEMPYTYPE": "tibber",
    }
    await check_and_install_dependencies("tibber")
    from fhempy.lib.tibber import tibber as tibber_module

    connection = MagicMock()
    connection.name = "Arya Stark"
    connection.user_id = "1"
    connection.update_info = AsyncMock()
    connection.close_connection = AsyncMock()
    connection.get_homes.return_value = [_demo_home()]
    mocker.patch.object(tibber_module, "Tibber", return_value=connection)

    fhempy_device = tibber_module.tibber(logging.getLogger(__name__))
    await fhempy_device.Define(
        testhash,
        ["testdevice", "fhempy", "tibber", "token"],
        {},
    )
    for _ in range(100):
        readings = mock_fhem.readings.get("testdevice", {})
        if (
            "home_id" in readings
            and "current_price_total" in readings
            and "rt_currentL3" in readings
            and "cheapest_price_today" in readings
        ):
            break
        await asyncio.sleep(0.02)

    readings = mock_fhem.readings["testdevice"]
    assert readings["tibber_name"] == "Arya Stark"
    assert readings["address"] == "Winterfell Castle 1"
    assert readings["state"] == "connected"
    assert readings["current_price_total"] == pytest.approx(0.25)
    assert readings["rt_currentL3"] >= 0
    assert readings["rt_powerNet"] == 1200
    assert readings["today_0000"] == pytest.approx(0.2015)
    assert "cheapest_price_today" in readings

    await fhempy_device.Undefine(testhash)
    connection.close_connection.assert_awaited()


async def _define_with_mocked_tibber(mocker, name, tibber_mock):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(name, None)
    await check_and_install_dependencies("tibber")
    from fhempy.lib.tibber import tibber as tibber_module

    mocker.patch.object(tibber_module, "Tibber", return_value=tibber_mock)
    device = tibber_module.tibber(logging.getLogger(__name__))
    mocker.patch.object(device, "create_async_task", lambda coro: coro.close())
    await device.Define(
        {"NAME": name, "FHEMPYTYPE": "tibber"},
        [name, "fhempy", "tibber", "token"],
        {},
    )
    return device


@pytest.mark.asyncio
async def test_invalid_token(mocker):
    from unittest.mock import AsyncMock, MagicMock

    await check_and_install_dependencies("tibber")
    from tibber.exceptions import InvalidLoginError

    connection = MagicMock()
    connection.update_info = AsyncMock(
        side_effect=InvalidLoginError(400, "invalid token", "UNAUTHENTICATED")
    )
    connection.close_connection = AsyncMock()
    device = await _define_with_mocked_tibber(mocker, "testtibbertoken", connection)
    # returns instead of retrying, no exception
    await asyncio.wait_for(device.setup_connection(), 5)
    assert mock_fhem.readings["testtibbertoken"]["state"] == "invalid token"


@pytest.mark.asyncio
async def test_no_active_home(mocker):
    from unittest.mock import AsyncMock, MagicMock

    connection = MagicMock()
    connection.name = "Test"
    connection.user_id = "1"
    connection.update_info = AsyncMock()
    connection.get_homes.return_value = []
    connection.close_connection = AsyncMock()
    device = await _define_with_mocked_tibber(mocker, "testtibberhome", connection)
    task = asyncio.create_task(device.setup_connection())
    for _ in range(50):
        if "state" in mock_fhem.readings.get("testtibberhome", {}):
            break
        await asyncio.sleep(0.01)
    task.cancel()
    assert (
        mock_fhem.readings["testtibberhome"]["state"]
        == "no home with active subscription"
    )


def _prices(start, values, minutes=60):
    step = datetime.timedelta(minutes=minutes)
    return {(start + i * step).isoformat(): v for i, v in enumerate(values)}


async def _tibber_module():
    await check_and_install_dependencies("tibber")
    from fhempy.lib.tibber import tibber as tibber_module

    return tibber_module


DAY = datetime.datetime(2026, 12, 26, tzinfo=datetime.timezone.utc)
HOUR = datetime.timedelta(hours=1)


@pytest.mark.asyncio
async def test_cheapest_time_is_not_in_the_past():
    """the price was looked up in the whole day: the same price in the night
    before was shown as the cheapest hour of the afternoon"""
    module = await _tibber_module()
    values = [0.2] * 24
    values[2] = values[14] = 0.1
    slots = module.hourly_slots(module.price_slots(_prices(DAY, values)))
    now = DAY + 13.5 * HOUR
    assert module.best_window(slots, HOUR, now)[0] == DAY + 14 * HOUR
    assert module.best_window(slots, 3 * HOUR, now)[0] == DAY + 13 * HOUR
    # the last hours count too
    values[23] = 0.05
    slots = module.price_slots(_prices(DAY, values))
    window = module.best_window(slots, 2 * HOUR, now)
    assert window == (DAY + 22 * HOUR, DAY + 24 * HOUR, 0.125)
    # not enough prices known: late in the evening
    assert module.best_window(slots, 3 * HOUR, DAY + 22.5 * HOUR) is None
    assert module.best_window(slots, HOUR, DAY + 25 * HOUR) is None


@pytest.mark.asyncio
async def test_window_needs_prices_without_gap():
    module = await _tibber_module()
    prices = _prices(DAY, [0.3, 0.1, 0.1, 0.3, 0.3, 0.3], 15)
    slots = module.price_slots(prices)
    quarter = datetime.timedelta(minutes=15)
    window = module.best_window(slots, 2 * quarter, DAY)
    assert window == (DAY + quarter, DAY + 3 * quarter, 0.1)
    assert module.best_window(slots, 2 * quarter, DAY, highest=True)[2] == 0.3
    limit = DAY + 2 * quarter
    assert module.best_window(slots, 2 * quarter, DAY, limit)[0] == DAY
    del prices[(DAY + 2 * quarter).isoformat()]
    window = module.best_window(module.price_slots(prices), 2 * quarter, DAY)
    assert window == (DAY, DAY + 2 * quarter, 0.2)


@pytest.mark.asyncio
async def test_set_cheapest_window(mocker):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    device = await _define_with_mocked_tibber(mocker, "tibberwindow", MagicMock())
    hash = {"NAME": "tibberwindow", "FHEMPYTYPE": "tibber"}

    async def window(*args):
        return await device.Set(
            hash, ["tibberwindow", "cheapest_window", *args], {}
        )

    assert "No prices known" in await window("3")
    now = datetime.datetime.now().astimezone()
    start = now.replace(minute=0, second=0, microsecond=0)
    values = [0.3] * 40
    values[5] = values[6] = 0.1
    device._home = MagicMock(
        prices=[
            SimpleNamespace(start=start + i * HOUR, consumption_price=v)
            for i, v in enumerate(values)
        ]
    )
    assert not await window("2")
    readings = mock_fhem.readings["tibberwindow"]
    best = (start + 5 * HOUR).astimezone().replace(tzinfo=None)
    assert str(readings["cheapest_window_start"]) == str(best)
    assert str(readings["cheapest_window_end"]) == str(best + 2 * HOUR)
    assert readings["cheapest_window_price"] == 0.1
    until = (start + 6 * HOUR).astimezone().strftime("%H:%M")
    assert not await window("1", until)
    assert str(readings["cheapest_window_end"]) == str(best + HOUR)
    assert "like 07:00" in await window("1", "25:00")
    assert "hours has to be" in await window("0")


@pytest.mark.asyncio
async def test_live_values_only_when_they_change(mocker):
    from unittest.mock import MagicMock

    device = await _define_with_mocked_tibber(mocker, "tibberlive", MagicMock())
    always = mocker.patch("fhempy.lib.fhem.readingsBulkUpdate")
    message = {"power": 500, "powerProduction": 0, "currentL1": 2.5}
    await device.update_rt_data(message)
    # the meter sends some values only now and then
    await device.update_rt_data(dict(message, power=510, currentL1=None))
    always.assert_not_called()
    readings = mock_fhem.readings["tibberlive"]
    assert readings["rt_power"] == 510
    assert readings["rt_currentL1"] == 2.5


@pytest.mark.asyncio
async def test_live_measurement_keeps_reading_names(mocker):
    """pyTibber 0.41 streams LiveMeasurement objects, the readings keep the
    names of the former GraphQL stream"""
    from unittest.mock import MagicMock

    from tibber.live_events import LiveMeasurement

    device = await _define_with_mocked_tibber(mocker, "tibberstream", MagicMock())
    updates = []
    mocker.patch.object(device, "create_async_task", side_effect=updates.append)
    device._live_callback(
        LiveMeasurement(
            device_id="pulse",
            timestamp=datetime.datetime.now(datetime.timezone.utc),
            power=800,
            power_production=100,
            voltage_l1=231.0,
        )
    )
    # without a timestamp the measurement is dropped
    device._live_callback(LiveMeasurement(device_id="pulse", power=1))
    assert len(updates) == 1
    await updates[0]
    readings = mock_fhem.readings["tibberstream"]
    assert readings["rt_power"] == 800
    assert readings["rt_voltagePhase1"] == 231.0
    assert readings["rt_powerNet"] == 700
