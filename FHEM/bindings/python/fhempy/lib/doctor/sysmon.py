"""SYSMON devices which fork FHEM for every query.

FHEM's SYSMON collects its values (attribute nonblocking, default 1) with
BlockingCall: FHEM forks its whole Perl process (often several hundred MB)
every interval and the child runs cat, df and friends. fhempy's
system_monitor reads the same from /proc and /sys without a fork, keeps the
reading names of SYSMON (cpu_temp, cpu_freq, loadavg, ram, swap,
stat_cpu_percent, file systems, network) and adds the real clock history,
the processes which use the CPU and warnings.

Only SYSMON in mode local is switched (telnet/ssh query another computer,
system_monitor on a fhempy peer there would do that). Same name, so plots,
rules and readingsGroups keep working; doctor.py does the delete + define
like for PRESENCE (presence.py). Pure functions, doctor.py talks to FHEM.
"""

MODULE = "system_monitor"
# attributes of SYSMON which system_monitor doesn't have (filesystems,
# network-interfaces and disable are set after the define)
SYSMON_ATTRS = {
    "disable",
    "filesystems",
    "network-interfaces",
    "nonblocking",
    "telnet-time-out",
    "telnet-prompt-regx",
    "telnet-login-prompt-regx",
    "user-defined",
    "user-fn",
    "user-fn2",
    "exclude",
    "ssh-params",
}
# SYSMON attributes the user should know about when they are gone
NOTE_ATTRS = {"user-defined", "user-fn", "user-fn2", "exclude"}
# network readings of SYSMON without the attribute network-interfaces
DEFAULT_INTERFACES = ("eth0", "wlan0")
# SYSMON without attribute filesystems: reading "root" for /
DEFAULT_FILESYSTEMS = "root:/"

TEXTS = {
    "DE": {
        "device": "{d}: SYSMON alle {i} s, CPU sparen mit system_monitor",
        "device_help": "SYSMON startet für jede Abfrage eine Kopie des ganzen "
        "FHEM-Prozesses. fhempy system_monitor liest dieselben Werte direkt "
        "aus dem System, ohne Kopie, und meldet nur merkliche Änderungen "
        "(weniger Ereignisse). Dazu kommen der echte Takt-Verlauf, die "
        "Prozesse mit der meisten CPU und Warnungen bei Hitze, Unterspannung "
        "und voller SD-Karte. Ein Klick stellt um: gleicher Name, Raum, "
        "Attribute und Abstand, die Readings heißen gleich (cpu_temp, "
        "cpu_freq, loadavg, ram, swap, Dateisysteme), Plots und Regeln laufen "
        "weiter. „Rückgängig“ stellt das alte wieder her. Danach „Jetzt "
        "speichern“.",
        "dropped": "Gibt es bei system_monitor nicht, fällt weg: {l}.",
        "unnamed": "Dateisysteme ohne Namen ({l}) heißen danach fs_… statt „~ …“.",
        "gone_readings": "Nicht mehr als Reading: uptime, fhemuptime, idletime "
        "(get uptime zeigt die Laufzeit), cpu_freq ist der mittlere Takt im "
        "Abstand.",
        "network": "Netzwerk wie bisher: {l}.",
        "done": "SYSMON auf system_monitor umgestellt",
        "done_help": "Umgestellt: {l}. „Rückgängig“ stellt das alte SYSMON mit "
        "seinen Attributen wieder her, „Passt so“ blendet das aus. Danach "
        "„Jetzt speichern“.",
        "failed": "{d}: nicht umgestellt, {e}",
        "changed": "ist inzwischen kein lokales SYSMON mehr",
        "attr_failed": "Attribut {a} nicht übernommen ({e})",
        "disabled": " (abgeschaltet)",
    },
    "EN": {
        "device": "{d}: SYSMON every {i} s, save CPU with system_monitor",
        "device_help": "SYSMON starts a copy of the whole FHEM process for "
        "every query. fhempy system_monitor reads the same values straight "
        "from the system, without a copy, and only reports noticeable changes "
        "(fewer events). On top: the real clock history, the processes with "
        "the most CPU and warnings for heat, under-voltage and a full SD card. "
        "One click switches: same name, room, attributes and interval, the "
        "readings keep their names (cpu_temp, cpu_freq, loadavg, ram, swap, "
        "file systems), plots and rules keep working. Undo brings the old one "
        "back. Save afterwards.",
        "dropped": "system_monitor doesn't have, left out: {l}.",
        "unnamed": "File systems without a name ({l}) are called fs_… "
        "instead of “~ …” afterwards.",
        "gone_readings": "No reading any more: uptime, fhemuptime, idletime "
        "(get uptime shows it), cpu_freq is the average clock of the interval.",
        "network": "Network as before: {l}.",
        "done": "SYSMON switched to system_monitor",
        "done_help": "Switched: {l}. Undo restores the old SYSMON with its "
        "attributes, Keep hides this. Save afterwards.",
        "failed": "{d}: not switched, {e}",
        "changed": "is no local SYSMON any more",
        "attr_failed": "attribute {a} not taken over ({e})",
        "disabled": " (disabled)",
    },
}


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def _int(value, default):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def interval(sysmon):
    """seconds between two SYSMON queries: INTERVAL_BASE * first multiplier"""
    base = _int(sysmon.get("INTERVAL_BASE"), 60)
    multipliers = str(sysmon.get("INTERVAL_MULTIPLIERS") or "1").split()
    return max(5, base * max(1, _int(multipliers[0] if multipliers else 1, 1)))


def candidates(infos):
    """local SYSMON devices: [{"name", "interval", "disabled", "network"}]"""
    found = []
    for name in sorted(infos, key=str.lower):
        info = infos[name]
        if info.get("TYPE") != "SYSMON":
            continue
        sysmon = info.get("sysmon") or {}
        if str(sysmon.get("MODE") or "local").lower() != "local":
            continue
        found.append(
            {
                "name": name,
                "interval": interval(sysmon),
                "disabled": str(info.get("disable", "0")) == "1",
                "attrs": sysmon.get("attrs") or {},
                "network": [
                    n
                    for n in DEFAULT_INTERFACES
                    if str(sysmon.get(n) or "") not in ("", "not available")
                ],
            }
        )
    return found


def module_attrs(device):
    """attributes of system_monitor which need its Define first: [(attr, value)]"""
    attrs = device.get("attrs") or {}
    result = [("interval", str(device["interval"]))]
    filesystems = str(attrs.get("filesystems", "")).strip()
    result.append(("filesystems", filesystems or DEFAULT_FILESYSTEMS))
    interfaces = str(attrs.get("network-interfaces", "")).strip()
    if not interfaces and device.get("network"):
        interfaces = ",".join(device["network"])
    if interfaces:
        result.append(("network-interfaces", interfaces))
    if device.get("disabled"):
        result.append(("disable", "1"))
    return result


def copied_attrs(device):
    """attributes taken over right away (userattr first)"""
    attrs = device.get("attrs") or {}
    names = [n for n in attrs if n not in SYSMON_ATTRS]
    names.sort(key=lambda n: (n != "userattr", n.lower()))
    return [(n, str(attrs[n])) for n in names]


def dropped_attrs(device):
    attrs = device.get("attrs") or {}
    return sorted(n for n in attrs if n in NOTE_ATTRS)


def unnamed_filesystems(device):
    """file systems of the attribute without a reading name (SYSMON reading
    "~ <mount point>")"""
    value = str((device.get("attrs") or {}).get("filesystems", ""))
    return [e.strip() for e in value.split(",") if e.strip() and ":" not in e]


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
    lines = []
    dropped = dropped_attrs(device)
    if dropped:
        lines.append(text(lang, "dropped", l=", ".join(dropped)))
    unnamed = unnamed_filesystems(device)
    if unnamed:
        lines.append(text(lang, "unnamed", l=", ".join(unnamed)))
    interfaces = dict(module_attrs(device)).get("network-interfaces")
    if interfaces:
        lines.append(text(lang, "network", l=interfaces))
    lines.append(text(lang, "gone_readings"))
    return {
        "id": f"sysmon:{name}",
        "level": "info",
        "kind": "sysmon",
        "device": name,
        "title": text(lang, "device", d=_label(name, infos), i=device["interval"])
        + (text(lang, "disabled") if device["disabled"] else ""),
        "detail": "\n".join(lines),
        "help": text(lang, "device_help"),
        "fixes": [{"fix": f"sysmon:{name}", "label": "sysmon"}, {"open": name}],
        "links": [_link(name, infos)],
    }


def findings(infos, applied, lang, errors=None):
    """infos: devices of the check (with "sysmon" for SYSMON devices),
    applied: {name: {"def", "attrs", "time"}}, errors: [text] of the last
    switch"""
    result = []
    devices = candidates(infos)
    for device in devices:
        result.append(device_finding(device, lang, infos))
    if errors and devices:
        result[0] = dict(result[0], detail="\n".join(errors + [result[0]["detail"]]))
    if applied:
        names = sorted(applied, key=str.lower)
        result.append(
            {
                "id": "sysmon_done",
                "level": "info",
                "kind": "sysmon",
                "title": text(lang, "done"),
                "detail": "" if devices else "\n".join(errors or []),
                "help": text(
                    lang, "done_help", l=", ".join(_label(n, infos) for n in names)
                ),
                "fixes": [
                    {"fix": "sysmon_keep", "label": "sysmonKeep"},
                    {"fix": "sysmon_undo:all", "label": "sysmonUndo"},
                ],
                "links": [_link(n, infos) for n in names],
            }
        )
    return result
