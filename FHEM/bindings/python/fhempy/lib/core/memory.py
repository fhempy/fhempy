"""Give memory freed by Python back to the operating system.

glibc keeps freed heap memory in the process for later allocations. After the
startup (module imports, Define of all devices, TLS requests) and after load
peaks several MB stay allocated although Python doesn't use them anymore.
malloc_trim releases them. Other C libraries (e.g. musl) don't have it,
nothing is done there.

glibc also gives threads their own memory areas (arenas), up to 8 per CPU core.
Each one keeps its own gaps, memory freed in one isn't used by threads of
another. fhempy has many threads, but mostly one of them runs at a time (GIL):
limit_malloc() allows two areas and takes big buffers from the system directly,
so they are given back as soon as they are freed.

The objects which exist after the startup (imported modules, defined devices)
stay alive until fhempy stops. Python's garbage collector still checks all of
them in every full collection: on a Raspberry Pi 2 this blocks the event loop
for several 100ms every few minutes, while it handles whatever runs at that
moment (e.g. a Bluetooth advertisement). gc.freeze() moves them out of the
collector's generations, full collections only check the newer objects then.

Cyclic garbage of frozen objects isn't collected anymore. Frozen objects
become garbage mainly when a device is deleted or redefined, so only then the
collector checks everything again (unfreeze, collect, freeze), once no further
device was removed for REMOVAL_SETTLE seconds (e.g. rereadcfg, deleting
several devices). This full check blocks the loop like the collections without
freeze did, but only after a change of the configuration instead of on a
timer while devices are in use. Other frozen garbage (e.g. a connection object
of the startup a module replaces) is kept, at most once per object, because
the replacement isn't frozen until the next freeze.
"""

import asyncio
import ctypes
import ctypes.util
import gc
import logging
import os
import time
import zlib

logger = logging.getLogger(__name__)

# after the connection to FHEM, FHEM defines all devices meanwhile (s)
FIRST_TRIM_DELAY = 120
TRIM_INTERVAL = 3600
# workers start together with the core, their first full check follows later
# one after the other: at the same time they compete for CPU and memory, on a
# Raspberry Pi with little RAM each one took up to a minute (s)
WORKER_FIRST_DELAY = 180
WORKER_STAGGER = 30
WORKER_SLOTS = 8
# full check after the last removed device, removals meanwhile postpone it (s)
REMOVAL_SETTLE = 60
# a full check is logged as INFO from this duration on (s)
SLOW_COLLECTION = 0.5

# parameters of mallopt (malloc.h)
M_MMAP_THRESHOLD = -3
M_ARENA_MAX = -8
ARENAS = 2
# glibc's start value, setting it stops glibc from raising it up to 32 MB
BIG_BUFFER = 128 * 1024

_malloc_trim = None
_loaded = False

# set while freeze_objects runs: the loop watchdog doesn't warn about it
collecting = False
# monotonic start of the last freeze_objects call
last_collection_start = None

_removed = None


def _load_libc():
    """glibc without ctypes.util.find_library, which runs ldconfig (and gcc)
    as subprocesses and took more than a second on a Raspberry Pi."""
    try:
        return ctypes.CDLL("libc.so.6")
    except OSError:
        return ctypes.CDLL(ctypes.util.find_library("c"))


def first_delay(worker=None):
    """Seconds after the start until the first full check, workers spread
    over WORKER_SLOTS slots by their name."""
    if worker is None:
        return FIRST_TRIM_DELAY
    slot = zlib.crc32(worker.encode("utf-8")) % WORKER_SLOTS
    return WORKER_FIRST_DELAY + slot * WORKER_STAGGER


def _get_malloc_trim():
    global _malloc_trim, _loaded
    if not _loaded:
        _loaded = True
        try:
            libc = _load_libc()
            _malloc_trim = libc.malloc_trim
            _malloc_trim.argtypes = [ctypes.c_size_t]
            _malloc_trim.restype = ctypes.c_int
        except (OSError, AttributeError):
            _malloc_trim = None
    return _malloc_trim


def limit_malloc():
    """At the start of a process, before it has threads: existing areas stay.
    Values set by the user (environment) are kept. True if it was done."""
    try:
        mallopt = _load_libc().mallopt
        mallopt.argtypes = [ctypes.c_int, ctypes.c_int]
        mallopt.restype = ctypes.c_int
        done = True
        for variable, parameter, value in (
            ("MALLOC_ARENA_MAX", M_ARENA_MAX, ARENAS),
            ("MALLOC_MMAP_THRESHOLD_", M_MMAP_THRESHOLD, BIG_BUFFER),
        ):
            if variable not in os.environ:
                done = mallopt(parameter, value) == 1 and done
        return done
    except (OSError, AttributeError, TypeError):
        # not glibc
        return False


def trim():
    """True if memory was given back, runs without the GIL."""
    malloc_trim = _get_malloc_trim()
    if malloc_trim is None:
        return False
    return malloc_trim(0) == 1


def device_removed():
    """A device instance was deleted (Undefine, redefine, moved to a worker),
    its frozen objects are checked by the collector soon."""
    if _removed is not None:
        _removed.set()


def collection_started_since(since):
    """True if freeze_objects ran within a callback started at since."""
    start = last_collection_start
    return start is not None and start >= since


def freeze_objects(check_all=False, first=False):
    """Collects the garbage and freezes the surviving objects, they aren't
    checked by later collections. Runs in the event loop (the collector
    needs the GIL anyway), only the not yet frozen objects are checked,
    with check_all the frozen ones too.

    first: the freeze after the startup only collects the young generations.
    A full collection then visits every object of the imported modules and
    defined devices: on a Raspberry Pi with little free RAM those pages are
    swapped out after the startup, the collection blocked the event loop for
    more than a minute and FHEM's get/set timed out meanwhile. gc.freeze()
    itself doesn't visit the objects. Cyclic garbage of the startup in the
    old generation is kept (once), like other frozen garbage."""
    global collecting, last_collection_start
    collecting = True
    start = time.perf_counter()
    last_collection_start = time.monotonic()
    try:
        if check_all:
            gc.unfreeze()
        if first:
            gc.collect(1)
        else:
            gc.collect()
        gc.freeze()
    finally:
        collecting = False
    duration = time.perf_counter() - start
    level = logging.INFO if duration >= SLOW_COLLECTION else logging.DEBUG
    reason = " after devices were removed" if check_all else ""
    if first:
        reason = " after the start"
    logger.log(
        level,
        f"Garbage collector checked {'all' if check_all else 'new'} objects"
        f"{reason} in {duration * 1000:.0f}ms, "
        f"{gc.get_freeze_count()} objects frozen",
    )


async def _wait_removed(seconds):
    """True if a device was removed within the given seconds."""
    try:
        await asyncio.wait_for(_removed.wait(), max(seconds, 0))
        return True
    except asyncio.TimeoutError:
        return False


async def _settle():
    """Waits until no device was removed for REMOVAL_SETTLE."""
    while True:
        _removed.clear()
        if not await _wait_removed(REMOVAL_SETTLE):
            return


def _freeze(check_all=False, first=False):
    try:
        freeze_objects(check_all, first)
    except Exception:
        logger.debug("gc.freeze failed", exc_info=True)


async def _trim(malloc_trim):
    if malloc_trim is None:
        return
    try:
        await asyncio.to_thread(trim)
    except Exception:
        logger.debug("malloc_trim failed", exc_info=True)


async def trim_periodically(worker=None):
    """worker: name of the worker process, None in the core"""
    global _removed
    _removed = asyncio.Event()
    await asyncio.sleep(first_delay(worker))
    # loading the C library reads files, not in the event loop
    malloc_trim = await asyncio.to_thread(_get_malloc_trim)
    if malloc_trim is None:
        logger.debug("malloc_trim not available, memory isn't trimmed")
    # removals during the startup are covered by the first collection
    _removed.clear()
    _freeze(first=True)
    await _trim(malloc_trim)
    next_trim = time.monotonic() + TRIM_INTERVAL
    while True:
        if await _wait_removed(next_trim - time.monotonic()):
            await _settle()
            _freeze(check_all=gc.get_freeze_count() > 0)
            await _trim(malloc_trim)
            continue
        _freeze()
        await _trim(malloc_trim)
        next_trim = time.monotonic() + TRIM_INTERVAL
