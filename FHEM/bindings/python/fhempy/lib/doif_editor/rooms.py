"""Room values: one reading for a whole room, e.g. "a window in the living
room is open" or "lowest temperature in the bedroom".

room_value = {"name": "Wohnzimmer_open", "room": "Wohnzimmer",
              "kind": "open" | "motion" | "light" | "temperature" | "humidity",
              "func": "count" | "min" | "max" | "avg"}

Which devices belong to a room value is decided by the room attribute and the
kind of the device (genericDeviceType, sets, readings, like matter_bridge),
never by its name alone. New devices in the room count automatically. fhempy
writes the readings <name> (number) and <name>_devices (active devices or the
device with the lowest/highest value) to the editor device, rules use them like
any reading, e.g. [automations:Wohnzimmer_open] > 0.
Pure functions, no FHEM access.
"""

from ..matter_bridge import devices as bridge
from . import values

# kind -> (device types which count, function of the matter state -> value)
KINDS = {
    "open": {"types": ("contact",), "binary": True},
    "motion": {"types": ("motion",), "binary": True},
    "light": {"types": ("light", "dimmer"), "binary": True},
    "temperature": {"types": ("temperature", "thermostat"), "binary": False},
    "humidity": {"types": ("humidity",), "binary": False},
}
BINARY_FUNCS = ("count",)
NUMBER_FUNCS = ("min", "max", "avg")


def funcs_of(kind):
    if kind not in KINDS:
        return ()
    return BINARY_FUNCS if KINDS[kind]["binary"] else NUMBER_FUNCS


def default_func(kind):
    funcs = funcs_of(kind)
    return funcs[0] if funcs else ""


def reading_name(room, kind, func=""):
    """Wohnzimmer + open -> Wohnzimmer_open, Bad + temperature + min ->
    Bad_temperature_min"""
    func = func or default_func(kind)
    text = f"{room} {kind}"
    if func != "count":
        text += f" {func}"
    return values.reading_name(text)


def validate(item):
    """normalised room value or ValueError"""
    room = str(item.get("room", "")).strip()
    kind = str(item.get("kind", "")).strip()
    if not room or "," in room:
        raise ValueError("room missing")
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind}, possible: {', '.join(KINDS)}")
    func = str(item.get("func") or default_func(kind))
    if func not in funcs_of(kind):
        raise ValueError(
            f"unknown function {func} for {kind}, possible: "
            + ", ".join(funcs_of(kind))
        )
    name = str(item.get("name") or reading_name(room, kind, func))
    if not values.NAME_RE.match(name):
        raise ValueError(f"invalid name {name}")
    return {"name": name, "room": room, "kind": kind, "func": func}


def rooms_of(info):
    attrs = info.get("attrs", {}) or {}
    return [r.strip() for r in str(attrs.get("room", "")).split(",") if r.strip()]


def _bridge_info(info):
    attrs = info.get("attrs", {}) or {}
    return {
        "TYPE": info.get("TYPE", ""),
        "NAME": info.get("NAME", ""),
        "alias": attrs.get("alias", ""),
        "sets": info.get("sets", ""),
        "readings": info.get("readings", {}) or {},
        "attrs": attrs,
    }


def device_types(info):
    """all functions of a device: main type and extra sensors"""
    data = _bridge_info(info)
    main = bridge.detect_type(data)
    if main is None:
        return set()
    return {main} | set(bridge.extra_sensors(main, data))


def fits(info, kind):
    return bool(device_types(info) & set(KINDS[kind]["types"]))


def members(devices, room, kind, own=""):
    """names of the devices of a room which count for kind"""
    result = []
    for name, info in sorted(devices.items()):
        if name == own or info.get("TYPE") in ("DOIF", "notify", "at", "watchdog"):
            continue
        if room in rooms_of(info) and fits(info, kind):
            result.append(name)
    return result


def device_value(info, kind):
    """True/False/None for binary kinds, a number or None for the others"""
    data = _bridge_info(info)
    if kind == "open":
        closed = bridge.state("contact", data).get("closed")
        return None if closed is None else not closed
    if kind == "motion":
        return bridge.state("motion", data).get("occupied")
    if kind == "light":
        main = bridge.detect_type(data)
        return bridge.state(main if main in ("light", "dimmer") else "light", data).get(
            "on"
        )
    if kind == "temperature":
        return bridge.number(bridge._reading(data, *bridge.CURRENT_READINGS))
    if kind == "humidity":
        return bridge.state("humidity", data).get("humidity")
    return None


def _label(name, infos):
    attrs = (infos.get(name) or {}).get("attrs", {}) or {}
    return attrs.get("alias") or name


def compute(item, names, infos):
    """(value, devices text): count of active devices or min/max/avg; value
    None if no device has a value"""
    kind = item["kind"]
    func = item.get("func") or default_func(kind)
    found = []
    for name in names:
        info = infos.get(name)
        if info is None:
            continue
        found.append((name, device_value(info, kind)))
    if KINDS[kind]["binary"]:
        active = [name for name, value in found if value is True]
        return len(active), ", ".join(_label(n, infos) for n in active)
    numbers = [(value, name) for name, value in found if value is not None]
    if not numbers:
        return None, ""
    if func == "min":
        value, name = min(numbers)
        return round(value, 1), _label(name, infos)
    if func == "max":
        value, name = max(numbers)
        return round(value, 1), _label(name, infos)
    value = sum(v for v, _ in numbers) / len(numbers)
    return round(value, 1), ", ".join(_label(n, infos) for _, n in numbers)


def readings_of(item, result):
    value, text = result
    name = item["name"]
    return {
        name: "" if value is None else format_number(value),
        name + "_devices": text,
    }


def format_number(value):
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return str(value)


def available(devices, own=""):
    """{room: [kinds with at least one device]} for the editor"""
    result = {}
    for name, info in devices.items():
        if name == own:
            continue
        types = device_types(info)
        if not types:
            continue
        for room in rooms_of(info):
            if room in ("hidden", "Automations"):
                continue
            kinds = result.setdefault(room, set())
            for kind, spec in KINDS.items():
                if types & set(spec["types"]):
                    kinds.add(kind)
    return {room: sorted(kinds) for room, kinds in sorted(result.items()) if kinds}
