"""ESPHome entities as FHEM readings and set commands.

No FHEM access here: every entity knows its readings (readings()) and its set
commands (sets()), send() runs a command on the ESP. build() creates the
entities of a device and picks its main function, e.g. the relay of a plug:
this one gets the short names on, off, pct... and the state reading, all
others are prefixed with their name (status_led_on).
"""

import math
import re
from datetime import datetime

from aioesphomeapi import model

from .. import utils
from ..core import mqtt_ha

ON, OFF = "on", "off"
UNKNOWN = "unknown"
ON_OFF = "on,off"
PERCENT_SLIDER = "slider,0,1,100"
# state texts and icons of binary sensors are the same as for MQTT devices
BINARY_STATES = mqtt_ha.BINARY_STATES
# device classes of the standard readings, e.g. temperature, which dashboard,
# Matter bridge and other modules know
STANDARD_READINGS = (
    "temperature",
    "humidity",
    "illuminance",
    "pressure",
    "power",
    "energy",
)
# measured values which say nothing about the main function
SECONDARY_CLASSES = ("battery", "voltage", "signal_strength", "duration", "timestamp")
GENERIC_BINARY = {
    "door": "contact",
    "garage_door": "contact",
    "window": "contact",
    "opening": "contact",
    "motion": "motion",
    "occupancy": "motion",
    "presence": "motion",
}


class CommandError(Exception):
    """wrong value of a set command, the text is shown to the user"""


def clean_name(text):
    """reading and command name of an entity or action"""
    name = utils.gen_reading_name(str(text or ""))
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9_.]", "_", name)).strip("_")


def option(text):
    """FHEM separates options with a space, widgets their values with ','"""
    return re.sub(r"[\s,:]+", "_", str(text)).strip("_")


def enum_name(value):
    return UNKNOWN if value is None else value.name.lower()


def number_text(value, decimals=None):
    if value is None or math.isnan(value) or math.isinf(value):
        return UNKNOWN
    if decimals is not None:
        return f"{value:.{max(0, decimals)}f}"
    return f"{round(value, 4):g}" if abs(value) < 1e5 else str(round(value, 4))


def to_number(value, low=None, high=None):
    try:
        number = float(str(value).replace(",", "."))
    except ValueError:
        raise CommandError(f"{value} is not a number") from None
    if not math.isfinite(number):
        raise CommandError(f"{value} is not a number")
    if low is not None and high is not None and low < high:
        if not low <= number <= high:
            raise CommandError(
                f"{value} is out of range "
                f"({number_text(low)} to {number_text(high)})"
            )
    return number


def to_bool(value):
    text = str(value).strip().lower()
    if text in (ON, "1", "true", "yes"):
        return True
    if text in (OFF, "0", "false", "no"):
        return False
    raise CommandError(f"{value} is neither on nor off")


def percent(value):
    return round(to_number(value, 0, 100)) / 100


def slider(low, step, high):
    values = [low, step or 1, high]
    floats = any(not float(v).is_integer() for v in values)
    text = "slider," + ",".join(number_text(v) for v in values)
    return text + ",1" if floats else text


class Entity:
    """info: EntityInfo of aioesphomeapi"""

    # can be the main function of the device
    actuator = False
    # readings without a set command of the same name
    EXTRA = ()
    generic = None

    def __init__(self, info):
        self.info = info
        self.primary = False
        # reading name, "state" of the main function
        self.name = ""

    @property
    def key(self):
        return (type(self), self.info.device_id, self.info.key)

    @property
    def diagnostic(self):
        category = self.info.entity_category
        return category is not None and category != model.EntityCategory.NONE

    def cmd(self, name):
        """command or additional reading of the entity"""
        return name if self.primary else f"{self.name}_{name}"

    @property
    def reading(self):
        return "state" if self.primary else self.name

    def readings(self, state):
        """{reading: value} of a state message"""
        return {}

    def sets(self):
        """{command: (action, FHEM widget or None for no argument)}"""
        return {}

    def send(self, client, action, value):
        """runs the command, raises CommandError for a wrong value"""

    def web_cmd(self):
        return ""

    def _choices(self, values):
        """{text in FHEM: value of the ESP}"""
        return {option(value): value for value in values if option(value)}

    def _choose(self, choices, value):
        if value in choices:
            return choices[value]
        for known in choices.values():
            if known == value:
                return known
        raise CommandError(f"{value} is unknown, use one of {', '.join(choices)}")


class Switch(Entity):
    actuator = True
    generic = "switch"

    def readings(self, state):
        return {self.reading: ON if state.state else OFF}

    def sets(self):
        return {
            self.cmd(ON): (ON, None),
            self.cmd(OFF): (OFF, None),
            self.cmd("toggle"): ("toggle", None),
        }

    def switch(self, client, on, **kwargs):
        client.switch_command(self.info.key, on, device_id=self.info.device_id)

    def __init__(self, info):
        super().__init__(info)
        self._on = False

    def note(self, state):
        self._on = bool(state.state)

    def send(self, client, action, value):
        self.switch(client, not self._on if action == "toggle" else action == ON)

    def web_cmd(self):
        return "on:off"


class Light(Switch):
    generic = "light"

    def __init__(self, info):
        super().__init__(info)
        self._modes = []
        self._effects = self._choices(info.effects)

    def set_api_version(self, version):
        self._modes = [int(m) for m in self.info.supported_color_modes_compat(version)]

    def _mode_with(self, capability):
        """color mode of the light with the capability, None without"""
        return next((m for m in self._modes if m & capability), None)

    @property
    def _brightness(self):
        return self._mode_with(model.LightColorCapability.BRIGHTNESS)

    @property
    def _rgb(self):
        return self._mode_with(model.LightColorCapability.RGB)

    @property
    def _ct(self):
        cap = model.LightColorCapability
        mode = self._mode_with(cap.COLOR_TEMPERATURE)
        return mode or self._mode_with(cap.COLD_WARM_WHITE)

    @property
    def _white(self):
        return self._mode_with(model.LightColorCapability.WHITE)

    def _kelvin_range(self):
        low = self.info.max_mireds or 500
        high = self.info.min_mireds or 153
        return round(1e6 / low), round(1e6 / high)

    def readings(self, state):
        result = super().readings(state)
        if self._brightness is not None:
            # a light which is off is 0 % bright for sliders and other modules
            level = max(1, round(state.brightness * 100)) if state.state else 0
            result[self.cmd("pct")] = level
        if self._rgb is not None:
            result[self.cmd("rgb")] = "".join(
                f"{round(min(1, max(0, c)) * state.color_brightness * 255):02X}"
                for c in (state.red, state.green, state.blue)
            )
        if self._ct is not None and state.color_temperature > 0:
            result[self.cmd("ct")] = round(1e6 / state.color_temperature)
        if self._white is not None:
            result[self.cmd("white")] = round(state.white * 100)
        if self._effects:
            result[self.cmd("effect")] = option(state.effect) or "None"
        return result

    def sets(self):
        result = super().sets()
        if self._brightness is not None:
            result[self.cmd("pct")] = ("pct", PERCENT_SLIDER)
        if self._rgb is not None:
            result[self.cmd("rgb")] = ("rgb", "colorpicker,RGB")
        if self._ct is not None:
            low, high = self._kelvin_range()
            result[self.cmd("ct")] = ("ct", f"colorpicker,CT,{low},10,{high}")
        if self._white is not None:
            result[self.cmd("white")] = ("white", PERCENT_SLIDER)
        if self._effects:
            names = [n for n in self._effects if n != "None"]
            result[self.cmd("effect")] = ("effect", ",".join(["None"] + names))
        return result

    def switch(self, client, on, **kwargs):
        client.light_command(
            self.info.key, state=on, device_id=self.info.device_id, **kwargs
        )

    def send(self, client, action, value):
        if action == "pct":
            level = percent(value)
            if level <= 0:
                self.switch(client, False)
            else:
                self.switch(client, True, brightness=level)
        elif action == "rgb":
            match = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(value))
            if not match:
                raise CommandError(f"{value} is no color like FF8000")
            rgb = [c / 255 for c in bytes.fromhex(match.group(1))]
            # like Home Assistant: the color scaled to full, its brightness extra
            level = max(rgb)
            self.switch(
                client,
                True,
                color_mode=self._rgb,
                rgb=tuple(c / level if level else 0 for c in rgb),
                color_brightness=level,
            )
        elif action == "ct":
            low, high = self._kelvin_range()
            kelvin = min(high, max(low, to_number(value) or low))
            self._send_ct(client, 1e6 / kelvin)
        elif action == "white":
            self.switch(client, True, color_mode=self._white, white=percent(value))
        elif action == "effect":
            effects = {"None": "None", **self._effects}
            self.switch(client, True, effect=self._choose(effects, value))
        else:
            super().send(client, action, value)

    def _send_ct(self, client, mireds):
        cap = model.LightColorCapability
        if self._ct & cap.COLOR_TEMPERATURE:
            self.switch(client, True, color_mode=self._ct, color_temperature=mireds)
            return
        # cold and warm white channels: the mix gives the temperature
        cold = self.info.min_mireds or 153
        warm = self.info.max_mireds or 500
        share = (mireds - cold) / (warm - cold) if warm > cold else 0
        level = max(share, 1 - share)
        self.switch(
            client,
            True,
            color_mode=self._ct,
            cold_white=(1 - share) / level,
            warm_white=share / level,
        )

    def web_cmd(self):
        parts = ["on", "off"]
        if self._brightness is not None:
            parts.insert(0, "pct")
        if self._rgb is not None:
            parts.insert(1, "rgb")
        return ":".join(parts)


class Siren(Switch):
    generic = "switch"

    def __init__(self, info):
        super().__init__(info)
        self._tones = self._choices(info.tones)

    def sets(self):
        result = super().sets()
        if self._tones:
            result[self.cmd("tone")] = ("tone", ",".join(self._tones))
        return result

    def switch(self, client, on, **kwargs):
        client.siren_command(
            self.info.key, state=on, device_id=self.info.device_id, **kwargs
        )

    def send(self, client, action, value):
        if action == "tone":
            self.switch(client, True, tone=self._choose(self._tones, value))
        else:
            super().send(client, action, value)


class Fan(Switch):
    generic = "fan"

    def __init__(self, info):
        super().__init__(info)
        self._presets = self._choices(info.supported_preset_modes)

    @property
    def _speeds(self):
        return self.info.supported_speed_count if self.info.supports_speed else 0

    def readings(self, state):
        result = super().readings(state)
        if self._speeds:
            level = state.speed_level if state.state else 0
            result[self.cmd("fan_pct")] = round(level * 100 / self._speeds)
        if self.info.supports_oscillation:
            result[self.cmd("oscillation")] = ON if state.oscillating else OFF
        if self.info.supports_direction:
            result[self.cmd("direction")] = enum_name(state.direction)
        if self._presets:
            result[self.cmd("preset")] = option(state.preset_mode) or "none"
        return result

    def sets(self):
        result = super().sets()
        if self._speeds:
            result[self.cmd("fan_pct")] = ("fan_pct", PERCENT_SLIDER)
        if self.info.supports_oscillation:
            result[self.cmd("oscillation")] = ("oscillation", ON_OFF)
        if self.info.supports_direction:
            result[self.cmd("direction")] = ("direction", "forward,reverse")
        if self._presets:
            result[self.cmd("preset")] = ("preset", ",".join(self._presets))
        return result

    def switch(self, client, on, **kwargs):
        client.fan_command(
            self.info.key, state=on, device_id=self.info.device_id, **kwargs
        )

    def send(self, client, action, value):
        if action == "fan_pct":
            level = math.ceil(percent(value) * self._speeds)
            if level:
                self.switch(client, True, speed_level=level)
            else:
                self.switch(client, False)
        elif action == "oscillation":
            self.switch(client, None, oscillating=to_bool(value))
        elif action == "direction":
            directions = {d.name.lower(): d for d in model.FanDirection}
            self.switch(client, None, direction=self._choose(directions, value))
        elif action == "preset":
            preset = self._choose(self._presets, value)
            self.switch(client, True, preset_mode=preset)
        else:
            super().send(client, action, value)

    def web_cmd(self):
        return "fan_pct:on:off" if self._speeds else "on:off"


class Cover(Entity):
    """blinds, shutters, garage doors: pct 100 is open like in ESPHome"""

    actuator = True
    generic = "blind"

    def _supports_stop(self):
        return self.info.supports_stop

    def _movement(self, state):
        operation = state.current_operation
        if operation == model.CoverOperation.IS_OPENING:
            return "opening"
        if operation == model.CoverOperation.IS_CLOSING:
            return "closing"
        return ""

    def readings(self, state):
        position = round(state.position * 100)
        text = self._movement(state) or ("closed" if position <= 0 else "open")
        result = {self.reading: text}
        if self.info.supports_position:
            result[self.cmd("pct")] = position
        if getattr(self.info, "supports_tilt", False):
            result[self.cmd("tilt")] = round(state.tilt * 100)
        return result

    def sets(self):
        result = {self.cmd("open"): ("open", None), self.cmd("close"): ("close", None)}
        if self._supports_stop():
            result[self.cmd("stop")] = ("stop", None)
        if self.info.supports_position:
            result[self.cmd("pct")] = ("pct", PERCENT_SLIDER)
        if getattr(self.info, "supports_tilt", False):
            result[self.cmd("tilt")] = ("tilt", PERCENT_SLIDER)
        return result

    def move(self, client, **kwargs):
        client.cover_command(self.info.key, device_id=self.info.device_id, **kwargs)

    def send(self, client, action, value):
        if action == "stop":
            self.move(client, stop=True)
        elif action == "tilt":
            self.move(client, tilt=percent(value))
        elif action == "pct":
            self.move(client, position=percent(value))
        else:
            self.move(client, position=1.0 if action == "open" else 0.0)

    def web_cmd(self):
        parts = (
            ["open", "stop", "close"] if self._supports_stop() else ["open", "close"]
        )
        if self.info.supports_position:
            parts.append("pct")
        return ":".join(parts)


class Valve(Cover):
    generic = "switch"

    def move(self, client, **kwargs):
        client.valve_command(self.info.key, device_id=self.info.device_id, **kwargs)


class Lock(Entity):
    actuator = True
    generic = "lock"

    def readings(self, state):
        return {self.reading: enum_name(state.state)}

    def sets(self):
        # a lock with code takes it as optional argument
        widget = "textField" if self.info.requires_code else None
        result = {
            self.cmd("lock"): ("lock", widget),
            self.cmd("unlock"): ("unlock", widget),
        }
        if self.info.supports_open:
            result[self.cmd("open")] = ("open", widget)
        return result

    def send(self, client, action, value):
        client.lock_command(
            self.info.key,
            model.LockCommand[action.upper()],
            code=value or None,
            device_id=self.info.device_id,
        )

    def web_cmd(self):
        return "" if self.info.requires_code else "lock:unlock"


class Climate(Entity):
    EXTRA = ("temperature", "humidity", "action")
    actuator = True
    generic = "thermostat"

    def __init__(self, info):
        super().__init__(info)
        self._flags = 0
        self._modes = {m.name.lower(): m for m in info.supported_modes}
        self._fan_modes = {m.name.lower(): m for m in info.supported_fan_modes}
        self._custom_fans = self._choices(info.supported_custom_fan_modes)
        self._swing_modes = {m.name.lower(): m for m in info.supported_swing_modes}
        self._presets = {}
        self._custom_presets = self._choices(info.supported_custom_presets)

    def set_api_version(self, version):
        self._flags = self.info.supported_feature_flags_compat(version)
        presets = self.info.supported_presets_compat(version)
        self._presets = {p.name.lower(): p for p in presets}

    def _has(self, name):
        return bool(self._flags & model.ClimateFeature[name])

    def _targets(self):
        """{command: argument of climate_command()}"""
        two_only = self._has("REQUIRES_TWO_POINT_TARGET_TEMPERATURE")
        result = {}
        if not two_only:
            result["desired-temp"] = "target_temperature"
        if two_only or self._has("SUPPORTS_TWO_POINT_TARGET_TEMPERATURE"):
            result["desired-temp-low"] = "target_temperature_low"
            result["desired-temp-high"] = "target_temperature_high"
        return result

    def readings(self, state):
        result = {}
        if self._has("SUPPORTS_CURRENT_TEMPERATURE"):
            result[self.cmd("temperature")] = number_text(state.current_temperature, 1)
        for name, field in self._targets().items():
            result[self.cmd(name)] = number_text(getattr(state, field), 1)
        result[self.cmd("mode")] = enum_name(state.mode)
        if self._has("SUPPORTS_ACTION"):
            result[self.cmd("action")] = enum_name(state.action)
        if self._fan_modes or self._custom_fans:
            fan = option(state.custom_fan_mode) or enum_name(state.fan_mode)
            result[self.cmd("fan_mode")] = fan
        if self._swing_modes:
            result[self.cmd("swing_mode")] = enum_name(state.swing_mode)
        if self._presets or self._custom_presets:
            preset = option(state.custom_preset) or enum_name(state.preset)
            result[self.cmd("preset")] = preset
        if self._has("SUPPORTS_CURRENT_HUMIDITY"):
            result[self.cmd("humidity")] = number_text(state.current_humidity, 0)
        if self._has("SUPPORTS_TARGET_HUMIDITY"):
            target = number_text(state.target_humidity, 0)
            result[self.cmd("desired-humidity")] = target
        result[self.reading] = result[self.cmd("mode")]
        return result

    def sets(self):
        info = self.info
        temperature = slider(
            info.visual_min_temperature,
            info.visual_target_temperature_step,
            info.visual_max_temperature,
        )
        result = {self.cmd(name): (name, temperature) for name in self._targets()}
        for name, choices in (
            ("mode", self._modes),
            ("fan_mode", {**self._fan_modes, **self._custom_fans}),
            ("swing_mode", self._swing_modes),
            ("preset", {**self._presets, **self._custom_presets}),
        ):
            if choices:
                result[self.cmd(name)] = (name, ",".join(choices))
        if self._has("SUPPORTS_TARGET_HUMIDITY"):
            humidity = slider(info.visual_min_humidity, 1, info.visual_max_humidity)
            result[self.cmd("desired-humidity")] = ("desired-humidity", humidity)
        return result

    def _arguments(self, action, value):
        targets = self._targets()
        info = self.info
        if action in targets:
            low, high = info.visual_min_temperature, info.visual_max_temperature
            return {targets[action]: to_number(value, low, high)}
        if action == "desired-humidity":
            return {"target_humidity": to_number(value, 0, 100)}
        if action == "mode":
            return {"mode": self._choose(self._modes, value)}
        if action == "swing_mode":
            return {"swing_mode": self._choose(self._swing_modes, value)}
        if action == "fan_mode":
            if value in self._custom_fans:
                return {"custom_fan_mode": self._custom_fans[value]}
            return {"fan_mode": self._choose(self._fan_modes, value)}
        if value in self._custom_presets:
            return {"custom_preset": self._custom_presets[value]}
        return {"preset": self._choose(self._presets, value)}

    def send(self, client, action, value):
        client.climate_command(
            self.info.key,
            device_id=self.info.device_id,
            **self._arguments(action, value),
        )

    def web_cmd(self):
        return ":".join(list(self._targets())[:1] + (["mode"] if self._modes else []))


class WaterHeater(Entity):
    EXTRA = ("temperature", "mode")
    actuator = True
    generic = "thermostat"

    def __init__(self, info):
        super().__init__(info)
        self._modes = {m.name.lower(): m for m in info.supported_modes}

    def _has(self, name):
        return bool(self.info.supported_features & model.WaterHeaterFeature[name])

    def _targets(self):
        if self._has("SUPPORTS_TWO_POINT_TARGET_TEMPERATURE"):
            return {
                "desired-temp-low": "target_temperature_low",
                "desired-temp-high": "target_temperature_high",
            }
        return {"desired-temp": "target_temperature"}

    def readings(self, state):
        result = {
            self.cmd("temperature"): number_text(state.current_temperature, 1),
            self.cmd("mode"): enum_name(state.mode),
        }
        for name, field in self._targets().items():
            result[self.cmd(name)] = number_text(getattr(state, field), 1)
        if self._has("SUPPORTS_AWAY_MODE"):
            away = state.state & model.WaterHeaterStateFlag.AWAY
            result[self.cmd("away")] = ON if away else OFF
        if self._has("SUPPORTS_ON_OFF"):
            on = state.state & model.WaterHeaterStateFlag.ON
            result[self.reading] = ON if on else OFF
        else:
            result[self.reading] = result[self.cmd("mode")]
        return result

    def sets(self):
        info = self.info
        temperature = slider(
            info.min_temperature, info.target_temperature_step, info.max_temperature
        )
        result = {self.cmd(name): (name, temperature) for name in self._targets()}
        if self._modes:
            result[self.cmd("mode")] = ("mode", ",".join(self._modes))
        if self._has("SUPPORTS_AWAY_MODE"):
            result[self.cmd("away")] = ("away", ON_OFF)
        if self._has("SUPPORTS_ON_OFF"):
            result[self.cmd(ON)] = (ON, None)
            result[self.cmd(OFF)] = (OFF, None)
        return result

    def send(self, client, action, value):
        targets = self._targets()
        if action in targets:
            low, high = self.info.min_temperature, self.info.max_temperature
            arguments = {targets[action]: to_number(value, low, high)}
        elif action == "mode":
            arguments = {"mode": self._choose(self._modes, value)}
        elif action == "away":
            arguments = {"away": to_bool(value)}
        else:
            arguments = {"on": action == ON}
        client.water_heater_command(
            self.info.key, device_id=self.info.device_id, **arguments
        )

    def web_cmd(self):
        return next(iter(self._targets()))


class MediaPlayer(Entity):
    actuator = True
    COMMANDS = ("play", "pause", "stop")

    def readings(self, state):
        return {
            self.reading: enum_name(state.state),
            self.cmd("volume"): round(state.volume * 100),
            self.cmd("mute"): ON if state.muted else OFF,
        }

    def sets(self):
        result = {self.cmd(name): (name, None) for name in self.COMMANDS}
        result[self.cmd("volume")] = ("volume", PERCENT_SLIDER)
        result[self.cmd("mute")] = ("mute", ON_OFF)
        result[self.cmd("play_url")] = ("play_url", "textField")
        return result

    def send(self, client, action, value):
        commands = model.MediaPlayerCommand
        if action == "volume":
            arguments = {"volume": percent(value)}
        elif action == "mute":
            command = commands.MUTE if to_bool(value) else commands.UNMUTE
            arguments = {"command": command}
        elif action == "play_url":
            if not value:
                raise CommandError("the address of the audio file is missing")
            arguments = {"media_url": value}
        else:
            arguments = {"command": commands[action.upper()]}
        client.media_player_command(
            self.info.key, device_id=self.info.device_id, **arguments
        )

    def web_cmd(self):
        return "play:pause:stop:volume"


class Alarm(Entity):
    actuator = True

    def readings(self, state):
        return {self.reading: enum_name(state.state)}

    def sets(self):
        features = model.AlarmControlPanelEntityFeature
        code = "textField" if self.info.requires_code else None
        arm_code = "textField" if self.info.requires_code_to_arm else None
        result = {self.cmd("disarm"): ("disarm", code)}
        for name in ("arm_home", "arm_away", "arm_night", "arm_vacation"):
            if self.info.supported_features & features[name.upper()]:
                result[self.cmd(name)] = (name, arm_code)
        if self.info.supported_features & features.TRIGGER:
            result[self.cmd("trigger")] = ("trigger", None)
        return result

    def send(self, client, action, value):
        client.alarm_control_panel_command(
            self.info.key,
            model.AlarmControlPanelCommand[action.upper()],
            code=value or None,
            device_id=self.info.device_id,
        )


class ValueEntity(Entity):
    """one reading with the same name as its set command"""

    def text(self, state):
        return state.state

    def readings(self, state):
        if getattr(state, "missing_state", False):
            return {self.name: UNKNOWN}
        return {self.name: self.text(state)}


class Sensor(ValueEntity):
    def text(self, state):
        return number_text(state.state, self.info.accuracy_decimals)


class TextSensor(ValueEntity):
    pass


class BinarySensor(ValueEntity):
    def text(self, state):
        return ON if state.state else OFF


class Number(ValueEntity):
    def text(self, state):
        return number_text(state.state)

    def sets(self):
        info = self.info
        widget = slider(info.min_value, info.step, info.max_value)
        if info.mode == model.NumberMode.BOX:
            widget = "textField"
        return {self.name: ("value", widget)}

    def send(self, client, action, value):
        number = to_number(value, self.info.min_value, self.info.max_value)
        client.number_command(self.info.key, number, device_id=self.info.device_id)


class Select(ValueEntity):
    def __init__(self, info):
        super().__init__(info)
        self._options = self._choices(info.options)

    def text(self, state):
        return option(state.state)

    def sets(self):
        return {self.name: ("value", ",".join(self._options))}

    def send(self, client, action, value):
        choice = self._choose(self._options, value)
        client.select_command(self.info.key, choice, device_id=self.info.device_id)


class Text(ValueEntity):
    def text(self, state):
        return "***" if self.info.mode == model.TextMode.PASSWORD else state.state

    def sets(self):
        return {self.name: ("value", "textField")}

    def send(self, client, action, value):
        value = value or ""
        low, high = self.info.min_length, self.info.max_length
        if not low <= len(value) <= high:
            raise CommandError(f"the text needs {low} to {high} characters")
        client.text_command(self.info.key, value, device_id=self.info.device_id)


class DateTimeEntity(ValueEntity):
    """date, time and datetime"""

    FORMAT = "%Y-%m-%d"
    EXAMPLE = "2026-12-24"
    WIDGET = "textField"

    def sets(self):
        return {self.name: ("value", self.WIDGET)}

    def parse(self, value):
        for fmt in (self.FORMAT, self.FORMAT.removesuffix(":%S")):
            try:
                return datetime.strptime(str(value), fmt)
            except ValueError:
                continue
        raise CommandError(f"{value} is wrong, use e.g. {self.EXAMPLE}")


class Date(DateTimeEntity):
    def text(self, state):
        return f"{state.year:04d}-{state.month:02d}-{state.day:02d}"

    def send(self, client, action, value):
        day = self.parse(value)
        client.date_command(
            self.info.key, day.year, day.month, day.day, device_id=self.info.device_id
        )


class Time(DateTimeEntity):
    FORMAT = "%H:%M:%S"
    EXAMPLE = "06:30"
    WIDGET = "time"

    def text(self, state):
        return f"{state.hour:02d}:{state.minute:02d}:{state.second:02d}"

    def send(self, client, action, value):
        time = self.parse(value)
        client.time_command(
            self.info.key,
            time.hour,
            time.minute,
            time.second,
            device_id=self.info.device_id,
        )


class DateTime(DateTimeEntity):
    FORMAT = "%Y-%m-%d_%H:%M:%S"
    EXAMPLE = "2026-12-24_18:00"

    def text(self, state):
        return datetime.fromtimestamp(state.epoch_seconds).strftime(self.FORMAT)

    def send(self, client, action, value):
        moment = self.parse(str(value).strip().replace(" ", "_"))
        client.datetime_command(
            self.info.key, int(moment.timestamp()), device_id=self.info.device_id
        )


class Button(Entity):
    def sets(self):
        return {self.name: ("press", None)}

    def send(self, client, action, value):
        client.button_command(self.info.key, device_id=self.info.device_id)


class Event(Entity):
    """e.g. a doorbell or a button with double click"""

    def readings(self, state):
        return {self.name: state.event_type}


class Update(Entity):
    """new firmware offered by the ESP (http_request or managed updates)"""

    EXTRA = ("installed", "latest")

    def readings(self, state):
        if state.missing_state:
            return {self.name: UNKNOWN}
        latest, current = state.latest_version, state.current_version
        if state.in_progress:
            text = "installing"
            if state.has_progress:
                text += f" {round(state.progress)} %"
        elif latest and latest != current:
            text = f"{latest} available"
        else:
            text = "up to date"
        return {
            self.name: text,
            f"{self.name}_installed": current,
            f"{self.name}_latest": latest,
        }

    def sets(self):
        return {
            f"{self.name}_install": ("install", None),
            f"{self.name}_check": ("check", None),
        }

    def send(self, client, action, value):
        client.update_command(
            self.info.key,
            model.UpdateCommand[action.upper()],
            device_id=self.info.device_id,
        )


# info class, state class, entity class. Cameras, infrared... aren't devices
# with readings.
KINDS = (
    (model.LightInfo, model.LightState, Light),
    (model.SwitchInfo, model.SwitchState, Switch),
    (model.CoverInfo, model.CoverState, Cover),
    (model.ValveInfo, model.ValveState, Valve),
    (model.FanInfo, model.FanState, Fan),
    (model.LockInfo, model.LockEntityState, Lock),
    (model.ClimateInfo, model.ClimateState, Climate),
    (model.WaterHeaterInfo, model.WaterHeaterState, WaterHeater),
    (model.SirenInfo, model.SirenState, Siren),
    (model.MediaPlayerInfo, model.MediaPlayerEntityState, MediaPlayer),
    (model.AlarmControlPanelInfo, model.AlarmControlPanelEntityState, Alarm),
    (model.SensorInfo, model.SensorState, Sensor),
    (model.BinarySensorInfo, model.BinarySensorState, BinarySensor),
    (model.TextSensorInfo, model.TextSensorState, TextSensor),
    (model.NumberInfo, model.NumberState, Number),
    (model.SelectInfo, model.SelectState, Select),
    (model.TextInfo, model.TextState, Text),
    (model.DateInfo, model.DateState, Date),
    (model.TimeInfo, model.TimeState, Time),
    (model.DateTimeInfo, model.DateTimeState, DateTime),
    (model.ButtonInfo, None, Button),
    (model.EventInfo, model.Event, Event),
    (model.UpdateInfo, model.UpdateState, Update),
)
ENTITY_CLASSES = {info: entity for info, _, entity in KINDS}
STATE_CLASSES = {state: entity for _, state, entity in KINDS if state}


def _primary(entities):
    """The main function of the device: the entity named like the device, the
    only actuator or the only light (e.g. of a ceiling fan), None if there
    isn't one (e.g. a board with several relays)."""
    actuators = [e for e in entities if e.actuator and not e.diagnostic]
    actuators = [e for e in actuators if not e.info.device_id]
    unnamed = [e for e in actuators if not e.info.name]
    if unnamed:
        return unnamed[0]
    if len(actuators) == 1:
        return actuators[0]
    lights = [e for e in actuators if isinstance(e, Light)]
    return lights[0] if len(lights) == 1 else None


def _base_names(entities, sub_devices):
    """{entity: name}, not unique yet"""
    devices = {d.device_id: clean_name(d.name) for d in sub_devices}
    fans = [e for e in entities if isinstance(e, Fan) and not e.primary]
    result = {}
    for entity in entities:
        info = entity.info
        name = clean_name(info.name or info.object_id) or type(entity).__name__.lower()
        if [entity] == fans and not info.device_id:
            # fan of a lamp: the names Matter bridge and dashboard know
            name = "fan"
        prefix = devices.get(info.device_id) if info.device_id else ""
        result[entity] = f"{prefix}_{name}" if prefix else name
    return result


def build(infos, sub_devices=(), reserved=(), api_version=None):
    """Entities of an ESP with unique reading and command names. reserved:
    names of the module itself."""
    entities = [
        ENTITY_CLASSES[type(info)](info)
        for info in infos
        if type(info) in ENTITY_CLASSES
    ]
    for entity in entities:
        if api_version is not None and hasattr(entity, "set_api_version"):
            entity.set_api_version(api_version)
    primary = _primary(entities)
    if primary is not None:
        primary.primary = True
    used = set(reserved)
    if primary is not None:
        # its names don't depend on entity.name, so they can't be changed
        used -= _names(primary)
    # the main function first, it gets the short names
    names = _base_names(entities, sub_devices)
    for entity in sorted(entities, key=lambda e: not e.primary):
        kind = type(entity).__name__.lower()
        entity.name = base = names[entity]
        counter = 1
        while not entity.primary and _names(entity) & used:
            counter += 1
            entity.name = f"{base}_{kind}" + (f"_{counter}" if counter > 2 else "")
        used |= _names(entity)
    return entities


def _names(entity):
    """the names an entity takes, a reading and its own set are the same"""
    names = set(entity.sets())
    names.add(entity.reading)
    names.update(entity.cmd(name) for name in entity.EXTRA)
    return names


def _main_binary(entities):
    order = list(BINARY_STATES)
    found = [
        e
        for e in entities
        if isinstance(e, BinarySensor)
        and not e.diagnostic
        and e.info.device_class in BINARY_STATES
    ]
    return min(found, key=lambda e: order.index(e.info.device_class), default=None)


def _main_sensors(entities):
    return [
        e
        for e in entities
        if isinstance(e, Sensor)
        and not e.diagnostic
        and e.info.unit_of_measurement
        and e.info.device_class not in SECONDARY_CLASSES
    ][:3]


class Device:
    """All entities of an ESP and what they mean for the FHEM device"""

    def __init__(self, entities):
        self.entities = entities
        self._by_key = {e.key: e for e in entities}
        self.primary = next((e for e in entities if e.primary), None)
        self._binary = None if self.primary else _main_binary(entities)
        self._sensors = [] if self.primary or self._binary else _main_sensors(entities)
        self._standard = self._standard_readings()
        self._values = {}

    def _standard_readings(self):
        """{entity: reading} for the only temperature, humidity... sensor: the
        readings other modules look for, in addition to its own name"""
        names = set().union(*(_names(e) for e in self.entities))
        result = {}
        for device_class in STANDARD_READINGS:
            found = [
                e
                for e in self.entities
                if isinstance(e, Sensor)
                and not e.diagnostic
                and e.info.device_class == device_class
            ]
            if len(found) == 1 and device_class not in names:
                result[found[0]] = device_class
        return result

    def find(self, state):
        entity_class = STATE_CLASSES.get(type(state))
        return self._by_key.get((entity_class, state.device_id, state.key))

    def readings(self, state):
        """{reading: value} of a state message including the state reading"""
        entity = self.find(state)
        if entity is None:
            return {}
        if hasattr(entity, "note"):
            entity.note(state)
        result = entity.readings(state)
        if entity in self._standard:
            result[self._standard[entity]] = result[entity.name]
        self._values.update(result)
        if self.primary is None and entity in ([self._binary] + self._sensors):
            result["state"] = self._state_text()
        return result

    def _state_text(self):
        if self._binary is not None:
            on, off = BINARY_STATES[self._binary.info.device_class][:2]
            value = self._values.get(self._binary.name)
            return {ON: on, OFF: off}.get(value, UNKNOWN)
        return " ".join(
            f"{self._values[e.name]} {e.info.unit_of_measurement}"
            for e in self._sensors
            if e.name in self._values
        )

    @property
    def has_state(self):
        """the ESP has a main function, otherwise state is the connection"""
        return bool(self.primary or self._binary or self._sensors)

    def attributes(self):
        """default attributes of the FHEM device"""
        attrs = {
            "icon": self._icon(),
            "genericDeviceType": self._generic(),
            "webCmd": self.primary.web_cmd() if self.primary else "",
        }
        if self._binary is not None:
            texts = BINARY_STATES[self._binary.info.device_class]
            attrs["devStateIcon"] = " ".join(
                f"{text.replace(' ', '.')}:{icon}"
                for text, icon in zip(texts[:2], texts[2:])
            )
        return attrs

    def _generic(self):
        if self.primary is not None:
            return self.primary.generic
        if self._binary is not None:
            return GENERIC_BINARY.get(self._binary.info.device_class)
        for name in ("temperature", "humidity"):
            if name in self._standard.values():
                return name
        return None

    def _icon(self):
        components = {type(e).__name__.lower() for e in self.entities if e.primary}
        for component, icon in mqtt_ha.ICONS_BY_COMPONENT:
            if component in components:
                return icon
        main = [self._binary] if self._binary else self._sensors
        classes = {e.info.device_class for e in main}
        for device_class, icon in mqtt_ha.ICONS_BY_DEVICE_CLASS:
            if device_class in classes:
                return icon
        return "it_wifi"
