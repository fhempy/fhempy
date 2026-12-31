"""Run heavy background work (firmware builds, package installs) gently.

Compiling an ESPHome firmware or building a Python package from source can
use all CPU cores and more memory than a small Raspberry Pi has. The system
then swaps so much that SSH, FHEM and fhempy no longer answer. Such programs
run with the lowest CPU and IO priority and, if there is little memory, with
fewer parallel compiler jobs.

run() and run_async() also stop an installation before the memory runs out, but
never while it replaces files: the old version would be damaged then.
bin/start_fhempy.py does the same for the first installation of fhempy.
"""

import asyncio
import functools
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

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
    # threads which install and compile the files (.pyc)
    "UV_CONCURRENT_INSTALLS",
    # Rust parts of packages like cryptography
    "CARGO_BUILD_JOBS",
)

MB = 1024 * 1024
# below this much available memory an installation is announced as slow
LOW_MEMORY = 200 * MB
# seconds with (almost) no memory left until an installation is stopped
OUT_OF_MEMORY_SECONDS = 3
# seconds of permanent swapping until an installation is stopped, and the pages
# per second read back from swap which count as such
SWAPPING_SECONDS = 20
SWAPPING_PAGES = 500

OUT_OF_MEMORY_HINT = (
    "stopped, not enough memory. Stop other programs or restart the computer, "
    "then try again"
)


class OutOfMemory(Exception):
    """The program was stopped before the system ran out of memory."""

    def __init__(self):
        super().__init__(OUT_OF_MEMORY_HINT)


def _read_proc(path, name):
    """Number behind name in e.g. /proc/meminfo, None if unknown"""
    try:
        with open(path, encoding="ascii") as f:
            for line in f:
                fields = line.replace(":", " ").split()
                if len(fields) > 1 and fields[0] == name:
                    return int(fields[1])
    except (OSError, ValueError):
        pass
    return None


def _memory(name):
    kb = _read_proc("/proc/meminfo", name)
    return None if kb is None else kb * 1024


def total_memory():
    """Total memory in bytes, None if unknown"""
    return _memory("MemTotal")


def available_memory():
    """Memory in bytes programs can still get without swapping, None if unknown"""
    return _memory("MemAvailable")


def low_memory_note():
    """Text for the user if there is little memory for an installation, or ''"""
    available = available_memory()
    if available is None or available >= LOW_MEMORY:
        return ""
    return f" (only {available // MB} MB memory available, can take long)"


def _swapped_in():
    return _read_proc("/proc/vmstat", "pswpin") or 0


class MemoryGuard:
    """Tells when a program has to stop to keep the system reachable.

    The time between two checks counts, not their number: on a system which
    hangs already the checks are late, too."""

    def __init__(self):
        self.last = time.monotonic()
        self.pages = _swapped_in()
        self.empty = 0
        self.swapping = 0

    def exhausted(self):
        now = time.monotonic()
        seconds = max(now - self.last, 0.001)
        self.last = now
        pages = _swapped_in()
        rate = (pages - self.pages) / seconds
        self.pages = pages
        total, available = total_memory(), available_memory()
        if total is None or available is None:
            return False
        # 46 MB with 1 GB, never more than 64 MB
        floor = min(64 * MB, max(32 * MB, total // 20))
        self.empty = self.empty + seconds if available < floor else 0
        # swapping in while there is memory left is normal
        swapping = rate >= SWAPPING_PAGES and available < total * 0.15
        self.swapping = self.swapping + seconds if swapping else 0
        return self.empty >= OUT_OF_MEMORY_SECONDS or self.swapping >= SWAPPING_SECONDS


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


# Output of uv and pip. From "Resolved" on uv may replace files, unless it
# announces that something has to be loaded or built first.
_REPLACES_SOON = re.compile(r"Resolved \d+ package")
_PREPARES = re.compile(r"\s*(Downloading|Building) ")
_REPLACES = re.compile(r"Prepared \d+ package|Installing collected packages")
# output which only --quiet hides, it doesn't belong into error messages
_PROGRESS = re.compile(
    r"\s*(Using Python |Resolved \d|Prepared \d|Checked \d|Uninstalled \d"
    r"|Installed \d|(Downloading|Downloaded|Building|Built) |[-+~] \S+==)"
)

# sh sets what the program and its children inherit. autogroup: the scheduler
# shares the CPU between sessions first, nice alone only counts within a session.
# oom_score_adj: if memory runs out the kernel ends the installation first.
_WRAPPER = (
    "{ echo 19 >/proc/self/autogroup; echo 1000 >/proc/self/oom_score_adj; }"
    ' 2>/dev/null; exec "$@"'
)


class _Installation:
    """One running uv or pip"""

    def __init__(self, args, env):
        # the progress shows when files are replaced
        args = command([arg for arg in args if arg != "--quiet"])
        if sys.platform == "linux":
            args = ["/bin/sh", "-c", _WRAPPER, "sh", *args]
        self.replacing = False
        self._final = False
        self._lock = threading.Lock()
        self.output = {"stdout": [], "stderr": []}
        self.process = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            # an own process group, to stop it with all compilers it started
            start_new_session=os.name == "posix",
        )
        self._readers = [
            threading.Thread(target=self._read, args=(name,), daemon=True)
            for name in self.output
        ]
        for reader in self._readers:
            reader.start()

    def _read(self, name):
        with getattr(self.process, name) as stream:
            for line in stream:
                self.output[name].append(line)
                self._progress(line.decode("utf-8", "replace"))

    def _progress(self, line):
        with self._lock:
            if self._final:
                return
            if _REPLACES.match(line):
                self.replacing = self._final = True
            elif _REPLACES_SOON.match(line):
                self.replacing = True
            elif _PREPARES.match(line):
                self.replacing = False
            else:
                return
            self._protect(self.replacing)

    def _protect(self, protect):
        """The kernel must not choose it either while it replaces files"""
        try:
            path = f"/proc/{self.process.pid}/oom_score_adj"
            with open(path, "w", encoding="ascii") as f:
                f.write("0" if protect else "1000")
        except OSError:
            pass

    def stop_if_harmless(self):
        """False if it replaces files, they would be damaged"""
        with self._lock:
            if self.replacing:
                return False
            self.kill()
            return True

    def kill(self):
        try:
            if os.name == "posix":
                os.killpg(self.process.pid, signal.SIGKILL)
            else:
                self.process.kill()
        except ProcessLookupError:
            pass

    def result(self):
        for reader in self._readers:
            reader.join(5)
        errors = [
            line
            for line in self.output["stderr"]
            if not _PROGRESS.match(line.decode("utf-8", "replace"))
        ]
        return (
            self.process.returncode,
            b"".join(self.output["stdout"]),
            b"".join(errors),
        )


def run(args, env=None, timeout=None, cancelled=None):
    """Run uv or pip with the lowest priority, returns (returncode, stdout, stderr).

    Raises OutOfMemory if it was stopped to keep the system reachable and
    subprocess.TimeoutExpired after timeout seconds. Setting the
    threading.Event cancelled stops it, too. Blocks, see run_async."""
    installation = _Installation(args, env)
    process = installation.process
    guard = MemoryGuard()
    end = None if timeout is None else time.monotonic() + timeout
    try:
        while True:
            try:
                process.wait(1)
                break
            except subprocess.TimeoutExpired:
                if guard.exhausted() and installation.stop_if_harmless():
                    raise OutOfMemory() from None
                if end is not None and time.monotonic() >= end:
                    raise subprocess.TimeoutExpired(args, timeout) from None
                if cancelled is not None and cancelled.is_set():
                    break
    finally:
        if process.returncode is None:
            installation.kill()
            process.wait()
    if process.returncode == -signal.SIGKILL and not (
        cancelled is not None and cancelled.is_set()
    ):
        # the kernel was faster
        raise OutOfMemory()
    return installation.result()


async def run_async(args, env=None, timeout=None):
    """run() in a thread, the program is stopped if the task is cancelled"""
    cancelled = threading.Event()
    try:
        return await asyncio.to_thread(run, args, env, timeout, cancelled)
    except asyncio.CancelledError:
        cancelled.set()
        raise
