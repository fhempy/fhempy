"""Downloads what the integrations need, everything below .fhempy/ha.

- homeassistant-<version>.whl: the official Home Assistant package of PyPI. The
  version is fixed, catalog.json (tools/ha_catalog.py) belongs to it.
- src-<version>: files of this package, only the interface, the entity platforms
  and the added integrations.
- venv: Python environment with the libraries of all added integrations, in the
  versions Home Assistant uses. Home Assistant needs a newer Python than fhempy,
  uv downloads it if the system doesn't have it.
- config: settings and logins, written by Home Assistant's code. Its folder
  custom_components has the integrations from GitHub, see custom.py.
- custom.json: what is known about the integrations from GitHub, like catalog.json.
- <domain>: what fhempy itself remembers about an integration.
"""

import asyncio
import functools
import glob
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
from . import custom, needs
from .download import InstallError, NotPossible, download, failed, new_session

HA_VERSION = "2026.12.3"
WHEEL_URL = (
    "https://files.pythonhosted.org/packages/16/c1/"
    "2c18635e328b4442e3464d5f8742c538c4180c99e90e22082dc2e6d5f881/"
    f"homeassistant-{HA_VERSION}-py3-none-any.whl"
)
WHEEL_SHA256 = "6c9b658bf847d2cc667052f1cb2009389d2e1892a47cacf60ff1653b06aec28a"
# patch release Home Assistant asks for
PYTHON = ">=3.14.2,<3.15"
INSTALL_TIMEOUT = 3600

# libraries of the kernel, in the versions of Home Assistant
BASE_PACKAGES = (
    "aiohttp",
    "aiozoneinfo",
    "annotatedyaml",
    # the sun, also day or night of the weather
    "astral",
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
# A complete Home Assistant always has them, here they only come with the part or
# integration which uses them: its manifest or library doesn't mention them.
PART_PACKAGES = {
    "acmeda": ("async-timeout",),
    "airnow": ("python-dateutil",),
    "airtouch4": ("numpy",),
    "apcupsd": ("python-dateutil",),
    "bluetooth": ("home-assistant-bluetooth", "lru-dict"),
    "bryant_evolution": ("aiofiles",),
    "camera": ("pillow", "webrtc-models"),
    "centriconnect": ("async-timeout", "backoff"),
    "directv": ("async-timeout",),
    "hisense_aehw4a1": ("ifaddr",),
    "motioneye": ("jinja2",),
    "mutesync": ("async-timeout",),
    "osoenergy": ("numpy",),
    "progettihwsw": ("async-timeout",),
    "prosegur": ("aiofiles",),
    "ps4": ("async-timeout",),
    "sensoterra": ("pyjwt",),
    "snoo": ("pyjwt",),
    "squeezebox": ("lru-dict",),
    "srp_energy": ("python-dateutil",),
    "switchbee": ("async-timeout",),
    "syncthing": ("deprecated",),
    "tami4": ("audioop-lts", "standard-aifc"),
    "tautulli": ("async-timeout",),
    "tuya": ("cryptography",),
    "uhoo": ("aiodns",),
    "weatherkit": ("async-timeout",),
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


# what install() changed
LIBRARIES = "libraries"
CODE = "code"

# one integration after the other
_lock = asyncio.Lock()


@functools.cache
def catalog():
    """All integrations of Home Assistant with a setup dialog:
    {domain: {"title": ..., "tested": True, "needs": other integrations it uses,
    "ffmpeg": True, "recordings": True, "blocked": why it can't run here}}"""
    path = os.path.join(os.path.dirname(__file__), "catalog.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=1)
def _read_from_github(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def from_github():
    """The installed integrations from GitHub, like catalog():
    {domain: {..., "repo": "owner/name", "version": ..., "path": folder in the
    repository, "ha": version of Home Assistant "needs" belongs to}}"""
    return _read_from_github(_github_path())


def _github_path():
    return os.path.join(base_dir(), "custom.json")


def _save_from_github():
    write_file(_github_path(), json.dumps(from_github(), ensure_ascii=False, indent=1))


def info(domain):
    """What is known about an integration, {} if it isn't installed yet"""
    return from_github().get(domain) or catalog().get(domain, {})


def title(domain):
    return info(domain).get("title", domain)


def is_offered(domain):
    return bool(info(domain)) and "blocked" not in info(domain)


def uses_bluetooth(domain):
    return "bluetooth" in info(domain).get("needs", ())


def _with_needs(domain):
    """The integrations of Home Assistant whose files it uses"""
    own = () if domain in from_github() else (domain,)
    return {*own, *info(domain).get("needs", ())}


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


def _github_dir(domain):
    """Home Assistant looks for them there"""
    return os.path.join(config_dir(), "custom_components", domain)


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


async def _install_src(domain, progress):
    """Files of Home Assistant, returns its requirements for the kernel"""
    installed = await utils.run_blocking(functools.partial(_installed_reqs))
    # device_tracker works with zones, cameras come with their integrations
    domains = {*ENTITY_PLATFORMS, "zone"} - {"camera"}
    for name in {domain, *filter(is_offered, installed)}:
        domains |= _with_needs(name)
    info = await utils.run_blocking(functools.partial(_installed_info, src_dir()))
    # an update of fhempy may need further libraries
    known = {_package_name(pin) for pin in info.get("pins", ())}
    if domains <= set(info.get("domains", ())) and known >= set(BASE_PACKAGES):
        return info["pins"]
    await _provide_wheel(progress)
    try:
        await utils.run_blocking(
            functools.partial(_extract, _wheel_path(), src_dir(), domains)
        )
    except zipfile.BadZipFile:
        await utils.run_blocking(functools.partial(_remove, _wheel_path()))
        raise InstallError("Download of Home Assistant is damaged") from None
    info = await utils.run_blocking(functools.partial(_installed_info, src_dir()))
    return info["pins"]


async def _provide_wheel(progress):
    if not await utils.run_blocking(functools.partial(os.path.isfile, _wheel_path())):
        await progress("downloading")
        await _download_wheel()


def _new_wheel_file():
    os.makedirs(base_dir(), exist_ok=True)
    fd, path = tempfile.mkstemp(dir=base_dir(), suffix=".whl")
    os.close(fd)
    return path


async def _download_wheel():
    tmp = await utils.run_blocking(functools.partial(_new_wheel_file))
    try:
        async with new_session() as session:
            if await download(session, WHEEL_URL, tmp) != WHEEL_SHA256:
                raise InstallError("Download of Home Assistant is damaged")
        await utils.run_blocking(functools.partial(os.replace, tmp, _wheel_path()))
        await utils.run_blocking(functools.partial(_remove_old_versions))
    except (OSError, aiohttp.ClientError) as err:
        raise failed("Home Assistant", err) from err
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
    _remove_from_github(domain)
    reqs = _installed_reqs()
    reqs.pop(domain, None)
    if reqs:
        if not running:
            _remove_entries(domain)
        _remove_files(domain)
        _write_marker(reqs)
        return
    shutil.rmtree(base_dir(), ignore_errors=True)


def _remove_from_github(domain):
    if from_github().pop(domain, None) is not None:
        _save_from_github()
        shutil.rmtree(_github_dir(domain), ignore_errors=True)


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
    """Returns what the command prints"""
    try:
        returncode, stdout, stderr = await asyncio.wait_for(
            low_priority.run_async(args, low_priority.environ(None)), INSTALL_TIMEOUT
        )
    except asyncio.TimeoutError:
        raise InstallError(f"uv {args[1]} took too long") from None
    except low_priority.OutOfMemory as err:
        raise InstallError(f"Installation {err}") from None
    if returncode != 0:
        text = stderr.decode("utf-8", "replace").strip()[-2000:]
        if "No solution found" in text:
            raise NotPossible(text, "libraries", text)
        raise InstallError(text)
    return stdout.decode("utf-8", "replace")


async def _compile():
    """Like uv does it with the libraries. Otherwise the running process does it,
    and keeps the memory it took."""
    folders = [src_dir(), *map(_github_dir, from_github())]
    try:
        await _run([python_path(), "-m", "compileall", "-q", *folders])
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
    if domain in from_github():
        reqs += custom.requirements(_github_dir(domain))
    if info(domain).get("ffmpeg") and shutil.which("ffmpeg") is None:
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


async def install(domain, progress, repo=None, update=False):
    """Makes the integration ready to start, quick if nothing is missing.
    progress: async function, called with downloading or installing. repo: owner/name
    on GitHub, None for an integration of Home Assistant. update: looks for a new
    version there.
    Returns what changed and may be used by the running process: LIBRARIES, CODE of
    the integration, or an empty string."""
    async with _lock:
        undo = None
        if repo is None:
            await utils.run_blocking(functools.partial(_remove_from_github, domain))
        else:
            undo = await _install_from_github(domain, repo, update, progress)
        try:
            pins = await _install_src(domain, progress)
            changed = await _install_libraries(domain, pins, progress)
        except InstallError:
            if undo is not None:
                await utils.run_blocking(undo)
            raise
        if undo is not None:
            await utils.run_blocking(
                functools.partial(shutil.rmtree, _backup_dir(domain), True)
            )
        if changed:
            return LIBRARIES
        return CODE if undo is not None else ""


async def newest_version(domain, repo):
    """of an integration from GitHub, None if GitHub doesn't answer"""
    # Home Assistant only finds folders with the name of the integration
    nested = info(domain).get("path")
    folder = f"custom_components/{domain}/" if nested else ""
    try:
        async with new_session() as session:
            return await custom.newest_version(session, repo, folder)
    except (InstallError, OSError, aiohttp.ClientError):
        return None


async def _install_from_github(domain, repo, update, progress):
    """Returns None if nothing changed, otherwise a function which brings the last
    version back"""
    old = from_github().get(domain)
    if old and old["repo"].lower() != repo.lower():
        old = None
    if old and not await utils.run_blocking(
        functools.partial(os.path.isdir, _github_dir(domain))
    ):
        old = None
    if old and update and await newest_version(domain, repo) in (None, old["version"]):
        update = False
    if old and not update and old["ha"] == HA_VERSION:
        return None
    await utils.run_blocking(functools.partial(os.makedirs, base_dir(), exist_ok=True))
    # on the same disk, so that the new files can be moved
    await utils.run_blocking(functools.partial(_remove_unfinished))
    folder = await utils.run_blocking(
        functools.partial(tempfile.mkdtemp, dir=base_dir(), prefix="new-")
    )
    try:
        target = os.path.join(folder, domain)
        if old and not update:
            # only Home Assistant is new
            source = functools.partial(shutil.copytree, _github_dir(domain), target)
            await utils.run_blocking(source)
            path, version = old["path"], old["version"]
        else:
            await progress("downloading")
            path, version = await _fetch(repo, domain, folder, target)
        new = await _check(domain, target, progress)
        new.update(repo=repo, path=path, version=version or new["version"])
        return await utils.run_blocking(
            functools.partial(_replace, domain, target, new)
        )
    finally:
        await utils.run_blocking(
            functools.partial(shutil.rmtree, folder, ignore_errors=True)
        )


def _remove_unfinished():
    for path in glob.glob(os.path.join(glob.escape(base_dir()), "new-*")):
        shutil.rmtree(path, ignore_errors=True)


async def _fetch(repo, domain, folder, target):
    archive = os.path.join(folder, "download.zip")
    try:
        async with new_session() as session:
            tag = await custom.fetch(session, repo, archive, HA_VERSION)
        path = await utils.run_blocking(
            functools.partial(custom.unpack, archive, domain, target)
        )
    except zipfile.BadZipFile:
        raise InstallError(f"Download of {repo} is damaged") from None
    except (OSError, aiohttp.ClientError) as err:
        raise failed(repo, err) from err
    return path, tag


async def _check(domain, folder, progress):
    """Raises NotPossible or returns the entry for custom.json"""
    manifest = await utils.run_blocking(functools.partial(custom.read_manifest, folder))
    await utils.run_blocking(
        functools.partial(custom.check, manifest, folder, ENTITY_PLATFORMS)
    )
    await _provide_wheel(progress)
    if not await utils.run_blocking(functools.partial(os.path.isfile, python_path())):
        await progress("installing")
        await _create_venv(await _find_uv())
    # not in fhempy: only the newer Python can read the code
    script = needs.__file__
    platforms = ",".join(ENTITY_PLATFORMS)
    try:
        used = json.loads(
            await _run([python_path(), "-I", script, _wheel_path(), folder, platforms])
        )
    except (InstallError, ValueError) as err:
        logging.getLogger(__name__).debug(f"Failed to read {domain}: {err}")
        raise NotPossible(
            f"The files of {domain} can't be read", "invalid", "files"
        ) from None
    custom.check_parts(manifest, used)
    new = {
        "title": str(manifest.get("name") or domain),
        "version": str(manifest["version"]),
        "ha": HA_VERSION,
        "needs": used["needs"],
    }
    if used["ffmpeg"]:
        new["ffmpeg"] = True
    return new


def _replace(domain, folder, new):
    """Returns the function which brings the last version back"""
    target, old = _github_dir(domain), from_github().get(domain)
    backup = _backup_dir(domain)
    os.makedirs(domain_dir(domain), exist_ok=True)
    os.makedirs(config_dir(), 0o700, exist_ok=True)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.rmtree(backup, ignore_errors=True)
    if os.path.isdir(target):
        os.replace(target, backup)
    os.replace(folder, target)
    from_github()[domain] = new
    _save_from_github()
    return functools.partial(_undo, domain, old)


def _undo(domain, old):
    # the first one stays, so that the next try needs no download
    if old and os.path.isdir(_backup_dir(domain)):
        shutil.rmtree(_github_dir(domain))
        os.replace(_backup_dir(domain), _github_dir(domain))
        from_github()[domain] = old
        _save_from_github()


def _backup_dir(domain):
    return os.path.join(domain_dir(domain), "last_version")


async def _find_uv():
    uv = await utils.run_blocking(functools.partial(pkg_installer.find_uv))
    if uv is None:
        raise InstallError(
            "uv is missing, integrations of Home Assistant need fhempy with uv"
        )
    return uv


async def _create_venv(uv):
    await _run([uv, "venv", "--quiet", "--clear", "--python", PYTHON, _venv_dir()])


async def _install_libraries(domain, pins, progress):
    installed = await utils.run_blocking(functools.partial(_installed_reqs))
    # a new version of Home Assistant may not have all of them any more
    names = {domain, *filter(is_offered, installed)}
    try:
        return await _install_together(names, installed, pins, progress)
    except InstallError:
        others = {name for name in names if name in from_github()} - {domain}
        if not others or domain in from_github():
            raise
        # one from GitHub must not stop the ones of Home Assistant
        return await _install_together(names - others, installed, pins, progress)


async def _install_together(names, installed, pins, progress):
    # together with the others, so that uv finds versions which fit all
    wanted = {
        name: await utils.run_blocking(functools.partial(_requirements, name, pins))
        for name in names
    }
    if installed == wanted:
        return False
    uv = await _find_uv()
    await progress("installing")
    await utils.run_blocking(
        functools.partial(os.makedirs, config_dir(), 0o700, exist_ok=True)
    )
    if not installed:
        await _create_venv(uv)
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
