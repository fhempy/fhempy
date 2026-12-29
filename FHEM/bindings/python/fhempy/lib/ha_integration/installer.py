"""Downloads what the integrations need, everything below .fhempy/ha.

- homeassistant-<version>.whl: the official Home Assistant package of PyPI. The
  version is fixed, catalog.json (tools/ha_catalog.py) belongs to it.
- src-<version>: files of this package, only the interface, the entity platforms
  and the added integrations.
- venv: Python environment with the libraries of all added integrations, in the
  versions Home Assistant uses. Home Assistant needs a newer Python than fhempy,
  uv downloads it if the system doesn't have it.
- config: settings and logins, written by Home Assistant's code.
- <domain>: what fhempy itself remembers about an integration.
"""

import asyncio
import functools
import glob
import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import zipfile

import aiohttp

from .. import pkg_installer, utils
from ..core import low_priority
from ..home_organizer.home_organizer import write_file

HA_VERSION = "2026.12.3"
WHEEL_URL = (
    "https://files.pythonhosted.org/packages/16/c1/"
    "2c18635e328b4442e3464d5f8742c538c4180c99e90e22082dc2e6d5f881/"
    f"homeassistant-{HA_VERSION}-py3-none-any.whl"
)
WHEEL_SHA256 = "6c9b658bf847d2cc667052f1cb2009389d2e1892a47cacf60ff1653b06aec28a"
# patch release Home Assistant asks for
PYTHON = ">=3.14.2,<3.15"
DOWNLOAD_TIMEOUT = 1800
INSTALL_TIMEOUT = 3600

# libraries of the kernel, in the versions of Home Assistant
BASE_PACKAGES = (
    "aiohttp",
    "aiozoneinfo",
    "annotatedyaml",
    "async-interrupt",
    "atomicwrites-homeassistant",
    "attrs",
    "awesomeversion",
    "certifi",
    "ciso8601",
    "httpx2",
    "meteorjson",
    "meteorjson-orjson",
    "orjson",
    "packaging",
    "probatio",
    "propcache",
    "python-slugify",
    "pyyaml",
    "requests",
    "standard-telnetlib",
    "typing-extensions",
    "ulid-transform",
    "yarl",
)
# Home Assistant installs them always, here only with the part which uses them
PART_PACKAGES = {
    "bluetooth": ("home-assistant-bluetooth", "lru-dict"),
    "camera": ("pillow", "webrtc-models"),
}
# the kernel has its own small versions, they need numpy and system libraries
REPLACED_PACKAGES = {"av", "pyturbojpeg"}
# contains ffmpeg, for systems without it
FFMPEG_PACKAGE = "imageio-ffmpeg==0.8.2"
ENTITY_PLATFORMS = (
    "alarm_control_panel",
    "binary_sensor",
    "button",
    "camera",
    "climate",
    "cover",
    "device_tracker",
    "event",
    "fan",
    "humidifier",
    "image",
    "lawn_mower",
    "light",
    "lock",
    "media_player",
    "number",
    "remote",
    "scene",
    "select",
    "sensor",
    "siren",
    "switch",
    "time",
    "update",
    "vacuum",
    "valve",
    "water_heater",
    "weather",
)
# the kernel has its own versions of everything else
_CORE_FILES = re.compile(
    r"homeassistant/(?:[a-z_]+\.py|(?:helpers|util|backports)/.+\.(?:py|json)"
    r"|generated/(?:entity_platforms|countries|currencies|languages)\.py"
    r"|package_constraints\.txt)$"
)


# one integration after the other
_lock = asyncio.Lock()


class InstallError(Exception):
    """The text is for the user."""


@functools.cache
def catalog():
    """All integrations of Home Assistant with a setup dialog:
    {domain: {"title": ..., "tested": True, "needs": other integrations it uses,
    "ffmpeg": True, "recordings": True, "blocked": why it can't run here}}"""
    path = os.path.join(os.path.dirname(__file__), "catalog.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def is_offered(domain):
    return domain in catalog() and "blocked" not in catalog()[domain]


def uses_bluetooth(domain):
    return "bluetooth" in catalog()[domain].get("needs", ())


def _with_needs(domain):
    return {domain, *catalog()[domain].get("needs", ())}


def base_dir():
    return os.path.join(os.getcwd(), ".fhempy", "ha")


def src_dir():
    return os.path.join(base_dir(), f"src-{HA_VERSION}")


def _wheel_path():
    return os.path.join(base_dir(), f"homeassistant-{HA_VERSION}.whl")


def domain_dir(domain):
    return os.path.join(base_dir(), domain)


def config_dir():
    """Settings and logins of all integrations"""
    return os.path.join(base_dir(), "config")


def _venv_dir():
    return os.path.join(base_dir(), "venv")


def python_path():
    return os.path.join(_venv_dir(), "bin", "python")


def _is_wanted(name, domains):
    parts = name.split("/")
    return (
        len(parts) > 3
        and parts[:2] == ["homeassistant", "components"]
        and parts[2] in domains
        and name.endswith((".py", ".json"))
        # translations: the languages of the dialogs
        and (parts[3] != "translations" or parts[-1] in ("de.json", "en.json"))
    )


def _extract(wheel, target, domains):
    """Adds the files of the integrations, with the first ones also the core"""
    info = _installed_info(target)
    missing = set(domains) - set(info.get("domains", ()))
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            if ".." in name.split("/"):
                continue
            if _is_wanted(name, missing) or (not info and _CORE_FILES.match(name)):
                archive.extract(name, target)
            elif name.endswith(".dist-info/METADATA"):
                pins = _pins(archive.read(name).decode("utf-8"))
    # last, so that an interrupted installation starts again
    done = {"domains": sorted({*info.get("domains", ()), *domains}), "pins": pins}
    write_file(os.path.join(target, "installed.json"), json.dumps(done))


def _pins(metadata):
    """Requirements of Home Assistant for the libraries of the kernel"""
    pins = []
    for req in re.findall(r"^Requires-Dist: (.+)$", metadata, re.MULTILINE):
        if _package_name(req) in BASE_PACKAGES:
            pins.append(req)
    return pins


def _installed_info(target):
    try:
        with open(os.path.join(target, "installed.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _remove_old_versions():
    current = (os.path.basename(src_dir()), os.path.basename(_wheel_path()))
    for entry in os.listdir(base_dir()):
        path = os.path.join(base_dir(), entry)
        if entry in current:
            continue
        if entry.startswith("src-"):
            shutil.rmtree(path, ignore_errors=True)
        elif entry.endswith(".whl"):
            _remove(path)


async def _download(url, path):
    timeout = aiohttp.ClientTimeout(total=DOWNLOAD_TIMEOUT, sock_read=60)
    digest = hashlib.sha256()
    async with (
        aiohttp.ClientSession(timeout=timeout, trust_env=True) as session,
        session.get(url) as resp,
    ):
        resp.raise_for_status()
        with await utils.run_blocking(functools.partial(open, path, "wb")) as f:
            async for chunk in resp.content.iter_chunked(1 << 20):
                digest.update(chunk)
                await utils.run_blocking(functools.partial(f.write, chunk))
    return digest.hexdigest()


async def _install_src(domain, progress):
    """Files of Home Assistant, returns its requirements for the kernel"""
    installed = await utils.run_blocking(functools.partial(_installed_reqs))
    # device_tracker works with zones, cameras come with their integrations
    domains = {*ENTITY_PLATFORMS, "zone"} - {"camera"}
    for name in {domain, *filter(is_offered, installed)}:
        domains |= _with_needs(name)
    info = await utils.run_blocking(functools.partial(_installed_info, src_dir()))
    if domains <= set(info.get("domains", ())):
        return info["pins"]
    if not await utils.run_blocking(functools.partial(os.path.isfile, _wheel_path())):
        await progress("downloading")
        await _download_wheel()
    try:
        await utils.run_blocking(
            functools.partial(_extract, _wheel_path(), src_dir(), domains)
        )
    except zipfile.BadZipFile:
        await utils.run_blocking(functools.partial(_remove, _wheel_path()))
        raise InstallError("Download of Home Assistant is damaged") from None
    info = await utils.run_blocking(functools.partial(_installed_info, src_dir()))
    return info["pins"]


async def _download_wheel():
    await utils.run_blocking(functools.partial(os.makedirs, base_dir(), exist_ok=True))
    fd, tmp = tempfile.mkstemp(dir=base_dir(), suffix=".whl")
    os.close(fd)
    try:
        if await _download(WHEEL_URL, tmp) != WHEEL_SHA256:
            raise InstallError("Download of Home Assistant is damaged")
        await utils.run_blocking(functools.partial(os.replace, tmp, _wheel_path()))
        await utils.run_blocking(functools.partial(_remove_old_versions))
    except (OSError, aiohttp.ClientError, asyncio.TimeoutError) as err:
        text = utils.describe_exception(err)
        raise InstallError(f"Download of Home Assistant failed: {text}") from err
    finally:
        await utils.run_blocking(functools.partial(_remove, tmp))


def _remove(path):
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


async def uninstall(domain, running):
    """The integration was deleted, the last one takes everything of Home
    Assistant with it. running: the process of the others
    removed the logins already, and its files must not be changed."""
    async with _lock:
        await utils.run_blocking(functools.partial(_uninstall, domain, running))


def _uninstall(domain, running):
    shutil.rmtree(domain_dir(domain), ignore_errors=True)
    reqs = _installed_reqs()
    reqs.pop(domain, None)
    if reqs:
        if not running:
            _remove_entries(domain)
        _remove_files(domain)
        _write_marker(reqs)
        return
    shutil.rmtree(base_dir(), ignore_errors=True)


def _storage_dir():
    return os.path.join(config_dir(), ".storage")


def _remove_entries(domain):
    path = os.path.join(_storage_dir(), "core.config_entries")
    try:
        with open(path, encoding="utf-8") as f:
            content = json.load(f)
        entries = content["data"]["entries"]
    except (OSError, ValueError, KeyError):
        return
    content["data"]["entries"] = [e for e in entries if e.get("domain") != domain]
    write_file(path, json.dumps(content))


def _remove_files(domain):
    """e.g. certificates, integrations don't always remove them"""
    for path in glob.glob(os.path.join(_storage_dir(), glob.escape(domain) + "*")):
        shutil.rmtree(path) if os.path.isdir(path) else _remove(path)


async def _run(args):
    command = await asyncio.to_thread(low_priority.command, args)
    proc = await asyncio.create_subprocess_exec(
        *command,
        env=low_priority.environ(None),
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _, stderr = await asyncio.wait_for(proc.communicate(), INSTALL_TIMEOUT)
    except asyncio.TimeoutError:
        raise InstallError(f"uv {args[1]} took too long") from None
    finally:
        if proc.returncode is None:
            proc.kill()
    if proc.returncode != 0:
        raise InstallError(stderr.decode("utf-8", "replace").strip()[-2000:])


async def _compile():
    """Like uv does it with the libraries. Otherwise the running process does it,
    and keeps the memory it took."""
    try:
        await _run([python_path(), "-m", "compileall", "-q", src_dir()])
    except InstallError as err:
        logging.getLogger(__name__).debug(f"Failed to compile: {err}")


def _requirements(domain, pins):
    folder = os.path.join(src_dir(), "homeassistant", "components")
    reqs = list(pins)
    for name in sorted(_with_needs(domain)):
        path = os.path.join(folder, name, "manifest.json")
        with open(path, encoding="utf-8") as f:
            reqs += json.load(f).get("requirements", [])
        reqs += PART_PACKAGES.get(name, ())
    if catalog()[domain].get("ffmpeg") and shutil.which("ffmpeg") is None:
        reqs.append(FFMPEG_PACKAGE)
    return [req for req in reqs if _package_name(req) not in REPLACED_PACKAGES]


def _package_name(req):
    return re.match(r"[A-Za-z0-9._-]+", req).group().lower().replace("_", "-")


def _marker():
    return os.path.join(_venv_dir(), "requirements.json")


def _installed_reqs():
    """{integration: its requirements} of the environment"""
    if not os.path.isfile(python_path()):
        return {}
    try:
        with open(_marker(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _write_marker(reqs):
    write_file(_marker(), json.dumps(reqs))


def _packages():
    """Installed libraries with their versions"""
    path = os.path.join(_venv_dir(), "lib", "python*", "site-packages", "*.dist-info")
    return set(glob.glob(path))


async def install(domain, progress):
    """Makes the integration ready to start, quick if nothing is missing.
    progress: async function, called with downloading or installing.
    Returns True if a library changed which a running process may use."""
    async with _lock:
        pins = await _install_src(domain, progress)
        return await _install_libraries(domain, pins, progress)


async def _install_libraries(domain, pins, progress):
    installed = await utils.run_blocking(functools.partial(_installed_reqs))
    # a new version of Home Assistant may not have all of them any more
    names = {domain, *filter(is_offered, installed)}
    # together with the others, so that uv finds versions which fit all
    wanted = {
        name: await utils.run_blocking(functools.partial(_requirements, name, pins))
        for name in names
    }
    if installed == wanted:
        return False
    uv = await utils.run_blocking(functools.partial(pkg_installer.find_uv))
    if uv is None:
        raise InstallError(
            "uv is missing, integrations of Home Assistant need fhempy with uv"
        )
    await progress("installing")
    await utils.run_blocking(
        functools.partial(os.makedirs, config_dir(), 0o700, exist_ok=True)
    )
    if not installed:
        await _run([uv, "venv", "--quiet", "--clear", "--python", PYTHON, _venv_dir()])
    before = await utils.run_blocking(functools.partial(_packages))
    constraints = os.path.join(src_dir(), "homeassistant", "package_constraints.txt")
    await _run(
        [uv, "pip", "install", "--quiet", "--python", python_path()]
        + pkg_installer.UV_COMPILE_ARGS
        + ["--constraint", constraints]
        + sorted({req for reqs in wanted.values() for req in reqs})
        + pkg_installer.uv_index_args()
    )
    await _compile()
    await utils.run_blocking(functools.partial(_write_marker, wanted))
    after = await utils.run_blocking(functools.partial(_packages))
    return bool(before - after)
