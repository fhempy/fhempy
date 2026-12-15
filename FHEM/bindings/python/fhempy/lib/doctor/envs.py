"""Own Python environments of fhempy worker groups (.fhempy/workers/<group>/venv).

A module whose requirements conflict with the core gets its own environment,
often a few hundred MB. When its devices are deleted the environment stays.
The doctor lists environments whose modules have no device any more and can
remove them; fhempy creates them again when the module is used again.
Blocking functions, doctor.py runs them in a thread.
"""

import os
import shutil

from ..core import worker_groups, workers


def _size(path):
    total = 0
    for root, _, files in os.walk(path):
        for file in files:
            try:
                total += os.lstat(os.path.join(root, file)).st_size
            except OSError:
                pass
    return total


def scan(used_types, base=None, assigner=None):
    """[{group, modules, size, path}] of environments whose modules have no
    device (used_types: FHEMPYTYPE of all devices). Sizes are only computed
    for those, walking a big environment takes a while on a Raspberry Pi."""
    base = base or workers.workers_dir()
    try:
        groups = sorted(
            entry
            for entry in os.listdir(base)
            if os.path.isdir(os.path.join(base, entry, "venv"))
        )
    except FileNotFoundError:
        return []
    if not groups:
        return []
    assigner = assigner or worker_groups.GroupAssigner()
    used_groups = {assigner.assigned_group(t) for t in used_types if t}
    result = []
    for group in groups:
        if group in used_groups:
            continue
        families = assigner.families_in(group)
        modules = sorted(
            {m for key in families for m in assigner.families().members(key)}
        ) or [group]
        if any(m in used_types for m in modules):
            continue
        path = os.path.join(base, group, "venv")
        result.append(
            {"group": group, "modules": modules, "size": _size(path), "path": path}
        )
    return result


def remove(group, base=None):
    """removes the environment of a group, '' or an error text"""
    base = base or workers.workers_dir()
    if not group or group in (".", "..") or "/" in group or os.sep in group:
        return f"invalid group {group}"
    path = os.path.join(base, group, "venv")
    if not os.path.isdir(path):
        return f"{group} has no environment"
    shutil.rmtree(path)
    return ""
