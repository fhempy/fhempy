"""Settings of Zigbee2MQTT which cost load or hide problems.

The autodiscovery module knows the settings of every running Zigbee2MQTT
(retained MQTT message bridge/info) and changes them (set zigbeeSettings).
The doctor suggests better values, keeps the old ones for undo and only gives
a hint where a change means pairing devices again (channel, network key).
Pure functions, doctor.py talks to FHEM.
"""

import json

from .. import fhem

# seconds until a change has to show up in the settings
CHANGE_TIMEOUT = 40
# path below the FHEM directory, see the zigbee2mqtt module
CONFIG_FILE = (".fhempy", "zigbee2mqtt", "data", "configuration.yaml")
# channel of Zigbee2MQTT if none is configured
DEFAULT_CHANNEL = 11
# network key of Zigbee2MQTT if none is configured (public)
DEFAULT_KEY = [1, 3, 5, 7, 9, 11, 13, 15, 0, 2, 4, 6, 8, 10, 12, 13]
# adapter types of the old CC2530/CC2531 sticks, pings are hard for them
WEAK_ADAPTERS = ("zstack12", "zstack30x")
# readings which change with every message
MESSAGE_READINGS = ("last_seen", "elapsed")
# attributes naming readings without using their value
USAGE_IGNORED_ATTRS = (
    "readingList setList getList jsonMap devicetopic comment "
    "event-on-change-reading event-on-update-reading event-min-interval "
    "timestamp-on-change-reading"
)

TEXTS = {
    "DE": {
        "summary": "{b}: {n} Einstellungen verbessern",
        "summary_help": "Ein Klick stellt alle um und startet Zigbee2MQTT "
        "höchstens einmal neu (Zigbee ist dann kurz weg). „Rückgängig“ stellt "
        "die alten Werte wieder her.",
        "running": "Wird geändert …",
        "change": "{s}: jetzt {o}, besser {n}",
        "restart": "Zigbee2MQTT startet dafür kurz neu.",
        "availability": "{b}: ausgefallene Geräte erkennen",
        "availability_help": "Zigbee2MQTT meldet dann, wenn ein Gerät nicht mehr "
        "erreichbar ist (am Stromnetz nach etwa 10 Minuten, mit Batterie nach "
        "25 Stunden), und der Gesundheitscheck zeigt es hier. Geräte, die es in "
        "FHEM schon gibt, brauchen dafür einmal „set {d} recreateAll“.",
        "availability_weak": "Der Stick (CC2530/CC2531) ist schwach, das "
        "Anpingen der Geräte kann ihn bei vielen Geräten überlasten.",
        "homeassistant": "{b}: Geräte für die Autodiscovery ankündigen",
        "homeassistant_help": "Ohne diese Ankündigung (MQTT-Discovery) findet "
        "fhempy keine neuen Zigbee-Geräte. Home Assistant braucht es dafür nicht.",
        "log_level": "{b}: Debug-Log ausschalten",
        "log_level_help": "Zigbee2MQTT schreibt gerade jede Kleinigkeit ins Log. "
        "Das kostet CPU und Schreibvorgänge auf der SD-Karte und ist nur zur "
        "Fehlersuche nötig.",
        "mqtt_log": "{b}: nicht jede MQTT-Nachricht ins Log schreiben",
        "mqtt_log_help": "Zigbee2MQTT schreibt jede gesendete Nachricht "
        "zusätzlich ins Log und schickt diese Logzeile noch einmal per MQTT. "
        "Warnungen und Fehler bleiben im Log.",
        "last_seen": "{b}: last_seen abschalten",
        "elapsed": "{b}: elapsed abschalten",
        "message_help": "Der Wert ändert sich mit jeder Nachricht eines Geräts "
        "und löst in FHEM jedes Mal ein Ereignis aus. In FHEM nutzt ihn keine "
        "Regel und kein Attribut. Lass ihn an, wenn ein anderes Programm ihn "
        "braucht. Wann ein Gerät zuletzt gesendet hat, zeigt FHEM an der Zeit der "
        "Readings.",
        "channel": "{b} funkt auf Kanal 11",
        "channel_help": "Kanal 11 liegt im Bereich von WLAN-Kanal 1. Nur wenn "
        "Geräte schlecht erreichbar sind und dein WLAN dort funkt, lohnt sich "
        "15, 20 oder 25 (in Zigbee2MQTT unter Einstellungen). Nach dem Wechsel "
        "müssen manche Geräte neu angelernt werden, deshalb hier nur ein Hinweis.",
        "key": "Zigbee2MQTT nutzt den öffentlichen Standardschlüssel",
        "key_help": "Der Netzwerkschlüssel ist der bekannte Standardwert. Wer in "
        "Funkreichweite ist, kann damit mithören und Geräte steuern. Für einen "
        "eigenen Schlüssel „network_key: GENERATE“ unter „advanced“ in "
        "configuration.yaml eintragen. Danach müssen alle Zigbee-Geräte neu "
        "angelernt werden, deshalb hier nur ein Hinweis.",
        "done": "{b}: Einstellungen geändert",
        "done_help": "Geändert: {l}. „Rückgängig“ stellt die alten Werte wieder "
        "her, „Passt so“ blendet das aus.",
        "failed": "Nicht geändert: {e}",
        "no_answer": "Zigbee2MQTT hat nicht geantwortet",
        "gone": "Zigbee2MQTT läuft gerade nicht",
    },
    "EN": {
        "summary": "{b}: improve {n} settings",
        "summary_help": "One click changes all of them and restarts Zigbee2MQTT "
        "once at most (Zigbee is gone for a moment). Undo restores the old "
        "values.",
        "running": "Changing …",
        "change": "{s}: now {o}, better {n}",
        "restart": "Zigbee2MQTT restarts for this.",
        "availability": "{b}: notice devices which are gone",
        "availability_help": "Zigbee2MQTT then tells when a device can't be "
        "reached any more (mains powered after about 10 minutes, on battery "
        "after 25 hours) and the health check shows it here. Devices which are "
        "in FHEM already need “set {d} recreateAll” once.",
        "availability_weak": "The stick (CC2530/CC2531) is weak, pinging many "
        "devices can overload it.",
        "homeassistant": "{b}: announce devices for autodiscovery",
        "homeassistant_help": "Without this announcement (MQTT discovery) fhempy "
        "finds no new Zigbee devices. Home Assistant isn't needed for it.",
        "log_level": "{b}: turn off the debug log",
        "log_level_help": "Zigbee2MQTT writes every detail to its log. That "
        "costs CPU and writes on the SD card and is only needed to find a "
        "problem.",
        "mqtt_log": "{b}: don't log every MQTT message",
        "mqtt_log_help": "Zigbee2MQTT also writes every published message to its "
        "log and sends this log line once more via MQTT. Warnings and errors "
        "stay in the log.",
        "last_seen": "{b}: turn off last_seen",
        "elapsed": "{b}: turn off elapsed",
        "message_help": "The value changes with every message of a device and "
        "creates an event in FHEM each time. No rule or attribute in FHEM uses "
        "it. Keep it if another program needs it. The time of the readings in "
        "FHEM shows when a device was last heard.",
        "channel": "{b} uses channel 11",
        "channel_help": "Channel 11 is in the range of Wi-Fi channel 1. Only if "
        "devices are hard to reach and your Wi-Fi is there, 15, 20 or 25 is "
        "worth it (settings of Zigbee2MQTT). Some devices have to be paired "
        "again afterwards, so this is only a hint.",
        "key": "Zigbee2MQTT uses the public default key",
        "key_help": "The network key is the well-known default. Anyone in radio "
        "range can listen and control devices with it. For an own key set "
        "“network_key: GENERATE” below “advanced” in configuration.yaml. All "
        "Zigbee devices have to be paired again afterwards, so this is only a "
        "hint.",
        "done": "{b}: settings changed",
        "done_help": "Changed: {l}. Undo restores the old values, Keep hides this.",
        "failed": "Not changed: {e}",
        "no_answer": "Zigbee2MQTT didn't answer",
        "gone": "Zigbee2MQTT isn't running right now",
    },
}
RESTART = ("availability", "homeassistant")


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


# part of the doctor's query: {autodiscovery device: settings as JSON}
SETTINGS_PERL = (
    "{map { $_ => ReadingsVal($_, '.zigbee_settings', '') }"
    " grep { ($defs{$_}{FHEMPYTYPE} // '') eq 'autodiscovery' } keys %defs}"
)


def usage_command():
    """devices whose definition or attributes name last_seen or elapsed"""
    words = ",".join(fhem.perlString(w) for w in MESSAGE_READINGS)
    return (
        f"my %s = map {{ $_ => 1 }} qw({USAGE_IGNORED_ATTRS}); my %u;"
        " foreach my $d (keys %defs) { my $a = $attr{$d} // {};"
        " my @t = ($defs{$d}{DEF} // '', map { $a->{$_} // '' }"
        " grep { !$s{$_} } keys %$a);"
        f" foreach my $w ({words}) {{ $u{{$w}}++"
        " if (grep { /(?<![A-Za-z0-9])$w(?![A-Za-z0-9_])/ } @t) } }"
        " to_json(\\%u)"
    )


def bridges(data):
    """{bridge id: {device, base, settings, adapter, channel ...}} from the
    data of the doctor's query"""
    result = {}
    devices = data.get("zigbee")
    if not isinstance(devices, dict):
        return result
    for device, value in sorted(devices.items()):
        try:
            found = json.loads(value or "{}")
        except (TypeError, ValueError):
            continue
        if not isinstance(found, dict):
            continue
        for bridge, info in found.items():
            if isinstance(info, dict) and isinstance(info.get("settings"), dict):
                result.setdefault(bridge, dict(info, device=device))
    return result


def needs_usage(found):
    """whether last_seen or elapsed is on somewhere"""
    return any(
        info["settings"].get("last_seen", "disable") != "disable"
        or info["settings"].get("elapsed") == "on"
        for info in found.values()
    )


def suggestions(info, usage):
    """{setting: better value} of a bridge, usage: {reading: count} or None
    (unknown)"""
    settings = info["settings"]
    result = {}
    for name in ("availability", "homeassistant"):
        if settings.get(name) == "off":
            result[name] = "on"
    if settings.get("log_level") == "debug":
        result["log_level"] = "info"
    if settings.get("mqtt_log") in ("debug", "info"):
        result["mqtt_log"] = "warning"
    if usage is not None:
        if settings.get("last_seen", "disable") != "disable" and not usage.get(
            "last_seen"
        ):
            result["last_seen"] = "disable"
        if settings.get("elapsed") == "on" and not usage.get("elapsed"):
            result["elapsed"] = "off"
    return result


def covered_readings(found, usage, hidden=()):
    """MESSAGE_READINGS no bridge sends any more or which are suggested to be
    turned off for all devices: no suggestion for single devices then"""
    if not found:
        return set()
    return {
        reading
        for reading in MESSAGE_READINGS
        if all(
            info["settings"].get(reading, "disable") in ("disable", "off")
            or (
                reading in suggestions(info, usage)
                and setting_id(bridge, reading) not in hidden
            )
            for bridge, info in found.items()
        )
    }


# start of the ids and fixes of settings
PREFIX = "zigbee:"


def setting_id(bridge, setting):
    return f"{PREFIX}{bridge}/{setting}"


def _name(info, found):
    """Zigbee2MQTT, with its topic if there are several"""
    return "Zigbee2MQTT" if len(found) < 2 else f"Zigbee2MQTT ({info['base']})"


def _finding(id_, title, detail, help_, fixes):
    return {
        "id": id_,
        "level": "info",
        "kind": "zigbee",
        "title": title,
        "detail": detail,
        "help": help_,
        "fixes": fixes,
    }


def _setting_finding(bridge, info, name, setting, value, lang):
    lines = [text(lang, "change", s=setting, o=info["settings"].get(setting), n=value)]
    if setting in RESTART:
        lines.append(text(lang, "restart"))
    if setting == "availability":
        if str(info.get("adapter", "")).lower() in WEAK_ADAPTERS:
            lines.append(text(lang, "availability_weak"))
    help_key = "message_help" if setting in MESSAGE_READINGS else f"{setting}_help"
    id_ = setting_id(bridge, setting)
    return _finding(
        id_,
        text(lang, setting, b=name),
        "\n".join(lines),
        text(lang, help_key, d=info["device"]),
        [{"fix": id_, "label": "zigbee"}],
    )


def _bridge_findings(bridge, info, name, usage, lang, hidden, running, error):
    wanted = suggestions(info, usage)
    single = [
        _setting_finding(bridge, info, name, setting, value, lang)
        for setting, value in wanted.items()
    ]
    if running:
        for finding in single:
            finding["fixes"] = []
    result = []
    shown = [f for f in single if f["id"] not in hidden]
    if len(shown) > 1:
        result.append(
            _finding(
                f"zigbee:{bridge}",
                text(lang, "summary", b=name, n=len(shown)),
                "\n".join(f["detail"].split("\n")[0] for f in shown),
                text(lang, "summary_help"),
                (
                    []
                    if running
                    else [{"fix": setting_id(bridge, "all"), "label": "zigbeeAll"}]
                ),
            )
        )
    result += single
    note = text(lang, "running") if running else error
    if note:
        for finding in result:
            finding["detail"] = f"{note}\n{finding['detail']}"
            finding["help"] = f"{note} {finding['help']}"
    if info.get("channel") == DEFAULT_CHANNEL:
        result.append(
            _finding(
                f"zigbee_channel:{bridge}",
                text(lang, "channel", b=name),
                "",
                text(lang, "channel_help"),
                [],
            )
        )
    return result


def findings(found, usage, applied, lang, hidden=(), running=(), errors=None):
    """found: bridges(), applied: {bridge: {setting: [old, new]}}, hidden: ids
    the user doesn't want to see, running: bridges which are changed right
    now, errors: {bridge: text of the last failed change}"""
    result = []
    errors = errors or {}
    for bridge, info in found.items():
        error = errors.get(bridge)
        result += _bridge_findings(
            bridge,
            info,
            _name(info, found),
            usage,
            lang,
            hidden,
            bridge in running,
            text(lang, "failed", e=error) if error else "",
        )
    for bridge, changes in applied.items():
        name = _name(found[bridge], found) if bridge in found else "Zigbee2MQTT"
        error = errors.get(bridge)
        result.append(
            _finding(
                f"zigbee_done:{bridge}",
                text(lang, "done", b=name),
                text(lang, "failed", e=error) if error else "",
                text(
                    lang,
                    "done_help",
                    l=", ".join(f"{s} {o} → {n}" for s, (o, n) in changes.items()),
                ),
                [
                    {"fix": f"zigbee_keep:{bridge}", "label": "zigbeeKeep"},
                    {"fix": f"zigbee_undo:{bridge}", "label": "zigbeeUndo"},
                ],
            )
        )
    return result


def forget_changed(found, applied):
    """drops applied settings which have another value meanwhile (undo or
    changed by hand), True if there were any"""
    changed = False
    for bridge, info in found.items():
        changes = applied.get(bridge)
        if not changes:
            continue
        settings = info["settings"]
        kept = {name: c for name, c in changes.items() if settings.get(name) == c[1]}
        if len(kept) == len(changes):
            continue
        changed = True
        if kept:
            applied[bridge] = kept
        else:
            del applied[bridge]
    return changed


def set_command(device, bridge, wanted):
    settings = ",".join(f"{name}:{value}" for name, value in wanted.items())
    line = fhem.perlString(f"{device} zigbeeSettings {bridge} {settings}")
    return f"CommandSet(undef, {line})"


# --- network key ---------------------------------------------------------


def _numbers(words):
    try:
        return [int(word.strip(" '\""), 0) for word in words if word.strip()]
    except ValueError:
        return None


def _without_comment(line):
    return line.split("#", 1)[0].strip()


def _flow_list(lines):
    """[1, 3, ...] over one or several lines, also GENERATE or !secret.yaml"""
    value = ""
    for line in lines:
        value += line
        if not value.startswith("[") or "]" in value:
            break
    return value.strip("[]").split(",")


def _block_list(lines):
    """one "- 1" per line"""
    items = []
    for line in lines:
        if not line.startswith("-"):
            break
        items.append(line[1:])
    return items


def has_default_key(config):
    """config: text of configuration.yaml. Only the key is needed, fhempy
    itself has no YAML parser."""
    lines = [_without_comment(line) for line in config.splitlines()]
    for i, line in enumerate(lines):
        name, colon, value = line.partition(":")
        if colon and name.strip() == "network_key":
            value = value.strip()
            following = lines[i + 1 :]
            words = _flow_list([value, *following]) if value else _block_list(following)
            return _numbers(words) == DEFAULT_KEY
    # without a key Zigbee2MQTT uses the default
    return any(line.startswith("mqtt:") for line in lines)


def read_default_key(path):
    try:
        with open(path, encoding="utf-8") as file:
            return has_default_key(file.read())
    except (OSError, UnicodeDecodeError):
        return False


def key_findings(device, lang):
    """device: zigbee2mqtt device whose configuration has the default key"""
    if not device:
        return []
    return [
        _finding(
            "zigbee_key",
            text(lang, "key"),
            "",
            text(lang, "key_help"),
            [{"open": device}],
        )
    ]
