"""What changes when a device is replaced by another one.

The new device takes over the name of the old one. Automations, plots,
logs, groups and dashboards name devices by their name, so they keep
working without being changed. What differs between the two devices is
bridged on the new device:

- readings with other names (power -> ENERGY_Power): userReadings on the
  new device give the old names again, with every new value. Logs and plots
  go on with the same reading names, so the history stays one curve.
- set commands with other names: rules which use them get the new name.
- on/off written in capitals (ON/OFF): eventMap turns them into on/off.
- room, alias, icon and the other attributes for people come from the old
  device.

All functions here are pure, the module reads FHEM and runs the result.
"""

import re

# devices which are logic, logs or views and not a device of the home
LOGIC_TYPES = {
    "at",
    "autocreate",
    "Calendar",
    "cmdalias",
    "DbLog",
    "DbRep",
    "DOIF",
    "dummy_helper",
    "eventTypes",
    "FHEMWEB",
    "FileLog",
    "global",
    "HMinfo",
    "LightScene",
    "logProxy",
    "notify",
    "readingsGroup",
    "readingsProxy",
    "SVG",
    "statistics",
    "structure",
    "telnet",
    "Twilight",
    "Astro",
    "watchdog",
    "weblink",
    "WeekdayTimer",
    "weekprofile",
    "allowed",
    "MQTT2_SERVER",
    "MQTT2_CLIENT",
    "BindingsIo",
    "fhempy_server",
    "FHEMWEB_jsonp",
}
# rules whose definition may name the device in a set command
RULE_TYPES = {"notify", "DOIF", "at", "watchdog", "WeekdayTimer", "DOIFtools"}
# views of the device: plots, logs, groups
VIEW_TYPES = {
    "SVG",
    "FileLog",
    "DbLog",
    "logProxy",
    "readingsGroup",
    "readingsProxy",
    "weblink",
    "structure",
    "LightScene",
    "statistics",
    "DbRep",
}

# attributes for people: always taken from the old device
COPY_ATTRS = (
    "alias",
    "room",
    "group",
    "comment",
    "sortby",
    "icon",
    "genericDeviceType",
    "alexaName",
    "alexaRoom",
    "siriName",
    "gassistantName",
    "homebridgeMapping",
    "matterType",
)
# taken only if the new device has none: they depend on its readings and
# commands, which the new device may bring along itself
COPY_IF_EMPTY = ("stateFormat", "devStateIcon", "cmdIcon", "widgetOverride")
# technical groups FHEM puts new devices in
NEW_DEVICE_ROOMS = {"Unsorted"}

# readings which say nothing about the device
SKIP_READINGS = {
    "state",
    "lastRcv",
    "IODev",
    "associatedWith",
    "lastSeen",
    "last_seen",
    "linkquality",
    "rssi",
    "RSSI",
    "LWT",
    "attrTemplateVersion",
    "presence",
}

# names which mean the same, compared without case, "_", "-" and spaces
SYNONYMS = {
    "power": [
        "power",
        "curpower",
        "currentpower",
        "activepower",
        "energypower",
        "powerw",
        "watt",
        "watts",
        "leistung",
        "loadpower",
        "actpower",
        "apower",
        "wirkleistung",
        "power1",
        "consumption",
    ],
    "energy": [
        "energy",
        "energytotal",
        "totalenergy",
        "total",
        "energytotalkwh",
        "energyconsumed",
        "totalconsumption",
        "zaehlerstand",
        "sumenergy",
        "energykwh",
    ],
    "energy_today": ["energytoday", "today", "todayenergy", "dailyenergy"],
    "voltage": ["voltage", "energyvoltage", "volt", "spannung"],
    "current": ["current", "energycurrent", "ampere", "strom"],
    "temperature": [
        "temperature",
        "temp",
        "measuredtemp",
        "temperaturec",
        "currenttemperature",
        "localtemperature",
        "temperatur",
    ],
    "humidity": [
        "humidity",
        "hum",
        "relativehumidity",
        "luftfeuchte",
        "luftfeuchtigkeit",
    ],
    "battery": [
        "battery",
        "batterypercent",
        "batterylevel",
        "batterypercentage",
        "batt",
        "batteryperc",
        "bat",
    ],
    "battery_low": ["batterylow", "lowbattery", "batterystate", "batterywarning"],
    "illuminance": ["illuminance", "lux", "illuminancelux", "luminance"],
    "motion": ["motion", "occupancy", "pir", "bewegung"],
    "contact": ["contact", "window", "door", "kontakt"],
    "pressure": ["pressure", "airpressure", "luftdruck"],
    "co2": ["co2", "carbondioxide"],
    "desired_temperature": [
        "desiredtemp",
        "desiredtemperature",
        "currentheatingsetpoint",
        "occupiedheatingsetpoint",
        "setpoint",
        "targettemperature",
        "settemperature",
    ],
    "valve": ["valveposition", "valve", "valvestate", "actuator"],
    "brightness": ["brightness", "pct", "dim", "level", "bri"],
    "position": ["position", "currentposition", "shutterposition"],
    "color_temperature": ["colortemp", "ct", "colortemperature"],
    "water": ["water", "waterleak", "leak", "wasser"],
    "smoke": ["smoke", "rauch"],
}
# set commands which mean the same
COMMAND_SYNONYMS = {
    "on": ["on"],
    "off": ["off"],
    "toggle": ["toggle"],
    "brightness": ["pct", "dim", "brightness", "level", "bri"],
    "position": ["position", "pct", "level"],
    "color_temperature": ["ct", "colortemp", "colortemperature"],
    "desired_temperature": [
        "desiredtemp",
        "desiredtemperature",
        "currentheatingsetpoint",
        "occupiedheatingsetpoint",
        "temperature",
        "settemperature",
    ],
    "open": ["open", "up", "auf"],
    "close": ["close", "down", "zu"],
    "stop": ["stop"],
}
# state values written in capitals by some devices (Zigbee2MQTT, Tasmota)
STATE_WORDS = ("on", "off", "open", "closed", "close")

NAME_RE = re.compile(r"^[A-Za-z0-9._]+$")
READING_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def norm(name):
    return re.sub(r"[\s_\-.]", "", str(name)).lower()


def group_of(name, table=SYNONYMS):
    key = norm(name)
    for group, names in table.items():
        if key in names:
            return group
    return ""


def _last_part(name):
    parts = [p for p in re.split(r"[_\-.]", str(name)) if p]
    return parts[-1].lower() if parts else ""


def _number(value):
    match = re.match(r"^\s*(-?\d+(?:[.,]\d+)?)", str(value or ""))
    return float(match.group(1).replace(",", ".")) if match else None


def _plausible(old_value, new_value):
    """values of two devices measuring the same are of the same kind: both
    numbers or both words. The old value may be days old, so numbers are not
    compared."""
    a, b = _number(old_value), _number(new_value)
    if old_value in ("", None) or new_value in ("", None):
        return True
    return (a is None) == (b is None)


def match_reading(old, old_value, new_readings):
    """(new reading, sure) for a reading of the old device, ("", False):
    nothing fits"""
    if old in new_readings:
        return old, True
    candidates = []
    group = group_of(old)
    for new, value in new_readings.items():
        if new in SKIP_READINGS:
            continue
        score = 0
        if new.lower() == old.lower():
            score = 4
        elif group and group_of(new) == group:
            score = 3
        elif _last_part(new) == old.lower() or _last_part(old) == new.lower():
            score = 2
        elif group and group_of(_last_part(new)) == group:
            score = 1
        if score and _plausible(old_value, value):
            candidates.append((score, -len(new), new))
    if not candidates:
        return "", False
    candidates.sort(reverse=True)
    best = candidates[0]
    # two equally good ones: the user decides
    sure = best[0] >= 2 and (len(candidates) == 1 or candidates[1][0] < best[0])
    return best[2], sure


def set_names(sets):
    """names of the set commands in a getAllSets answer"""
    names = []
    for word in str(sets or "").split():
        name = word.split(":", 1)[0]
        if name and name not in names and name != "?":
            names.append(name)
    return names


def match_command(old, new_commands):
    if old in new_commands:
        return old
    for new in new_commands:
        if new.lower() == old.lower():
            return new
    group = group_of(old, COMMAND_SYNONYMS)
    if group:
        for new in new_commands:
            if norm(new) in COMMAND_SYNONYMS[group]:
                return new
    return ""


def state_conditions(name, devices):
    """automations which compare the reading state itself ([Dev:state],
    ReadingsVal("Dev","state",...)): eventMap changes events and STATE, the
    reading keeps the capitals"""
    return [
        other
        for other, info in sorted(devices.items(), key=lambda i: i[0].lower())
        if info.get("TYPE") in RULE_TYPES
        and "state" in used_readings(name, [str(info.get("DEF") or "")])
    ]


def _name_re(name):
    return re.compile(r"(?<![\w.])" + re.escape(name) + r"(?![\w])")


def used_readings(name, texts):
    """reading names written next to the device name, like [Dev:power],
    ReadingsVal("Dev","power",0) or Dev:power in a log regexp"""
    found = set()
    pattern = re.compile(
        r"(?<![\w.])"
        + re.escape(name)
        + r"""(?:\s*["']?\s*[:,]\s*["']?\s*|:\(?)([\w.\-|]+)"""
    )
    for text in texts:
        for match in pattern.finditer(text):
            for part in re.split(r"[|]", match.group(1)):
                part = part.strip(".*()")
                if part and READING_RE.match(part):
                    found.add(part)
    return found


def used_commands(name, texts):
    found = set()
    pattern = re.compile(
        r"\bset\s+(?:[\w.]+,)*" + re.escape(name) + r"(?:,[\w.]+)*\s+([\w\-]+)"
    )
    for text in texts:
        for match in pattern.finditer(text):
            found.add(match.group(1))
    return found


def _pattern_tokens(text):
    """parts of a definition which may be a regexp of device names, like
    Lampe.* or (Bad|Flur)_Licht"""
    for token in re.findall(r"[\w.*+?|()\[\]^$\\-]{2,}", text):
        token = token.split(":", 1)[0]
        if re.search(r"[*+?|\[]|\.\*", token):
            yield token


def _matches_pattern(token, name):
    if token in (".*", ".+", "(.*)"):
        return False
    try:
        return re.fullmatch(token, name) is not None
    except re.error:
        return False


def uses(name, devices, skip=()):
    """[(device, how)] which name the device: how is "name" or "pattern".
    devices: {name: {"TYPE", "DEF", "attrs"}}"""
    direct = _name_re(name)
    found = []
    for other, info in sorted(devices.items(), key=lambda i: i[0].lower()):
        if other == name or other in skip:
            continue
        texts = [str(info.get("DEF") or "")] + [
            str(v) for v in (info.get("attrs") or {}).values()
        ]
        how = ""
        if any(direct.search(t) for t in texts):
            how = "name"
        elif info.get("TYPE") in RULE_TYPES | VIEW_TYPES and any(
            _matches_pattern(tok, name) for t in texts for tok in _pattern_tokens(t)
        ):
            how = "pattern"
        if how:
            found.append((other, how))
    # plots and views show a log of the device: SVG FileLog_X:gplot:CURRENT
    logs = {o for o, _ in found if devices[o].get("TYPE") in ("FileLog", "DbLog")}
    for other, info in sorted(devices.items(), key=lambda i: i[0].lower()):
        if other in skip or info.get("TYPE") not in ("SVG", "weblink"):
            continue
        source = re.split(r"[:\s]", str(info.get("DEF") or "").strip(), maxsplit=1)[0]
        if source in logs and other not in dict(found):
            found.append((other, "log"))
    return found


def kind_of_use(type_):
    if type_ in RULE_TYPES:
        return "automation"
    if type_ in ("SVG", "FileLog", "DbLog", "logProxy", "statistics", "DbRep"):
        return "history"
    if type_ in ("structure", "LightScene"):
        return "group"
    if type_ in ("readingsGroup", "readingsProxy", "weblink"):
        return "view"
    return "device"


def rooms(value):
    return [r for r in str(value or "").split(",") if r.strip()]


def merged_rooms(old_value, new_value, new_type):
    """rooms of the old device, the technical group of the new one stays"""
    result = rooms(old_value)
    for room in rooms(new_value):
        if room in NEW_DEVICE_ROOMS and result:
            continue
        if room not in result and (room == new_type or not result):
            result.append(room)
    return ",".join(result)


def split_user_readings(value):
    """userReadings as list of single definitions"""
    text = str(value or "").strip()
    if not text:
        return []
    parts, depth, current = [], 0, ""
    for char in text:
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        if char == "," and depth == 0:
            if current.strip():
                parts.append(current.strip())
            current = ""
            continue
        current += char
    if current.strip():
        parts.append(current.strip())
    return parts


def user_reading_names(value):
    return [
        re.split(r"[:\s{]", part, maxsplit=1)[0] for part in split_user_readings(value)
    ]


def bridge_line(old, new):
    """userReading which gives reading new also as old"""
    trigger = re.escape(new)
    return f'{old}:{trigger}:.* {{ReadingsVal($name,"{new}","")}}'


def state_map(old_state, new_state, new_commands):
    """eventMap when the new device writes the same states in capitals"""
    old_s, new_s = str(old_state or ""), str(new_state or "")
    if old_s.lower() not in STATE_WORDS or old_s == new_s:
        return ""
    if new_s.lower() != old_s.lower() or new_s != new_s.upper():
        return ""
    words = [w for w in STATE_WORDS if w.upper() in new_commands or w == old_s.lower()]
    words = [w for w in words if w != "close" or "closed" not in words]
    return "/" + "/".join(f"{w.upper()}:{w}" for w in words) + "/"


def _reading_items(old, new, used):
    items = []
    old_readings = old.get("readings") or {}
    new_readings = new.get("readings") or {}
    for reading, value in sorted(old_readings.items(), key=lambda i: i[0].lower()):
        if reading in SKIP_READINGS or reading.startswith("."):
            continue
        if reading in new_readings:
            continue
        target, sure = match_reading(reading, value, new_readings)
        items.append(
            {
                "old": reading,
                "new": target,
                "sure": bool(target) and sure,
                "used": reading in used,
                "group": group_of(reading) or group_of(target),
                "old_value": str(value)[:40],
                "new_value": str(new_readings.get(target, ""))[:40] if target else "",
            }
        )
    # used ones first, then the ones which found a partner
    items.sort(key=lambda i: (not i["used"], not i["new"], i["old"].lower()))
    return items


def preview(old, new, devices):
    """everything the page shows before replacing.
    old/new: {"NAME", "TYPE", "DEF", "attrs", "readings", "sets"}
    devices: all devices {name: {"TYPE", "DEF", "attrs"}}"""
    name = old["NAME"]
    texts = []
    for info in devices.values():
        texts.append(str(info.get("DEF") or ""))
        texts += [str(v) for v in (info.get("attrs") or {}).values()]
    used = used_readings(name, texts)
    readings = _reading_items(old, new, used)
    new_commands = set_names(new.get("sets"))
    commands = []
    event_map = ""
    if not (new.get("attrs") or {}).get("eventMap"):
        event_map = state_map(
            (old.get("readings") or {}).get("state", ""),
            (new.get("readings") or {}).get("state", ""),
            new_commands,
        )
    for command in sorted(used_commands(name, texts)):
        # on -> ON: eventMap translates it
        if command in new_commands or (event_map and command.upper() in new_commands):
            continue
        commands.append({"old": command, "new": match_command(command, new_commands)})
    users = [
        {
            "name": other,
            "alias": (devices[other].get("attrs") or {}).get("alias", ""),
            "kind": kind_of_use(devices[other].get("TYPE")),
            "how": how,
        }
        for other, how in uses(name, devices, skip=(new["NAME"],))
    ]
    return {
        "readings": readings,
        "new_readings": sorted(
            (r for r in (new.get("readings") or {}) if r not in SKIP_READINGS),
            key=str.lower,
        ),
        "commands": commands,
        "new_commands": sorted(new_commands, key=str.lower),
        "event_map": event_map,
        "state_check": state_conditions(name, devices) if event_map else [],
        "attrs": attr_changes(old, new, readings_map(readings), event_map),
        "uses": users,
    }


def readings_map(items, chosen=None):
    """{old: new} of the readings to bridge: chosen by the user (old: new,
    empty: not at all) or else the sure suggestions"""
    result = {}
    for item in items:
        if chosen is not None and item["old"] in chosen:
            target = chosen[item["old"]]
        else:
            target = item["new"] if item["sure"] else ""
        if target:
            result[item["old"]] = target
    return result


def attr_changes(old, new, mapping, event_map, commands=None):
    """{attribute: value} to set on the new device after the rename"""
    old_attrs, new_attrs = old.get("attrs") or {}, new.get("attrs") or {}
    result = {}
    for attr in COPY_ATTRS:
        value = old_attrs.get(attr, "")
        if attr == "room":
            value = merged_rooms(value, new_attrs.get("room", ""), new.get("TYPE"))
        if value and value != new_attrs.get(attr, ""):
            result[attr] = value
    for attr in COPY_IF_EMPTY:
        if old_attrs.get(attr) and not new_attrs.get(attr):
            result[attr] = old_attrs[attr]
    new_commands = set_names(new.get("sets"))
    web_cmd = old_attrs.get("webCmd", "")
    if web_cmd and not new_attrs.get("webCmd"):
        renamed = dict(commands or {})
        kept = []
        for cmd in web_cmd.split(":"):
            cmd = renamed.get(cmd, cmd)
            if cmd in new_commands or (event_map and cmd.upper() in new_commands):
                kept.append(cmd)
        if kept:
            result["webCmd"] = ":".join(kept)
    lines = split_user_readings(new_attrs.get("userReadings", ""))
    have = set(user_reading_names(new_attrs.get("userReadings", "")))
    added = False
    for old_reading, new_reading in sorted(mapping.items()):
        if old_reading in have:
            continue
        lines.append(bridge_line(old_reading, new_reading))
        added = True
    # computed readings of the old device, they use the old names
    for line in split_user_readings(old_attrs.get("userReadings", "")):
        reading = user_reading_names(line)[0]
        if reading not in have and reading not in mapping:
            lines.append(line)
            added = True
    if added:
        result["userReadings"] = ",\n".join(lines)
    if event_map:
        result["eventMap"] = event_map
    # custom attributes of the old device (userattr)
    extra = [
        a.split(":", 1)[0]
        for a in str(old_attrs.get("userattr", "")).split()
        if a.split(":", 1)[0] in old_attrs
        and a.split(":", 1)[0] not in new_attrs
        and a.split(":", 1)[0] not in result
    ]
    if extra:
        mine = str(new_attrs.get("userattr", "")).split()
        defs = [a for a in str(old_attrs.get("userattr", "")).split()]
        wanted = [d for d in defs if d.split(":", 1)[0] in extra]
        result["userattr"] = " ".join(mine + [w for w in wanted if w not in mine])
        for attr in extra:
            result[attr] = old_attrs[attr]
    return result


def rewrite_commands(name, definition, commands):
    """definition of a rule with set <name> <old> replaced by the new
    command names"""
    text = str(definition)
    for old, new in commands.items():
        if not new or old == new:
            continue
        pattern = re.compile(
            r"(\bset\s+(?:[\w.]+,)*"
            + re.escape(name)
            + r"(?:,[\w.]+)*\s+)"
            + re.escape(old)
            + r"(?![\w\-])"
        )
        text = pattern.sub(lambda m: m.group(1) + new, text)
    return text


def rule_changes(name, devices, commands):
    """{rule: (old definition, new definition)} for renamed set commands"""
    changes = {}
    if not any(new and new != old for old, new in commands.items()):
        return changes
    for other, info in devices.items():
        if info.get("TYPE") not in RULE_TYPES:
            continue
        definition = str(info.get("DEF") or "")
        changed = rewrite_commands(name, definition, commands)
        if changed != definition:
            changes[other] = (definition, changed)
    return changes


def candidate_score(old, info, newest_nr):
    """how likely info is the new device which replaces old"""
    score = 0.0
    old_readings = old.get("readings") or {}
    new_readings = info.get("readings") or {}
    wanted = [r for r in old_readings if r not in SKIP_READINGS]
    if wanted:
        hits = sum(1 for r in wanted if match_reading(r, "", new_readings)[0])
        score += 50.0 * hits / len(wanted)
    if info.get("NR", 0) > old.get("NR", 0):
        score += 15
        # the newest devices first
        if newest_nr:
            score += 10.0 * info.get("NR", 0) / newest_nr
    home = [
        r
        for r in rooms((info.get("attrs") or {}).get("room", ""))
        if r not in NEW_DEVICE_ROOMS and r != info.get("TYPE")
    ]
    if not home:
        score += 15
    if info.get("TYPE") == old.get("TYPE"):
        score += 5
    if info.get("age") is not None and info["age"] < 86400:
        score += 5
    return score


def is_device(info):
    """a device of the home, not logic or a view"""
    if info.get("TYPE") in LOGIC_TYPES:
        return False
    if info.get("TYPE") == "fhempy" and info.get("FHEMPYTYPE") in FHEMPY_LOGIC:
        return False
    return bool(info.get("readings"))


# fhempy modules which are logic or pages, not devices
FHEMPY_LOGIC = {
    "device_replace",
    "doctor",
    "dashboard",
    "fresh_ui",
    "doif_editor",
    "timeline",
    "habits",
    "search",
    "home_organizer",
    "notifications",
    "radio",
    "voice_assistant",
    "getting_started",
    "autodiscovery",
    "mcp_server",
    "matter_bridge",
    "remote_access",
    "github_backup",
    "github_restore",
    "system_update",
    "fhempy_local",
    "house_ghost",
    "push",
    "appliance_monitor",
    "heating_control",
    "celebration",
}
