"""Fresh UI: a new look for all FHEMWEB pages.

FHEMWEB loads www/fhempy/fresh_ui.js on every page as extension
(FWEXT), the script loads fresh_ui.css and draws the sidebar, the rooms
as cards, the device pages, the command bar (Ctrl+K), the event monitor and
the settings. Pages of other modules (plots, readingsGroup, DOIF, fhempy
pages) are shown inside the new layout and keep working. Deleting the device
or switching it off for a FHEMWEB instance brings back the classic look,
nothing in FHEM is changed for it.

The settings of each FHEMWEB instance (on/off, light/dark, accent colour,
density), the favourites, the module pages moved to the top and the
problems of devices the user ignores and the order of the start page are kept in the reading .settings and given to the script in its url, so the page is
drawn right away without asking.
Order and hiding of rooms and the start page are the FHEMWEB attributes
sortRooms, hiddenroom and defaultRoom of the instance.
"""

import asyncio
import base64
import difflib
import functools
import json
import os
import re
import time

from .. import fhem, generic, utils
from ..core import catalog
from ..search import engine
from ..search.search import (
    HIDDEN_ROOMS,
    LANGUAGE_MAX_AGE,
    StateCache,
    build_catalog,
    search_fields,
)
from ..version import __version__
from .changes import ALL_NAMES, Changes, config_command, undo_commands

FWEXT_KEY = "/fresh_ui"
SCRIPT = "/fhempy/fresh_ui.js"
THEMES = ("auto", "light", "dark")
ACCENTS = ("blue", "violet", "teal", "green", "orange", "pink")
# any other accent colour as #rrggbb
COLOUR_RE = re.compile(r"#[0-9a-f]{6}")
DENSITIES = ("comfortable", "compact")
# what a browser shows until somebody switches it: "user" only what is used every
# day, "pro" everything
MODES = ("pro", "user")
DEFAULTS = {
    "enabled": True,
    "theme": "auto",
    "accent": "blue",
    "density": "comfortable",
    "mode": "pro",
}
MAX_FAVORITES = 60
NAME_NEEDED = "Please give the name of a device"
INVALID_DATA = "invalid data"
# lists of devices in the settings: favourites, module pages at the top,
# devices whose problem is not reported until it was over once, sensors whose
# temperature is not the one of their room
IGNORE_LISTS = {
    "unreachable": "ignored",
    "open": "ignored_open",
    "battery": "ignored_battery",
    "temperature": "no_temp",
}
# temperatures on top of the start page: "device:reading", "none" hides one,
# without a choice Fresh UI takes the average of the rooms or an outdoor sensor
TILES = ("inside", "outside")
SENSOR_RE = re.compile(r"[A-Za-z0-9._]{1,64}:[A-Za-z0-9_./-]{1,64}")
# groups of the start page in the two columns of a wide screen, a phone shows
# them below each other
START_GROUPS = (("often", "needs", "rooms"), ("favorites", "recent"))
# devices the user mode shows or hides against its own rules
USER_LISTS = {"show": "user_show", "hide": "user_hide"}
# devices the user puts under Functions in the menu or takes off there
MENU_LISTS = {"show": "menu_show", "hide": "menu_hide"}
# order of the groups in the rooms, a reading of its own: too long for the url of
# the script. Number of columns -> number of lists, several columns have one more
# above and one below them for groups over the whole width
ROOM_GROUPS = "room_groups"
ROOM_LANES = {"1": 1, "2": 4, "3": 5}
# order of the devices in the groups of the rooms: {room: {group: [devices]}}
ROOM_DEVICES = "room_devices"
MAX_ROOM_DEVICES = 1000
# readings the pages of the devices show as tiles, chosen by the user:
# {device: [[reading, own name or ""], ...]}, without an entry Fresh UI chooses
PAGE_VALUES = "page_values"
MAX_PAGE_VALUES = 12
MAX_PAGE_DEVICES = 1000
READING_RE = re.compile(r"[A-Za-z0-9._/-]{1,64}")
MAX_ROOMS = 200
MAX_ROOM_GROUPS = 100
MAX_NAME = 200
DEVICE_LISTS = (
    "favorites",
    "pages",
    *IGNORE_LISTS.values(),
    *USER_LISTS.values(),
    *MENU_LISTS.values(),
)
# readings which tell whether a device is reachable
REACH_READINGS = ("state", "Activity", "availability", "reachable")
BATTERY_TEXTS = ("battery", "batteryState")
BATTERY_LEVELS = ("batteryPercent", "battery_level")
PROBLEM_READINGS = (
    *REACH_READINGS,
    "contact",
    "window",
    *BATTERY_TEXTS,
    *BATTERY_LEVELS,
)
BATTERY_LOW = 15
# a level between the two is neither low nor charged again
BATTERY_FINE = 20
# says nothing about it, e.g. after a restart or while a command is on its way
UNSURE_RE = re.compile(
    r"(unknown|unavailable|switchedoff|none|null|\?*|set[_ -].*)", re.IGNORECASE
)
# FHEMWEB instance names are FHEM device names
NAME_RE = re.compile(r"^[A-Za-z0-9._]{1,64}$")
GLOBAL_CHANGES = ("DEFINED", "DELETED", "RENAMED", "MODIFIED", "ATTR", "DELETEATTR")
REBUILD_DELAY = 2
CATALOG_MAX_AGE = 3600
FIRST_WAIT = 2
STATE_RESULTS = 12
LOG_LINES = 300
# history of definitions and attributes: FHEM first has other things to do
# after a start, and commands of one action are looked at together
CHANGES_START = 20
CHANGES_DELAY = 1
CHANGES_CHUNK = 100
CHANGES_CLEANUP = 86400
MAX_RESTORE = 500


def decode(token):
    """data of the page: base64url JSON without padding, FHEM would take a
    "=" as named argument"""
    text = str(token or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]*", text):
        raise ValueError(INVALID_DATA)
    try:
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
        return json.loads(raw.decode("utf-8"))
    except ValueError as exc:  # binascii.Error, UnicodeDecodeError
        raise ValueError(f"{INVALID_DATA}: {exc}") from exc


def encode(data):
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")


def dumps(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def clean_instance(values, old=None):
    """settings of one FHEMWEB instance, only known keys and values"""
    result = dict(DEFAULTS)
    result.update(old or {})
    if not isinstance(values, dict):
        return result
    if "enabled" in values:
        result["enabled"] = bool(values["enabled"])
    for key, allowed in (
        ("theme", THEMES),
        ("accent", ACCENTS),
        ("density", DENSITIES),
        ("mode", MODES),
    ):
        if values.get(key) in allowed:
            result[key] = values[key]
    if COLOUR_RE.fullmatch(str(values.get("accent"))):
        result["accent"] = values["accent"]
    return result


def clean_names(names):
    """device names without doubles"""
    valid = [n for n in names if isinstance(n, str) and NAME_RE.match(n)]
    return list(dict.fromkeys(valid))[:MAX_FAVORITES]


def is_sensor(value):
    return isinstance(value, str) and (
        value == "none" or bool(SENSOR_RE.fullmatch(value))
    )


def clean_groups(columns):
    """columns with every group of the start page once: unknown ones are left
    out, missing ones come to the end of the column they belong to"""
    known = [group for column in START_GROUPS for group in column]
    result, seen = [], set()
    for column in columns:
        names = [n for n in dict.fromkeys(column) if n in known and n not in seen]
        seen.update(names)
        result.append(names)
    for index, column in enumerate(START_GROUPS):
        result[min(index, len(result) - 1)] += [n for n in column if n not in seen]
    return result


def clean_start(data):
    """order of the groups on the start page: "wide" (two columns) and "narrow"
    (phone), only what differs from the order it has without a choice"""
    data = data if isinstance(data, dict) else {}
    result = {}
    wide, narrow = data.get("wide"), data.get("narrow")
    columns = [list(column) for column in START_GROUPS]
    if (
        isinstance(wide, list)
        and len(wide) == len(START_GROUPS)
        and all(isinstance(column, list) for column in wide)
    ):
        cleaned = clean_groups([[str(n) for n in column] for column in wide])
        if cleaned != columns:
            result["wide"] = columns = cleaned
    if isinstance(narrow, list):
        cleaned = clean_groups([[str(n) for n in narrow]])[0]
        if cleaned != [name for column in columns for name in column]:
            result["narrow"] = cleaned
    return result


def clean_room(layouts):
    """order of the groups of one room for each number of columns, each group
    once"""
    result = {}
    for count, lanes in layouts.items() if isinstance(layouts, dict) else ():
        if not isinstance(lanes, list) or ROOM_LANES.get(count) != len(lanes):
            continue
        if not all(isinstance(lane, list) for lane in lanes):
            continue
        seen, cleaned = set(), []
        for lane in lanes:
            names = [n for n in dict.fromkeys(map(str, lane)) if n not in seen]
            names = [n for n in names if n and len(n) <= MAX_NAME]
            seen.update(names)
            cleaned.append(names[:MAX_ROOM_GROUPS])
        if seen:
            result[count] = cleaned
    return result


def clean_room_devices(groups):
    """order of the devices in the groups of one room, each device once"""
    result = {}
    for group, names in groups.items() if isinstance(groups, dict) else ():
        if not isinstance(names, list) or not 0 < len(group) <= MAX_NAME:
            continue
        names = [n for n in dict.fromkeys(map(str, names)) if NAME_RE.match(n)]
        if names and len(result) < MAX_ROOM_GROUPS:
            result[group] = names[:MAX_ROOM_DEVICES]
    return result


def clean_values(values):
    """readings of one page with their own names, each reading once"""
    result = {}
    for value in values if isinstance(values, list) else ():
        if not isinstance(value, list) or len(value) != 2:
            continue
        reading, name = str(value[0]), str(value[1] or "").strip()
        if READING_RE.fullmatch(reading):
            result.setdefault(reading, name[:MAX_NAME])
    return [list(value) for value in result.items()][:MAX_PAGE_VALUES]


def clean_page_values(data):
    return {
        device: clean_values(values)
        for device, values in (data.items() if isinstance(data, dict) else ())
        if NAME_RE.match(device) and isinstance(values, list)
    }


def clean_rooms(data, clean=clean_room):
    rooms = {
        str(room): clean(value)
        for room, value in (data.items() if isinstance(data, dict) else ())
    }
    return {room: value for room, value in rooms.items() if value}


def clean_settings(data):
    """whole settings as stored in the reading .settings"""
    if not isinstance(data, dict):
        data = {}
    instances = {}
    for name, values in (data.get("instances") or {}).items():
        if isinstance(name, str) and NAME_RE.match(name):
            instances[name] = clean_instance(values)
    result = {"instances": instances}
    for key in DEVICE_LISTS:
        names = data.get(key)
        result[key] = clean_names(names if isinstance(names, list) else [])
    tiles = data.get("tiles")
    tiles = tiles if isinstance(tiles, dict) else {}
    result["tiles"] = {k: tiles[k] for k in TILES if is_sensor(tiles.get(k))}
    result["groups"] = clean_start(data.get("groups"))
    return result


def reach(readings):
    """ "dead", "alive" or "" (unknown); the same rules as reachOf() in
    fresh_ui.js"""
    values = {k: str(readings.get(k) or "").strip() for k in REACH_READINGS}
    if (
        values["state"].lower() in ("dead", "unreachable")
        or values["Activity"].lower().startswith("dead")
        or values["availability"].lower().startswith("offline")
        or values["reachable"].lower() in ("0", "false", "no")
    ):
        return "dead"
    told = [values[k] for k in REACH_READINGS[1:] if values[k]] or [values["state"]]
    return "" if any(UNSURE_RE.fullmatch(v) for v in told) else "alive"


def opening(readings):
    """ "bad" (open), "ok" (closed) or "" (unknown); the same rules as openingOf()
    in fresh_ui.js: contact true is closed, window true is open"""
    values = {k: str(readings.get(k) or "").strip().lower() for k in PROBLEM_READINGS}
    value = values["contact"] or values["window"] or values["state"]
    if not value or UNSURE_RE.fullmatch(value) or reach(readings) == "dead":
        return ""
    if value in ("true", "false") and (values["contact"] or not values["window"]):
        return "bad" if value == "false" else "ok"
    is_open = re.match(r"open|tilted|offen|gekippt|on|true|1", value)
    return "bad" if is_open else "ok"


def battery_reading(key, value):
    """ "bad", "ok", "" (in between) or None (says nothing) of one reading"""
    level = re.match(r"\d+(\.\d+)?", value)
    if level:
        if key not in BATTERY_LEVELS and not value.endswith("%"):
            return None
        number = float(level.group())
        if number <= BATTERY_LOW:
            return "bad"
        return "ok" if number > BATTERY_FINE else ""
    if not value or UNSURE_RE.fullmatch(value):
        return None
    return (
        "bad" if re.match(r"low|critical|empty|leer|schwach|replace", value) else "ok"
    )


def battery(readings):
    """ "bad" (low), "ok" or "" (unknown or in between); the same rules as
    batteryOf() in fresh_ui.js"""
    found = [
        battery_reading(key, str(readings.get(key) or "").strip().lower())
        for key in (*BATTERY_TEXTS, *BATTERY_LEVELS)
    ]
    if "bad" in found:
        return "bad"
    return "ok" if "ok" in found and "" not in found else ""


def problem(what, readings):
    """ "bad", "ok" or "" (unknown)"""
    if what == "unreachable":
        return {"dead": "bad", "alive": "ok"}.get(reach(readings), "")
    return {"open": opening, "battery": battery}[what](readings)


def script_url(name, lang, settings):
    return f"{SCRIPT}?dev={name}&lang={lang}&v={__version__}&cfg={encode(settings)}"


def log_command(lines):
    """Perl code: the last lines of the FHEM log file as JSON"""
    lines = max(1, min(int(lines), 2000))
    return (
        "my $f = main::ResolveDateWildcards(main::AttrVal('global', 'logfile', ''),"
        " localtime()); my @l;"
        " if ($f ne '' && $f ne '-' && open(my $fh, '<', $f)) {"
        " my $s = -s $f; my $from = $s > 131072 ? $s - 131072 : 0;"
        " seek($fh, $from, 0); my @a = <$fh>; close($fh);"
        " shift @a if ($from > 0);"
        f" @l = @a > {lines} ? @a[@a - {lines} .. $#a] : @a; chomp(@l) }}"
        " to_json({ file => $f, lines => \\@l })"
    )


# Perl code: what "save" would write to the config file (devices of the main
# file, without the comments: fhem.pl keeps them in a lexical) next to the file
# as it is now, plus the "save ?" list. configDB has no file to compare.
SAVE_PREVIEW_COMMAND = (
    "my $f = main::AttrVal('global', 'configfile', '');"
    " my %r = (file => $f, configdb => (main::configDBUsed() ? 1 : 0),"
    " changes => [@main::structChangeHist]);"
    " if (!$r{configdb}) {"
    " my %nr; foreach my $d (keys %main::defs) { $nr{$main::defs{$d}{NR}} = $d }"
    " my $uuid = (main::AttrVal('global', 'disableFeatures', '') !~ m/\\bsaveuuid\\b/i);"
    " my @cur; foreach my $i (sort { $a <=> $b } keys %nr) { my $d = $nr{$i};"
    " my $h = $main::defs{$d};"
    " next if ($h->{TEMPORARY} || $h->{VOLATILE} || $h->{CFGFN});"
    " push @cur, main::GetDefAndAttr($d, $uuid) }"
    " my @old; if ($f ne '' && open(my $fh, '<', $f)) {"
    " binmode($fh, ':encoding(UTF-8)') if ($main::unicodeEncoding);"
    " @old = <$fh>; close($fh); chomp(@old) }"
    " $r{current} = \\@cur; $r{saved} = \\@old }"
    " to_json(\\%r)"
)
SAVE_DIFF_LINES = 400
SAVE_SKIP = re.compile(r"^\s*(#|$|include\s|setuuid\s)")


def config_lines(lines):
    """lines to compare: multi line definitions split, comments, empty lines,
    includes (they stay as they are when saving) and the uuids left out"""
    result = []
    for line in lines or []:
        for part in str(line).split("\n"):
            part = part.rstrip("\r")
            if not SAVE_SKIP.match(part):
                result.append(part)
    return result


def save_preview(data):
    """unified diff between the config file and what "save" would write"""
    if not isinstance(data, dict):
        return {"error": "no answer from FHEM"}
    result = {
        "file": str(data.get("file") or ""),
        "configdb": bool(data.get("configdb")),
        "changes": [str(c) for c in data.get("changes") or []],
        "diff": [],
        "more": 0,
    }
    if result["configdb"]:
        return result
    diff = list(
        difflib.unified_diff(
            config_lines(data.get("saved")),
            config_lines(data.get("current")),
            lineterm="",
            n=1,
        )
    )[2:]
    result["diff"] = diff[:SAVE_DIFF_LINES]
    result["more"] = max(0, len(diff) - SAVE_DIFF_LINES)
    return result


MODULES_COMMAND = "join(',', sort { lc($a) cmp lc($b) } keys %modules)"


class fresh_ui(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._settings = clean_settings({})
        self._values = {}
        self._rooms = {}
        self._room_devices = {}
        self._catalog = None
        self._catalog_time = 0
        self._states = StateCache()
        self._build_task = None
        self._rebuild_task = None
        self._stopping = False
        self._watched = set()
        self._changes = None
        self._changed = set()
        self._changes_task = None
        self._changes_lock = asyncio.Lock()

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_set_config(
            {
                "enable": {
                    "args": ["instance"],
                    "help": "Modern look for this FHEMWEB instance (e.g. WEB).",
                },
                "disable": {
                    "args": ["instance"],
                    "help": "Classic look for this FHEMWEB instance.",
                },
                "favorite": {
                    "args": ["device"],
                    "help": "Adds the device to the favourites or removes it.",
                },
                "favorites": {
                    "args": ["devices"],
                    "help": "Order of the favourites: their devices, separated by "
                    "commas. Favourites that are not named come after them.",
                },
                "groups": {
                    "args": ["order"],
                    "help": "Order of the groups on the start page, separated by "
                    "commas: often, needs, rooms, favorites, recent. With a / "
                    "between the two columns of a wide screen, without it for "
                    "the phone. default: as it was.",
                },
                "roomgroups": {
                    "args": ["data"],
                    "help": "Order of the groups of a room as base64url JSON (used "
                    "by the room page), default: all rooms as they were.",
                },
                "roomdevices": {
                    "args": ["data"],
                    "help": "Order of the devices in the groups of a room as "
                    "base64url JSON (used by the room page), default: all rooms as "
                    "they were.",
                },
                "pagevalues": {
                    "args": ["data"],
                    "help": "Readings on the page of a device as base64url JSON "
                    "(used by this page), default: chosen by itself on all pages.",
                },
                "page": {
                    "args": ["device"],
                    "help": "Moves the page of a module (timeline, automations, "
                    "heating control, radio) or another device under Functions "
                    "to the top or back to Functions.",
                },
                "function": {
                    "args": ["device", "what"],
                    "params": {
                        "what": {"default": "auto", "optional": True},
                    },
                    "help": "Shows a device under Functions in the menu or not: "
                    "show, hide or auto (default: modules with a page of their "
                    "own are shown).",
                },
                "usermode": {
                    "args": ["device", "what"],
                    "params": {
                        "what": {"default": "auto", "optional": True},
                    },
                    "help": "Shows or hides a device in the user mode: show, hide "
                    "or auto (default: DOIF, notify, logs and gateways are "
                    "hidden, except favourites and automations with something to "
                    "press, e.g. webCmd).",
                },
                "ignore": {
                    "args": ["device", "what"],
                    "params": {"what": {"default": "unreachable", "optional": True}},
                    "help": "Does not report a problem of the device any more "
                    "until it was over once: unreachable (default), open or "
                    "battery. temperature: not used for the temperature of "
                    "the room.",
                },
                "unignore": {
                    "args": ["device", "what"],
                    "params": {"what": {"default": "unreachable", "optional": True}},
                    "help": "Reports the problem again or uses the temperature "
                    "again, see ignore.",
                },
                "temperature": {
                    "args": ["tile", "sensor"],
                    "params": {
                        "sensor": {"default": "", "optional": True},
                    },
                    "help": "Sensor for the temperature on top of the start "
                    "page: device or device:reading, none hides it, without "
                    "sensor it is chosen automatically.",
                },
                "restore": {
                    "args": ["ids"],
                    "help": "Takes changes of definitions and attributes back: "
                    "their numbers from get changes, separated by commas.",
                },
                "settings": {
                    "args": ["data"],
                    "help": "Settings of an instance as base64url JSON (used by "
                    "the settings page).",
                },
            }
        )
        await self.set_get_config(
            {
                "query": {
                    "args": ["data"],
                    "help": "Results of the command bar as JSON.",
                },
                "log": {
                    "args": ["data"],
                    "help": "Last lines of the FHEM log as JSON.",
                },
                "modules": {"help": "FHEM modules for define."},
                "savepreview": {
                    "help": "Unsaved changes as JSON: difference between the "
                    "config file and what save would write."
                },
                "settings": {"help": "Settings as JSON."},
                "changes": {
                    "args": ["data"],
                    "params": {"data": {"optional": True, "default": ""}},
                    "help": "Changed definitions and attributes with their old "
                    "and new value as JSON.",
                },
            }
        )
        await self.set_attr_config(
            {
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language, default from attr global language.",
                },
                "changes_days": {
                    "default": 365,
                    "format": "int",
                    "help": "Days changed definitions and attributes are kept to "
                    "look them up and take them back, 0: not recorded.",
                },
            }
        )
        await self.set_icon("rc_SETUP")
        self._settings = await self.load_settings()
        self._rooms = await self.load_rooms()
        self._room_devices = clean_rooms(
            await self._load_json(ROOM_DEVICES), clean_room_devices
        )
        self._values = clean_page_values(await self._load_json(PAGE_VALUES))
        fhem.register_event_listener("global", self.handle_global)
        await self.watch_ignored()
        # over while fhempy was not running
        await self.check_ignored(self.ignored_devices())
        await self.publish()
        await fhem.readingsSingleUpdate(self.hash, "state", "active", 1)
        self.create_async_task(self.record_changes())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        fhem.unregister_event_listener("global", self.handle_global)
        for name in self._watched:
            fhem.unregister_event_listener(name, self.handle_ignored)
        self._watched = set()
        if self._changes is not None:
            await utils.run_blocking(functools.partial(self._changes.close))
        await self.unpublish()
        await super().Undefine(hash)

    async def set_attr_language(self, hash):
        if not self._stopping and hasattr(self, "hash"):
            await self.publish()

    # --- settings ---------------------------------------------------------

    async def load_settings(self):
        raw = await fhem.ReadingsVal(self.hash["NAME"], ".settings", "")
        try:
            return clean_settings(json.loads(raw)) if raw else clean_settings({})
        except (TypeError, ValueError):
            return clean_settings({})

    async def load_rooms(self):
        return clean_rooms(await self._load_json(ROOM_GROUPS))

    async def _load_json(self, reading):
        raw = await fhem.ReadingsVal(self.hash["NAME"], reading, "")
        try:
            return json.loads(raw) if raw else {}
        except (TypeError, ValueError):
            return {}

    async def save_settings(self):
        await fhem.readingsSingleUpdate(
            self.hash, ".settings", dumps(self._settings), 0
        )
        await self.publish()

    async def language(self):
        lang = str(getattr(self, "_attr_language", "") or "")
        if not lang:
            # asked once a minute, not with every key of the search
            known, when = getattr(self, "_global_language", ("", 0))
            if known and time.time() - when < LANGUAGE_MAX_AGE:
                lang = known
            else:
                lang = str(
                    await fhem.sendCommandHash(
                        self.hash, "AttrVal('global', 'language', 'EN')"
                    )
                )
                self._global_language = (lang, time.time())
        return "DE" if lang.upper() == "DE" else "EN"

    async def publish(self):
        """FHEMWEB loads the script on every page as extension, the url
        carries the settings"""
        url = script_url(self.hash["NAME"], await self.language(), self._settings)
        key = fhem.perlString(FWEXT_KEY)
        cmd = f"$data{{FWEXT}}{{{key}}}{{SCRIPT}} = {fhem.perlString(url)}; 'ok'"
        await fhem.sendCommandHash(self.hash, cmd)

    async def unpublish(self):
        key = fhem.perlString(FWEXT_KEY)
        await fhem.sendCommandHash(self.hash, f"delete $data{{FWEXT}}{{{key}}}; 'ok'")

    def instance(self, name):
        return self._settings["instances"].get(name) or dict(DEFAULTS)

    async def set_enable(self, hash, params):
        return await self.switch(params.get("instance", ""), True)

    async def set_disable(self, hash, params):
        return await self.switch(params.get("instance", ""), False)

    async def switch(self, name, enabled):
        if not NAME_RE.match(str(name)):
            return "Please give the name of a FHEMWEB instance, e.g. WEB"
        self._settings["instances"][name] = clean_instance(
            {"enabled": enabled}, self.instance(name)
        )
        await self.save_settings()
        return ""

    async def set_favorite(self, hash, params):
        return await self.toggle("favorites", params)

    async def set_favorites(self, hash, params):
        """sorts the favourites, it neither adds nor removes one: the page of
        another browser may not know the latest"""
        names = self._settings["favorites"]
        wanted = clean_names(str(params.get("devices", "")).split(","))
        first = [name for name in wanted if name in names]
        if not first:
            return "Please give favourites, separated by commas"
        self._settings["favorites"] = first + [n for n in names if n not in first]
        await self.save_settings()
        return ""

    async def set_groups(self, hash, params):
        """order of the groups on the start page"""
        order = str(params.get("order", "")).strip()
        columns = [column.split(",") for column in order.split("/")]
        known = {group for column in START_GROUPS for group in column}
        if order == "default":
            groups = {}
        elif len(columns) > len(START_GROUPS) or not known.intersection(
            name for column in columns for name in column
        ):
            return "Please give groups, separated by commas, and one / at most"
        elif len(columns) > 1:
            groups = {**self._settings["groups"], "wide": columns}
        else:
            groups = {**self._settings["groups"], "narrow": columns[0]}
        self._settings["groups"] = clean_start(groups)
        await self.save_settings()
        return ""

    async def set_roomgroups(self, hash, params):
        """order of the groups of a room, without groups as it was"""
        return await self._set_room(
            params, self._rooms, ROOM_GROUPS, "groups", clean_room
        )

    async def set_roomdevices(self, hash, params):
        """order of the devices in the groups of a room, without any as it was"""
        return await self._set_room(
            params, self._room_devices, ROOM_DEVICES, "devices", clean_room_devices
        )

    async def _set_room(self, params, rooms, reading, field, clean):
        text = str(params.get("data", ""))
        if text == "default":
            rooms.clear()
        else:
            try:
                data = decode(text)
            except ValueError as exc:
                return str(exc)
            room = data.get("room") if isinstance(data, dict) else None
            if not isinstance(room, str) or not 0 < len(room) <= MAX_NAME:
                return INVALID_DATA
            value = clean(data.get(field))
            if not value:
                rooms.pop(room, None)
            elif room in rooms or len(rooms) < MAX_ROOMS:
                rooms[room] = value
            else:
                return f"Not more than {MAX_ROOMS} rooms can be arranged"
        await self._save_json(reading, rooms)
        return ""

    async def _save_json(self, reading, data):
        # only ASCII, other pages get it with the event
        value = json.dumps(data, separators=(",", ":"))
        await fhem.readingsSingleUpdate(self.hash, reading, value, 1)

    async def _move_in_rooms(self, name, new_name=None):
        """the device was renamed, without a new name deleted"""
        if not any(
            name in names
            for groups in self._room_devices.values()
            for names in groups.values()
        ):
            return
        moved = {
            room: {
                group: [
                    new_name if n == name else n for n in names if n != name or new_name
                ]
                for group, names in groups.items()
            }
            for room, groups in self._room_devices.items()
        }
        self._room_devices = clean_rooms(moved, clean_room_devices)
        await self._save_json(ROOM_DEVICES, self._room_devices)

    async def set_pagevalues(self, hash, params):
        """readings on the page of a device, without values chosen by itself"""
        text = str(params.get("data", ""))
        if text == "default":
            self._values = {}
            return await self._save_values()
        try:
            data = decode(text)
        except ValueError as exc:
            return str(exc)
        name = data.get("device") if isinstance(data, dict) else None
        if not isinstance(name, str) or not NAME_RE.match(name):
            return NAME_NEEDED
        values = data.get("values")
        if values is None:
            self._values.pop(name, None)
        elif not isinstance(values, list):
            return INVALID_DATA
        elif name in self._values or len(self._values) < MAX_PAGE_DEVICES:
            self._values[name] = clean_values(values)
        else:
            return f"Not more than {MAX_PAGE_DEVICES} devices"
        return await self._save_values()

    async def _move_values(self, name, new_name=None):
        """the device was renamed, without a new name deleted"""
        values = self._values.pop(name, None)
        if values is None:
            return
        if new_name:
            self._values[new_name] = values
        await self._save_values()

    async def _save_values(self):
        await self._save_json(PAGE_VALUES, self._values)
        return ""

    async def set_page(self, hash, params):
        return await self.toggle("pages", params)

    async def set_usermode(self, hash, params):
        """an exception from the rules of the user mode"""
        return await self.choose(USER_LISTS, params)

    async def set_function(self, hash, params):
        """an exception from what stands under Functions by itself"""
        return await self.choose(MENU_LISTS, params)

    async def choose(self, lists, params):
        """puts a device on one of two lists (show, hide) or on none (auto)"""
        name = str(params.get("device", ""))
        what = str(params.get("what") or "auto")
        if not NAME_RE.match(name):
            return NAME_NEEDED
        if what != "auto" and what not in lists:
            return f"Please choose one of {', '.join(lists)}, auto"
        if what != "auto":
            names = self._settings[lists[what]]
            if name not in names and len(names) >= MAX_FAVORITES:
                return f"Not more than {MAX_FAVORITES} devices"
        for key, listed in lists.items():
            names = [n for n in self._settings[listed] if n != name]
            self._settings[listed] = names + ([name] if key == what else [])
        await self.save_settings()
        return ""

    async def toggle(self, key, params):
        """puts a device on a list of the settings or takes it off"""
        name = str(params.get("device", ""))
        if not NAME_RE.match(name):
            return NAME_NEEDED
        names = self._settings[key]
        if name in names:
            names.remove(name)
        elif len(names) < MAX_FAVORITES:
            names.append(name)
        await self.save_settings()
        return ""

    async def set_temperature(self, hash, params):
        """the sensor of a temperature on the start page"""
        tile = str(params.get("tile", ""))
        sensor = str(params.get("sensor") or "")
        if tile not in TILES:
            return f"Please choose one of {', '.join(TILES)}"
        if sensor and sensor != "none" and ":" not in sensor:
            sensor += ":temperature"
        if sensor and not is_sensor(sensor):
            return "Please give the sensor as device:reading"
        if sensor:
            self._settings["tiles"][tile] = sensor
        else:
            self._settings["tiles"].pop(tile, None)
        await self.save_settings()
        return ""

    # --- ignored problems --------------------------------------------------

    def ignored_devices(self):
        """devices with an ignored problem, not those without room temperature"""
        lists = [self._settings[key] for key in list(IGNORE_LISTS.values())[:3]]
        return sorted({name for names in lists for name in names})

    async def set_ignore(self, hash, params):
        name = str(params.get("device", ""))
        what = str(params.get("what") or "unreachable")
        if not NAME_RE.match(name):
            return NAME_NEEDED
        if what not in IGNORE_LISTS:
            return f"Please choose one of {', '.join(IGNORE_LISTS)}"
        names = self._settings[IGNORE_LISTS[what]]
        if name in names:
            return ""
        if what != "temperature":
            readings = (await self.problem_readings([name])).get(name, {})
            if problem(what, readings) != "bad":
                now = "battery is not low" if what == "battery" else f"is not {what}"
                return f"{name}: {now}"
        if len(names) >= MAX_FAVORITES:
            return f"Not more than {MAX_FAVORITES} devices can be ignored"
        names.append(name)
        await self.watch_ignored()
        await self.save_settings()
        return ""

    async def set_unignore(self, hash, params):
        what = str(params.get("what") or "unreachable")
        if what not in IGNORE_LISTS:
            return f"Please choose one of {', '.join(IGNORE_LISTS)}"
        await self.report_again({what: [str(params.get("device", ""))]})
        return ""

    async def report_again(self, over):
        """takes devices off the lists, the next problem counts"""
        changed = False
        for what, names in over.items():
            key = IGNORE_LISTS[what]
            left = [n for n in self._settings[key] if n not in names]
            changed = changed or len(left) != len(self._settings[key])
            self._settings[key] = left
        if changed:
            await self.watch_ignored()
            await self.save_settings()

    async def problem_readings(self, names):
        items = ",".join(fhem.perlString(n) for n in names)
        readings = ",".join(fhem.perlString(r) for r in PROBLEM_READINGS)
        cmd = (
            "my %r; foreach my $d (" + items + ") { next if (!$defs{$d});"
            " foreach my $k (" + readings + ") {"
            " $r{$d}{$k} = ReadingsVal($d, $k, '') } } to_json(\\%r)"
        )
        try:
            answer = json.loads(await fhem.sendCommandHash(self.hash, cmd))
        except (TypeError, ValueError):
            return {}
        return answer if isinstance(answer, dict) else {}

    async def watch_ignored(self):
        """FHEM sends the events of the devices with an ignored problem"""
        wanted = set(self.ignored_devices())
        for name in self._watched - wanted:
            fhem.unregister_event_listener(name, self.handle_ignored)
        for name in wanted - self._watched:
            fhem.register_event_listener(name, self.handle_ignored)
        self._watched = wanted
        await fhem.setEventDevices(self.hash, ["global", *sorted(wanted)])

    def handle_ignored(self, device, reading, value):
        if reading in PROBLEM_READINGS and not self._stopping:
            self.create_async_task(self.check_ignored([device], {reading: value}))

    async def check_ignored(self, names, event=None):
        """event: newer than what FHEM answers if the problem is back again"""
        if not names:
            return
        readings = await self.problem_readings(names)
        over = {
            what: [
                name
                for name, values in readings.items()
                if name in self._settings[key]
                and problem(what, {**values, **(event or {})}) == "ok"
            ]
            for what, key in IGNORE_LISTS.items()
            if what != "temperature"
        }
        await self.report_again(over)

    async def set_settings(self, hash, params):
        try:
            data = decode(params.get("data", ""))
        except ValueError as exc:
            return str(exc)
        if not isinstance(data, dict):
            return INVALID_DATA
        name = str(data.get("instance", ""))
        if not NAME_RE.match(name):
            return "invalid instance"
        self._settings["instances"][name] = clean_instance(data, self.instance(name))
        if isinstance(data.get("favorites"), list):
            self._settings = clean_settings(
                dict(self._settings, favorites=data["favorites"])
            )
        await self.save_settings()
        return ""

    def get_settings(self, hash, params):
        return dumps(self._settings)

    # --- command bar: same results as the search module -------------------

    async def handle_global(self, device, reading, value):
        action, first, second = (str(value).split(" ") + ["", ""])[:3]
        if action in GLOBAL_CHANGES:
            self.schedule_rebuild()
            if action == "RENAMED" and first and second:
                await self.renamed(first, second)
                await self._move_values(first, second)
                await self._move_in_rooms(first, second)
                if self._changes is not None:
                    await utils.run_blocking(
                        functools.partial(self._changes.rename, first, second)
                    )
            elif action == "DELETED" and first:
                await self.deleted(first)
                await self._move_values(first)
                await self._move_in_rooms(first)
            self.config_changed({second if action == "RENAMED" else first})
        elif action == "REREADCFG":
            self.config_changed({""})
        if (action, first, second) in (
            ("ATTR", "global", "language"),
            ("DELETEATTR", "global", "language"),
        ):
            await self.publish()

    async def renamed(self, old, new):
        changed = False
        for key in DEVICE_LISTS:
            names = self._settings[key]
            if old in names:
                names[names.index(old)] = new
                changed = True
        if changed:
            await self.watch_ignored()
            await self.save_settings()

    async def deleted(self, name):
        lists = [self._settings[key] for key in DEVICE_LISTS]
        lists = [names for names in lists if name in names]
        for names in lists:
            names.remove(name)
        if lists:
            await self.watch_ignored()
            await self.save_settings()

    def schedule_rebuild(self):
        if self._catalog is None:
            return
        if self._rebuild_task is not None and not self._rebuild_task.done():
            return

        async def later():
            await asyncio.sleep(REBUILD_DELAY)
            await self.refresh()

        self._rebuild_task = self.create_async_task(later())

    def refresh(self):
        if self._build_task is None or self._build_task.done():
            self._build_task = self.create_async_task(self.build())
        return self._build_task

    async def build(self):
        devices = await catalog.devices(self.hash, CATALOG_MAX_AGE)
        if not devices:
            return
        fields = {name: search_fields(info) for name, info in devices.items()}
        self._catalog = await utils.run_blocking(
            functools.partial(build_catalog, fields)
        )
        self._catalog_time = time.time()

    async def current_catalog(self):
        if self._catalog is None:
            try:
                await asyncio.wait_for(asyncio.shield(self.refresh()), FIRST_WAIT)
            except Exception:
                self.logger.debug("Device list not ready yet", exc_info=True)
        elif time.time() - self._catalog_time > CATALOG_MAX_AGE:
            self.refresh()
        return self._catalog

    async def get_query(self, hash, params):
        try:
            data = decode(params.get("data", ""))
        except ValueError as exc:
            return dumps({"error": str(exc)})
        text = str(data.get("q", "") if isinstance(data, dict) else "")
        lang = await self.language()
        if len(text) > engine.MAX_QUERY:
            return dumps({"results": engine.long_command(text, lang)})
        cat = await self.current_catalog()
        if cat is None:
            return dumps({"pending": True, "results": []})
        results = engine.search(cat, text, lang, HIDDEN_ROOMS)
        names = []
        for result in results:
            if result.get("device") and result["device"] not in names:
                names.append(result["device"])
        if isinstance(data, dict) and data.get("st") == 0:
            # the page knows the states of all devices itself
            return dumps({"results": results})
        states = await self._states.get(self.hash, names[:STATE_RESULTS])
        for result in results:
            state = states.get(result.get("device"), "???")
            if state != "???" and result["kind"] in ("device", "action"):
                result["state"] = state
        return dumps({"results": results})

    # --- event monitor and define dialog ----------------------------------

    async def get_log(self, hash, params):
        try:
            data = decode(params.get("data", ""))
            lines = int(data.get("lines", LOG_LINES)) if isinstance(data, dict) else 0
        except (ValueError, TypeError):
            lines = LOG_LINES
        answer = await fhem.sendCommandHash(self.hash, log_command(lines or LOG_LINES))
        try:
            json.loads(answer)
        except (TypeError, ValueError):
            return dumps({"file": "", "lines": [], "error": str(answer)[:200]})
        return answer

    async def get_modules(self, hash, params):
        answer = str(await fhem.sendCommandHash(self.hash, MODULES_COMMAND) or "")
        return dumps([m for m in answer.split(",") if NAME_RE.match(m)])

    async def get_savepreview(self, hash, params):
        answer = await fhem.sendCommandHash(self.hash, SAVE_PREVIEW_COMMAND)
        try:
            data = json.loads(answer)
        except (TypeError, ValueError):
            return dumps({"error": str(answer)[:200]})
        return dumps(await utils.run_blocking(functools.partial(save_preview, data)))

    # --- history of definitions and attributes ----------------------------

    async def record_changes(self):
        """keeps the copy of the configuration, see changes.py"""
        await asyncio.sleep(CHANGES_START)
        if self._attr_changes_days <= 0:
            return
        path = os.path.join(
            os.getcwd(), ".fhempy", "fresh_ui", f"{self.hash['NAME']}.db"
        )
        changes = Changes(path)
        try:
            await utils.run_blocking(functools.partial(changes.open))
        except Exception as exc:
            self.logger.error(
                f"Changes of definitions and attributes are not recorded: "
                f"{utils.describe_exception(exc)}"
            )
            return
        while not await fhem.init_done(self.hash):
            await asyncio.sleep(CHANGES_START)
        if self._stopping:
            await utils.run_blocking(functools.partial(changes.close))
            return
        self._changes = changes
        # changed while fhempy or FHEM was not running, e.g. in the config file
        await self.compare_config(None, "start")
        while True:
            days = self._attr_changes_days
            await utils.run_blocking(functools.partial(changes.cleanup, days))
            await asyncio.sleep(CHANGES_CLEANUP)

    def config_changed(self, names):
        """names of devices, "": any"""
        if self._changes is None or self._attr_changes_days <= 0:
            return
        self._changed |= names
        if self._changes_task is not None and not self._changes_task.done():
            return

        async def later():
            while self._changed:
                await asyncio.sleep(CHANGES_DELAY)
                names, self._changed = self._changed, set()
                await self.compare_config(None if "" in names else sorted(names))

        self._changes_task = self.create_async_task(later())

    async def compare_config(self, names, how="live"):
        async with self._changes_lock:
            if not self._changes.ready:
                names = None
            try:
                found = await self.read_config(names)
            except (TypeError, ValueError):
                # no answer: the next event or start finds the change
                self.logger.debug("No configuration from FHEM", exc_info=True)
                return
            await utils.run_blocking(
                functools.partial(self._changes.compare, found, names, how)
            )

    async def read_config(self, names):
        if names is None:
            names = json.loads(await fhem.sendCommandHash(self.hash, ALL_NAMES))
        found = {}
        for pos in range(0, len(names), CHANGES_CHUNK):
            part = names[pos : pos + CHANGES_CHUNK]
            answer = await fhem.sendCommandHash(self.hash, config_command(part))
            found.update(json.loads(answer))
        return found

    async def get_changes(self, hash, params):
        if self._changes is None:
            return dumps({"rows": [], "more": False, "off": True})
        try:
            data = decode(params["data"]) if params.get("data") else {}
            before = int(data.get("before") or 0)
        except (AttributeError, TypeError, ValueError):
            return dumps({"error": INVALID_DATA})
        page = await utils.run_blocking(
            functools.partial(
                self._changes.page,
                str(data.get("d") or ""),
                str(data.get("q") or "")[:200],
                before,
            )
        )
        return dumps(page)

    async def set_restore(self, hash, params):
        """takes changes back: the old value of each of them"""
        ids = str(params.get("ids", "")).split(",")
        if self._changes is None or not all(i.isdecimal() for i in ids):
            return "Unknown change"
        rows = await utils.run_blocking(
            functools.partial(self._changes.rows, [int(i) for i in ids[:MAX_RESTORE]])
        )
        errors = []
        for row in rows:
            errors += await self.take_back(row)
        # not after the event: the page asks for the new list right away
        await self.compare_config(sorted({row[2] for row in rows}))
        if not rows:
            return "Unknown change"
        return "\n".join(errors[:5])

    async def take_back(self, row):
        """errors, empty if it worked"""
        for command, argument in undo_commands(row):
            error = await fhem.run_command(
                self.hash, f"{command}(undef, {fhem.perlString(argument)})"
            )
            if error:
                # the attributes of a device need the device
                return [f"{row[2]}: {error}"]
        return []
