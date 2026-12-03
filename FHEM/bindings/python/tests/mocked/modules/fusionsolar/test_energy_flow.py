import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from fhempy.lib.fusionsolar.fusionsolar_api import (
    FusionSolarRestApi,
    latest_value,
    to_float,
)

TZ = "Europe/Berlin"


def empty_description():
    return {"offset": {}, "label": "", "value": "", "labelColor": ""}


def energy_flow(load="", buy_link=None):
    """Energy flow as FusionSolar returns it since issue #1130."""
    links = [
        {"fromNode": "0", "toNode": "1", "description": empty_description()},
        {"fromNode": "90003", "toNode": "3", "description": empty_description()},
    ]
    if buy_link:
        links.append(buy_link)
    return {
        "flow": {
            "nodes": [
                {
                    "id": "0",
                    "name": "neteco.pvms.devTypeLangKey.string",
                    "description": {"value": "1.500 kW"},
                },
                {
                    "id": "1",
                    "name": "neteco.pvms.devTypeLangKey.inverter",
                    "description": {"value": ""},
                    "deviceTips": {"ACTIVE_POWER": "1.400", "BATTERY_POWER": ""},
                    "devIds": ["NE=1"],
                },
                {
                    "id": "4",
                    "name": "neteco.pvms.devTypeLangKey.energy_store",
                    "description": {"value": "0.000 kW"},
                    "deviceTips": {
                        "SOC": "55.0",
                        "CHARGE_CAPACITY": "0.79",
                        "DISCHARGE_CAPACITY": "",
                        "BATTERY_POWER": "-0.300",
                    },
                },
                {
                    "id": "5",
                    "name": "neteco.pvms.KPI.kpiView.electricalLoad",
                    "description": {**empty_description(), "value": load},
                },
            ],
            "links": links,
        }
    }


def energy_balance(use, meter, age=timedelta(minutes=5)):
    now = datetime.now(ZoneInfo(TZ)) - age
    times = [
        (now - timedelta(minutes=5 * i)).strftime("%Y-%m-%d %H:%M") for i in (2, 1, 0)
    ]
    return {
        "stationTimezone": TZ,
        "xAxis": times + ["later"],
        "usePower": ["0.100", "0.200", use, "--"],
        "meterActivePower": ["0.050", "0.060", meter, "--"],
    }


async def update(mocker, flow, balance):
    api = FusionSolarRestApi(logging.getLogger(__name__), "user", "pass")
    api._energy_balance = balance
    mocker.patch.object(api, "_get_rest_data", mocker.AsyncMock(return_value=flow))
    await api.update_energy_flow()
    return api


@pytest.mark.asyncio
async def test_empty_load_uses_energy_balance(mocker):
    # load and grid of the energy flow are empty, no ValueError anymore
    api = await update(mocker, energy_flow(), energy_balance("0.243", "0.218"))

    assert api.electrical_load == 0.243
    assert api.from_grid_power == 0.218
    assert api.to_grid_power == 0
    assert api.grid_power == 0.218
    assert api.inverter_output_power == 1.4
    assert api.string_output_power == 1.5
    assert api.battery_soc == 55.0
    assert api.battery_power == -0.3
    assert api.battery_discharge_capacity == 0
    assert api._inverter_station == "NE=1"


@pytest.mark.asyncio
async def test_negative_meter_power_is_feed_in(mocker):
    api = await update(mocker, energy_flow(), energy_balance("0.500", "-1.200"))

    assert api.from_grid_power == 0
    assert api.to_grid_power == 1.2
    assert api.grid_power == -1.2


@pytest.mark.asyncio
async def test_energy_flow_values_win(mocker):
    buy = {
        "fromNode": "3",
        "toNode": "5",
        "description": {
            "label": "neteco.pvms.energy.flow.buy.power",
            "value": "0.800 kW",
        },
    }
    flow = energy_flow(load="2.100 kW", buy_link=buy)
    api = await update(mocker, flow, energy_balance("0.243", "0.218"))

    assert api.electrical_load == 2.1
    assert api.from_grid_power == 0.8


@pytest.mark.asyncio
async def test_old_energy_balance_values_are_ignored(mocker):
    balance = energy_balance("0.243", "0.218", age=timedelta(hours=2))
    api = await update(mocker, energy_flow(), balance)

    assert api.electrical_load == "-"
    assert api.grid_power == 0


@pytest.mark.asyncio
async def test_without_energy_balance(mocker):
    api = await update(mocker, energy_flow(), None)

    assert api.electrical_load == "-"
    assert api.grid_power == 0


def test_to_float():
    assert to_float("1.2 kW") == 1.2
    assert to_float("--") is None
    assert to_float("", 0) == 0
    assert to_float(None, "-") == "-"
    assert to_float("abc") is None
    assert to_float(3) == 3.0


def test_latest_value_skips_missing():
    balance = energy_balance("--", "--")
    assert latest_value(balance, "usePower") == 0.2
    assert latest_value(balance, "unknown") is None


def test_extra_readings():
    api = FusionSolarRestApi(logging.getLogger(__name__), "user", "pass")
    api._stationdetail = {
        "plantStatus": "connected",
        "dailyIncome": 0.68,
        "batteryCapacity": "10.0",
        "rptNrgKpi": {
            "dailyNrg": {
                "pvNrg": 3.04,
                "useNrg": 8.21,
                "buyNrg": 5.6499999999999995,
                "onGridNrg": 0.02,
                "selfUseNrg": 3.02,
                "chgNrg": 0.79,
                "disNrg": 0.4,
            },
            "lifeNrg": {"pvNrg": 29479.35},
        },
    }
    api._energy_balance = {"buyPowerRatio": "66.67", "onGridPowerRatio": "--"}
    flow = energy_flow()
    flow["flow"]["nodes"][1]["deviceTips"]["runningStatus"] = "Standby :  no sunlight"
    flow["flow"]["nodes"][2]["deviceTips"][
        "CHARGE_MODE_VALUE"
    ] = "Maximum self-consumption"
    api._energyflowdata = flow

    readings = api.extra_readings

    assert readings["day_grid_import_energy"] == 5.65
    assert readings["day_grid_export_energy"] == 0.02
    assert readings["day_pv_energy"] == 3.04
    assert readings["day_consumption_energy"] == 8.21
    assert readings["day_self_use_energy"] == 3.02
    assert readings["day_battery_charge_energy"] == 0.79
    assert readings["day_battery_discharge_energy"] == 0.4
    assert readings["lifetime_pv_energy"] == 29479.35
    # missing periods and values are left out
    assert "month_pv_energy" not in readings
    assert "lifetime_consumption_energy" not in readings
    assert "daily_feed_in_ratio" not in readings
    assert readings["daily_grid_use_ratio"] == 66.67
    assert readings["plant_status"] == "connected"
    assert readings["daily_income"] == 0.68
    assert readings["battery_capacity"] == 10.0
    assert readings["inverter_status"] == "Standby : no sunlight"
    assert readings["battery_mode"] == "Maximum self-consumption"


def test_extra_readings_without_data():
    api = FusionSolarRestApi(logging.getLogger(__name__), "user", "pass")
    assert api.extra_readings == {}
