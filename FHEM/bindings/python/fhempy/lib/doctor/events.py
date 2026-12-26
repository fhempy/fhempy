"""Event diet: readings which send the same value again and again.

Every event of FHEM goes to all NotifyFn (DOIF, notify, FileLog, fhempy ...),
also when the value did not change (rssi, linkquality, voltage of sensors
which report every few seconds). event-on-change-reading leaves those out,
the reading itself (value and time) is still updated.

FHEM counts how many events each reading creates and how many repeat the
last value (fhempy_setEventStats in 10_fhempy.pm), the doctor collects the
counts every hour and keeps the last 24 hours (top list). A reading is
only offered if nothing which reacts on events of the device uses it: rules
(DOIF, notify, watchdog ...) which name it, or name the device without a
reading, or whose regexp matches it. Pure functions, doctor.py talks to FHEM.

event-on-change-reading .* doesn't help for devices which send a time stamp or
the signal strength with every message (last_seen, linkquality of Zigbee2MQTT):
these always change. They are taken out of the attribute, so they are still
updated but create no events.
"""

import datetime
import re

# counts are collected this often and kept this long
COLLECT_INTERVAL = 3600
KEEP_SECONDS = 24 * 3600
# first look after the start (without waiting for the first hour)
FIRST_DELAY = 600
# FHEM stops counting by itself if the doctor doesn't renew it in time
STATS_ALIVE = 3 * 3600
# readings in the top list
TOP = 50
# a reading is offered with this many repeated events per hour ...
MIN_REPEATED_PER_HOUR = 30
# ... which are this share of its events
MIN_SHARE = 0.8
# a device is listed if it saves this many events per hour
MIN_DEVICE_PER_HOUR = 60
# devices whose users are looked up (the ones which save most)
MAX_DEVICES = 200
# devices with a finding of their own, the others are in the summary
MAX_FINDINGS = 20
# readings whose repeated value is a new event of its own (a button pressed
# twice, motion again, the same scene again)
REPEAT_MEANS_SOMETHING = re.compile(
    r"^(state|action|.*_action|click|button.*|press.*|key|event|scene|"
    r"motion|occupancy|presence|alarm|ring.*|doorbell|trigger|cmd|command|"
    r"last_?cmd)$",
    re.IGNORECASE,
)
# readings which are different in nearly every message without the device having
# changed: time of the message and signal strength
MESSAGE_READINGS = ("last_seen", "elapsed", "linkquality")
# events per hour of these readings from which a device is listed
MIN_MESSAGES_PER_HOUR = 60
# FHEM: all readings only send events on changes
ALL_ON_CHANGE = ".*"
# not devices of the home
SKIP_TYPES = {
    "DOIF",
    "notify",
    "at",
    "watchdog",
    "FileLog",
    "DbLog",
    "FHEMWEB",
    "telnet",
    "Global",
    "eventTypes",
    "SVG",
    "readingsGroup",
    "readingsProxy",
    "BindingsIo",
    "fhempy",
    "PythonModule",
    "PythonBinding",
    "fhempyServer",
}
# get the events but only show or pass them on, a repeated value changes
# nothing there
IGNORED_USERS = {
    "FHEMWEB",
    "telnet",
    "Global",
    "eventTypes",
    "autocreate",
    "BindingsIo",
    "fhempy",
    "SVG",
    "weblink",
    "FLOORPLAN",
    "readingsGroup",
    "InfoPanel",
}
# write every event to a log: afterwards only changes are written
LOG_USERS = {"FileLog", "DbLog", "LogProxy", "logProxy"}
# DOIF: [device] without reading is the reading state
STATE_ONLY_USERS = {"DOIF"}

_REGEX_CHARS = re.compile(r"[.*+?|()\[\]{}^$\\]")
_ESCAPE = re.compile(r"([^A-Za-z0-9_])")

TEXTS = {
    "DE": {
        "summary": "{n} Geräte schicken oft denselben Wert noch einmal "
        "(≈ {e} Events/Stunde, {p} % aller Events)",
        "summary_help": "Jedes Event geht an alle DOIF, notify, Logs und Module, "
        "auch wenn sich nichts geändert hat. Mit event-on-change-reading kommt "
        "ein Event nur noch bei einer Änderung, Wert und Zeitstempel des Readings "
        "bleiben aktuell. Readings, die eine Regel verwendet, werden nicht "
        "umgestellt. Danach „Jetzt speichern“.",
        "device": "{d}: ≈ {e} Events/Stunde ohne Änderung",
        "device_help": "event-on-change-reading für {r}. Wert und Zeitstempel "
        "bleiben aktuell, nur das Event ohne Änderung fällt weg.",
        "device_risky": "Nicht umgestellt, weil verwendet: {r}. Bitte selbst "
        "prüfen, ob die Regel auch ohne wiederholte Events richtig arbeitet.",
        "device_none": "Alle Readings werden von Regeln verwendet: {r}. Bitte "
        "selbst prüfen.",
        "logged": "Wird geloggt ({l}): danach nur noch Änderungen im Log.",
        "listens": "Hört auf alle Events: {l}.",
        "reading": "{r}: {e}/h, {s} % gleich",
        "used_by": " (verwendet in {u})",
        "more": "… und {n} weitere Geräte",
        "done": "Event-Diät aktiv für {n} Geräte",
        "done_help": "Bei diesen Geräten kommen Events nur noch bei Änderungen, "
        "die etwas sagen: {l}. Rückgängig stellt die alten Attribute wieder her.",
        "measured": "Gezählt in den letzten {h} Stunden (Stand {t}).",
        "messages": "{n} Geräte senden trotz event-on-change-reading bei jeder "
        "Nachricht Events",
        "messages_help": "{r} ändern sich mit jeder Nachricht, deshalb hilft "
        "„event-on-change-reading .*“ dort nicht. Danach werden diese Werte "
        "weiter aktualisiert, lösen aber kein Event mehr aus. Alles andere "
        "meldet sich wie bisher bei jeder Änderung. Danach „Jetzt speichern“.",
        "message": "{d}: ≈ {e} Events/Stunde nur durch {r}",
        "message_help": "{r} ändern sich mit jeder Nachricht, deshalb hilft "
        "„event-on-change-reading .*“ hier nicht. Keine Regel verwendet sie. Neu "
        "ist {a}: die Werte werden weiter aktualisiert, lösen aber kein Event "
        "mehr aus. Alles andere bleibt, wie es ist.",
        "message_logged": "Fehlt danach im Log: {l}.",
    },
    "EN": {
        "summary": "{n} devices often send the same value again "
        "(≈ {e} events/hour, {p} % of all events)",
        "summary_help": "Every event goes to all DOIF, notify, logs and modules, "
        "also when nothing changed. With event-on-change-reading an event only "
        "comes when the value changes, value and time of the reading stay up to "
        "date. Readings used by a rule are not changed. Save afterwards.",
        "device": "{d}: ≈ {e} events/hour without change",
        "device_help": "event-on-change-reading for {r}. Value and time stay up "
        "to date, only the event without change is left out.",
        "device_risky": "Not changed because used: {r}. Please check whether "
        "the rule also works without repeated events.",
        "device_none": "All readings are used by rules: {r}. Please check " "yourself.",
        "logged": "Logged ({l}): afterwards only changes are logged.",
        "listens": "Listens to all events: {l}.",
        "reading": "{r}: {e}/h, {s} % same",
        "used_by": " (used in {u})",
        "more": "… and {n} more devices",
        "done": "Event diet active for {n} devices",
        "done_help": "These devices only send events on changes that matter: "
        "{l}. Undo restores the old attributes.",
        "measured": "Counted in the last {h} hours (as of {t}).",
        "messages": "{n} devices send events with every message despite "
        "event-on-change-reading",
        "messages_help": "{r} change with every message, so "
        "“event-on-change-reading .*” doesn't help there. Afterwards these "
        "values are still updated but create no events any more. Everything "
        "else is reported on every change as before. Save afterwards.",
        "message": "{d}: ≈ {e} events/hour only because of {r}",
        "message_help": "{r} change with every message, so "
        "“event-on-change-reading .*” doesn't help here. No rule uses them. New "
        "is {a}: the values are still updated but create no events any more. "
        "Everything else stays as it is.",
        "message_logged": "Missing in the log afterwards: {l}.",
    },
}


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def number(value, lang):
    value = int(round(value))
    return f"{value:,}".replace(",", "." if lang == "DE" else ",")


# --- what was counted ----------------------------------------------------------


def candidates(stats, infos=None):
    """FHEM's counts -> devices which could leave out repeated events, the
    ones which save most first:
    [{"name", "per_hour", "repeated_per_hour", "readings": {reading:
    [per_hour, repeated_per_hour]}}]"""
    seconds = float((stats or {}).get("seconds") or 0)
    if seconds < 60:
        return []
    factor = 3600.0 / seconds
    infos = infos or {}
    result = []
    for name, readings in ((stats or {}).get("devices") or {}).items():
        info = infos.get(name) or {}
        if info.get("TYPE") in SKIP_TYPES or info.get("TOOL"):
            continue
        offered = {}
        for reading, counts in (readings or {}).items():
            try:
                events, repeated = int(counts[0]), int(counts[1])
            except (TypeError, ValueError, IndexError):
                continue
            if REPEAT_MEANS_SOMETHING.match(reading) or not events:
                continue
            if repeated * factor < MIN_REPEATED_PER_HOUR:
                continue
            if repeated / events < MIN_SHARE:
                continue
            offered[reading] = [events * factor, repeated * factor]
        saved = sum(r[1] for r in offered.values())
        if saved < MIN_DEVICE_PER_HOUR:
            continue
        result.append(
            {
                "name": name,
                "repeated_per_hour": saved,
                "readings": dict(sorted(offered.items())),
            }
        )
    result.sort(key=lambda c: (-c["repeated_per_hour"], c["name"].lower()))
    return result


def total_per_hour(stats):
    seconds = float((stats or {}).get("seconds") or 0)
    if seconds <= 0:
        return 0
    events = sum(
        int(c[0])
        for readings in ((stats or {}).get("devices") or {}).values()
        for c in (readings or {}).values()
        if isinstance(c, (list, tuple)) and c
    )
    return events * 3600.0 / seconds


def message_candidates(stats, infos=None):
    """[{"name", "readings": {reading: events per hour}}]: devices whose
    MESSAGE_READINGS create many events with a new value, most first"""
    seconds = float((stats or {}).get("seconds") or 0)
    if seconds < 60:
        return []
    factor = 3600.0 / seconds
    result = []
    for name, readings in ((stats or {}).get("devices") or {}).items():
        info = (infos or {}).get(name) or {}
        if info.get("TYPE") in SKIP_TYPES or info.get("TOOL"):
            continue
        found = {
            r: readings[r][0] * factor
            for r in MESSAGE_READINGS
            if r in readings and readings[r][1] < readings[r][0] / 2
        }
        if sum(found.values()) >= MIN_MESSAGES_PER_HOUR:
            result.append({"name": name, "readings": found})
    result.sort(key=lambda c: (-sum(c["readings"].values()), c["name"].lower()))
    return result


# --- who uses the events --------------------------------------------------------


def perl_regex(pattern):
    """a Perl regexp of FHEM as Python regexp, None if Python can't read it"""
    try:
        return re.compile(str(pattern))
    except re.error:
        return None


def mentions(definition, device):
    """what a definition names of the device: the reading or regexp after
    device: , None for the device without reading"""
    pattern = r"(?<![\w.\-])" + re.escape(device) + r"(?![\w\-]|\.\w)"
    for match in re.finditer(pattern, definition or ""):
        rest = definition[match.end() :]
        if rest.startswith(":"):
            token = re.match(r':"?([^\s\]"\[,;:)]*)', rest).group(1)
            yield token if token else None
        else:
            yield None


def _token_matches(token, reading, value):
    if token is None:
        return True
    if token == reading:
        return True
    if not _REGEX_CHARS.search(token):
        return False
    compiled = perl_regex(token)
    if compiled is None:
        return True
    return bool(compiled.fullmatch(reading) or compiled.search(f"{reading}: {value}"))


def _regexp_matches(regexps, device, reading, value):
    """notify, FileLog, DbLog: an event matches if ^re$ matches the device or
    device:event. None if no regexp could be read."""
    readable = False
    for pattern in regexps:
        compiled = perl_regex(pattern)
        if compiled is None:
            continue
        readable = True
        if compiled.fullmatch(device) or compiled.fullmatch(
            f"{device}:{reading}: {value}"
        ):
            return True
    return False if readable else None


def uses_reading(user, device, reading, value):
    """whether user (from fhempy_eventUsers) reacts on events of the reading"""
    type_ = user.get("TYPE", "")
    regexps = [v for v in (user.get("REGEXP") or {}).values() if v]
    if regexps:
        matched = _regexp_matches(regexps, device, reading, value)
        # a regexp Python can't read: better not change anything
        return True if matched is None else matched
    tokens = list(mentions(str(user.get("DEF") or ""), device))
    if not tokens:
        # FHEM calls it for this device without it naming the device: it
        # listens to the device on purpose (NOTIFYDEV) or to everything
        return bool(user.get("NOTIFYDEV"))
    for token in tokens:
        if token is None and type_ in STATE_ONLY_USERS:
            if reading == "state":
                return True
            continue
        if _token_matches(token, reading, value):
            return True
    return False


def check_device(data, readings, users_map=None):
    """data: the device from fhempy_eventUsers, users_map: its users,
    readings: offered ones ->
    {"safe": [...], "risky": {reading: [user names]}, "logged": [...],
    "listens": [...]}"""
    device = data.get("NAME", "")
    values = data.get("readings") or {}
    safe, risky, logged, listens = [], {}, set(), set()
    for reading in readings:
        value = values.get(reading, "")
        users = []
        for user in _users(data, users_map):
            type_ = user.get("TYPE", "")
            if type_ in IGNORED_USERS:
                continue
            if type_ in LOG_USERS:
                if uses_reading(user, device, reading, value):
                    logged.add(user["NAME"])
                continue
            if uses_reading(user, device, reading, value):
                users.append(user["NAME"])
            elif not user.get("NOTIFYDEV") and not list(
                mentions(str(user.get("DEF") or ""), device)
            ):
                listens.add(user["NAME"])
        if users:
            risky[reading] = sorted(set(users))
        else:
            safe.append(reading)
    return {
        "safe": safe,
        "risky": risky,
        "logged": sorted(logged),
        "listens": sorted(listens),
    }


def _users(data, users_map):
    for user in data.get("users") or []:
        if isinstance(user, dict):
            yield user
        elif users_map and user in users_map:
            yield users_map[user]


# --- counts of the last 24 hours ------------------------------------------------


def add_bucket(buckets, stats, now):
    """stores what FHEM counted since the last time, keeps KEEP_SECONDS"""
    seconds = float((stats or {}).get("seconds") or 0)
    if seconds > 0:
        buckets.append(
            {
                "end": now.isoformat(timespec="seconds"),
                "seconds": seconds,
                "devices": (stats or {}).get("devices") or {},
                "bursts": (stats or {}).get("bursts") or {},
            }
        )
    limit = now - datetime.timedelta(seconds=KEEP_SECONDS)
    buckets[:] = [
        b for b in buckets if datetime.datetime.fromisoformat(b["end"]) > limit
    ]
    return buckets


def _add_events(devices, bucket):
    for name, readings in (bucket.get("devices") or {}).items():
        target = devices.setdefault(name, {})
        for reading, counts in (readings or {}).items():
            try:
                events, repeated = int(counts[0]), int(counts[1])
            except (TypeError, ValueError, IndexError):
                continue
            entry = target.setdefault(reading, [0, 0])
            entry[0] += events
            entry[1] += repeated


def _add_bursts(bursts, bucket):
    for name, burst in (bucket.get("bursts") or {}).items():
        total = bursts.setdefault(name, {"bursts": 0, "events": 0, "intervals": {}})
        total["bursts"] += int(burst.get("bursts") or 0)
        total["events"] += int(burst.get("events") or 0)
        for interval, count in (burst.get("intervals") or {}).items():
            before = total["intervals"].get(interval, 0)
            total["intervals"][interval] = before + int(count)


def aggregate(buckets, current=None):
    """the counts of all buckets (and what FHEM counted since) as one"""
    devices = {}
    bursts = {}
    seconds = 0.0
    for bucket in list(buckets or []) + ([current] if current else []):
        seconds += float(bucket.get("seconds") or 0)
        _add_events(devices, bucket)
        _add_bursts(bursts, bucket)
    return {"seconds": seconds, "devices": devices, "bursts": bursts}


def checked_devices(found, checked):
    """candidates with what check_device found out about their readings"""
    devices = []
    for c in found:
        result = checked.get(c["name"])
        if result is None:
            continue
        offered = set(c["readings"])
        devices.append(
            dict(
                c,
                safe=[r for r in result["safe"] if r in offered],
                risky={r: u for r, u in result["risky"].items() if r in offered},
                logged=result["logged"],
                listens=result["listens"],
            )
        )
    return devices


def message_plans(noisy, data):
    """message_candidates whose attribute can leave the readings out"""
    result = []
    for c in noisy:
        device = data["devices"].get(c["name"])
        plan = device and plan_messages(device, data["users"])
        if plan:
            result.append(dict(plan, name=c["name"], rates=c["readings"]))
    return result


def top_readings(counts, limit=TOP):
    """[(device, reading, events, repeated)] with the most events first"""
    rows = [
        (name, reading, c[0], c[1])
        for name, readings in (counts.get("devices") or {}).items()
        for reading, c in readings.items()
    ]
    rows.sort(key=lambda r: (-r[2], r[0].lower(), r[1]))
    return rows[:limit]


def reading_status(name, reading, events, repeated, factor, checked, applied):
    """what the top list says about a reading: applied, safe (can be left
    out), used (by rules), repeat (a repeated value means something), ok"""
    old = (applied or {}).get(name)
    if old and reading in old.get("readings", []):
        return "applied", []
    if REPEAT_MEANS_SOMETHING.match(reading):
        return "repeat", []
    check = (checked or {}).get(name) or {}
    if reading in check.get("risky", {}):
        return "used", check["risky"][reading]
    if (
        events
        and repeated * factor >= MIN_REPEATED_PER_HOUR
        and repeated / events >= MIN_SHARE
        and reading in check.get("safe", [])
    ):
        return "safe", []
    return "ok", []


# --- attributes -----------------------------------------------------------------


def split_attr(value):
    return [v for v in str(value or "").split(",") if v.strip()]


def _forced(eour, reading):
    """event-on-update-reading creates an event for the reading anyway"""
    for item in split_attr(eour):
        compiled = perl_regex(item)
        if compiled is None or compiled.fullmatch(reading):
            return True
    return False


def plan_attrs(eocr, eour, readings):
    """new (event-on-change-reading, event-on-update-reading) to leave out
    the repeated events of readings while all other readings send events as
    before, None if nothing can be left out. FHEM: once
    event-on-change-reading is set, readings in neither attribute send no
    events at all."""
    readings = [r for r in readings if not _forced(eour, r)]
    if not readings:
        return None
    escaped = [_ESCAPE.sub(r"\\\1", r) for r in readings]
    new_eocr = ",".join(split_attr(eocr) + escaped)
    new_eour = str(eour or "")
    if not split_attr(eocr):
        # all other readings: every event as before
        others = "(?!(?:" + "|".join(escaped) + ")$).*"
        new_eour = ",".join(split_attr(eour) + [others])
    return new_eocr, new_eour


def plan_messages(data, users_map):
    """data: the device from fhempy_eventUsers -> {"eocr": new
    event-on-change-reading without MESSAGE_READINGS, "readings", "logged"},
    None if the attribute isn't .* or rules use the readings. Without the
    attribute every reading creates events anyway, that is the event diet."""
    items = split_attr(data.get("eocr"))
    if ALL_ON_CHANGE not in items:
        return None
    present = [r for r in MESSAGE_READINGS if r in (data.get("readings") or {})]
    checked = check_device(data, present, users_map)
    named = set()
    for user in _users(data, users_map):
        # a log which asks for the reading wants it
        if user.get("TYPE") in LOG_USERS:
            source = f"{user.get('DEF')} {user.get('REGEXP')}"
            named.update(r for r in present if r in source)
    readings = [
        r
        for r in checked["safe"]
        if r not in named and not _forced(data.get("eour"), r) and r not in items
    ]
    if not readings:
        return None
    others = "(?!" + "|".join(f"{r}$" for r in readings) + ").*"
    return {
        "eocr": ",".join(others if i == ALL_ON_CHANGE else i for i in items),
        "readings": readings,
        "logged": checked["logged"],
    }


# --- findings -------------------------------------------------------------------


def _label(name, infos):
    info = (infos or {}).get(name) or {}
    return info.get("alias") or name


def _link(name, infos):
    info = (infos or {}).get(name) or {}
    return {
        "name": name,
        "label": info.get("alias") or name,
        "type": str(info.get("TYPE") or ""),
    }


def findings(report, applied, lang, infos=None):
    """report: result of the last counting (doctor.measure_events), applied:
    {device: old attributes} -> findings of the doctor"""
    result = []
    devices = [
        d for d in (report or {}).get("devices", []) if d["name"] not in (applied or {})
    ]
    if devices:
        total = float(report.get("total_per_hour") or 0)
        saved = sum(d["repeated_per_hour"] for d in devices)
        share = int(round(100 * saved / total)) if total else 0
        measured = str(report.get("measured") or "")
        hours = max(1, int(round(float(report.get("seconds") or 0) / 3600)))
        lines = [text(lang, "measured", t=measured[:16].replace("T", " "), h=hours)]
        for d in devices[MAX_FINDINGS:]:
            lines.append(
                f"{_label(d['name'], infos)}: {number(d['repeated_per_hour'], lang)}/h"
            )
        safe = any(d["safe"] for d in devices)
        result.append(
            {
                "id": "events",
                "level": "info",
                "kind": "events",
                "title": text(
                    lang, "summary", n=len(devices), e=number(saved, lang), p=share
                ),
                "detail": "\n".join(lines),
                "help": text(lang, "summary_help"),
                "fixes": ([{"fix": "events:all", "label": "eventsAll"}] if safe else [])
                + [{"fix": "events_measure", "label": "eventsMeasure"}],
                "links": [_link(d["name"], infos) for d in devices[:MAX_FINDINGS]],
            }
        )
        for d in devices[:MAX_FINDINGS]:
            result.append(device_finding(d, lang, infos))
    if applied:
        names = sorted(applied, key=str.lower)
        result.append(
            {
                "id": "events_done",
                "level": "info",
                "kind": "events",
                "title": text(lang, "done", n=len(names)),
                "detail": "",
                "help": text(
                    lang, "done_help", l=", ".join(_label(n, infos) for n in names)
                ),
                "fixes": [{"fix": "events_undo:all", "label": "eventsUndoAll"}],
                "links": [_link(n, infos) for n in names],
            }
        )
    return result


def message_devices(report, applied, covered):
    """devices of the report whose readings create events for nothing, without
    the readings which are taken care of elsewhere (covered)"""
    result = []
    for d in (report or {}).get("messages", []):
        if d["name"] in (applied or {}):
            continue
        rates = {
            r: e
            for r, e in d["rates"].items()
            if r in d["readings"] and r not in covered
        }
        if sum(rates.values()) >= MIN_MESSAGES_PER_HOUR:
            result.append(dict(d, rates=rates))
    return result


def message_findings(devices, lang, infos=None):
    """devices: message_devices()"""
    result = []
    if len(devices) > 1:
        names = dict.fromkeys(r for d in devices for r in d["readings"])
        lines = [
            f"{_label(d['name'], infos)}: {number(sum(d['rates'].values()), lang)}/h"
            for d in devices[MAX_FINDINGS:]
        ]
        result.append(
            {
                "id": "messages",
                "level": "info",
                "kind": "events",
                "title": text(lang, "messages", n=len(devices)),
                "detail": "\n".join(lines),
                "help": text(lang, "messages_help", r=", ".join(names)),
                "fixes": [{"fix": "messages:all", "label": "messagesAll"}],
                "links": [_link(d["name"], infos) for d in devices[:MAX_FINDINGS]],
            }
        )
    for d in devices[:MAX_FINDINGS]:
        name = d["name"]
        help_ = text(lang, "message_help", r=", ".join(d["readings"]), a=d["eocr"])
        if d["logged"]:
            help_ += " " + text(lang, "message_logged", l=", ".join(d["logged"]))
        result.append(
            {
                "id": f"messages:{name}",
                "level": "info",
                "kind": "events",
                "device": name,
                "title": text(
                    lang,
                    "message",
                    d=_label(name, infos),
                    e=number(sum(d["rates"].values()), lang),
                    r=", ".join(d["rates"]),
                ),
                "detail": "",
                "help": help_,
                "fixes": [
                    {"fix": f"messages:{name}", "label": "messages"},
                    {"open": name},
                ],
                "links": [_link(name, infos)],
            }
        )
    return result


def device_finding(d, lang, infos):
    name = d["name"]
    lines = []
    for reading, (per_hour, repeated) in d["readings"].items():
        share = int(round(100 * repeated / per_hour)) if per_hour else 0
        line = text(lang, "reading", r=reading, e=number(per_hour, lang), s=share)
        if reading in d["risky"]:
            line += text(lang, "used_by", u=", ".join(d["risky"][reading]))
        lines.append(line)
    if d["logged"]:
        lines.append(text(lang, "logged", l=", ".join(d["logged"])))
    if d["listens"]:
        lines.append(text(lang, "listens", l=", ".join(d["listens"])))
    if d["safe"]:
        help_ = text(lang, "device_help", r=", ".join(d["safe"]))
        if d["risky"]:
            help_ += " " + text(lang, "device_risky", r=", ".join(sorted(d["risky"])))
        fixes = [{"fix": f"events:{name}", "label": "events"}, {"open": name}]
    else:
        help_ = text(lang, "device_none", r=", ".join(sorted(d["risky"])))
        fixes = [{"open": name}]
    links = [_link(name, infos)]
    for users in d["risky"].values():
        links += [_link(u, infos) for u in users if u not in [l["name"] for l in links]]
    return {
        "id": f"events:{name}",
        "level": "info",
        "kind": "events",
        "device": name,
        "title": text(
            lang,
            "device",
            d=_label(name, infos),
            e=number(d["repeated_per_hour"], lang),
        ),
        "detail": "\n".join(lines),
        "help": help_,
        "fixes": fixes,
        "links": links,
    }


def now_text():
    return datetime.datetime.now().isoformat(timespec="seconds")
