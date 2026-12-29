"""Finds devices, rooms, commands, readings and FHEM commands for a query.

Pure functions without FHEM access, search.py keeps the catalog of all
devices up to date and calls search() for every query of the search box.

A result is a dict:
    kind    page, room, action, device, reading, attr, command, complete, help
    title   main text
    sub     smaller text below (room, type, value ...)
    device  device name (if any)
    go      what happens on Enter: {"url": ...}, {"cmd": ...} (FHEM command,
            the answer is shown) or {"fill": ...} (replaces the query)
    score   higher is better
"""

import re
from urllib.parse import quote

MAX_RESULTS = 30
MAX_QUERY = 200

# words of a spoken command -> set commands which do it, in this order
VERBS = {
    "on": ("on",),
    "an": ("on",),
    "ein": ("on",),
    "einschalten": ("on",),
    "anschalten": ("on",),
    "anmachen": ("on",),
    "off": ("off",),
    "aus": ("off",),
    "ausschalten": ("off",),
    "ausmachen": ("off",),
    "toggle": ("toggle",),
    "umschalten": ("toggle",),
    "open": ("open", "up", "on"),
    "auf": ("open", "up", "on"),
    "oeffnen": ("open", "up", "on"),
    "oeffne": ("open", "up", "on"),
    "hoch": ("up", "open"),
    "up": ("up", "open"),
    "close": ("close", "down", "off"),
    "zu": ("close", "down", "off"),
    "schliessen": ("close", "down", "off"),
    "schliesse": ("close", "down", "off"),
    "runter": ("down", "close"),
    "down": ("down", "close"),
    "stop": ("stop",),
    "stopp": ("stop",),
    "lock": ("lock",),
    "absperren": ("lock",),
    "zusperren": ("lock",),
    "unlock": ("unlock",),
    "aufsperren": ("unlock",),
    "play": ("play",),
    "pause": ("pause",),
}
# commands which take a percentage, "Küche 50%"
PERCENT_SETS = ("pct", "dim", "brightness", "position", "volume", "level")
# commands which take a temperature, "Heizung Bad 21"
TEMP_SETS = ("desired-temp", "desiredTemperature", "desired_temp", "target_temp")
# "alle Lichter aus": every device of the kind
ALL_WORDS = {"alle", "allen", "all", "every", "ueberall", "everywhere", "ganze"}
# words which only fill the sentence
FILLERS = {
    "das",
    "die",
    "der",
    "den",
    "dem",
    "im",
    "in",
    "bitte",
    "mach",
    "mache",
    "schalte",
    "schalt",
    "the",
    "turn",
    "switch",
    "please",
    "set",
    "to",
    "auf",
}
# words for kinds of devices, "Licht Küche an" switches the lights of the room
KIND_WORDS = {
    "licht": ("light", "dimmer"),
    "lichter": ("light", "dimmer"),
    "lampe": ("light", "dimmer"),
    "lampen": ("light", "dimmer"),
    "light": ("light", "dimmer"),
    "lights": ("light", "dimmer"),
    "lamp": ("light", "dimmer"),
    "rollo": ("blind",),
    "rollos": ("blind",),
    "rolladen": ("blind",),
    "rollladen": ("blind",),
    "jalousie": ("blind",),
    "blind": ("blind",),
    "blinds": ("blind",),
    "steckdose": ("outlet", "switch"),
    "plug": ("outlet", "switch"),
    "heizung": ("thermostat",),
    "thermostat": ("thermostat",),
}

# FHEM commands, a query starting with one of them can be run as it is
FHEM_COMMANDS = (
    "attr",
    "cancel",
    "copy",
    "define",
    "defmod",
    "delete",
    "deleteattr",
    "deletereading",
    "displayattr",
    "get",
    "include",
    "inform",
    "list",
    "modify",
    "notice",
    "reload",
    "rename",
    "save",
    "set",
    "setdefaultattr",
    "setreading",
    "setstate",
    "shutdown",
    "sleep",
    "trigger",
    "update",
    "version",
    "{",
)
# pages of FHEMWEB which are not devices
PAGES = (
    ("Everything", "Alles", "?room=all", "everything all devices alle geräte"),
    ("Event monitor", "Event-Monitor", "?cmd=style%20eventMonitor", "events log"),
    ("Logfile", "Logdatei", "/FileLog_logWrapper?dev=Logfile&type=text", "log"),
    ("Edit files", "Dateien bearbeiten", "?cmd=style%20list", "config fhem.cfg"),
    ("Select style", "Stil wählen", "?cmd=style%20select", "style theme"),
    ("Unsorted", "Unsortiert", "?room=Unsorted", "unsorted"),
    ("Save config", "Konfiguration speichern", "", "save speichern"),
)

# pages of fhempy modules: FHEMPYTYPE -> (EN, DE, words)
MODULE_PAGES = {
    "home_organizer": (
        "Set up rooms",
        "Räume einrichten",
        "rooms raeume raum zimmer einrichten technik groups gruppen",
    ),
    "doctor": (
        "Health check",
        "Gesundheitscheck",
        "doctor health fehler errors probleme problems batterie battery warnungen",
    ),
    "doif_editor": (
        "Automations",
        "Automationen",
        "automations automationen regeln rules doif editor",
    ),
    "timeline": ("Timeline", "Verlauf", "timeline verlauf history events"),
    "dashboard": ("Dashboard", "Dashboard", "dashboard tablet"),
    "habits": ("Habits", "Gewohnheiten", "habits gewohnheiten vorschlaege"),
}
# German words for common readings
READING_WORDS = {
    "batterie": "battery",
    "akku": "battery",
    "temperatur": "temperature",
    "feuchte": "humidity",
    "luftfeuchtigkeit": "humidity",
    "feuchtigkeit": "humidity",
    "helligkeit": "brightness",
    "leistung": "power",
    "strom": "current",
    "spannung": "voltage",
    "energie": "energy",
    "verbrauch": "energy",
    "druck": "pressure",
    "bewegung": "motion",
}

_UMLAUTS = (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"))


_NOT_LETTERS = re.compile(r"[^a-z0-9]+")
_CAMEL = re.compile(r"([a-zäöü])([A-ZÄÖÜ])")
_SPLIT = re.compile(r"[\s_.\-:,/]+")
# the same names, rooms and readings come again with every key press: their
# plain forms are made once (a Pi needs ~0.3 s per query without)
_CACHE_MAX = 100000
_plain_cache = {}
_words_cache = {}


def plain(text):
    """lower case, umlauts written out, only letters and digits"""
    if text.__class__ is str:
        found = _plain_cache.get(text)
        if found is not None:
            return found
    key = text
    text = str(text or "").lower()
    for a, b in _UMLAUTS:
        text = text.replace(a, b)
    text = _NOT_LETTERS.sub("", text)
    if key.__class__ is str:
        if len(_plain_cache) >= _CACHE_MAX:
            _plain_cache.clear()
        _plain_cache[key] = text
    return text


def words(text):
    """words of a name: wz_LampeDecke -> [wz, lampe, decke]"""
    if text.__class__ is str:
        found = _words_cache.get(text)
        if found is not None:
            return found
    key = text
    text = _CAMEL.sub(r"\1 \2", str(text or ""))
    result = tuple(w for w in (plain(w) for w in _SPLIT.split(text)) if w)
    if key.__class__ is str:
        if len(_words_cache) >= _CACHE_MAX:
            _words_cache.clear()
        _words_cache[key] = result
    return result


def match(query, text):
    """how well query matches text, 0 = not at all, 100 = exactly"""
    q = plain(query)
    t = plain(text)
    if not q or not t:
        return 0
    if q not in t:
        # the words of a text are parts of its plain form: none starts with q
        return 25 if len(q) >= 3 and len(t) <= 3 * len(q) and _subsequence(q, t) else 0
    if q == t:
        return 100
    if t.startswith(q):
        return 85
    if any(w.startswith(q) for w in words(text)):
        return 75
    return 60


def _subsequence(q, t):
    pos = 0
    for char in q:
        pos = t.find(char, pos)
        if pos < 0:
            return False
        pos += 1
    return True


def label(device):
    """alias, otherwise the name"""
    return device.get("alias") or device["name"]


def real_rooms(device, hidden):
    return [
        r
        for r in str(device.get("room") or "").split(",")
        if r and r.lower() not in hidden
    ]


def _sub(device, lang, hidden):
    parts = []
    rooms = real_rooms(device, hidden)
    if rooms:
        parts.append(", ".join(rooms))
    parts.append(device.get("type", ""))
    if device.get("alias") and device["alias"] != device["name"]:
        parts.append(device["name"])
    return " · ".join(p for p in parts if p)


class Device(dict):
    """Entry of a catalog. What the search derives from it is kept in the entry
    itself: a cache beside it kept the entries of old catalogs in memory."""

    __slots__ = ("fields",)


class SetList(list):
    """Set commands [{cmd, options}], devices with the same ones share it."""

    __slots__ = ("options",)


def _fields(device):
    """plain forms of the fields device_score looks at, made once per device
    of a catalog: (name/alias/type/group, rooms)"""
    kept = getattr(device, "fields", None)
    if kept is not None:
        return kept
    base = tuple(
        (plain(text), words(text), weight)
        for text, weight in (
            (device["name"], 1.0),
            (device.get("alias", ""), 1.0),
            (device.get("type", ""), 0.6),
            (device.get("group", ""), 0.5),
        )
        if plain(text)
    )
    rooms = tuple(
        (room.lower(), plain(room), words(room))
        for room in str(device.get("room") or "").split(",")
        if room and plain(room)
    )
    if isinstance(device, Device):
        device.fields = (base, rooms)
    return base, rooms


def _match_plain(q, t, ws):
    """match() with the plain forms of query (not empty) and text"""
    if q not in t:
        return 25 if len(q) >= 3 and len(t) <= 3 * len(q) and _subsequence(q, t) else 0
    if q == t:
        return 100
    if t.startswith(q):
        return 85
    for w in ws:
        if w.startswith(q):
            return 75
    return 60


def device_score(device, query, hidden=()):
    """match of a query with several words against a device: every word must
    match the name, alias, room, type or group"""
    base, rooms = _fields(device)
    query_words = query.split()
    total = 0
    for word in query_words:
        q = plain(word)
        if not q:
            return 0
        best = 0
        for t, ws, weight in base:
            score = _match_plain(q, t, ws) * weight
            if score > best:
                best = score
        for low, t, ws in rooms:
            if low in hidden:
                continue
            score = _match_plain(q, t, ws) * 0.7
            if score > best:
                best = score
        if best <= 0:
            return 0
        total += best
    return total / max(1, len(query_words))


def _url(path):
    return {"url": path}


def search(catalog, query, lang="EN", hidden=(), limit=MAX_RESULTS):
    """results for a query, best first"""
    raw = str(query or "").lstrip()
    query = raw.strip()
    de = lang == "DE"
    devices = catalog.get("devices", [])
    if not query:
        return []
    results = []
    first = query.split()[0].lower() if query.split() else ""
    if first in FHEM_COMMANDS or query.startswith("{"):
        commands = command_results(catalog, raw, de)
        if any(r["kind"] == "complete" for r in commands) or len(query.split()) > 1:
            return sorted(commands, key=lambda r: -r["score"])[:limit]
        results += commands
    if ":" in query and " " not in query.strip():
        results += reading_results(catalog, query, de)
    results += action_results(catalog, query, de, hidden)
    results += room_results(catalog, query, de)
    results += page_results(query, de)
    results += module_page_results(catalog, query, de)
    # only the best devices get a result (the others cannot be in the list)
    scored = []
    for pos, device in enumerate(devices):
        score = device_score(device, query, hidden)
        if score > 0:
            scored.append((-score, pos, device))
    scored.sort(key=lambda item: (item[0], item[1]))
    for minus, _, device in scored[:limit]:
        score = -minus
        results.append(
            {
                "kind": "device",
                "title": label(device),
                "sub": _sub(device, lang, hidden),
                "device": device["name"],
                "icon": device.get("kind") or "",
                "go": _url("?detail=" + quote(device["name"])),
                "score": score,
            }
        )
    if len(query) >= 3:
        results += reading_name_results(catalog, query, de)
        results += help_results(catalog, query, de)
    seen = set()
    unique = []
    for result in sorted(results, key=lambda r: -r["score"]):
        key = (result["kind"], result["title"], result.get("device"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(result)
    return unique[:limit]


def page_results(query, de):
    results = []
    for en, ger, path, extra in PAGES:
        score = max(match(query, en), match(query, ger), match(query, extra) * 0.8)
        if score <= 0:
            continue
        if not path:
            results.append(
                {
                    "kind": "command",
                    "title": ger if de else en,
                    "sub": "save",
                    "go": {"cmd": "save"},
                    "score": score,
                }
            )
            continue
        results.append(
            {
                "kind": "page",
                "title": ger if de else en,
                "sub": "FHEMWEB",
                "go": _url(path),
                "score": score - 5,
            }
        )
    return results


def module_page_results(catalog, query, de):
    """pages of fhempy modules (rooms, health check ...) when one is defined"""
    results = []
    for device in catalog.get("devices", []):
        page = MODULE_PAGES.get(device.get("fhempy", ""))
        if not page:
            continue
        en, ger, extra = page
        score = max(
            match(query, en),
            match(query, ger),
            max((match(query, w) for w in extra.split()), default=0) * 0.9,
        )
        if score < 60:
            continue
        results.append(
            {
                "kind": "page",
                "title": ger if de else en,
                "sub": device["name"],
                "device": device["name"],
                "go": _url("?detail=" + quote(device["name"])),
                "score": score + 4,
            }
        )
    return results


def room_results(catalog, query, de):
    results = []
    for room, count in catalog.get("rooms", {}).items():
        score = match(query, room)
        if score <= 0:
            continue
        results.append(
            {
                "kind": "room",
                "title": room,
                "sub": _count(count, de),
                "go": _url("?room=" + quote(room)),
                "score": score + 3,
            }
        )
    return results


def _count(n, de):
    if n == 1:
        return "1 Gerät" if de else "1 device"
    return f"{n} " + ("Geräte" if de else "devices")


def _sets_of(device):
    """set command -> options (made once per list, do not change it)"""
    sets = device.get("sets", [])
    options = getattr(sets, "options", None)
    if options is None:
        options = {s["cmd"]: s.get("options", "") for s in sets}
        if isinstance(sets, SetList):
            sets.options = options
    return options


def parse_sentence(query):
    """'Licht Küche an' -> (verbs, kinds, number, rest words, all)"""
    verbs = ()
    kinds = ()
    number = None
    every = False
    rest = []
    # "Licht 2 an": a bare number with a verb is part of the name
    verb = any(plain(w) in VERBS and plain(w) != "auf" for w in query.split())
    for word in query.split():
        key = plain(word)
        value = re.fullmatch(
            r"(\d{1,3}(?:[.,]\d)?)\s*(%|°c?|grad)?", word.strip().lower()
        )
        if value and (value.group(2) or ((rest or kinds) and not verb)):
            number = float(value.group(1).replace(",", "."))
            continue
        if key in ("grad", "prozent", "percent", "c") and number is not None:
            continue
        if key in VERBS and not verbs:
            verbs = VERBS[key]
            continue
        if key in KIND_WORDS and not kinds:
            kinds = KIND_WORDS[key]
            continue
        if key in ALL_WORDS:
            every = True
            continue
        if key in FILLERS:
            continue
        rest.append(word)
    return verbs, kinds, number, rest, every


def _room_of(rest, rooms):
    """room named in the words of a spoken command"""
    if not rest:
        return None
    scored = [(match(" ".join(rest), r), r) for r in rooms]
    scored += [(match(w, r), r) for w in rest for r in rooms]
    best = max(scored, default=(0, None))
    return best[1] if best[0] >= 75 else None


def _sentence_score(device, rest, room, kinds, hidden):
    """how well a device fits the words of a spoken command, None: not"""
    in_room = room is not None and room in str(device.get("room", "")).split(",")
    if not rest:
        return None if kinds else 0
    words_left = [w for w in rest if room is None or match(w, room) < 75]
    if not words_left and not in_room:
        words_left = rest
    score = device_score(device, " ".join(words_left), hidden) if words_left else 0
    if (words_left and score <= 0) or (room is not None and not in_room and not score):
        return None
    return score + (20 if in_room else 0)


def _command_for(sets, verbs, number):
    if number is not None:
        temp = next((s for s in TEMP_SETS if s in sets), None)
        if temp and 4 <= number <= 35:
            return f"{temp} {number:g}"
        percent = int(min(100, number))
        return next((f"{s} {percent}" for s in PERCENT_SETS if s in sets), None)
    return next((v for v in verbs if v in sets), None)


def action_results(catalog, query, de, hidden=()):
    """'Küche Licht an', 'Rollo Bad 50%', 'alle Lichter aus': the set command
    for matching devices"""
    verbs, kinds, number, rest, every = parse_sentence(query)
    if not verbs and number is None:
        return []
    results = []
    room = _room_of(rest, catalog.get("rooms", {}))
    every = every and kinds and not rest
    candidates = []
    for device in catalog.get("devices", []):
        sets = _sets_of(device)
        if not sets or (kinds and device.get("kind") not in kinds):
            continue
        if every:
            score = 0
        else:
            score = _sentence_score(device, rest, room, kinds, hidden)
        cmd = _command_for(sets, verbs, number) if score is not None else None
        if cmd is not None:
            candidates.append((score, device, cmd))
    candidates.sort(key=lambda c: -c[0])
    if kinds and (room is not None or every) and len(candidates) > 1:
        names = [c[1]["name"] for c in candidates if c[0] > 0 or every]
        same = {c[2] for c in candidates}
        if names and len(same) == 1:
            cmd = candidates[0][2]
            where = room if room is not None else ("Alle" if de else "All")
            results.append(
                {
                    "kind": "action",
                    "title": f"{where}: {_count(len(names), de)} → {cmd}",
                    "sub": ", ".join(names[:6]) + (" …" if len(names) > 6 else ""),
                    "go": {"cmd": f"set {','.join(names)} {cmd}"},
                    "score": 130,
                }
            )
    for score, device, cmd in candidates[:6]:
        results.append(
            {
                "kind": "action",
                "title": f"{label(device)} → {cmd}",
                "sub": f"set {device['name']} {cmd}",
                "device": device["name"],
                "icon": device.get("kind") or "",
                "go": {"cmd": f"set {device['name']} {cmd}"},
                "score": 110 + min(score, 100) / 10,
            }
        )
    return results


def reading_results(catalog, query, de):
    """'device:reading' -> the reading"""
    name, _, reading = query.partition(":")
    results = []
    for device in catalog.get("devices", []):
        if match(name, device["name"]) < 75 and match(name, device.get("alias")) < 75:
            continue
        for rd in device.get("readings", []):
            score = match(reading, rd) if reading else 50
            if score <= 0:
                continue
            results.append(
                {
                    "kind": "reading",
                    "title": f"{device['name']}:{rd}",
                    "sub": label(device),
                    "device": device["name"],
                    "reading": rd,
                    "go": _url("?detail=" + quote(device["name"])),
                    "score": 90 + score / 10,
                }
            )
    return results


_readings_index = [None, {}]


def _readings_by_name(devices):
    """plain reading name -> [(device position, reading position, device,
    reading)], made once per catalog"""
    if _readings_index[0] is devices:
        return _readings_index[1]
    index = {}
    for pos, device in enumerate(devices):
        for rpos, rd in enumerate(device.get("readings", [])):
            index.setdefault(plain(rd), []).append((pos, rpos, device, rd))
    _readings_index[0] = devices
    _readings_index[1] = index
    return index


def reading_name_results(catalog, query, de):
    """devices which have a reading of this name (only exact matches, there
    are many readings)"""
    q = plain(query)
    q = READING_WORDS.get(q, q)
    index = _readings_by_name(catalog.get("devices", []))
    hits = list(index.get(q, ()))
    if len(q) >= 5:
        for name, found in index.items():
            if name != q and name.startswith(q):
                hits.extend(found)
    hits.sort(key=lambda hit: (hit[0], hit[1]))
    return [
        {
            "kind": "reading",
            "title": f"{label(device)}: {rd}",
            "sub": f"{device['name']}:{rd}",
            "device": device["name"],
            "reading": rd,
            "go": _url("?detail=" + quote(device["name"])),
            "score": 40,
        }
        for _, _, device, rd in hits[:8]
    ]


def help_results(catalog, query, de):
    """commandref of a module type or FHEM command"""
    results = []
    doc = "/docs/commandref_DE.html#" if de else "/docs/commandref.html#"
    for type_ in sorted(catalog.get("types", [])):
        if match(query, type_) >= 85:
            results.append(
                {
                    "kind": "help",
                    "title": f"{type_}: " + ("Hilfe" if de else "help"),
                    "sub": "commandref",
                    "go": _url(doc + type_),
                    "score": 30,
                }
            )
    for command in FHEM_COMMANDS:
        if command != "{" and match(query, command) >= 85:
            results.append(
                {
                    "kind": "help",
                    "title": f"{command}: " + ("Hilfe" if de else "help"),
                    "sub": "commandref",
                    "go": _url(doc + command),
                    "score": 28,
                }
            )
    return results


def _find_device(catalog, name):
    for device in catalog.get("devices", []):
        if device["name"] == name:
            return device
    return None


def resolve_device(catalog, word):
    """device named by its name or, as people know it, by its alias (FHEM
    itself only takes the name)"""
    device = _find_device(catalog, word)
    if device is not None or not word:
        return device
    wanted = plain(word)
    found = [d for d in catalog.get("devices", []) if plain(d.get("alias")) == wanted]
    return found[0] if len(found) == 1 else None


def _complete(text, title, sub, score):
    return {
        "kind": "complete",
        "title": title,
        "sub": sub,
        "go": {"fill": text},
        "score": score,
    }


DEVICE_COMMANDS = (
    "set",
    "get",
    "attr",
    "deleteattr",
    "list",
    "delete",
    "rename",
    "defmod",
    "modify",
    "setreading",
    "deletereading",
    "trigger",
    "displayattr",
)


def _completions(prefix, names, partial):
    """names which fit the partial word, as completion of prefix"""
    result = []
    for name, sub in names.items():
        score = match(partial, name) if partial else 50
        if partial and score <= 0:
            continue
        result.append(_complete(f"{prefix}{name} ", name, sub, 150 + score / 10))
    return result


def _device_completions(catalog, parts):
    partial = parts[1]
    result = []
    for device in catalog.get("devices", []):
        score = max(match(partial, device["name"]), match(partial, device.get("alias")))
        if partial and score <= 0:
            continue
        result.append(
            _complete(
                f"{parts[0]} {device['name']} ",
                device["name"],
                _sub(device, "", ()),
                150 + score / 10,
            )
        )
    return result


def _names_of(device, command):
    if command == "set":
        return {n: _options_text(o) for n, o in _sets_of(device).items()}
    if command == "get":
        return {g: "" for g in device.get("gets", [])}
    return {a: "" for a in device.get("attrs", [])}


NAME_COMMANDS = ("set", "get", "attr", "deleteattr")


def _value_completions(prefix, options, partial):
    """values of a set command (select list, slider stages ...); filling one
    runs nothing yet, Enter on the command row does"""
    return [
        dict(c, go={"fill": c["go"]["fill"].rstrip()}, score=c["score"] + 5)
        for c in _completions(prefix, {v: "" for v in _option_values(options)}, partial)
    ]


def _resolve_command_device(catalog, parts):
    """(device, parts with its name) of a command; an alias may have several
    words, as in: set Küche Decke on"""
    if parts[0].lower() not in DEVICE_COMMANDS or len(parts) < 2:
        return None, parts
    for end in range(len(parts), 1, -1):
        device = resolve_device(catalog, " ".join(parts[1:end]))
        if device is not None:
            return device, [parts[0], device["name"]] + parts[end:]
    return None, parts


def _next_words(catalog, device, parts):
    """completions of the word being typed and of the next one"""
    command = parts[0].lower()
    if len(parts) == 2:
        complete = _device_completions(catalog, parts)
        if device is not None and command in NAME_COMMANDS:
            # the device is complete: offer its commands right away
            complete += _completions(
                f"{parts[0]} {parts[1]} ", _names_of(device, command), ""
            )
        return complete
    if device is None or command not in NAME_COMMANDS:
        return []
    prefix = f"{parts[0]} {parts[1]} "
    if len(parts) == 3:
        names = _names_of(device, command)
        complete = _completions(prefix, names, parts[2])
        if command == "set" and parts[2] in names:
            complete = [c for c in complete if c["title"] != parts[2]]
            complete += _value_completions(
                prefix + parts[2] + " ", _sets_of(device)[parts[2]], ""
            )
        return complete
    if len(parts) == 4 and command == "set":
        return _value_completions(
            prefix + parts[2] + " ", _sets_of(device).get(parts[2], ""), parts[3]
        )
    return []


def long_command(text, lang):
    """Nobody searches with a text this long, it is a pasted command: it is
    offered as a whole, a part of it must never run."""
    return [
        {
            "kind": "command",
            "title": text,
            "sub": "Befehl ausführen" if lang == "DE" else "Run command",
            "go": {"cmd": text},
            "score": 200,
        }
    ]


def command_results(catalog, query, de):
    """FHEM command: the command itself and completions of the next words
    (device, set command, attribute, value). A device may be named by its
    alias, the command then uses its name."""
    device, parts = _resolve_command_device(catalog, query.split(" "))
    ends_open = query.endswith(" ")
    run = " ".join(parts).strip()
    complete = []
    if parts[0].lower() in DEVICE_COMMANDS and len(parts) >= 2:
        complete = _next_words(catalog, device, parts)
    # a completion which only repeats the query adds nothing
    complete = [c for c in complete if c["go"]["fill"].strip() != run]
    complete.sort(key=lambda r: -r["score"])
    done = not ends_open and _complete_word(parts, catalog)
    results = complete[:20]
    results.append(
        {
            "kind": "command",
            "title": run,
            "sub": "Befehl ausführen" if de else "Run command",
            "go": {"cmd": run},
            # a complete command is what Enter should run
            "score": 10 if ends_open else (200 if done else 140),
        }
    )
    return results


def _complete_word(parts, catalog):
    """the last word is complete (a device, set command, value ...)"""
    if len(parts) < 2:
        return True
    if len(parts) == 2:
        # set/get/attr need a command after the device
        return (
            _find_device(catalog, parts[1]) is not None
            and parts[0].lower() not in NAME_COMMANDS
        )
    device = _find_device(catalog, parts[1])
    if device is None:
        return len(parts) > 3
    if len(parts) == 3:
        names = _names_of(device, parts[0].lower())
        return parts[2] in names and not (
            parts[0].lower() == "set" and _option_values(_sets_of(device)[parts[2]])
        )
    if len(parts) == 4 and parts[0].lower() == "set":
        values = _option_values(_sets_of(device).get(parts[2], ""))
        return not values or parts[3] in values
    return True


NO_VALUES = ("noArg", "textField", "textField-long", "colorpicker", "time")
LIST_WIDGETS = (
    "select",
    "multiple",
    "multiple-strict",
    "uzsuToggle",
    "uzsuSelect",
    "uzsuSelectRadio",
    "uzsuDropDown",
    "sortable",
    "sortable-strict",
)


def _number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _stages(low, step, high):
    """a few values of a slider or number list: low, high and steps between"""
    low, step, high = _number(low), _number(step), _number(high)
    if low is None or high is None or high <= low:
        return []
    step = step if step and step > 0 else 1
    count = int(round((high - low) / step)) + 1
    if count <= 11:
        values = [low + i * step for i in range(count)]
    else:
        values = [low + (high - low) * i / 4 for i in range(5)]
        values = [round(v / step) * step for v in values]
    return [("%g" % v) for v in values]


def _option_values(options):
    """the values a set command offers, as FHEMWEB's widget shows them"""
    options = str(options or "")
    if not options or options.split(",")[0] in NO_VALUES:
        return []
    kind, _, rest = options.partition(",")
    if kind in ("slider", "knob"):
        if kind == "knob":
            # knob,min:0,max:100,step:1 ...
            args = dict(a.split(":", 1) for a in rest.split(",") if ":" in a)
            return _stages(args.get("min"), args.get("step"), args.get("max"))
        return _stages(*(rest.split(",") + ["", "", ""])[:3])
    if kind == "selectnumbers":
        return _stages(*(rest.split(",") + ["", "", ""])[:3])
    if kind in LIST_WIDGETS:
        options = rest
    elif ":" in kind or kind.startswith("textField") or kind in ("time",):
        return []
    return [v for v in options.split(",") if v and v != "noArg"][:40]


def _options_text(options):
    if options.startswith(("slider,", "selectnumbers,")):
        return "slider " + "–".join(options.split(",")[1:4:2])
    values = _option_values(options)
    if values:
        return ", ".join(values[:8]) + (" …" if len(values) > 8 else "")
    return options if options and options != "noArg" else ""
