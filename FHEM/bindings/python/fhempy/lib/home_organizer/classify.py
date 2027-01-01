"""Tells real rooms of the home (living room, kitchen) from technical rooms
(Zigbee, MQTT2_DEVICE, Logs, System ...) which FHEM users create to group
devices. Pure functions, home_organizer.py reads FHEM and writes back.

Signals, strongest first:
1. the user decided (kept in .fhempy/home_organizer/<name>.json)
2. system rooms of FHEM and fhempy (hidden, Unsorted, Logs, fhempy ...)
3. the name: a word of a room of the home (Küche, Bad, Kinderzimmer Anna,
   EG, ...) or a technical word or the name of a module type (Zigbee,
   MQTT2_DEVICE, Homematic, Batterie ...)
4. the devices: only logic (DOIF, notify, FileLog ...), gateways and
   fhempy tools; or most devices are also in other rooms which are real
   rooms (the room cuts across the home: a group, not a place)
Names alone only make a suggestion the user can change with one click,
every room says why it was classified and whether this is certain.
"""

import re

REAL = "real"
TECHNICAL = "technical"

# rooms FHEM, FHEMWEB and fhempy create on their own
SYSTEM_ROOMS = {
    "hidden",
    "unsorted",
    "everything",
    "all",
    "fhempy",
    "timeline",
    "matterbridge",
    "automations",
    "ai",
    "system",
    "logs",
    "plots",
    "tablets",
}

# words of rooms of the home (written without umlauts, lower case);
# a room name matches when one of its words starts with one of these
REAL_WORDS = (
    "wohnzimmer",
    "wohnraum",
    "wohnkueche",
    "wohnen",
    "kueche",
    "kochen",
    "essen",
    "esszimmer",
    "speis",
    "bad",
    "badezimmer",
    "dusche",
    "wc",
    "toilette",
    "klo",
    "schlafzimmer",
    "schlafen",
    "kinderzimmer",
    "kinder",
    "jugendzimmer",
    "gaeste",
    "gastzimmer",
    "buero",
    "arbeitszimmer",
    "homeoffice",
    "flur",
    "diele",
    "gang",
    "vorraum",
    "eingang",
    "windfang",
    "treppe",
    "stiege",
    "keller",
    "dachboden",
    "speicher",
    "garage",
    "carport",
    "garten",
    "terrasse",
    "balkon",
    "loggia",
    "wintergarten",
    "waschkueche",
    "hwr",
    "hauswirtschaft",
    "technikraum",
    "heizraum",
    "abstellraum",
    "ankleide",
    "hobby",
    "werkstatt",
    "fitness",
    "sauna",
    "pool",
    "aussen",
    "draussen",
    "hof",
    "einfahrt",
    "gartenhaus",
    "schuppen",
    "zimmer",
    "erdgeschoss",
    "obergeschoss",
    "dachgeschoss",
    "untergeschoss",
    "living",
    "kitchen",
    "dining",
    "bath",
    "bathroom",
    "shower",
    "toilet",
    "bedroom",
    "kids",
    "nursery",
    "guest",
    "office",
    "study",
    "hall",
    "hallway",
    "corridor",
    "entrance",
    "entry",
    "stairs",
    "basement",
    "cellar",
    "attic",
    "garden",
    "terrace",
    "patio",
    "balcony",
    "laundry",
    "utility",
    "workshop",
    "outdoor",
    "outside",
    "yard",
    "driveway",
    "room",
    "floor",
)
# whole words for floors: EG, 1.OG, OG2 ...
FLOOR_RE = re.compile(r"^(?:\d*\.?)(?:eg|og|dg|ug|kg|sb)(?:\d*)$")

# words of technical groups (whole words or starts of words)
TECH_WORDS = (
    "zigbee",
    "z2m",
    "zwave",
    "mqtt",
    "homematic",
    "hmip",
    "cul",
    "tasmota",
    "shelly",
    "hue",
    "deconz",
    "conbee",
    "tradfri",
    "knx",
    "enocean",
    "ble",
    "bluetooth",
    "wlan",
    "wifi",
    "lan",
    "netzwerk",
    "network",
    "server",
    "system",
    "technik",
    "interface",
    "schnittstelle",
    "gateway",
    "bridge",
    "logging",
    "log",
    "logs",
    "plot",
    "plots",
    "svg",
    "dblog",
    "filelog",
    "batterie",
    "batterien",
    "battery",
    "batteries",
    "watchdog",
    "notify",
    "doif",
    "automation",
    "automatik",
    "steuerung",
    "logik",
    "logic",
    "script",
    "skript",
    "alexa",
    "homekit",
    "googlehome",
    "tablet",
    "dashboard",
    "ftui",
    "test",
    "debug",
    "config",
    "konfiguration",
    "backup",
    "update",
    "dummy",
    "dummies",
    "fhem",
    "fhempy",
    "python",
    "esphome",
    "matter",
    "sonos",
    "tuya",
    "unifi",
    "fritzbox",
    "fritz",
    "presence",
    "anwesenheit",
    "residents",
    "bewohner",
    "wetter",
    "weather",
    "kalender",
    "calendar",
    "energie",
    "energy",
    "strom",
    "sensoren",
    "sensors",
    "aktoren",
    "actors",
    "geraete",
    "devices",
    "alle",
)

# module types which are logic, not devices in a room
LOGIC_TYPES = {
    "DOIF",
    "notify",
    "at",
    "FileLog",
    "DbLog",
    "SVG",
    "watchdog",
    "FHEMWEB",
    "telnet",
    "Global",
    "eventTypes",
    "readingsGroup",
    "readingsProxy",
    "weblink",
    "autocreate",
    "allowed",
    "logProxy",
    "FLOORPLAN",
    "RSS",
    "HTTPSRV",
    "HMinfo",
    "SecurityCheck",
    "msgConfig",
    "MQTT2_SERVER",
    "MQTT2_CLIENT",
    "MQTT",
    "fhempyServer",
    "BindingsIo",
    "PythonBinding",
    "dummy",
    "CustomReadings",
    "Dashboard",
    "TabletUI",
    "statistics",
    "HourCounter",
    "userReadings",
    "configDB",
}
# fhempy modules which are tools, not devices in a room
TOOL_FHEMPY = {
    "dashboard",
    "doif_editor",
    "habits",
    "timeline",
    "search",
    "home_organizer",
    "autodiscovery",
    "remote_access",
    "push",
    "mcp_server",
    "system_update",
    "github_backup",
    "github_restore",
    "wireguard",
    "matter",
    "matter_bridge",
    "zigbee2mqtt",
    "esphome",
    "esphome_ble_proxy",
    "smlight_ble_proxy",
    "ble_reset",
    "discover_ble",
    "discover_mdns",
    "discover_upnp",
    "fhem_forum",
    "heating_control",
    "heating_advisor",
    "xiaomi_tokens",
    "pr_tester",
}

# share of devices which are also in a real room: the room is a group
OVERLAP_SHARE = 0.6
OVERLAP_MIN = 3

_UMLAUTS = (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"))


def plain(text):
    text = str(text or "").lower()
    for a, b in _UMLAUTS:
        text = text.replace(a, b)
    return text


def name_words(room):
    """words of a room name: 'Kinderzimmer_Anna' -> [kinderzimmer, anna],
    'MQTT2_DEVICE' -> [mqtt2, device, mqtt2device]"""
    text = re.sub(r"([a-zäöü])([A-ZÄÖÜ])", r"\1 \2", str(room or ""))
    words = [plain(w) for w in re.split(r"[\s_\-/,:|+&()]+", text) if w]
    joined = re.sub(r"[^a-z0-9.]", "", plain(room))
    return [w for w in words if w] + ([joined] if joined and len(words) > 1 else [])


def _starts(word, vocabulary, whole_only=()):
    word = word.strip(".").rstrip("0123456789")
    for item in vocabulary:
        if word == item:
            return True
        if item in whole_only:
            continue
        if len(item) >= 4 and word.startswith(item):
            return True
    return False


# short technical words only count as whole words ("lan" is not "Landhaus")
_WHOLE_TECH = {w for w in TECH_WORDS if len(w) <= 4}
# short real words only count as whole words ("bad" in "Badminton" is fine,
# but "hall" must not match "Halloween")
_WHOLE_REAL = {w for w in REAL_WORDS if len(w) <= 4}


def is_tech_word(word):
    return _starts(word, TECH_WORDS, _WHOLE_TECH)


def by_name(room, module_types=()):
    """(kind, reason) from the name of a room, kind None: the name says
    nothing"""
    low = str(room or "").strip().lower()
    if low in SYSTEM_ROOMS:
        return TECHNICAL, "system"
    if low in {t.lower() for t in module_types}:
        return TECHNICAL, "module"
    words = name_words(room)
    if any(_starts(w, REAL_WORDS, _WHOLE_REAL) or FLOOR_RE.match(w) for w in words):
        return REAL, "name"
    if any(_starts(w, TECH_WORDS, _WHOLE_TECH) for w in words):
        return TECHNICAL, "name"
    return None, ""


def is_home_device(info, gateways=()):
    """a device which is somewhere in the home (lamp, sensor, thermostat),
    not logic, gateway or fhempy tool. A dummy counts when it stands for a
    device (the dashboard shows it as lamp, switch, sensor, ...): HOME is set
    by the module then."""
    if info.get("TYPE") == "dummy" and info.get("HOME"):
        return info.get("NAME") not in gateways
    if info.get("TYPE") in LOGIC_TYPES:
        return False
    if info.get("FHEMPYTYPE") in TOOL_FHEMPY:
        return False
    return info.get("NAME") not in gateways


def rooms_of(info):
    result = []
    for room in str(info.get("room") or "").split(","):
        room = room.strip()
        if room and room not in result:
            result.append(room)
    return result


def classify(infos, decisions=None, gateways=()):
    """{room: {kind, reason, sure, devices}} for all rooms of the devices.
    decisions: {room: real|technical} of the user."""
    decisions = decisions or {}
    module_types = {i.get("TYPE", "") for i in infos.values()} - {""}
    members = {}
    for name, info in infos.items():
        for room in rooms_of(info):
            members.setdefault(room, []).append(name)
    result = {}
    for room, names in members.items():
        home = [n for n in names if is_home_device(infos[n], gateways)]
        if decisions.get(room) in (REAL, TECHNICAL):
            kind, reason, sure = decisions[room], "user", True
        else:
            kind, reason = by_name(room, module_types)
            sure = kind is not None
            if kind is None and not home:
                kind, reason, sure = TECHNICAL, "logic", True
        result[room] = {
            "kind": kind,
            "reason": reason,
            "sure": sure,
            "devices": sorted(names, key=str.lower),
            "home": len(home),
        }
    # rooms the name says nothing about: a group when its devices are in
    # real rooms too, otherwise a room of the home (to be confirmed)
    for room, item in result.items():
        if item["kind"] is not None:
            continue
        home = [n for n in item["devices"] if is_home_device(infos[n], gateways)]
        elsewhere = [
            n
            for n in home
            if any(
                r != room and result.get(r, {}).get("kind") == REAL
                for r in rooms_of(infos[n])
            )
        ]
        if len(elsewhere) >= OVERLAP_MIN and len(elsewhere) >= OVERLAP_SHARE * len(
            home
        ):
            item["kind"], item["reason"] = TECHNICAL, "overlap"
        else:
            item["kind"], item["reason"] = REAL, "guess"
    return result


def real_rooms_of(info, classes):
    return [r for r in rooms_of(info) if classes.get(r, {}).get("kind") == REAL]


def technical_rooms_of(info, classes):
    return [r for r in rooms_of(info) if classes.get(r, {}).get("kind") != REAL]


def moved(info, classes, target):
    """attribute room after moving a device to the real room target ("":
    out of all real rooms). Technical rooms stay, the real room comes first."""
    keep = technical_rooms_of(info, classes)
    if target:
        # FHEM's marker for devices without room
        keep = [r for r in keep if r != "Unsorted"]
    rooms = ([target] if target else []) + [r for r in keep if r != target]
    return ",".join(rooms)


def grouped(info, group, member):
    """attribute room with or without the technical group, all others stay"""
    rooms = [r for r in rooms_of(info) if r != group]
    if member:
        # FHEM's marker for devices without room
        rooms = [r for r in rooms if r != "Unsorted"] + [group]
    return ",".join(rooms)


def renamed(info, source, target):
    rooms = []
    for room in rooms_of(info):
        room = target if room == source else room
        if room not in rooms:
            rooms.append(room)
    return ",".join(rooms)


_INVALID_ROOM_RE = re.compile(r'[,;|"\\\n\r\t]')


def clean_room(value):
    """a room name typed by the user -> the name or None"""
    room = str(value or "").strip()
    if not room or len(room) > 40 or _INVALID_ROOM_RE.search(room):
        return None
    return room
