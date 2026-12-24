"""Finds rooms, their climate sensors and windows and the outdoor values in
the FHEM devices. Devices are recognised by their readings, genericDeviceType
and module, never by their name. Pure functions, no FHEM access.

infos: name -> {TYPE, FHEMPYTYPE, room, alias, generic, sets,
readings: {name: value}, times: {name: "YYYY-MM-DD HH:MM:SS"}}
"""

import re

from ..matter_bridge import devices as kinds

TEMPERATURE_READINGS = (
    "temperature",
    "measured-temp",
    "measuredTemperature",
    "actualTemperature",
    "currentTemperature",
    "local_temperature",
    "temp",
)
HUMIDITY_READINGS = ("humidity", "relativeHumidity", "relative_humidity", "hum")
CO2_READINGS = ("co2", "CO2", "carbonDioxide", "carbon_dioxide", "eco2")
CONTACT_READINGS = ("contact", "state")
OUTDOOR_TEMPERATURE = ("cur_temperature", "temperature", "temp_c", "fc0_temp")
OUTDOOR_HUMIDITY = ("cur_humidity", "humidity", "fc0_humidity")
# all reading names the module reads, for the device list and the events
READINGS = (
    TEMPERATURE_READINGS
    + HUMIDITY_READINGS
    + CO2_READINGS
    + CONTACT_READINGS
    + OUTDOOR_TEMPERATURE
    + OUTDOOR_HUMIDITY
)
READING_PATTERN = "^(" + "|".join(re.escape(r) for r in sorted(set(READINGS))) + ")$"

WEATHER_TYPES = ("Weather", "PROPLANTA", "DWD_OpenData", "OPENWEATHER")
WEATHER_FHEMPYTYPES = ("openmeteo_weather", "geosphere", "google_weather")
# fhempy modules which only show or use values of other devices
OWN_FHEMPYTYPES = (
    "ventilation",
    "heating_control",
    "dashboard",
    "fresh_ui",
    "matter_bridge",
    "timeline",
    "habits",
)
DOOR_TYPES = ("door", "garage")
IGNORED_ROOMS = ("fhempy", "hidden", "unsorted", "everything", "")
NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?")


def number(value):
    if value is None:
        return None
    match = NUMBER.search(str(value))
    if match is None:
        return None
    return float(match.group(0).replace(",", "."))


def first_number(readings, names):
    """(reading, value) of the first of names with a number"""
    for name in names:
        value = number(readings.get(name))
        if value is not None:
            return name, value
    return None, None


def room_of(info):
    for room in str(info.get("room") or "").split(","):
        room = room.strip()
        if room.lower() not in IGNORED_ROOMS:
            return room
    return ""


def is_weather(info):
    return (
        info.get("TYPE") in WEATHER_TYPES
        or info.get("FHEMPYTYPE") in WEATHER_FHEMPYTYPES
    )


def _kind_info(name, info):
    return {
        "NAME": name,
        "TYPE": info.get("TYPE", ""),
        "alias": info.get("alias", ""),
        "sets": info.get("sets", ""),
        "readings": info.get("readings") or {},
        "attrs": {"genericDeviceType": info.get("generic", "")},
    }


def is_window(name, info, wanted=()):
    """window contact (also tilted handles). Doors (genericDeviceType door or
    garage) only if the user added them (attr windows)."""
    if name in wanted:
        return True
    generic = str(info.get("generic") or "").lower()
    if generic in DOOR_TYPES:
        return False
    if kinds.detect_type(_kind_info(name, info)) != "contact":
        return False
    return window_open(info) is not None


def window_open(info):
    """True open or tilted, False closed, None unknown"""
    closed = kinds.state("contact", _kind_info("", info)).get("closed")
    return None if closed is None else not closed


def contact_reading(info):
    readings = info.get("readings") or {}
    return "contact" if "contact" in readings else "state"


def climate(info):
    """indoor values of a sensor: {temperature, humidity, co2} and the
    reading names used"""
    readings = info.get("readings") or {}
    values, used = {}, {}
    for key, names in (
        ("temperature", TEMPERATURE_READINGS),
        ("humidity", HUMIDITY_READINGS),
        ("co2", CO2_READINGS),
    ):
        reading, value = first_number(readings, names)
        if reading is not None:
            values[key] = value
            used[key] = reading
    return values, used


def outdoor_values(info):
    readings = info.get("readings") or {}
    values = {}
    names = (
        (OUTDOOR_TEMPERATURE, OUTDOOR_HUMIDITY)
        if is_weather(info)
        else (TEMPERATURE_READINGS, HUMIDITY_READINGS)
    )
    for key, candidates in zip(("temperature", "humidity"), names):
        _, value = first_number(readings, candidates)
        values[key] = value
    return values


def find_outdoor(infos, wanted=""):
    """device for the outdoor values: the attribute, else a weather device
    which has a humidity (else one with temperature only)"""
    if wanted:
        return wanted if wanted in infos else None
    best = None
    for name in sorted(infos):
        info = infos[name]
        if not is_weather(info):
            continue
        values = outdoor_values(info)
        if values["temperature"] is None:
            continue
        if values["humidity"] is not None:
            return name
        best = best or name
    return best


def discover(infos, own_name="", outdoor="", windows=(), exclude=(), rooms=()):
    """{"outdoor": name or None, "rooms": {room: {"sensors": [names],
    "windows": [names]}}}"""
    outdoor = find_outdoor(infos, outdoor)
    found = {}
    wanted_rooms = {r.lower() for r in rooms}
    for name in sorted(infos):
        info = infos[name]
        if name in (own_name, outdoor) or name in exclude:
            continue
        if is_weather(info) or info.get("FHEMPYTYPE") in OWN_FHEMPYTYPES:
            continue
        room = room_of(info)
        if not room or (wanted_rooms and room.lower() not in wanted_rooms):
            continue
        entry = None
        if is_window(name, info, windows):
            entry = found.setdefault(room, {"sensors": [], "windows": []})
            entry["windows"].append(name)
        values, _ = climate(info)
        if "humidity" in values or "co2" in values:
            # temperature alone (e.g. a thermostat) tells nothing about the air
            entry = entry or found.setdefault(room, {"sensors": [], "windows": []})
            entry["sensors"].append(name)
    return {
        "outdoor": outdoor,
        "rooms": dict(sorted(found.items(), key=lambda item: item[0].lower())),
    }


def room_values(sensors, infos):
    """values of a room: the sensor with the highest humidity counts (the
    damp corner decides), the highest CO2 and the temperature of that sensor"""
    best, co2 = None, None
    for name in sensors:
        values, _ = climate(infos.get(name, {}))
        if values.get("co2") is not None:
            co2 = max(co2 or 0, values["co2"])
        if values.get("humidity") is None:
            continue
        if best is None or values["humidity"] > best["humidity"]:
            best = values
    result = {"temperature": None, "humidity": None, "co2": co2}
    if best:
        result["temperature"] = best.get("temperature")
        result["humidity"] = best["humidity"]
    elif sensors:
        temps = [climate(infos.get(n, {}))[0].get("temperature") for n in sensors]
        temps = [t for t in temps if t is not None]
        result["temperature"] = temps[0] if temps else None
    return result


OUTDOOR_HINTS = (
    "aussen",
    "außen",
    "outdoor",
    "outside",
    "garten",
    "garden",
    "balkon",
    "balcony",
    "terrasse",
    "terrace",
)


def suggest_outdoor(infos, found):
    """a humidity sensor whose name, alias or room hints at outdoors, only
    as suggestion for the user to confirm (attr outdoor_sensor)"""
    if (
        found.get("outdoor")
        and outdoor_values(infos[found["outdoor"]])["humidity"] is not None
    ):
        return None
    for room in found["rooms"].values():
        for name in room["sensors"]:
            info = infos.get(name, {})
            text = " ".join(
                (name, str(info.get("alias") or ""), str(info.get("room") or ""))
            ).lower()
            if any(hint in text for hint in OUTDOOR_HINTS):
                if climate(info)[0].get("humidity") is not None:
                    return name
    return None
