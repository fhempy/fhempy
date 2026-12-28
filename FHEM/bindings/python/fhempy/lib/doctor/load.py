"""What else makes FHEM or the CPU busy for a moment again and again.

On a Raspberry Pi with the ondemand governor one load spike of 50-100 ms is
enough to raise the clock to its maximum for seconds. Found here:

- devices which send many values at once every few seconds (FHEM counts the
  bursts together with the events, see fhempy_countBurst in 10_fhempy.pm)
- the same Tuya device defined twice, local and with the cloud
- BOSEST, which looks at the connection of every speaker every 0.7 s
- the ondemand governor holding the highest clock for seconds

Shelly devices are in shelly.py, readings which change with every message in
events.py. Pure functions, doctor.py talks to FHEM.
"""

import os

from .. import fhem
from ..system_monitor import sysinfo
from . import events

# --- bursts: 10 and more events of a device in one go are counted by FHEM
# (fhempy_countBurst), listed up to this interval in seconds ...
MAX_INTERVAL = 60
# ... if this share of the intervals is the same
MIN_REGULAR = 0.8
# and it was so for this share of the counted time
MIN_COVERAGE = 0.5
MAX_BURSTS = 10

# --- Tuya: the first one is kept
TUYA = ("tuya", "tuya_smartlife", "tuya_cloud")
OFFLINE = ("", "0", "false", "no", "off", "offline")
TWIN = "twin:"
# fixes "bosest:<device>", the finding with the steps of the switch over
BOSEST = "bosest:"
BOSEST_DONE = "bosest_done"
BOSE = "bose_soundtouch"

# --- ondemand governor
ONDEMAND = "sys/devices/system/cpu/cpufreq/ondemand"
GOVERNOR = "sys/devices/system/cpu/cpufreq/policy0/scaling_governor"
# start script of older Raspberry Pi OS which sets the values after a start
INIT_SCRIPT = "etc/init.d/raspi-config"
INIT_VARIABLE = "CPU_ONDEMAND_DOWN_SAMPLING_FACTOR"
# seconds the clock is held: listed from, suggested
MIN_HOLD = 2
HOLD = 1
# percent of the time at the highest clock
MIN_MAX_SHARE = 10

TEXTS = {
    "DE": {
        "burst": "{d}: alle {i} s rund {n} Werte auf einmal",
        "burst_help": "Jedes Mal hat FHEM für einen Moment viel zu tun, auf dem "
        "Raspberry Pi geht dabei oft der Takt hoch. Wenn du die Werte nicht so "
        "oft brauchst, stell am Gerät einen längeren Abstand ein: Tasmota "
        "TelePeriod, Shelly (1. Generation) mqtt_update_period, ESPHome "
        "update_interval, viele fhempy- und FHEM-Module das Attribut interval.",
        "twin": "{d} ist doppelt angelegt, lokal und über die Cloud",
        "twin_cloud": "{d} ist doppelt über die Cloud angelegt",
        "twin_help": "{k} ({kt}) und {d} ({t}) sind dasselbe Tuya-Gerät, jede "
        "Änderung kommt zweimal an.",
        "twin_free": "In FHEM verwendet {d} keine Regel, kein Log und kein "
        "Attribut. Abschalten setzt „disable“, das Gerät bleibt erhalten. Im "
        "Dashboard, in der Timeline und in anderen fhempy-Seiten bitte selbst "
        "nachsehen. Danach „Jetzt speichern“.",
        "twin_used": "{d} wird noch verwendet in: {u}. Trag dort zuerst {k} ein, "
        "dann lässt sich {d} hier abschalten.",
        "twin_logged": "Mitgeschrieben von: {u}. Dort fehlt es danach.",
        "twin_done": "{n} doppelte Tuya-Geräte abgeschaltet",
        "twin_done_help": "Abgeschaltet: {l}. „Rückgängig“ schaltet sie wieder "
        "ein, „Passt so“ blendet das aus. Danach „Jetzt speichern“.",
        "failed": "Nicht geändert: {e}",
        "bosest": "{n} Bose-Lautsprecher: BOSEST durch bose_soundtouch ersetzen",
        "bosest_help": "BOSEST sieht bei jedem Lautsprecher alle 0,7 Sekunden "
        "nach, ob etwas gekommen ist. bose_soundtouch bekommt Änderungen vom "
        "Lautsprecher gemeldet und ersetzt auch die Bose-Cloud. Name, Raum und "
        "Attribute bleiben, der Lautsprecher startet einmal neu (etwa eine "
        "Minute). Stell alle um, gemischte Gruppen spielen nicht zusammen. "
        "Zurück geht es mit „set <Gerät> back_to_bosest“.",
        "bosest_done": "{n} Bose-Lautsprecher: Umstellung auf bose_soundtouch",
        "bosest_failed": "{d} wurde nicht umgestellt: {e}.",
        "ondemand": "Der Takt bleibt nach jeder Lastspitze {h} s ganz oben",
        "ondemand_help": "Der Computer, auf dem fhempy läuft, war seit dem Start "
        "{p} % der Zeit auf dem höchsten Takt. Eine kurze Lastspitze reicht, "
        "dann hält der Regler (ondemand) ihn {h} Sekunden. Eine kürzere "
        "Haltezeit senkt vor allem diese Zahl und vielleicht etwas die "
        "Temperatur, die Arbeit bleibt gleich. Echte Last sparen die anderen "
        "Hinweise hier. Die Befehle stehen unter „Details“.",
        "ondemand_try": "Im Terminal, gilt bis zum Neustart:",
        "ondemand_undo": "Rückgängig:",
        "ondemand_keep": "Dauerhaft:",
    },
    "EN": {
        "burst": "{d}: about {n} values at once every {i} s",
        "burst_help": "Each time FHEM is busy for a moment, on a Raspberry Pi "
        "the clock often goes up. If you don't need the values that often, set "
        "a longer interval on the device: Tasmota TelePeriod, Shelly (1st "
        "generation) mqtt_update_period, ESPHome update_interval, many fhempy "
        "and FHEM modules the attribute interval.",
        "twin": "{d} is defined twice, local and with the cloud",
        "twin_cloud": "{d} is defined twice with the cloud",
        "twin_help": "{k} ({kt}) and {d} ({t}) are the same Tuya device, every "
        "change comes twice.",
        "twin_free": "No rule, log or attribute in FHEM uses {d}. Turning it "
        "off sets “disable”, the device stays. Please check the dashboard, the "
        "timeline and other fhempy pages yourself. Save afterwards.",
        "twin_used": "{d} is still used in: {u}. Enter {k} there first, then "
        "{d} can be turned off here.",
        "twin_logged": "Logged by: {u}. It is missing there afterwards.",
        "twin_done": "{n} duplicate Tuya devices turned off",
        "twin_done_help": "Turned off: {l}. Undo turns them on again, Keep "
        "hides this. Save afterwards.",
        "failed": "Not changed: {e}",
        "bosest": "{n} Bose speakers: replace BOSEST with bose_soundtouch",
        "bosest_help": "BOSEST looks every 0.7 seconds for each speaker whether "
        "something came. bose_soundtouch is told about changes by the speaker "
        "and also replaces the Bose cloud. Name, room and attributes stay, the "
        "speaker restarts once (about a minute). Switch over all of them, "
        "mixed groups can't play together. “set <device> back_to_bosest” is the "
        "way back.",
        "bosest_done": "{n} Bose speakers: switch over to bose_soundtouch",
        "bosest_failed": "{d} wasn't switched over: {e}.",
        "ondemand": "The clock stays at its maximum for {h} s after each spike",
        "ondemand_help": "The computer fhempy runs on was at its highest clock "
        "{p} % of the time since its start. A short load spike is enough, then "
        "the governor (ondemand) holds it for {h} seconds. A shorter time "
        "mainly lowers this number and maybe the temperature a little, the "
        "work stays the same. The other notes here save real load. The "
        "commands are below “Details”.",
        "ondemand_try": "In a terminal, until the next restart:",
        "ondemand_undo": "Undo:",
        "ondemand_keep": "For good:",
    },
}


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def label(name, infos):
    return ((infos or {}).get(name) or {}).get("alias") or name


def finding(id_, title, help_, fixes, names, infos, detail=""):
    return {
        "id": id_,
        "level": "info",
        "kind": "load",
        "title": title,
        "detail": detail,
        "help": help_,
        "fixes": fixes,
        "links": [
            {
                "name": n,
                "label": label(n, infos),
                "type": str(((infos or {}).get(n) or {}).get("TYPE") or ""),
            }
            for n in dict.fromkeys(names)
        ],
    }


# --- devices which send everything at once --------------------------------------


def _regular_interval(intervals):
    """most frequent interval if MIN_REGULAR of all are about the same"""
    counts = {int(i): int(n) for i, n in (intervals or {}).items()}
    if not counts:
        return None

    def near(interval):
        # timers of small devices drift, FHEM may be busy
        off = max(1, interval // 10)
        return sum(n for i, n in counts.items() if abs(i - interval) <= off)

    best = max(counts, key=lambda i: (near(i), counts[i], -i))
    if best < 1 or near(best) < MIN_REGULAR * sum(counts.values()):
        return None
    return best


def bursts(counts, infos):
    """counts: aggregated counts of FHEM -> [{"name", "interval", "events"}]
    which send often and regularly, most events per second first"""
    seconds = float(counts.get("seconds") or 0)
    result = []
    for name, burst in (counts.get("bursts") or {}).items():
        info = infos.get(name)
        if info is None or info.get("TOOL"):
            continue
        # fhempy devices are devices of the home here, too
        if info.get("TYPE") in events.SKIP_TYPES - {"fhempy"}:
            continue
        interval = _regular_interval(burst.get("intervals"))
        if interval is None or interval > MAX_INTERVAL:
            continue
        if burst["bursts"] * interval < MIN_COVERAGE * seconds:
            continue
        average = int(round(burst["events"] / burst["bursts"]))
        result.append({"name": name, "interval": interval, "events": average})
    result.sort(key=lambda b: (-b["events"] / b["interval"], b["name"].lower()))
    return result


def burst_findings(found, known, lang, infos):
    """known: devices with a finding of their own (Shelly)"""
    listed = [b for b in found or [] if b["name"] in infos and b["name"] not in known]
    return [
        finding(
            f"burst:{b['name']}",
            text(
                lang,
                "burst",
                d=label(b["name"], infos),
                i=b["interval"],
                n=b["events"],
            ),
            text(lang, "burst_help"),
            [{"open": b["name"]}],
            [b["name"]],
            infos,
        )
        for b in listed[:MAX_BURSTS]
    ]


# --- the same Tuya device twice -------------------------------------------------


def _same_tuya_device(infos):
    """names of the enabled Tuya devices for each device id"""
    groups = {}
    for name, info in infos.items():
        module = info.get("FHEMPYTYPE")
        device_id = str(info.get("DEVICEID") or "")
        if module not in TUYA or device_id in ("", "0"):
            continue
        if str(info.get("disable", "0")) == "1":
            continue
        groups.setdefault(device_id, []).append(name)
    return groups.values()


def twins(infos):
    """[{"name", "keep"}]: name is the same Tuya device as keep, which works
    (local if possible)"""
    result = []
    for names in _same_tuya_device(infos):
        names.sort(key=lambda n: (TUYA.index(infos[n]["FHEMPYTYPE"]), n.lower()))
        keep = next((n for n in names if _online(infos[n])), None)
        if keep is None:
            continue
        for name in names:
            # a local device is never the one to turn off
            if name != keep and infos[name]["FHEMPYTYPE"] != "tuya":
                result.append({"name": name, "keep": keep})
    result.sort(key=lambda t: t["name"].lower())
    return result


def _online(info):
    online = (info.get("readings") or {}).get("online")
    if online is None:
        # tuya always has it once it is connected
        return info.get("FHEMPYTYPE") != "tuya"
    return str(online).lower() not in OFFLINE


def usage_command(names):
    """{name: [devices whose definition or attributes name it]}"""
    listed = ",".join(fhem.perlString(n) for n in names)
    return (
        f"my %u; my @n = ({listed}); foreach my $d (sort keys %defs) {{"
        " next if ($defs{$d}{TEMPORARY}); my $a = $attr{$d} // {};"
        " my $t = join(\"\\n\", $defs{$d}{DEF} // '', map { $a->{$_} // '' }"
        " grep { $_ ne 'comment' } keys %$a);"
        # index first: a pattern which changes with every name is compiled for
        # each device again, FHEM stood still for almost a second
        " foreach my $n (@n) { next if ($n eq $d || index($t, $n) < 0);"
        " push(@{$u{$n}}, $d) if ($t =~ /(?<![\\w.\\-])\\Q$n\\E(?![\\w\\-]|\\.\\w)/)"
        " } } to_json(\\%u)"
    )


def twin_usage(name, named, data):
    """named: answer of usage_command, data: answer of fhempy_eventUsers ->
    {"used": [...], "logged": [...]}"""
    used = set(named.get(name) or [])
    logged = set()
    device = data["devices"].get(name)
    if device is not None:
        readings = sorted(device.get("readings") or {})
        checked = events.check_device(device, readings, data["users"])
        for users in checked["risky"].values():
            used.update(users)
        logged.update(checked["logged"])
    return {"used": sorted(used), "logged": sorted(logged - used)}


def twin_findings(found, usage, applied, lang, infos, errors):
    """usage: {name: twin_usage()}, a device without it isn't offered"""
    result = []
    for twin in found:
        name, keep = twin["name"], twin["keep"]
        if name not in usage:
            continue
        used, logged = usage[name]["used"], usage[name]["logged"]
        d, k = label(name, infos), label(keep, infos)
        if d == k:
            d, k = name, keep
        local = infos[keep]["FHEMPYTYPE"] == "tuya"
        help_ = [
            text(
                lang,
                "twin_help",
                d=d,
                k=k,
                t=infos[name]["FHEMPYTYPE"],
                kt=infos[keep]["FHEMPYTYPE"],
            )
        ]
        if name in errors:
            help_.insert(0, text(lang, "failed", e=errors[name]))
        fixes = [{"open": name}]
        if used:
            help_.append(text(lang, "twin_used", d=d, k=k, u=", ".join(used)))
        else:
            help_.append(text(lang, "twin_free", d=d))
            fixes.insert(0, {"fix": TWIN + name, "label": "twin"})
        if logged:
            help_.append(text(lang, "twin_logged", u=", ".join(logged)))
        result.append(
            finding(
                TWIN + name,
                text(lang, "twin" if local else "twin_cloud", d=label(name, infos)),
                " ".join(help_),
                fixes,
                [name, keep, *used],
                infos,
            )
        )
    if applied:
        names = sorted(applied, key=str.lower)
        failed = [text(lang, "failed", e=errors[n]) for n in names if n in errors]
        listed = ", ".join(label(n, infos) for n in names)
        result.append(
            finding(
                "twin_done",
                text(lang, "twin_done", n=len(names)),
                " ".join([*failed, text(lang, "twin_done_help", l=listed)]),
                [
                    {"fix": "twin_keep", "label": "twinKeep"},
                    {"fix": "twin_undo", "label": "twinUndo"},
                ],
                names,
                infos,
            )
        )
    return result


# --- BOSEST ---------------------------------------------------------------------


def bosest_speakers(infos):
    # the main device (DEVICEID 0) only looks for speakers. disable doesn't
    # stop the timer
    return sorted(
        (
            name
            for name, info in infos.items()
            if info.get("TYPE") == "BOSEST" and str(info.get("DEVICEID") or "0") != "0"
        ),
        key=str.lower,
    )


def bosest_findings(infos, lang, switched=(), errors=None):
    """switched: speakers switched over by the doctor, the page shows their
    steps (www/fhempy/bose_soundtouch.js). errors: {name: text}"""
    speakers = bosest_speakers(infos)
    result = []
    if switched:
        done = finding(
            BOSEST_DONE,
            text(lang, "bosest_done", n=len(switched)),
            "",
            [{"fix": "bosest_keep", "label": "bosestKeep"}],
            switched,
            infos,
        )
        done["kind"] = "bose"
        done["setup"] = {"module": BOSE, "page": f"{BOSE}.js"}
        result.append(done)
    if speakers:
        failed = [
            text(lang, "bosest_failed", d=label(n, infos), e=errors[n])
            for n in speakers
            if n in (errors or {})
        ]
        result.append(
            finding(
                "bosest",
                text(lang, "bosest", n=len(speakers)),
                " ".join([*failed, text(lang, "bosest_help")]),
                [
                    {
                        "fix": BOSEST + n,
                        "label": "bosest" if len(speakers) == 1 else "bosestOne",
                        "name": label(n, infos),
                    }
                    for n in speakers
                ],
                speakers,
                infos,
            )
        )
    return result


# --- ondemand governor ----------------------------------------------------------


def ondemand(root="/"):
    """{"hold": seconds, "share": percent at the highest clock since the
    start, "factor", "wanted", "keep": init script reads the value} of a
    computer which holds the highest clock long, else None. Blocking."""
    if (sysinfo.read_text(root, GOVERNOR) or "").strip() != "ondemand":
        return None
    factor = sysinfo.read_int(root, f"{ONDEMAND}/sampling_down_factor") or 0
    rate = sysinfo.read_int(root, f"{ONDEMAND}/sampling_rate") or 0
    if rate <= 0:
        return None
    hold = factor * rate / 1e6
    shares = sysinfo.clock_shares({}, sysinfo.time_in_state(root))
    if hold < MIN_HOLD or len(shares) < 2:
        return None
    share = shares.get(max(shares), 0)
    if share < MIN_MAX_SHARE:
        return None
    script = sysinfo.read_text(root, INIT_SCRIPT) or ""
    return {
        "hold": round(hold),
        "share": round(share),
        "factor": factor,
        "wanted": max(1, round(HOLD * 1e6 / rate)),
        "keep": INIT_VARIABLE in script,
    }


def ondemand_findings(state, lang):
    if not state:
        return []
    path = os.path.join("/", ONDEMAND, "sampling_down_factor")
    lines = [
        text(lang, "ondemand_try"),
        f"echo {state['wanted']} | sudo tee {path}",
        text(lang, "ondemand_undo"),
        f"echo {state['factor']} | sudo tee {path}",
    ]
    if state["keep"]:
        lines += [
            text(lang, "ondemand_keep"),
            f"echo '{INIT_VARIABLE}={state['wanted']}' | "
            "sudo tee -a /etc/default/cpu_governor",
        ]
    return [
        finding(
            "ondemand",
            text(lang, "ondemand", h=state["hold"]),
            text(lang, "ondemand_help", h=state["hold"], p=state["share"]),
            [],
            [],
            {},
            detail="\n".join(lines),
        )
    ]
