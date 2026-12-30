"""Finds the values of the house (solar, grid, battery, price) and the
devices worth managing in the FHEM devices. What a module of fhempy
documents is used right away, everything else is only suggested and the user
confirms it on the page. Pure functions, no FHEM access.

infos: the device catalog, name -> {TYPE, FHEMPYTYPE, readings, sets, attrs}
"""

import re

from ..dashboard import model, views
from ..matter_bridge import devices as kinds

ROLES = ("solar", "grid", "export", "load", "battery", "soc", "price")
KNOWN = {
    "solar": model.ENERGY_READINGS["solar"],
    "grid": model.ENERGY_READINGS["grid"],
    "load": model.ENERGY_READINGS["load"],
    "soc": model.ENERGY_READINGS["battery"],
    "price": model.ENERGY_READINGS["price"],
    "battery": ("battery_power", "pbat", "battery_charge_power"),
    "export": ("to_grid_power",),
}
# words in reading names, only for the order of the suggestions
HINTS = {
    "solar": ("pv", "solar", "photovolt", "yield", "generation", "wechselrichter"),
    "grid": ("grid", "netz", "saldo", "bezug", "meter", "total_act_power", "smaem"),
    "export": ("export", "einspeis", "to_grid", "feed"),
    "load": ("load", "house", "home", "haus", "consumption", "verbrauch"),
    "battery": ("bat", "akku", "speicher", "charge"),
    "soc": ("soc", "state_of_charge", "ladezustand", "battery"),
    "price": ("price", "preis"),
}
POWER_WORDS = ("power", "leistung", "watt", "saldo", "ppv", "pgrid", "pload", "pac")
# totals, limits and phases aren't the power of the moment
NO_POWER = re.compile(
    r"energy|energie|kwh|factor|limit|max|min|avg|average|today|month|year|"
    r"apparent|reactive|schein|blind|set_|status|state$|(?:^|_)(?:on|off)$",
    re.IGNORECASE,
)
IGNORED_TYPES = ("FHEMWEB", "telnet", "FileLog", "DbLog", "SVG", "Global", "autocreate")
OWN_FHEMPYTYPES = (
    "energy_manager",
    "dashboard",
    "fresh_ui",
    "timeline",
    "habits",
    "matter_bridge",
    "appliance_monitor",
    "heating_control",
    "ventilation",
    "doctor",
    "system_monitor",
)
CONSUMER_WORDS = {
    "car": ("wallbox", "charger", "go-e", "goe", "ladestation", "zappi"),
    "water": (
        "boiler",
        "heizstab",
        "warmwasser",
        "hotwater",
        "water_heater",
        "brauchwasser",
    ),
    "pool": ("pool",),
    "heatpump": ("wärmepumpe", "waermepumpe", "heatpump", "heat_pump"),
    "washer": ("wasch", "wash", "spül", "spuel", "dish", "trockner", "dryer"),
    "climate": ("klima", "aircon", "entfeucht", "dehumid"),
    "pump": ("pumpe", "pump"),
}
CAR_FHEMPYTYPES = ("zappi",)
OFF_WORDS = ("off", "stopped", "stop", "disabled", "aus")
ON_WORDS = ("fast", "now", "on", "charge", "enabled", "ein")
SET_PAIRS = (
    ("on", "off"),
    ("ON", "OFF"),
    ("start_charging", "stop_charging"),
    ("start_charge", "stop_charge"),
    ("charge_start", "charge_stop"),
    ("start", "stop"),
)
MODE_SETS = ("charge_mode", "chargeMode", "mode")
LEVEL_SETS = re.compile(
    r"^(?:.*(?:max|charg|phase|dynamic|set).*)?(?:current|amps?|ampere)(?:_?limit)?$|"
    r"^(?:charge_?|heater_?|heating_?|max_?)power(?:_?limit)?$",
    re.IGNORECASE,
)
KW_FHEMPYTYPES = ("fusionsolar",)
CONDITION = re.compile(r"^([^:\s]+):([^\s<>=!]+)\s*(<=|>=|!=|=|<|>)\s*(.+)$")


def alias(info):
    return (info.get("attrs") or {}).get("alias") or info["NAME"]


def usable(info):
    return (
        info.get("TYPE") not in IGNORED_TYPES
        and info.get("FHEMPYTYPE") not in OWN_FHEMPYTYPES
    )


# --- values with a unit ---


class Unit:
    """W or kW? Most readings don't say it. Small numbers with decimals can be
    both (2.4 kW or 2.4 W), so nothing is switched until it is clear."""

    SAMPLES = 30

    def __init__(self, unit=""):
        self.unit = unit if unit in ("W", "kW") else ""
        self._small = set()

    def watt(self, value, default=""):
        number = kinds.number(value)
        if number is None:
            return None
        text = str(value).lower()
        if "kw" in text:
            return number * 1000
        if not self.unit:
            if text.rstrip().endswith("w") or abs(number) >= 100:
                self.unit = "W"
            elif number:
                self._small.add(number)
                if len(self._small) >= self.SAMPLES:
                    decimals = any(v != int(v) for v in self._small)
                    self.unit = "kW" if decimals else "W"
                    self._small.clear()
        unit = self.unit or default
        if number == 0:
            return 0.0
        if unit == "kW":
            return number * 1000
        return number if unit == "W" else None


def default_unit(info, reading):
    if info.get("FHEMPYTYPE") in KW_FHEMPYTYPES:
        return "kW"
    if info.get("TYPE") == "fhempy" and reading in (
        "pv_power",
        "grid_power",
        "load_power",
        "rt_powerNet",
        "power_grid",
        "power_generated",
    ):
        return "W"
    return ""


# --- the values of the house ---


def make_source(info, reading, unit=""):
    return {
        "device": info["NAME"],
        "reading": reading,
        "invert": False,
        "unit": unit or default_unit(info, reading),
    }


def automatic(infos):
    """{role: source} of modules whose readings are documented"""
    result = {}
    found = sorted(
        (i for i in infos.values() if model.is_energy(i) and usable(i)),
        # an inverter knows more than the price or the wallbox
        key=lambda i: (
            i.get("FHEMPYTYPE") not in model.ENERGY_FHEMPY_TYPES,
            i.get("FHEMPYTYPE") in ("tibber", "zappi"),
            i["NAME"].lower(),
        ),
    )
    for info in found:
        for role, names in KNOWN.items():
            if role in result or role == "export":
                continue
            if info.get("FHEMPYTYPE") == "zappi" and role == "load":
                continue
            for name in names:
                if kinds.number((info.get("readings") or {}).get(name)) is not None:
                    result[role] = make_source(info, name)
                    break
    return result


def is_candidate(role, reading, value):
    if kinds.number(value) is None or len(str(value)) > 20:
        return False
    low = reading.lower()
    if reading in KNOWN[role]:
        return True
    if role in ("soc", "price"):
        return any(word in low for word in HINTS[role])
    return any(w in low for w in POWER_WORDS) and not NO_POWER.search(reading)


def candidates(role, infos, limit=60):
    """readings which could be the value, the best first"""
    result = []
    for info in infos.values():
        if not usable(info):
            continue
        for reading, value in (info.get("readings") or {}).items():
            if not is_candidate(role, reading, value):
                continue
            text = f"{info['NAME']} {alias(info)} {reading}".lower()
            score = 10 if reading in KNOWN[role] else 0
            score += sum(3 for word in HINTS[role] if word in text)
            result.append(
                {
                    "device": info["NAME"],
                    "alias": alias(info),
                    "reading": reading,
                    "value": str(value)[:20],
                    "unit": default_unit(info, reading),
                    "score": score,
                }
            )
    result.sort(key=lambda c: (-c["score"], c["alias"].lower(), c["reading"]))
    return result[:limit]


# --- devices ---


def set_options(info):
    """{set command: [options]} from the set list"""
    result = {}
    for entry in str(info.get("sets") or "").split():
        name, _, spec = entry.partition(":")
        result[name] = [o for o in spec.split(",") if o]
    return result


def switch_commands(info):
    """(on, off) commands of the device, None if it can't be switched"""
    sets = set_options(info)
    for on, off in SET_PAIRS:
        if on in sets and off in sets:
            return on, off
    for name in MODE_SETS:
        options = {o.lower(): o for o in sets.get(name, [])}
        off = next((options[w] for w in OFF_WORDS if w in options), None)
        on = next((options[w] for w in ON_WORDS if w in options), None)
        if on and off:
            return f"{name} {on}", f"{name} {off}"
    return None


def level_command(info):
    """{level_cmd, level_unit, level_min, level_max} if the power can be set"""
    for name, options in set_options(info).items():
        if not LEVEL_SETS.match(name):
            continue
        numbers = [kinds.number(o) for o in options]
        numbers = [n for n in numbers if n is not None]
        watt = "power" in name.lower()
        low, high = (500, 3000) if watt else (6, 16)
        if options and options[0] == "slider" and len(numbers) >= 3:
            low, high = numbers[0], numbers[2]
        elif len(numbers) >= 2:
            low, high = min(numbers), max(numbers)
        if watt and high <= 100:
            return {
                "level_cmd": name,
                "level_unit": "%",
                "level_min": max(low, 1),
                "level_max": high,
            }
        return {
            "level_cmd": name,
            "level_unit": "W" if watt else "A3",
            # a car needs at least 6 A
            "level_min": max(low, 1 if watt else 6),
            "level_max": high,
        }
    return None


def consumer_kind(info):
    """car, water, pool ... for the icon and the order, "" if unknown"""
    if info.get("FHEMPYTYPE") in CAR_FHEMPYTYPES or views.detect(info) == "wallbox":
        return "car"
    text = f"{info['NAME']} {alias(info)}".lower()
    for kind, words in CONSUMER_WORDS.items():
        if any(word in text for word in words):
            return kind
    return ""


def power_reading(info):
    readings = info.get("readings") or {}
    for name in ("charging_power", "chargingPower", "charge_power", "apower"):
        if name in readings:
            return name
    return model.power_reading(info)


def consumers(infos, used=()):
    """all devices which can be switched, the ones worth managing first"""
    result = []
    for info in infos.values():
        if not usable(info) or info["NAME"] in used:
            continue
        commands = switch_commands(info)
        if commands is None:
            continue
        kind = consumer_kind(info)
        type_ = kinds.detect_type({**info, "alias": alias(info)})
        reading = power_reading(info)
        score = 0
        if kind:
            score += 40 if kind == "car" else 30
        if type_ not in ("light", "dimmer", "blind", "lock", "fan"):
            if reading:
                score += 20
        elif not kind:
            score = -10
        rooms = str((info.get("attrs") or {}).get("room") or "").split(",")
        entry = {
            "device": info["NAME"],
            "name": alias(info),
            "room": rooms[0],
            "kind": kind,
            "score": score,
            "on_cmd": commands[0],
            "off_cmd": commands[1],
            "measured": bool(reading),
        }
        entry.update(level_command(info) or {})
        result.append(entry)
    result.sort(key=lambda c: (-c["score"], c["name"].lower()))
    return result


def is_on(info, settings):
    """True, False or None: does the device say that it is on?"""
    readings = info.get("readings") or {}
    for command, result in ((settings.on_cmd, True), (settings.off_cmd, False)):
        name, _, value = command.partition(" ")
        if value and name in readings:
            same = str(readings[name]).strip().lower() == value.strip().lower()
            if same:
                return result
            if result is False:
                # another mode, e.g. chosen in the app of the wallbox
                return None
    return kinds.state("switch", {"TYPE": "", "sets": "", **info}).get("on")


# --- conditions "Car:soc>=80" ---


def parse_condition(text):
    """(device, reading, operator, value), None if it isn't a condition"""
    match = CONDITION.match(str(text or "").strip())
    return match.groups() if match else None


def check_condition(text, infos):
    """True, False or None (no such value)"""
    parsed = parse_condition(text)
    if parsed is None:
        return None
    device, reading, operator, wanted = parsed
    value = ((infos.get(device) or {}).get("readings") or {}).get(reading)
    if value is None:
        return None
    wanted = wanted.strip()
    if operator in ("=", "!="):
        same = str(value).strip().lower() == wanted.lower()
        return same if operator == "=" else not same
    left, right = kinds.number(value), kinds.number(wanted)
    if left is None or right is None:
        return None
    return {
        "<": left < right,
        "<=": left <= right,
        ">": left > right,
        ">=": left >= right,
    }[operator]
