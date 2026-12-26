import asyncio
import os

import pytest

from fhempy.lib.core import startup_gate


@pytest.fixture(autouse=True)
def fast_gate(monkeypatch, tmp_path):
    # the lock file is created in .fhempy/run of the working directory
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(startup_gate, "SAMPLE_SECONDS", 0.01)
    monkeypatch.setattr(startup_gate, "BUSY_RETRY", 0.01)
    # conftest turns the staged start off for all other tests
    monkeypatch.setattr(startup_gate, "STARTUP_WINDOW", 120)
    monkeypatch.delenv(startup_gate.DISABLE_ENV, raising=False)


def fake_load(monkeypatch, results):
    """measure() returns the next entry of results, the last one repeats."""
    calls = []

    async def measure(with_loadavg=False, probe=None):
        calls.append(with_loadavg)
        await asyncio.sleep(0)
        return results[min(len(calls) - 1, len(results) - 1)]

    monkeypatch.setattr(startup_gate, "measure", measure)
    return calls


@pytest.mark.asyncio
async def test_calm_system_loads_everything_at_once(monkeypatch):
    calls = fake_load(monkeypatch, [[]])
    gate = startup_gate.StartupGate()
    gate.begin()
    tokens = await asyncio.wait_for(
        asyncio.gather(*(gate.turn(f"dev{i}", "helloworld") for i in range(5))),
        1,
    )
    assert tokens == [None] * 5
    assert not gate.staged
    # measured once for all devices
    assert calls == [True]


@pytest.mark.asyncio
async def test_no_gate_after_startup_window(monkeypatch):
    calls = fake_load(monkeypatch, [["cpu pressure 90%"]])
    monkeypatch.setattr(startup_gate, "STARTUP_WINDOW", 0)
    gate = startup_gate.StartupGate()
    gate.begin()
    assert await gate.turn("late", "helloworld") is None
    assert calls == []


@pytest.mark.asyncio
async def test_without_begin_nothing_waits(monkeypatch):
    fake_load(monkeypatch, [["cpu pressure 90%"]])
    gate = startup_gate.StartupGate()
    assert await gate.turn("dev", "helloworld") is None


@pytest.mark.asyncio
async def test_busy_system_loads_one_by_one_heavy_last(monkeypatch):
    # busy at start, then calm
    fake_load(monkeypatch, [["cpu pressure 80%"], []])
    reports = []
    gate = startup_gate.StartupGate()
    gate.begin(reports.append)
    order = []
    running = []
    waiting_shown = []

    async def device(name, fhempy_type):
        async def on_wait():
            waiting_shown.append(name)

        token = await gate.turn(name, fhempy_type, on_wait)
        assert token is not None
        running.append(name)
        assert len(running) == 1, "two devices loaded at once"
        order.append(name)
        await asyncio.sleep(0.01)
        running.remove(name)
        gate.done(token)

    await asyncio.wait_for(
        asyncio.gather(
            device("matter1", "matter"),
            device("plug", "tuya"),
            device("timeline1", "timeline"),
            device("weather", "geosphere"),
        ),
        5,
    )
    assert gate.staged
    assert order == ["plug", "weather", "matter1", "timeline1"]
    assert sorted(waiting_shown) == sorted(order)
    assert reports[-1].startswith("staged start 4/4: finished")


@pytest.mark.asyncio
async def test_waits_while_busy(monkeypatch):
    calls = fake_load(
        monkeypatch,
        [["cpu pressure 80%"], ["io pressure 70%"], ["swapping 300 pages/s"], []],
    )
    reports = []
    gate = startup_gate.StartupGate()
    gate.begin(reports.append)
    token = await asyncio.wait_for(gate.turn("dev", "helloworld"), 5)
    assert token is not None
    # decision, two busy measurements, one calm
    assert len(calls) == 4
    assert any("waiting for lower system load (io)" in r for r in reports)
    assert any("waiting for lower system load (swapping)" in r for r in reports)
    gate.done(token)


@pytest.mark.asyncio
async def test_time_limit_starts_remaining_devices(monkeypatch):
    fake_load(monkeypatch, [["cpu pressure 80%"]])
    reports = []
    gate = startup_gate.StartupGate()
    gate.begin(reports.append)
    task = asyncio.ensure_future(gate.turn("dev", "helloworld"))
    await asyncio.sleep(0.05)
    assert not task.done()
    monkeypatch.setattr(startup_gate, "MAX_DURATION", 0)
    await asyncio.wait_for(task, 2)
    assert task.result() is None
    assert any("time limit" in r for r in reports)
    # devices after the limit don't wait at all
    assert await gate.turn("dev2", "helloworld") is None


@pytest.mark.asyncio
async def test_lease_passes_turn_on(monkeypatch):
    fake_load(monkeypatch, [["cpu pressure 80%"], []])
    monkeypatch.setattr(startup_gate, "TURN_LEASE", 0.05)
    gate = startup_gate.StartupGate()
    gate.begin()
    first = await asyncio.wait_for(gate.turn("slow", "helloworld"), 2)
    # slow never calls done(), the next device starts after the lease
    second = await asyncio.wait_for(gate.turn("next", "helloworld"), 2)
    assert first != second
    gate.done(second)
    gate.done(first)


@pytest.mark.asyncio
async def test_cancelled_waiter_is_skipped(monkeypatch):
    fake_load(monkeypatch, [["cpu pressure 80%"], []])
    gate = startup_gate.StartupGate()
    gate.begin()
    first = await asyncio.wait_for(gate.turn("a", "helloworld"), 2)
    cancelled = asyncio.ensure_future(gate.turn("b", "helloworld"))
    third = asyncio.ensure_future(gate.turn("c", "helloworld"))
    await asyncio.sleep(0.02)
    cancelled.cancel()
    gate.done(first)
    token = await asyncio.wait_for(third, 2)
    assert token is not None
    gate.done(token)


@pytest.mark.asyncio
async def test_file_lock_serializes_processes(monkeypatch):
    fake_load(monkeypatch, [["cpu pressure 80%"], []])
    # another fhempy process (e.g. a worker) holds the lock
    other = startup_gate._FileLock()
    assert other.try_acquire()
    gate = startup_gate.StartupGate()
    gate.begin()
    task = asyncio.ensure_future(gate.turn("dev", "helloworld"))
    await asyncio.sleep(0.1)
    assert not task.done()
    other.release()
    token = await asyncio.wait_for(task, 2)
    assert token is not None
    gate.done(token)


def write_proc(root, cpu_some, io_some, swap, avail_kb, loadavg="0.5"):
    os.makedirs(root / "pressure", exist_ok=True)
    (root / "pressure" / "cpu").write_text(
        f"some avg10=0.00 avg60=0.00 avg300=0.00 total={cpu_some}\n"
        "full avg10=0.00 avg60=0.00 avg300=0.00 total=0\n"
    )
    (root / "pressure" / "io").write_text(
        f"some avg10=0.00 avg60=0.00 avg300=0.00 total={io_some}\n"
        "full avg10=0.00 avg60=0.00 avg300=0.00 total=0\n"
    )
    (root / "vmstat").write_text(f"pswpin {swap}\npswpout 0\n")
    (root / "meminfo").write_text(
        f"MemTotal: 1000000 kB\nMemFree: 1000 kB\nMemAvailable: {avail_kb} kB\n"
    )
    (root / "stat").write_text("cpu 1 0 1 100 0 0 0 0 0 0\nprocs_running 1\n")
    (root / "loadavg").write_text(f"{loadavg} 0.5 0.5 1/100 1234\n")


def test_evaluate_reads_psi_swap_and_memory(monkeypatch, tmp_path):
    monkeypatch.setattr(startup_gate, "PROC", str(tmp_path))
    write_proc(tmp_path, 0, 0, 0, 500000)
    first = startup_gate._snapshot()

    def second():
        # exactly one second later, however slow the test runs
        return startup_gate._snapshot() | {"time": first["time"] + 1}

    write_proc(tmp_path, 100_000, 100_000, 10, 500000)
    assert startup_gate.evaluate(first, second()) == []

    write_proc(tmp_path, 600_000, 800_000, 500, 50000, loadavg="40")
    reasons = startup_gate.evaluate(first, second(), True)
    kinds = [r.split()[0] for r in reasons]
    assert kinds == ["cpu", "io", "swapping", "memory", "load"]


def test_evaluate_without_psi_uses_proc_stat(monkeypatch, tmp_path):
    monkeypatch.setattr(startup_gate, "PROC", str(tmp_path))
    monkeypatch.setattr(os, "cpu_count", lambda: 2)
    write_proc(tmp_path, 0, 0, 0, 500000)
    for name in ("cpu", "io"):
        (tmp_path / "pressure" / name).unlink()
    (tmp_path / "stat").write_text("cpu 0 0 0 0 0 0 0 0\nprocs_running 1\n")
    first = startup_gate._snapshot()
    first["time"] -= 1
    (tmp_path / "stat").write_text("cpu 95 0 0 5 0 0 0 0\nprocs_running 5\n")
    assert startup_gate.evaluate(first, startup_gate._snapshot()) == ["cpu busy 95%"]
    (tmp_path / "stat").write_text("cpu 95 0 0 5 0 0 0 0\nprocs_running 1\n")
    assert startup_gate.evaluate(first, startup_gate._snapshot()) == []


@pytest.mark.asyncio
async def test_environment_turns_it_off(monkeypatch):
    calls = fake_load(monkeypatch, [["cpu pressure 90%"]])
    monkeypatch.setenv(startup_gate.DISABLE_ENV, "0")
    gate = startup_gate.StartupGate()
    gate.begin()
    assert await gate.turn("dev", "helloworld") is None
    assert calls == []


@pytest.mark.asyncio
async def test_slow_fhem_answer_counts_as_busy(monkeypatch):
    """FHEM busy on one CPU of several doesn't show in the system load, its
    late answer to a ping does."""
    monkeypatch.setattr(startup_gate, "evaluate", lambda *args, **kwargs: [])

    async def slow():
        return 7.4

    async def fast():
        return 0.05

    assert await startup_gate.measure(probe=slow) == ["fhem busy 7400ms"]
    assert await startup_gate.measure(probe=fast) == []
    assert await startup_gate.measure() == []


@pytest.mark.asyncio
async def test_fhem_without_answer_counts_as_busy(monkeypatch):
    monkeypatch.setattr(startup_gate, "evaluate", lambda *args, **kwargs: [])
    monkeypatch.setattr(startup_gate, "FHEM_PROBE_TIMEOUT", 0.05)
    monkeypatch.setattr(startup_gate, "FHEM_SLOW", 0.01)

    async def hangs():
        await asyncio.sleep(10)

    async def closed():
        raise ConnectionError("closed")

    assert await startup_gate.measure(probe=hangs) == ["fhem busy 50ms"]
    # no connection: nothing to wait for
    assert await startup_gate.measure(probe=closed) == []


@pytest.mark.asyncio
async def test_gate_waits_for_busy_fhem(monkeypatch):
    monkeypatch.setattr(startup_gate, "evaluate", lambda *args, **kwargs: [])
    latencies = [5.0, 5.0, 4.0, 0.1]
    probes = []

    async def probe():
        probes.append(1)
        return latencies[min(len(probes) - 1, len(latencies) - 1)]

    reports = []
    gate = startup_gate.StartupGate()
    gate.begin(reports.append, probe)
    token = await asyncio.wait_for(gate.turn("dev", "helloworld"), 1)
    assert gate.staged
    assert token is not None
    gate.done(token)
    assert len(probes) == 4
    assert any("waiting for lower system load (fhem)" in r for r in reports)
