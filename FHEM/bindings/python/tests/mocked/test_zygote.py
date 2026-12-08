import asyncio
import os
import signal
import sys
import time

import pytest
from fhempy.lib.core import child_process, workers, zygote

pytestmark = pytest.mark.skipif(not zygote.supported(), reason="fork on Linux only")


def _alive(pid):
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


async def _until(check, timeout=30):
    deadline = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < deadline
        await asyncio.sleep(0.05)


def _env():
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [workers.fhempy_package_dir(), env.get("PYTHONPATH", "")]
    )
    return env


@pytest.mark.asyncio
async def test_worker_forked_and_stopped(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    forks = workers.Forks()
    sock = str(tmp_path / "w.sock")
    try:
        proc = await forks.spawn(["--socket", sock, "--group", "g"], _env())
        assert isinstance(proc, zygote.ForkedProcess)
        # the worker serves its socket like a worker started as process
        await _until(lambda: os.path.exists(sock))
        assert proc.poll() is None
        # own process group, child_process.stop stops it like a Popen
        assert os.getpgid(proc.pid) == proc.pid
        assert await child_process.stop(proc, timeout=5)
        assert proc.returncode == -signal.SIGTERM
        # the zygote keeps running for the next worker
        assert forks.proc.poll() is None
        again = await forks.spawn(["--socket", sock, "--group", "g"], _env())
        await _until(lambda: _alive(again.pid))
        # the worker stops with the zygote (which stops with fhempy)
        await forks.stop()
        await _until(lambda: again.poll() is not None)
        await _until(lambda: not _alive(again.pid))
    finally:
        await forks.stop()


@pytest.mark.asyncio
async def test_broken_zygote_falls_back_to_process(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    forks = workers.Forks()
    monkeypatch.setattr(sys, "executable", "/bin/false")
    for _ in range(3):
        assert await forks.spawn(["--socket", "x", "--group", "g"], _env()) is None
    # given up after 3 attempts, no new start
    assert await forks.spawn(["--socket", "x", "--group", "g"], _env()) is None
    assert forks.proc is None
