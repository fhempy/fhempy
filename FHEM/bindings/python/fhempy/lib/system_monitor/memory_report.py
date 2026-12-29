"""get memory: the memory of the fhempy process as text.

The numbers come from core/memory_usage.py. The first measurement after the
start of fhempy is kept: later ones show how much each part has grown."""

import asyncio
import datetime
import os
import time

from ..core import memory_usage, workers
from . import sysinfo

# a get measures again when the last result is this old (s)
MAX_AGE = 300
MB = 1024 * 1024
# smaller parts are only summed up
MIN_SIZE = MB // 2
MIN_DETAIL = MB
MIN_GROWTH = MB // 10
MAX_ROWS = 25
MAX_DETAILS = 4
WIDTH = 52

TEXTS = {
    "DE": {
        "none": "Der Speicher wird jetzt im Hintergrund gemessen. Bitte in etwa "
        "einer Minute noch einmal aufrufen (auf einem Raspberry Pi kann es "
        "länger dauern).",
        "running": "Eine neue Messung läuft, bitte gleich noch einmal aufrufen.",
        "title": "Hauptprozess von fhempy: {rss} MB, gemessen {time}",
        "since": "Veränderung seit der ersten Messung: {time}",
        "incomplete": "Die Messung wurde abgebrochen, weil sie mehr fand, als der "
        "Prozess belegt. Die Werte sind unvollständig.",
        "parts": "Aufteilung",
        "python": "Daten und Code in Python (Tabellen unten)",
        "native": "Bibliotheken in C",
        "program": "Programmdateien",
        "rest": "Lücken und nicht zuzuordnen",
        "device": "Module mit ihren Geräten",
        "core": "Kern von fhempy",
        "library": "Bibliotheken",
        "others": "{n} weitere",
        "biggest": "Größte Sammlungen",
        "entries": "{n} Einträge",
        "processes": "Weitere Prozesse von fhempy",
        "hint": "Gemeinsam genutzte Objekte zählen dort, wo sie zuerst gefunden "
        "wurden.",
    },
    "EN": {
        "none": "The memory is measured in the background now. Please call this "
        "again in about a minute (it can take longer on a Raspberry Pi).",
        "running": "A new measurement is running, please call this again soon.",
        "title": "Main process of fhempy: {rss} MB, measured {time}",
        "since": "Change since the first measurement: {time}",
        "incomplete": "The measurement was stopped because it found more than the "
        "process uses. The values are incomplete.",
        "parts": "Parts",
        "python": "Data and code in Python (tables below)",
        "native": "Libraries in C",
        "program": "Program files",
        "rest": "Gaps and not assignable",
        "device": "Modules with their devices",
        "core": "Core of fhempy",
        "library": "Libraries",
        "others": "{n} others",
        "biggest": "Biggest collections",
        "entries": "{n} entries",
        "processes": "Other processes of fhempy",
        "hint": "Shared objects count where they were found first.",
    },
}

# the process is the same for all devices of this module
first = None
last = None
_lock = asyncio.Lock()


def is_old(result, now):
    return result is None or now - result["time"] > MAX_AGE


async def measure():
    global first, last
    # fhem_pythonbinding imports the modules
    from .. import fhem_pythonbinding

    async with _lock:
        if not is_old(last, time.time()):
            return
        result = await memory_usage.measure(fhem_pythonbinding.loadedModuleInstances)
        router = workers.get_router()
        groups = worker_groups(router.workers) if router is not None else {}
        result["processes"] = await asyncio.to_thread(processes, os.getpid(), groups)
        last = result
        if first is None:
            # only what is compared later
            first = {
                key: result[key]
                for key in ("time", "process", "python", "native", "program", "rest")
            }
            first["owners"] = owners(result["sizes"])[0]


# --- other processes ---------------------------------------------------------


def worker_groups(running):
    """{pid: name of the worker}"""
    pids = {getattr(w.proc, "pid", None): group for group, w in running.items()}
    pids.pop(None, None)
    return pids


def parents(root="/"):
    """{pid: (pid of the parent, name)}"""
    result = {}
    for pid in filter(str.isdigit, os.listdir(os.path.join(root, "proc"))):
        stat = sysinfo.read_text(root, f"proc/{pid}/stat") or ""
        fields = stat[stat.rfind(")") + 2 :].split()
        if len(fields) > 1:
            comm = stat[stat.find("(") + 1 : stat.rfind(")")]
            result[int(pid)] = (int(fields[1]), comm)
    return result


def program_name(comm, cmdline):
    """the script of a Python process"""
    if comm.startswith("python"):
        for part in cmdline.split("\0")[1:]:
            if part.endswith(".py"):
                return os.path.basename(part)
    return comm


def processes(own, groups):
    """[(bytes, name)] of all processes fhempy started, biggest first. Memory
    shared by several processes counts in parts (PSS)."""
    try:
        known = parents()
    except OSError:
        return []
    result = []
    for pid, (parent, name) in known.items():
        chain = parent
        while chain != own and chain in known:
            chain = known[chain][0]
        if chain != own:
            continue
        size = memory_usage.smaps(pid).get("Pss")
        if size:
            cmdline = sysinfo.read_text("/", f"proc/{pid}/cmdline") or ""
            result.append((size, groups.get(pid) or program_name(name, cmdline)))
    return sorted(result, reverse=True)


# --- text ----------------------------------------------------------------------


def owners(sizes):
    """({owner: bytes}, {owner: [(bytes, name)], biggest first})"""
    total, details = {}, {}
    for (owner, name), size in sizes.items():
        total[owner] = total.get(owner, 0) + size
        details.setdefault(owner, []).append((size, name))
    for entries in details.values():
        entries.sort(reverse=True)
    return total, details


def time_text(value):
    return datetime.datetime.fromtimestamp(value).strftime("%d.%m. %H:%M")


def row(name, size, before=None, indent=2):
    """one line of a table, before: size in the first measurement"""
    name = " " * indent + name
    line = f"{name[:WIDTH]:<{WIDTH}} {size / MB:8.1f} MB"
    if before is not None and abs(size - before) >= MIN_GROWTH:
        line += f" {(size - before) / MB:+8.1f}"
    return line


def table(kind, total, details, before, texts):
    """before: {owner: bytes} of the first measurement or None"""
    rows = sorted(
        ((size, owner) for owner, size in total.items() if owner[0] == kind),
        reverse=True,
    )
    if not rows:
        return []
    whole = sum(size for size, _ in rows)
    old = None
    if before is not None:
        old = sum(size for owner, size in before.items() if owner[0] == kind)
    lines = ["", row(texts[kind], whole, old, indent=0)]
    shown = [entry for entry in rows if entry[0] >= MIN_SIZE][:MAX_ROWS]
    for size, owner in shown:
        lines.append(row(owner[1], size, before and before.get(owner, 0)))
        for part, name in details[owner][:MAX_DETAILS]:
            if part >= MIN_DETAIL and name != memory_usage.CODE:
                lines.append(row(name, part, indent=6))
    others = rows[len(shown) :]
    if others:
        name = texts["others"].format(n=len(others))
        lines.append(row(name, sum(size for size, _ in others)))
    return lines


def report(result, start, running, lang):
    texts = TEXTS.get(lang, TEXTS["EN"])
    if result is None:
        return texts["none"]
    lines = [texts["running"], ""] if running else []
    lines.append(
        texts["title"].format(
            rss=round(result["process"] / MB), time=time_text(result["time"])
        )
    )
    if not result.get("complete", True):
        lines.append(texts["incomplete"])
    if start is not None and start["time"] == result["time"]:
        start = None
    if start is not None:
        lines.append(texts["since"].format(time=time_text(start["time"])))
    lines += ["", row(texts["parts"], result["process"], _old(start, "process"), 0)]
    for key in ("python", "native", "program", "rest"):
        lines.append(row(texts[key], result[key], _old(start, key)))
    total, details = owners(result["sizes"])
    before = start["owners"] if start else None
    for kind in (memory_usage.DEVICE, memory_usage.CORE, memory_usage.LIBRARY):
        lines += table(kind, total, details, before, texts)
    if result["biggest"]:
        lines += ["", texts["biggest"]]
        for length, _, kind, owner, name in result["biggest"]:
            entries = texts["entries"].format(n=length)
            lines.append(f"  {owner[1]} {name}: {kind}, {entries}")
    if result["processes"]:
        lines += ["", texts["processes"]]
        lines += [row(name, size) for size, name in result["processes"]]
    lines += ["", texts["hint"]]
    return "\n".join(lines)


def _old(start, key):
    return start[key] if start else None
