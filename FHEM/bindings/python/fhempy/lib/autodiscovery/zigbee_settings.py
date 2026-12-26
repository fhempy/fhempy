"""Settings of a running Zigbee2MQTT which are worth a check.

Zigbee2MQTT publishes its configuration (without passwords and the network
key) retained on <base>/bridge/info and takes changes on
<base>/bridge/request/options. Only the settings listed here can be changed,
Zigbee2MQTT writes them to its configuration.yaml. Pure functions, mqtt.py
talks to the broker, the doctor module makes suggestions.
"""

from urllib.parse import quote

LEVELS = ("debug", "info", "warning", "error")
ON_OFF = ("on", "off")
# namespace of the log line for every published message
MQTT_NAMESPACE = "z2m:mqtt"
# older versions have other option formats (e.g. availability: true)
MIN_VERSION = 2

# setting: allowed values
VALUES = {
    "availability": ON_OFF,
    "homeassistant": ON_OFF,
    "log_level": LEVELS,
    "mqtt_log": LEVELS,
    "last_seen": ("disable", "ISO_8601", "ISO_8601_local", "epoch"),
    "elapsed": ON_OFF,
}


def bridge_id(broker, base):
    """Name of a bridge in commands, without spaces and colons which
    separate the settings"""
    host, port = broker
    return f"{quote(base, safe='')}@{host}:{port}"


def _dict(value):
    return value if isinstance(value, dict) else {}


def _on_off(value):
    return "on" if value else "off"


def major_version(info):
    try:
        return int(str(info.get("version", "")).split(".")[0])
    except ValueError:
        return 0


def read(info):
    """bridge/info -> {setting: value}, {} if it can't be changed"""
    config = info.get("config")
    if not isinstance(config, dict) or major_version(info) < MIN_VERSION:
        return {}
    advanced = _dict(config.get("advanced"))
    log_level = str(advanced.get("log_level") or "info")
    levels = _dict(advanced.get("log_namespaced_levels"))
    return {
        "availability": _on_off(_dict(config.get("availability")).get("enabled")),
        "homeassistant": _on_off(_dict(config.get("homeassistant")).get("enabled")),
        "log_level": log_level,
        "mqtt_log": str(levels.get(MQTT_NAMESPACE) or log_level),
        "last_seen": str(advanced.get("last_seen") or "disable"),
        "elapsed": _on_off(advanced.get("elapsed")),
    }


def details(info):
    """what the doctor needs to know in addition"""
    coordinator = _dict(info.get("coordinator"))
    return {
        "version": str(info.get("version", "")),
        "adapter": str(coordinator.get("type") or ""),
        "address": str(coordinator.get("ieee_address") or ""),
        "channel": _dict(info.get("network")).get("channel"),
    }


def parse(text):
    """'availability:on,log_level:info' -> {setting: value}, ValueError with
    a text for the user"""
    wanted = {}
    for part in str(text).split(","):
        name, _, value = part.strip().partition(":")
        if name not in VALUES:
            raise ValueError(f"unknown setting {name}, use {', '.join(VALUES)}")
        if value not in VALUES[name]:
            raise ValueError(f"{name}: use {', '.join(VALUES[name])}")
        wanted[name] = value
    return wanted


def options(wanted):
    """{setting: value} -> options for bridge/request/options"""
    result = {}
    advanced = {}
    for name, value in wanted.items():
        if name in ("availability", "homeassistant"):
            result[name] = {"enabled": value == "on"}
        elif name == "mqtt_log":
            advanced["log_namespaced_levels"] = {MQTT_NAMESPACE: value}
        elif name == "elapsed":
            advanced[name] = value == "on"
        else:
            advanced[name] = value
    if advanced:
        result["advanced"] = advanced
    return result
