import os
import subprocess
import sys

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
