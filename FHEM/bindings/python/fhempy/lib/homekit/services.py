"""Readable readings, set commands and state of a HomeKit accessory.

HomeKit describes a device as services (light, window covering, ...) with
characteristics (on, brightness, target position, ...). This module turns
them into FHEM terms:

- reading names from the characteristic, the service name in front when two
  services of the accessory have the same characteristic (power strip with
  several outlets)
- values as text where HomeKit uses numbers (lock 1 -> locked)
- set commands of the service type (on/off/toggle, open/close/stop,
  lock/unlock, desired-temp)
- a state reading and FHEMWEB defaults (icon, genericDeviceType, webCmd)

Style "classic" keeps reading names and values of fhempy <= 2.38 for devices
which existed before, so notifies and DOIFs keep working.
"""

from aiohomekit.model.characteristics import CharacteristicsTypes as C
from aiohomekit.model.characteristics.characteristic import NUMBER_TYPES
from aiohomekit.model.characteristics.characteristic_formats import (
    CharacteristicFormats,
)
from aiohomekit.model.services import ServicesTypes as S

from .. import utils

READABLE = "readable"
CLASSIC = "classic"
STYLES = (READABLE, CLASSIC)

# text of enum values, index = value
ENUM_TEXTS = {
    C.HEATING_COOLING_CURRENT: ["idle", "heating", "cooling"],
    C.HEATING_COOLING_TARGET: ["off", "heat", "cool", "auto"],
    C.POSITION_STATE: ["closing", "opening", "stopped"],
    C.LOCK_MECHANISM_CURRENT_STATE: ["unlocked", "locked", "jammed", "unknown"],
    C.LOCK_MECHANISM_TARGET_STATE: ["unlocked", "locked"],
    C.DOOR_STATE_CURRENT: ["open", "closed", "opening", "closing", "stopped"],
    C.DOOR_STATE_TARGET: ["open", "closed"],
    C.CONTACT_STATE: ["closed", "open"],
    C.OCCUPANCY_DETECTED: ["vacant", "occupied"],
    C.LEAK_DETECTED: ["dry", "leak"],
    C.SMOKE_DETECTED: ["ok", "smoke"],
    C.CARBON_MONOXIDE_DETECTED: ["ok", "alarm"],
    C.STATUS_LO_BATT: ["ok", "low"],
    C.STATUS_FAULT: ["ok", "fault"],
    C.STATUS_TAMPERED: ["ok", "tampered"],
    C.CHARGING_STATE: ["not_charging", "charging", "not_chargeable"],
    C.ACTIVE: ["off", "on"],
    C.IN_USE: ["idle", "in_use"],
    C.AIR_QUALITY: ["unknown", "excellent", "good", "fair", "inferior", "poor"],
    C.SECURITY_SYSTEM_STATE_CURRENT: [
        "home",
        "away",
        "night",
        "disarmed",
        "triggered",
    ],
    C.SECURITY_SYSTEM_STATE_TARGET: ["home", "away", "night", "disarmed"],
    C.FILTER_CHANGE_INDICATION: ["ok", "change"],
    C.SWING_MODE: ["off", "on"],
    C.TEMPERATURE_UNITS: ["celsius", "fahrenheit"],
    C.CURRENT_HEATER_COOLER_STATE: ["inactive", "idle", "heating", "cooling"],
    C.TARGET_HEATER_COOLER_STATE: ["auto", "heat", "cool"],
    C.FAN_STATE_CURRENT: ["inactive", "idle", "active"],
    C.FAN_STATE_TARGET: ["manual", "auto"],
    C.INPUT_EVENT: ["single_press", "double_press", "long_press"],
}

# (true, false), default on/off
BOOL_TEXTS = {
    C.MOTION_DETECTED: ("motion", "no_motion"),
    C.OUTLET_IN_USE: ("yes", "no"),
    C.STATUS_ACTIVE: ("yes", "no"),
}

# vendor characteristics without description (Eve)
VENDOR_NAMES = {
    C.VENDOR_EVE_ENERGY_WATT: "power",
    C.VENDOR_EVE_ENERGY_KW_HOUR: "energy",
    C.VENDOR_EVE_ENERGY_VOLTAGE: "voltage",
    C.VENDOR_EVE_ENERGY_AMPERE: "current",
    C.VENDOR_EVE_DEGREE_AIR_PRESSURE: "pressure",
    C.VENDOR_EVE_ROOM_AIR_QUALITY_PPM: "voc",
    C.VENDOR_EVE_THERMO_VALVE_POSITION: "valve_position",
}

# characteristic type -> constant name (fallback for unknown descriptions)
_CHAR_CONSTANTS = {
    value: name.lower().removeprefix("vendor_")
    for name, value in vars(C).items()
    if name.isupper() and isinstance(value, str)
}
_SERVICE_CONSTANTS = {
    value: name.lower()
    for name, value in vars(S).items()
    if name.isupper() and isinstance(value, str)
}

# HomeKit sends the name in each service, it isn't a value of its own
NAME_TYPES = (C.NAME, C.CONFIGURED_NAME)

# main function of the accessory: first service of these types
# (service type, genericDeviceType, icon, webCmd)
PRIMARY_SERVICES = (
    (S.LIGHTBULB, "light", "light_light", "on:off"),
    (S.OUTLET, "outlet", "message_socket", "on:off"),
    (S.SWITCH, "switch", "message_socket", "on:off"),
    (S.FAN, "fan", "vent_ventilation", "on:off"),
    (S.FAN_V2, "fan", "vent_ventilation", "on:off"),
    (S.WINDOW_COVERING, "blind", "fts_shutter", "open:stop:close"),
    (S.WINDOW, "window", "fts_window_1w", "open:stop:close"),
    (S.DOOR, "door", "fts_door", "open:stop:close"),
    (S.GARAGE_DOOR_OPENER, "door", "fts_garage", "open:close"),
    (S.LOCK_MECHANISM, "lock", "secur_locked", "lock:unlock"),
    (S.THERMOSTAT, "thermostat", "sani_heating", "desired-temp"),
    (S.HEATER_COOLER, "thermostat", "sani_heating", "on:off"),
    (S.AIR_PURIFIER, "fan", "vent_ambient_air", "on:off"),
    (S.HUMIDIFIER_DEHUMIDIFIER, "fan", "humidity", "on:off"),
    (S.VALVE, "switch", "sani_water_tap", "on:off"),
    (S.IRRIGATION_SYSTEM, "switch", "sani_sprinkling", "on:off"),
    (S.SECURITY_SYSTEM, "security", "secur_alarm", None),
    (S.CONTACT_SENSOR, "contact", "fts_window_1w", None),
    (S.MOTION_SENSOR, "motion", "motion_detector", None),
    (S.OCCUPANCY_SENSOR, "motion", "motion_detector", None),
    (S.LEAK_SENSOR, "sensor", "secur_alarm", None),
    (S.SMOKE_SENSOR, "sensor", "secur_smoke_detector", None),
    (S.CARBON_MONOXIDE_SENSOR, "sensor", "secur_alarm", None),
    (S.TEMPERATURE_SENSOR, "temperature", "temp_temperature", None),
    (S.HUMIDITY_SENSOR, "humidity", "humidity", None),
    (S.LIGHT_SENSOR, "sensor", "message_light_intensity", None),
    (S.AIR_QUALITY_SENSOR, "sensor", "vent_ambient_air", None),
)

# characteristic shown as state, first one the primary service has
STATE_CHARS = (
    C.ON,
    C.ACTIVE,
    C.LOCK_MECHANISM_CURRENT_STATE,
    C.DOOR_STATE_CURRENT,
    C.POSITION_CURRENT,
    C.SECURITY_SYSTEM_STATE_CURRENT,
    C.TEMPERATURE_CURRENT,
    C.CONTACT_STATE,
    C.MOTION_DETECTED,
    C.OCCUPANCY_DETECTED,
    C.LEAK_DETECTED,
    C.SMOKE_DETECTED,
    C.CARBON_MONOXIDE_DETECTED,
    C.RELATIVE_HUMIDITY_CURRENT,
    C.LIGHT_LEVEL_CURRENT,
    C.AIR_QUALITY,
)
STATE_UNITS = {
    C.TEMPERATURE_CURRENT: "°C",
    C.RELATIVE_HUMIDITY_CURRENT: "%",
    C.LIGHT_LEVEL_CURRENT: "lx",
}


def classic_name(char):
    """reading/set name of fhempy <= 2.38"""
    return utils.gen_reading_name(char.description or char.type)


def readable_name(char):
    if char.type in VENDOR_NAMES:
        return VENDOR_NAMES[char.type]
    if char.description:
        return utils.gen_reading_name(char.description)
    if char.type in _CHAR_CONSTANTS:
        return _CHAR_CONSTANTS[char.type]
    return utils.gen_reading_name(char.type)


def enum_texts(char):
    """allowed texts of an enum characteristic, None if it isn't one"""
    texts = ENUM_TEXTS.get(char.type)
    if texts is None:
        return None
    valid = char.valid_values
    if valid:
        return [texts[v] for v in valid if 0 <= v < len(texts)]
    if char.maxValue is not None:
        return texts[int(char.minValue or 0) : int(char.maxValue) + 1]
    return list(texts)


def to_text(char, value):
    """reading value of the readable style"""
    if value is None:
        return value
    texts = ENUM_TEXTS.get(char.type)
    if texts is not None and not isinstance(value, bool):
        try:
            index = int(value)
        except (TypeError, ValueError):
            return value
        return texts[index] if 0 <= index < len(texts) else value
    if char.format == CharacteristicFormats.bool:
        true, false = BOOL_TEXTS.get(char.type, ("on", "off"))
        return true if value else false
    return value


def from_text(char, value):
    """HomeKit value of an enum text (or number) of a set command"""
    texts = ENUM_TEXTS.get(char.type, [])
    text = str(value).strip().lower()
    if text in texts:
        return texts.index(text)
    try:
        return int(text)
    except ValueError:
        raise ValueError(
            f"choose one of {','.join(enum_texts(char) or texts)}"
        ) from None


def _readable(char):
    return "pr" in char.perms


def _writable(char):
    return "pw" in char.perms


class AccessoryModel:
    """FHEM view of one HomeKit accessory (aiohomekit Accessory)"""

    def __init__(self, accessory, style=READABLE):
        self.accessory = accessory
        self.style = style
        self.services = [
            s for s in accessory.services if s.type != S.ACCESSORY_INFORMATION
        ]
        self.info = [s for s in accessory.services if s.type == S.ACCESSORY_INFORMATION]
        self.names = self._names()
        self.primary, self.primary_type = self._primary()

    # --- names ---

    def _names(self):
        """{iid: reading/set name}"""
        if self.style == CLASSIC:
            return {
                char.iid: classic_name(char)
                for service in self.accessory.services
                for char in service.characteristics
            }
        prefixes = self._service_prefixes()
        bases = {}
        owners = {}
        for service in self.info + self.services:
            for char in service.characteristics:
                if service.type != S.ACCESSORY_INFORMATION and (
                    char.type in NAME_TYPES
                ):
                    continue
                base = readable_name(char)
                bases[char.iid] = (service, base)
                owners.setdefault(base, set()).add(service.iid)
        names = {}
        for iid, (service, base) in bases.items():
            shared = len(owners[base]) > 1
            if shared and service.type != S.ACCESSORY_INFORMATION:
                names[iid] = f"{prefixes[service.iid]}_{base}"
            else:
                names[iid] = base
        return names

    def _service_prefixes(self):
        """{service iid: prefix}, the service name if it's unique, otherwise
        the service type with a number (outlet_2)"""
        labels = {}
        for service in self.services:
            name = service.value(C.NAME) or service.value(C.CONFIGURED_NAME) or ""
            labels[service.iid] = utils.gen_reading_name(str(name))
        counts = {}
        for label in labels.values():
            counts[label] = counts.get(label, 0) + 1
        accessory_name = utils.gen_reading_name(str(self.accessory.name or ""))
        prefixes = {}
        numbers = {}
        for service in self.services:
            label = labels[service.iid]
            if label and counts[label] == 1 and label != accessory_name:
                prefixes[service.iid] = label
                continue
            kind = _SERVICE_CONSTANTS.get(service.type, "service")
            numbers[kind] = numbers.get(kind, 0) + 1
            prefixes[service.iid] = f"{kind}_{numbers[kind]}"
        return prefixes

    def name(self, char):
        return self.names.get(char.iid) or classic_name(char)

    # --- readings ---

    def readings(self):
        """[(char, name)] of all readable characteristics"""
        return [
            (char, self.names[char.iid])
            for service in self.info + self.services
            for char in service.characteristics
            if _readable(char) and char.iid in self.names
        ]

    def value(self, char, value=None):
        value = char.value if value is None else value
        if self.style == CLASSIC:
            return value
        return to_text(char, value)

    # --- set commands ---

    def writable(self):
        """[(char, name)] of all writable characteristics"""
        return [
            (char, self.names[char.iid])
            for service in self.info + self.services
            for char in service.characteristics
            if _writable(char) and char.iid in self.names
        ]

    def commands(self, taken):
        """set commands of the service types:
        {name: {"char": char, "value": value | "toggle": True | "alias": True}}
        taken: names of the characteristic set commands"""
        result = {}
        for service in self.services:
            for name, cmd in self._service_commands(service):
                full = name
                if full in result or (full in taken and taken[full] is not cmd["char"]):
                    full = f"{self._prefix(service)}_{name}"
                if full not in result:
                    result[full] = cmd
        return result

    def _prefix(self, service):
        return self._service_prefixes()[service.iid]

    def _service_commands(self, service):
        chars = {c.type: c for c in service.characteristics if _writable(c)}
        on = chars.get(C.ON)
        if on is None and service.type not in (S.TELEVISION,):
            on = chars.get(C.ACTIVE)
        if on is not None:
            true = True if on.type == C.ON else 1
            false = False if on.type == C.ON else 0
            yield "on", {"char": on, "value": true}
            yield "off", {"char": on, "value": false}
            yield "toggle", {"char": on, "toggle": (true, false)}
        target = chars.get(C.POSITION_TARGET)
        if target is not None:
            yield "open", {"char": target, "value": int(target.maxValue or 100)}
            yield "close", {"char": target, "value": int(target.minValue or 0)}
            hold = chars.get(C.POSITION_HOLD)
            if hold is not None:
                yield "stop", {"char": hold, "value": True}
            elif service.has(C.POSITION_CURRENT):
                yield "stop", {"char": target, "current": service[C.POSITION_CURRENT]}
        door = chars.get(C.DOOR_STATE_TARGET)
        if door is not None:
            yield "open", {"char": door, "value": 0}
            yield "close", {"char": door, "value": 1}
        lock = chars.get(C.LOCK_MECHANISM_TARGET_STATE)
        if lock is not None:
            yield "lock", {"char": lock, "value": 1}
            yield "unlock", {"char": lock, "value": 0}
        temp = chars.get(C.TEMPERATURE_TARGET)
        if temp is not None:
            yield "desired-temp", {"char": temp, "alias": True}

    # --- state and FHEMWEB defaults ---

    def _primary(self):
        for service_type, generic, icon, web_cmd in PRIMARY_SERVICES:
            for service in self.services:
                if service.type == service_type:
                    return service, (generic, icon, web_cmd)
        return None, None

    def state(self):
        """text of the main function, None if the accessory has none"""
        if self.primary is None:
            return None
        for char_type in STATE_CHARS:
            if not self.primary.has(char_type):
                continue
            char = self.primary[char_type]
            if char.value is None:
                return None
            if char_type == C.POSITION_CURRENT:
                return self._position_text(char)
            if char_type in STATE_UNITS:
                return f"{char.value} {STATE_UNITS[char_type]}"
            return str(to_text(char, char.value))
        return None

    @staticmethod
    def _position_text(char):
        if char.value >= (char.maxValue or 100):
            return "open"
        if char.value <= (char.minValue or 0):
            return "closed"
        return f"{char.value} %"

    def attributes(self):
        attrs = {"alias": self.accessory.name}
        if self.primary_type is not None:
            generic, icon, web_cmd = self.primary_type
            attrs.update(
                {"genericDeviceType": generic, "icon": icon, "webCmd": web_cmd}
            )
        return attrs


def set_options(char, style):
    """set command config of a writable characteristic (without function)"""
    texts = enum_texts(char) if style == READABLE else None
    if texts:
        return {
            "args": ["new_value"],
            "params": {"new_value": {"format": lambda v: from_text(char, v)}},
            "options": ",".join(texts),
        }
    if char.format in NUMBER_TYPES:
        return {
            "args": ["new_value"],
            "params": {
                "new_value": {
                    "format": (
                        "float" if char.format == CharacteristicFormats.float else "int"
                    )
                }
            },
            "options": f"slider,{char.minValue},{char.minStep},{char.maxValue},1",
        }
    if char.format == CharacteristicFormats.bool:
        return {
            "args": ["new_value"],
            "params": {"new_value": {"format": "bool"}},
            "options": "on,off",
        }
    if char.format == CharacteristicFormats.string:
        return {"args": ["new_value"], "params": {"new_value": {"format": "string"}}}
    return None
