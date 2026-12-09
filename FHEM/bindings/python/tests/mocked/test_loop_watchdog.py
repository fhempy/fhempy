import asyncio
import logging
import os
import sys
import threading
import time
import traceback

import pytest

from fhempy.lib.core import loop_watchdog
from fhempy.lib.core.loop_watchdog import LoopWatchdog

# a blocking function which looks like it belongs to a fhempy module
FAKE_MODULE_FILE = os.path.join(os.sep, "x", "fhempy", "lib", "fakemod", "fakemod.py")
_namespace = {"time": time}
exec(
    compile("def block(seconds):\n    time.sleep(seconds)\n", FAKE_MODULE_FILE, "exec"),
    _namespace,
)
fake_block = _namespace["block"]


@pytest.fixture(autouse=True)
def not_shutting_down(monkeypatch):
    # another test might have restarted fhempy
    monkeypatch.setattr(loop_watchdog, "_shutting_down", False)


@pytest.mark.asyncio
@pytest.mark.allow_blocking
async def test_blocked_loop_is_logged_with_module(caplog, monkeypatch):
    monkeypatch.setattr(loop_watchdog, "LOG_INTERVAL", 0)
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    watchdog = LoopWatchdog(asyncio.get_running_loop(), threshold=0.2, interval=0.05)
    watchdog.start()
    try:
        await asyncio.sleep(0.2)
        fake_block(0.6)
        await asyncio.sleep(0.3)
    finally:
        watchdog.stop()

    messages = [r.getMessage() for r in caplog.records]
    blocked = [m for m in messages if m.startswith("Event loop blocked")]
    assert len(blocked) == 1
    assert "in fakemod" in blocked[0]
    assert "fakemod.py" in blocked[0]
    durations = [m for m in messages if m.startswith("Event loop was blocked for")]
    assert len(durations) == 1
    assert int(durations[0].split()[-1][:-2]) >= 400


@pytest.mark.asyncio
async def test_responsive_loop_logs_nothing(caplog):
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    watchdog = LoopWatchdog(asyncio.get_running_loop(), threshold=0.2, interval=0.05)
    watchdog.start()
    try:
        for _ in range(10):
            await asyncio.sleep(0.03)
    finally:
        watchdog.stop()
    assert caplog.records == []


def test_check_logs_once_per_blockade(caplog, monkeypatch):
    monkeypatch.setattr(loop_watchdog, "LOG_INTERVAL", 60)
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    watchdog = LoopWatchdog(None, threshold=0.5)
    watchdog._loop_thread_id = __import__("threading").get_ident()
    watchdog._running_since = 100.0
    watchdog.check(100.3)
    assert caplog.records == []
    watchdog.check(101.0)
    watchdog.check(102.0)
    assert len(caplog.records) == 1
    assert "Blocking code" in caplog.records[0].getMessage()
    # recovered
    watchdog._running_since = None
    watchdog.finished(100.0, 3.0)
    assert caplog.records[-1].getMessage() == "Event loop was blocked for 3000ms"
    # second blockade within LOG_INTERVAL: logged, without stack
    watchdog._running_since = 104.0
    watchdog.check(104.6)
    assert len(caplog.records) == 3
    assert "Blocking code" not in caplog.records[-1].getMessage()


@pytest.mark.asyncio
@pytest.mark.allow_blocking
async def test_blocking_callback_is_detected_by_test_guard():
    from . import conftest

    conftest._blocked.clear()
    fake_block(conftest.BLOCK_THRESHOLD + 0.1)
    # the blocking step of this test ends with the next await
    await asyncio.sleep(0)
    assert len(conftest._blocked) == 1
    assert "test_blocking_callback_is_detected_by_test_guard" in conftest._blocked[0][1]


@pytest.mark.asyncio
async def test_test_guard_does_not_count_imports(monkeypatch):
    from . import conftest

    real_import = conftest._original_import

    def slow_import(*args, **kwargs):
        time.sleep(conftest.BLOCK_THRESHOLD + 0.1)
        return real_import(*args, **kwargs)

    monkeypatch.setattr(conftest, "_original_import", slow_import)
    conftest._blocked.clear()
    import json  # noqa: F401

    monkeypatch.setattr(conftest, "_original_import", real_import)
    await asyncio.sleep(0)
    assert conftest._blocked == []


@pytest.mark.asyncio
async def test_idle_loop_is_not_woken(monkeypatch):
    # the former heartbeat woke the loop 10 times per second, this was
    # fhempy's whole idle CPU usage
    loop = asyncio.get_running_loop()
    watchdog = LoopWatchdog(loop, threshold=0.2, interval=0.05)
    watchdog.start()
    try:
        await asyncio.sleep(0)
        before = len(loop._scheduled) + len(loop._ready)
        await asyncio.sleep(0.3)
        # only the sleep of this test is scheduled
        assert len(loop._scheduled) + len(loop._ready) <= before + 1
    finally:
        watchdog.stop()


@pytest.mark.asyncio
@pytest.mark.allow_blocking
@pytest.mark.parametrize("seconds", [0.21, 0.3, 0.45])
async def test_every_blockade_above_threshold_is_logged_with_module(
    caplog, monkeypatch, seconds
):
    # threshold 0.2 corresponds to 0.5 s in production
    monkeypatch.setattr(loop_watchdog, "LOG_INTERVAL", 0)
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    watchdog = LoopWatchdog(asyncio.get_running_loop(), threshold=0.2, interval=0.1)
    watchdog.start()
    try:
        await asyncio.sleep(0.03)
        fake_block(seconds)
        await asyncio.sleep(0.15)
    finally:
        watchdog.stop()
    messages = [r.getMessage() for r in caplog.records]
    assert len(messages) >= 1
    assert all(
        "in fakemod" in m or m.startswith("Event loop was blocked for")
        for m in messages
    )
    assert any("in fakemod" in m for m in messages)


def test_short_callbacks_are_not_logged(caplog):
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    watchdog = LoopWatchdog(None, threshold=0.5)
    watchdog._running_since = 100.0
    watchdog.check(100.1)
    assert caplog.records == []


@pytest.mark.asyncio
@pytest.mark.allow_blocking
async def test_garbage_collection_is_not_blamed_on_the_module(caplog, monkeypatch):
    monkeypatch.setattr(loop_watchdog, "LOG_INTERVAL", 0)
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    watchdog = LoopWatchdog(asyncio.get_running_loop(), threshold=0.2, interval=0.05)
    blamed = []
    watchdog.on_blocked = lambda module, duration: blamed.append(module)
    watchdog.start()
    try:
        await asyncio.sleep(0.05)
        # like a full collection which starts while fakemod allocates
        watchdog._gc_callback("start", {})
        fake_block(0.4)
        watchdog._gc_callback("stop", {})
        await asyncio.sleep(0.1)
    finally:
        watchdog.stop()
    import gc

    assert watchdog._gc_callback not in gc.callbacks
    messages = [r.getMessage() for r in caplog.records]
    assert any("garbage collector" in m for m in messages)
    assert not any("in fakemod" in m for m in messages)
    assert blamed == [None]


@pytest.mark.asyncio
@pytest.mark.allow_blocking
async def test_planned_collection_is_no_warning(caplog, monkeypatch):
    """The full check of core/memory after removed devices is planned."""
    import time

    from fhempy.lib.core import memory

    monkeypatch.setattr(loop_watchdog, "LOG_INTERVAL", 0)
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    watchdog = LoopWatchdog(asyncio.get_running_loop(), threshold=0.2, interval=0.05)
    watchdog.start()
    try:
        await asyncio.sleep(0.05)
        monkeypatch.setattr(memory, "collecting", True)
        monkeypatch.setattr(memory, "last_collection_start", time.monotonic())
        watchdog._gc_callback("start", {})
        fake_block(0.4)
        watchdog._gc_callback("stop", {})
        monkeypatch.setattr(memory, "collecting", False)
        await asyncio.sleep(0.1)
    finally:
        watchdog.stop()
    assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []


def test_nothing_is_logged_while_fhempy_stops(caplog):
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    blocked = []
    watchdog = LoopWatchdog(None, threshold=0.5)
    watchdog.on_blocked = lambda module, duration: blocked.append(module)
    watchdog._loop_thread_id = __import__("threading").get_ident()
    loop_watchdog.shutting_down()
    watchdog._running_since = 100.0
    watchdog.check(100.3)
    watchdog.check(101.0)
    watchdog._running_since = None
    watchdog.finished(100.0, 1.0)
    assert caplog.records == []
    # a module isn't moved to a worker because of a slow shutdown
    assert blocked == []


def _fake_delays(monkeypatch, watchdog, delays):
    """run_delay of the loop thread: next value of delays per call"""
    values = iter(delays)
    monkeypatch.setattr(watchdog, "_run_delay", lambda: next(values))


def test_overload_is_not_blamed_on_the_module(caplog, monkeypatch):
    """the loop waited for a CPU most of the time: no stack, no worker move"""
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    blamed = []
    watchdog = LoopWatchdog(None, threshold=0.5)
    watchdog.on_blocked = lambda module, duration: blamed.append(module)
    watchdog._loop_thread_id = __import__("threading").get_ident()
    # waited 1.8s of 2s for a CPU
    _fake_delays(monkeypatch, watchdog, [10.0, 10.2, 11.8, 11.8, 11.8])
    watchdog._running_since = 100.0
    watchdog.check(100.3)
    watchdog.check(100.6)
    watchdog.check(102.0)
    assert caplog.records == []
    watchdog._running_since = None
    monkeypatch.setattr(loop_watchdog.time, "monotonic", lambda: 102.3)
    watchdog.finished(100.0, 2.3)
    assert blamed == []
    assert len(caplog.records) == 1
    assert "overloaded" in caplog.records[0].getMessage()
    assert "Blocking code" not in caplog.records[0].getMessage()
    # the next overload within STARVED_LOG_INTERVAL isn't a warning again
    _fake_delays(monkeypatch, watchdog, [20.0, 21.9])
    watchdog._running_since = 200.0
    watchdog.check(200.3)
    watchdog._running_since = None
    monkeypatch.setattr(loop_watchdog.time, "monotonic", lambda: 202.3)
    watchdog.finished(200.0, 2.3)
    assert len(caplog.records) == 1


def test_blocking_code_with_cpu_is_still_reported(caplog, monkeypatch):
    caplog.set_level(logging.WARNING, logger="fhempy.lib.core.loop_watchdog")
    blamed = []
    watchdog = LoopWatchdog(None, threshold=0.5)
    watchdog.on_blocked = lambda module, duration: blamed.append(duration)
    watchdog._loop_thread_id = __import__("threading").get_ident()
    # got the CPU all the time: blocked by its own code
    _fake_delays(monkeypatch, watchdog, [10.0] * 10)
    watchdog._running_since = 100.0
    watchdog.check(100.3)
    watchdog.check(101.0)
    assert "Blocking code" in caplog.records[-1].getMessage()
    watchdog._running_since = None
    watchdog.finished(100.0, 1.5)
    assert blamed == [1.5]


def test_stack_is_sampled_without_reading_sources(monkeypatch):
    """Reading the source lines of every frame while the loop is blocked was
    slow enough on CI that the sample came after the blockade ended"""
    import linecache

    read = []
    original = linecache.updatecache

    def updatecache(filename, *args, **kwargs):
        read.append(filename)
        return original(filename, *args, **kwargs)

    monkeypatch.setattr(linecache, "updatecache", updatecache)
    linecache.clearcache()
    frame = sys._getframe()
    stack = loop_watchdog._stack_of(frame)
    assert read == []
    assert stack[-1].name == "test_stack_is_sampled_without_reading_sources"
    assert [f.name for f in stack] == [f.name for f in traceback.extract_stack(frame)]
    # the lines are read when the stack is logged
    assert "_stack_of(frame)" in "".join(traceback.format_list(stack[-1:]))


def test_no_garbage_collection_while_sampling(monkeypatch):
    """A collection started by the sample's allocations ran in the watchdog
    thread longer than the blockade, the stack came after it had ended"""
    import gc

    states = []
    original = loop_watchdog._stack_of

    def stack_of(frame):
        states.append(gc.isenabled())
        return original(frame)

    monkeypatch.setattr(loop_watchdog, "_stack_of", stack_of)
    watchdog = LoopWatchdog(None, threshold=0.2)
    watchdog._loop_thread_id = threading.get_ident()
    assert gc.isenabled()
    stack = watchdog._sample()
    assert states == [False]
    assert gc.isenabled()
    assert stack[-1].name == "_sample"
