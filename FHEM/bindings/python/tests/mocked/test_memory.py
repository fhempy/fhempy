import asyncio
import subprocess
import sys

import pytest
from fhempy.lib.core import memory


def test_trim_doesnt_fail():
    # glibc: memory given back or nothing to give back, other libc: False
    assert memory.trim() in (True, False)


def test_trim_without_malloc_trim(monkeypatch):
    monkeypatch.setattr(memory, "_loaded", True)
    monkeypatch.setattr(memory, "_malloc_trim", None)
    assert memory.trim() is False


@pytest.mark.asyncio
async def test_trim_periodically(monkeypatch):
    calls = []
    monkeypatch.setattr(memory, "FIRST_TRIM_DELAY", 0)
    monkeypatch.setattr(memory, "TRIM_INTERVAL", 0.01)
    monkeypatch.setattr(memory, "trim", lambda: calls.append(1))
    monkeypatch.setattr(
        memory, "freeze_objects", lambda check_all=False, first=False: None
    )
    task = asyncio.create_task(memory.trim_periodically())
    await asyncio.sleep(0.1)
    task.cancel()
    if memory._get_malloc_trim() is None:
        assert calls == []
    else:
        assert len(calls) >= 2


def test_freeze_objects(monkeypatch):
    import gc

    try:
        memory.freeze_objects()
        assert gc.get_freeze_count() > 0
        assert not memory.collecting
        # only a full check unfreezes the frozen objects
        unfreeze = []
        real_unfreeze = gc.unfreeze
        monkeypatch.setattr(gc, "unfreeze", lambda: unfreeze.append(real_unfreeze()))
        memory.freeze_objects()
        assert unfreeze == []
        memory.freeze_objects(check_all=True)
        assert len(unfreeze) == 1
        assert gc.get_freeze_count() > 0
    finally:
        gc.unfreeze()


def test_collection_started_since(monkeypatch):
    import time

    before = time.monotonic()
    try:
        memory.freeze_objects()
    finally:
        import gc

        gc.unfreeze()
    assert memory.collection_started_since(before)
    assert not memory.collection_started_since(time.monotonic() + 1)


@pytest.mark.asyncio
async def test_no_full_check_without_removed_device(monkeypatch):
    calls = []
    monkeypatch.setattr(memory, "FIRST_TRIM_DELAY", 0)
    monkeypatch.setattr(memory, "TRIM_INTERVAL", 0.01)
    monkeypatch.setattr(memory, "trim", lambda: None)
    monkeypatch.setattr(
        memory,
        "freeze_objects",
        lambda check_all=False, first=False: calls.append(check_all),
    )
    task = asyncio.create_task(memory.trim_periodically())
    await asyncio.sleep(0.1)
    task.cancel()
    assert len(calls) >= 2
    assert not any(calls)


@pytest.mark.asyncio
async def test_full_check_after_removed_devices(monkeypatch):
    import gc

    calls = []
    monkeypatch.setattr(memory, "FIRST_TRIM_DELAY", 0)
    monkeypatch.setattr(memory, "TRIM_INTERVAL", 3600)
    monkeypatch.setattr(memory, "REMOVAL_SETTLE", 0.05)
    monkeypatch.setattr(memory, "trim", lambda: None)
    monkeypatch.setattr(gc, "get_freeze_count", lambda: 1)
    monkeypatch.setattr(
        memory,
        "freeze_objects",
        lambda check_all=False, first=False: calls.append(check_all),
    )
    task = asyncio.create_task(memory.trim_periodically())
    await asyncio.sleep(0.02)
    assert calls == [False]
    # several devices removed one after another: one full check after them
    for _ in range(3):
        memory.device_removed()
        await asyncio.sleep(0.02)
    assert calls == [False]
    await asyncio.sleep(0.1)
    task.cancel()
    assert calls == [False, True]


@pytest.mark.asyncio
async def test_freeze_without_malloc_trim(monkeypatch):
    calls = []
    monkeypatch.setattr(memory, "_loaded", True)
    monkeypatch.setattr(memory, "_malloc_trim", None)
    monkeypatch.setattr(memory, "FIRST_TRIM_DELAY", 0)
    monkeypatch.setattr(memory, "TRIM_INTERVAL", 0.01)
    monkeypatch.setattr(
        memory, "freeze_objects", lambda check_all=False, first=False: calls.append(1)
    )
    task = asyncio.create_task(memory.trim_periodically())
    await asyncio.sleep(0.1)
    task.cancel()
    assert len(calls) >= 2


def test_workers_start_their_first_check_later_and_spread():
    assert memory.first_delay() == memory.FIRST_TRIM_DELAY
    delays = {memory.first_delay(g) for g in ("homekit", "mcp_server", "fusionsolar")}
    assert all(d > memory.FIRST_TRIM_DELAY for d in delays)
    assert memory.first_delay("homekit") == memory.first_delay("homekit")
    assert len({memory.first_delay(f"group{i}") for i in range(20)}) > 1


def test_libc_without_find_library(monkeypatch):
    import ctypes.util

    def find_library(name):
        raise AssertionError("runs ldconfig/gcc as subprocess")

    monkeypatch.setattr(ctypes.util, "find_library", find_library)
    try:
        libc = memory._load_libc()
    except OSError:
        pytest.skip("no glibc")
    assert libc.malloc_trim


def test_first_freeze_doesnt_visit_old_objects(monkeypatch):
    """the full collection after the startup visited every object and
    blocked the loop for a minute when they were swapped out"""
    import gc

    generations = []
    real_collect = gc.collect

    def collect(generation=2):
        generations.append(generation)
        return real_collect(min(generation, 1))

    monkeypatch.setattr(gc, "collect", collect)
    try:
        memory.freeze_objects(first=True)
        assert generations == [1]
        assert gc.get_freeze_count() > 0
        memory.freeze_objects()
        assert generations == [1, 2]
    finally:
        gc.unfreeze()


@pytest.mark.asyncio
async def test_first_freeze_after_start_is_the_light_one(monkeypatch):
    calls = []
    monkeypatch.setattr(memory, "FIRST_TRIM_DELAY", 0)
    monkeypatch.setattr(memory, "TRIM_INTERVAL", 0.01)
    monkeypatch.setattr(memory, "trim", lambda: None)
    monkeypatch.setattr(
        memory,
        "freeze_objects",
        lambda check_all=False, first=False: calls.append(first),
    )
    task = asyncio.create_task(memory.trim_periodically())
    await asyncio.sleep(0.1)
    task.cancel()
    assert calls[0] is True
    assert len(calls) >= 2 and not any(calls[1:])


AREAS_OF_THREADS = """
import ctypes, sys, threading
from fhempy.lib.core import memory

if sys.argv[1] == "limit":
    print(memory.limit_malloc())
libc = ctypes.CDLL("libc.so.6")
libc.malloc.restype = ctypes.c_void_p
barrier = threading.Barrier(12)
areas = set()


def work():
    barrier.wait()
    # each area of a thread starts at a multiple of its maximum size (64 MB)
    areas.add(libc.malloc(1000) >> 26)
    barrier.wait()


threads = [threading.Thread(target=work) for _ in range(12)]
[t.start() for t in threads]
[t.join() for t in threads]
print(len(areas))
"""


def areas_of_threads(mode):
    result = subprocess.run(
        [sys.executable, "-c", AREAS_OF_THREADS, mode],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return result.stdout.split()


@pytest.mark.skipif(
    memory._get_malloc_trim() is None or sys.maxsize < 2**32,
    reason="needs glibc on 64 bit",
)
def test_threads_share_few_memory_areas(monkeypatch):
    monkeypatch.delenv("MALLOC_ARENA_MAX", raising=False)
    done, areas = areas_of_threads("limit")
    assert done == "True"
    assert int(areas) <= memory.ARENAS
    assert int(areas_of_threads("default")[0]) > memory.ARENAS


def test_limit_keeps_values_of_the_user(monkeypatch):
    calls = []

    class Mallopt:
        def __call__(self, parameter, value):
            calls.append(parameter)
            return 1

    class Libc:
        mallopt = Mallopt()

    monkeypatch.setattr(memory, "_load_libc", lambda: Libc)
    monkeypatch.setenv("MALLOC_ARENA_MAX", "4")
    monkeypatch.delenv("MALLOC_MMAP_THRESHOLD_", raising=False)
    assert memory.limit_malloc() is True
    assert calls == [memory.M_MMAP_THRESHOLD]


def test_limit_without_glibc(monkeypatch):
    monkeypatch.setattr(memory, "_load_libc", lambda: object())
    assert memory.limit_malloc() is False
