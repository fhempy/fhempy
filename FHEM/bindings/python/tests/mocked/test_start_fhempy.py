import importlib.util
import os
import sys
import time
from pathlib import Path

import pytest

START = Path(__file__).parents[2] / "bin" / "start_fhempy.py"


@pytest.fixture
def start(monkeypatch):
    spec = importlib.util.spec_from_file_location("start_fhempy_under_test", START)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.time, "sleep", lambda s: None)
    return module


@pytest.fixture(autouse=True)
def prefix(tmp_path, monkeypatch):
    # the fake distributions are installed in this Python environment
    monkeypatch.setattr(sys, "prefix", str(tmp_path))


def make_dist(tmp_path, files):
    """Install a fake distribution with a RECORD into tmp_path."""
    import importlib.metadata

    site = tmp_path / "site-packages"
    pkg = site / "fakepkg"
    pkg.mkdir(parents=True)
    info = site / "fakepkg-1.2.3.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: fakepkg\nVersion: 1.2.3\n"
    )
    record = []
    for name, content in files.items():
        path = pkg / name
        path.write_bytes(content)
        record.append(f"fakepkg/{name},sha256={hash_of(content)},{len(content)}")
    record.append("fakepkg-1.2.3.dist-info/RECORD,,")
    (info / "RECORD").write_text("\n".join(record) + "\n")
    return importlib.metadata.PathDistribution(info), pkg


def hash_of(content):
    import base64
    import hashlib

    digest = hashlib.sha256(content).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def test_intact_distribution_has_no_damaged_files(start, tmp_path):
    dist, _ = make_dist(tmp_path, {"a.py": b"x = 1\n", "b.py": b"y = 2\n"})
    assert start.damaged_files(dist) == []


def test_empty_truncated_and_missing_files_are_damaged(start, tmp_path):
    dist, pkg = make_dist(
        tmp_path,
        {
            "empty.py": b"version = 1\n",
            "cut.py": b"abcdef\n",
            "gone.py": b"z\n",
            "ok.py": b"o\n",
        },
    )
    (pkg / "empty.py").write_bytes(b"")
    (pkg / "cut.py").write_bytes(b"abc")
    (pkg / "gone.py").unlink()
    damaged = sorted(Path(p).name for p in start.damaged_files(dist))
    assert damaged == ["cut.py", "empty.py", "gone.py"]


def test_same_size_but_other_content_is_damaged(start, tmp_path):
    dist, pkg = make_dist(tmp_path, {"a.py": b"x = 1\n"})
    (pkg / "a.py").write_bytes(b"\0" * 6)
    assert [Path(p).name for p in start.damaged_files(dist)] == ["a.py"]


def test_uv_reinstall_command(start, monkeypatch):
    monkeypatch.setenv("FHEMPY_UV", "/uv")
    monkeypatch.setattr(start, "is_virtual_env", lambda: True)
    cmd = start.install_command(
        ["fhempy==2.30.3", "aiohttp==3.12.0"], False, True, True, ["fhempy", "aiohttp"]
    )
    assert cmd[:4] == ["/uv", "pip", "install", "--python"]
    assert "fhempy==2.30.3" in cmd and "aiohttp==3.12.0" in cmd
    assert cmd.count("--reinstall-package") == 2
    assert "--upgrade-package" not in cmd
    assert "--no-cache" in cmd


def test_pip_reinstall_command(start):
    cmd = start.install_command(["fhempy==2.30.3"], False, True, False, ["fhempy"])
    assert cmd[:4] == [sys.executable, "-m", "pip", "install"]
    assert "--force-reinstall" in cmd and "--no-deps" in cmd
    assert "--upgrade" not in cmd


def test_install_command_unchanged_for_normal_install(start, monkeypatch):
    monkeypatch.setenv("FHEMPY_UV", "/uv")
    monkeypatch.setattr(start, "is_virtual_env", lambda: True)
    cmd = start.install_command("fhempy>=0.1.462", True, False, True)
    assert cmd == [
        "/uv",
        "pip",
        "install",
        "--python",
        sys.executable,
        "--quiet",
        "fhempy>=0.1.462",
        "--upgrade-package",
        "fhempy",
    ]


def test_repair_reinstalls_damaged_packages(start, monkeypatch):
    monkeypatch.setattr(
        start,
        "damaged_distributions",
        lambda: {"fhempy==2.30.3": ["/x/fhem_pythonbinding.py"]},
    )
    installs = []
    monkeypatch.setattr(
        start, "install_package", lambda pkgs, **kw: installs.append((pkgs, kw)) or True
    )
    assert start.repair_damaged_packages(start.logging.getLogger("t")) is True
    assert installs == [
        (
            ["fhempy==2.30.3"],
            {"upgrade": False, "reinstall": ["fhempy"], "no_cache_dir": True},
        )
    ]


def test_files_outside_the_environment_are_ignored(start, monkeypatch, tmp_path):
    dist, pkg = make_dist(tmp_path, {"a.py": b"x = 1\n"})
    (pkg / "a.py").write_bytes(b"")
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "other"))
    assert start.damaged_files(dist) == []


def test_forget_modules_reloads_from_disk(start, tmp_path, monkeypatch):
    (tmp_path / "repaired_mod.py").write_text("")
    monkeypatch.syspath_prepend(str(tmp_path))
    known = set(sys.modules)
    import repaired_mod

    assert not hasattr(repaired_mod, "version")
    (tmp_path / "repaired_mod.py").write_text("version = 1\n")
    start.forget_modules(known)
    import repaired_mod

    assert repaired_mod.version == 1
    del sys.modules["repaired_mod"]


def test_nothing_damaged_no_reinstall(start, monkeypatch):
    monkeypatch.setattr(start, "damaged_distributions", lambda: {})
    monkeypatch.setattr(
        start, "install_package", lambda *a, **k: pytest.fail("no install")
    )
    assert start.repair_damaged_packages(start.logging.getLogger("t")) is False


def test_broken_module_is_repaired_and_started(start, monkeypatch):
    """An empty fhem_pythonbinding.py (no 'version' attribute) gets repaired."""

    def broken():
        raise AttributeError(
            "module 'fhempy.lib.fhem_pythonbinding' has no attribute 'version'"
        )

    monkeypatch.setattr(start, "load_fhempy", broken)
    monkeypatch.setattr(start, "repair_damaged_packages", lambda log, **kw: True)
    forgotten = []
    monkeypatch.setattr(start, "forget_modules", forgotten.append)
    fpb = object()
    monkeypatch.setattr(start, "load_or_exit", lambda log: fpb)
    started = []
    monkeypatch.setattr(
        start, "start", lambda mod, installed: started.append((mod, installed))
    )
    monkeypatch.setattr(
        start, "install_package", lambda *a, **k: pytest.fail("no install")
    )
    start.main()
    assert len(forgotten) == 1
    assert started == [(fpb, True)]


def test_broken_module_without_damage_exits(start, monkeypatch):
    def broken():
        raise AttributeError("something else")

    monkeypatch.setattr(start, "load_fhempy", broken)
    monkeypatch.setattr(start, "repair_damaged_packages", lambda log, **kw: False)
    monkeypatch.setattr(
        start, "install_package", lambda *a, **k: pytest.fail("no install")
    )
    with pytest.raises(SystemExit) as exc:
        start.main()
    assert exc.value.code == 1


def test_too_old_installs_without_damage_check(start, monkeypatch):
    def old():
        raise start.FhempyTooOld("too old")

    monkeypatch.setattr(start, "load_fhempy", old)
    monkeypatch.setattr(
        start, "repair_damaged_packages", lambda *a, **k: pytest.fail("no check")
    )
    monkeypatch.setattr(start, "install_package", lambda *a, **k: False)
    with pytest.raises(SystemExit):
        start.main()


def test_damaged_distributions_of_this_python_are_found(start, monkeypatch, tmp_path):
    dist, pkg = make_dist(tmp_path, {"a.py": b"x = 1\n"})
    (pkg / "a.py").write_bytes(b"")
    monkeypatch.setattr(start.importlib.metadata, "distributions", lambda: [dist])
    monkeypatch.setattr(start, "is_virtual_env", lambda: False)
    damaged = start.damaged_distributions()
    assert list(damaged) == ["fakepkg==1.2.3"]


@pytest.fixture
def real_time(start, monkeypatch):
    # the guard measures seconds
    clock = [0.0]
    monkeypatch.setattr(start.time, "monotonic", lambda: clock[0])
    return clock


def set_memory(start, monkeypatch, total, available):
    monkeypatch.setattr(
        start, "memory", lambda: (total * start.MB, available * start.MB)
    )


def test_guard_stops_without_memory(start, monkeypatch, real_time):
    set_memory(start, monkeypatch, 920, 40)
    monkeypatch.setattr(start, "swapped_in", lambda: 0)
    guard = start.MemoryGuard()
    results = []
    for _ in range(3):
        real_time[0] += 1
        results.append(guard.exhausted())
    assert results == [False, False, True]


def test_guard_ignores_a_short_peak(start, monkeypatch, real_time):
    monkeypatch.setattr(start, "swapped_in", lambda: 0)
    guard = start.MemoryGuard()
    for available in (40, 40, 100, 40, 40):
        set_memory(start, monkeypatch, 920, available)
        real_time[0] += 1
        assert guard.exhausted() is False


@pytest.mark.parametrize("available,stopped", [(100, True), (400, False)])
def test_guard_stops_permanent_swapping(
    start, monkeypatch, real_time, available, stopped
):
    set_memory(start, monkeypatch, 920, available)
    monkeypatch.setattr(start, "swapped_in", lambda: int(real_time[0] * 1000))
    guard = start.MemoryGuard()
    for _ in range(19):
        real_time[0] += 1
        assert guard.exhausted() is False
    real_time[0] += 1
    assert guard.exhausted() is stopped


def test_guard_without_proc(start, monkeypatch, real_time):
    monkeypatch.setattr(start, "memory", lambda: None)
    guard = start.MemoryGuard()
    real_time[0] += 100
    assert guard.exhausted() is False


def test_gentle_environ_with_little_memory(start, monkeypatch):
    set_memory(start, monkeypatch, 920, 500)
    monkeypatch.setattr(start.os, "cpu_count", lambda: 4)
    env = start.gentle_environ({"CARGO_BUILD_JOBS": "3"})
    assert env["CARGO_BUILD_JOBS"] == "3"
    assert env["UV_CONCURRENT_BUILDS"] == "1"
    assert env["MAKEFLAGS"] == "-j1"
    set_memory(start, monkeypatch, 8192, 4000)
    assert start.gentle_environ({}) == {}


linux = pytest.mark.skipif(sys.platform != "linux", reason="Linux only")


@linux
def test_run_gently_priorities_and_error_output(start):
    code = (
        "import os, sys; "
        "sys.stderr.write(f\"{os.nice(0)} {open('/proc/self/oom_score_adj').read()}\");"
        "sys.exit(3)"
    )
    returncode, stderr = start.run_gently([sys.executable, "-c", code], {})
    assert returncode == 3
    assert stderr.split() == [b"19", b"1000"]


@linux
def test_run_gently_stops_the_installer_with_its_children(start, monkeypatch, tmp_path):
    pid_file = tmp_path / "pid"
    monkeypatch.setattr(start.MemoryGuard, "exhausted", lambda self: pid_file.exists())
    with pytest.raises(start.OutOfMemory):
        start.run_gently(
            ["sh", "-c", f"sleep 60 & echo $! > {pid_file}; wait"], dict(os.environ)
        )
    # killed, a zombie until init collects it. It runs with the lowest priority
    # and needs a moment to die on a busy computer.
    stat = Path(f"/proc/{int(pid_file.read_text())}/stat")
    deadline = time.monotonic() + 10
    while True:
        try:
            state = stat.read_text().rsplit(")", 1)[1].split()[0]
        except (FileNotFoundError, ProcessLookupError):
            return
        if state in "ZX":
            return
        assert time.monotonic() < deadline, f"still running, state {state}"
        time.sleep(0.05)


@linux
def test_run_gently_killed_by_the_kernel(start):
    with pytest.raises(start.OutOfMemory):
        start.run_gently(["sh", "-c", "kill -9 $$"], dict(os.environ))


def test_out_of_memory_does_not_try_pip(start, monkeypatch, capsys):
    calls = []

    def run_gently(args, env):
        calls.append(args)
        raise start.OutOfMemory()

    def missing():
        raise ModuleNotFoundError("No module named 'fhempy'", name="fhempy")

    monkeypatch.setenv("FHEMPY_UV", "/uv")
    monkeypatch.setattr(start, "is_virtual_env", lambda: True)
    monkeypatch.setattr(start, "run_gently", run_gently)
    monkeypatch.setattr(start, "load_fhempy", missing)
    set_memory(start, monkeypatch, 920, 150)
    with pytest.raises(SystemExit):
        start.main()
    assert len(calls) == 1
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("fhempy-install: 3/4 installing fhempy (only 150 MB")
    assert out[-1].startswith("fhempy-install: failed: stopped, not enough memory")
