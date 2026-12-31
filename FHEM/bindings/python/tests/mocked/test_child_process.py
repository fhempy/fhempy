import os
import subprocess
import sys
import time

import pytest
from fhempy.lib.core import child_process

pytestmark = pytest.mark.skipif(os.name != "posix", reason="process groups")


def process_exists(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # already stopped processes don't count: zombies (Z) and those which are
    # being reaped right now (X)
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().split()[2] not in ("Z", "X")
    except (FileNotFoundError, ProcessLookupError):
        # process was reaped between kill and open/read
        return False


@pytest.mark.asyncio
async def test_stop_also_stops_processes_started_by_the_child(tmp_path):
    pidfile = tmp_path / "grandchild.pid"
    proc = child_process.start(["sh", "-c", f"sleep 60 & echo $! > {pidfile}; wait"])
    while not pidfile.exists() or pidfile.read_text() == "":
        time.sleep(0.01)
    grandchild = int(pidfile.read_text())

    assert await child_process.stop(proc, timeout=5)
    time.sleep(0.1)
    assert not process_exists(grandchild)


@pytest.mark.skipif(sys.platform != "linux", reason="PR_SET_PDEATHSIG")
def test_child_is_stopped_when_fhempy_exits(tmp_path):
    pidfile = tmp_path / "child.pid"
    # simulates fhempy, which exits with os._exit without stopping modules
    parent = (
        "import os, sys\n"
        "from fhempy.lib.core import child_process\n"
        "proc = child_process.start(['sleep', '60'])\n"
        f"open({str(pidfile)!r}, 'w').write(str(proc.pid))\n"
        "os._exit(0)\n"
    )
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    subprocess.run([sys.executable, "-c", parent], check=True, env=env)
    child = int(pidfile.read_text())

    for _ in range(100):
        if not process_exists(child):
            break
        time.sleep(0.1)
    assert not process_exists(child), process_status(child)


@pytest.mark.skipif(sys.platform != "linux", reason="PR_SET_PDEATHSIG")
def test_child_is_stopped_even_if_fhempy_blocks_sigterm(tmp_path):
    pidfile = tmp_path / "child.pid"
    parent = (
        "import os, signal\n"
        "from fhempy.lib.core import child_process\n"
        "signal.pthread_sigmask(signal.SIG_BLOCK, [signal.SIGTERM])\n"
        "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
        "proc = child_process.start(['sleep', '60'])\n"
        f"open({str(pidfile)!r}, 'w').write(str(proc.pid))\n"
        "os._exit(0)\n"
    )
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    subprocess.run([sys.executable, "-c", parent], check=True, env=env)
    child = int(pidfile.read_text())

    for _ in range(100):
        if not process_exists(child):
            break
        time.sleep(0.1)
    assert not process_exists(child), process_status(child)


def process_status(pid):
    """State and signal masks of a process for the failure message"""
    try:
        with open(f"/proc/{pid}/status") as f:
            return "".join(
                line
                for line in f
                if line.split(":")[0]
                in ("Name", "State", "PPid", "SigBlk", "SigIgn", "SigPnd", "ShdPnd")
            )
    except OSError as exc:
        return repr(exc)


def wait_for(condition, timeout=5):
    for _ in range(int(timeout * 100)):
        if condition():
            return True
        time.sleep(0.01)
    return condition()


def test_output_goes_to_own_log_file_and_crash_is_reported(tmp_path, mocker):
    logger = mocker.Mock()
    log = child_process.OutputLog(str(tmp_path / "log" / "dev.log"), logger)
    proc = child_process.start(
        ["sh", "-c", "for i in 1 2 3; do echo line$i; done; echo err >&2; exit 3"],
        output_log=log,
    )
    assert wait_for(lambda: logger.error.called)
    assert proc.returncode == 3
    assert (tmp_path / "log" / "dev.log").read_text() == "line1\nline2\nline3\nerr\n"
    message = logger.error.call_args[0][0]
    assert "code 3" in message
    assert message.endswith("line3\nerr")


def test_log_file_is_rotated(tmp_path, mocker):
    path = tmp_path / "dev.log"
    log = child_process.OutputLog(str(path), mocker.Mock(), max_bytes=100)
    proc = child_process.start(
        ["sh", "-c", "for i in $(seq 1 100); do echo line$i; done"], output_log=log
    )
    assert wait_for(lambda: proc.returncode is not None)
    time.sleep(0.1)
    assert (tmp_path / "dev.log.1").exists()
    assert (tmp_path / "dev.log.2").exists()
    assert not (tmp_path / "dev.log.3").exists()
    assert "line100" in path.read_text()


@pytest.mark.asyncio
async def test_stop_is_not_reported_as_crash(tmp_path, mocker):
    logger = mocker.Mock()
    log = child_process.OutputLog(str(tmp_path / "dev.log"), logger)
    proc = child_process.start(["sleep", "60"], output_log=log)
    assert await child_process.stop(proc, timeout=5)
    time.sleep(0.2)
    logger.error.assert_not_called()


def test_crash_of_process_writing_its_own_log_is_reported(tmp_path, mocker):
    logger = mocker.Mock()
    path = tmp_path / "server.log"
    path.write_text("".join(f"old{i}\n" for i in range(30)) + "FATAL boom\n")
    log = child_process.OutputLog(str(path), logger, capture=False)
    child_process.start(["sh", "-c", "exit 1"], output_log=log)
    assert wait_for(lambda: logger.error.called)
    message = logger.error.call_args[0][0]
    assert message.endswith("FATAL boom")
    assert "old10\n" not in message and "old11" in message


@pytest.mark.asyncio
async def test_start_async_forks_outside_the_event_loop(mocker):
    """The fork of the big fhempy process took more than a second on a slow
    Raspberry Pi and blocked the event loop."""
    import threading

    threads = []
    original = child_process.subprocess.Popen

    def popen(*args, **kwargs):
        threads.append(threading.current_thread())
        return original(*args, **kwargs)

    mocker.patch.object(child_process.subprocess, "Popen", popen)
    proc = await child_process.start_async(["true"])
    assert proc.wait(timeout=10) == 0
    assert threads and threads[0] is not threading.main_thread()


def test_same_crash_again_is_one_line(tmp_path, mocker):
    """a crash loop (e.g. zigbee2mqtt without USB stick) filled the log with
    the same lines every few seconds"""
    logger = mocker.Mock()
    path = tmp_path / "z2m.log"
    for run in range(3):
        log = child_process.OutputLog(str(path), logger)
        proc = child_process.start(
            [
                "sh",
                "-c",
                f"echo 12:00:0{run} start; echo at port.js:{run}; "
                "echo error: no adapter; exit 1",
            ],
            output_log=log,
        )
        assert wait_for(lambda: proc.returncode is not None)
        assert wait_for(
            lambda: logger.error.call_count + logger.warning.call_count == run + 1
        )
    assert logger.error.call_count == 1
    assert "error: no adapter" in logger.error.call_args[0][0]
    assert logger.warning.call_count == 2
    assert "same output as before" in logger.warning.call_args[0][0]


def test_restart_backoff(mocker):
    now = [1000.0]
    mocker.patch.object(child_process.time, "monotonic", lambda: now[0])
    backoff = child_process.RestartBackoff(first=10, maximum=60, stable=300)
    delays = []
    for _ in range(5):
        backoff.started()
        now[0] += 5  # crashes right after the start
        delays.append(backoff.next_delay())
    assert delays == [10, 20, 40, 60, 60]
    # ran long enough: the next crash restarts quickly again
    backoff.started()
    now[0] += 400
    assert backoff.next_delay() == 10


@pytest.mark.skipif(sys.platform != "linux", reason="/proc")
def test_hanging_leftover_of_killed_fhempy_is_stopped(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # a program which ignores SIGTERM, like a server hanging in its shutdown
    args = ["sh", "-c", "trap '' TERM; sleep 60 & wait; sleep 60"]
    # started by the last fhempy, which was killed meanwhile
    old = subprocess.Popen(args, start_new_session=True)
    child_process._remember(child_process._pid_file(args), old.pid)
    other = subprocess.Popen(["sleep", "60"], start_new_session=True)

    new = child_process.start(args)
    try:
        old.wait(timeout=5)
        assert old.returncode == -9
        assert new.poll() is None
        # only the program with the same arguments
        assert other.poll() is None
    finally:
        new.kill()
        other.kill()
        new.wait()
        other.wait()


@pytest.mark.skipif(sys.platform != "linux", reason="/proc")
def test_number_of_another_process_is_not_killed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = ["sleep", "61"]
    other = subprocess.Popen(["sleep", "60"], start_new_session=True)
    path = child_process._pid_file(args)
    os.makedirs(os.path.dirname(path))
    # the number of the old program belongs to another process now
    with open(path, "w") as f:
        f.write(f"{other.pid} 1")
    new = child_process.start(args)
    try:
        assert other.poll() is None
        with open(path) as f:
            assert f.read().split()[0] == str(new.pid)
    finally:
        new.kill()
        other.kill()
        new.wait()
        other.wait()


def run_logged(tmp_path, mocker, monkeypatch, script, **limits):
    """a program after its start phase; returns (log, proc, writes)"""
    monkeypatch.setattr(child_process, "LOG_START", 0)
    for name, value in limits.items():
        monkeypatch.setattr(child_process, name, value)
    log = child_process.OutputLog(str(tmp_path / "dev.log"), mocker.Mock())
    writes = []
    original = log._write
    # noted when it is in the file
    log._write = lambda data: (original(data), writes.append(data))
    proc = child_process.start(["sh", "-c", script], output_log=log)
    return log, proc, writes


def test_output_is_collected_until_the_program_ends(tmp_path, mocker, monkeypatch):
    script = "for i in 1 2 3; do echo info $i; sleep 0.1; done"
    _, _, writes = run_logged(tmp_path, mocker, monkeypatch, script)
    assert wait_for(lambda: writes)
    time.sleep(0.2)
    assert writes == [b"info 1\ninfo 2\ninfo 3\n"]


def test_collected_output_is_written_after_the_delay(tmp_path, mocker, monkeypatch):
    """also when the program is quiet afterwards"""
    _, proc, writes = run_logged(
        tmp_path, mocker, monkeypatch, "echo info; exec sleep 30", LOG_DELAY=0.3
    )
    try:
        assert wait_for(lambda: writes)
        assert (tmp_path / "dev.log").read_text() == "info\n"
    finally:
        proc.kill()
        proc.wait()


def test_problems_are_written_right_away(tmp_path, mocker, monkeypatch):
    script = (
        "echo '{\"error\": null}'; sleep 0.3; echo error: no adapter; exec sleep 30"
    )
    _, proc, writes = run_logged(tmp_path, mocker, monkeypatch, script)
    try:
        assert wait_for(lambda: writes)
        assert writes == [b'{"error": null}\nerror: no adapter\n']
    finally:
        proc.kill()
        proc.wait()
