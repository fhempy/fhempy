"""Finds ESPHome IR/RF proxies for autodiscovery.

The mDNS record of an ESPHome device doesn't say which components it has, so
every ESPHome device found via mDNS is checked:

- its YAML in the config folder of fhempy's esphome module (esphome_config/)
  uses ir_rf_proxy: offered, with the API encryption key of the YAML
- otherwise, if aioesphomeapi is installed (it is a requirement of the
  module, not of fhempy), devices without encryption are asked for their
  entities and offered if they have an infrared/radio_frequency entity

Devices with encryption which fhempy didn't build can be defined by hand.
"""

import asyncio
import functools
import time

from .. import utils
from ..core.esphome_discovery import CONFIG_DIR, config_keys, devices

PROBE_TIMEOUT = 8
# devices without IR are asked again after a day (config_hash changes on update)
PROBE_CACHE_TIME = 86400
_probed = {}


def config_proxies(folder=CONFIG_DIR):
    """{device name: encryption key} of the YAMLs which use ir_rf_proxy"""
    return config_keys(folder, "ir_rf_proxy")


async def has_ir_entities(host, port):
    """True/False, None if it can't be checked (encryption, no library)"""
    try:
        from aioesphomeapi import APIClient
        from aioesphomeapi.model import InfraredInfo, RadioFrequencyInfo
    except ImportError:
        return None
    client = APIClient(host, port, "", client_info="fhempy-discovery")
    try:
        await asyncio.wait_for(client.connect(login=True), PROBE_TIMEOUT)
        infos, _ = await asyncio.wait_for(
            client.list_entities_services(), PROBE_TIMEOUT
        )
    except Exception:
        return None
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass
    return any(isinstance(i, (InfraredInfo, RadioFrequencyInfo)) for i in infos)


async def search(ctx):
    proxies = await utils.run_blocking(functools.partial(config_proxies))
    for item in await devices(ctx.logger):
        device = item["device"]
        if not item["ip"]:
            continue
        title = item["txt"].get("friendly_name") or device
        values = {
            "host": f"{device}.local",
            "title": f"IR remote {title}",
            "mac": item["txt"].get("mac", device),
            "key": "",
        }
        if device in proxies:
            values["key"] = proxies[device]
            ctx.found(**values)
            continue
        cache_key = (device, item["txt"].get("config_hash", ""))
        checked = _probed.get(cache_key)
        if checked is not None and time.time() - checked < PROBE_CACHE_TIME:
            continue
        result = await has_ir_entities(item["ip"], item["port"] or 6053)
        if result:
            ctx.found(**values)
        elif result is False:
            _probed[cache_key] = time.time()
