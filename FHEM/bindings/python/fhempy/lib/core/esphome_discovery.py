"""ESPHome devices in the network and their API encryption keys, for the
search() of infrared and esphome_device.

Only uses packages fhempy itself needs: aioesphomeapi isn't installed before
the first of these modules is used.
"""

import asyncio
import os
import re
import time

from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo

from .zeroconf import zeroconf

MDNS_TYPE = "_esphomelib._tcp.local."
BROWSE_TIME = 3
INFO_TIMEOUT = 3000
# the modules search one after another, they share the result
BROWSE_CACHE_TIME = 60
# YAMLs of fhempy's esphome module
CONFIG_DIR = "esphome_config"
SECRETS_FILE = "secrets.yaml"
KEY_RE = re.compile(r"encryption:[^\S\n]*\n\s+key:\s*(\S+)")
SECRET_RE = re.compile(r"^!secret\s+(\S+)$")
_browsed = (0, [])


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


def config_keys(folder=CONFIG_DIR, contains=""):
    """{device name: encryption key} of the YAMLs, '' without encryption.
    contains: only the YAMLs with this text"""
    result = {}
    try:
        files = sorted(os.listdir(folder))
    except OSError:
        return result
    secrets = ""
    if SECRETS_FILE in files:
        try:
            with open(os.path.join(folder, SECRETS_FILE), encoding="utf-8") as f:
                secrets = f.read()
        except OSError:
            secrets = ""
    for name in files:
        if not name.endswith((".yaml", ".yml")) or name == SECRETS_FILE:
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as file:
                text = file.read()
        except OSError:
            continue
        if contains not in text:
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


async def devices(logger):
    """ESPs found via mDNS: [{device, ip, port, txt}]"""
    global _browsed
    when, found = _browsed
    if not found or time.monotonic() - when > BROWSE_CACHE_TIME:
        found = await _browse(logger)
        _browsed = (time.monotonic(), found)
    return found
