"""Search: one search box for everything in FHEM (Ctrl+K on every page).

FHEMWEB loads www/fhempy/search.js on every page as extension (FWEXT). The
script asks this device with `get <name> query <data>` for the results of
what was typed. The list of all devices (names, rooms, set commands,
readings, attributes) is kept here and built again in the background after
FHEM reports a change (global DEFINED, DELETED, RENAMED, ATTR, ...), so a
query never waits for getAllSets of all devices.
"""

import asyncio
import base64
import binascii
import functools
import json
import re
import time

from .. import fhem, generic, utils
from ..core import catalog
from . import engine

FWEXT_KEY = "/fhempy_search"
# the list is built again this long after the last change reported by FHEM
REBUILD_DELAY = 2
# readings come and go without global event, at most this old
MAX_AGE = 600
# a query waits at most this long for the first list
FIRST_WAIT = 2
# a device a command names but the list misses is read at most this long
LOOKUP_WAIT = 2
# and at most once in this many seconds
LOOKUP_AGAIN = 30
# current state is shown for this many results
STATE_RESULTS = 12
# states of results are asked again after this many seconds (typing a word
# asks for the same devices with every key)
STATE_MAX_AGE = 2
# attr global language is asked again after this many seconds
LANGUAGE_MAX_AGE = 60
GLOBAL_CHANGES = ("DEFINED", "DELETED", "RENAMED", "MODIFIED", "ATTR", "DELETEATTR")
# FHEMWEB rooms which aren't rooms of the home
HIDDEN_ROOMS = {"hidden", "unsorted", "everything", ""}
SKIP_TYPES = ("FHEMWEB", "telnet", "eventTypes")


def decode(token):
    """query of the page: base64url JSON without padding, FHEM would take a
    "=" as named argument"""
    text = str(token or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]*", text):
        raise ValueError("invalid data")
    try:
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
        return json.loads(raw.decode("utf-8"))
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"invalid data: {exc}") from exc


def dumps(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def parse_sets(text):
    """getAllSets text -> [{cmd, options}]"""
    result = []
    for word in str(text or "").split():
        cmd, _, options = word.partition(":")
        if cmd and cmd != "?":
            result.append({"cmd": cmd, "options": options})
    return result


def with_widgets(sets, overrides):
    """attr widgetOverride: FHEMWEB shows these widgets instead"""
    widgets = {}
    for word in str(overrides or "").split():
        cmd, _, widget = word.partition(":")
        if cmd and widget:
            widgets[cmd] = widget
    return [dict(s, options=widgets.get(s["cmd"], s["options"])) for s in sets]


def names_of(text):
    """getAllGets/getAllAttr text -> names"""
    result = []
    for word in str(text or "").split():
        name = word.partition(":")[0]
        if name and name != "?" and name not in result:
            result.append(name)
    return result


def device_kind(info):
    try:
        from ..matter_bridge import devices as bridge_devices

        return bridge_devices.detect_type(
            {
                "TYPE": info.get("TYPE", ""),
                "NAME": info.get("NAME", ""),
                "alias": info.get("alias", ""),
                "sets": info.get("sets", ""),
                "readings": {r: "" for r in info.get("readings", [])},
                "attrs": {"genericDeviceType": info.get("genericDeviceType", "")},
            }
        )
    except Exception:
        return None


def build_catalog(devices):
    """FHEM answer -> catalog for engine.search"""
    result = []
    rooms = {}
    types = set()
    # many devices of a type have the same commands and attributes: they share
    # the lists (never changed) instead of one copy per device
    sets_of = functools.cache(
        lambda sets, widgets: engine.SetList(with_widgets(parse_sets(sets), widgets))
    )
    names = functools.cache(names_of)
    readings_of = functools.cache(sorted)
    for name, info in sorted(devices.items(), key=lambda item: item[0].lower()):
        if info.get("TYPE") in SKIP_TYPES:
            continue
        types.add(info.get("TYPE", ""))
        for room in str(info.get("room") or "").split(","):
            room = room.strip()
            if room and room.lower() != "hidden":
                rooms[room] = rooms.get(room, 0) + 1
        result.append(
            engine.Device(
                {
                    "name": name,
                    "alias": info.get("alias", ""),
                    "room": info.get("room", ""),
                    "group": info.get("group", ""),
                    "type": info.get("TYPE", ""),
                    "fhempy": info.get("FHEMPYTYPE", ""),
                    "kind": device_kind(info),
                    "sets": sets_of(info.get("sets", ""), info.get("widgetOverride")),
                    "gets": names(info.get("gets", "")),
                    "attrs": names(info.get("attrs", "")),
                    "readings": readings_of(frozenset(info.get("readings", []))),
                }
            )
        )
    types.discard("")
    return {
        "devices": result,
        "rooms": dict(sorted(rooms.items(), key=lambda r: r[0].lower())),
        "types": sorted(types),
    }


# fields of a device $d with hash $h, read from FHEM
DEVICE_FIELDS = (
    "{ NAME => $d, TYPE => $h->{TYPE},"
    " FHEMPYTYPE => ($h->{FHEMPYTYPE} // ''),"
    " alias => AttrVal($d, 'alias', ''), room => AttrVal($d, 'room', ''),"
    " group => AttrVal($d, 'group', ''),"
    " genericDeviceType => AttrVal($d, 'genericDeviceType', ''),"
    " widgetOverride => AttrVal($d, 'widgetOverride', ''),"
    " readings => [grep { !/^\\./ } keys %{$h->{READINGS} // {}}],"
    " sets => (getAllSets($d) // ''), gets => (getAllGets($d) // ''),"
    " attrs => (getAllAttr($d) // '') }"
)


# the list is read again after global events (catalog), this only limits its
# age if no fhempy device gets them
CATALOG_MAX_AGE = 3600


def search_fields(info):
    """catalog entry -> fields of DEVICE_FIELDS"""
    attrs = info.get("attrs") or {}
    return {
        "NAME": info.get("NAME", ""),
        "TYPE": info.get("TYPE", ""),
        "FHEMPYTYPE": info.get("FHEMPYTYPE", ""),
        "alias": attrs.get("alias", ""),
        "room": attrs.get("room", ""),
        "group": attrs.get("group", ""),
        "genericDeviceType": attrs.get("genericDeviceType", ""),
        "widgetOverride": attrs.get("widgetOverride", ""),
        "readings": list(info.get("readings") or {}),
        "sets": info.get("sets", ""),
        "gets": info.get("gets", ""),
        "attrs": info.get("attrlist", ""),
    }


class StateCache:
    """current state of devices for the results, one question to FHEM for
    those not asked within STATE_MAX_AGE"""

    def __init__(self):
        self._known = {}

    def clear(self):
        self._known.clear()

    async def get(self, hash, names, fresh=False):
        if not names:
            return {}
        now = time.time()
        missing = [
            n
            for n in names
            if fresh or now - self._known.get(n, (0, ""))[0] >= STATE_MAX_AGE
        ]
        if missing:
            items = ",".join(fhem.perlString(n) for n in missing)
            cmd = (
                "my %r; foreach my $d (" + items + ") { next if (!$defs{$d});"
                " $r{$d} = substr(ReadingsVal($d, 'state', $defs{$d}{STATE} // ''),"
                " 0, 60) } to_json(\\%r)"
            )
            try:
                answer = json.loads(await fhem.sendCommandHash(hash, cmd))
            except (TypeError, ValueError):
                answer = None
            if isinstance(answer, dict):
                if len(self._known) > 2000:
                    self._known.clear()
                for n in missing:
                    # not defined (any more): like a device which never reported
                    self._known[n] = (now, str(answer.get(n, "???")))
        return {n: self._known[n][1] for n in names if n in self._known}


class search(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._catalog = None
        self._catalog_time = 0
        self._devices_count = None
        self._hidden = HIDDEN_ROOMS
        self._build_task = None
        self._rebuild_task = None
        self._stopping = False
        self._lookups = {}
        self._states = StateCache()

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_set_config(
            {
                "refresh": {
                    "help": "Reads the list of all devices again (happens on "
                    "its own after every change in FHEM)."
                },
            }
        )
        await self.set_get_config(
            {
                "query": {
                    "args": ["data"],
                    "help": "Results for a query of the search box as JSON "
                    "(used by the search box).",
                },
                "find": {
                    "args": ["text"],
                    "text": True,
                    "help": "Results for a text as JSON, e.g. get search find "
                    "kitchen light on",
                },
            }
        )
        await self.set_attr_config(
            {
                "hotkey": {
                    "default": "1",
                    "options": "0,1",
                    "help": "Opens the search box with Ctrl+K (Cmd+K on the Mac) "
                    "and / on every FHEMWEB page and shows the search button.",
                },
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language, default from attr global language.",
                },
            }
        )
        await self.set_icon("system_search")
        fhem.register_event_listener("global", self.handle_global)
        await fhem.setEventDevices(self.hash, ["global"])
        await fhem.readingsSingleUpdate(self.hash, "state", "starting", 1)
        self.create_async_task(self.start())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        fhem.unregister_event_listener("global", self.handle_global)
        await self.setup_hotkey(False)
        await super().Undefine(hash)

    async def start(self):
        await self.setup_hotkey(str(self._attr_hotkey) == "1")
        await self.refresh()
        await fhem.readingsSingleUpdate(self.hash, "state", "ready", 1)

    async def set_attr_hotkey(self, hash):
        if not self._stopping and hasattr(self, "hash"):
            await self.setup_hotkey(str(self._attr_hotkey) == "1")

    async def set_attr_language(self, hash):
        if not self._stopping and hasattr(self, "hash"):
            await self.setup_hotkey(str(self._attr_hotkey) == "1")

    async def setup_hotkey(self, enable):
        """FHEMWEB loads the script on every page as extension"""
        key = fhem.perlString(FWEXT_KEY)
        if enable:
            script = fhem.perlString(
                "/fhempy/search.js?search="
                + self.hash["NAME"]
                + "&lang="
                + await self.language()
            )
            cmd = f"$data{{FWEXT}}{{{key}}}{{SCRIPT}} = {script}; 'ok'"
        else:
            cmd = f"delete $data{{FWEXT}}{{{key}}}; 'ok'"
        await fhem.sendCommandHash(self.hash, cmd)

    async def language(self):
        lang = str(getattr(self, "_attr_language", "") or "")
        if not lang:
            # asked once a minute, not with every key of the search
            known, when = getattr(self, "_global_language", ("", 0))
            if known and time.time() - when < LANGUAGE_MAX_AGE:
                lang = known
            else:
                cmd = "AttrVal('global', 'language', 'EN')"
                lang = str(await fhem.sendCommandHash(self.hash, cmd))
                self._global_language = (lang, time.time())
        return "DE" if lang.upper() == "DE" else "EN"

    # --- list of all devices ----------------------------------------------

    async def handle_global(self, device, reading, value):
        words = str(value).split(" ")
        if words[0] in GLOBAL_CHANGES:
            self.schedule_rebuild()
        # attr global language: the script url carries the language
        if words[:3] in (
            ["ATTR", "global", "language"],
            ["DELETEATTR", "global", "language"],
        ):
            self._global_language = ("", 0)
            await self.setup_hotkey(str(self._attr_hotkey) == "1")

    def schedule_rebuild(self):
        """one rebuild after a burst of changes (e.g. include of a config)"""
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

    async def set_refresh(self, hash, params):
        await self.refresh()
        return ""

    async def fetch_devices(self):
        """all devices from the catalog shared with the other modules: only
        the devices changed since the last time are read again"""
        devices = await catalog.devices(self.hash, CATALOG_MAX_AGE)
        if not devices:
            return None
        return {name: search_fields(info) for name, info in devices.items()}

    async def fetch_device(self, words):
        """the first of words which is the name or alias of a device, read
        right now"""
        items = ",".join(fhem.perlString(w) for w in words)
        cmd = (
            "my ($d, %r); foreach my $w (" + items + ") {"
            " if ($defs{$w}) { $d = $w; last }"
            " my @m = grep { lc(AttrVal($_, 'alias', '')) eq lc($w) } keys %defs;"
            " if (@m == 1) { $d = $m[0]; last } }"
            " if (defined($d)) { my $h = $defs{$d}; $r{$d} = " + DEVICE_FIELDS + " }"
            " to_json(\\%r)"
        )
        try:
            answer = await asyncio.wait_for(
                fhem.sendCommandHash(self.hash, cmd), LOOKUP_WAIT
            )
            devices = build_catalog(json.loads(answer))["devices"]
        except Exception:
            self.logger.debug("Device lookup failed", exc_info=True)
            return None
        return devices[0] if devices else None

    async def with_command_device(self, catalog, text):
        """a command names a device which the list misses or knows without
        its set commands (it was not ready when the list was read): read
        this one device now"""
        parts = text.split(" ")
        command = parts[0].lower()
        if len(parts) < 2 or command not in engine.NAME_COMMANDS or not parts[1]:
            return catalog
        candidates = [" ".join(parts[1:end]) for end in range(len(parts), 1, -1)]
        for word in candidates:
            known = engine.resolve_device(catalog, word)
            if known is not None:
                if known["sets"] or command != "set":
                    return catalog
                candidates = [known["name"]]
                break
        key = tuple(candidates)
        if time.time() - self._lookups.get(key, 0) < LOOKUP_AGAIN:
            return catalog
        self._lookups[key] = time.time()
        device = await self.fetch_device(candidates)
        if device is None or (command == "set" and not device["sets"]):
            return catalog
        devices = [d for d in catalog["devices"] if d["name"] != device["name"]]
        if len(devices) == len(catalog["devices"]):
            # FHEM has a device the list does not know yet
            self.refresh()
        catalog = dict(catalog, devices=devices + [device])
        self._catalog = catalog
        return catalog

    async def build(self):
        devices = await self.fetch_devices()
        if not devices:
            return
        # about a second for many devices on a Raspberry Pi: not on the loop
        self._catalog = await utils.run_blocking(
            functools.partial(build_catalog, devices)
        )
        self._catalog_time = time.time()
        self._hidden = HIDDEN_ROOMS | await self.technical_rooms()
        count = len(self._catalog["devices"])
        # every rebuild (each MODIFIED/RENAMED/...) used to send an event even
        # with the same count: on busy systems each event runs all notify
        # listeners of FHEM, so only send it when the number changes
        if count != self._devices_count:
            self._devices_count = count
            await fhem.readingsSingleUpdate(self.hash, "devices", count, 1)

    async def technical_rooms(self):
        """technical groups told apart by the module home_organizer: results
        show only the rooms of the home"""
        result = await fhem.sendCommandHash(
            self.hash,
            "join(',', map { ReadingsVal($_, 'technical_rooms', '') }"
            " grep { ($defs{$_}{FHEMPYTYPE} // '') eq 'home_organizer' }"
            " sort keys %defs)",
        )
        if not isinstance(result, str) or result.startswith("Exception"):
            return set()
        return {r.strip().lower() for r in result.split(",") if r.strip()}

    async def catalog(self):
        if self._catalog is None:
            try:
                await asyncio.wait_for(asyncio.shield(self.refresh()), FIRST_WAIT)
            except Exception:
                self.logger.debug("Device list not ready yet", exc_info=True)
        elif time.time() - self._catalog_time > MAX_AGE:
            self.refresh()
        return self._catalog

    # --- queries ----------------------------------------------------------

    async def answer(self, text, fresh=False):
        lang = await self.language()
        catalog = await self.catalog()
        if catalog is None:
            return dumps({"pending": True, "lang": lang, "results": []})
        catalog = await self.with_command_device(catalog, text)
        results = engine.search(catalog, text, lang, self._hidden)
        names = []
        for result in results:
            if result.get("device") and result["device"] not in names:
                names.append(result["device"])
        states = await self._states.get(self.hash, names[:STATE_RESULTS], fresh)
        for result in results:
            # ??? is FHEM's state of a device which never reported
            if states.get(result.get("device"), "???") != "???" and result["kind"] in (
                "device",
                "action",
            ):
                result["state"] = states[result["device"]]
        return dumps({"lang": lang, "results": results})

    async def get_query(self, hash, params):
        try:
            data = decode(params.get("data", ""))
        except ValueError as exc:
            return dumps({"error": str(exc)})
        text = data.get("q", "") if isinstance(data, dict) else ""
        if len(str(text)) > engine.MAX_QUERY:
            lang = await self.language()
            return dumps(
                {"lang": lang, "results": engine.long_command(str(text), lang)}
            )
        fresh = bool(data.get("fresh")) if isinstance(data, dict) else False
        return await self.answer(str(text), fresh)

    async def get_find(self, hash, params):
        return await self.answer(str(params.get("text", "")))
