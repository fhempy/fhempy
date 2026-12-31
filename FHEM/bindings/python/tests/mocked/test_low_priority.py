import asyncio
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from fhempy.lib.core import child_process, low_priority

GIB = 1024 * 1024 * 1024


@pytest.mark.parametrize(
    "memory,cpus,jobs",
    [
        (int(0.9 * GIB), 4, 1),  # Raspberry Pi 3, 1 GB
        (int(1.9 * GIB), 4, 1),  # 2 GB
        (int(3.8 * GIB), 4, 3),  # 4 GB
        (8 * GIB, 4, None),  # enough memory for all cores
        (int(0.9 * GIB), 1, None),  # one core, nothing to limit
    ],
)
def test_build_jobs(memory, cpus, jobs):
    assert low_priority.build_jobs(memory, cpus) == jobs


def test_build_jobs_unknown_memory(monkeypatch):
    monkeypatch.setattr(low_priority, "total_memory", lambda: None)
    assert low_priority.build_jobs(cpus=4) is None


def test_environ_limits_jobs_and_keeps_user_values():
    env = low_priority.environ(
        {"PLATFORMIO_RUN_JOBS": "2", "MAKEFLAGS": "-s", "PATH": "/bin"}, jobs=1
    )
    assert env["ESPHOME_DEFAULT_COMPILE_PROCESS_LIMIT"] == "1"
    assert env["UV_CONCURRENT_BUILDS"] == "1"
    assert env["CMAKE_BUILD_PARALLEL_LEVEL"] == "1"
    assert env["PLATFORMIO_RUN_JOBS"] == "2"
    assert env["MAKEFLAGS"] == "-s -j1"
    assert env["PATH"] == "/bin"


def test_environ_keeps_user_makeflags_jobs():
    assert low_priority.environ({"MAKEFLAGS": "-j3"}, jobs=1)["MAKEFLAGS"] == "-j3"


def test_environ_unchanged_with_enough_memory():
    assert low_priority.environ({"PATH": "/bin"}, jobs=None) == {"PATH": "/bin"}


def test_environ_does_not_change_os_environ(monkeypatch):
    monkeypatch.delenv("PLATFORMIO_RUN_JOBS", raising=False)
    low_priority.environ(jobs=1)
    assert "PLATFORMIO_RUN_JOBS" not in os.environ


@pytest.mark.skipif(sys.platform != "linux", reason="nice/ionice")
def test_command_runs_with_lowest_priority():
    out = subprocess.run(
        low_priority.command([sys.executable, "-c", "import os; print(os.nice(0))"]),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert out.strip() == "19"


def test_broken_prefix_is_dropped(monkeypatch):
    monkeypatch.setattr(low_priority, "_works", lambda prefix: False)
    low_priority._prefix.cache_clear()
    try:
        assert low_priority.command(["prog"]) == ["prog"]
    finally:
        low_priority._prefix.cache_clear()


@pytest.mark.skipif(sys.platform != "linux", reason="nice")
def test_child_process_low_priority(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(low_priority, "build_jobs", lambda: 1)
    monkeypatch.delenv("PLATFORMIO_RUN_JOBS", raising=False)
    proc = child_process.start(
        [
            sys.executable,
            "-c",
            "import os; print(os.nice(0), os.environ['PLATFORMIO_RUN_JOBS'])",
        ],
        low_priority=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    out, _ = proc.communicate(timeout=30)
    assert out.split() == ["19", "1"]


@pytest.fixture
def system(monkeypatch):
    """Memory in MB, pages read back from swap and the clock of the guard"""
    values = {"total": 920, "available": 500, "pages": 0, "now": 0.0}
    monkeypatch.setattr(
        low_priority, "total_memory", lambda: values["total"] * low_priority.MB
    )
    monkeypatch.setattr(
        low_priority, "available_memory", lambda: values["available"] * low_priority.MB
    )
    monkeypatch.setattr(low_priority, "_swapped_in", lambda: values["pages"])
    return values


@pytest.fixture
def clock(system, monkeypatch):
    fake_time = SimpleNamespace(monotonic=lambda: system["now"])
    monkeypatch.setattr(low_priority, "time", fake_time)
    return system


def after(guard, clock, seconds, pages=0):
    clock["now"] += seconds
    clock["pages"] += pages
    return guard.exhausted()


def test_guard_without_memory(clock):
    clock["available"] = 40
    guard = low_priority.MemoryGuard()
    assert [after(guard, clock, 1) for _ in range(3)] == [False, False, True]


def test_guard_ignores_a_short_peak(clock):
    guard = low_priority.MemoryGuard()
    for available in (40, 40, 100, 40, 40):
        clock["available"] = available
        assert after(guard, clock, 1) is False


@pytest.mark.parametrize("available,stopped", [(100, True), (400, False)])
def test_guard_permanent_swapping(clock, available, stopped):
    clock["available"] = available
    guard = low_priority.MemoryGuard()
    assert not any(after(guard, clock, 1, 1000) for _ in range(19))
    assert after(guard, clock, 1, 1000) is stopped


def test_low_memory_note(system):
    assert low_priority.low_memory_note() == ""
    system["available"] = 150
    assert "only 150 MB memory" in low_priority.low_memory_note()


linux = pytest.mark.skipif(sys.platform != "linux", reason="Linux only")


def shell(script):
    return ["sh", "-c", script]


@linux
def test_run_priorities_and_output():
    returncode, stdout, stderr = low_priority.run(
        shell(
            "nice; cat /proc/self/oom_score_adj;"
            "echo 'Resolved 2 packages in 1ms' >&2; echo broken >&2; exit 3"
        )
    )
    assert returncode == 3
    assert stdout.split() == [b"19", b"1000"]
    # the progress isn't part of the error
    assert stderr == b"broken\n"


@linux
@pytest.mark.parametrize(
    "output,stopped",
    [
        ("", True),
        ("Resolved 2 packages in 1ms\nDownloading aiohttp (1.6MiB)", True),
        ("Resolved 2 packages in 1ms\n   Building multidict==6.1.0", True),
        # everything cached: the files are replaced right away
        ("Resolved 2 packages in 1ms", False),
        ("Resolved 2 packages in 1ms\n   Building a==1\nPrepared 1 package", False),
        ("Installing collected packages: aiohttp\nBuilding x", False),
    ],
)
def test_only_stopped_while_no_files_are_replaced(monkeypatch, output, stopped):
    monkeypatch.setattr(low_priority.MemoryGuard, "exhausted", lambda self: True)
    script = shell(f"echo '{output}'; sleep 2 & wait; cat /proc/$$/oom_score_adj")
    if stopped:
        with pytest.raises(low_priority.OutOfMemory):
            low_priority.run(script)
    else:
        returncode, stdout, _ = low_priority.run(script)
        assert returncode == 0
        # the kernel doesn't choose it first now
        assert stdout.split()[-1] == b"0"


@linux
@pytest.mark.asyncio
async def test_timeout_stops_the_children(tmp_path):
    pid_file = tmp_path / "pid"
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(
            low_priority.run_async(shell(f"sleep 60 & echo $! >{pid_file}; wait")), 1
        )
    await stopped(int(pid_file.read_text()))


async def stopped(pid):
    for _ in range(60):
        if not running(pid):
            return
        await asyncio.sleep(0.1)
    raise AssertionError("still running")


def running(pid):
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] not in "ZX"
    except OSError:
        return False


@linux
def test_killed_by_the_kernel():
    with pytest.raises(low_priority.OutOfMemory):
        low_priority.run(shell("kill -9 $$"))


@linux
@pytest.mark.asyncio
async def test_run_async_stops_with_the_task(tmp_path):
    pid_file = tmp_path / "pid"
    task = asyncio.create_task(
        low_priority.run_async(shell(f"echo $$ >{pid_file}; exec sleep 60"))
    )
    while not pid_file.exists() or not pid_file.read_text():
        await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await stopped(int(pid_file.read_text()))
