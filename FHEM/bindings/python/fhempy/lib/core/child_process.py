"""Start and stop external programs (e.g. esphome dashboard) used by modules.

Child processes are started in their own process group and, on Linux, are
terminated by the kernel as soon as fhempy exits. This makes sure that no
program keeps running (and keeps ports or FHEM's output pipe open) after a
fhempy update, restart or crash.
"""

import asyncio
import ctypes
import functools
import hashlib
import os
import re
import select
import signal
import subprocess
import sys
import threading
import time

from . import low_priority as low_prio

PR_SET_PDEATHSIG = 1

# pid -> module which started the program, for its memory in system_monitor
modules = {}

# output of a program is written after this long (s) ...
LOG_DELAY = 300
# ... or this many bytes, problems right away
LOG_BUFFER = 256 * 1024
# the start is written line by line, somebody may be watching it (s)
LOG_START = 120
# (not the keys of JSON values like "error": null)
_PROBLEM = re.compile(
    rb"(?<![\"'])\b(error|warn|warning|fatal|traceback)\b(?![\"'])", re.IGNORECASE
)


@functools.cache
def _libc():
    return ctypes.CDLL(None, use_errno=True)


def _terminate_with_parent(parent_pid):
    """Returns the preexec_fn which lets the kernel stop the child with fhempy."""

    def preexec():
        # runs in the child before exec, SIGTERM must work there even if the
        # thread which started the child blocks or ignores it
        signal.pthread_sigmask(signal.SIG_UNBLOCK, [signal.SIGTERM])
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        _libc().prctl(PR_SET_PDEATHSIG, signal.SIGTERM)
        # fhempy exited before prctl, the kernel doesn't send the signal then
        if os.getppid() != parent_pid:
            os.kill(os.getpid(), signal.SIGTERM)

    return preexec


def log_path(name):
    """Log file for the output of a child process, e.g. .fhempy/log/z2m.log"""
    return os.path.join(os.getcwd(), ".fhempy", "log", name + ".log")


# last lines of crashed processes by log file: the same crash again is logged
# in one line
_LAST_CRASH = {}


def _without_numbers(lines):
    # the end of the output of this crash, timestamps and pids differ
    return [re.sub(r"\d+", "", line) for line in lines[-3:]]


class RestartBackoff:
    """Delay before a crashed process is started again: it doubles while the
    process keeps crashing right after the start (e.g. a missing USB stick),
    so a crash loop doesn't use the CPU of a Raspberry Pi all the time."""

    def __init__(self, first=10, maximum=600, stable=300):
        self.first = first
        self.maximum = maximum
        self.stable = stable
        self._delay = first
        self._started = None

    def started(self):
        self._started = time.monotonic()

    def next_delay(self):
        if self._started is not None and time.monotonic() - self._started >= (
            self.stable
        ):
            self._delay = self.first
        delay = self._delay
        self._delay = min(self._delay * 2, self.maximum)
        return delay


class OutputLog:
    """Log file of a child process.

    With capture=True stdout and stderr of the process are written to a
    rotating log file instead of the fhempy log (which FHEM reads line by
    line). The output is collected for some minutes: each write of one line
    costs the SD card a whole block and the journal of the file system. With
    capture=False the process writes path itself.
    If the process exits with an error (not stopped by stop()), the last
    lines of the file are written to the fhempy log."""

    def __init__(
        self,
        path,
        logger=None,
        capture=True,
        max_bytes=5 * 1024 * 1024,
        backup_count=2,
        tail_lines=20,
    ):
        self.path = path
        self.logger = logger
        self.capture = capture
        self.max_bytes = max_bytes
        self.backup_count = backup_count
        self.tail_lines = tail_lines
        self.stopping = False

    def tail(self):
        """Last lines of the log file"""
        try:
            with open(self.path, "rb") as f:
                f.seek(max(0, os.fstat(f.fileno()).st_size - 16384))
                data = f.read()
        except OSError:
            return []
        lines = data.decode("utf-8", errors="replace").splitlines()
        return [line.rstrip() for line in lines[-self.tail_lines :]]

    def attach(self, proc):
        proc.output_log = self
        threading.Thread(
            target=self._run, args=(proc,), name="output-log", daemon=True
        ).start()

    def _open(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            return open(self.path, "ab")
        except OSError:
            return None

    def _rotate(self):
        for i in range(self.backup_count - 1, 0, -1):
            src = f"{self.path}.{i}"
            if os.path.exists(src):
                os.replace(src, f"{self.path}.{i + 1}")
        os.replace(self.path, self.path + ".1")

    def _write(self, data):
        """appends data to the log file, which is rotated if it gets too big"""
        f = self._open()
        try:
            for line in data.splitlines(keepends=True):
                if f is None:
                    return
                f.write(line)
                if f.tell() > self.max_bytes:
                    f.close()
                    f = None
                    self._rotate()
                    f = self._open()
        except OSError:
            # e.g. disk full, keep reading so the process doesn't block
            pass
        finally:
            self._close(f)

    @staticmethod
    def _close(f):
        try:
            if f is not None:
                f.close()
        except OSError:
            # the rest of the lines didn't fit on the disk
            pass

    @staticmethod
    def _due(data, size, started, due):
        """when the collected output has to be written, data is the new part"""
        now = time.monotonic()
        if now - started < LOG_START or size >= LOG_BUFFER or _PROBLEM.search(data):
            return now
        return now + LOG_DELAY if due is None else due

    def _copy(self, proc):
        fd = proc.stdout.fileno()
        # select.select only works with file numbers below 1024
        poll = select.poll()
        poll.register(fd, select.POLLIN)
        started = time.monotonic()
        buffer = bytearray()
        # when the buffer has to be written
        due = None
        try:
            while True:
                wait = None if due is None else max(0, due - time.monotonic()) * 1000
                if poll.poll(wait):
                    data = os.read(fd, 65536)
                    if not data:
                        break
                    buffer += data
                    due = self._due(data, len(buffer), started, due)
                if due is not None and time.monotonic() >= due:
                    self._write(bytes(buffer))
                    buffer.clear()
                    due = None
        finally:
            if buffer:
                self._write(bytes(buffer))
            proc.stdout.close()

    def _run(self, proc):
        if self.capture:
            self._copy(proc)
        returncode = proc.wait()
        if returncode == 0 or self.stopping or self.logger is None:
            return
        tail = self.tail()
        same = _LAST_CRASH.get(self.path) == _without_numbers(tail)
        _LAST_CRASH[self.path] = _without_numbers(tail)
        if same:
            self.logger.warning(
                f"Process exited again with code {returncode}, same output as "
                f"before, see {self.path}"
            )
            return
        self.logger.error(
            f"Process exited with code {returncode}, last lines of "
            f"{self.path}:\n" + "\n".join(tail)
        )


def _pid_file(args):
    """file which remembers the process of these arguments over restarts"""
    if isinstance(args, (str, bytes, os.PathLike)):
        args = [args]
    key = "\0".join(os.fsdecode(a) for a in args)
    name = hashlib.sha256(key.encode("utf-8", "surrogateescape")).hexdigest()[:16]
    return os.path.join(os.getcwd(), ".fhempy", "run", name + ".pid")


def _start_time(pid):
    """start time of the process in clock ticks, None if it doesn't run"""
    try:
        with open(f"/proc/{pid}/stat", "rb") as f:
            stat = f.read()
    except OSError:
        return None
    # the name in brackets can contain spaces
    fields = stat[stat.rfind(b")") + 2 :].split()
    if fields[0] == b"Z":
        return None
    return fields[19].decode()


def _kill_leftover(path):
    """A program which still runs from the last fhempy process: fhempy was
    killed (e.g. out of memory), the kernel sent SIGTERM to the program
    (PR_SET_PDEATHSIG), but it hangs in its shutdown. It would keep its port
    and memory and run twice after the new start."""
    try:
        with open(path) as f:
            pid, started = f.read().split()
        pid = int(pid)
    except (OSError, ValueError):
        return
    if pid == os.getpid() or _start_time(pid) != started:
        # gone, or the number belongs to another process meanwhile
        return
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def _remember(path, pid):
    started = _start_time(pid)
    if started is None:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(f"{pid} {started}")
    except OSError:
        pass


def start(args, output_log=None, low_priority=False, module=None, **kwargs):
    """subprocess.Popen which stops the process together with fhempy.

    With output_log (OutputLog) a crash is reported in the fhempy log and with
    output_log.capture stdout and stderr go to its log file. With low_priority
    the process and its children (e.g. compilers) run with the lowest CPU and
    IO priority and with fewer compiler jobs if there is little memory.
    module: name of the fhempy module, its memory includes the program."""
    if low_priority:
        args = low_prio.command(args)
        kwargs["env"] = low_prio.environ(kwargs.get("env"))
    pid_file = _pid_file(args) if sys.platform == "linux" else None
    if pid_file is not None:
        _kill_leftover(pid_file)
    if sys.platform == "linux":
        # loaded before the fork: the child must not load libraries
        _libc()
        kwargs.setdefault("preexec_fn", _terminate_with_parent(os.getpid()))
    if os.name == "posix":
        kwargs.setdefault("start_new_session", True)
    if output_log is not None and output_log.capture:
        kwargs["stdout"] = subprocess.PIPE
        kwargs["stderr"] = subprocess.STDOUT
    proc = subprocess.Popen(args, **kwargs)
    # a program which ended may have had the same pid
    modules.pop(proc.pid, None)
    if module is not None:
        modules[proc.pid] = module
    if pid_file is not None:
        _remember(pid_file, proc.pid)
    if output_log is not None:
        output_log.attach(proc)
    return proc


async def start_async(args, output_log=None, low_priority=False, **kwargs):
    """start() in a thread: the fork of the big fhempy process takes more than
    a second on a slow Raspberry Pi and must not block the event loop."""
    return await asyncio.get_running_loop().run_in_executor(
        None,
        functools.partial(
            start, args, output_log=output_log, low_priority=low_priority, **kwargs
        ),
    )


def _signal_process_group(proc, sig):
    try:
        if os.name == "posix":
            # also stop all processes started by the child
            os.killpg(proc.pid, sig)
        else:
            proc.send_signal(sig)
    except ProcessLookupError:
        pass


async def stop(proc, sig=signal.SIGTERM, timeout=10):
    """Stop the process started with start(), returns True if it stopped"""
    if proc.poll() is not None:
        return True
    # don't report the exit as crash
    output_log = getattr(proc, "output_log", None)
    if output_log is not None:
        output_log.stopping = True

    _signal_process_group(proc, sig)
    if await _wait(proc, timeout):
        return True

    _signal_process_group(proc, signal.SIGKILL if os.name == "posix" else sig)
    return await _wait(proc, 5)


async def _wait(proc, timeout):
    for _ in range(int(timeout * 10)):
        if proc.poll() is not None:
            return True
        await asyncio.sleep(0.1)
    return proc.poll() is not None
