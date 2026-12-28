"""Which devices cause load spikes in FHEM, whatever their type.

FHEM measures its own CPU time for some minutes (fhempy_measureSpikes in
10_fhempy.pm) and tells for each spike which device started it and where the
time went. Pure functions, doctor.py talks to FHEM.
"""

from . import checks, load

# seconds: length of a measurement, the first one after the start, pause
MEASURE = 300
DELAY = 900
INTERVAL = 6 * 3600
# a device is a finding from this many spikes per hour (each one can hold the
# highest clock for seconds)
MIN_PER_HOUR = 24
MAX_FINDINGS = 5
MAX_ROWS = 50
WORKERS = 3
# percent of the time of a spike from which another device is named as busy
MIN_WORKER_SHARE = 10

# findings which already suggest something for a device
COVERED_KINDS = ("load", "events", "presence", "sysmon", "zigbee")

TEXTS = {
    "DE": {
        "title": "{d}: rund {n} Lastspitzen pro Stunde",
        "busy": "FHEM ist jedes Mal etwa {ms} ms beschäftigt.",
        "own": "Wenn du die Werte nicht so oft brauchst, stell am Gerät einen "
        "längeren Abstand ein (oft das Attribut interval).",
        "others": "Einen großen Teil davon brauchen Geräte, die auf die Events "
        "reagieren: {w}. Ein engeres Suchmuster dort oder "
        "weniger Events (event-on-change-reading) sparen diese Arbeit.",
        "rule": "Sieh nach, ob {d} so oft laufen muss.",
        "fhem": "FHEM selbst",
        "detail": "Rechenzeit in den Spitzen:",
    },
    "EN": {
        "title": "{d}: about {n} load spikes per hour",
        "busy": "FHEM is busy for about {ms} ms each time.",
        "own": "If you don't need the values that often, set a longer interval "
        "on the device (often the attribute interval).",
        "others": "Devices which react to the events need a large part of it: "
        "{w}. A narrower pattern there or fewer events "
        "(event-on-change-reading) save this work.",
        "rule": "Check whether {d} has to run that often.",
        "fhem": "FHEM itself",
        "detail": "CPU time in the spikes:",
    },
}


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def report(result, measured):
    """result of FHEM -> what is kept, the device with most spikes first"""
    seconds = float((result or {}).get("seconds") or 0)
    if seconds <= 0:
        return None
    rows = []
    for name, cause in (result.get("causes") or {}).items():
        spikes = int(cause["spikes"])
        workers = sorted(
            ((str(w), float(ms)) for w, ms in (cause.get("workers") or {}).items()),
            key=lambda w: (-w[1], w[0]),
        )
        total = sum(ms for _, ms in workers) or 1
        rows.append(
            {
                "device": name,
                "spikes": spikes,
                "per_hour": round(spikes * 3600 / seconds),
                "ms": round(float(cause["ms"]) / spikes),
                # [device ("": FHEM itself), percent]
                "workers": [
                    [w, share]
                    for w, ms in workers[:WORKERS]
                    if (share := round(100 * ms / total)) > 0
                ],
            }
        )
    rows.sort(key=lambda r: (-r["spikes"], -r["ms"], r["device"].lower()))
    return {
        "measured": measured,
        "seconds": round(seconds),
        "cpu": round(float(result.get("cpu") or 0), 1),
        "spikes": int(result.get("spikes") or 0),
        "web": int(result.get("web") or 0),
        "rows": rows[:MAX_ROWS],
    }


def covered(findings):
    """devices for which another finding already suggests something"""
    return {
        link["name"]
        for f in findings
        if f["kind"] in COVERED_KINDS and not f["id"].startswith("spikes:")
        for link in f.get("links") or []
    }


def rows(last, known, infos, lang):
    """the ranking for the page"""

    def name(device):
        return load.label(device, infos) if device else text(lang, "fhem")

    return [
        dict(
            row,
            label=name(row["device"]),
            workers=[{"label": name(w), "share": share} for w, share in row["workers"]],
            suggestion=row["device"] in known,
        )
        for row in (last or {}).get("rows", [])
    ]


def findings(last, known, lang, infos):
    """devices with many spikes which have no suggestion of their own"""
    result = []
    for row in (last or {}).get("rows", []):
        name = row["device"]
        if name not in infos or name in known or row["per_hour"] < MIN_PER_HOUR:
            continue
        label = load.label(name, infos)
        others = [
            w
            for w, share in row["workers"]
            if w not in ("", name) and share >= MIN_WORKER_SHARE
        ]
        help_ = [text(lang, "busy", ms=row["ms"])]
        if others:
            names = ", ".join(load.label(w, infos) for w in others)
            help_.append(text(lang, "others", w=names))
        rule = infos[name].get("TYPE") in checks.RULE_TYPES
        help_.append(text(lang, "rule" if rule else "own", d=label))
        detail = [text(lang, "detail")] + [
            f"{share} % {load.label(w, infos) if w else text(lang, 'fhem')}"
            for w, share in row["workers"]
        ]
        result.append(
            load.finding(
                f"spikes:{name}",
                text(lang, "title", d=label, n=row["per_hour"]),
                " ".join(help_),
                [{"open": name}, {"fix": "spikes_measure"}],
                [name, *others],
                infos,
                detail="\n".join(detail),
            )
        )
    return result[:MAX_FINDINGS]
