import pytest
import pytest_asyncio

from fhempy.lib.pkg_installer import check_and_install_dependencies


@pytest_asyncio.fixture(autouse=True)
async def installed():
    await check_and_install_dependencies("esphome_device")


def device(*infos, devices=(), reserved=("state", "name")):
    from aioesphomeapi import APIVersion

    from fhempy.lib.esphome_device import entities

    return entities.Device(entities.build(infos, devices, reserved, APIVersion(1, 14)))


def commands(dev):
    return {c: v[1] for e in dev.entities for c, v in e.sets().items()}


def run(dev, command, value=None):
    """[(method, args, kwargs)] sent to the ESP"""
    from unittest.mock import Mock

    client = Mock()
    for entity in dev.entities:
        if command in entity.sets():
            entity.send(client, entity.sets()[command][0], value)
            name, args, kwargs = client.method_calls[0]
            kwargs.pop("device_id")
            return name, kwargs or args[1:]
    raise AssertionError(f"no command {command}")


def test_color_light():
    from aioesphomeapi import model

    from fhempy.lib.esphome_device.entities import CommandError

    cap = model.LightColorCapability
    base = cap.ON_OFF | cap.BRIGHTNESS
    dev = device(
        model.LightInfo(
            key=1,
            name="Lamp",
            min_mireds=153,
            max_mireds=500,
            effects=["None", "Rainbow Effect"],
            supported_color_modes=[base | cap.RGB, base | cap.COLOR_TEMPERATURE],
        )
    )
    assert commands(dev) == {
        "on": None,
        "off": None,
        "toggle": None,
        "pct": "slider,0,1,100",
        "rgb": "colorpicker,RGB",
        "ct": "colorpicker,CT,2000,10,6536",
        "effect": "None,Rainbow_Effect",
    }
    state = model.LightState(
        key=1,
        state=True,
        brightness=0.5,
        color_mode=base | cap.RGB,
        color_brightness=1.0,
        red=1.0,
        green=0.5,
        blue=0.0,
        color_temperature=250,
        effect="Rainbow Effect",
    )
    assert dev.readings(state) == {
        "state": "on",
        "pct": 50,
        "rgb": "FF8000",
        "ct": 4000,
        "effect": "Rainbow_Effect",
    }
    assert run(dev, "pct", "0")[1]["state"] is False
    assert run(dev, "pct", "40")[1] == {"state": True, "brightness": 0.4}
    assert run(dev, "effect", "Rainbow_Effect")[1]["effect"] == "Rainbow Effect"
    rgb = run(dev, "rgb", "800000")[1]
    assert rgb["rgb"] == (1.0, 0, 0) and round(rgb["color_brightness"], 2) == 0.5
    assert run(dev, "ct", "4000")[1]["color_temperature"] == 250
    with pytest.raises(CommandError):
        run(dev, "rgb", "red")
    assert dev.attributes()["genericDeviceType"] == "light"
    assert dev.attributes()["webCmd"] == "pct:rgb:on:off"


def test_blind():
    from aioesphomeapi import model

    dev = device(
        model.CoverInfo(
            key=1,
            name="",
            object_id="blind",
            supports_position=True,
            supports_tilt=True,
            supports_stop=True,
            device_class="shutter",
        )
    )
    assert set(commands(dev)) == {"open", "close", "stop", "pct", "tilt"}
    state = model.CoverState(key=1, position=0.3, tilt=1.0, current_operation=0)
    assert dev.readings(state) == {"state": "open", "pct": 30, "tilt": 100}
    moving = model.CoverState(key=1, position=0.3, current_operation=2)
    assert dev.readings(moving)["state"] == "closing"
    assert dev.readings(model.CoverState(key=1, position=0.0))["state"] == "closed"
    assert run(dev, "open") == ("cover_command", {"position": 1.0})
    assert run(dev, "pct", "25") == ("cover_command", {"position": 0.25})
    assert run(dev, "stop") == ("cover_command", {"stop": True})


def test_thermostat():
    from aioesphomeapi import model

    dev = device(
        model.ClimateInfo(
            key=1,
            name="Heating",
            feature_flags=model.ClimateFeature.SUPPORTS_CURRENT_TEMPERATURE
            | model.ClimateFeature.SUPPORTS_ACTION,
            supported_modes=[model.ClimateMode.OFF, model.ClimateMode.HEAT],
            supported_presets=[model.ClimatePreset.HOME, model.ClimatePreset.AWAY],
            supported_custom_presets=["Long holiday"],
            visual_min_temperature=5,
            visual_max_temperature=30,
            visual_target_temperature_step=0.5,
        ),
        # doesn't take over the temperature reading of the thermostat
        model.SensorInfo(
            key=2, name="Floor", device_class="temperature", unit_of_measurement="°C"
        ),
    )
    state = model.ClimateState(
        key=1,
        mode=model.ClimateMode.HEAT,
        action=model.ClimateAction.HEATING,
        current_temperature=20.04,
        target_temperature=21.5,
        preset=model.ClimatePreset.HOME,
    )
    assert dev.readings(state) == {
        "state": "heat",
        "temperature": "20.0",
        "desired-temp": "21.5",
        "mode": "heat",
        "action": "heating",
        "preset": "home",
    }
    assert dev.readings(model.SensorState(key=2, state=25.0)) == {"floor": "25"}
    assert commands(dev)["desired-temp"] == "slider,5,0.5,30,1"
    assert commands(dev)["preset"] == "home,away,Long_holiday"
    assert run(dev, "desired-temp", "19.5")[1] == {"target_temperature": 19.5}
    assert run(dev, "preset", "Long_holiday")[1] == {"custom_preset": "Long holiday"}
    assert run(dev, "mode", "off")[1] == {"mode": model.ClimateMode.OFF}


def test_several_relays_have_no_main_function():
    from aioesphomeapi import model

    dev = device(
        model.SwitchInfo(key=1, name="Relay 1"),
        model.SwitchInfo(key=2, name="Relay 2"),
        # reserved by the module
        model.TextSensorInfo(key=3, name="Name"),
        # same name, other component
        model.BinarySensorInfo(key=4, name="Relay 1"),
    )
    assert not dev.has_state
    assert set(commands(dev)) == {
        f"relay_{n}_{c}" for n in (1, 2) for c in ("on", "off", "toggle")
    }
    assert dev.readings(model.SwitchState(key=2, state=True)) == {"relay_2": "on"}
    names = [e.name for e in dev.entities]
    assert names == ["relay_1", "relay_2", "name_textsensor", "relay_1_binarysensor"]


def test_sensor_state_texts():
    from aioesphomeapi import model

    dev = device(
        model.SensorInfo(
            key=1,
            name="Air",
            device_class="temperature",
            unit_of_measurement="°C",
            accuracy_decimals=1,
        ),
        model.SensorInfo(
            key=2, name="Damp", device_class="humidity", unit_of_measurement="%"
        ),
        model.SensorInfo(
            key=3,
            name="WiFi",
            device_class="signal_strength",
            unit_of_measurement="dBm",
            entity_category=model.EntityCategory.DIAGNOSTIC,
        ),
    )
    assert dev.readings(model.SensorState(key=1, state=21.46)) == {
        "air": "21.5",
        "temperature": "21.5",
        "state": "21.5 °C",
    }
    assert dev.readings(model.SensorState(key=2, state=50))["state"] == "21.5 °C 50 %"
    assert dev.readings(model.SensorState(key=3, state=-60)) == {"wifi": "-60"}
    missing = model.SensorState(key=1, missing_state=True)
    assert dev.readings(missing)["temperature"] == "unknown"
    assert dev.attributes()["genericDeviceType"] == "temperature"


def test_window_contact():
    from aioesphomeapi import model

    dev = device(model.BinarySensorInfo(key=1, name="Contact", device_class="window"))
    assert dev.readings(model.BinarySensorState(key=1, state=True)) == {
        "contact": "on",
        "state": "open",
    }
    attributes = dev.attributes()
    assert attributes["genericDeviceType"] == "contact"
    assert attributes["devStateIcon"].startswith("open:")


def test_fan_with_lamp_and_sub_device():
    from aioesphomeapi import model

    dev = device(
        model.LightInfo(key=1, name="Lamp", supported_color_modes=[1]),
        model.FanInfo(
            key=2, name="Ceiling", supports_speed=True, supported_speed_count=4
        ),
        model.SwitchInfo(key=1, name="Relay", device_id=7),
        devices=[model.SubDeviceInfo(device_id=7, name="Garden pump")],
    )
    assert {"on", "fan_on", "fan_fan_pct", "garden_pump_relay_on"} <= set(commands(dev))
    state = model.FanState(key=2, state=True, speed_level=2)
    assert dev.readings(state) == {"fan": "on", "fan_fan_pct": 50}
    assert run(dev, "fan_fan_pct", "30")[1]["speed_level"] == 2
    relay = model.SwitchState(key=1, state=True, device_id=7)
    assert dev.readings(relay) == {"garden_pump_relay": "on"}


def test_other_entities():
    from aioesphomeapi import model

    from fhempy.lib.esphome_device.entities import CommandError

    dev = device(
        model.LockInfo(key=1, name="Door", requires_code=True, supports_open=True),
        model.MediaPlayerInfo(key=2, name="Speaker"),
        model.TextInfo(
            key=3, name="Pin", min_length=0, max_length=4, mode=model.TextMode.PASSWORD
        ),
        model.TimeInfo(key=4, name="Alarm time"),
        model.DateInfo(key=5, name="Day"),
        model.ValveInfo(key=6, name="Water", supports_stop=True),
        model.SirenInfo(key=7, name="Siren", tones=["Fire alarm"]),
        model.AlarmControlPanelInfo(key=8, name="House", supported_features=3),
        model.WaterHeaterInfo(key=9, name="Boiler", min_temperature=30),
        model.DateTimeInfo(key=10, name="Next"),
    )
    lock = model.LockEntityState(key=1, state=model.LockState.LOCKED)
    assert dev.readings(lock) == {"door": "locked"}
    assert run(dev, "door_unlock", "1234")[1]["code"] == "1234"
    assert run(dev, "speaker_volume", "30")[1] == {"volume": 0.3}
    assert run(dev, "speaker_play")[1] == {"command": model.MediaPlayerCommand.PLAY}
    assert dev.readings(model.TextState(key=3, state="1234")) == {"pin": "***"}
    with pytest.raises(CommandError):
        run(dev, "pin", "12345")
    assert run(dev, "alarm_time", "06:30")[1] == (6, 30, 0)
    assert run(dev, "day", "2026-12-24")[1] == (2026, 12, 24)
    with pytest.raises(CommandError):
        run(dev, "day", "tomorrow")
    assert run(dev, "water_close") == ("valve_command", {"position": 0.0})
    assert run(dev, "siren_tone", "Fire_alarm")[1]["tone"] == "Fire alarm"
    assert "house_arm_home" in commands(dev) and "house_arm_night" not in commands(dev)
    assert run(dev, "next", "2026-12-24 18:00")[0] == "datetime_command"
    moment = run(dev, "next", "2026-12-24_18:00")[1][0]
    state = model.DateTimeState(key=10, epoch_seconds=moment)
    assert dev.readings(state) == {"next": "2026-12-24_18:00:00"}


def test_all_classes_of_the_library_are_known():
    """new entity types of aioesphomeapi have to be added or skipped here"""
    from aioesphomeapi import model

    from fhempy.lib.esphome_device.entities import ENTITY_CLASSES

    known = set(model.COMPONENT_TYPE_TO_INFO.values())
    skipped = {"CameraInfo", "InfraredInfo", "RadioFrequencyInfo"}
    assert {c.__name__ for c in known - set(ENTITY_CLASSES)} <= skipped
