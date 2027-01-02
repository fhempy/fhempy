"""RAM of FHEM, of fhempy and of the modules which use most of it.

Processes share memory (program files, libraries, the workers of fhempy a lot
more). Summing up their RSS counts it several times, so the kernel's PSS is
used: each process gets its part of what it shares. All functions read files
and run in a thread."""

import asyncio
import os

from ..core import child_process, memory_usage, workers
from . import sysinfo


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


def chain(pid, known, own):
    """[pid, its parent, ...] up to the child of own, [] if own didn't start
    pid"""
    result = []
    while pid in known and pid != own:
        result.append(pid)
        pid = known[pid][0]
    return result if pid == own else []


def descendants(own, known):
    """{pid: chain(pid)} of all processes own started, also indirectly"""
    chains = {pid: chain(pid, known, own) for pid in known}
    return {pid: entries for pid, entries in chains.items() if entries}


def module_processes():
    """{pid: module} of the workers and the programs modules started (in the
    event loop, which changes the workers)"""
    result = child_process.modules.copy()
    router = workers.get_router()
    if router is not None:
        types = {}
        for device in router.devices.values():
            types.setdefault(device["group"], set()).add(device["type"])
        for group, worker in router.workers.items():
            pid = getattr(worker.proc, "pid", None)
            if pid is not None:
                result[pid] = "+".join(sorted(types.get(group, ()))) or group
    return result


def usage(root, own, processes, modules):
    """{"fhem": bytes or None, "fhempy": bytes, "modules": {name: bytes}}

    own: pid of fhempy, processes: sysinfo.processes(), modules:
    module_processes(). fhempy counts with all programs it started, modules
    only has those with an own process."""
    fhem = [pid for pid, entry in processes.items() if entry[0] == "FHEM"]
    result = {
        "fhem": sum(sysinfo.process_memory(root, pid) for pid in fhem) or None,
        "fhempy": sysinfo.process_memory(root, own),
        "modules": {},
    }
    try:
        started = descendants(own, parents(root))
    except OSError:
        return result
    for pid, entries in started.items():
        size = sysinfo.process_memory(root, pid)
        result["fhempy"] += size
        module = next((modules[p] for p in entries if p in modules), None)
        if module is not None:
            result["modules"][module] = result["modules"].get(module, 0) + size
    return result


async def measure(root, processes):
    return await asyncio.to_thread(
        usage, root, os.getpid(), processes, module_processes()
    )


def biggest_modules(own_processes, measured, count):
    """[(name, bytes)], biggest first

    own_processes: "modules" of usage(), measured: result of
    memory_usage.measure() for the modules in the main process"""
    total = dict(own_processes)
    for ((kind, name), _), size in measured["sizes"].items():
        if kind == memory_usage.DEVICE:
            total[name] = total.get(name, 0) + size
    return sorted(total.items(), key=lambda entry: (-entry[1], entry[0]))[:count]
