import importlib.util
import os
import sys
from pathlib import Path

import pytest

START = Path(__file__).parents[2] / "bin" / "start_fhempy.py"


@pytest.fixture
def start(monkeypatch):
    spec = importlib.util.spec_from_file_location("start_fhempy_under_test", START)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.delenv(module.REPAIRED_ENV, raising=False)
    monkeypatch.setattr(module.time, "sleep", lambda s: None)
    return module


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


def test_repair_reinstalls_damaged_packages_and_restarts(start, monkeypatch):
    monkeypatch.setattr(
        start,
        "damaged_distributions",
        lambda: {"fhempy==2.30.3": ["/x/fhem_pythonbinding.py"]},
    )
    installs = []
    monkeypatch.setattr(
        start, "install_package", lambda pkgs, **kw: installs.append((pkgs, kw)) or True
    )
    execs = []
    monkeypatch.setattr(start.os, "execv", lambda exe, args: execs.append(args))
    assert start.repair_damaged_packages(start.logging.getLogger("t")) is True
    assert installs == [
        (
            ["fhempy==2.30.3"],
            {"upgrade": False, "reinstall": ["fhempy"], "no_cache_dir": True},
        )
    ]
    assert execs and execs[0][0] == sys.executable
    assert os.environ[start.REPAIRED_ENV] == "1"


def test_repair_only_once(start, monkeypatch):
    monkeypatch.setenv(start.REPAIRED_ENV, "1")
    monkeypatch.setattr(
        start, "damaged_distributions", lambda: pytest.fail("must not check again")
    )
    assert start.repair_damaged_packages(start.logging.getLogger("t")) is False


def test_nothing_damaged_no_reinstall(start, monkeypatch):
    monkeypatch.setattr(start, "damaged_distributions", lambda: {})
    monkeypatch.setattr(
        start, "install_package", lambda *a, **k: pytest.fail("no install")
    )
    assert start.repair_damaged_packages(start.logging.getLogger("t")) is False


def test_broken_module_triggers_repair(start, monkeypatch):
    """An empty fhem_pythonbinding.py (no 'version' attribute) gets repaired."""

    def broken():
        raise AttributeError(
            "module 'fhempy.lib.fhem_pythonbinding' has no attribute 'version'"
        )

    monkeypatch.setattr(start, "load_fhempy", broken)
    repairs = []

    def repair(log, **kwargs):
        repairs.append(kwargs)
        raise SystemExit(0)  # execv replaces the process

    monkeypatch.setattr(start, "repair_damaged_packages", repair)
    with pytest.raises(SystemExit):
        start.main()
    assert len(repairs) == 1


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
