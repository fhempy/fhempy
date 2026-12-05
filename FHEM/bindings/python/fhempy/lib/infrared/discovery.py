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
import os
import re
import time

from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo

from ..core.zeroconf import zeroconf

MDNS_TYPE = "_esphomelib._tcp.local."
BROWSE_TIME = 3
INFO_TIMEOUT = 3000
PROBE_TIMEOUT = 8
CONFIG_DIR = "esphome_config"
KEY_RE = re.compile(r"encryption:\s*\n\s+key:\s*(\S+)")
SECRET_RE = re.compile(r"^!secret\s+(\S+)$")
# devices without IR are asked again after a day (config_hash changes on update)
PROBE_CACHE_TIME = 86400
_probed = {}


def _unquote(value):
    return value.strip().strip("'\"")


def yaml_key(text, secrets_text=""):
    """API encryption key of an ESPHome YAML ('' if none), !secret resolved"""
    match = KEY_RE.search(text)
    if not match:
        return ""
    value = _unquote(match.group(1))
    if value == "!secret":
        rest = text[match.end() :].split("\n", 1)[0].strip()
        value = "!secret " + rest
    secret = SECRET_RE.match(value)
    if secret:
        found = re.search(
            rf"^{re.escape(secret.group(1))}:\s*(\S+)", secrets_text, re.MULTILINE
        )
        return _unquote(found.group(1)) if found else ""
    return value


def config_proxies(folder=CONFIG_DIR):
    """{device name: encryption key} of the YAMLs which use ir_rf_proxy"""
    result = {}
    try:
        files = sorted(os.listdir(folder))
    except OSError:
        return result
    secrets = ""
    if "secrets.yaml" in files:
        try:
            with open(os.path.join(folder, "secrets.yaml"), encoding="utf-8") as f:
                secrets = f.read()
        except OSError:
            secrets = ""
    for name in files:
        if not name.endswith((".yaml", ".yml")) or name == "secrets.yaml":
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as file:
                text = file.read()
        except OSError:
            continue
        if "ir_rf_proxy" not in text:
            continue
        match = re.search(r"^\s+name:\s*(\S+)", text, re.MULTILINE)
        device = _unquote(match.group(1)) if match else name.rsplit(".", 1)[0]
        key = yaml_key(text, secrets)
        result[device] = key
        result[name.rsplit(".", 1)[0]] = key
    return result


async def _browse(logger):
    azc = zeroconf.get_instance(logger).get_async_zeroconf()
    names = set()

    def handler(zeroconf, service_type, name, state_change):
        names.add(name)

    browser = AsyncServiceBrowser(azc.zeroconf, [MDNS_TYPE], handlers=[handler])
    try:
        await asyncio.sleep(BROWSE_TIME)
    finally:
        await browser.async_cancel()
    found = []
    for name in sorted(names):
        info = AsyncServiceInfo(MDNS_TYPE, name)
        try:
            if not await info.async_request(azc.zeroconf, INFO_TIMEOUT):
                continue
        except Exception:
            continue
        addresses = info.parsed_addresses()
        txt = {
            (k.decode() if isinstance(k, bytes) else k): (
                v.decode("utf-8", "replace") if isinstance(v, bytes) else (v or "")
            )
            for k, v in (info.properties or {}).items()
        }
        found.append(
            {
                "device": name.split(".")[0],
                "ip": addresses[0] if addresses else "",
                "port": info.port,
                "txt": txt,
            }
        )
    return found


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
    proxies = config_proxies()
    for item in await _browse(ctx.logger):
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
