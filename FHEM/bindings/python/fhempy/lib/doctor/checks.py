"""What is wrong in a FHEM installation, in plain language. Pure functions,
doctor.py reads FHEM and the log and shows the findings.

A finding is a dict:
    id      stable key (ignore list, fix commands)
    level   error, warning or info
    kind    battery, dead, offline, rule, missing, missing_ref, stale, state,
            log, unsaved, motd, unused, no_data, module,
            disk, memory
    device  device name (if any)
    title   one line, e.g. "Battery of Window Bath low (8 %)"
    detail  what was found (value, log line ...)
    help    what it means and what to do
    fixes   buttons: [{"fix": "save"}, {"open": "device"}, {"log": true},
            {"delete": "device"} ...]
    links   devices the finding is about: [{"name", "label", "type"}], the
            page links them (title, chips)
    used_by rules which use the device (unused devices, before deleting)
"""

import datetime
import hashlib
import re

DEAD_DAYS = 7
# a weather or solar forecast older than this is outdated (the device itself
# may still report, e.g. an error state)
STALE_HOURS = 12
FORECAST_TYPES = {
    "Weather",
    "DWD_OpenData",
    "PROPLANTA",
    "SolarForecast",
    "OPENWEATHER",
}
FORECAST_FHEMPY = {"openmeteo_weather", "geosphere", "google_weather"}
# devices which name other devices in their definition
REF_DEF_TYPES = ("structure", "LightScene", "readingsProxy", "readingsGroup", "SVG")
# attributes which name other devices: IODev of any device, device lists
# (devspec) of fhempy modules like matter_bridge, mcp_server, dashboard
REF_ATTRS = ("IODev", "devices", "hidden_devices")
# a plain device name, anything else (room=x, TYPE=y, regexps) is a devspec
DEVICE_NAME_RE = re.compile(r"^[A-Za-z0-9._]*[A-Za-z0-9_]$")
# devices and rules without any new reading for this many days can be
# deleted from the list
UNUSED_DAYS = 90
BATTERY_LOW = 15
# readings which tell the battery
BATTERY_READINGS = (
    "battery",
    "batteryPercent",
    "batteryLevel",
    "battery_level",
    "batteryState",
    "battery_low",
    "batteryLow",
    "lowBattery",
    "Battery",
)
LOW_WORDS = (
    "low",
    "critical",
    "empty",
    "replace",
    "warn",
    "leer",
    "niedrig",
    "schwach",
)
OK_WORDS = ("ok", "high", "normal", "full", "voll", "good")
# readings which tell whether a device is reachable
REACH_READINGS = {
    "state": ("disconnected", "unreachable", "offline", "dead", "unavailable", "lost"),
    "availability": ("offline", "unavailable"),
    "available": ("false", "0", "no", "offline"),
    "reachable": ("false", "0", "no"),
    "online": ("false", "0", "no"),
    "connection": ("disconnected", "offline", "lost", "error", "auth_error"),
    "Activity": ("dead",),
    "presence": (),
    # text of the last connection problem (core/connection.py), read only
    "connection_error": (),
}
ERROR_STATE_RE = re.compile(r"\b(error|failed|exception|fehler)\b", re.IGNORECASE)
# module types which are no devices in the home, they don't die
NOT_DEVICES = {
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
    "dummy",
    "structure",
    "LightScene",
    "SecurityCheck",
    "msgConfig",
    "RESIDENTS",
    "ROOMMATE",
    "GUEST",
    "Twilight",
    "Astro",
    "Calendar",
    "HMinfo",
    "statistics",
    "HourCounter",
    "fhempyServer",
    "BindingsIo",
    "PythonBinding",
    "CustomReadings",
    "SUNRISE_EL",
    "cmdalias",
    "configDB",
}
RULE_TYPES = ("DOIF", "notify", "at", "watchdog")
# rules which show in readings when they ran (at runs by time, a one-time at
# deletes itself)
UNUSED_RULE_TYPES = ("DOIF", "notify", "watchdog")
# names in log lines which are no device worth a link
NO_LINK = {"global"}

TEXTS = {
    "DE": {
        "battery": "Batterie von {d} schwach ({v})",
        "battery_help": "Batterie bald tauschen, sonst meldet das Gerät nichts mehr.",
        "dead": "{d} meldet sich seit {n} Tagen nicht",
        "dead_help": "Batterie leer, außer Reichweite, abgelernt oder entfernt? Wenn es das Gerät nicht mehr gibt, kann es gelöscht werden.",
        "offline": "{d} ist nicht erreichbar ({r}: {v})",
        "offline_help": "Strom, WLAN oder Funk des Geräts prüfen. Kommt es zurück, verschwindet der Hinweis von selbst.",
        "login": "Anmeldung von {d} abgelaufen",
        "login_help": "Der Dienst hat die gespeicherte Anmeldung abgelehnt. Auf der Geräteseite neu anmelden, dann kommen die Daten wieder.",
        "missing": "Regel {d} nutzt {m}, das gibt es nicht",
        "missing_help": "Das Gerät wurde wohl umbenannt oder gelöscht. Die Regel öffnen und das richtige Gerät wählen.",
        "missing_ref": "{d} verweist auf {m}, das es nicht gibt",
        "missing_ref_help": "Das Gerät wurde wohl umbenannt oder gelöscht. Auf der Geräteseite die Definition oder das genannte Attribut korrigieren, oder es hier löschen, wenn es nicht mehr gebraucht wird.",
        "stale": "Vorhersage von {d} ist {n} Stunden alt",
        "stale_help": "Der Dienst liefert keine neuen Daten mehr. Internetverbindung, API-Schlüssel oder Abfragelimit prüfen, auf der Geräteseite steht meist der Grund. Regeln mit dieser Vorhersage arbeiten mit alten Werten.",
        "module": "Python-Umgebung von {m} wird nicht mehr gebraucht ({s})",
        "module_help": "Für diese fhempy-Module gibt es kein Gerät mehr. Ihre eigene Python-Umgebung belegt {s} Speicher. Entfernen gibt den Platz frei; wird das Modul wieder genutzt, legt fhempy sie von selbst neu an.",
        "rule": "Regel {d} hat einen Fehler",
        "rule_help": "Die Regel läuft nicht so wie gedacht. Im Automations-Editor zeigt die Code-Ansicht die Stelle.",
        "state": "{d} meldet einen Fehler",
        "state_help": "Das Gerät oder Modul meldet selbst einen Fehler, Details auf der Geräteseite.",
        "unsaved": "{n} Änderungen sind nicht gespeichert",
        "unsaved_help": "Ohne Speichern sind sie nach einem Neustart von FHEM weg.",
        "motd": "FHEM meldet einen Sicherheitshinweis",
        "motd_help": "FHEM prüft beim Start, ob der Zugang geschützt ist. Den Hinweis lesen und z. B. ein Passwort setzen (allowed).",
        "log": "{n}× im Log: {m}",
        "unused": "{d} seit {n} ungenutzt",
        "unused_help": "Keine neue Meldung seit {t}. Wenn es das Gerät nicht mehr gibt, kann es hier gelöscht werden.",
        "unused_rule": "Regel {d} hat seit {n} nichts getan",
        "unused_rule_help": "Die Regel wurde seit {t} nicht mehr ausgelöst. Wird sie nicht mehr gebraucht, kann sie hier gelöscht werden.",
        "unused_offline": "{d} seit {n} nicht erreichbar",
        "unused_offline_help": "Nicht erreichbar und keine anderen Werte seit {t}. Wenn es das Gerät nicht mehr gibt, kann es hier gelöscht werden.",
        "unused_off": "{d} ist seit {n} deaktiviert",
        "disk": "Speicherplatz wird knapp: nur noch {f} frei auf {p}",
        "disk_detail": "{f} von {t} frei. Größte Ordner bei FHEM:",
        "disk_help": "Ist der Speicher voll, kann FHEM weder Konfiguration noch Werte speichern. Alte Logdateien und Backups löschen (attr nrarchive bei FileLogs), Details zeigen die größten Ordner.",
        "memory": "Arbeitsspeicher wird knapp: nur noch {f} von {t} frei",
        "memory_help": "Seit mindestens 10 Minuten ist kaum Arbeitsspeicher frei. FHEM wird dadurch langsam, im schlimmsten Fall beendet das System FHEM oder fhempy. Details zeigen die größten Programme, oft hilft ein Neustart des größten.",
        "quiet_log": "FileLog {d} schreibt seit {n} nichts mehr",
        "quiet_log_help": "Letzter Eintrag am {t}. Das geloggte Gerät gibt es wohl nicht mehr oder es heißt anders. Wird das Log nicht mehr gebraucht, kann es hier gelöscht werden, die Logdateien bleiben erhalten.",
        "empty_log": "FileLog {d} hat noch nie etwas geschrieben",
        "empty_log_help": "Die Logdateien sind seit {t} leer. Der reguläre Ausdruck passt wohl zu keinem Gerät. Wird das Log nicht gebraucht, kann es hier gelöscht werden.",
        "no_data": "Plot {d} hat keine Daten",
        "no_data_help": "In den Logdateien steht im angezeigten Zeitraum kein Wert für diesen Plot. Wurde das Gerät umbenannt, im Plot-Editor den Namen anpassen. Wird der Plot nicht mehr gebraucht, kann er hier gelöscht werden.",
        "unused_off_help": "Deaktiviert und seit {t} unverändert. Wird es nicht mehr gebraucht, kann es hier gelöscht werden.",
    },
    "EN": {
        "battery": "Battery of {d} low ({v})",
        "battery_help": "Replace the battery soon, otherwise the device stops reporting.",
        "dead": "{d} hasn't reported for {n} days",
        "dead_help": "Battery empty, out of range, unpaired or removed? If the device is gone, it can be deleted.",
        "offline": "{d} is not reachable ({r}: {v})",
        "offline_help": "Check power, Wi-Fi or radio of the device. When it comes back, this goes away on its own.",
        "login": "Login of {d} expired",
        "login_help": "The service refused the stored login. Log in again on the device page, then the data comes back.",
        "missing": "Rule {d} uses {m}, which doesn't exist",
        "missing_help": "The device was probably renamed or deleted. Open the rule and choose the right device.",
        "missing_ref": "{d} refers to {m}, which doesn't exist",
        "missing_ref_help": "The device was probably renamed or deleted. Correct the definition or the named attribute on the device page, or delete it here if it isn't needed any more.",
        "stale": "Forecast of {d} is {n} hours old",
        "stale_help": "The service doesn't deliver new data. Check the internet connection, API key or request limit, the device page mostly tells why. Rules using this forecast work with old values.",
        "module": "Python environment of {m} is no longer needed ({s})",
        "module_help": "There is no device of these fhempy modules any more. Their own Python environment takes {s} of storage. Removing it frees the space; when the module is used again, fhempy creates it again by itself.",
        "rule": "Rule {d} has an error",
        "rule_help": "The rule doesn't work as intended. The code view of the Automations editor shows where.",
        "state": "{d} reports an error",
        "state_help": "The device or module reports an error itself, details on the device page.",
        "unsaved": "{n} changes are not saved",
        "unsaved_help": "Without saving they are lost when FHEM restarts.",
        "motd": "FHEM shows a security notice",
        "motd_help": "FHEM checks at startup whether access is protected. Read the notice and e.g. set a password (allowed).",
        "log": "{n}× in the log: {m}",
        "unused": "{d} unused for {n}",
        "unused_help": "No new reading since {t}. If the device is gone, it can be deleted here.",
        "unused_rule": "Rule {d} hasn't done anything for {n}",
        "unused_rule_help": "The rule hasn't been triggered since {t}. If it isn't needed any more, it can be deleted here.",
        "unused_offline": "{d} unreachable for {n}",
        "unused_offline_help": "Unreachable and no other values since {t}. If the device is gone, it can be deleted here.",
        "unused_off": "{d} has been disabled for {n}",
        "disk": "Storage runs low: only {f} left on {p}",
        "disk_detail": "{f} of {t} free. Biggest folders of FHEM:",
        "disk_help": "When the storage is full, FHEM can save neither its configuration nor values. Delete old log files and backups (attr nrarchive of FileLogs), the details show the biggest folders.",
        "memory": "Memory runs low: only {f} of {t} left",
        "memory_help": "There has been hardly any free memory for at least 10 minutes. This makes FHEM slow, in the worst case the system stops FHEM or fhempy. The details show the biggest programs, restarting the biggest often helps.",
        "quiet_log": "FileLog {d} hasn't written anything for {n}",
        "quiet_log_help": "Last entry on {t}. The logged device probably doesn't exist any more or has another name. If the log isn't needed any more, it can be deleted here, the log files are kept.",
        "empty_log": "FileLog {d} has never written anything",
        "empty_log_help": "The log files are empty since {t}. The regular expression probably matches no device. If the log isn't needed, it can be deleted here.",
        "no_data": "Plot {d} has no data",
        "no_data_help": "The log files hold no value for this plot in the period it shows. If the device was renamed, change the name in the plot editor. If the plot isn't needed any more, it can be deleted here.",
        "unused_off_help": "Disabled and unchanged since {t}. If it isn't needed any more, it can be deleted here.",
    },
}

# known log messages: (regexp, DE, EN)
LOG_EXPLAINED = (
    (
        r"Cannot load module (\S+)",
        "Das FHEM-Modul {0} kann nicht geladen werden, meist fehlt ein Perl-Paket (steht in der Zeile davor im Log).",
        "The FHEM module {0} can't be loaded, mostly a Perl package is missing (see the line before in the log).",
    ),
    (
        r"Please define (\S+) first",
        "Etwas verweist auf {0}, das es nicht gibt (z. B. gelöschtes Gerät in einem notify, DOIF oder einer Konfiguration).",
        "Something refers to {0}, which doesn't exist (e.g. a deleted device in a notify, DOIF or configuration).",
    ),
    (
        r"Undefined subroutine &main::(\w+)",
        "Die Perl-Funktion {0} fehlt, z. B. in 99_myUtils.pm gelöscht oder umbenannt.",
        "The Perl function {0} is missing, e.g. deleted or renamed in 99_myUtils.pm.",
    ),
    (
        r"Unknown command (\S+)",
        "FHEM kennt den Befehl {0} nicht: Tippfehler in einer Regel oder ein fehlendes Modul.",
        "FHEM doesn't know the command {0}: a typo in a rule or a missing module.",
    ),
    (
        r"Unknown argument (\S+)",
        "Ein set-Befehl, den das Gerät nicht kennt: meist Tippfehler in einer Regel.",
        "A set command the device doesn't know: mostly a typo in a rule.",
    ),
    (
        r"(?:Connection refused|No route to host|timed out|Timeout|Network is unreachable|connect to .* failed)",
        "Ein Gerät oder Dienst im Netz antwortet nicht: ausgeschaltet, andere IP-Adresse oder Netzwerkproblem.",
        "A device or service in the network doesn't answer: switched off, other IP address or network problem.",
    ),
    (
        r"PERL WARNING",
        "Eine Perl-Warnung, meist aus eigenem Code (99_myUtils, DOIF, notify, userReadings). Die Zeile nennt die Stelle.",
        "A Perl warning, mostly from own code (99_myUtils, DOIF, notify, userReadings). The line tells where.",
    ),
    (
        r"syntax error",
        "Ein Syntaxfehler in Perl-Code, z. B. in einem DOIF, notify oder userReadings.",
        "A syntax error in Perl code, e.g. in a DOIF, notify or userReadings.",
    ),
    (
        r"(?:Permission denied|No such file or directory)",
        "Eine Datei fehlt oder FHEM darf sie nicht lesen oder schreiben (Rechte des Benutzers fhem).",
        "A file is missing or FHEM may not read or write it (permissions of the user fhem).",
    ),
)

LOG_LINE_RE = re.compile(
    r"^(\d{4}[.-]\d{2}[.-]\d{2} \d{2}:\d{2}:\d{2}(?:\.\d+)?) ([0-2]): (.*)$"
)


# FHEM logs these with level 0 or 1 although nothing is wrong
LOG_HARMLESS_RE = re.compile(
    r"^(?:Including |Featurelevel|Server started|Server shutdown|"
    r"Messages collected while initializing|MKDIR |configfile|statefile|"
    r"Start of logfile|Restarting|SecurityCheck:|define .* already defined)"
    r"|reappeared"
)
# level 1 messages which are rather warnings: Perl warnings, connections
# which drop and come back
LOG_WARNING_RE = re.compile(
    r"^PERL WARNING|disconnected, waiting to reappear|Can't connect to|"
    r"ERROR during connection setup|Connection refused|timed out",
    re.IGNORECASE,
)


def log_level(level, message):
    """level of a log line for the doctor: None (harmless), 1 error,
    2 warning. Level 0 is start and stop of FHEM."""
    if level == 0 or LOG_HARMLESS_RE.search(message):
        return None
    if level == 1 and LOG_WARNING_RE.search(message):
        return 2
    return level


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def label(info):
    return info.get("alias") or info.get("NAME", "")


def is_device(info):
    return info.get("TYPE") not in NOT_DEVICES and not info.get("TOOL")


def parse_time(value):
    try:
        return datetime.datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def battery_low(readings):
    """(reading, value) when a battery reading says low"""
    for name in BATTERY_READINGS:
        if name not in readings:
            continue
        value = str(readings[name]).strip()
        low = value.lower()
        number = re.match(r"^(\d+(?:\.\d+)?)\s*%?$", value)
        if number:
            percent = float(number.group(1))
            if name in ("battery_low", "batteryLow", "lowBattery"):
                if percent >= 1:
                    return name, value
                continue
            # 0-100 %; voltages (2.9, 3.0) are no percentages
            if "." in value and percent < 5:
                continue
            if percent < BATTERY_LOW:
                return name, f"{value} %" if "%" not in value else value
            continue
        if low in ("true", "yes", "on") and name in (
            "battery_low",
            "batteryLow",
            "lowBattery",
        ):
            return name, value
        if any(w in low for w in LOW_WORDS) and not any(low == w for w in OK_WORDS):
            return name, value
    return None


def unreachable(readings):
    for name, values in REACH_READINGS.items():
        value = str(readings.get(name, "")).strip().lower()
        if value and value in values:
            return name, readings[name]
    return None


def link(name, info):
    return {
        "name": name,
        "label": label(info) or name,
        "type": str(info.get("TYPE") or ""),
    }


def _finding(kind, level, name, title, detail, help_, fixes, info=None):
    return {
        "id": f"{kind}:{name}",
        "level": level,
        "kind": kind,
        "device": name,
        "title": title,
        "detail": detail,
        "help": help_,
        "fixes": fixes,
        "links": [link(name, info or {})],
    }


# FHEM device names: letters, digits, . and _ (goodDeviceName)
_NAME = r"[A-Za-z][A-Za-z0-9_.]*"
# DOIF: [dev], [dev:reading], [?dev:reading]
_REF_RE = re.compile(r"\[\??(" + _NAME + r")(?=[:\]])")
# DOIF event triggers: ["dev:event"], ["^dev$:event"], ["dev"]
_EVENT_RE = re.compile(r'\[\??"\^?([A-Za-z][A-Za-z0-9_.]*)\$?(?=[:"])')
# FHEM commands which name devices, at the start of a command (after
# ( { ; , " ' or the start), so words in texts aren't taken for devices;
# set a,b on names two devices
_CMD_RE = re.compile(
    r"(?:^|[;({\"',])\s*(?:set|get|setreading|deletereading|setstate|trigger"
    r"|attr|deleteattr)\s+(" + _NAME + r"(?:," + _NAME + r")*)(?=\s)"
)
# Perl functions in rules: ReadingsVal("dev", ...), AttrVal('dev', ...)
_PERL_RE = re.compile(
    r"\b(?:ReadingsVal|ReadingsNum|ReadingsAge|ReadingsTimestamp|OldReadingsVal"
    r"|AttrVal|AttrNum|InternalVal|InternalNum|Value)\(\s*[\"'](" + _NAME + r")[\"']"
)


def _trigger_devices(regexp):
    """the device of a notify or watchdog trigger when it is a plain name
    (lamp, lamp:on, ^lamp$:on); regexps (.*, a|b, lamp_.*) can't be checked"""
    regexp = regexp.strip()
    if regexp.startswith("(") and regexp.endswith(")"):
        regexp = regexp[1:-1]
    device = regexp.split(":", 1)[0].lstrip("^").rstrip("$")
    return [device] if DEVICE_NAME_RE.match(device) else []


def _rule_parts(info):
    """(trigger devices, text with commands and conditions) of a rule"""
    definition = str(info.get("DEF") or "")
    type_ = info.get("TYPE")
    words = definition.split(None, 3)
    if type_ == "notify":
        # <regexp> <command>
        if len(words) < 2:
            return [], ""
        return _trigger_devices(words[0]), definition.split(None, 1)[1]
    if type_ == "watchdog":
        # <regexp1> <timespec> <regexp2|SAME> <command>
        if len(words) < 4:
            return [], ""
        triggers = _trigger_devices(words[0])
        if words[2] != "SAME":
            triggers += _trigger_devices(words[2])
        return triggers, words[3]
    if type_ == "at":
        # <timespec> <command>
        return [], definition.split(None, 1)[1] if len(words) > 1 else ""
    return [m.group(1) for m in _EVENT_RE.finditer(definition)], definition


def rule_devices(info):
    """devices a rule names: triggers (notify, watchdog, DOIF ["dev:event"]),
    conditions ([dev], [dev:reading], ReadingsVal("dev", ...)) and commands
    (set dev ..., setreading dev ..., set a,b ...)"""
    triggers, body = _rule_parts(info)
    devices = list(triggers)
    devices += [m.group(1) for m in _REF_RE.finditer(body)]
    devices += [m.group(1) for m in _PERL_RE.finditer(body)]
    for match in _CMD_RE.finditer(body):
        devices += match.group(1).split(",")
    found = []
    for device in devices:
        device = device.rstrip(".")
        if device and device not in found:
            found.append(device)
    return found


def missing_devices(info, names):
    """devices a rule reads, waits for or switches which don't exist
    (renamed or deleted)"""
    return [
        d for d in rule_devices(info) if d not in names and not _dot_matches(d, names)
    ]


def _dot_matches(device, names):
    """a trigger like Sensor2.x is a regexp in which . matches any
    character: it is only missing when it matches no device"""
    if "." not in device:
        return False
    pattern = re.compile(device)
    return any(pattern.fullmatch(n) for n in names)


def _names(text_, separators=r"[\s,]+"):
    return [w for w in re.split(separators, text_.strip()) if w]


def def_references(info):
    """devices named in the definition of structure, LightScene,
    readingsProxy, readingsGroup and SVG (only plain names, devspecs and
    regexps can't be checked)"""
    type_ = info.get("TYPE")
    definition = str(info.get("DEF") or "")
    if type_ == "structure":
        # the first word is the type of the structure
        words = _names(definition)[1:]
    elif type_ == "LightScene":
        words = _names(definition)
    elif type_ in ("readingsProxy", "SVG"):
        words = [definition.split(":", 1)[0].strip()]
    elif type_ == "readingsGroup":
        # <header> cells, device:readings, devspecs
        words = [
            w.split(":", 1)[0]
            for w in definition.split()
            if not w.startswith("<") and not w.startswith("{")
        ]
        words = [n for w in words for n in w.split(",")]
    else:
        return []
    return [w for w in words if DEVICE_NAME_RE.match(w)]


def attr_references(info):
    """{attribute: [device names]} of IODev and the device lists of fhempy
    modules"""
    result = {}
    for attr, value in (info.get("refs") or {}).items():
        if attr not in REF_ATTRS:
            continue
        # other FHEM modules may use these names for something else
        if attr != "IODev" and not info.get("FHEMPYTYPE"):
            continue
        names = [n for n in _names(str(value)) if DEVICE_NAME_RE.match(n)]
        if names:
            result[attr] = names
    return result


def missing_ref_finding(name, info, names, lang, infos=None):
    """one finding for a device which names devices that don't exist, it can
    be deleted (e.g. a plot or proxy of a device which is gone)"""
    places = []
    missing = []
    gone = [d for d in def_references(info) if d not in names]
    if gone:
        places.append("DEF: " + ", ".join(gone))
        missing += gone
    for attr, refs in attr_references(info).items():
        gone = [d for d in refs if d not in names and d != name]
        if gone:
            places.append(f"attr {attr}: " + ", ".join(gone))
            missing += [d for d in gone if d not in missing]
    if not missing:
        return None
    found = _finding(
        "missing_ref",
        "warning",
        name,
        text(lang, "missing_ref", d=label(info), m=", ".join(missing[:5])),
        "\n".join(places)[:300],
        text(lang, "missing_ref_help"),
        [{"open": name}, {"delete": name}],
        info,
    )
    infos = infos or {}
    found["used_by"] = [link(r, infos[r]) for r in rules_using(name, infos)]
    return found


def no_data_findings(empty, infos, names, lang):
    """plots without data (plots.py), empty: {name: DEF when it was checked}"""
    found = []
    for name, definition in sorted(empty.items(), key=lambda e: e[0].lower()):
        info = infos.get(name)
        if (
            info is None
            or info.get("DEF") != definition
            or missing_ref_finding(name, info, names, lang)
        ):
            continue
        finding = _finding(
            "no_data",
            "info",
            name,
            text(lang, "no_data", d=label(info)),
            f"DEF: {definition}",
            text(lang, "no_data_help"),
            [{"open": name}, {"delete": name}],
            info,
        )
        finding["used_by"] = [link(r, infos[r]) for r in rules_using(name, infos)]
        found.append(finding)
    return found


def quiet_log_findings(quiet, infos, lang, now=None):
    """FileLogs which write nothing any more (plots.py), quiet: {name: {DEF,
    last, written}}"""
    now = now or datetime.datetime.now()
    found = []
    for name, log in sorted(quiet.items(), key=lambda e: e[0].lower()):
        info = infos.get(name)
        last = parse_time(log["last"])
        if info is None or info.get("DEF") != log["DEF"] or last is None:
            continue
        key = "quiet_log" if log["written"] else "empty_log"
        finding = _finding(
            "no_data",
            "info",
            name,
            text(lang, key, d=label(info), n=period(lang, last, now)),
            f"{log['last']}\nDEF: {log['DEF']}",
            text(lang, key + "_help", t=log["last"][:10]),
            [{"open": name}, {"delete": name}],
            info,
        )
        finding["used_by"] = [
            link(user, infos[user])
            for user in plots_using(name, infos) + rules_using(name, infos)
        ]
        found.append(finding)
    return found


def plots_using(name, infos):
    """plots which show the log"""
    return [
        plot
        for plot, info in sorted(infos.items(), key=lambda i: i[0].lower())
        if info.get("TYPE") == "SVG" and name in def_references(info)
    ]


def is_forecast(info):
    return (
        info.get("TYPE") in FORECAST_TYPES or info.get("FHEMPYTYPE") in FORECAST_FHEMPY
    )


def stale_finding(name, info, lang, now, stale_hours, dead_days):
    """a forecast which wasn't updated for stale_hours (but less than
    dead_days, then the device is quiet altogether)"""
    if not stale_hours or not is_forecast(info):
        return None
    last = parse_time(info.get("last", ""))
    if last is None:
        return None
    age = now - last
    hours = int(age.total_seconds() // 3600)
    if hours < stale_hours or age.days >= dead_days:
        return None
    return _finding(
        "stale",
        "warning",
        name,
        text(lang, "stale", d=label(info), n=hours),
        str(info.get("last", ""))[:19],
        text(lang, "stale_help"),
        [{"open": name}],
        info,
    )


def size_text(size):
    """1.2 GB, 350 MB"""
    if size >= 1024**3:
        return f"{size / 1024**3:.1f} GB"
    return f"{max(1, round(size / 1024**2))} MB"


def module_findings(envs, used_types, lang):
    """envs: [{group, modules, size}] own Python environments of fhempy
    worker groups; those whose modules have no device any more"""
    found = []
    for env in envs:
        modules = env.get("modules") or [env["group"]]
        if any(m in used_types for m in modules):
            continue
        size = size_text(int(env.get("size") or 0))
        names = ", ".join(modules)
        found.append(
            {
                "id": f"module:{env['group']}",
                "level": "info",
                "kind": "module",
                "title": text(lang, "module", m=names, s=size),
                "detail": env.get("path", ""),
                "help": text(lang, "module_help", s=size),
                "fixes": [{"fix": f"remove_env:{env['group']}", "label": "removeEnv"}],
            }
        )
    return found


def rule_findings(name, info, lang, editor, names=None):
    fixes = [{"open": name}]
    if editor and info.get("TYPE") == "DOIF":
        fixes.insert(0, {"editor": editor, "rule": name})
    found = []
    missing = missing_devices(info, names) if names is not None else []
    if missing:
        found.append(
            _finding(
                "missing",
                "error",
                name,
                text(lang, "missing", d=label(info), m=", ".join(missing[:5])),
                str(info.get("DEF") or "")[:300],
                text(lang, "missing_help"),
                fixes,
                info,
            )
        )
    error = str((info.get("readings") or {}).get("error", "")).strip()
    if error:
        found.append(
            _finding(
                "rule",
                "error",
                name,
                text(lang, "rule", d=label(info)),
                error[:300],
                text(lang, "rule_help"),
                fixes,
                info,
            )
        )
    return found


def single_device_findings(name, info, lang, now, dead_days, stale_hours=STALE_HOURS):
    readings = info.get("readings") or {}
    found = []
    opener = [{"open": name}]
    low = battery_low(readings)
    if low:
        found.append(
            _finding(
                "battery",
                "warning",
                name,
                text(lang, "battery", d=label(info), v=low[1]),
                f"{low[0]}: {readings[low[0]]}",
                text(lang, "battery_help"),
                opener,
                info,
            )
        )
    if str(readings.get("connection", "")).strip().lower() == "auth_error":
        found.append(
            _finding(
                "login",
                "error",
                name,
                text(lang, "login", d=label(info)),
                str(readings.get("connection_error", "")),
                text(lang, "login_help"),
                opener,
                info,
            )
        )
        return found
    gone = unreachable(readings)
    if gone:
        found.append(
            _finding(
                "offline",
                "warning",
                name,
                text(lang, "offline", d=label(info), r=gone[0], v=gone[1]),
                "",
                text(lang, "offline_help"),
                opener,
                info,
            )
        )
        return found
    stale = stale_finding(name, info, lang, now, stale_hours, dead_days)
    if stale is not None:
        found.append(stale)
    last = parse_time(info.get("last", ""))
    if last is not None and readings and (now - last).days >= dead_days:
        found.append(
            _finding(
                "dead",
                "warning",
                name,
                text(lang, "dead", d=label(info), n=(now - last).days),
                str(info.get("last", ""))[:19],
                text(lang, "dead_help"),
                opener,
                info,
            )
        )
    state = str(info.get("STATE", ""))
    if ERROR_STATE_RE.search(state):
        found.append(
            _finding(
                "state",
                "warning",
                name,
                text(lang, "state", d=label(info)),
                state[:300],
                text(lang, "state_help"),
                opener,
                info,
            )
        )
    return found


def uses(definition, name):
    """whether a rule definition names the device"""
    pattern = r"(?<![\w.\-])" + re.escape(name) + r"(?![\w\-]|\.\w)"
    return re.search(pattern, definition) is not None


def rules_using(name, infos):
    """rules (DOIF, notify, at, watchdog) which name the device"""
    return [
        rule
        for rule, info in sorted(infos.items(), key=lambda i: i[0].lower())
        if rule != name
        and info.get("TYPE") in RULE_TYPES
        and uses(str(info.get("DEF") or ""), name)
    ]


def can_be_unused(info):
    """devices and rules which can be offered for deleting when nothing
    happened for months (disabled ones too)"""
    if info.get("TOOL") or not info.get("readings"):
        return False
    disabled = str(info.get("disable", "0")) == "1"
    type_ = info.get("TYPE")
    if type_ in UNUSED_RULE_TYPES or (type_ == "at" and disabled):
        return True
    return is_device(info)


def period(lang, last, now):
    """time since last as text (4 Monaten, 4 months), from 2 years on in
    years"""
    months = (now.year - last.year) * 12 + now.month - last.month
    if now.day < last.day:
        months -= 1
    months = max(1, months)
    de = lang == "DE"
    if months >= 24:
        years = months // 12
        return f"{years} Jahren" if de else f"{years} years"
    if months == 1:
        return "einem Monat" if de else "a month"
    return f"{months} Monaten" if de else f"{months} months"


def unused_finding(name, info, lang, now, unused_days, infos, editor=""):
    """a device or rule without any new reading for unused_days, with a
    delete button"""
    if not unused_days or not can_be_unused(info):
        return None
    seen = info.get("last", "")
    offline = info.get("TYPE") not in RULE_TYPES and unreachable(
        info.get("readings") or {}
    )
    if offline and info.get("last_other"):
        # the reachability readings may be refreshed while the device is
        # gone (retries, availability): only the other readings count
        seen = info["last_other"]
    last = parse_time(seen)
    if last is None or (now - last).days < unused_days:
        return None
    if str(info.get("disable", "0")) == "1":
        key = "unused_off"
    elif info.get("TYPE") in RULE_TYPES:
        key = "unused_rule"
    elif offline:
        key = "unused_offline"
    else:
        key = "unused"
    fixes = [{"open": name}, {"delete": name}]
    if editor and info.get("TYPE") == "DOIF":
        fixes.insert(0, {"editor": editor, "rule": name})
    since = str(seen)[:10]
    found = _finding(
        "unused",
        "info",
        name,
        text(lang, key, d=label(info), n=period(lang, last, now)),
        str(seen)[:19],
        text(lang, key + "_help", t=since),
        fixes,
        info,
    )
    found["used_by"] = [link(r, infos[r]) for r in rules_using(name, infos)]
    return found


def device_findings(
    infos,
    lang="EN",
    now=None,
    dead_days=DEAD_DAYS,
    editor="",
    unused_days=UNUSED_DAYS,
    stale_hours=STALE_HOURS,
    names=None,
):
    """batteries, devices which went quiet, unreachable devices, rules and
    devices with errors, devices and rules unused for months, references to
    devices which don't exist, outdated forecasts.

    names: all device names of FHEM (also those not in infos, e.g. snippets)"""
    now = now or datetime.datetime.now()
    names = set(infos) | set(names or ())
    findings = []
    for name in sorted(infos, key=str.lower):
        info = infos[name]
        unused = unused_finding(name, info, lang, now, unused_days, infos, editor)
        if unused is not None:
            findings.append(unused)
            # old battery or reachability readings of a device which is
            # gone for months are no news
            if info.get("TYPE") not in RULE_TYPES:
                continue
        if str(info.get("disable", "0")) == "1":
            continue
        if info.get("TYPE") in RULE_TYPES:
            findings += rule_findings(name, info, lang, editor, names)
            continue
        ref = missing_ref_finding(name, info, names, lang, infos)
        if ref is not None:
            findings.append(ref)
        if is_device(info):
            findings += single_device_findings(
                name, info, lang, now, dead_days, stale_hours
            )
    return findings


def global_findings(state, lang="EN"):
    """state: {unsaved: count, motd: text}"""
    findings = []
    unsaved = int(state.get("unsaved") or 0)
    if unsaved:
        findings.append(
            {
                "id": "unsaved",
                "level": "info",
                "kind": "unsaved",
                "title": text(lang, "unsaved", n=unsaved),
                "detail": "",
                "help": text(lang, "unsaved_help"),
                "fixes": [{"fix": "save"}],
            }
        )
    motd = str(state.get("motd") or "").strip()
    if motd and motd != "none" and "SecurityCheck" in motd:
        findings.append(
            {
                "id": "motd",
                "level": "warning",
                "kind": "motd",
                "title": text(lang, "motd"),
                "detail": motd[:600],
                "help": text(lang, "motd_help"),
                "fixes": [{"fix": "motd"}],
            }
        )
    return findings


# --- log ---------------------------------------------------------------------


MAX_MESSAGE = 1000


def normalize(message):
    """log message without numbers, addresses and times: messages which only
    differ in them are one group"""
    # only the start is shown, long messages (e.g. dumps) cost much time
    message = message[:MAX_MESSAGE]
    text_ = re.sub(r",? <\$?\w+> (?:line|chunk) \d+\.?", "", message)
    text_ = re.sub(r"\bat \S+ line \d+\.?", "at <code>", text_)
    text_ = re.sub(r"0x[0-9a-fA-F]+", "#", text_)
    text_ = re.sub(r"\d+(?:\.\d+)*", "#", text_)
    return re.sub(r"\s+", " ", text_).strip()[:200]


def explain(message, lang="EN"):
    for pattern, de, en in LOG_EXPLAINED:
        match = re.search(pattern, message)
        if match:
            return (de if lang == "DE" else en).format(*match.groups())
    return ""


def parse_log(lines):
    """[(time, level, message)] of log lines with level 0-2"""
    result = []
    for line in lines:
        match = LOG_LINE_RE.match(str(line).rstrip("\n"))
        if match:
            level = log_level(int(match.group(2)), match.group(3))
            if level is not None:
                result.append((match.group(1), level, match.group(3)))
    return result


def add_log_lines(lines, groups):
    """group_log of the raw log lines, blocking"""
    return group_log(parse_log(lines), groups)


def group_log_lines(lines, groups, read=None):
    """like add_log_lines, also returns the entries with their group key
    [(time, level, message, key)] (for the history), blocking. read:
    {log id: time} entries marked as read up to then are not counted again
    (they come again when the log file is read after a restart)"""
    entries = [(*entry, normalize(entry[2])) for entry in parse_log(lines)]
    fresh = entries
    if read:
        fresh = [e for e in entries if e[0] > read.get(log_id(e[3]), "")]
    return group_log(fresh, groups), entries


MAX_TIMES = 20


def group_log(entries, groups=None, max_groups=200):
    """adds log entries to groups {key: {count, first, last, level, message}}"""
    groups = {} if groups is None else groups
    for entry in entries:
        time_, level, message = entry[:3]
        key = entry[3] if len(entry) > 3 else normalize(message)
        group = groups.get(key)
        if group is None:
            if len(groups) >= max_groups:
                continue
            group = groups[key] = {
                "count": 0,
                "first": time_,
                "last": time_,
                "level": level,
                "message": message[:400],
            }
        group["count"] += 1
        group["last"] = time_
        # a new list: the groups are copies for a thread
        group["times"] = (group.get("times") or [])[-(MAX_TIMES - 1) :] + [time_]
        group["message"] = message[:400]
        group["level"] = min(group["level"], level)
    return groups


def log_id(key):
    """id of a log group without spaces or "=" (FHEM arguments)"""
    return "log:" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_.\-]*")
MAX_LOG_LINKS = 3


_UNDEFINED_RE = re.compile(r"Please define (" + _NAME + r") first")


def log_links(message, infos):
    """devices named in a log message (e.g. "lamp: set on failed"); for
    "Please define x first" the rules which use the missing x"""
    found = []
    undefined = _UNDEFINED_RE.search(message)
    if undefined:
        found = [
            r
            for r, info in sorted(infos.items(), key=lambda i: i[0].lower())
            if info.get("TYPE") in RULE_TYPES
            and undefined.group(1) in rule_devices(info)
        ][:MAX_LOG_LINKS]
    for word in _WORD_RE.findall(message):
        if len(found) >= MAX_LOG_LINKS:
            break
        word = word.rstrip(".-")
        if word in infos and word not in NO_LINK and word not in found:
            found.append(word)
    return [link(name, infos[name]) for name in found]


def log_findings(groups, lang="EN", infos=None):
    findings = []
    for key, group in sorted(groups.items(), key=lambda g: g[1]["last"], reverse=True):
        short = group["message"]
        if len(short) > 90:
            short = short[:87] + "…"
        findings.append(
            {
                "id": log_id(key),
                "level": "error" if group["level"] <= 1 else "warning",
                "kind": "log",
                "title": text(lang, "log", n=group["count"], m=short),
                "detail": f"{group['first']} … {group['last']}\n{group['message']}",
                "help": explain(group["message"], lang),
                "fixes": [{"log": True}, {"fix": "forget_log"}],
                "count": group["count"],
                "last": group["last"],
                "first": group["first"],
                "times": group.get("times") or [],
                "links": log_links(group["message"], infos or {}),
            }
        )
    return findings
