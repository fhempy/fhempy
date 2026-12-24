"""PRESENCE devices which fork FHEM for every check.

FHEM's PRESENCE module runs each check of the modes local-bluetooth and
lan-ping with BlockingCall: FHEM forks its whole Perl process (often several
hundred MB), the child calls hcitool or ping and reports back. With a few
devices every 15-30 seconds that is a fork every few seconds, which keeps
the CPU (and on a Raspberry Pi its clock) up. fhempy's bt_presence and
arp_presence do the same check inside fhempy without a fork (arp_presence
reads the neighbour table of the kernel).

The doctor lists these devices and switches them with one click: FHEM can't
change the TYPE of a device with modify/defmod, so the old device is deleted
and the new one defined under the same name with its attributes, interval
and disable (the old definition and attributes are kept for undo). Not
renamed on purpose: structure follows a rename and would then list the old
device; it drops a deleted member, so doctor.py puts such DEFs back after
the new device exists. Pure functions, doctor.py talks to FHEM.
"""

import ipaddress
import re

# PRESENCE mode -> fhempy module
MODULES = {"local-bluetooth": "bt_presence", "lan-ping": "arp_presence"}
# devices with a finding of their own, the others are in the summary
MAX_FINDINGS = 20
# attributes of PRESENCE which the fhempy modules don't have (thresholds are
# taken over by bt_presence, see module_attrs)
PRESENCE_ATTRS = {
    "disable",
    "disabledForIntervals",
    "fritzboxCheckSpeed",
    "pingCount",
    "bluetoothHciDevice",
    "absenceThreshold",
    "presenceThreshold",
    "absenceTimeout",
    "presenceTimeout",
    "powerCmd",
    "retryInterval",
    "retryCount",
}
# PRESENCE attributes the user should know about when they are gone
NOTE_ATTRS = {
    "disabledForIntervals",
    "absenceThreshold",
    "presenceThreshold",
    "absenceTimeout",
    "presenceTimeout",
    "powerCmd",
    "bluetoothHciDevice",
}
MAC_RE = re.compile(r"^[0-9A-Fa-f]{2}([:-][0-9A-Fa-f]{2}){5}$")

TEXTS = {
    "DE": {
        "summary": "{n} Anwesenheits-Geräte (PRESENCE) belasten die CPU",
        "summary_help": "Bei jeder Prüfung (Bluetooth oder Ping) startet FHEM "
        "eine Kopie seines ganzen Perl-Prozesses. Bei mehreren Geräten alle "
        "paar Sekunden hält das die CPU beschäftigt (auf dem Raspberry Pi auch "
        "den Takt hoch). fhempy prüft dasselbe ohne Kopie: bt_presence für "
        "Bluetooth, arp_presence für Ping. Ein Klick stellt alle um: gleicher "
        "Name, Raum, Attribute, Abstand und abgeschaltet bleiben, Regeln finden "
        "das Gerät weiter. „Rückgängig“ stellt das alte wieder her. Beim Umstellen "
        "kann sich der Zustand kurz ändern und Regeln auslösen. Danach „Jetzt "
        "speichern“.",
        "device": "{d}: {m} alle {i} s, CPU sparen mit {f}",
        "device_help": "Wird zu {f} {a} mit denselben Attributen.",
        "dropped": "Gibt es bei {f} nicht, fällt weg: {l}.",
        "no_threshold": "arp_presence kennt keinen Schwellwert "
        "(absenceThreshold): ein Handy im Energiesparen kann öfter kurz "
        "abwesend sein.",
        "hostname": "{h} wird beim Umstellen in eine IP-Adresse aufgelöst.",
        "own_net": "Ping geht nur im eigenen Netz von fhempy (ARP).",
        "mode_bt": "Bluetooth",
        "mode_ping": "Ping",
        "more": "… und {n} weitere Geräte",
        "disabled": " (abgeschaltet)",
        "done": "{n} Anwesenheits-Geräte auf fhempy umgestellt",
        "done_help": "Umgestellt: {l}. „Rückgängig“ stellt die alten "
        "PRESENCE-Geräte mit ihren Attributen wieder her, „Passt so“ blendet "
        "das aus. Danach „Jetzt speichern“.",
        "failed": "{d}: nicht umgestellt, {e}",
        "not_local": "{ip} liegt nicht im eigenen Netz von fhempy, ARP sieht "
        "es dort nicht",
        "no_ip": "{h} lässt sich nicht in eine IPv4-Adresse auflösen",
        "changed": "ist inzwischen kein passendes PRESENCE-Gerät mehr",
        "attr_failed": "Attribut {a} nicht übernommen ({e})",
    },
    "EN": {
        "summary": "{n} presence devices (PRESENCE) load the CPU",
        "summary_help": "For every check (Bluetooth or ping) FHEM starts a copy "
        "of its whole Perl process. With several devices every few seconds "
        "that keeps the CPU busy (on a Raspberry Pi also the clock up). fhempy "
        "checks the same without a copy: bt_presence for Bluetooth, "
        "arp_presence for ping. One click switches all of them: same name, "
        "room, attributes, interval and disabled stay, rules still find the "
        "device. Undo brings the old one back. The state can change briefly while "
        "switching and trigger rules. Save afterwards.",
        "device": "{d}: {m} every {i} s, save CPU with {f}",
        "device_help": "Becomes {f} {a} with the same attributes.",
        "dropped": "{f} doesn't have, left out: {l}.",
        "no_threshold": "arp_presence has no threshold (absenceThreshold): a "
        "phone saving power may be absent briefly more often.",
        "hostname": "{h} is resolved to an IP address when switching.",
        "own_net": "Ping only works in fhempy's own network (ARP).",
        "mode_bt": "Bluetooth",
        "mode_ping": "Ping",
        "more": "… and {n} more devices",
        "disabled": " (disabled)",
        "done": "{n} presence devices switched to fhempy",
        "done_help": "Switched: {l}. Undo restores the old PRESENCE devices "
        "with their attributes, Keep hides this. Save afterwards.",
        "failed": "{d}: not switched, {e}",
        "not_local": "{ip} is not in fhempy's own network, ARP doesn't see it " "there",
        "no_ip": "{h} can't be resolved to an IPv4 address",
        "changed": "is no matching PRESENCE device any more",
        "attr_failed": "attribute {a} not taken over ({e})",
    },
}


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def _int(value, default):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def candidates(infos):
    """PRESENCE devices which fork FHEM and can be switched:
    [{"name", "mode", "module", "address", "normal", "present", "disabled"}]"""
    found = []
    for name in sorted(infos, key=str.lower):
        info = infos[name]
        if info.get("TYPE") != "PRESENCE":
            continue
        presence = info.get("presence") or {}
        mode = presence.get("MODE", "")
        address = str(presence.get("ADDRESS") or "").strip()
        if mode not in MODULES or not address:
            continue
        normal = _int(presence.get("INTERVAL_NORMAL"), 30)
        found.append(
            {
                "name": name,
                "mode": mode,
                "module": MODULES[mode],
                "address": address,
                "normal": normal,
                "present": _int(presence.get("INTERVAL_PRESENT"), normal),
                "disabled": str(info.get("disable", "0")) == "1",
            }
        )
    return found


def is_ip(value):
    try:
        ipaddress.IPv4Address(value)
        return True
    except ValueError:
        return False


def route_is_local(output):
    """output of `ip -4 route get <ip>`: True if the address is in a network
    of this host (ARP sees it), not behind a router"""
    output = str(output or "").strip()
    if not output or "unreachable" in output or "error" in output.lower():
        return False
    first = output.splitlines()[0]
    return " via " not in f" {first} " and not first.startswith("local ")


def module_attrs(device):
    """attributes of the new fhempy device which need its Define first (they
    come with set_attr_config): [(attr, value)]"""
    attrs = device.get("attrs") or {}
    if device["module"] == "bt_presence":
        result = [
            ("absentInterval", str(device["normal"])),
            ("presentInterval", str(device["present"])),
        ]
        for old, new in (
            ("absenceThreshold", "absentThreshold"),
            ("presenceThreshold", "presentThreshold"),
        ):
            if str(attrs.get(old, "")).strip():
                result.append((new, str(attrs[old]).strip()))
        return result
    # arp_presence checks present and absent devices with one interval: the
    # shorter one, so leaving is noticed as fast as before
    return [("interval", str(min(device["normal"], device["present"])))]


def copied_attrs(device):
    """attributes taken over right away (userattr first, FHEM checks the
    others against it): [(attr, value)]"""
    attrs = device.get("attrs") or {}
    names = [n for n in attrs if n not in PRESENCE_ATTRS]
    names.sort(key=lambda n: (n != "userattr", n.lower()))
    return [(n, str(attrs[n])) for n in names]


def dropped_attrs(device):
    attrs = device.get("attrs") or {}
    taken = {"absenceThreshold", "presenceThreshold"}
    if device["module"] != "bt_presence":
        taken = set()
    return sorted(n for n in attrs if n in NOTE_ATTRS and n not in taken)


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


def device_finding(device, lang, infos):
    name = device["name"]
    mode = text(lang, "mode_bt" if device["mode"] == "local-bluetooth" else "mode_ping")
    lines = [f"define {name} PRESENCE {device['mode']} {device['address']}"]
    if device["module"] == "arp_presence":
        if not is_ip(device["address"]):
            lines.append(text(lang, "hostname", h=device["address"]))
        lines.append(text(lang, "own_net"))
        lines.append(text(lang, "no_threshold"))
    dropped = dropped_attrs(device)
    if dropped:
        lines.append(text(lang, "dropped", f=device["module"], l=", ".join(dropped)))
    return {
        "id": f"presence:{name}",
        "level": "info",
        "kind": "presence",
        "device": name,
        "title": text(
            lang,
            "device",
            d=_label(name, infos),
            m=mode,
            i=min(device["normal"], device["present"]),
            f=device["module"],
        )
        + (text(lang, "disabled") if device["disabled"] else ""),
        "detail": "\n".join(lines),
        "help": text(lang, "device_help", f=device["module"], a=device["address"]),
        "fixes": [
            {"fix": f"presence:{name}", "label": "presence"},
            {"open": name},
        ],
        "links": [_link(name, infos)],
    }


def findings(infos, applied, lang, errors=None):
    """infos: devices of the check (with "presence" for PRESENCE devices),
    applied: {name: {"module", "address", "def", "attrs", "time"}}, errors: [text] of the
    last switch"""
    result = []
    devices = candidates(infos)
    if devices:
        lines = [
            f"{_label(d['name'], infos)}: {d['mode']} {d['address']}"
            for d in devices[MAX_FINDINGS:]
        ]
        if lines:
            lines.insert(0, text(lang, "more", n=len(lines)))
        result.append(
            {
                "id": "presence",
                "level": "info",
                "kind": "presence",
                "title": text(lang, "summary", n=len(devices)),
                "detail": "\n".join(lines + list(errors or [])),
                "help": text(lang, "summary_help"),
                "fixes": [{"fix": "presence:all", "label": "presenceAll"}],
                "links": [_link(d["name"], infos) for d in devices[:MAX_FINDINGS]],
            }
        )
        for d in devices[:MAX_FINDINGS]:
            result.append(device_finding(d, lang, infos))
    if applied:
        names = sorted(applied, key=str.lower)
        fixes = [
            {"fix": "presence_keep", "label": "presenceKeep"},
            {"fix": "presence_undo:all", "label": "presenceUndoAll"},
        ]
        result.append(
            {
                "id": "presence_done",
                "level": "info",
                "kind": "presence",
                "title": text(lang, "done", n=len(names)),
                "detail": "" if devices else "\n".join(errors or []),
                "help": text(
                    lang, "done_help", l=", ".join(_label(n, infos) for n in names)
                ),
                "fixes": fixes,
                "links": [_link(n, infos) for n in names],
            }
        )
    return result
