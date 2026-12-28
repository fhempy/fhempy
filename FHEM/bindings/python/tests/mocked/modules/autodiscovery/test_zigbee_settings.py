import asyncio
import json
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.autodiscovery import mqtt as mqtt_module
from fhempy.lib.autodiscovery import zigbee_settings
from fhempy.lib.autodiscovery.engine import Engine
from fhempy.lib.pkg_installer import check_and_install_dependencies

from .test_engine import FakeFrontend

BROKER = ("127.0.0.1", 1883)
BRIDGE = "zigbee2mqtt@127.0.0.1:1883"
CONFIG = {
    "availability": {"enabled": False},
    "homeassistant": {"enabled": True},
    "advanced": {"log_level": "info", "last_seen": "epoch", "elapsed": False},
}


def bridge_info(version="2.14.4", config=None):
    return {
        "version": version,
        "permit_join": False,
        "coordinator": {"ieee_address": "0x01", "type": "zStack3x0"},
        "network": {"channel": 11},
        "config": config or CONFIG,
    }


class FakeZigbee2mqtt:
    """answers like bridge.ts of Zigbee2MQTT"""

    def __init__(self, engine, answer=True, error=""):
        self.engine = engine
        self.answer = answer
        self.error = error
        self.published = []

    async def publish(self, topic, payload):
        self.published.append((topic, payload))
        if not topic.endswith("/options") or not self.answer:
            return
        request = json.loads(payload)
        answer = {"transaction": request["transaction"]}
        if self.error:
            answer.update(status="error", error=self.error, data={})
        else:
            restart = "availability" in request["options"]
            answer.update(status="ok", data={"restart_required": restart})
        await self.engine.mqtt.handle_message(
            BROKER, "zigbee2mqtt/bridge/response/options", json.dumps(answer)
        )


@pytest.fixture
def engine():
    eng = Engine(logging.getLogger(__name__))
    eng.running = True
    eng.frontends.append(FakeFrontend())
    return eng


def run(engine, client, broker=BROKER, **info):
    engine.mqtt._clients[broker] = client
    engine.mqtt.handle_bridge(broker, "zigbee2mqtt/bridge/state", b'{"state":"online"}')
    engine.mqtt.handle_bridge(
        broker, "zigbee2mqtt/bridge/info", json.dumps(bridge_info(**info))
    )


def test_read_and_options():
    settings = zigbee_settings.read(bridge_info())
    assert settings == {
        "availability": "off",
        "homeassistant": "on",
        "log_level": "info",
        # like log_level without an own level
        "mqtt_log": "info",
        "last_seen": "epoch",
        "elapsed": "off",
    }
    wanted = zigbee_settings.parse("availability:on,mqtt_log:warning,elapsed:off")
    assert zigbee_settings.options(wanted) == {
        "availability": {"enabled": True},
        "advanced": {
            "log_namespaced_levels": {"z2m:mqtt": "warning"},
            "elapsed": False,
        },
    }
    # other option format, no configuration
    assert zigbee_settings.read(bridge_info(version="1.42.0")) == {}
    assert zigbee_settings.read({"version": "2.0.0"}) == {}
    for bad in ("network_key:1", "availability:maybe", "", "log_level"):
        with pytest.raises(ValueError):
            zigbee_settings.parse(bad)
    assert " " not in zigbee_settings.bridge_id(BROKER, "my zigbee")


def test_settings_only_while_running(engine, mocker):
    changed = mocker.patch.object(engine, "zigbee_changed")
    run(engine, FakeZigbee2mqtt(engine))
    found = engine.mqtt.zigbee_settings()
    assert list(found) == [BRIDGE]
    assert found[BRIDGE]["channel"] == 11 and found[BRIDGE]["base"] == "zigbee2mqtt"
    # changed settings are told, the same ones not
    changed.reset_mock()
    run(engine, FakeZigbee2mqtt(engine))
    changed.assert_not_called()
    config = {**CONFIG, "availability": {"enabled": True}}
    run(engine, FakeZigbee2mqtt(engine), config=config)
    changed.assert_called_once()
    # the same Zigbee2MQTT on a second address of the broker
    run(engine, FakeZigbee2mqtt(engine), broker=("10.0.0.2", 1883))
    assert len(engine.mqtt.zigbee_settings()) == 1
    engine.mqtt._zigbee_lost()
    assert engine.mqtt.zigbee_settings() == {}


@pytest.mark.asyncio
async def test_change_restarts_only_if_needed(engine, mocker):
    mocker.patch.object(engine, "zigbee_changed")
    client = FakeZigbee2mqtt(engine)
    run(engine, client)
    change = engine.mqtt.change_zigbee_settings
    assert await change(BRIDGE, {"mqtt_log": "warning"}) == ""
    assert [t for t, _ in client.published] == ["zigbee2mqtt/bridge/request/options"]
    assert await change(BRIDGE, {"availability": "on"}) == ""
    assert client.published[-1][0] == "zigbee2mqtt/bridge/request/restart"
    assert engine.mqtt._transactions == {}
    assert "isn't running" in await change("other@x:1", {"elapsed": "off"})


@pytest.mark.asyncio
async def test_change_errors(engine, mocker):
    mocker.patch.object(engine, "zigbee_changed")
    mocker.patch.object(mqtt_module, "OPTIONS_TIMEOUT", 0.05)
    run(engine, FakeZigbee2mqtt(engine, error="no permission"))
    change = engine.mqtt.change_zigbee_settings
    assert await change(BRIDGE, {"availability": "on"}) == "no permission"
    client = FakeZigbee2mqtt(engine, answer=False)
    run(engine, client)
    assert "didn't answer" in await change(BRIDGE, {"availability": "on"})
    # not restarted without an answer
    assert len(client.published) == 1


@pytest.mark.asyncio
async def test_set_and_readings(engine, mocker):
    from fhempy.lib.autodiscovery.autodiscovery import autodiscovery

    await check_and_install_dependencies("autodiscovery")
    mock_fhem.mock_module(mocker)
    device = autodiscovery(logging.getLogger(__name__))
    device.hash = {"NAME": "disc"}
    device._set_config = {}
    device.engine = engine
    mocker.patch.object(engine, "zigbee_changed")
    mocker.patch.object(device, "set_set_config", mocker.AsyncMock())
    readings = mocker.patch(
        "fhempy.lib.fhem.readingsBulkUpdateIfChanged", mocker.AsyncMock()
    )
    single = mocker.patch("fhempy.lib.fhem.readingsSingleUpdate", mocker.AsyncMock())
    run(engine, FakeZigbee2mqtt(engine, error="broken"))
    await device.zigbee_changed()
    values = {c.args[1]: c.args[2] for c in readings.await_args_list}
    assert json.loads(values[".zigbee_settings"])[BRIDGE]["version"] == "2.14.4"
    assert values["zigbee_settings"].startswith("availability off, homeassistant on")

    params = {"bridge": BRIDGE, "settings": "channel:15"}
    assert "unknown setting" in await device.set_zigbeeSettings(device.hash, params)
    params["settings"] = "availability:on"
    assert await device.set_zigbeeSettings(device.hash, params) == "broken"
    assert single.await_args.args[1:3] == ("zigbee_settings_error", "broken")
    status = json.loads(await device.get_zigbee(device.hash, {}))
    assert status["running"] and BRIDGE in status["bridges"]
    await asyncio.sleep(0)
