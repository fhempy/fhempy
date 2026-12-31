# lot of parts copied from HomeAssistant, many thanks!

import asyncio
import concurrent
import configparser
import ctypes.util
import functools
import inspect
import json
import logging
import os
import platform
import re
import shutil
import sys
import tempfile
import time
from importlib.metadata import PackageNotFoundError, distribution, version
from pathlib import Path
from subprocess import PIPE, SubprocessError, run
from urllib.parse import urlparse

from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier, SpecifierSet

from fhempy.lib import utils
from fhempy.lib.core import low_priority

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

pip_lock = asyncio.Lock()

if sys.version_info[:2] >= (3, 8):
    from importlib.metadata import (  # pylint: disable=no-name-in-module,import-error
        PackageNotFoundError,
        version,
    )
else:
    from importlib_metadata import (  # pylint: disable=import-error
        PackageNotFoundError,
        version,
    )


def is_virtual_env() -> bool:
    """Return if we run in a virtual environment."""
    # Check supports venv && virtualenv
    return getattr(sys, "base_prefix", sys.prefix) != sys.prefix or hasattr(
        sys, "real_prefix"
    )


def is_container_env():
    if Path("/.dockerenv").exists():
        """Return True if we run in a docker env."""
        container = True
    elif Path("/var/run/secrets/kubernetes.io").exists():
        """Return True if we run in a Kubernetes env."""
        container = True
    else:
        container = False
    return container


def pip_kwargs(config_dir):
    """Return keyword arguments for PIP install."""
    is_container = is_container_env()
    kwargs = {
        # "constraints": os.path.join(os.path.dirname(__file__), CONSTRAINT_FILE),
        "no_cache_dir": is_container,
    }
    if "WHEELS_LINKS" in os.environ:
        kwargs["find_links"] = os.environ["WHEELS_LINKS"]
    if not (config_dir is None or is_virtual_env()) and not is_container:
        kwargs["target"] = os.path.join(config_dir, "deps")
    return kwargs


def find_uv():
    """Return the uv binary to install packages with or None to use pip.

    uv is only used within a virtual environment. bin/fhempy sets FHEMPY_UV,
    remote peers find uv next to their venv (.fhempy/bin/uv) or in PATH.
    Set FHEMPY_NO_UV to always use pip.
    """
    if os.environ.get("FHEMPY_NO_UV") or not is_virtual_env():
        return None
    candidates = [
        os.environ.get("FHEMPY_UV"),
        os.path.join(os.path.dirname(sys.prefix), "bin", "uv"),
        shutil.which("uv"),
    ]
    for uv in candidates:
        if uv and os.path.isfile(uv) and os.access(uv, os.X_OK):
            return uv
    return None


def pip_config_indexes():
    """Return (index_url, extra_index_urls) from the pip configuration.

    uv doesn't read pip.conf, but e.g. Raspberry Pi OS configures piwheels there.
    """
    index_url = os.environ.get("PIP_INDEX_URL")
    extra_urls = os.environ.get("PIP_EXTRA_INDEX_URL", "").split()
    config_files = [
        "/etc/pip.conf",
        os.path.expanduser("~/.pip/pip.conf"),
        os.path.expanduser("~/.config/pip/pip.conf"),
        os.path.join(sys.prefix, "pip.conf"),
    ]
    if os.environ.get("PIP_CONFIG_FILE"):
        config_files.append(os.environ["PIP_CONFIG_FILE"])
    for config_file in config_files:
        config = configparser.ConfigParser()
        try:
            config.read(config_file)
        except configparser.Error:
            continue
        for section in ("global", "install"):
            if not config.has_section(section):
                continue
            if index_url is None and config.has_option(section, "index-url"):
                index_url = config.get(section, "index-url").strip() or None
            if config.has_option(section, "extra-index-url"):
                extra_urls += config.get(section, "extra-index-url").split()
    return index_url, list(dict.fromkeys(extra_urls))


def pip_args(package, upgrade, constraints, find_links, no_cache_dir):
    """Return the pip command to install package."""
    args = [sys.executable, "-m", "pip", "install", "--quiet", package]
    if no_cache_dir:
        args.append("--no-cache-dir")
    if upgrade:
        args.append("--upgrade")
    if constraints is not None:
        args += ["--constraint", constraints]
    if find_links is not None:
        args += ["--find-links", find_links, "--prefer-binary"]
    return args


SYSTEM_PYTHON = "/usr/bin/python3"


@functools.lru_cache(maxsize=None)
def system_python_version():
    """Return (major, minor) of the system Python or None if it doesn't run."""
    try:
        result = run(
            [SYSTEM_PYTHON, "-c", "import sys; print(*sys.version_info[:2])"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return tuple(int(v) for v in result.stdout.split())
    except (OSError, ValueError, SubprocessError):
        return None


def piwheels_compatible():
    """Return if piwheels wheels fit to the running Python.

    piwheels builds the wheels for one Python version on the Raspberry Pi OS
    release which ships it (cp311 on Bookworm, cp313 on Trixie). If fhempy runs
    with another Python (e.g. Python 3.13 from uv on Bookworm), those wheels were
    built for another release and might need a newer glibc, so skip piwheels.

    piwheels only builds for 32-bit ARM. On 64-bit systems PyPI has all wheels
    and the pure Python wheels of piwheels are rejected by newer uv versions
    (Invalid Wheel-Version in WHEEL file), so skip piwheels there too.
    """
    return is_32bit_arm() and system_python_version() == tuple(sys.version_info[:2])


def is_32bit_arm():
    """Return if Python runs as 32-bit ARM process (armv6l/armv7l)."""
    machine = platform.machine().lower()
    # a 32-bit userland on a 64-bit kernel reports aarch64
    return sys.maxsize <= 2**32 and (machine.startswith("arm") or machine == "aarch64")


def usable_indexes():
    """Return (index_url, extra_index_urls, piwheels_skipped) from pip config."""
    index_url, extra_urls = pip_config_indexes()
    if piwheels_compatible():
        return index_url, extra_urls, False
    usable_extra_urls = [url for url in extra_urls if "piwheels" not in url]
    skipped = len(usable_extra_urls) != len(extra_urls)
    if index_url and "piwheels" in index_url:
        index_url = None
        skipped = True
    return index_url, usable_extra_urls, skipped


def index_args(index_url, extra_urls):
    """Return pip/uv arguments for the given indexes."""
    args = ["--index-url", index_url] if index_url else []
    for url in extra_urls:
        args += ["--extra-index-url", url]
    return args


def pip_index_args(env):
    """Return pip index arguments, adjusts env so that pip skips piwheels if needed."""
    index_url, extra_urls, skipped = usable_indexes()
    if not skipped:
        return []
    # pip reads piwheels from pip.conf, ignore the config files and pass the rest
    env["PIP_CONFIG_FILE"] = os.devnull
    env.pop("PIP_INDEX_URL", None)
    env.pop("PIP_EXTRA_INDEX_URL", None)
    return index_args(index_url, extra_urls)


def uv_index_args():
    """Return the index arguments for uv, taken from the pip configuration."""
    uv_index_vars = (
        "UV_INDEX_URL",
        "UV_DEFAULT_INDEX",
        "UV_INDEX",
        "UV_EXTRA_INDEX_URL",
    )
    if any(os.environ.get(var) for var in uv_index_vars):
        # set by bin/fhempy or the user, uv reads them itself
        return []
    index_url, extra_urls, _ = usable_indexes()
    args = index_args(index_url, extra_urls)
    if extra_urls:
        # pick the best version of all indexes like pip does
        args += ["--index-strategy", "unsafe-best-match"]
    return args


# Dependencies which are not needed by fhempy but break installations, uv drops
# them with these overrides (the marker never matches).
# netifaces: required by python-miio, used only by its firmware updater. It has
# no wheels for Python >= 3.10 and needs a compiler and Python headers.
# pycryptodome: hyundai_kia_connect_api >= 4.40 requires pycryptodome>=4, all
# greeclimate versions require <4. Both work with 3.x (kia_hyundai uses only
# PKCS1_v1_5 and RSA), keeping 3.x avoids that every install of one of them
# swaps pycryptodome while other modules have already imported it.
# filelock: esphome pins filelock==4.2.6 exactly, which has known
# vulnerabilities (fixed in 4.3.0). esphome only uses FileLock, which works the
# same in 4.3.
UV_OVERRIDES = [
    'netifaces; python_version < "0"',
    "pycryptodome>=3.24,<4",
    "filelock>=4.3.0",
]


_uv_overrides_path = None


def uv_overrides_file():
    """Return the path of the uv overrides file, None if it can't be written."""
    global _uv_overrides_path
    # tmp cleaners might remove the file while fhempy runs
    if _uv_overrides_path is not None and os.path.isfile(_uv_overrides_path):
        return _uv_overrides_path
    try:
        fd, path = tempfile.mkstemp(prefix="fhempy_uv_overrides_", suffix=".txt")
        with os.fdopen(fd, "w") as f:
            f.write("\n".join(UV_OVERRIDES) + "\n")
    except OSError:
        logger.exception("Failed to write uv overrides")
        return None
    _uv_overrides_path = path
    return path


# uv doesn't write .pyc files like pip does, without them the first start after
# an update compiled every imported file again (twice the import time, on a
# Raspberry Pi several seconds while the devices are defined). Compiling during
# the installation runs in the installer's process, outside the event loop.
UV_COMPILE_ARGS = ["--compile-bytecode"]


def install_args(package, upgrade, constraints, find_links, no_cache_dir, use_uv=True):
    """Return the command to install package, with uv if available, else pip."""
    uv = find_uv() if use_uv else None
    if uv is None:
        return pip_args(package, upgrade, constraints, find_links, no_cache_dir)

    args = [uv, "pip", "install", "--python", sys.executable, "--quiet", package]
    args += UV_COMPILE_ARGS
    if no_cache_dir:
        args.append("--no-cache")
    if upgrade:
        # like pip --upgrade: only upgrade the package itself, not all dependencies
        name = re.match(r"[A-Za-z0-9._-]+", package)
        if name:
            args += ["--upgrade-package", name.group(0)]
    if constraints is not None:
        args += ["--constraint", constraints]
    if find_links is not None:
        args += ["--find-links", find_links]
    overrides = uv_overrides_file()
    if overrides is not None:
        args += ["--override", overrides]
    return args + uv_index_args()


# PyGObject >= 3.51 links against girepository-2.0 (GLib >= 2.80, e.g. Debian
# Trixie), older versions need girepository-1.0 (e.g. Debian Bookworm), which
# is not installed by default on newer systems. The manifest pin is for the old
# library, it is replaced when girepository-2.0 is available.
PYGOBJECT_GIREPOSITORY2_REQUIREMENT = "PyGObject>=3.54.5,<3.55"
# PyGObject has no wheels, building it needs these headers
PYGOBJECT_GIREPOSITORY1_APT = "libgirepository1.0-dev libcairo2-dev"
PYGOBJECT_GIREPOSITORY2_APT = "libgirepository-2.0-dev libcairo2-dev"


@functools.cache
def has_girepository2():
    return ctypes.util.find_library("girepository-2.0") is not None


def pygobject_works():
    """True when an installed PyGObject finds its system library."""
    return _pygobject_import_ok()


@functools.cache
def _pygobject_import_ok():
    try:
        distribution("PyGObject")
    except PackageNotFoundError:
        return False
    try:
        # separate process, an import here would keep the old version loaded
        proc = run(
            [sys.executable, "-c", "import gi"],
            capture_output=True,
            check=False,
            timeout=60,
        )
    except (OSError, SubprocessError):
        return False
    return proc.returncode == 0


def requirement_name(req):
    try:
        return Requirement(req).name.lower()
    except InvalidRequirement:
        return None


def platform_requirement(req):
    """Adapt a manifest requirement to the system libraries."""
    if requirement_name(req) != "pygobject":
        return req
    if pygobject_works():
        # keep a working installation, whatever version it is
        return "PyGObject"
    if has_girepository2():
        return PYGOBJECT_GIREPOSITORY2_REQUIREMENT
    return req


# apt packages needed to build these requirements from source
BUILD_APT_PACKAGES = {
    "dbus-python": "libdbus-1-dev libglib2.0-dev pkg-config",
    "pybluez": "libbluetooth-dev",
}


def system_packages_hint(req):
    """apt packages needed to build a requirement, None if not known."""
    name = requirement_name(req)
    if name is None and "#" in req:
        # git+https://...#pybluez==0.30
        name = requirement_name(req.rsplit("#", 1)[1])
    if name in BUILD_APT_PACKAGES:
        return BUILD_APT_PACKAGES[name]
    if name != "pygobject":
        return None
    if has_girepository2():
        return PYGOBJECT_GIREPOSITORY2_APT
    return PYGOBJECT_GIREPOSITORY1_APT


_VERIFIED_PACKAGES = set()
_VERIFIED_MODULES = set()
_MANIFEST_CACHE = {}
# requirements which failed to install, not retried until fhempy restarts
_FAILED_REQUIREMENTS = set()
# packages whose build from source failed: the same build fails again, a retry
# only costs minutes of CPU on a Raspberry Pi
_BUILD_FAILED = set()
# packages whose installation was stopped to keep the system reachable
OUT_OF_MEMORY = set()
BUILD_FAILED_MARKERS = ("Failed to build", "subprocess-exited-with-error")
# a failed build is remembered across restarts of fhempy (they happen often
# on an overloaded system), it's built again after this time, with another
# fhempy or Python version or once the needed system packages are installed
BUILD_RETRY_AFTER = 7 * 86400


def build_failed_file():
    return os.path.join(os.getcwd(), ".fhempy", "build_failed.json")


def _build_key():
    from fhempy.lib.version import __version__

    return {"fhempy": __version__, "python": platform.python_version()}


def _read_build_failed():
    try:
        data = _read_json(build_failed_file())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_build_failed(data):
    path = build_failed_file()
    if not os.path.isdir(os.path.dirname(path)):
        # not fhempy's working directory (e.g. tests)
        return
    try:
        with open(path + ".tmp", "w") as f:
            json.dump(data, f, indent=1)
        os.replace(path + ".tmp", path)
    except OSError as err:
        logger.debug("Failed to write %s: %s", path, err)


def remember_build_result(package, failed):
    data = _read_build_failed()
    if failed:
        data[package] = {"time": time.time(), **_build_key()}
    elif package not in data:
        return
    else:
        del data[package]
    _write_build_failed(data)


def apt_packages_installed(packages):
    """all of these Debian packages are installed (False if unknown)"""
    if not shutil.which("dpkg-query"):
        return False
    try:
        result = run(
            ["dpkg-query", "-W", "-f=${db:Status-Status}\\n", *packages.split()],
            stdout=PIPE,
            stderr=PIPE,
            timeout=30,
        )
    except (OSError, SubprocessError):
        return False
    states = result.stdout.decode(errors="replace").split()
    return len(states) == len(packages.split()) and all(
        state == "installed" for state in states
    )


def build_failed_before(req):
    """the build of req failed in an earlier run of fhempy and would fail
    again: date of the failure, else None"""
    entry = _read_build_failed().get(req)
    if not isinstance(entry, dict):
        return None
    if any(entry.get(k) != v for k, v in _build_key().items()):
        return None
    if time.time() - entry.get("time", 0) > BUILD_RETRY_AFTER:
        return None
    hint = system_packages_hint(req)
    if hint and apt_packages_installed(hint):
        return None
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(entry["time"]))


@functools.cache
def pip_available():
    """venvs created by uv have no pip"""
    import importlib.util

    return importlib.util.find_spec("pip") is not None


def invalidate_dependency_cache():
    """Clear all in-memory dependency validation caches."""
    _VERIFIED_PACKAGES.clear()
    _VERIFIED_MODULES.clear()
    _MANIFEST_CACHE.clear()
    _pygobject_import_ok.cache_clear()


def _module_manifest(module):
    if module not in _MANIFEST_CACHE:
        path = os.path.join(utils.get_fhempy_root(), module, "manifest.json")
        try:
            _MANIFEST_CACHE[module] = _read_json(path)
        except (OSError, ValueError):
            return {}
    return _MANIFEST_CACHE[module]


def current_machine():
    """machine of the Python userland, e.g. armv7l for Raspberry Pi OS 32 bit
    on a 64 bit kernel"""
    machine = platform.machine().lower()
    if machine in ("x86_64", "aarch64") and sys.maxsize <= 2**32:
        return "armv7l" if machine == "aarch64" else "i686"
    return machine


def unsupported_machine(module, manifest, machine=None):
    """Error message if the module's manifest limits it to other machines"""
    machines = [m.lower() for m in manifest.get("machines") or []]
    if not machines:
        return None
    machine = current_machine() if machine is None else machine
    if machine in machines:
        return None
    return (
        f"{module} doesn't run on this system ({machine or 'unknown'}), "
        "it needs a 64 bit system, e.g. Raspberry Pi OS 64 bit"
    )


def unsupported_python(module, python_version=None, machine=None):
    """Error message if the module doesn't run on this Python version or
    system.

    A module declares it in its manifest.json, e.g. "requires_python": "<3.15"
    if a requirement has no wheels for newer Python versions yet, or
    "machines": ["x86_64", "aarch64"] if a requirement exists for 64 bit
    systems only."""
    manifest = _module_manifest(module)
    unsupported = unsupported_machine(module, manifest, machine)
    if unsupported:
        return unsupported
    spec = manifest.get("requires_python")
    if not spec:
        return None
    if python_version is None:
        python_version = platform.python_version()
    try:
        if SpecifierSet(spec).contains(python_version, prereleases=True):
            return None
    except InvalidSpecifier:
        logger.warning("Invalid requires_python %r in %s manifest", spec, module)
        return None
    return (
        f"{module} doesn't run on Python {python_version} yet (requires Python {spec})"
    )


def failed_requirements(module):
    """Return the requirements of module which failed to install."""
    manifest = _MANIFEST_CACHE.get(module, {})
    return [
        req
        for req in map(platform_requirement, manifest.get("requirements", []))
        if req in _FAILED_REQUIREMENTS
    ]


def check_dependencies(module):
    """Checks the manifest of a specific module and check installation
    of dependencies
    """
    if module in _VERIFIED_MODULES:
        return True

    try:
        if module in _MANIFEST_CACHE:
            manifest = _MANIFEST_CACHE[module]
        else:
            fhempy_root = utils.get_fhempy_root()
            with open(fhempy_root + "/" + module + "/manifest.json", "r") as f:
                manifest = json.load(f)
            _MANIFEST_CACHE[module] = manifest

        if "requirements" in manifest:
            for req in manifest["requirements"]:
                req = platform_requirement(req)
                logger.debug("Check requirement: " + req)
                if is_installed(req) is False:
                    logger.debug("  NOK")
                    return False
                else:
                    logger.debug("  OK")
            _VERIFIED_MODULES.add(module)
    except FileNotFoundError:
        logger.error(f"manifest.json not found for module {module}!")

    return True


async def force_update_package(package):
    kwargs = pip_kwargs(None)
    ret = False
    async with pip_lock:
        with concurrent.futures.ThreadPoolExecutor() as pool:
            ret = await asyncio.get_event_loop().run_in_executor(
                pool, functools.partial(install_package, package, **kwargs)
            )
    return ret


def _read_json(path):
    with open(path, "r") as f:
        return json.load(f)


async def check_and_install_dependencies(module):
    """Checks the manifest of a specific module and starts installation
    of dependencies
    """
    try:
        async with pip_lock:
            kwargs = pip_kwargs(None)
            if module in _MANIFEST_CACHE:
                manifest = _MANIFEST_CACHE[module]
            else:
                fhempy_root = utils.get_fhempy_root()
                manifest = await utils.run_blocking(
                    functools.partial(
                        _read_json, fhempy_root + "/" + module + "/manifest.json"
                    )
                )
                _MANIFEST_CACHE[module] = manifest

            if "requirements" in manifest:
                for req in manifest["requirements"]:
                    req = platform_requirement(req)
                    if req in _FAILED_REQUIREMENTS:
                        continue
                    # importlib.metadata reads site-packages, not in the loop
                    installed = await utils.run_blocking(
                        functools.partial(is_installed, req)
                    )
                    if installed is False:
                        failed_on = await utils.run_blocking(
                            functools.partial(build_failed_before, req)
                        )
                        if failed_on:
                            _BUILD_FAILED.add(req)
                            _FAILED_REQUIREMENTS.add(req)
                            hint = system_packages_hint(req)
                            logger.error(
                                "%s is not built again, its build failed on %s.%s",
                                req,
                                failed_on,
                                f" Install the system packages with 'sudo apt "
                                f"install {hint}' and restart fhempy."
                                if hint
                                else " It's tried again after an update of "
                                "fhempy or in a week.",
                            )
                            continue
                        # a failed build doesn't succeed on a retry
                        max_tries = 1 if system_packages_hint(req) else 3
                        inst_tries = 0
                        while inst_tries < max_tries:
                            with concurrent.futures.ThreadPoolExecutor() as pool:
                                ret = await asyncio.get_event_loop().run_in_executor(
                                    pool,
                                    functools.partial(install_package, req, **kwargs),
                                )
                            if ret or req in _BUILD_FAILED or req in OUT_OF_MEMORY:
                                break
                            inst_tries += 1
                        if not ret:
                            _FAILED_REQUIREMENTS.add(req)
                            if req in OUT_OF_MEMORY:
                                logger.error(
                                    "%s is installed after the next restart of fhempy",
                                    req,
                                )
    except FileNotFoundError:
        pass

    return


def is_installed(package: str) -> bool:
    """Check if a package is installed and will be loaded when we import it.
    Returns True when the requirement is met.
    Returns False when the package is not installed or doesn't meet req.
    """
    if package in _VERIFIED_PACKAGES:
        return True

    try:
        dist = distribution(package)
        if not dependencies_satisfied(package, dist):
            return False
        _VERIFIED_PACKAGES.add(package)
        return True
    except (IndexError, PackageNotFoundError):
        try:
            req = Requirement(package)
        except InvalidRequirement:
            # This is a zip file. We no longer use this in Home Assistant,
            # leaving it in for custom components.
            req = Requirement(urlparse(package).fragment)

    try:
        installed_version = version(req.name)
        # This will happen when an install failed or
        # was aborted while in progress see
        # https://github.com/home-assistant/core/issues/47699
        if installed_version is None:
            logger.error(  # type: ignore[unreachable]
                "Installed version for %s resolved to None", req.name
            )
            return False
        if req.specifier.contains(
            installed_version, prereleases=True
        ) and dependencies_satisfied(req.name):
            _VERIFIED_PACKAGES.add(package)
            return True
        return False
    except PackageNotFoundError:
        return False


_UNSET = object()


def _canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


@functools.cache
def _overridden():
    """Packages whose version comes from UV_OVERRIDES, not from requirements."""
    return {_canonical(Requirement(req).name) for req in UV_OVERRIDES}


def dependencies_satisfied(name, dist=_UNSET):
    """False if an installed dependency of the installed package name has a
    version it doesn't accept, e.g. aiomqtt 2 next to paho-mqtt 1.6.1 (left
    over by another module): "No module named 'paho.mqtt.enums'". The package
    counts as not installed then, the installation repairs the dependency.
    Missing dependencies are ignored, some are optional in practice."""
    if dist is _UNSET:
        try:
            dist = distribution(name)
        except PackageNotFoundError:
            return True
    for dep in getattr(dist, "requires", None) or []:
        try:
            parsed = Requirement(dep)
        except InvalidRequirement:
            continue
        if parsed.marker is not None and not parsed.marker.evaluate({"extra": ""}):
            continue
        if not parsed.specifier or _canonical(parsed.name) in _overridden():
            # uv installs the override instead (e.g. pycryptodome < 4)
            continue
        try:
            installed = version(parsed.name)
        except PackageNotFoundError:
            continue
        if installed is not None and not parsed.specifier.contains(
            installed, prereleases=True
        ):
            # the installation which follows is logged
            return False
    return True


def _run_installers(package, args, pip_command, env):
    """Returns None if package is installed, otherwise the error"""
    returncode, _, stderr = low_priority.run(args, env)
    if returncode != 0 and (pip := pip_command()):
        logger.warning(
            "Unable to install package %s with uv, trying pip: %s",
            package,
            stderr.decode("utf-8", errors="replace").strip(),
        )
        returncode, _, stderr = low_priority.run(pip, env)
    if returncode == 0:
        return None
    return stderr.decode("utf-8", errors="replace").strip()


def _report_failure(package, error):
    if any(marker in error for marker in BUILD_FAILED_MARKERS):
        _BUILD_FAILED.add(package)
        remember_build_result(package, failed=True)
    logger.error("Unable to install package %s: %s", package, error)
    hint = system_packages_hint(package)
    if hint and package not in OUT_OF_MEMORY:
        logger.error(
            "%s is built from source and needs system packages, "
            "install them with 'sudo apt install %s' and restart fhempy",
            package,
            hint,
        )


def install_package(
    package: str,
    upgrade: bool = True,
    target: [str] = None,
    constraints: [str] = None,
    find_links: [str] = None,
    no_cache_dir: [bool] = False,
) -> bool:
    """Install a package on PyPi. Accepts pip compatible package strings.
    Return boolean if install successful.
    """
    # Not using 'import pip; pip.main([])' because it breaks the logger
    logger.info("Attempting install of %s", package)
    env = os.environ.copy()
    # uv is only used within a virtual environment, target is only used outside of it
    args = install_args(package, upgrade, constraints, find_links, no_cache_dir)
    if args[0] == sys.executable and is_virtual_env():
        args += pip_index_args(env)
    if target:
        assert not is_virtual_env()
        # This only works if not running in venv
        args += ["--user"]
        env["PYTHONUSERBASE"] = os.path.abspath(target)
        if sys.platform != "win32":
            # Workaround for incompatible prefix setting
            # See http://stackoverflow.com/a/4495175
            args += ["--prefix="]
    # building packages from source must not make a small Raspberry Pi swap
    # until it no longer answers
    env = low_priority.environ(env)
    OUT_OF_MEMORY.discard(package)
    note = low_priority.low_memory_note()
    if note:
        logger.warning("Installing %s%s", package, note)

    def pip_command():
        """None if there is no other way to install it"""
        if target or args[0] == sys.executable or not pip_available():
            return None
        pip = install_args(
            package, upgrade, constraints, find_links, no_cache_dir, use_uv=False
        )
        return pip + pip_index_args(env) if is_virtual_env() else pip

    try:
        error = _run_installers(package, args, pip_command, env)
    except low_priority.OutOfMemory as err:
        # not tried with pip, it needs even more memory than uv
        OUT_OF_MEMORY.add(package)
        error = str(err)
    if error is not None:
        _report_failure(package, error)
        return False

    invalidate_dependency_cache()
    remember_build_result(package, failed=False)
    logger.info("Successfully installed " + package + " update!")
    return True
