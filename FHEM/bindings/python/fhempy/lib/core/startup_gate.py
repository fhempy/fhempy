"""Staged start of fhempy devices on a busy system.

FHEM defines all fhempy devices right after connecting. fhempy loads them
at the same time: imports, dependency checks, cloud logins and child
processes (Matter server, Zigbee2MQTT, ...) all start within seconds. On a
Raspberry Pi that is still busy booting (or swapping) this makes FHEM and SSH
unresponsive for minutes.

At the first Define after connecting the system load is measured. Under
normal load nothing changes, all devices load at once like before. If the
system is busy, the devices are loaded one after another: before each device
the load is measured again and the next device only starts once the system
has calmed down. Light modules come first, heavy ones (Matter, Zigbee2MQTT,
timeline, ...) last. The whole staged start is limited to MAX_DURATION, the
remaining devices are loaded right away afterwards, so nothing waits forever.

Waiting devices show "waiting for lower system load" in their state, the
BindingsIo device shows the progress in the reading startup.

Busy means one of (measured over SAMPLE_SECONDS):
- tasks waited for a CPU (PSI /proc/pressure/cpu "some") >= CPU_PRESSURE,
  without PSI the CPUs were busy >= CPU_BUSY and more tasks were runnable
  than there are CPUs
- tasks waited for I/O (PSI /proc/pressure/io "some") >= IO_PRESSURE,
  e.g. an SD card busy with apt or the boot
- the system swaps >= SWAP_PAGES pages/s or less than MEM_AVAILABLE of the
  memory is available
- only for the decision at start: the 1 minute load average is >=
  LOAD_PER_CPU per CPU (it lags a minute, too slow between devices)
- FHEM itself is busy: it answers a websocket ping only after FHEM_SLOW.
  FHEM runs on one CPU, on a computer with several CPUs a FHEM busy with
  its own start doesn't show up in the system load. FHEM answers the ping
  in its main loop, so the delay is exactly what every fhempy command to
  FHEM waits right now.

PSI only reports when pressure exceeds a threshold, never when it drops, so
the calm system can't be awaited as an event. The load is only sampled while
devices wait during a staged start: a few tiny /proc files per second.

Worker processes load their own devices. A lock file serializes the loading
across all fhempy processes, so a staged start loads one device at a time.
"""

import asyncio
import fcntl
import itertools
import logging
import os
import time

logger = logging.getLogger(__name__)

# whole staged start at most (s), afterwards all remaining devices load
MAX_DURATION = 30 * 60
# Defines received this long after connecting belong to the start (s)
STARTUP_WINDOW = 120
# a device keeps its turn at most this long, e.g. a dependency installation (s)
TURN_LEASE = 180
# load measurement window (s)
SAMPLE_SECONDS = 1.0
# wait between two load measurements while the system is busy (s)
BUSY_RETRY = 2.0

CPU_PRESSURE = 0.30
IO_PRESSURE = 0.50
CPU_BUSY = 0.90
SWAP_PAGES = 100
MEM_AVAILABLE = 0.10
LOAD_PER_CPU = 1.5
# FHEM answers a ping later than this: FHEM is busy (s)
FHEM_SLOW = 3.0
# no answer to the ping within this time counts as busy (s)
FHEM_PROBE_TIMEOUT = 15.0

WAITING_STATE = "waiting for lower system load"
# FHEMPY_STAGED_START=0 turns the staged start off (inherited by workers)
DISABLE_ENV = "FHEMPY_STAGED_START"

# loaded last: start child processes, read big databases or build catalogs
HEAVY_TYPES = frozenset(
    {
        "matter",
        "matter_bridge",
        "zigbee2mqtt",
        "esphome",
        "timeline",
        "habits",
        "doctor",
        "search",
        "dashboard",
        "doif_editor",
        "home_organizer",
        "voice_assistant",
        "ble_monitor",
        "homekit",
        "remote_access",
        "wireguard",
        "wireguard_client",
        "bose_soundtouch",
    }
)

PROC = "/proc"


def _read(path):
    try:
        with open(path, encoding="ascii") as f:
            return f.read()
    except OSError:
        # missing or PSI disabled (EOPNOTSUPP)
        return None


def _psi_total(kind):
    """Microseconds some task waited for kind (cpu/io), None without PSI."""
    text = _read(os.path.join(PROC, "pressure", kind))
    if not text:
        return None
    for line in text.splitlines():
        if line.startswith("some "):
            for field in line.split():
                if field.startswith("total="):
                    return int(field[6:])
    return None


def _cpu_times():
    """(busy, total) jiffies of all CPUs and runnable tasks from /proc/stat."""
    text = _read(os.path.join(PROC, "stat")) or ""
    busy = total = 0
    running = 0
    for line in text.splitlines():
        if line.startswith("cpu "):
            values = [int(v) for v in line.split()[1:]]
            total = sum(values[:8])
            # idle and iowait
            busy = total - values[3] - (values[4] if len(values) > 4 else 0)
        elif line.startswith("procs_running "):
            running = int(line.split()[1])
    return busy, total, running


def _swap_pages():
    text = _read(os.path.join(PROC, "vmstat")) or ""
    pages = 0
    for line in text.splitlines():
        name, _, value = line.partition(" ")
        if name in ("pswpin", "pswpout"):
            pages += int(value)
    return pages


def _mem_available_share():
    text = _read(os.path.join(PROC, "meminfo")) or ""
    info = {}
    for line in text.splitlines():
        name, _, rest = line.partition(":")
        if name in ("MemTotal", "MemAvailable"):
            info[name] = int(rest.split()[0])
    if not info.get("MemTotal") or "MemAvailable" not in info:
        return 1.0
    return info["MemAvailable"] / info["MemTotal"]


def _load_per_cpu():
    text = _read(os.path.join(PROC, "loadavg"))
    if not text:
        return 0.0
    return float(text.split()[0]) / (os.cpu_count() or 1)


def _snapshot():
    return {
        "time": time.monotonic(),
        "cpu_psi": _psi_total("cpu"),
        "io_psi": _psi_total("io"),
        "cpu": _cpu_times(),
        "swap": _swap_pages(),
    }


def _cpu_reason(first, second, wall_us):
    if first["cpu_psi"] is not None and second["cpu_psi"] is not None:
        share = (second["cpu_psi"] - first["cpu_psi"]) / wall_us
        return f"cpu pressure {share:.0%}" if share >= CPU_PRESSURE else None
    busy = second["cpu"][0] - first["cpu"][0]
    total = second["cpu"][1] - first["cpu"][1]
    if total <= 0 or busy / total < CPU_BUSY:
        return None
    if second["cpu"][2] <= (os.cpu_count() or 1):
        # busy, but nothing waits for a CPU
        return None
    return f"cpu busy {busy / total:.0%}"


def _io_reason(first, second, wall_us):
    if first["io_psi"] is None or second["io_psi"] is None:
        return None
    share = (second["io_psi"] - first["io_psi"]) / wall_us
    return f"io pressure {share:.0%}" if share >= IO_PRESSURE else None


def _memory_reasons(first, second, seconds):
    reasons = []
    swapped = (second["swap"] - first["swap"]) / seconds
    if swapped >= SWAP_PAGES:
        reasons.append(f"swapping {swapped:.0f} pages/s")
    available = _mem_available_share()
    if available < MEM_AVAILABLE:
        reasons.append(f"memory available {available:.0%}")
    return reasons


def evaluate(first, second, with_loadavg=False):
    """Reasons why the system is busy between two snapshots, [] if calm."""
    seconds = max(second["time"] - first["time"], 0.001)
    wall_us = seconds * 1_000_000
    reasons = [
        reason
        for reason in (
            _cpu_reason(first, second, wall_us),
            _io_reason(first, second, wall_us),
        )
        if reason is not None
    ]
    reasons += _memory_reasons(first, second, seconds)
    if with_loadavg:
        load = _load_per_cpu()
        if load >= LOAD_PER_CPU:
            reasons.append(f"load {load:.1f} per cpu")
    return reasons


def fhem_reason(latency):
    """latency: seconds until FHEM answered a ping, None if unknown."""
    if latency is None or latency < FHEM_SLOW:
        return None
    return f"fhem busy {latency * 1000:.0f}ms"


async def _probe_latency(probe):
    """Seconds until FHEM answered, FHEM_PROBE_TIMEOUT without an answer,
    None if it couldn't be measured (no connection)."""
    if probe is None:
        return None
    try:
        return await asyncio.wait_for(probe(), FHEM_PROBE_TIMEOUT)
    except asyncio.TimeoutError:
        return FHEM_PROBE_TIMEOUT
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.debug("FHEM probe failed", exc_info=True)
        return None


async def measure(with_loadavg=False, probe=None):
    """Reasons why the system is busy right now, [] if calm. probe() returns
    the seconds FHEM took to answer a ping."""
    first = _snapshot()
    latency, _ = await asyncio.gather(
        _probe_latency(probe), asyncio.sleep(SAMPLE_SECONDS)
    )
    reasons = evaluate(first, _snapshot(), with_loadavg)
    reason = fhem_reason(latency)
    if reason is not None:
        reasons.append(reason)
    return reasons


def _lock_path():
    return os.path.join(os.getcwd(), ".fhempy", "run", "startup.lock")


class _FileLock:
    """One device loads at a time across the core and its worker processes."""

    def __init__(self):
        self._fd = None

    def try_acquire(self):
        if self._fd is not None:
            return True
        path = _lock_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
        except OSError:
            # no lock file possible, this process only serializes itself
            return True
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        self._fd = fd
        return True

    def release(self):
        if self._fd is None:
            return
        try:
            fcntl.flock(self._fd, fcntl.LOCK_UN)
        finally:
            os.close(self._fd)
            self._fd = None


class StartupGate:
    """Decides at the first Define whether devices load one by one."""

    def __init__(self):
        self._started = None
        self._staged = None
        self._deciding = None
        self._waiting = {}
        self._order = itertools.count()
        self._turn = None
        self._turn_name = None
        self._lease_handle = None
        self._last_report = None
        self._wakeup = asyncio.Event()
        self._runner = None
        self._lock = _FileLock()
        self._loaded = 0
        self._total = 0
        self._progress = None
        self._probe = None

    def begin(self, progress=None, fhem_probe=None):
        """FHEM connected, its Defines follow. progress(text) is called with
        the state of a staged start, fhem_probe() returns the seconds FHEM
        took to answer a ping."""
        self._started = time.monotonic()
        self._staged = None
        if os.environ.get(DISABLE_ENV) == "0":
            # turned off, e.g. tests or a system that must start fast
            self._staged = False
        self._deciding = None
        self._progress = progress
        self._probe = fhem_probe
        self._loaded = 0
        self._total = 0

    @property
    def staged(self):
        return bool(self._staged)

    def _in_startup(self):
        if self._started is None:
            return False
        return time.monotonic() - self._started < STARTUP_WINDOW

    def _expired(self):
        return time.monotonic() - self._started >= MAX_DURATION

    async def _decide(self):
        if self._deciding is None:
            self._deciding = asyncio.ensure_future(
                measure(with_loadavg=True, probe=self._probe)
            )
        reasons = await asyncio.shield(self._deciding)
        if self._staged is None:
            self._staged = bool(reasons)
            if reasons:
                logger.warning(
                    "System is busy (%s): devices are started one after "
                    "another, at most %d minutes",
                    ", ".join(reasons),
                    MAX_DURATION // 60,
                )
        return self._staged

    async def turn(self, name, fhempy_type, on_wait=None):
        """Waits until the device may load. Returns a token for done(). On a
        calm system or after the start it returns right away."""
        if not self._in_startup() or self._staged is False:
            return None
        if not await self._decide():
            return None
        if self._expired():
            return None
        heavy = 1 if fhempy_type in HEAVY_TYPES else 0
        key = (heavy, next(self._order))
        future = asyncio.get_running_loop().create_future()
        self._waiting[key] = (name, future)
        self._total += 1
        self._ensure_runner()
        if on_wait is not None:
            try:
                await on_wait()
            except Exception:
                logger.debug("Couldn't show waiting state", exc_info=True)
        try:
            await future
        except asyncio.CancelledError:
            if self._waiting.pop(key, None) is None and future.done():
                # the turn was given already, pass it on
                self.done(key)
            raise
        # released without a turn when the time limit was reached
        return key if self._turn == key else None

    def done(self, token):
        """The device finished loading (or failed), the next one may start."""
        if token is None:
            return
        self._loaded += 1
        if self._turn == token:
            self._release_turn()

    def _release_turn(self):
        self._turn = None
        if self._lease_handle is not None:
            self._lease_handle.cancel()
            self._lease_handle = None
        self._lock.release()
        self._wakeup.set()

    def _lease_expired(self, token):
        if self._turn == token:
            logger.info(
                "%s is still loading, starting the next device", self._turn_name
            )
            self._release_turn()

    def _ensure_runner(self):
        if self._runner is None or self._runner.done():
            self._runner = asyncio.ensure_future(self._run())
            self._runner.add_done_callback(self._runner_done)

    def _runner_done(self, task):
        if not task.cancelled() and task.exception() is not None:
            logger.error("Staged start failed", exc_info=task.exception())
            self._release_all()

    def _release_all(self):
        for _key, (_name, future) in self._waiting.items():
            if not future.done():
                future.set_result(None)
        self._waiting.clear()

    async def _run(self):
        while True:
            if self._turn is not None:
                self._wakeup.clear()
                await self._wakeup.wait()
                continue
            if not self._waiting:
                break
            if self._expired():
                logger.warning(
                    "Staged start took %d minutes, starting the remaining %d "
                    "devices now",
                    MAX_DURATION // 60,
                    len(self._waiting),
                )
                self._report("finished (time limit reached)")
                self._release_all()
                return
            reasons = await measure(probe=self._probe)
            if reasons:
                kinds = sorted({reason.split()[0] for reason in reasons})
                self._report(f"waiting for lower system load ({', '.join(kinds)})")
                await asyncio.sleep(BUSY_RETRY)
                continue
            if not self._lock.try_acquire():
                # a worker process loads a device
                await asyncio.sleep(BUSY_RETRY)
                continue
            key = min(self._waiting)
            name, future = self._waiting.pop(key)
            if future.done():
                # cancelled meanwhile
                self._lock.release()
                continue
            self._turn = key
            self._turn_name = name
            self._lease_handle = asyncio.get_running_loop().call_later(
                TURN_LEASE, self._lease_expired, key
            )
            self._report(f"starting {name}")
            future.set_result(None)
        elapsed = (time.monotonic() - self._started) / 60
        logger.info("Staged start finished after %.0f min", elapsed)
        self._report(f"finished after {elapsed:.0f} min")

    def _report(self, text):
        if self._progress is None:
            return
        message = f"staged start {self._loaded}/{self._total}: {text}"
        if message == self._last_report:
            return
        self._last_report = message
        try:
            self._progress(message)
        except Exception:
            logger.debug("Couldn't report startup progress", exc_info=True)


_gate = StartupGate()


def get():
    return _gate
