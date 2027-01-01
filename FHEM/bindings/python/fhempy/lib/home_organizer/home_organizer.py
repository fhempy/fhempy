"""Rooms: set up the rooms of the home in one page.

FHEM has one attribute room for two things: the rooms of the home (living
room, kitchen) and technical groups (Zigbee, MQTT2_DEVICE, Logs ...). This
module tells them apart (classify.py), the user confirms or changes it with
one click. Devices are moved into rooms, many at once, their technical rooms
stay, and every change can be taken back. Other modules use the result: readings rooms and technical_rooms,
the dashboard shows only the rooms of the home, the FHEMWEB menu shows the
technical groups folded under "Technik".
"""

import asyncio
import base64
import binascii
import collections
import functools
import json
import os
import re

from .. import fhem, generic, utils
from ..core import catalog, page_answers
from ..dashboard import model as dashboard_model
from . import classify, live

FWEXT_KEY = "/fhempy_home_organizer"
GLOBAL_DELAY = 2
ROOM_ATTRS = ("room", "alias")
# devices which never need a room of the home
NO_ROOM_TYPES = {"dummy", "LightScene", "structure", "Twilight", "Astro", "Calendar"}
# words which say what a device is, not where: no hint for a room
GENERIC_WORDS = set(
    "licht lampe light lamp leuchte deckenlampe stehlampe strip stripe schalter "
    "switch steckdose stecker plug socket outlet sensor kontakt contact motion "
    "bewegung bewegungsmelder heizung heizkoerper thermostat thermo heating "
    "fenster window tuer door rollo rollladen jalousie blind shutter temperatur "
    "temperature temp feuchte humidity device geraet smart home wasser water "
    "leak rauchmelder smoke radio media player speaker taster button remote "
    "links rechts left right oben unten mitte middle hinten vorne gross klein "
    "decke wand boden color white dimmer relay relais kanal channel local cloud "
    "power energy strom auto klima ventilator".split()
)
# so many devices without room share the word: it is no name of a place
MAX_WORD_DEVICES = 12
# answers for the page and changes which can be taken back
KEEP_REPLIES = 20


def decode(token):
    """data of the page: base64url JSON without padding"""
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


def page_html(name, function, script):
    """element of the page and its script, function is also the element id"""
    device = json.dumps(name).replace("<", generic._JS_ESCAPED_LT)
    return (
        f'<div id="{function}"></div><script>'
        'jQuery.getScript(FW_root+"/fhempy/page_api.js",function(){'
        f'jQuery.getScript(FW_root+"/fhempy/{script}",'
        f"function(){{{function}({device})}})}})</script>"
    )


def read_file(path, logger):
    """data of a JSON file, empty if there is none or it is damaged"""
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        logger.exception(f"Failed to read {path}")
        return {}
    return data if isinstance(data, dict) else {}


def write_file(path, text):
    """the old file stays complete until the new one is written"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as file:
        file.write(text)
    os.replace(tmp, path)


async def page_language(hash, lang):
    """DE or EN: attribute of the device, otherwise of global"""
    lang = str(lang or "")
    if not lang:
        cmd = "AttrVal('global', 'language', 'EN')"
        lang = str(await fhem.sendCommandHash(hash, cmd))
    return "DE" if lang.upper() == "DE" else "EN"


def keep_reply(replies, rid, result):
    """the page fetches it with get reply <rid>, only the last KEEP_REPLIES are kept"""
    replies[rid] = result
    while len(replies) > KEEP_REPLIES:
        replies.pop(next(iter(replies)))


def stem(name):
    """HM_1A2B3C_Sw_01 -> HM_1A2B3C_Sw, devices of one hardware share it"""
    return re.sub(r"[_.\-](?:\d+|[A-Za-z]{1,3}\d*)$", "", str(name))


def place_words(info):
    """words of name and alias which may say where or whose a device is:
    'Rollo Anna' -> {anna}"""
    text = f"{info.get('NAME', '')} {info.get('alias') or ''}"
    words = {
        w
        for w in classify.name_words(text)
        if len(w) >= 4 and w.isalpha() and w not in GENERIC_WORDS
    }
    types = {classify.plain(info.get(k)) for k in ("TYPE", "FHEMPYTYPE")}
    return {w for w in words - types if not classify.is_tech_word(w)}


class Hints:
    """what the devices which are in a room already say about the others"""

    def __init__(self, infos, classes, gateways=()):
        self.stems, self.names, self.words = {}, {}, {}
        self.waiting = collections.Counter()
        for name in sorted(infos, key=str.lower):
            info = infos[name]
            if not classify.is_home_device(info, gateways):
                continue
            rooms = classify.real_rooms_of(info, classes)
            words = place_words(info)
            if not rooms:
                self.waiting.update(words)
                continue
            self.stems.setdefault(stem(name), rooms[0])
            shown = classify.plain(dashboard_model.display_name(info))
            self.names.setdefault(shown, set()).add(rooms[0])
            for word in words:
                self.words.setdefault(word, []).append(rooms[0])

    def by_word(self, info):
        """a word which only devices of one room have, at least two of them"""
        for word in sorted(place_words(info), key=lambda w: (-len(w), w)):
            rooms = self.words.get(word, [])
            if (
                len(rooms) >= 2
                and len(set(rooms)) == 1
                and self.waiting[word] <= MAX_WORD_DEVICES
            ):
                return rooms[0]
        return ""


def suggestion(info, hints, real_rooms):
    """(room, why) for a device without room of the home: a sibling (same
    hardware) or a device with the same name is in a room, the name or alias
    names a room, or it shares a word (Anna) with the devices of one
    room. Always only a suggestion the user confirms."""
    base = stem(info["NAME"])
    if base != info["NAME"] and base in hints.stems:
        return hints.stems[base], "sibling"
    same = hints.names.get(classify.plain(dashboard_model.display_name(info)), ())
    if len(same) == 1:
        return next(iter(same)), "same"
    room = dashboard_model.suggest_room(info, real_rooms)
    if room:
        return room, "name"
    room = hints.by_word(info)
    return (room, "word") if room else ("", "")


def overview(infos, classes, gateways=(), no_room=()):
    """data of the page, no_room: devices which need no room (the user said
    so), they are not counted as devices without room"""
    real = sorted(
        (r for r, c in classes.items() if c["kind"] == classify.REAL), key=str.lower
    )
    technical = sorted(
        (r for r, c in classes.items() if c["kind"] != classify.REAL), key=str.lower
    )

    def item(name):
        info = infos[name]
        return {
            "id": name,
            "name": dashboard_model.display_name(info),
            "kind": dashboard_model.kind_of(info) or "",
            "type": info.get("TYPE", ""),
            "identify": live.identify_mode(info),
        }

    rooms = []
    for room in real:
        devices = [
            item(n)
            for n in classes[room]["devices"]
            if classify.is_home_device(infos[n], gateways)
        ]
        rooms.append(
            {
                "name": room,
                "reason": classes[room]["reason"],
                "sure": classes[room]["sure"],
                "devices": sorted(devices, key=lambda d: d["name"].lower()),
            }
        )
    groups = [
        {
            "name": room,
            "reason": classes[room]["reason"],
            "sure": classes[room]["sure"],
            "count": len(classes[room]["devices"]),
            "examples": [
                dashboard_model.display_name(infos[n])
                for n in classes[room]["devices"][:4]
            ],
        }
        for room in technical
    ]
    unassigned, without = [], []
    hints = Hints(infos, classes, gateways)
    for name in sorted(infos, key=str.lower):
        info = infos[name]
        if (
            not classify.is_home_device(info, gateways)
            or (info.get("TYPE") in NO_ROOM_TYPES and not info.get("HOME"))
            or classify.real_rooms_of(info, classes)
            or dashboard_model.kind_of(info) is None
        ):
            continue
        entry = item(name)
        entry["groups"] = classify.rooms_of(info)
        if name in no_room:
            without.append(entry)
            continue
        entry["suggestion"], entry["why"] = suggestion(info, hints, real)
        unassigned.append(entry)
    return {
        "rooms": rooms,
        "technical": groups,
        "unassigned": sorted(unassigned, key=lambda d: d["name"].lower()),
        "no_room": sorted(without, key=lambda d: d["name"].lower()),
    }


# read again after global events (catalog), this limits the age otherwise
CATALOG_MAX_AGE = 600


class home_organizer(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.decisions = {}
        self.no_room = set()
        self._undo = {}
        self._identifying = set()
        self._undo_count = 0
        self.infos = {}
        self.gateways = set()
        self.classes = {}
        self._global_task = None
        self._stopping = False
        self._lock = asyncio.Lock()
        self._replies = {}
        self._answers = page_answers.PageAnswers(self)

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_set_config(
            {
                "room_kind": {
                    "args": ["room", "kind"],
                    "params": {"kind": {"options": "real,technical,auto"}},
                    "help": "Says whether a room is a room of the home (real) or "
                    "a technical group (technical), auto: fhempy decides. "
                    "Room names with spaces: use the page.",
                },
                "move": {
                    "args": ["device", "room"],
                    "params": {"room": {"optional": True, "default": ""}},
                    "text": True,
                    "help": "Puts a device into a room of the home, its "
                    "technical rooms stay. Several devices: separated by "
                    "commas. Without room: out of all rooms of the home.",
                },
                "needs_room": {
                    "args": ["device", "needed"],
                    "params": {"needed": {"options": "yes,no"}},
                    "help": "no: the device belongs to no room (weather, car, "
                    "calendar), it is not listed as device without room "
                    "anymore. Several devices: separated by commas.",
                },
                "group": {
                    "args": ["device", "member", "group"],
                    "params": {"member": {"options": "add,remove"}},
                    "text": True,
                    "help": "add: puts a device into a technical group, remove: "
                    "takes it out. Its rooms of the home and its other groups "
                    "stay. Several devices: separated by commas.",
                },
                "identify": {
                    "args": ["device"],
                    "help": "Lets a device show which one it is: with its own "
                    "command (matter, zigbee2mqtt), a lamp blinks, a switch is "
                    "switched and back after 2 seconds.",
                },
                "undo": {
                    "help": "Takes back the last change (up to "
                    f"{KEEP_REPLIES} changes since fhempy started)."
                },
                "accept_suggestions": {
                    "help": "Puts every device without room into the suggested room."
                },
                "apply": {
                    "args": ["data"],
                    "help": "Changes of the page (used by the page).",
                },
                "refresh": {"help": "Reads all rooms again."},
            }
        )
        await self.set_get_config(
            {
                "overview": {
                    "args": [],
                    "help": "Rooms, technical groups and devices without room as JSON.",
                },
                "values": {
                    "args": ["devices"],
                    "params": {"devices": {"default": "", "optional": True}},
                    "help": "Current values of all or of these devices as JSON"
                    " (used by the page).",
                },
                "page": {"args": [], "help": "The page (used by FHEMWEB)."},
                "reply": {
                    "args": ["rid"],
                    "help": "Result of a change of the page (used by the page).",
                },
            }
        )
        await self.set_attr_config(
            {
                "fold_menu": {
                    "default": "1",
                    "options": "0,1",
                    "help": "1: the FHEMWEB menu shows the technical groups "
                    "folded under 'Technik' below the rooms of the home.",
                },
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language of the page, default from attr global language.",
                },
            }
        )
        await self.set_icon("it_house")
        await utils.run_blocking(functools.partial(self.load))
        fhem.register_event_listener("global", self.handle_global)
        await fhem.setEventDevices(self.hash, ["global"])
        await fhem.readingsSingleUpdate(self.hash, "state", "starting", 1)
        self.create_async_task(self.update())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        fhem.unregister_event_listener("global", self.handle_global)
        await self.setup_menu(False)
        await super().Undefine(hash)

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        return page_html(self.hash["NAME"], "fhempyRooms", "home_organizer.js")

    def get_page(self, hash, params):
        return self.page()

    async def set_attr_fold_menu(self, hash):
        if not self._stopping and self.classes:
            await self.setup_menu(str(self._attr_fold_menu) == "1")

    # --- storage ------------------------------------------------------------

    def data_path(self):
        return os.path.join(
            os.getcwd(), ".fhempy", "home_organizer", f"{self.hash['NAME']}.json"
        )

    def load(self):
        data = read_file(self.data_path(), self.logger)
        no_room = data.get("no_room")
        if isinstance(no_room, list):
            self.no_room = {str(name) for name in no_room}
        decisions = data.get("decisions")
        if isinstance(decisions, dict):
            self.decisions = {
                str(k): v
                for k, v in decisions.items()
                if v in (classify.REAL, classify.TECHNICAL)
            }

    async def save(self):
        data = {"decisions": self.decisions, "no_room": sorted(self.no_room)}
        text = json.dumps(data, ensure_ascii=False, indent=1)
        await utils.run_blocking(functools.partial(write_file, self.data_path(), text))

    # --- FHEM ---------------------------------------------------------------

    async def language(self):
        return await page_language(self.hash, getattr(self, "_attr_language", ""))

    async def fetch(self):
        """all devices from the catalog shared with the other modules: only
        devices changed since the last time are read again"""
        devices = await catalog.devices(self.hash, CATALOG_MAX_AGE)
        if not devices:
            return False
        wanted = set(dashboard_model.READINGS)
        data = {"devices": {}, "gateways": set()}
        for name, info in devices.items():
            if info.get("IODev"):
                data["gateways"].add(info["IODev"])
            attrs = info.get("attrs") or {}
            data["devices"][name] = {
                "NAME": name,
                "TYPE": info.get("TYPE", ""),
                "FHEMPYTYPE": info.get("FHEMPYTYPE", ""),
                "alias": attrs.get("alias", ""),
                "room": attrs.get("room", ""),
                "sets": info.get("sets", ""),
                "readings": {
                    k: v for k, v in (info.get("readings") or {}).items() if k in wanted
                },
                "attrs": {
                    "genericDeviceType": attrs.get("genericDeviceType", ""),
                    "matterType": attrs.get("matterType", ""),
                },
            }
        self.infos = data.get("devices", {})
        for info in self.infos.values():
            # a dummy which the dashboard shows as device (lamp, sensor, ...)
            if info.get("TYPE") == "dummy":
                info["HOME"] = dashboard_model.kind_of(info) is not None
        self.gateways = set(data.get("gateways", []))
        return True

    async def update(self, notify=True):
        """read FHEM, classify, write readings, menu and tell the dashboards"""
        async with self._lock:
            if not await self.fetch():
                return
            before = self.technical_names()
            self.classes = classify.classify(self.infos, self.decisions, self.gateways)
            # new rooms without devices yet
            for room, kind in self.decisions.items():
                if kind == classify.REAL and room not in self.classes:
                    self.classes[room] = {
                        "kind": classify.REAL,
                        "reason": "user",
                        "sure": True,
                        "devices": [],
                        "home": 0,
                    }
            data = overview(self.infos, self.classes, self.gateways, self.no_room)
            real = [r["name"] for r in data["rooms"]]
            technical = [g["name"] for g in data["technical"]]
            await fhem.readingsBeginUpdate(self.hash)
            await fhem.readingsBulkUpdateIfChanged(self.hash, "rooms", ",".join(real))
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "technical_rooms", ",".join(technical)
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "unassigned", len(data["unassigned"])
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash,
                "state",
                f"{len(real)} rooms, {len(technical)} groups, "
                f"{len(data['unassigned'])} without room",
            )
            await fhem.readingsEndUpdate(self.hash, 1)
            await self.setup_menu(str(self._attr_fold_menu) == "1")
            if notify and before != self.technical_names():
                await self.refresh_dashboards()
            return data

    def technical_names(self):
        return sorted(r for r, c in self.classes.items() if c["kind"] != classify.REAL)

    async def refresh_dashboards(self):
        """the dashboards show only the rooms of the home"""
        await fhem.sendCommandHash(
            self.hash,
            # after this command: the dashboard asks FHEM itself while
            # it refreshes
            "foreach my $d (grep { ($defs{$_}{FHEMPYTYPE} // '') eq 'dashboard'}"
            " keys %defs) { InternalTimer(gettimeofday() + 0.1,"
            " sub { fhem(\"set $d refresh\", 1) if ($defs{$d}) }, undef) } ''",
        )

    async def setup_menu(self, enable):
        """FHEMWEB folds the technical groups in the menu"""
        key = fhem.perlString(FWEXT_KEY)
        if enable and not self._stopping:
            lang = await self.language()
            tech = ",".join(self.technical_names())
            url = (
                "/fhempy/home_organizer_menu.js?organizer="
                + _quote(self.hash["NAME"])
                + "&lang="
                + lang
                + "&tech="
                + _quote(tech)
            )
            cmd = f"$data{{FWEXT}}{{{key}}}{{SCRIPT}} = {fhem.perlString(url)}; 'ok'"
        else:
            cmd = f"delete $data{{FWEXT}}{{{key}}}; 'ok'"
        await fhem.sendCommandHash(self.hash, cmd)

    async def handle_global(self, device, reading, value):
        words = str(value).split(" ")
        if words[0] in ("DEFINED", "DELETED", "RENAMED") or (
            words[0] in ("ATTR", "DELETEATTR")
            and len(words) > 2
            and (words[2] in ROOM_ATTRS or words[1:3] == ["global", "language"])
        ):
            self.schedule_update()

    def schedule_update(self):
        if self._global_task is not None and not self._global_task.done():
            return

        async def later():
            await asyncio.sleep(GLOBAL_DELAY)
            await self.update()

        self._global_task = self.create_async_task(later())

    # --- changes ------------------------------------------------------------

    async def set_room(self, name, value, log=None):
        """log: rooms before and after, for undo"""
        before = self.infos[name].get("room") or ""
        if value:
            cmd = f"CommandAttr(undef, {fhem.perlString(f'{name} room {value}')})"
        else:
            cmd = f"CommandDeleteAttr(undef, {fhem.perlString(f'{name} room')})"
        result = await fhem.run_command(self.hash, cmd)
        # read again next time even if the global event comes late
        catalog.get().invalidate([name])
        if result:
            raise ValueError(str(result))
        self.infos[name]["room"] = value
        if log is not None:
            log[name] = (log.get(name, (before,))[0], value)

    async def move(self, name, room, log=None):
        if name not in self.infos:
            raise ValueError(f"unknown device {name}")
        target = classify.clean_room(room) if room else ""
        if target is None:
            raise ValueError(f"invalid room {room}")
        if target and self.classes.get(target, {}).get("kind") == classify.TECHNICAL:
            raise ValueError(f"{target} is a technical group, not a room")
        value = classify.moved(self.infos[name], self.classes, target)
        if value != (self.infos[name].get("room") or ""):
            await self.set_room(name, value, log)
        if target:
            self.no_room.discard(name)
        if target and target not in self.classes:
            # a new room: it is a room of the home
            self.decisions[target] = classify.REAL
            self.classes[target] = {"kind": classify.REAL, "devices": []}

    async def group(self, name, group, member, log=None):
        """a device into a technical group or out of it, its rooms stay"""
        if name not in self.infos:
            raise ValueError(f"unknown device {name}")
        target = classify.clean_room(group)
        if target is None:
            raise ValueError(f"invalid group {group}")
        if self.classes.get(target, {}).get("kind") == classify.REAL:
            raise ValueError(f"{target} is a room, not a technical group")
        rooms = classify.rooms_of(self.infos[name])
        if (target in rooms) != member:
            value = classify.grouped(self.infos[name], target, member)
            await self.set_room(name, value, log)
        if member and target not in self.classes:
            # a new group, otherwise it could be taken for a room of the home
            self.decisions[target] = classify.TECHNICAL
            self.classes[target] = {"kind": classify.TECHNICAL, "devices": []}

    async def rename(self, source, target, log=None):
        target = classify.clean_room(target)
        if target is None or source not in self.classes:
            raise ValueError("invalid room")
        for name in self.classes[source]["devices"]:
            await self.set_room(
                name, classify.renamed(self.infos[name], source, target), log
            )
        if source in self.decisions:
            self.decisions[target] = self.decisions.pop(source)

    def set_kind(self, room, kind):
        if kind == "auto":
            self.decisions.pop(room, None)
        elif kind in (classify.REAL, classify.TECHNICAL):
            self.decisions[room] = kind
        else:
            raise ValueError("kind must be real, technical or auto")

    def mark_needs_room(self, name, needed):
        if name not in self.infos:
            raise ValueError(f"unknown device {name}")
        if needed:
            self.no_room.discard(name)
        else:
            self.no_room.add(name)

    async def undo(self, rid=""):
        """takes back the change rid of the page, without rid the last one"""
        if not self._undo or (rid and rid not in self._undo):
            raise ValueError("nothing to undo")
        entry = self._undo.pop(rid or next(reversed(self._undo)))
        self.decisions = entry["decisions"]
        self.no_room = entry["no_room"]
        errors = []
        for name, (before, after) in entry["rooms"].items():
            # deleted or changed again since then: stays as it is
            if (self.infos.get(name, {}).get("room") or "") != after:
                continue
            try:
                await self.set_room(name, before)
            except (KeyError, ValueError) as exc:
                errors.append(f"{name}: {exc}")
        return errors

    async def run_op(self, op, log):
        """one change of the page or of a set command -> errors"""
        kind = op.get("op")
        if kind == "undo":
            return await self.undo(str(op.get("rid") or ""))
        if kind == "kind":
            self.set_kind(str(op.get("room", "")), str(op.get("kind", "")))
            return []
        if kind == "rename":
            await self.rename(str(op.get("from", "")), str(op.get("to", "")), log)
            return []
        if kind not in ("move", "needs_room", "group"):
            return [f"unknown change {kind}"]
        names = op.get("devices")
        if not isinstance(names, list):
            names = [op.get("device", "")]
        errors = []
        for name in map(str, names):
            # one device which fails doesn't stop the others
            try:
                if kind == "move":
                    await self.move(name, str(op.get("room", "")), log)
                elif kind == "group":
                    group = str(op.get("room", ""))
                    await self.group(name, group, bool(op.get("member")), log)
                else:
                    self.mark_needs_room(name, bool(op.get("needed")))
            except ValueError as exc:
                errors.append(str(exc))
        return errors

    async def run_ops(self, ops, rid=""):
        """rid: name of this change for undo"""
        errors = []
        entry = {
            "decisions": dict(self.decisions),
            "no_room": set(self.no_room),
            "rooms": {},
        }
        for op in ops:
            try:
                errors += await self.run_op(op, entry["rooms"])
            except ValueError as exc:
                errors.append(str(exc))
        changed = entry["rooms"] or (
            (entry["decisions"], entry["no_room"]) != (self.decisions, self.no_room)
        )
        if changed and not any(o.get("op") == "undo" for o in ops):
            self._undo_count += 1
            keep_reply(self._undo, rid or f"set{self._undo_count}", entry)
        if ops:
            await self.save()
        return errors

    async def answer(self, errors=None):
        data = await self.update()
        if data is None:
            return dumps({"error": "FHEM did not answer"})
        data["lang"] = await self.language()
        data["errors"] = errors or []
        return dumps(data)

    async def set_apply(self, hash, params):
        try:
            data = decode(params.get("data", ""))
        except ValueError as exc:
            return dumps({"error": str(exc)})
        ops = data.get("ops", []) if isinstance(data, dict) else []
        rid = str(data.get("rid") or "") if isinstance(data, dict) else ""
        if isinstance(data, dict) and data.get("identify"):
            error = await self.identify(str(data["identify"]))
            result = dumps({"error": error} if error else {"ok": True})
            if rid:
                keep_reply(self._replies, rid, result)
            return result
        errors = await self.run_ops([o for o in ops if isinstance(o, dict)][:500], rid)
        result = await self.answer(errors)
        # FHEM gets an empty answer when a set takes longer than 50 ms, the
        # page fetches the result with get reply <rid> then
        if rid:
            keep_reply(self._replies, rid, result)
        return result

    async def get_reply(self, hash, params):
        rid = params.get("rid", "")
        if rid not in self._replies:
            return dumps({"pending": True})
        return self._replies.pop(rid)

    async def set_room_kind(self, hash, params):
        await self.update(notify=False)
        if params["room"] not in self.classes:
            return f"unknown room {params['room']}"
        errors = await self.run_ops(
            [{"op": "kind", "room": params["room"], "kind": params["kind"]}]
        )
        await self.update()
        return "\n".join(errors)

    async def set_move(self, hash, params):
        await self.update(notify=False)
        errors = await self.run_ops(
            [
                {
                    "op": "move",
                    "devices": _names(params["device"]),
                    "room": params.get("room", ""),
                }
            ]
        )
        return "\n".join(errors)

    async def set_group(self, hash, params):
        await self.update(notify=False)
        errors = await self.run_ops(
            [
                {
                    "op": "group",
                    "devices": _names(params["device"]),
                    "room": params["group"],
                    "member": params["member"] == "add",
                }
            ]
        )
        await self.update()
        return "\n".join(errors)

    async def set_needs_room(self, hash, params):
        await self.update(notify=False)
        errors = await self.run_ops(
            [
                {
                    "op": "needs_room",
                    "devices": _names(params["device"]),
                    "needed": params["needed"] == "yes",
                }
            ]
        )
        await self.update()
        return "\n".join(errors)

    async def set_identify(self, hash, params):
        return await self.identify(params["device"])

    async def identify(self, name):
        """error text, empty: the device shows itself in the background"""
        if name not in self.infos:
            return f"unknown device {name}"
        if name in self._identifying:
            return ""
        readings = (await live.read(self.hash, [name])).get(name)
        if readings is None:
            return "FHEM did not answer"
        steps = live.identify_commands({**self.infos[name], "readings": readings})
        if not steps:
            return f"{name} can't show itself or its state is unknown"
        self._identifying.add(name)
        self.create_async_task(self.run_identify(name, steps))
        return ""

    async def run_identify(self, name, steps):
        """a step which fails doesn't keep the last one from being sent"""
        try:
            for command, wait in steps:
                cmd = f"CommandSet(undef, {fhem.perlString(f'{name} {command}')})"
                error = await fhem.run_command(self.hash, cmd)
                if error:
                    self.logger.warning(f"identify {name}: {error}")
                await asyncio.sleep(wait)
        finally:
            self._identifying.discard(name)

    async def set_undo(self, hash, params):
        await self.update(notify=False)
        errors = await self.run_ops([{"op": "undo"}])
        await self.update()
        return "\n".join(errors)

    async def set_accept_suggestions(self, hash, params):
        data = await self.update(notify=False)
        ops = [
            {"op": "move", "device": d["id"], "room": d["suggestion"]}
            for d in (data or {}).get("unassigned", [])
            if d["suggestion"]
        ]
        errors = await self.run_ops(ops)
        await self.update()
        return "\n".join(errors) or f"{len(ops)} devices moved"

    async def set_refresh(self, hash, params):
        await self.update()
        return ""

    async def live_values(self, only=()):
        names = [
            name
            for name, info in self.infos.items()
            if (not only or name in only)
            and classify.is_home_device(info, self.gateways)
        ]
        found = await live.read(self.hash, names)
        values = {}
        for name, readings in found.items():
            if name in self.infos:
                shown = live.values({**self.infos[name], "readings": readings})
                if shown:
                    values[name] = shown
        return dumps({"values": values})

    async def get_values(self, hash, params):
        # the page asks for single devices as soon as FHEM reports a change
        only = params.get("devices", "")
        return await self._answers.get(
            f"values {only}", functools.partial(self.live_values, _names(only))
        )

    async def get_overview(self, hash, params):
        # reading all devices takes longer than FHEM waits in large setups
        return await self._answers.get("overview", self.answer)


def _names(text):
    return [name for name in str(text).split(",") if name]


def _quote(text):
    from urllib.parse import quote

    return quote(str(text), safe="")
