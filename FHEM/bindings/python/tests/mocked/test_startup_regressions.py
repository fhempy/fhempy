"""Regression tests for problems seen when fhempy starts on a slow machine.

On a busy Raspberry Pi every file access, name lookup or regular expression
can take seconds. Whatever of that runs in the event loop freezes fhempy and
FHEM (FHEM waits synchronously for answers), which then closed the
connection and started a reconnect loop.

The tests here simulate a slow machine: the blocking primitive used by a
startup step is replaced by a version that sleeps longer than the event loop
guard of conftest.py allows. If the step calls it in the event loop, the
guard fails the test. Each test also checks that the slow primitive was
really used, so a test can't pass by no longer covering its step.

test_no_blocking_calls_in_coroutines checks all of fhempy statically for
calls which are known to block and must not be made directly in an async
function.
"""

import ast
import asyncio
import logging
import pathlib
import time

import pytest

from . import conftest

logger = logging.getLogger(__name__)

LIB = pathlib.Path(__file__).resolve().parents[2] / "fhempy" / "lib"
# longer than the guard allows, the test fails if this runs in the loop
SLOW = conftest.BLOCK_THRESHOLD + 0.2

# calls which block for a long time on a slow or busy machine
BLOCKING_CALLS = {
    "time.sleep",
    "os.system",
    "subprocess.run",
    "subprocess.call",
    "subprocess.check_call",
    "subprocess.check_output",
    "socket.gethostbyname",
    "socket.gethostbyname_ex",
    "socket.getaddrinfo",
    "socket.gethostbyaddr",
    "urllib.request.urlopen",
    "requests.get",
    "requests.post",
    "requests.put",
    "requests.request",
    "importlib.import_module",
    "importlib.metadata.version",
    "importlib.metadata.distribution",
    "importlib.metadata.distributions",
    "importlib.metadata.requires",
    "importlib.metadata.metadata",
    "ctypes.CDLL",
    "ctypes.util.find_library",
    "gc.collect",
}
# vendored code, not run in the event loop
SKIP_DIRS = {"ble_parser"}


def _dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted(node.value)
        return f"{base}.{node.attr}" if base else None
    return None


class _BlockingCallFinder(ast.NodeVisitor):
    """Finds blocking calls made directly in a coroutine. Calls in nested
    plain functions and lambdas are fine, they are run in an executor."""

    def __init__(self, path):
        self.path = path
        self.in_coroutine = False
        self.found = []

    def _visit_scope(self, node, in_coroutine):
        outer, self.in_coroutine = self.in_coroutine, in_coroutine
        self.generic_visit(node)
        self.in_coroutine = outer

    def visit_AsyncFunctionDef(self, node):
        self._visit_scope(node, True)

    def visit_FunctionDef(self, node):
        self._visit_scope(node, False)

    def visit_Lambda(self, node):
        self._visit_scope(node, False)

    def visit_Call(self, node):
        name = _dotted(node.func)
        if self.in_coroutine and name in BLOCKING_CALLS:
            self.found.append(f"{self.path}:{node.lineno} {name}()")
        self.generic_visit(node)


def _blocking_calls(root):
    found = []
    for path in sorted(root.rglob("*.py")):
        if SKIP_DIRS & set(path.parts):
            continue
        finder = _BlockingCallFinder(path.relative_to(root))
        finder.visit(ast.parse(path.read_text(encoding="utf-8")))
        found.extend(finder.found)
    return found


def test_no_blocking_calls_in_coroutines():
    found = _blocking_calls(LIB)
    assert found == [], (
        "blocking calls in async functions freeze fhempy and FHEM, run them "
        "with utils.run_blocking/asyncio.to_thread (imports: "
        "utils.import_module):\n" + "\n".join(found)
    )


def test_blocking_call_finder_finds_direct_calls_only(tmp_path):
    (tmp_path / "mod.py").write_text(
        "import asyncio, socket, time\n"
        "async def bad():\n"
        "    time.sleep(1)\n"
        "    socket.gethostbyname('x')\n"
        "async def good():\n"
        "    await asyncio.to_thread(time.sleep, 1)\n"
        "    await asyncio.to_thread(lambda: time.sleep(1))\n"
        "    def helper():\n"
        "        time.sleep(1)\n"
        "def sync():\n"
        "    time.sleep(1)\n"
    )
    assert _blocking_calls(tmp_path) == [
        "mod.py:3 time.sleep()",
        "mod.py:4 socket.gethostbyname()",
    ]


class Slow:
    """Stands in for a blocking primitive on a slow machine."""

    def __init__(self, result=None, delay=SLOW):
        self.result = result
        self.delay = delay
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        time.sleep(self.delay)
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


@pytest.mark.asyncio
async def test_dependency_check_on_slow_disk(monkeypatch):
    """2.27.4: importlib.metadata took more than a second in the loop for
    every module requirement at startup."""
    from fhempy.lib import pkg_installer

    slow = Slow(result=True)
    monkeypatch.setattr(pkg_installer, "is_installed", slow)
    await pkg_installer.check_and_install_dependencies("blue_connect")
    assert slow.calls >= 1


@pytest.mark.asyncio
async def test_core_requirements_on_slow_disk(monkeypatch):
    """2.27.4: the requirements of fhempy itself were read in the loop when
    the first worker group was assigned."""
    from fhempy.lib.core import worker_groups

    class Dist:
        requires = ["aiohttp>=3"]

    slow = Slow(result=Dist())
    monkeypatch.setattr(worker_groups, "distribution", slow)
    worker_groups.core_requirements.cache_clear()
    try:
        await worker_groups.load_core_requirements()
        assert slow.calls == 1
        assert worker_groups.core_requirements() == ("aiohttp>=3",)
    finally:
        worker_groups.core_requirements.cache_clear()


@pytest.mark.asyncio
async def test_worker_memory_trim_on_slow_disk(monkeypatch):
    """2.27.6: every worker loaded the C library (ldconfig) in the loop at
    the same time."""
    from fhempy.lib.core import memory

    slow = Slow(result=None)
    started = asyncio.Event()

    def get_malloc_trim():
        result = slow()
        started.set()
        return result

    monkeypatch.setattr(memory, "_get_malloc_trim", get_malloc_trim)
    monkeypatch.setattr(memory, "first_delay", lambda worker=None: 0)
    monkeypatch.setattr(memory, "_freeze", lambda check_all=False, first=False: None)
    task = asyncio.create_task(memory.trim_periodically("someworker"))
    try:
        await asyncio.wait_for(started.wait(), 5)
        await asyncio.sleep(0)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert slow.calls == 1


def test_workers_dont_collect_garbage_at_the_same_time():
    """2.27.6: core and all workers froze objects at the same moment, the
    collections took more than a minute together."""
    from fhempy.lib.core import memory

    workers = [f"worker{i}" for i in range(12)]
    delays = {memory.first_delay(w) for w in workers}
    assert memory.first_delay() not in delays
    assert min(delays) > memory.first_delay()
    assert len(delays) >= 4


@pytest.mark.asyncio
async def test_doctor_log_tail_on_slow_cpu(monkeypatch):
    """2.27.6: doctor grouped the whole log tail with regular expressions in
    the loop."""
    from fhempy.lib.doctor import checks
    from fhempy.lib.doctor.doctor import doctor

    # parse_log is the first step of every way doctor groups log lines, the
    # test keeps covering it when the grouping function changes
    real = checks.parse_log
    calls = []

    def slow_parse_log(lines):
        calls.append(lines)
        time.sleep(SLOW)
        return real(lines)

    monkeypatch.setattr(checks, "parse_log", slow_parse_log)
    module = doctor(logger)
    await module.add_log(["2026.12.05 10:00:01 1: Cannot load module X\n"])
    assert len(calls) == 1
    assert list(module.log_groups) == ["Cannot load module X"]


def test_doctor_huge_log_line_is_fast():
    """a dump in the log must not make the regular expressions slow"""
    from fhempy.lib.doctor import checks

    line = "2026.12.05 10:00:01 1: Dump " + "{a => 1, b => [2, 3]} " * 50000
    start = time.monotonic()
    groups, _ = checks.group_log_lines([line + "\n"], {})
    assert time.monotonic() - start < 0.2
    assert len(groups) == 1


@pytest.mark.asyncio
async def test_zeroconf_register_on_slow_dns(monkeypatch, mocker):
    """name resolution waits for the DNS timeout when the network isn't up
    yet at startup"""
    from fhempy.lib.core import zeroconf as zc

    slow = Slow(result="192.168.0.2")
    monkeypatch.setattr(zc.socket, "gethostbyname", slow)
    instance = zc.zeroconf.__new__(zc.zeroconf)
    instance.logger = logger
    instance.async_zeroconf = mocker.Mock()
    instance.async_zeroconf.async_register_service = mocker.AsyncMock()
    info = await instance.register_service("_fhempy", "test", 15733, {})
    assert slow.calls == 1
    assert info.parsed_addresses() == ["192.168.0.2"]


def test_tuya_broken_spec_attribute_does_not_break_define():
    """2.27.6: an invalid tuya_spec_* attribute made Define fail at every
    start"""
    from fhempy.lib.tuya.tuya import tuya

    module = tuya.__new__(tuya)
    module.logger = logger
    for value in ("", "not a list", "[{'code': ", "{'a': 1}", "[" * 2000):
        assert module._parse_spec("tuya_spec_functions", value) == []


def test_bindingsio_waits_long_enough_for_a_busy_fhempy():
    """2.27.6: FHEM closed the connection after 5 seconds without an answer,
    a busy fhempy at startup needs longer (reconnect loop). The behaviour is
    tested in t/FHEM/10_BindingsIo/05_alive_check.t, this guards the values."""
    import re

    pm = (LIB.parents[3] / "10_BindingsIo.pm").read_text(encoding="utf-8")

    def value(name):
        match = re.search(rf"\${name}\s*=\s*(\d+)\s*;", pm)
        assert match, name
        return int(match.group(1))

    assert value("alive_check_timeout") >= 30
    assert value("alive_check_startup_timeout") >= 90
    assert value("alive_check_startup_phase") >= 300


@pytest.mark.asyncio
async def test_fhem_modules_unchanged_files_are_not_sent(monkeypatch):
    """2.27.4: all FHEM files (more than 1 MB) were sent to FHEM in one
    command at every start, FHEM was frozen meanwhile."""
    from fhempy.lib import fhem_modules

    files = {"FHEM/10_BindingsIo.pm": b"new", "www/fhempy/a.js": b"same"}
    import hashlib

    hashes = {
        "FHEM/10_BindingsIo.pm": hashlib.sha256(b"old").hexdigest(),
        "www/fhempy/a.js": hashlib.sha256(b"same").hexdigest(),
    }
    assert set(fhem_modules.changed_files(files, hashes)) == {"FHEM/10_BindingsIo.pm"}


RUN_BLOCKING = {"run_blocking", "run_blocking_task", "run_blocking_thread"}


def _run_blocking_without_partial(root):
    """utils.run_blocking* raise unless they get a functools.partial. A
    method or function passed directly only fails when the code runs, e.g.
    in Undefine during an update restart. Names are fine (the partial is
    built elsewhere), attributes and lambdas are not."""
    found = []
    for path in sorted(root.rglob("*.py")):
        if SKIP_DIRS & set(path.parts):
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            name = _dotted(node.func) or ""
            if name.rsplit(".", 1)[-1] not in RUN_BLOCKING:
                continue
            arg = node.args[0]
            if isinstance(arg, ast.Name):
                continue
            if isinstance(arg, ast.Call) and (
                (_dotted(arg.func) or "").rsplit(".", 1)[-1] == "partial"
            ):
                continue
            found.append(f"{path.relative_to(root)}:{node.lineno} {name}()")
    return found


def test_run_blocking_always_gets_a_partial():
    found = _run_blocking_without_partial(LIB)
    assert found == [], (
        "utils.run_blocking needs functools.partial(...):\n" + "\n".join(found)
    )


def test_run_blocking_partial_finder(tmp_path):
    (tmp_path / "mod.py").write_text(
        "import functools\n"
        "from fhempy.lib import utils\n"
        "async def f(self, function):\n"
        "    await utils.run_blocking(self.server.remove_files)\n"
        "    await utils.run_blocking(lambda: 1)\n"
        "    await utils.run_blocking(functools.partial(self.server.stop))\n"
        "    await utils.run_blocking(function)\n"
        "    utils.run_blocking_task(functools.partial(print))\n",
        encoding="utf-8",
    )
    assert _run_blocking_without_partial(tmp_path) == [
        "mod.py:4 utils.run_blocking()",
        "mod.py:5 utils.run_blocking()",
    ]
