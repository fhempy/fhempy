"""Home Assistant entities as readings and set commands of FHEM devices.

A device of Home Assistant has several entities: a robot is one "vacuum", a
few sensors, switches and buttons. All of them become one FHEM device. The
main entity uses the plain names (state, on, desired-temp, start), the others
are named after themselves (battery, child_lock, map).

Everything here works on the plain JSON of ha_host.py, without Home Assistant.
"""

import datetime
import math
import re

from .. import utils

UNAVAILABLE = "unavailable"
UNKNOWN = "unknown"

# the entity a device is about, the first one found is the main entity
MAIN_DOMAINS = (
    "vacuum",
    "lawn_mower",
    "climate",
    "water_heater",
    "humidifier",
    "media_player",
    "light",
    "cover",
    "valve",
    "fan",
    "lock",
    "alarm_control_panel",
    "siren",
    "switch",
    "weather",
)
GENERIC_TYPES = {
    "climate": "thermostat",
    "cover": "blind",
    "light": "light",
    "lock": "lock",
    "media_player": "media",
    "switch": "switch",
    "vacuum": "vacuum",
}
ICONS = {
    "alarm_control_panel": "secur_alarm",
    "camera": "it_camera",
    "climate": "sani_heating",
    "cover": "fts_shutter_50",
    "fan": "vent_ventilation",
    "humidifier": "temp_humidity",
    "lawn_mower": "scene_robo_lawnmower",
    "light": "light_control",
    "lock": "status_locked",
    "media_player": "it_television",
    "switch": "message_socket",
    "vacuum": "vacuum_top",
    "water_heater": "sani_water_hot",
    "weather": "weather_sun",
}
# readings of the module, entities can't use these names
RESERVED = {
    "state",
    "connection",
    "last_error",
    "last_picture",
    "model",
    "manufacturer",
    "firmware",
    "pictures",
    "save_picture",
}
OPENED = {"door", "window", "opening", "garage_door"}

# attributes which describe the entity instead of its state
HIDDEN = {
    "access_token",
    "assumed_state",
    "attribution",
    "auto_update",
    "code_arm_required",
    "code_format",
    "color_mode",
    "device_class",
    "display_precision",
    "editable",
    "entity_picture",
    "entity_picture_local",
    "event_types",
    "friendly_name",
    "icon",
    "options",
    "release_url",
    "restored",
    "state_class",
    "supported_color_modes",
    "supported_features",
    "unit_of_measurement",
    "xy_color",
}
HIDDEN_PARTS = re.compile(r"(?:^(?:min|max)_)|(?:_(?:step|modes|list|unit)$)")
# lights: the names FHEM users know instead of these
LIGHT_HIDDEN = {
    "brightness",
    "color_temp",
    "color_temp_kelvin",
    "hs_color",
    "rgb_color",
    "rgbw_color",
    "rgbww_color",
}
RENAMED = {
    "climate": {"temperature": "desired-temp", "current_temperature": "temperature"},
    "water_heater": {
        "temperature": "desired-temp",
        "current_temperature": "temperature",
    },
    "humidifier": {"humidity": "desired-humidity", "current_humidity": "humidity"},
    "cover": {"current_position": "position", "current_tilt_position": "tilt"},
    "valve": {"current_position": "position"},
    "fan": {"percentage": "speed"},
    "vacuum": {"battery_level": "battery"},
}
RENAMED["climate"].update({"humidity": "desired-humidity"})
RENAMED["climate"].update({"current_humidity": "humidity"})


class CommandError(ValueError):
    """The value of a set command is wrong, the text is for the user."""


def clean_name(text):
    """name of a reading or command"""
    name = utils.gen_reading_name(str(text or ""))
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9_.]", "_", name)).strip("_")


def option(text):
    """FHEM separates options with a space, widgets their values with ','"""
    return re.sub(r"[\s,:]+", "_", str(text)).strip("_") or "_"


def to_number(value, low=None, high=None):
    try:
        number = float(str(value).replace(",", "."))
    except ValueError:
        raise CommandError(f"{value} is not a number") from None
    if not math.isfinite(number):
        raise CommandError(f"{value} is not a number")
    if (low is not None and number < low) or (high is not None and number > high):
        raise CommandError(f"{value} is not between {low:g} and {high:g}")
    return int(number) if number.is_integer() else number


def local_time(text):
    """2026-12-28T16:48:27+00:00 as FHEM writes times"""
    try:
        value = datetime.datetime.fromisoformat(str(text))
    except ValueError:
        return str(text)
    if value.tzinfo is not None:
        value = value.astimezone()
    return value.strftime("%Y-%m-%d %H:%M:%S")


def rounded(text):
    """Sensors calculate with more digits than anybody wants to read"""
    text = str(text)
    if not re.fullmatch(r"-?\d+\.\d{4,}", text):
        return text
    return f"{float(text):.3f}".rstrip("0").rstrip(".")


def text_of(value):
    """Value of an attribute as reading"""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "on" if value else "off"
    if isinstance(value, float):
        return f"{round(value, 4):g}" if abs(value) < 1e5 else str(round(value, 4))
    if isinstance(value, (list, tuple)):
        return ",".join(text_of(v) for v in value)
    return str(value)


# --- set commands ---------------------------------------------------------------


class Command:
    """One set command: what it calls and which widget FHEMWEB shows"""

    def __init__(self, service, value=None, options=None, data=None, domain=None):
        """value: function(text) -> data of the call, None: without a value"""
        self.service = service
        self.value = value
        self.options = options
        self.data = data or {}
        self.domain = domain

    def call(self, text=None):
        if self.value is None:
            return dict(self.data)
        if text is None or str(text) == "":
            raise CommandError("a value is missing")
        return {**self.data, **self.value(str(text))}


def _choice(service, key, values, convert=lambda v: v):
    values = [v for v in values or [] if v is not None]

    def value(text):
        for item in values:
            if text in (str(item), option(item)):
                return {key: convert(item)}
        raise CommandError(
            f"{text} is unknown, use one of {', '.join(option(v) for v in values)}"
        )

    return Command(service, value, ",".join(option(v) for v in values))


def _number(service, key, low, high, step, factor=1):
    def value(text):
        number = to_number(text, low, high)
        return {key: number * factor if factor != 1 else number}

    decimals = 0 if float(step).is_integer() else 1
    slider = f"slider,{low:g},{step:g},{high:g}"
    # hundreds of steps don't fit on a slider
    many = (high - low) / step > 1000
    return Command(service, value, "textField" if many else f"{slider},{decimals}")


def _on_off(service, key):
    def value(text):
        if text.lower() not in ("on", "off"):
            raise CommandError("use on or off")
        return {key: text.lower() == "on"}

    return Command(service, value, "on,off")


def _text(service, key, convert=str):
    return Command(service, lambda text: {key: convert(text)}, "textField")


def _color(text):
    match = re.fullmatch(r"#?([0-9a-fA-F]{6})", text)
    if not match:
        raise CommandError(f"{text} is no color, use e.g. FF8800")
    value = match.group(1)
    return {"rgb_color": [int(value[i : i + 2], 16) for i in (0, 2, 4)]}


def _switchable(features, on_bit, off_bit):
    commands = {}
    if features & on_bit:
        commands["on"] = Command("turn_on")
    if features & off_bit:
        commands["off"] = Command("turn_off")
    if len(commands) == 2:
        commands["toggle"] = Command("toggle")
    return commands


def _light(attrs, features):
    commands = _switchable(3, 1, 2)
    modes = set(attrs.get("supported_color_modes") or [])
    if modes - {"onoff", "unknown"}:
        commands["pct"] = _number("turn_on", "brightness_pct", 0, 100, 1)
    if modes & {"hs", "rgb", "rgbw", "rgbww", "xy"}:
        commands["rgb"] = Command("turn_on", _color, "colorpicker,RGB")
    if "color_temp" in modes:
        low = attrs.get("min_color_temp_kelvin") or 2000
        high = attrs.get("max_color_temp_kelvin") or 6500
        ct = _number("turn_on", "color_temp_kelvin", low, high, 50)
        ct.options = f"colorpicker,CT,{low:g},50,{high:g}"
        commands["ct"] = ct
    if features & 4 and attrs.get("effect_list"):
        commands["effect"] = _choice("turn_on", "effect", attrs["effect_list"])
    return commands


def _climate_limits(attrs, low, high, step):
    commands = {}
    # Home Assistant needs both limits in one call
    for name, other in (
        ("target_temp_low", "target_temp_high"),
        ("target_temp_high", "target_temp_low"),
    ):
        if attrs.get(other) is not None:
            command = _number("set_temperature", name, low, high, step)
            command.data = {other: attrs[other]}
            commands[name] = command
    return commands


def _climate(attrs, features):
    commands = _switchable(features, 256, 128)
    commands.pop("toggle", None)
    low, high = attrs.get("min_temp") or 5, attrs.get("max_temp") or 35
    step = attrs.get("target_temp_step") or 0.5
    if features & 1:
        commands["desired-temp"] = _number(
            "set_temperature", "temperature", low, high, step
        )
    if features & 2:
        commands.update(_climate_limits(attrs, low, high, step))
    if features & 4:
        commands["desired-humidity"] = _number(
            "set_humidity",
            "humidity",
            attrs.get("min_humidity") or 0,
            attrs.get("max_humidity") or 100,
            1,
        )
    commands["hvac_mode"] = _choice(
        "set_hvac_mode", "hvac_mode", attrs.get("hvac_modes")
    )
    for bit, name in (
        (8, "fan_mode"),
        (16, "preset_mode"),
        (32, "swing_mode"),
        (512, "swing_horizontal_mode"),
    ):
        if features & bit:
            commands[name] = _choice(f"set_{name}", name, attrs.get(f"{name}s"))
    return commands


def _water_heater(attrs, features):
    commands = {}
    if features & 8:
        commands.update(on=Command("turn_on"), off=Command("turn_off"))
    if features & 1:
        commands["desired-temp"] = _number(
            "set_temperature",
            "temperature",
            attrs.get("min_temp") or 30,
            attrs.get("max_temp") or 70,
            attrs.get("target_temp_step") or 0.5,
        )
    if features & 2:
        commands["operation_mode"] = _choice(
            "set_operation_mode", "operation_mode", attrs.get("operation_list")
        )
    if features & 4:
        commands["away_mode"] = _on_off("set_away_mode", "away_mode")
    return commands


def _humidifier(attrs, features):
    commands = _switchable(3, 1, 2)
    commands["desired-humidity"] = _number(
        "set_humidity",
        "humidity",
        attrs.get("min_humidity") or 0,
        attrs.get("max_humidity") or 100,
        attrs.get("target_humidity_step") or 1,
    )
    if features & 1:
        commands["mode"] = _choice("set_mode", "mode", attrs.get("available_modes"))
    return commands


def _by_feature(features, table):
    return {
        name: Command(service) for bit, name, service in table if features & bit == bit
    }


def _vacuum(attrs, features):
    commands = _by_feature(
        features,
        (
            (8192, "start", "start"),
            (4, "pause", "pause"),
            (8, "stop", "stop"),
            (16, "return_to_base", "return_to_base"),
            (1024, "clean_spot", "clean_spot"),
            (512, "locate", "locate"),
        ),
    )
    if features & 32:
        commands["fan_speed"] = _choice(
            "set_fan_speed", "fan_speed", attrs.get("fan_speed_list")
        )
    if features & 256:
        commands["send_command"] = _text("send_command", "command")
    return commands


def _lawn_mower(attrs, features):
    return _by_feature(
        features,
        (
            (1, "start", "start_mowing"),
            (2, "pause", "pause"),
            (4, "dock", "dock"),
            (8, "stop", "stop"),
        ),
    )


def _cover(attrs, features):
    commands = _by_feature(
        features,
        (
            (1, "open", "open_cover"),
            (2, "close", "close_cover"),
            (8, "stop", "stop_cover"),
            (16, "open_tilt", "open_cover_tilt"),
            (32, "close_tilt", "close_cover_tilt"),
            (64, "stop_tilt", "stop_cover_tilt"),
        ),
    )
    if features & 4:
        commands["position"] = _number("set_cover_position", "position", 0, 100, 1)
    if features & 128:
        commands["tilt"] = _number(
            "set_cover_tilt_position", "tilt_position", 0, 100, 1
        )
    return commands


def _valve(attrs, features):
    commands = _by_feature(
        features,
        (
            (1, "open", "open_valve"),
            (2, "close", "close_valve"),
            (8, "stop", "stop_valve"),
        ),
    )
    if features & 4:
        commands["position"] = _number("set_valve_position", "position", 0, 100, 1)
    return commands


def _fan(attrs, features):
    commands = _switchable(features, 32, 16)
    if features & 1:
        step = attrs.get("percentage_step") or 1
        commands["speed"] = _number(
            "set_percentage", "percentage", 0, 100, max(1, round(step))
        )
    if features & 2:
        commands["oscillating"] = _on_off("oscillate", "oscillating")
    if features & 4:
        commands["direction"] = _choice(
            "set_direction", "direction", ["forward", "reverse"]
        )
    if features & 8:
        commands["preset_mode"] = _choice(
            "set_preset_mode", "preset_mode", attrs.get("preset_modes")
        )
    return commands


def _lock(attrs, features):
    commands = {"lock": Command("lock"), "unlock": Command("unlock")}
    if features & 1:
        commands["open"] = Command("open")
    return commands


def _media_player(attrs, features):
    commands = _switchable(features, 128, 256)
    commands.update(
        _by_feature(
            features,
            (
                (16384, "play", "media_play"),
                (1, "pause", "media_pause"),
                (4096, "stop", "media_stop"),
                (32, "next", "media_next_track"),
                (16, "previous", "media_previous_track"),
            ),
        )
    )
    if features & (4 | 1024):
        commands["volumeUp"] = Command("volume_up")
        commands["volumeDown"] = Command("volume_down")
    if features & 4:
        commands["volume"] = _number(
            "volume_set", "volume_level", 0, 100, 1, factor=0.01
        )
    if features & 8:
        commands["mute"] = _on_off("volume_mute", "is_volume_muted")
    if features & 2048 and attrs.get("source_list"):
        commands["source"] = _choice("select_source", "source", attrs["source_list"])
    if features & 65536 and attrs.get("sound_mode_list"):
        commands["sound_mode"] = _choice(
            "select_sound_mode", "sound_mode", attrs["sound_mode_list"]
        )
    if features & 512:
        # an address, or on a TV also the name of an app
        def media(text):
            kind = "url" if "://" in text else "app"
            return {"media_content_id": text, "media_content_type": kind}

        commands["play_media"] = Command("play_media", media, "textField")
    return commands


def _alarm(attrs, features):
    code = bool(attrs.get("code_format"))
    commands = {}
    for bit, name in (
        (1, "arm_home"),
        (2, "arm_away"),
        (4, "arm_night"),
        (32, "arm_vacation"),
        (16, "arm_custom_bypass"),
    ):
        if features & bit:
            with_code = code and attrs.get("code_arm_required", True)
            service = f"alarm_{name}"
            commands[name] = _text(service, "code") if with_code else Command(service)
    commands["disarm"] = (
        _text("alarm_disarm", "code") if code else Command("alarm_disarm")
    )
    if features & 8:
        commands["trigger"] = Command("alarm_trigger")
    return commands


def _siren(attrs, features):
    commands = _switchable(features, 1, 2)
    if features & 4 and attrs.get("available_tones"):
        tones = attrs["available_tones"]
        if isinstance(tones, dict):
            tones = list(tones.values())
        commands["tone"] = _choice("turn_on", "tone", tones)
    if features & 8:
        commands["volume"] = _number("turn_on", "volume_level", 0, 100, 1, factor=0.01)
    return commands


def _remote(attrs, features):
    commands = _switchable(3, 1, 2)
    commands["send_command"] = _text(
        "send_command", "command", lambda text: text.split()
    )
    if features & 4 and attrs.get("activity_list"):
        commands["activity"] = _choice("turn_on", "activity", attrs["activity_list"])
    return commands


COMPLEX = {
    "alarm_control_panel": _alarm,
    "climate": _climate,
    "cover": _cover,
    "fan": _fan,
    "humidifier": _humidifier,
    "lawn_mower": _lawn_mower,
    "light": _light,
    "lock": _lock,
    "media_player": _media_player,
    "remote": _remote,
    "siren": _siren,
    "vacuum": _vacuum,
    "valve": _valve,
    "water_heater": _water_heater,
}


def _time(text):
    match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)(:[0-5]\d)?", text)
    if not match:
        raise CommandError(f"{text} is no time, use e.g. 07:30")
    return {"time": f"{int(match[1]):02d}:{match[2]}{match[3] or ':00'}"}


def _switch_value(text):
    if text not in ("on", "off", "toggle"):
        raise CommandError("use on, off or toggle")
    return {}


def _on_off_value(text):
    if text not in ("on", "off"):
        raise CommandError("use on or off")
    return {}


def _simple(domain, attrs):
    """An entity with one value: the command has the name of its reading"""
    if domain == "switch":
        return Command("turn_{value}", _switch_value, "on,off,toggle")
    if domain == "button":
        return Command("press")
    if domain == "scene":
        return Command("turn_on")
    if domain == "number":
        return _number(
            "set_value",
            "value",
            attrs.get("min", 0),
            attrs.get("max", 100),
            attrs.get("step") or 1,
        )
    if domain == "select":
        return _choice("select_option", "option", attrs.get("options"))
    if domain == "time":
        return Command("set_value", _time, "time")
    if domain == "text":
        return _text("set_value", "value")
    if domain == "update" and (attrs.get("supported_features") or 0) & 1:
        return Command("install")
    return None


# --- entities ---------------------------------------------------------------------


class Entity:
    """One entity of Home Assistant, its latest state and its names in FHEM"""

    def __init__(self, info):
        self.info = info
        self.entity_id = info["entity_id"]
        self.domain = info["domain"]
        self.name = ""
        self.is_main = False
        self.state = None
        self.attributes = {}
        # calculated when somebody needs them, None: not since the last change
        self._readings = None
        self._commands = None

    def update(self, state, attributes=None):
        """attributes: None if only the state changed.
        Returns True if anything changed"""
        same = attributes is None or attributes == self.attributes
        if same and state == self.state:
            return False
        self._readings = None
        self.state = state
        if not same:
            self.attributes = attributes
            self._commands = None
        return True

    def rename(self, name, is_main):
        self.name = name
        self.is_main = is_main
        self._readings = self._commands = None

    @property
    def available(self):
        return self.state not in (None, UNAVAILABLE)

    def _prefixed(self, name):
        return name if self.is_main else f"{self.name}_{name}"

    # --- readings -----------------------------------------------------------------

    def _is_number(self):
        attrs = self.attributes
        return self.domain == "number" or bool(
            attrs.get("state_class") or attrs.get("unit_of_measurement")
        )

    def _state_text(self):
        attrs = self.attributes
        if self.domain == "binary_sensor" and attrs.get("device_class") in OPENED:
            return {"on": "open", "off": "closed"}.get(self.state, self.state)
        if self.domain == "event":
            return text_of(attrs.get("event_type"))
        if self.domain == "update" and self.state in ("on", "off"):
            return "available" if self.state == "on" else "up to date"
        if self.domain == "select":
            return option(self.state)
        if attrs.get("device_class") == "timestamp":
            return local_time(self.state)
        if self._is_number():
            return rounded(self.state)
        return str(self.state)

    def _light_readings(self):
        attrs = self.attributes
        result = {}
        if attrs.get("supported_color_modes") not in (None, ["onoff"]):
            brightness = attrs.get("brightness") if self.state == "on" else 0
            if brightness is not None:
                # 1 of 255 is still on
                pct = round(brightness * 100 / 255)
                result["pct"] = str(max(1, pct) if brightness else 0)
        if attrs.get("rgb_color"):
            result["rgb"] = "%02X%02X%02X" % tuple(attrs["rgb_color"][:3])
        if attrs.get("color_temp_kelvin"):
            result["ct"] = str(attrs["color_temp_kelvin"])
        return result

    def _attribute_readings(self):
        result = {}
        renamed = RENAMED.get(self.domain, {})
        for key, value in self.attributes.items():
            if key in HIDDEN or HIDDEN_PARTS.search(key) or isinstance(value, dict):
                continue
            if self.domain == "light" and key in LIGHT_HIDDEN:
                continue
            if self.domain == "media_player":
                if key == "volume_level":
                    result["volume"] = "" if value is None else str(round(value * 100))
                    continue
                if key == "is_volume_muted":
                    key = "mute"
            if isinstance(value, list) and value and isinstance(value[0], (dict, list)):
                continue
            if isinstance(value, str) and key.endswith(("_mode", "effect", "source")):
                # like the values of the set command
                value = option(value)
            result[renamed.get(key, clean_name(key))] = text_of(value)
        if self.domain == "light":
            result.update(self._light_readings())
        return result

    def _camera_readings(self):
        result = {self.name: self._state_text()}
        if self.info.get("motion_detection"):
            enabled = self.attributes.get("motion_detection")
            result[f"{self.name}_motion_detection"] = text_of(bool(enabled))
        return result

    def readings(self):
        """{reading: text}, empty if the device is not reachable"""
        if self._readings is None:
            self._readings = self._get_readings()
        return self._readings

    def _version_readings(self):
        return {
            f"{self.name}_{name}": str(self.attributes[name])
            for name in ("installed_version", "latest_version")
            if self.attributes.get(name)
        }

    def _get_readings(self):
        if self.domain == "camera" and self.available:
            return self._camera_readings()
        if not self.available or self.domain in ("button", "image", "scene"):
            return {}
        result = {}
        if self.state == UNKNOWN and (self._is_number() or self.domain == "event"):
            # no value, the last one stays
            return {}
        if self.domain in COMPLEX or self.domain == "weather":
            for name, text in self._attribute_readings().items():
                result[self._prefixed(name)] = text
        # last: an attribute may also have the name state
        result["state" if self.is_main else self.name] = self._state_text()
        if self.domain == "update":
            result.update(self._version_readings())
        return result

    # --- set commands ---------------------------------------------------------------

    def _camera_commands(self):
        commands = {}
        if int(self.attributes.get("supported_features") or 0) & 1:
            commands[self.name] = Command("turn_{value}", _on_off_value, "on,off")
        if self.info.get("motion_detection"):
            commands[f"{self.name}_motion_detection"] = Command(
                "{value}_motion_detection", _on_off_value, "on,off"
            )
        return commands

    def commands(self):
        """{command: Command}, the same object as long as they are the same"""
        if self._commands is None:
            self._commands = self._get_commands()
        return self._commands

    def _named_commands(self, commands):
        """of an entity which isn't the main one"""
        result = {self._prefixed(name): c for name, c in commands.items()}
        if "on" in commands and "off" in commands:
            # like a switch: set <device> <name> on
            for name in ("on", "off", "toggle"):
                result.pop(self._prefixed(name), None)
            result[self.name] = _simple("switch", self.attributes)
        return result

    def _get_commands(self):
        attrs = self.attributes
        if self.domain == "camera":
            return self._camera_commands()
        features = int(attrs.get("supported_features") or 0)
        if self.domain in COMPLEX:
            commands = COMPLEX[self.domain](attrs, features)
            commands = {k: c for k, c in commands.items() if c.options != ""}
            return commands if self.is_main else self._named_commands(commands)
        if self.domain == "switch" and self.is_main:
            return _switchable(3, 1, 2)
        command = _simple(self.domain, attrs)
        if command is None or command.options == "":
            return {}
        name = f"{self.name}_install" if self.domain == "update" else self.name
        return {name: command}

    def call(self, name, text=None):
        """(domain, service, data) for the set command name"""
        command = self.commands().get(name)
        if command is None:
            raise CommandError(f"{name} is not possible at the moment")
        data = command.call(text)
        service = command.service
        if service == "turn_{value}":
            service = "toggle" if text == "toggle" else f"turn_{text}"
        elif service == "{value}_motion_detection":
            service = f"{'enable' if text == 'on' else 'disable'}_motion_detection"
        return command.domain or self.domain, service, data


def _identical(parts, others):
    return len(parts) == len(others) and all(
        a is c and b is d for (a, b), (c, d) in zip(parts, others)
    )


class Device:
    """A device of Home Assistant with all its entities"""

    def __init__(self, names=None):
        # unique id of the entity -> name, stored: readings keep their names
        self.names = names if names is not None else {}
        self.entities = {}
        self.main = None
        self.is_camera = False
        self._commands = {}
        # the commands of each entity self._commands was made of
        self._parts = None

    def add(self, info):
        old = self.entities.get(info["entity_id"])
        entity = Entity(info)
        if old is not None:
            entity.update(old.state, old.attributes)
        self.entities[entity.entity_id] = entity
        self._arrange()
        return entity

    def remove(self, entity_id):
        if self.entities.pop(entity_id, None) is not None:
            self._arrange()

    def _arrange(self):
        """Chooses the main entity and names the others"""
        entities = sorted(self.entities.values(), key=lambda e: e.info["unique"])

        def rank(entity):
            return (
                entity.info.get("category") is not None,
                not entity.info.get("main"),
                MAIN_DOMAINS.index(entity.domain),
            )

        possible = [e for e in entities if e.domain in MAIN_DOMAINS]
        named = [e for e in possible if e.info.get("main")]
        self.is_camera = any(e.domain == "camera" for e in entities)
        if not named and not self.is_camera:
            # e.g. the only light of the device, but not one of four switches
            # and not the light of a camera
            best = min((MAIN_DOMAINS.index(e.domain) for e in possible), default=None)
            named = [
                e
                for e in possible
                if MAIN_DOMAINS.index(e.domain) == best and not e.info.get("category")
            ]
            named = named if len(named) == 1 else []
        self.main = min(named, key=rank, default=None)
        for entity in entities:
            is_main = entity is self.main
            entity.rename(entity.name if is_main else self._name(entity), is_main)

    def _name(self, entity):
        unique = entity.info["unique"]
        if unique in self.names:
            return self.names[unique]
        base = clean_name(entity.info.get("name")) or entity.domain
        if not re.match(r"[a-z]", base):
            base = f"{entity.domain}_{base}"
        used = set(self.names.values()) | RESERVED
        if self.main is not None:
            # e.g. the sensor "temperature" next to a thermostat
            used |= set(self.main.readings()) | set(self.main.commands())
        name = base
        if name in used:
            name = f"{base}_{entity.domain}"
        number = 2
        while name in used:
            name = f"{base}_{entity.domain}_{number}"
            number += 1
        self.names[unique] = name
        return name

    @property
    def available(self):
        """None as long as no entity reported a state"""
        states = [e for e in self.entities.values() if e.state is not None]
        if self.main is not None and self.main.state is not None:
            return self.main.available
        return any(e.available for e in states) if states else None

    def commands(self):
        """{command: (entity, Command)}, the same object as long as they are the
        same"""
        parts = [
            (entity, entity.commands())
            for entity in self.entities.values()
            if entity.state is not None
        ]
        if self._parts is not None and _identical(parts, self._parts):
            return self._commands
        self._parts, self._commands = parts, {}
        for entity, commands in sorted(parts, key=lambda p: not p[0].is_main):
            for name, command in commands.items():
                self._commands.setdefault(name, (entity, command))
        return self._commands

    def attributes(self):
        """default attributes of the FHEM device"""
        domain = "camera" if self.is_camera else ""
        domain = self.main.domain if self.main else domain
        web_cmd = {
            "climate": "desired-temp:hvac_mode",
            "cover": "open:close:stop",
            "light": "on:off:pct",
            "vacuum": "start:pause:return_to_base",
            "lawn_mower": "start:pause:dock",
            "media_player": "volume",
            "switch": "on:off",
        }.get(domain, "")
        commands = self.commands()
        web_cmd = ":".join(c for c in web_cmd.split(":") if c in commands)
        attrs = {
            "icon": ICONS.get(domain, "it_wifi"),
            "genericDeviceType": GENERIC_TYPES.get(domain),
            "webCmd": web_cmd,
        }
        return {k: v for k, v in attrs.items() if v}
