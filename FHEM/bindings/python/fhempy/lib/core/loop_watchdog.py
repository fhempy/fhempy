"""Detect a blocked asyncio event loop.

While the event loop hangs in synchronous code, fhempy can't answer FHEM.
FHEM waits for function replies (Set, Get, Attr, ...) and is frozen in the
meantime. Every callback of the loop is timed, so each blockade of at least
THRESHOLD is logged with its exact duration. A thread looks at the running
callback every POLL seconds without waking the loop: it records the stack of
a callback running longer than POLL and logs it right away after THRESHOLD,
so the blocking module is found even if the loop never recovers. A blockade
>= THRESHOLD still runs >= POLL at one of the thread's checks, so its stack
is always known. The former heartbeat woke the loop 10 times per second, on a
Raspberry Pi this was the whole idle CPU usage of fhempy.

The garbage collector runs within whatever callback allocates objects at that
moment. Its time is measured separately: a blockade caused mostly by it names
the collector instead of the callback's module (see core/memory for gc.freeze).
The planned collections of core/memory are logged there, not as a warning.

A loop that is only waiting for CPU time isn't blocked by its callback: on an
overloaded system (e.g. a Raspberry Pi whose cores are all busy) every
callback seems slow. The kernel counts the time a thread waited for a CPU
(run_delay in /proc/self/task/<tid>/schedstat): if that is most of the
blockade, it's reported as overload and no module is blamed (and moved to a
worker process, which would need even more CPU and memory).
"""

import asyncio
import gc
import logging
import os
import sys
import threading
import time
import traceback

from . import memory

logger = logging.getLogger(__name__)

THRESHOLD = 0.5
# the thread checks the running callback this often, POLL <= THRESHOLD / 2
POLL = 0.25
# log the stack of a blocked loop at most this often
LOG_INTERVAL = 60
STACK_LIMIT = 8
# garbage collection time is mentioned from this share of the blockade on
GC_SHARE = 0.5
# waited for a CPU this share of the blockade: the system is overloaded
STARVED_SHARE = 0.5
# overload is logged at most this often
STARVED_LOG_INTERVAL = 600

# fhempy restarts or shuts down: all modules stop at once and child processes
# (e.g. the Matter server) exit, the process gets little CPU time meanwhile.
# FHEM doesn't wait for answers anymore, so blockades aren't reported.
_shutting_down = False


def shutting_down():
    """Called once a restart or shutdown of fhempy has started."""
    global _shutting_down
    _shutting_down = True


def _stack_of(frame):
    """The stack of the loop thread, outermost frame first, like
    traceback.extract_stack but without reading the source lines: that
    happens only when a blockade is logged. Reading the sources of all
    frames took longer than the blockade itself on a busy system, the
    stack arrived after the callback had finished and the blockade was
    logged without its module."""
    stack = traceback.StackSummary.extract(
        traceback.walk_stack(frame), lookup_lines=False
    )
    stack.reverse()
    return stack


def _module_of(stack):
    """Name of the innermost fhempy module in the stack, e.g. tuya_cloud."""
    marker = os.sep + os.path.join("fhempy", "lib") + os.sep
    for frame in reversed(stack):
        idx = frame.filename.rfind(marker)
        if idx == -1:
            continue
        parts = frame.filename[idx + len(marker) :].split(os.sep)
        if len(parts) > 1 and parts[0] != "core":
            return parts[0]
    return None


class LoopWatchdog:
    def __init__(self, loop, threshold=THRESHOLD, interval=POLL):
        self._loop = loop
        self._threshold = threshold
        self._interval = min(interval, threshold / 2)
        self._loop_thread_id = None
        self._stop = threading.Event()
        self._thread = None
        self._original_run = None
        # start time of the callback which runs right now, None between callbacks
        self._running_since = None
        # (start of the callback, stack) seen by the thread
        self._seen = None
        # start of the callback whose blockade was already logged by the thread
        self._logged_since = None
        self._last_log = None
        # called in the loop after a blockade: on_blocked(module, duration)
        self.on_blocked = None
        # garbage collection in the loop thread: start, sum of the callback
        self._gc_start = None
        self._gc_time = 0.0
        self._loop_native_id = None
        # (start of the callback, time, run_delay) when the thread saw it
        self._delay_seen = None
        self._last_starved_log = None

    def start(self):
        self._loop_thread_id = threading.get_ident()
        self._loop_native_id = threading.get_native_id()
        self._install()
        self._thread = threading.Thread(
            target=self._watch, name="fhempy_loop_watchdog", daemon=True
        )
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._gc_callback in gc.callbacks:
            gc.callbacks.remove(self._gc_callback)
        if self._original_run is not None:
            asyncio.events.Handle._run = self._original_run
            self._original_run = None

    def _install(self):
        original = asyncio.events.Handle._run
        self._original_run = original
        watchdog = self
        loop_thread = self._loop_thread_id
        monotonic = time.monotonic

        def _run(handle):
            if threading.get_ident() != loop_thread:
                # e.g. a module with its own loop in a thread
                return original(handle)
            start = monotonic()
            watchdog._running_since = start
            watchdog._gc_time = 0.0
            try:
                return original(handle)
            finally:
                watchdog._running_since = None
                duration = monotonic() - start
                if duration >= watchdog._threshold:
                    watchdog.finished(start, duration)

        asyncio.events.Handle._run = _run
        gc.callbacks.append(self._gc_callback)

    def _gc_callback(self, phase, info):
        if threading.get_ident() != self._loop_thread_id:
            return
        if phase == "start":
            self._gc_start = time.monotonic()
        elif self._gc_start is not None:
            self._gc_time += time.monotonic() - self._gc_start
            self._gc_start = None

    def _run_delay(self):
        """seconds the loop thread waited for a CPU so far, None if unknown"""
        if self._loop_native_id is None:
            return None
        try:
            with open(f"/proc/self/task/{self._loop_native_id}/schedstat") as f:
                return int(f.read().split()[1]) / 1e9
        except (OSError, IndexError, ValueError):
            return None

    def starved(self, since, now):
        """the callback since `since` mostly waited for a CPU"""
        seen = self._delay_seen
        if seen is None or seen[0] != since or seen[2] is None:
            return False
        wall = now - seen[1]
        delay = self._run_delay()
        if wall < self._interval or delay is None:
            return False
        return delay - seen[2] >= wall * STARVED_SHARE

    def _watch(self):
        while not self._stop.wait(self._interval):
            self.check(time.monotonic())

    def check(self, now):
        """Called by the thread, the loop keeps running meanwhile."""
        since = self._running_since
        if since is None or _shutting_down:
            return
        lag = now - since
        if lag < self._interval:
            return
        if self._seen is None or self._seen[0] != since:
            stack = self._sample()
            if stack is None:
                return
            self._seen = (since, stack)
            self._delay_seen = (since, now, self._run_delay())
            if self._delay_seen[2] is not None and lag >= self._threshold:
                # the thread didn't get CPU time either: decide at the next
                # check whether the loop is blocked or waits for a CPU
                return
        if lag >= self._threshold and self._logged_since != since:
            if self.starved(since, now):
                # not reported yet, finished() tells about the overload
                return
            self._logged_since = since
            if memory.collecting:
                # planned full check, core/memory logs its duration
                return
            in_gc = self._gc_start is not None or self._gc_time >= lag * GC_SHARE
            self._report(lag, self._seen[1], still_blocked=True, in_gc=in_gc)

    def _sample(self):
        """Stack of the loop thread. A garbage collection can't start
        meanwhile: started by an allocation of the sample it ran in this
        thread while holding the GIL, with many objects longer than the
        blockade, and the stack came too late (logged without module)."""
        enabled = gc.isenabled()
        gc.disable()
        try:
            frame = sys._current_frames().get(self._loop_thread_id)
            return None if frame is None else _stack_of(frame)
        finally:
            if enabled:
                gc.enable()

    def finished(self, since, duration):
        """Called in the loop after a callback which ran >= threshold."""
        if _shutting_down:
            logger.debug(
                f"Event loop was blocked for {duration * 1000:.0f}ms while fhempy stops"
            )
            return
        if self._logged_since != since and self.starved(since, time.monotonic()):
            self._report_starved(duration)
            return
        seen = self._seen
        stack = seen[1] if seen is not None and seen[0] == since else None
        gc_time = self._gc_time
        if gc_time >= duration * GC_SHARE and memory.collection_started_since(since):
            # planned full check, core/memory logs its duration
            logger.debug(
                f"Event loop was blocked for {duration * 1000:.0f}ms by a planned "
                "garbage collection"
            )
            stack = None
        elif gc_time >= duration * GC_SHARE:
            # not the module's fault, it only allocated the next object
            logger.warning(
                f"Event loop was blocked for {duration * 1000:.0f}ms, "
                f"{gc_time * 1000:.0f}ms of it by Python's garbage collector"
            )
            stack = None
        elif self._logged_since == since:
            logger.warning(f"Event loop was blocked for {duration * 1000:.0f}ms")
        else:
            self._report(duration, stack, still_blocked=False)
        if self.on_blocked is not None:
            try:
                self.on_blocked(_module_of(stack) if stack else None, duration)
            except Exception:
                logger.exception("Failed to handle the blocked event loop")

    def _report_starved(self, duration):
        now = time.monotonic()
        text = (
            f"fhempy got no CPU time for {duration * 1000:.0f}ms, the system is "
            "overloaded (all CPU cores busy, e.g. by other programs or an "
            "installation). FHEM waits for fhempy meanwhile."
        )
        if (
            self._last_starved_log is None
            or now - self._last_starved_log >= STARVED_LOG_INTERVAL
        ):
            self._last_starved_log = now
            logger.warning(text)
        else:
            logger.debug(text)

    def _report(self, duration, stack, still_blocked, in_gc=False):
        module = _module_of(stack) if stack else None
        if in_gc:
            where = " by Python's garbage collector"
        else:
            where = f" in {module}" if module else ""
        if still_blocked:
            text = f"Event loop blocked for >{duration * 1000:.0f}ms{where}"
        else:
            text = f"Event loop was blocked for {duration * 1000:.0f}ms{where}"
        now = time.monotonic()
        if stack and (self._last_log is None or now - self._last_log >= LOG_INTERVAL):
            # the stack at most once per LOG_INTERVAL, the duration always
            self._last_log = now
            logger.warning(
                f"{text}, FHEM waits for fhempy meanwhile. Blocking code:\n"
                + "".join(traceback.format_list(stack[-STACK_LIMIT:]))
            )
        else:
            logger.warning(f"{text}, FHEM waits for fhempy meanwhile")
