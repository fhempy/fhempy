import json
import logging
from pathlib import Path

import pytest

from fhempy.lib.autodiscovery import catalog
from fhempy.lib.core import esphome_discovery
from fhempy.lib.esphome_device import discovery, mqtt_switch

logger = logging.getLogger(__name__)
MANIFEST = Path(discovery.__file__).with_name("manifest.json")


def esp(device, port=6053, **txt):
    return {"device": device, "ip": "192.0.2.5", "port": port, "txt": txt}


@pytest.mark.asyncio
async def test_search(mocker):
    items = [
        esp("plug", friendly_name="Plug", mac="aabbcc001122", board="esp32dev"),
        esp("lamp", api_encryption="Noise_NNpsk0_25519_ChaChaPoly_SHA256"),
        esp("built", port=6054, api_encryption="Noise"),
        esp("bt", project_name="esphome.bluetooth-proxy"),
        {**esp("gone"), "ip": ""},
    ]
    mocker.patch.object(
        esphome_discovery, "devices", mocker.AsyncMock(return_value=items)
    )
    mocker.patch.object(esphome_discovery, "config_keys", return_value={"built": "k="})
    mocker.patch.object(
        mqtt_switch, "find", mocker.AsyncMock(return_value={"plug": "MQTT2_plug"})
    )
    found = {}
    ctx = mocker.Mock(logger=logger, found=lambda **v: found.update({v["host"]: v}))
    await discovery.search(ctx)
    assert list(found) == ["plug.local", "lamp.local", "built.local"]

    with open(MANIFEST, encoding="utf-8") as file:
        manifest = json.load(file)
    rule = manifest["discovery"]
    entry = {"module": "esphome_device", **manifest["installer"]}
    offers = [catalog.candidate(entry, rule, v, "search") for v in found.values()]
    plug, lamp, built = offers
    assert plug["define"] == ["plug.local", ""] and plug["title"] == "Plug"
    assert "set replace_mqtt_device MQTT2_plug" in plug["hint"]
    assert plug["params"] == []
    # encrypted and not built with fhempy: the tile asks for the key
    assert [p["label"] for p in lamp["params"]] == ["Encryption key"]
    assert "if" not in lamp["params"][0] and not lamp["hint"]
    assert built["define"] == ["built.local:6054", "k="] and built["params"] == []


@pytest.mark.asyncio
async def test_browse_result_is_shared(mocker):
    browse = mocker.patch.object(
        esphome_discovery, "_browse", mocker.AsyncMock(return_value=[esp("plug")])
    )
    mocker.patch.object(esphome_discovery, "_browsed", (0, []))
    assert await esphome_discovery.devices(logger) == [esp("plug")]
    assert await esphome_discovery.devices(logger) == [esp("plug")]
    browse.assert_awaited_once()


@pytest.mark.asyncio
async def test_find_mqtt_devices(mocker):
    send = mocker.patch(
        "fhempy.lib.fhem.sendCommandHash",
        mocker.AsyncMock(return_value="plug=MQTT2_plug lamp=MQTT2_lamp"),
    )
    hash = {"NAME": "x"}
    assert await mqtt_switch.find(hash, []) == {}
    send.assert_not_called()
    assert await mqtt_switch.find(hash, ["plug", "lamp"]) == {
        "plug": "MQTT2_plug",
        "lamp": "MQTT2_lamp",
    }
    send.return_value = "esp1"
    assert await mqtt_switch.native_device(hash, "AABBCC001122") == "esp1"
    assert "aabbcc001122" in send.call_args.args[1]
