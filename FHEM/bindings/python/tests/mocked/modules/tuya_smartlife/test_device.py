import logging
from types import SimpleNamespace

import pytest

from fhempy.lib.tuya_smartlife import tuya_smartlife_device as tsd


def make_device(mocker, category):
    fhemdev = mocker.Mock()
    fhemdev.hash = {"NAME": "testtuya"}
    dev = tsd.tuya_smartlife_device(logging.getLogger(__name__), fhemdev)
    # CustomerDevice from tuya_sharing is an object, not a dict
    dev.device = SimpleNamespace(category=category)
    dev._t_info = dev.device
    dev._t_deviceid = "abc"
    dev.default_code = None
    dev.tuyaiot = mocker.Mock()
    dev.tuyaiot.send_commands = mocker.AsyncMock()
    return dev


@pytest.mark.asyncio
async def test_set_colour_data_v1_light(mocker):
    dev = make_device(mocker, "dj")
    params = {"new_val": "ff0000", "function_param": {"code": "colour_data"}}

    await dev.set_colour_data(dev.hash, params)

    dev.tuyaiot.send_commands.assert_awaited_once_with(
        "abc", [{"code": "colour_data", "value": {"h": 0, "s": 255, "v": 255}}]
    )


@pytest.mark.asyncio
async def test_set_colour_data_v1_other_category(mocker):
    dev = make_device(mocker, "kg")
    params = {"new_val": "ff0000", "function_param": {"code": "colour_data"}}

    await dev.set_colour_data(dev.hash, params)

    dev.tuyaiot.send_commands.assert_awaited_once_with(
        "abc", [{"code": "colour_data", "value": {"h": 0, "s": 1000, "v": 1000}}]
    )


def test_pir_code_maps_to_state(mocker):
    dev = make_device(mocker, "pir")
    assert dev._convert_code2fhem("pir") == "state"
    dev = make_device(mocker, "dj")
    assert dev._convert_code2fhem("pir") == "pir"


def spec(code, typ, values):
    return SimpleNamespace(code=code, type=typ, values=values)


def make_scaled_device(mocker, product_id="pid", status_range=None, function=None):
    dev = make_device(mocker, "qxj")
    dev.device.product_id = product_id
    dev.device.status_range = status_range or {}
    dev.device.function = function or {}
    dev._scales = dev._build_scales()
    return dev


def test_integer_values_use_scale_from_specification(mocker):
    dev = make_scaled_device(
        mocker,
        status_range={
            "temp_current": spec("temp_current", "Integer", '{"scale": 1}'),
            "humidity_value": spec("humidity_value", "Integer", '{"scale": 0}'),
            "battery_state": spec("battery_state", "Enum", '{"range": ["low"]}'),
        },
    )
    assert dev._convert_value2fhem("temp_current", 221) == 22.1
    assert dev._convert_value2fhem("temp_current", -35) == -3.5
    assert dev._convert_value2fhem("humidity_value", 55) == 55
    assert dev._convert_value2fhem("battery_state", "low") == "low"
    assert dev._convert_value2fhem("unknown", 7) == 7


def test_product_id_correction_and_attribute_override(mocker):
    dev = make_scaled_device(
        mocker,
        product_id="wifvoilfrqeo6hvu",
        status_range={
            "cur_voltage": spec("cur_voltage", "Integer", '{"scale": 1}'),
        },
    )
    assert dev._convert_value2fhem("cur_voltage", 23050) == 230.5

    dev.set_scale_overrides("cur_voltage:1, temp_current=2 broken")
    assert dev._convert_value2fhem("cur_voltage", 2305) == 230.5
    assert dev._convert_value2fhem("temp_current", 2210) == 22.1


@pytest.mark.asyncio
async def test_set_integer_sends_raw_value(mocker):
    dev = make_scaled_device(
        mocker,
        function={"temp_set": spec("temp_set", "Integer", '{"scale": 1}')},
    )
    params = {"selected_val": "21.5", "function_param": {"code": "temp_set"}}

    await dev.set_integer(dev.hash, params)

    dev.tuyaiot.send_commands.assert_awaited_once_with(
        "abc", [{"code": "temp_set", "value": 215}]
    )


@pytest.mark.asyncio
async def test_integer_slider_is_scaled(mocker):
    dev = make_scaled_device(
        mocker,
        function={
            "temp_set": spec(
                "temp_set", "Integer", '{"min": 50, "max": 350, "step": 5, "scale": 1}'
            )
        },
    )
    dev._t_specification = dev.device.function
    dev.device.status = {}
    dev.fhemdev.set_set_config = mocker.AsyncMock()

    await dev._generate_set()

    conf = dev.fhemdev.set_set_config.await_args.args[0]
    assert conf["temp_set"]["options"] == "slider,5.0,0.5,35.0"
    assert conf["temp_set"]["params"]["selected_val"]["format"] == "float"
