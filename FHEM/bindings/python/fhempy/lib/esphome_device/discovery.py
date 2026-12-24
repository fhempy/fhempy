"""Finds ESPHome devices for autodiscovery.

The mDNS record of an ESP tells if its API is encrypted. The key comes from
its YAML in the config folder of fhempy's esphome module, otherwise the tile
asks for it. ESPs which are in FHEM via MQTT are offered with a hint.
"""

import fnmatch
import functools

from .. import utils
from ..core import esphome_discovery
from . import mqtt_switch

# ready-made Bluetooth proxies have no entities, esphome_ble_proxy offers them
BLUETOOTH_PROXY = "*bluetooth*proxy*"


async def search(ctx):
    keys = await utils.run_blocking(functools.partial(esphome_discovery.config_keys))
    found = [
        item
        for item in await esphome_discovery.devices(ctx.logger)
        if item["ip"]
        and not fnmatch.fnmatchcase(
            item["txt"].get("project_name", ""), BLUETOOTH_PROXY
        )
    ]
    mqtt = {}
    if ctx.hash is not None:
        mqtt = await mqtt_switch.find(ctx.hash, [item["device"] for item in found])
    for item in found:
        device, txt = item["device"], item["txt"]
        key = keys.get(device, "")
        port = item["port"] or 6053
        values = {
            "host": f"{device}.local",
            "address": f"{device}.local" + (f":{port}" if port != 6053 else ""),
            "title": txt.get("friendly_name") or device,
            "mac": txt.get("mac") or device,
            "board": txt.get("board", ""),
            "ip": item["ip"],
            "key": key,
            "ask_key": "1" if txt.get("api_encryption") and not key else "",
            "hint": "",
        }
        if device in mqtt:
            values["hint"] = (
                f"Already in FHEM via MQTT as {mqtt[device]}. After creating it "
                f"here, set replace_mqtt_device {mqtt[device]} takes over its name "
                "and room."
            )
        ctx.found(**values)
