import asyncio
import os
import sys

import pytest

from fhempy.lib import pkg_installer
from fhempy.lib.core import low_priority


def fake_popen(monkeypatch, popen):
    """uv and pip don't run, popen says how they end"""

    def run(args, env):
        process = popen(low_priority.command(args), env=env)
        stdout, stderr = process.communicate()
        return process.returncode, stdout, stderr

    monkeypatch.setattr(low_priority, "run", run)


def fake_uv(tmp_path):
    uv = tmp_path / "uv"
    uv.write_text("#!/bin/sh\nexit 0\n")
    uv.chmod(0o755)
    return str(uv)


def no_pip_config(monkeypatch):
    for var in (
        "PIP_INDEX_URL",
        "PIP_EXTRA_INDEX_URL",
        "PIP_CONFIG_FILE",
        "UV_INDEX_URL",
        "UV_DEFAULT_INDEX",
        "UV_INDEX",
        "UV_EXTRA_INDEX_URL",
        "FHEMPY_NO_UV",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(pkg_installer, "pip_config_indexes", lambda: (None, []))
    monkeypatch.setattr(
        pkg_installer, "system_python_version", lambda: tuple(sys.version_info[:2])
    )


def test_uses_uv_in_venv(tmp_path, monkeypatch):
    no_pip_config(monkeypatch)
    uv = fake_uv(tmp_path)
    monkeypatch.setenv("FHEMPY_UV", uv)
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)

    args = pkg_installer.install_args("fhempy>=0.1.462", True, None, None, False)

    assert args[:6] == [uv, "pip", "install", "--python", sys.executable, "--quiet"]
    assert "fhempy>=0.1.462" in args
    # only the requested package gets upgraded, like pip --upgrade
    assert args[args.index("--upgrade-package") + 1] == "fhempy"
    assert "--upgrade" not in args
    # like pip, uv writes the .pyc files during the installation
    assert "--compile-bytecode" in args


def test_uses_pip_without_uv(tmp_path, monkeypatch):
    no_pip_config(monkeypatch)
    monkeypatch.setenv("FHEMPY_UV", fake_uv(tmp_path))
    monkeypatch.setenv("FHEMPY_NO_UV", "1")
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)

    args = pkg_installer.install_args("aiohttp==3.14.3", True, None, None, True)

    assert args[:4] == [sys.executable, "-m", "pip", "install"]
    assert "--upgrade" in args
    assert "--no-cache-dir" in args


def test_uses_pip_outside_venv(tmp_path, monkeypatch):
    no_pip_config(monkeypatch)
    monkeypatch.setenv("FHEMPY_UV", fake_uv(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: False)

    assert pkg_installer.find_uv() is None


def test_pip_conf_indexes(tmp_path, monkeypatch):
    for var in ("PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL"):
        monkeypatch.delenv(var, raising=False)
    pip_conf = tmp_path / "pip.conf"
    pip_conf.write_text("[global]\nextra-index-url=https://www.piwheels.org/simple\n")
    monkeypatch.setenv("PIP_CONFIG_FILE", str(pip_conf))

    _, extra_urls = pkg_installer.pip_config_indexes()

    assert "https://www.piwheels.org/simple" in extra_urls


def test_uv_gets_extra_indexes(tmp_path, monkeypatch):
    no_pip_config(monkeypatch)
    monkeypatch.setattr(
        pkg_installer,
        "pip_config_indexes",
        lambda: (None, ["https://www.piwheels.org/simple"]),
    )
    monkeypatch.setattr(pkg_installer, "piwheels_compatible", lambda: True)
    monkeypatch.setenv("FHEMPY_UV", fake_uv(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)

    args = pkg_installer.install_args("pyit600==0.5.1", False, None, None, False)

    assert (
        args[args.index("--extra-index-url") + 1] == "https://www.piwheels.org/simple"
    )
    assert args[args.index("--index-strategy") + 1] == "unsafe-best-match"
    assert "--upgrade-package" not in args


def test_falls_back_to_pip_if_uv_fails(tmp_path, monkeypatch):
    no_pip_config(monkeypatch)
    failing_uv = tmp_path / "uv"
    failing_uv.write_text("#!/bin/sh\necho uv failed >&2\nexit 1\n")
    failing_uv.chmod(0o755)
    monkeypatch.setenv("FHEMPY_UV", str(failing_uv))
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)

    calls = []

    prefix = list(low_priority._prefix())

    class FakePopen:
        def __init__(self, args, **kwargs):
            assert args[: len(prefix)] == prefix
            args = args[len(prefix) :]
            calls.append(args)
            self.returncode = 1 if args[0] == str(failing_uv) else 0

        def communicate(self):
            return b"", b"uv failed"

    fake_popen(monkeypatch, FakePopen)
    monkeypatch.setattr(pkg_installer, "pip_available", lambda: True)

    assert pkg_installer.install_package("helloworld-pkg") is True
    assert calls[0][0] == str(failing_uv)
    assert calls[1][:4] == [sys.executable, "-m", "pip", "install"]


def test_no_pip_fallback_without_pip(tmp_path, monkeypatch, caplog):
    """venvs created by uv have no pip: the fallback only logged 'No module
    named pip' instead of the reason why uv failed"""
    no_pip_config(monkeypatch)
    failing_uv = tmp_path / "uv"
    failing_uv.write_text("#!/bin/sh\nexit 1\n")
    failing_uv.chmod(0o755)
    monkeypatch.setenv("FHEMPY_UV", str(failing_uv))
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)
    monkeypatch.setattr(pkg_installer, "pip_available", lambda: False)
    calls = []

    class FakePopen:
        def __init__(self, args, **kwargs):
            calls.append(args)
            self.returncode = 1

        def communicate(self):
            return b"", b"no matching distribution"

    fake_popen(monkeypatch, FakePopen)

    assert pkg_installer.install_package("helloworld-pkg") is False
    assert len(calls) == 1
    assert "no matching distribution" in caplog.text
    assert "trying pip" not in caplog.text


def test_failed_build_is_not_retried_and_names_apt_packages(
    tmp_path, monkeypatch, caplog
):
    """a build from source that failed fails again: three builds of
    dbus-python cost minutes of CPU on a Raspberry Pi at every start"""
    pkg_installer.invalidate_dependency_cache()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pkg_installer, "_FAILED_REQUIREMENTS", set())
    monkeypatch.setattr(pkg_installer, "_BUILD_FAILED", set())
    mod_dir = tmp_path / "test_mod"
    mod_dir.mkdir()
    (mod_dir / "manifest.json").write_text(
        '{"requirements": ["dbus-python==1.5.1", "other-pkg==1.0"]}'
    )
    monkeypatch.setattr(pkg_installer.utils, "get_fhempy_root", lambda: str(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_installed", lambda req: False)
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: False)
    calls = []

    class FakeFailingPopen:
        def __init__(self, args, *a, **kwargs):
            calls.append(args)
            self.returncode = 1

        def communicate(self):
            return b"", b"x Failed to build `other-pkg==1.0`"

    fake_popen(monkeypatch, FakeFailingPopen)

    asyncio.run(pkg_installer.check_and_install_dependencies("test_mod"))

    # one try each: dbus-python (known apt packages), other-pkg (build failed)
    assert len(calls) == 2
    assert "libdbus-1-dev" in caplog.text
    assert (
        pkg_installer.system_packages_hint(
            "git+https://github.com/pybluez/pybluez.git#pybluez==0.30"
        )
        == "libbluetooth-dev"
    )
    pkg_installer.invalidate_dependency_cache()


def test_failed_build_is_not_repeated_after_restart(tmp_path, monkeypatch, caplog):
    """fhempy restarts often on an overloaded Raspberry Pi: each restart
    built the same failing packages again for minutes"""
    pkg_installer.invalidate_dependency_cache()
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".fhempy").mkdir()
    mod_dir = tmp_path / "test_mod"
    mod_dir.mkdir()
    (mod_dir / "manifest.json").write_text(
        '{"requirements": ["dbus-python==1.5.1", "other-pkg==1.0"]}'
    )
    monkeypatch.setattr(pkg_installer.utils, "get_fhempy_root", lambda: str(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_installed", lambda req: False)
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: False)
    monkeypatch.setattr(pkg_installer, "apt_packages_installed", lambda pkgs: False)
    calls = []

    class FakeFailingPopen:
        def __init__(self, args, *a, **kwargs):
            calls.append(args)
            self.returncode = 1

        def communicate(self):
            return b"", b"x Failed to build `x`"

    fake_popen(monkeypatch, FakeFailingPopen)

    def start_fhempy():
        # a new process: nothing in memory
        monkeypatch.setattr(pkg_installer, "_FAILED_REQUIREMENTS", set())
        monkeypatch.setattr(pkg_installer, "_BUILD_FAILED", set())
        pkg_installer.invalidate_dependency_cache()
        asyncio.run(pkg_installer.check_and_install_dependencies("test_mod"))

    start_fhempy()
    assert len(calls) == 2
    start_fhempy()
    assert len(calls) == 2
    assert pkg_installer.failed_requirements("test_mod") == [
        "dbus-python==1.5.1",
        "other-pkg==1.0",
    ]
    assert "sudo apt install libdbus-1-dev" in caplog.text
    assert "after an update of fhempy" in caplog.text

    # the system packages were installed: built again
    monkeypatch.setattr(pkg_installer, "apt_packages_installed", lambda pkgs: True)
    start_fhempy()
    assert len(calls) == 3

    # another fhempy version: everything is built again
    monkeypatch.setattr(
        pkg_installer, "_build_key", lambda: {"fhempy": "99.0.0", "python": "3.13"}
    )
    start_fhempy()
    assert len(calls) == 5
    pkg_installer.invalidate_dependency_cache()


def test_successful_install_forgets_the_failed_build(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".fhempy").mkdir()
    pkg_installer.remember_build_result("other-pkg==1.0", failed=True)
    assert pkg_installer.build_failed_before("other-pkg==1.0")
    pkg_installer.remember_build_result("other-pkg==1.0", failed=False)
    assert pkg_installer.build_failed_before("other-pkg==1.0") is None


PIWHEELS = "https://www.piwheels.org/simple"


def test_piwheels_kept_for_system_python(monkeypatch):
    monkeypatch.setattr(pkg_installer, "pip_config_indexes", lambda: (None, [PIWHEELS]))
    monkeypatch.setattr(pkg_installer, "is_32bit_arm", lambda: True)
    monkeypatch.setattr(
        pkg_installer, "system_python_version", lambda: tuple(sys.version_info[:2])
    )

    assert pkg_installer.usable_indexes() == (None, [PIWHEELS], False)


def test_piwheels_skipped_on_64bit(monkeypatch):
    monkeypatch.setattr(pkg_installer, "pip_config_indexes", lambda: (None, [PIWHEELS]))
    monkeypatch.setattr(
        pkg_installer, "system_python_version", lambda: tuple(sys.version_info[:2])
    )
    monkeypatch.setattr(pkg_installer, "is_32bit_arm", lambda: False)

    assert pkg_installer.usable_indexes() == (None, [], True)


@pytest.mark.parametrize(
    "machine, maxsize, expected",
    [
        ("armv7l", 2**31 - 1, True),
        ("armv6l", 2**31 - 1, True),
        ("aarch64", 2**31 - 1, True),
        ("aarch64", 2**63 - 1, False),
        ("x86_64", 2**63 - 1, False),
    ],
)
def test_is_32bit_arm(monkeypatch, machine, maxsize, expected):
    monkeypatch.setattr(pkg_installer.platform, "machine", lambda: machine)
    monkeypatch.setattr(pkg_installer.sys, "maxsize", maxsize)
    assert pkg_installer.is_32bit_arm() is expected


def test_piwheels_skipped_for_other_python(monkeypatch):
    # e.g. Python 3.13 from uv on Raspberry Pi OS Bookworm (system Python 3.11)
    other = "https://example.org/simple"
    monkeypatch.setattr(
        pkg_installer, "pip_config_indexes", lambda: (None, [PIWHEELS, other])
    )
    monkeypatch.setattr(pkg_installer, "system_python_version", lambda: (3, 1))

    assert pkg_installer.usable_indexes() == (None, [other], True)

    env = {"PIP_EXTRA_INDEX_URL": PIWHEELS}
    assert pkg_installer.pip_index_args(env) == ["--extra-index-url", other]
    assert env["PIP_CONFIG_FILE"] == os.devnull
    assert "PIP_EXTRA_INDEX_URL" not in env


def test_uv_skips_piwheels_for_other_python(tmp_path, monkeypatch):
    no_pip_config(monkeypatch)
    monkeypatch.setattr(pkg_installer, "pip_config_indexes", lambda: (None, [PIWHEELS]))
    monkeypatch.setattr(pkg_installer, "system_python_version", lambda: (3, 1))
    monkeypatch.setenv("FHEMPY_UV", fake_uv(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)

    args = pkg_installer.install_args("pyit600==0.5.1", False, None, None, False)

    assert "--extra-index-url" not in args
    assert "--index-strategy" not in args


def test_dependency_caching_and_invalidation(tmp_path, monkeypatch):
    pkg_installer.invalidate_dependency_cache()
    assert len(pkg_installer._VERIFIED_PACKAGES) == 0
    assert len(pkg_installer._VERIFIED_MODULES) == 0
    assert len(pkg_installer._MANIFEST_CACHE) == 0

    # Test is_installed caching
    call_count = 0

    def mock_dist(pkg):
        nonlocal call_count
        if pkg == "uninstalled-pkg-xyz":
            raise pkg_installer.PackageNotFoundError(pkg)
        call_count += 1
        return None

    monkeypatch.setattr(pkg_installer, "distribution", mock_dist)

    assert pkg_installer.is_installed("fake-pkg") is True
    assert call_count == 1
    assert "fake-pkg" in pkg_installer._VERIFIED_PACKAGES

    # Second call should hit the cache and not call distribution() again
    assert pkg_installer.is_installed("fake-pkg") is True
    assert call_count == 1

    # Invalidation should clear it
    pkg_installer.invalidate_dependency_cache()
    assert "fake-pkg" not in pkg_installer._VERIFIED_PACKAGES
    assert pkg_installer.is_installed("fake-pkg") is True
    assert call_count == 2

    # Test check_dependencies manifest caching
    fake_root = tmp_path / "fhempy_root"
    mod_dir = fake_root / "test_mod"
    mod_dir.mkdir(parents=True)
    manifest = mod_dir / "manifest.json"
    manifest.write_text('{"requirements": ["fake-pkg"]}')

    monkeypatch.setattr(pkg_installer.utils, "get_fhempy_root", lambda: str(fake_root))

    assert pkg_installer.check_dependencies("test_mod") is True
    assert "test_mod" in pkg_installer._VERIFIED_MODULES
    assert "test_mod" in pkg_installer._MANIFEST_CACHE

    # Modifying manifest on disk should not matter since it's cached in _VERIFIED_MODULES
    manifest.write_text('{"requirements": ["uninstalled-pkg-xyz"]}')
    assert pkg_installer.check_dependencies("test_mod") is True

    # After invalidation, the new manifest is read and fails because req is not installed
    pkg_installer.invalidate_dependency_cache()
    assert pkg_installer.check_dependencies("test_mod") is False

    # Check that successful install_package invalidates cache
    pkg_installer._VERIFIED_PACKAGES.add("some-cached-pkg")
    pkg_installer._VERIFIED_MODULES.add("some-cached-mod")
    pkg_installer._MANIFEST_CACHE["some-mod"] = {"requirements": []}

    class FakeSuccessfulPopen:
        def __init__(self, *args, **kwargs):
            self.returncode = 0

        def communicate(self):
            return b"", b""

    fake_popen(monkeypatch, FakeSuccessfulPopen)
    assert pkg_installer.install_package("some-cached-pkg") is True
    assert len(pkg_installer._VERIFIED_PACKAGES) == 0
    assert len(pkg_installer._VERIFIED_MODULES) == 0
    assert len(pkg_installer._MANIFEST_CACHE) == 0


@pytest.mark.asyncio
async def test_install_runs_after_check_cached_manifest(tmp_path, monkeypatch):
    # Define calls check_dependencies first, which caches the manifest.
    # check_and_install_dependencies must still install missing packages.
    pkg_installer.invalidate_dependency_cache()
    mod_dir = tmp_path / "test_mod"
    mod_dir.mkdir()
    (mod_dir / "manifest.json").write_text('{"requirements": ["missing-pkg==1.0"]}')
    monkeypatch.setattr(pkg_installer.utils, "get_fhempy_root", lambda: str(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_installed", lambda req: False)
    monkeypatch.setattr(pkg_installer, "pip_kwargs", lambda x: {})
    installed = []
    monkeypatch.setattr(
        pkg_installer,
        "install_package",
        lambda req, **kwargs: installed.append(req) or True,
    )

    assert pkg_installer.check_dependencies("test_mod") is False
    await pkg_installer.check_and_install_dependencies("test_mod")

    assert installed == ["missing-pkg==1.0"]
    pkg_installer.invalidate_dependency_cache()


def test_pygobject_kept_without_girepository2(monkeypatch):
    monkeypatch.setattr(pkg_installer, "pygobject_works", lambda: False)
    monkeypatch.setattr(pkg_installer, "has_girepository2", lambda: False)

    assert (
        pkg_installer.platform_requirement("PyGObject<=3.50.0") == "PyGObject<=3.50.0"
    )


def test_pygobject_replaced_with_girepository2(monkeypatch):
    monkeypatch.setattr(pkg_installer, "pygobject_works", lambda: False)
    monkeypatch.setattr(pkg_installer, "has_girepository2", lambda: True)

    assert (
        pkg_installer.platform_requirement("PyGObject<=3.50.0")
        == pkg_installer.PYGOBJECT_GIREPOSITORY2_REQUIREMENT
    )
    assert pkg_installer.platform_requirement("bleak==3.0.2") == "bleak==3.0.2"


def test_check_dependencies_uses_platform_requirement(tmp_path, monkeypatch):
    pkg_installer.invalidate_dependency_cache()
    mod_dir = tmp_path / "test_mod"
    mod_dir.mkdir()
    (mod_dir / "manifest.json").write_text('{"requirements": ["PyGObject<=3.50.0"]}')
    monkeypatch.setattr(pkg_installer.utils, "get_fhempy_root", lambda: str(tmp_path))
    monkeypatch.setattr(pkg_installer, "pygobject_works", lambda: False)
    monkeypatch.setattr(pkg_installer, "has_girepository2", lambda: True)
    checked = []

    def fake_is_installed(req):
        checked.append(req)
        return True

    monkeypatch.setattr(pkg_installer, "is_installed", fake_is_installed)

    assert pkg_installer.check_dependencies("test_mod") is True
    assert checked == [pkg_installer.PYGOBJECT_GIREPOSITORY2_REQUIREMENT]
    pkg_installer.invalidate_dependency_cache()


def test_working_pygobject_is_kept(monkeypatch):
    monkeypatch.setattr(pkg_installer, "pygobject_works", lambda: True)
    monkeypatch.setattr(pkg_installer, "has_girepository2", lambda: True)

    assert pkg_installer.platform_requirement("PyGObject<=3.50.0") == "PyGObject"


def test_pygobject_build_failure_logs_hint_and_is_not_retried(
    tmp_path, monkeypatch, caplog
):
    pkg_installer.invalidate_dependency_cache()
    pkg_installer._FAILED_REQUIREMENTS.clear()
    mod_dir = tmp_path / "test_mod"
    mod_dir.mkdir()
    (mod_dir / "manifest.json").write_text('{"requirements": ["PyGObject<=3.50.0"]}')
    monkeypatch.setattr(pkg_installer.utils, "get_fhempy_root", lambda: str(tmp_path))
    monkeypatch.setattr(pkg_installer, "pygobject_works", lambda: False)
    monkeypatch.setattr(pkg_installer, "has_girepository2", lambda: True)
    monkeypatch.setattr(pkg_installer, "is_installed", lambda req: False)
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: False)
    calls = []

    class FakeFailingPopen:
        def __init__(self, args, *a, **kwargs):
            calls.append(args)
            self.returncode = 1

        def communicate(self):
            return b"", b"Dependency 'girepository-2.0' is required but not found."

    fake_popen(monkeypatch, FakeFailingPopen)

    asyncio.run(pkg_installer.check_and_install_dependencies("test_mod"))
    asyncio.run(pkg_installer.check_and_install_dependencies("test_mod"))

    assert len(calls) == 1
    assert pkg_installer.PYGOBJECT_GIREPOSITORY2_APT in caplog.text
    pkg_installer._FAILED_REQUIREMENTS.clear()
    pkg_installer.invalidate_dependency_cache()


def test_uv_drops_netifaces_with_override(tmp_path, monkeypatch):
    # python-miio requires netifaces, which has no wheels for Python >= 3.10
    no_pip_config(monkeypatch)
    monkeypatch.setenv("FHEMPY_UV", fake_uv(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)

    args = pkg_installer.install_args("python-miio==0.5.12", True, None, None, False)

    overrides = args[args.index("--override") + 1]
    with open(overrides) as f:
        assert 'netifaces; python_version < "0"' in f.read().splitlines()

    # hyundai_kia_connect_api wants pycryptodome>=4, greeclimate <4
    with open(overrides) as f:
        assert "pycryptodome>=3.24,<4" in f.read().splitlines()

    # esphome pins filelock 4.2.6, which has known vulnerabilities
    with open(overrides) as f:
        assert "filelock>=4.3.0" in f.read().splitlines()

    # the file is written again if a tmp cleaner removed it
    os.remove(overrides)
    args = pkg_installer.install_args("python-miio==0.5.12", True, None, None, False)
    assert os.path.isfile(args[args.index("--override") + 1])


def test_pip_gets_no_override(tmp_path, monkeypatch):
    no_pip_config(monkeypatch)
    monkeypatch.setenv("FHEMPY_NO_UV", "1")
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)

    args = pkg_installer.install_args("python-miio==0.5.12", True, None, None, False)

    assert "--override" not in args


def test_failed_requirements(tmp_path, monkeypatch):
    pkg_installer.invalidate_dependency_cache()
    mod_dir = tmp_path / "test_mod"
    mod_dir.mkdir()
    (mod_dir / "manifest.json").write_text(
        '{"requirements": ["broken-pkg==1.0", "ok-pkg==1.0"]}'
    )
    monkeypatch.setattr(pkg_installer.utils, "get_fhempy_root", lambda: str(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_installed", lambda req: False)
    monkeypatch.setattr(pkg_installer, "pip_kwargs", lambda x: {})
    monkeypatch.setattr(pkg_installer, "_FAILED_REQUIREMENTS", set())
    monkeypatch.setattr(
        pkg_installer,
        "install_package",
        lambda req, **kwargs: req == "ok-pkg==1.0",
    )

    assert pkg_installer.failed_requirements("test_mod") == []
    asyncio.run(pkg_installer.check_and_install_dependencies("test_mod"))

    assert pkg_installer.failed_requirements("test_mod") == ["broken-pkg==1.0"]
    pkg_installer.invalidate_dependency_cache()


def test_unsupported_python(monkeypatch):
    monkeypatch.setitem(
        pkg_installer._MANIFEST_CACHE, "old_mod", {"requires_python": "<3.15"}
    )
    monkeypatch.setitem(pkg_installer._MANIFEST_CACHE, "any_mod", {})
    monkeypatch.setitem(
        pkg_installer._MANIFEST_CACHE, "bad_mod", {"requires_python": "nonsense"}
    )
    assert pkg_installer.unsupported_python("old_mod", "3.14.2") is None
    msg = pkg_installer.unsupported_python("old_mod", "3.15.0")
    assert "Python 3.15.0" in msg and "<3.15" in msg
    assert pkg_installer.unsupported_python("any_mod", "3.15.0") is None
    assert pkg_installer.unsupported_python("bad_mod", "3.15.0") is None


def test_object_detection_not_on_python_315():
    assert pkg_installer.unsupported_python("object_detection", "3.14.0") is None
    assert pkg_installer.unsupported_python("object_detection", "3.15.0")


def _fake_metadata(monkeypatch, requires, versions):
    from importlib.metadata import PackageNotFoundError

    class Dist:
        def __init__(self, name):
            self.requires = requires.get(name)

    def distribution(name):
        if name not in versions:
            raise PackageNotFoundError(name)
        return Dist(name)

    def version(name):
        if name not in versions:
            raise PackageNotFoundError(name)
        return versions[name]

    monkeypatch.setattr(pkg_installer, "distribution", distribution)
    monkeypatch.setattr(pkg_installer, "version", version)
    monkeypatch.setattr(pkg_installer, "_VERIFIED_PACKAGES", set())


def test_wrong_version_of_installed_dependency_needs_install(monkeypatch):
    _fake_metadata(
        monkeypatch,
        {"aiomqtt": ["paho-mqtt<3.0.0,>=2.1.0", "pytest; extra == 'test'"]},
        {"aiomqtt": "2.5.1", "paho-mqtt": "1.6.1"},
    )
    assert pkg_installer.is_installed("aiomqtt==2.5.1") is False


def test_satisfied_or_missing_dependencies_count_as_installed(monkeypatch):
    _fake_metadata(
        monkeypatch,
        {"aiomqtt": ["paho-mqtt<3.0.0,>=2.1.0", "typing-extensions>=4"]},
        {"aiomqtt": "2.5.1", "paho-mqtt": "2.2.0"},
    )
    assert pkg_installer.is_installed("aiomqtt==2.5.1") is True
    assert pkg_installer.is_installed("aiomqtt") is True


def test_overridden_dependencies_are_ignored(monkeypatch):
    # uv installs pycryptodome < 4 for every package (UV_OVERRIDES)
    _fake_metadata(
        monkeypatch,
        {"hyundai-kia-connect-api": ["pycryptodome>=4.0.0", "requests"]},
        {"hyundai-kia-connect-api": "4.41.2", "pycryptodome": "3.23.0"},
    )
    assert pkg_installer.is_installed("hyundai-kia-connect-api==4.41.2") is True


def test_install_runs_with_low_priority(tmp_path, monkeypatch):
    """building a package from source must not make a small Pi unreachable"""
    no_pip_config(monkeypatch)
    monkeypatch.setenv("FHEMPY_UV", fake_uv(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)
    monkeypatch.setattr(low_priority, "_prefix", lambda: ("nice", "-n", "19"))
    monkeypatch.setattr(low_priority, "build_jobs", lambda: 1)
    monkeypatch.delenv("UV_CONCURRENT_BUILDS", raising=False)
    calls = []

    class FakePopen:
        def __init__(self, args, **kwargs):
            calls.append((args, kwargs["env"]))
            self.returncode = 0

        def communicate(self):
            return b"", b""

    fake_popen(monkeypatch, FakePopen)

    assert pkg_installer.install_package("helloworld-pkg") is True
    args, env = calls[0]
    assert args[:3] == ["nice", "-n", "19"]
    assert env["UV_CONCURRENT_BUILDS"] == "1"


def test_out_of_memory_is_not_tried_again(tmp_path, monkeypatch, caplog):
    """neither with pip nor for the next device of the module"""
    monkeypatch.setenv("FHEMPY_UV", fake_uv(tmp_path))
    monkeypatch.setattr(pkg_installer, "is_virtual_env", lambda: True)
    monkeypatch.setattr(pkg_installer, "pip_available", lambda: True)
    monkeypatch.setattr(pkg_installer, "is_installed", lambda req: False)
    monkeypatch.setattr(pkg_installer, "OUT_OF_MEMORY", set())
    monkeypatch.setattr(pkg_installer, "_FAILED_REQUIREMENTS", set())
    monkeypatch.setitem(
        pkg_installer._MANIFEST_CACHE, "test_mod", {"requirements": ["big-pkg==1"]}
    )
    calls = []

    def run(args, env):
        calls.append(args)
        raise low_priority.OutOfMemory()

    monkeypatch.setattr(low_priority, "run", run)
    for _ in range(2):
        asyncio.run(pkg_installer.check_and_install_dependencies("test_mod"))
    assert len(calls) == 1
    assert "stopped, not enough memory" in caplog.text
    assert "after the next restart of fhempy" in caplog.text
