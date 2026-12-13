"""Run heavy background work (firmware builds, package installs) gently.

Compiling an ESPHome firmware or building a Python package from source can
use all CPU cores and more memory than a small Raspberry Pi has. The system
then swaps so much that SSH, FHEM and fhempy no longer answer. Such programs
run with the lowest CPU and IO priority and, if there is little memory, with
fewer parallel compiler jobs.
"""

import functools
import os
import shutil
import subprocess
import sys

NICE = 19
# memory of one compiler job (g++ of an ESP32 firmware needs several hundred MB)
MEMORY_PER_JOB = 1024 * 1024 * 1024

# variables which limit the parallel jobs of the build tools
JOB_VARIABLES = (
    # ESPHome default of esphome: compile_process_limit (PlatformIO, ninja)
    "ESPHOME_DEFAULT_COMPILE_PROCESS_LIMIT",
    "PLATFORMIO_RUN_JOBS",
    "IDF_PY_BUILD_JOBS",
    "CMAKE_BUILD_PARALLEL_LEVEL",
    # uv builds several source packages at once
    "UV_CONCURRENT_BUILDS",
    # Rust parts of packages like cryptography
    "CARGO_BUILD_JOBS",
)


def total_memory():
    """Total memory in bytes, None if unknown"""
    try:
        with open("/proc/meminfo", encoding="ascii") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def cpu_count():
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return os.cpu_count() or 1


def build_jobs(memory=None, cpus=None):
    """Parallel compiler jobs the memory allows, None if all CPUs may be used"""
    memory = total_memory() if memory is None else memory
    cpus = cpu_count() if cpus is None else cpus
    if memory is None:
        return None
    jobs = max(1, memory // MEMORY_PER_JOB)
    if jobs >= cpus:
        return None
    return int(jobs)


def environ(env=None, jobs=-1):
    """Copy of env (default os.environ) with limited compiler jobs.

    Values the user set are kept."""
    env = dict(os.environ if env is None else env)
    if jobs == -1:
        jobs = build_jobs()
    if jobs is None:
        return env
    for name in JOB_VARIABLES:
        env.setdefault(name, str(jobs))
    if "-j" not in env.get("MAKEFLAGS", ""):
        env["MAKEFLAGS"] = (env.get("MAKEFLAGS", "") + f" -j{jobs}").strip()
    return env


def _works(prefix):
    true = shutil.which("true")
    if true is None:
        return False
    try:
        return subprocess.run([*prefix, true], timeout=10, check=False).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


@functools.cache
def _prefix():
    """Checked once: a prefix which fails would keep the program from starting.

    Runs a short process, call it outside of the event loop."""
    if os.name != "posix":
        return ()
    prefix = []
    ionice = shutil.which("ionice") if sys.platform == "linux" else None
    if ionice:
        # idle: only uses the disk when nobody else needs it, -t: start the
        # program anyway if the kernel refuses it (util-linux, not busybox)
        for candidate in ([ionice, "-t", "-c", "3"], [ionice, "-c", "3"]):
            if _works(candidate):
                prefix += candidate
                break
    nice = shutil.which("nice")
    if nice and _works([nice, "-n", str(NICE)]):
        prefix += [nice, "-n", str(NICE)]
    return tuple(prefix)


def command(args):
    """args run with the lowest CPU and IO priority, their children inherit it.

    ionice and nice exec the program, it keeps the process id. Blocks the
    first time (see _prefix)."""
    return list(_prefix()) + list(args)
