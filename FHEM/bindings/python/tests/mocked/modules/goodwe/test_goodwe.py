import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies


async def setup_device(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("goodwe")
    from fhempy.lib.goodwe.goodwe import goodwe

    testhash = {"NAME": "testinverter", "FHEMPYTYPE": "goodwe"}
    mock_fhem.readings.pop("testinverter", None)
    device = goodwe(logging.getLogger(__name__))
    mocker.patch.object(device, "update_loop", AsyncMock())
    await device.Define(
        testhash, ["testinverter", "fhempy", "goodwe", "192.0.2.20"], {}
    )
    return device, testhash


@pytest.mark.asyncio
async def test_set_before_connected(mocker):
    # set operation_mode failed with AttributeError in the background while
    # the inverter was not connected yet
    device, testhash = await setup_device(mocker)

    ret = await device.Set(testhash, ["testinverter", "operation_mode", "eco"], {})

    assert "Not connected to the inverter yet" in ret
    assert "192.0.2.20" in ret


@pytest.mark.asyncio
async def test_set_operation_mode(mocker):
    from goodwe.inverter import OperationMode

    device, testhash = await setup_device(mocker)
    device.inverter = MagicMock()
    device.inverter.set_operation_mode = AsyncMock()

    await device.Set(testhash, ["testinverter", "operation_mode", "eco"], {})
    await asyncio.sleep(0.1)

    device.inverter.set_operation_mode.assert_awaited_once_with(OperationMode.ECO)
    assert mock_fhem.readings["testinverter"]["operation_mode"] == "ECO"


@pytest.mark.asyncio
async def test_only_changed_values_create_events(mocker):
    device, testhash = await setup_device(mocker)
    power = MagicMock(id_="ppv", unit="W")
    power.name = "PV Power"
    device.inverter = MagicMock()
    device.inverter.sensors.return_value = [power]
    always = mocker.patch("fhempy.lib.fhem.readingsBulkUpdate")

    await device.handle_data({"ppv": 3000})

    always.assert_not_called()
    assert mock_fhem.readings["testinverter"]["pv_power_W"] == 3000


@pytest.mark.asyncio
async def test_set_operation_mode_error(mocker):
    device, testhash = await setup_device(mocker)
    device.inverter = MagicMock()
    device.inverter.set_operation_mode = AsyncMock(side_effect=TimeoutError())
    error = mocker.patch.object(device.logger, "error")

    await device.Set(testhash, ["testinverter", "operation_mode", "eco"], {})
    await asyncio.sleep(0.1)

    error.assert_called_once_with("Failed to set operation mode: TimeoutError")


def sensor(id_, name, unit):
    mock = MagicMock(id_=id_, unit=unit)
    mock.name = name
    return mock


@pytest.mark.asyncio
async def test_energy_readings_for_the_dashboard(mocker):
    """The dashboard didn't show GoodWe: the readings are called pv_power_W"""
    from fhempy.lib.dashboard import model

    device, testhash = await setup_device(mocker)
    device.inverter = MagicMock()
    device.inverter.sensors.return_value = [
        sensor("ppv", "PV Power", "W"),
        sensor("active_power", "Active Power", "W"),
        sensor("pgrid", "On-grid L1 Power", "W"),
    ]
    await device.handle_data(
        {
            "ppv": 3000,
            # sells 2000 W
            "active_power": 2000,
            "pgrid": 700,
            "house_consumption": 1000,
            "battery_soc": 80,
        }
    )
    readings = mock_fhem.readings["testinverter"]
    assert readings["pv_power_W"] == 3000
    info = {"NAME": "pv", "FHEMPYTYPE": "goodwe", "readings": readings}
    assert model.energy({"pv": info}) == {
        "solar": 3000,
        "grid": -2000,
        "load": 1000,
        "battery": 80,
    }


@pytest.mark.asyncio
async def test_grid_power_of_all_inverter_families(mocker):
    device, _ = await setup_device(mocker)
    # DT: the consumption is None without a meter
    assert device.energy_readings(
        {"ppv": 500, "meter_active_power": -300, "house_consumption": None}
    ) == {"pv_power": 500, "grid_power": 300}
    # ES
    assert device.energy_readings({"pgrid": 200}) == {"grid_power": -200}
