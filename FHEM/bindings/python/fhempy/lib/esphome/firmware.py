"""Devices whose firmware was built with an older ESPHome than the installed
one, and updating them over the air through the ESPHome Device Builder.

ESPHome itself is updated together with fhempy, the devices keep the
firmware they were flashed with until they are installed again.
"""

import json
import re

import aiohttp

_VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")
_PART_RE = re.compile(r"\d+|\D+")
# a firmware build can take several minutes on a Raspberry Pi
UPLOAD_TIMEOUT = 30 * 60


def version_key(version):
    """sortable key of an ESPHome version, a release sorts after its betas
    (2026.10.0b1 < 2026.10.0)"""
    match = _VERSION_RE.match(version or "")
    if match is None:
        return (-1, -1, -1, 0, ())
    suffix = version[match.end() :]
    if suffix.startswith(("-", ".")):
        suffix = suffix[1:]
    pre = tuple(
        (0, int(part)) if part.isdecimal() else (1, part)
        for part in _PART_RE.findall(suffix)
    )
    return (int(match[1]), int(match[2]), int(match[3]), 0 if pre else 1, pre)


def is_older(deployed, current):
    if not deployed or not current:
        return False
    return version_key(deployed) < version_key(current)


def outdated(devices):
    """configured devices of GET /devices whose firmware is older than the
    installed ESPHome: [{name, label, configuration, deployed, current}]"""
    result = []
    for device in devices.get("configured") or []:
        deployed = str(device.get("deployed_version") or "")
        current = str(device.get("current_version") or "")
        if not device.get("configuration") or not is_older(deployed, current):
            continue
        result.append(
            {
                "name": str(device.get("name") or device["configuration"]),
                "label": str(
                    device.get("friendly_name")
                    or device.get("name")
                    or device["configuration"]
                ),
                "configuration": str(device["configuration"]),
                "deployed": deployed,
                "current": current,
            }
        )
    return sorted(result, key=lambda d: d["label"].lower())


async def list_devices(base_url):
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(f"{base_url}/devices") as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)


async def upload(base_url, configuration):
    """compile and install the firmware over the air (legacy websocket of
    the Device Builder, the one Home Assistant uses); returns the exit code
    and the last output lines"""
    lines = []
    timeout = aiohttp.ClientTimeout(total=UPLOAD_TIMEOUT)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.ws_connect(f"{base_url}/upload") as ws:
            await ws.send_str(
                json.dumps(
                    {"type": "spawn", "configuration": configuration, "port": "OTA"}
                )
            )
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    break
                data = json.loads(msg.data)
                if data.get("event") == "line":
                    lines = (lines + [str(data.get("data", "")).rstrip()])[-20:]
                elif data.get("event") == "exit":
                    return int(data.get("code", 1)), lines
    return 1, lines
