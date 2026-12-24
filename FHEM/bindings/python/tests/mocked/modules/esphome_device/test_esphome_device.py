import asyncio
import logging

import pytest
import pytest_asyncio
from tests.utils import mock_fhem
from zeroconf.asyncio import AsyncZeroconf

from fhempy.lib.esphome_device import mqtt_switch
from fhempy.lib.pkg_installer import check_and_install_dependencies

logger = logging.getLogger(__name__)
KEY = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8="


async def until(check, timeout=5):
    async with asyncio.timeout(timeout):
        while not check():
            await asyncio.sleep(0.01)


def plug():
    """a plug with relay, measuring, a diagnostic LED and an event"""
    from aioesphomeapi import api_pb2 as pb

    entities = [
        pb.ListEntitiesSwitchResponse(key=1, name="Relay", object_id="relay"),
        pb.ListEntitiesLightResponse(
            key=2,
            name="Status LED",
            object_id="status_led",
            entity_category=2,
            supported_color_modes=[1],
        ),
        pb.ListEntitiesSensorResponse(
            key=3,
            name="Leistung Küche",
            object_id="power",
            unit_of_measurement="W",
            device_class="power",
            accuracy_decimals=1,
        ),
        pb.ListEntitiesNumberResponse(
            key=4, name="Limit", object_id="limit", min_value=0, max_value=10, step=0.5
        ),
        pb.ListEntitiesSelectResponse(
            key=5, name="Mode", object_id="mode", options=["Eco mode", "Turbo"]
        ),
        pb.ListEntitiesEventResponse(
            key=6, name="Bell", object_id="bell", event_types=["single", "double"]
        ),
        pb.ListEntitiesButtonResponse(key=7, name="Restart", object_id="restart"),
        pb.ListEntitiesServicesResponse(
            key=8,
            name="play_tone",
            args=[
                pb.ListEntitiesServicesArgument(name="freq", type=1),
                pb.ListEntitiesServicesArgument(name="title", type=3),
            ],
        ),
    ]
    states = [
        pb.SwitchStateResponse(key=1, state=True),
        pb.LightStateResponse(key=2, state=False),
        pb.SensorStateResponse(key=3, state=12.345),
        pb.NumberStateResponse(key=4, state=2.5),
        pb.SelectStateResponse(key=5, state="Eco mode"),
    ]
    return entities, states


@pytest_asyncio.fixture
async def env(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("esphome_device")
    from tests.utils.fake_esp import FakeEsp

    from fhempy.lib import fhem
    from fhempy.lib.core import esphome_api
    from fhempy.lib.esphome_device import esphome_device as module

    mock_fhem.readings.pop("esp", None)
    mock_fhem.attributes.pop("esp", None)
    azc = AsyncZeroconf(interfaces=["127.0.0.1"])
    zeroconf = mocker.patch.object(esphome_api.zeroconf, "get_instance")
    zeroconf.return_value.get_async_zeroconf.return_value = azc
    mocker.patch.object(esphome_api, "_connections", {})
    attrs = mocker.patch.object(fhem, "setDefaultAttrs", mocker.AsyncMock())
    find = mocker.patch.object(mqtt_switch, "find", mocker.AsyncMock(return_value={}))
    entities, states = plug()
    esp = await FakeEsp(entities, states).start()
    devices = []

    async def define(host=None, wait=True):
        dev = module.esphome_device(logger)
        hash = {"NAME": "esp", "FHEMPYTYPE": "esphome_device"}
        host = host or f"127.0.0.1:{esp.port}"
        error = await dev.Define(hash, ["esp", "fhempy", "esphome_device", host], {})
        assert error is None
        devices.append((dev, hash))
        if wait:
            await until(lambda: "mode" in mock_fhem.readings.get("esp", {}))
        return dev, hash

    env = mocker.Mock(
        esp=esp, define=define, attrs=attrs, find=find, api=esphome_api, module=module
    )
    yield env
    for dev, hash in devices:
        await dev.Undefine(hash)
    await esp.stop()
    await azc.async_close()


@pytest.mark.asyncio
async def test_readings_and_attributes(env):
    await env.define()
    readings = mock_fhem.readings["esp"]
    expected = {
        "state": "on",
        "name": "Test ESP",
        "address": "test-esp.local",
        "mac": "AA:BB:CC:00:11:22",
        "model": "esp32dev",
        "deep_sleep": "no",
        "status_led": "off",
        "leistung_kueche": "12.3",
        "power": "12.3",
        "limit": "2.5",
        "mode": "Eco_mode",
    }
    assert {k: readings.get(k) for k in expected} == expected
    attributes = env.attrs.call_args.args[1]
    assert attributes["genericDeviceType"] == "switch"
    assert attributes["webCmd"] == "on:off"


@pytest.mark.asyncio
async def test_commands(env):
    from aioesphomeapi import api_pb2 as pb

    dev, hash = await env.define()

    async def command(text, proto):
        before = len(env.esp.commands(proto))
        assert not await dev.Set(hash, ["esp", *text.split()], {})
        await until(lambda: len(env.esp.commands(proto)) > before)
        return env.esp.commands(proto)[-1]

    assert (await command("off", pb.SwitchCommandRequest)).state is False
    # on at the moment
    assert (await command("toggle", pb.SwitchCommandRequest)).state is False
    led = await command("status_led_on", pb.LightCommandRequest)
    assert led.key == 2 and led.state
    assert (await command("limit 3.5", pb.NumberCommandRequest)).state == 3.5
    mode = await command("mode Eco_mode", pb.SelectCommandRequest)
    assert mode.state == "Eco mode"
    assert (await command("restart", pb.ButtonCommandRequest)).key == 7
    tone = await command("play_tone 440 Hello big world", pb.ExecuteServiceRequest)
    assert tone.args[0].int_ == 440 and tone.args[1].string_ == "Hello big world"

    assert "out of range" in await dev.Set(hash, ["esp", "limit", "11"], {})
    assert "Usage" in await dev.Set(hash, ["esp", "limit"], {})
    assert "unknown" in await dev.Set(hash, ["esp", "mode", "x"], {})
    assert "whole number" in await dev.Set(hash, ["esp", "play_tone", "a", "b"], {})


@pytest.mark.asyncio
async def test_pushed_states_and_events(env, mocker):
    from aioesphomeapi import api_pb2 as pb

    from fhempy.lib import fhem

    dev, _ = await env.define()
    writes = []

    async def update(hash, reading, value, changed=None):
        writes.append((reading, value))

    mocker.patch.object(fhem, "readingsBulkUpdate", update)
    # the same press twice: two events
    env.esp.send(pb.EventResponse(key=6, event_type="single"))
    env.esp.send(pb.EventResponse(key=6, event_type="single"))
    env.esp.send(pb.SwitchStateResponse(key=1, state=False))
    await until(lambda: len(writes) == 2)
    assert writes == [("bell", "single")] * 2
    await until(lambda: mock_fhem.readings["esp"]["state"] == "off")

    writes.clear()
    env.esp.send(
        pb.HomeassistantActionRequest(
            service="esphome.tone",
            is_event=True,
            data=[pb.HomeassistantServiceMap(key="title", value="Hallo")],
        )
    )
    await until(lambda: len(writes) == 2)
    assert dict(writes) == {"event": "esphome.tone", "event_data": '{"title": "Hallo"}'}


@pytest.mark.asyncio
async def test_connection_lost_and_back(env, mocker):
    dev, hash = await env.define()
    failed = mocker.spy(dev._errors, "failed")
    await env.esp.stop()
    await until(lambda: failed.called)
    assert "not connected" in await dev.Set(hash, ["esp", "off"], {})
    # the relay didn't change, the reading connection shows the problem
    assert mock_fhem.readings["esp"]["state"] == "on"
    await until(lambda: mock_fhem.readings["esp"].get("connection") == "offline")

    env.esp.states[0].state = False
    await env.esp.start()
    await until(lambda: mock_fhem.readings["esp"]["state"] == "off", 15)
    await until(lambda: mock_fhem.readings["esp"]["connection"] == "online")


@pytest.mark.asyncio
async def test_sleeping_esp_is_no_error(env, mocker):
    env.esp.info["has_deep_sleep"] = True
    dev, _ = await env.define()
    failed = mocker.spy(dev._errors, "failed")
    lost = mocker.spy(dev, "_on_disconnect")
    dev._esp.on_disconnect = lost
    await env.esp.stop()
    await until(lambda: lost.called)
    failed.assert_not_called()
    assert mock_fhem.readings["esp"]["state"] == "on"


@pytest.mark.asyncio
async def test_one_connection_for_all_modules(env, mocker):
    dev, hash = await env.define()
    seen = []

    async def broken(session):
        raise RuntimeError("bug in another module")

    async def on_connect(session):
        seen.append(session)

    address = ("127.0.0.1", env.esp.port, None)
    others = [
        env.api.subscribe(
            logger,
            *address,
            on_connect=callback,
            on_disconnect=mocker.AsyncMock(),
            on_connect_error=mocker.AsyncMock(),
        )
        for callback in (broken, on_connect)
    ]
    await until(lambda: seen)
    assert env.esp.connections == 1 and seen[0].client is dev._session.client

    # still open for the others
    await dev.Undefine(hash)
    assert others[1].session is seen[0]
    for other in others:
        await other.close()
    assert not env.api._connections
    assert others[1].session is None


@pytest.mark.asyncio
async def test_wrong_key(env):
    from aioesphomeapi.core import (
        InvalidEncryptionKeyAPIError,
        RequiresEncryptionAPIError,
    )

    dev, _ = await env.define()
    await dev._on_connect_error(RequiresEncryptionAPIError("x"))
    assert mock_fhem.readings["esp"]["state"] == "encryption key required"
    await dev._on_connect_error(InvalidEncryptionKeyAPIError("x"))
    assert mock_fhem.readings["esp"]["state"] == "wrong encryption key"


@pytest.mark.asyncio
async def test_replace_mqtt_device(env, mocker):
    env.find.return_value = {"test-esp": "MQTT2_plug"}
    dev, hash = await env.define()
    await until(lambda: "replace_mqtt_device" in dev._conf_set)
    replace = mocker.patch.object(
        mqtt_switch, "replace", mocker.AsyncMock(return_value="")
    )
    # only the MQTT device of this ESP
    assert "Usage" in await dev.Set(hash, ["esp", "replace_mqtt_device", "lamp"], {})
    replace.assert_not_called()
    assert not await dev.Set(hash, ["esp", "replace_mqtt_device", "MQTT2_plug"], {})
    replace.assert_awaited_once_with(hash, "MQTT2_plug")
    assert "replace_mqtt_device" not in dev._conf_set


@pytest.mark.asyncio
async def test_firmware_update_is_offered(env, mocker):
    from aioesphomeapi import api_pb2 as pb

    from fhempy.lib.core import notify

    publish = mocker.patch.object(notify, "publish", mocker.AsyncMock())
    withdraw = mocker.patch.object(notify, "withdraw", mocker.AsyncMock())
    env.esp.entities.append(
        pb.ListEntitiesUpdateResponse(key=9, name="Firmware", object_id="firmware")
    )
    await env.define()
    env.esp.send(
        pb.UpdateStateResponse(key=9, current_version="1.0", latest_version="1.1")
    )
    await until(lambda: publish.called)
    action = publish.call_args.kwargs["actions"][0]
    assert "set esp firmware_install" in str(action)
    await until(lambda: mock_fhem.readings["esp"].get("firmware") == "1.1 available")
    env.esp.send(
        pb.UpdateStateResponse(key=9, current_version="1.1", latest_version="1.1")
    )
    await until(lambda: withdraw.called)


@pytest.mark.asyncio
async def test_esp_log(env, caplog):
    from aioesphomeapi import api_pb2 as pb

    mock_fhem.attributes["esp"] = {"esp_log": "warn"}
    dev, _ = await env.define()
    await until(lambda: env.esp.commands(pb.SubscribeLogsRequest))
    assert env.esp.commands(pb.SubscribeLogsRequest)[0].level == 2
    env.esp.send(
        pb.SubscribeLogsResponse(level=2, message=b"\x1b[0;33m[W][wifi] weak\x1b[0m")
    )
    await until(lambda: "[W][wifi] weak" in caplog.text)
    assert "\x1b" not in caplog.text


@pytest.mark.asyncio
async def test_define_usage(env):
    cls = env.module.esphome_device
    base = ["a", "fhempy", "esphome_device"]
    assert "Usage" in cls.validate_define(base, {})
    assert cls.validate_define(base + ["esp.local"], {}) is None
    assert cls.validate_define(base + ["esp.local"], {KEY[:-1]: ""}) is None
