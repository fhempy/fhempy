import asyncio
import collections
import logging
import sys
import time
import types
from unittest.mock import MagicMock

import pytest

from fhempy.lib import fhem_pythonbinding
from fhempy.lib.core import memory_usage
from fhempy.lib.system_monitor import memory_report
from fhempy.lib.system_monitor import system_monitor as mod
from tests.utils import mock_fhem

MB = 1024 * 1024
NAME = "sysmon"


@pytest.fixture
def example(monkeypatch):
    """a module of fhempy with two devices"""
    monkeypatch.setattr(memory_usage, "PAUSE", 0)
    module = types.ModuleType("fhempy.lib.example.example")

    class Device:
        pass

    Device.__module__ = module.__name__
    module.Device = Device
    module.TABLE = [float(i) for i in range(2000)]
    monkeypatch.setitem(sys.modules, "fhempy.lib.example", types.ModuleType("x"))
    monkeypatch.setitem(sys.modules, module.__name__, module)
    first, second = Device(), Device()
    first.data = {i: bytes(1000) + str(i).encode() for i in range(3000)}
    first.other = second
    first.table = module.TABLE
    second.text = "x" * (2 * MB)
    second.me = second
    return {"First": first, "Second": second}


def of(result, name):
    return result["sizes"].get((("device", "example"), name), 0)


def test_seen():
    seen = memory_usage.Seen()
    objects = [object() for _ in range(1000)]
    assert all(seen.add(o) for o in objects)
    assert not any(seen.add(o) for o in objects)


def test_module_owner():
    owner = memory_usage.module_owner
    assert owner("fhempy.lib.wled.wled", {"wled"}) == ("device", "wled")
    assert owner("fhempy.lib.core.workers", {"wled"}) == ("core", "core.workers")
    assert owner("aiohttp.client") == ("library", "aiohttp")
    assert owner(None) == ("library", "python")


@pytest.mark.asyncio
async def test_devices_and_modules_count_their_own(example):
    result = await memory_usage.measure(example)
    assert 3.0 * MB < of(result, "First data") < 3.6 * MB
    assert 2 * MB <= of(result, "Second text") < 2.1 * MB
    # another device and a variable of the module aren't part of the device
    assert of(result, "First other") == 0
    assert of(result, "First table") == 0
    assert of(result, "TABLE") == pytest.approx(2000 * 32, rel=0.2)
    assert result["objects"] > 10000
    lengths = [entry[0] for entry in result["biggest"]]
    assert lengths == sorted(lengths, reverse=True)


@pytest.mark.asyncio
async def test_background_tasks_and_caches(example):
    module = sys.modules["fhempy.lib.example.example"]
    code = (
        "import asyncio\n"
        "async def loop():\n"
        "    kept = 'y' * 3000000\n"
        "    await asyncio.sleep(100)\n"
        "    return kept\n"
        "class Cache:\n"
        "    entries = ['z' * 1000 + str(i) for i in range(1000)]\n"
    )
    exec(code, module.__dict__)
    task = asyncio.create_task(module.loop())
    await asyncio.sleep(0)
    result = await memory_usage.measure(example)
    task.cancel()
    assert of(result, "task loop") > 2.8 * MB
    assert of(result, "code Cache") > 0.9 * MB


@pytest.mark.asyncio
async def test_loop_goes_on(example):
    walk = memory_usage.Walk(example)
    steps = walk.run(asyncio.get_running_loop())
    counts = []
    before = 0
    for _ in steps:
        counts.append(walk.objects - before)
        before = walk.objects
        if len(counts) % 50 == 0:
            await asyncio.sleep(0)
    assert max(counts) <= 2 * memory_usage.STEP
    assert len(counts) > 50


@pytest.mark.asyncio
async def test_walk_ends_with_classes_which_create_objects(example):
    """MagicMock creates a new mock whenever its __sizeof__ is asked"""

    class Growing:
        def __sizeof__(self):
            self.next = Growing()
            return 100

    example["First"].mock = MagicMock()
    example["First"].growing = Growing()
    walk = memory_usage.Walk(example)
    for count, _ in enumerate(walk.run(asyncio.get_running_loop())):
        assert walk.objects < 3000000
        if count % 50 == 0:
            await asyncio.sleep(0)
    assert not hasattr(example["First"].growing, "next")


@pytest.mark.asyncio
async def test_walk_stops_at_the_memory_of_the_process(example, monkeypatch):
    monkeypatch.setattr(memory_usage, "LIMIT", 0.01)
    result = await memory_usage.measure(example)
    assert not result["complete"]
    assert result["python"] < 10 * MB
    result["processes"] = []
    assert "incomplete" in memory_report.report(result, None, False, "EN")


def result_of(sizes, when=1000.0, **fields):
    result = {
        "time": when,
        "sizes": sizes,
        "biggest": [(3000, 1, "dict", ("device", "example"), "First data")],
        "process": 100 * MB,
        "python": sum(sizes.values()),
        "native": 5 * MB,
        "program": 20 * MB,
        "rest": 10 * MB,
        "processes": [(40 * MB, "habits")],
    }
    result.update(fields)
    return result


def test_report_names_what_has_grown():
    device, library = ("device", "example"), ("library", "aiohttp")
    before = result_of({(device, "First data"): 3 * MB, (library, "code"): 2 * MB})
    before["owners"] = memory_report.owners(before["sizes"])[0]
    now = result_of(
        {
            (device, "First data"): 9 * MB,
            (library, "code"): 2 * MB,
            (("library", "small"), "code"): 1000,
        },
        when=90000.0,
    )
    text = memory_report.report(now, before, False, "EN")
    lines = {line.strip().split("  ")[0]: line for line in text.splitlines()}
    assert lines["example"].endswith("9.0 MB     +6.0")
    assert lines["First data"].endswith("9.0 MB")
    assert lines["aiohttp"].endswith("2.0 MB")
    assert "1 others" in lines
    assert "example First data: dict, 3000 entries" in text
    assert "habits" in lines
    german = memory_report.report(before, before, True, "DE")
    assert "Messung läuft" in german
    assert "Veränderung" not in german


def test_processes_below_this_one(mocker):
    known = {1: (0, "init"), 5: (1, "python"), 6: (5, "a"), 7: (6, "b"), 8: (1, "c")}
    mocker.patch.object(memory_report, "parents", lambda: known)
    mocker.patch.object(memory_usage, "smaps", lambda pid: {"Pss": pid * MB})
    worker = types.SimpleNamespace(proc=types.SimpleNamespace(pid=6))
    stopped = types.SimpleNamespace(proc=None)
    groups = memory_report.worker_groups({"habits": worker, "x": stopped})
    assert groups == {6: "habits"}
    assert memory_report.processes(5, groups) == [(7 * MB, "b"), (6 * MB, "habits")]
    assert memory_report.program_name("python3", "python3\0-u\0/x/host.py\0") == (
        "host.py"
    )


def test_smaps_of_missing_process():
    assert memory_usage.smaps(0) == {}


@pytest.mark.asyncio
async def test_get_measures_in_the_background(mocker, monkeypatch, example):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    monkeypatch.setattr(memory_report, "first", None)
    monkeypatch.setattr(memory_report, "last", None)
    monkeypatch.setattr(memory_report, "_lock", asyncio.Lock())
    monkeypatch.setattr(fhem_pythonbinding, "loadedModuleInstances", example)
    device = mod.system_monitor(logging.getLogger("test"))
    device.hash = {"NAME": NAME, "FHEMPYTYPE": "system_monitor"}
    assert "in the background" in device.get_memory(device.hash, {})
    task = device._memory_task
    # a second call doesn't start it again
    device.get_memory(device.hash, {})
    assert device._memory_task is task
    await task
    assert "memory_measured" in mock_fhem.readings[NAME]
    text = device.get_memory(device.hash, {})
    assert "example" in text and "Second text" in text
    assert "Change since" not in text
    # an old result is shown and measured again
    memory_report.last["time"] = time.time() - memory_report.MAX_AGE - 1
    memory_report.first["time"] = memory_report.last["time"]
    example["Second"].more = collections.deque(["q" * MB, "r" * MB])
    assert "is running" in device.get_memory(device.hash, {})
    await device._memory_task
    text = device.get_memory(device.hash, {})
    assert "Change since" in text and "Second more" in text
