"""Downloads what an integration needs, everything below .fhempy/ha.

- src-<version>: files of the official Home Assistant package on PyPI, only
  the interface, the entity platforms and the integrations of catalog.json.
  The version is fixed, it is the one fhempy was tested with.
- <domain>/venv: Python environment with the libraries of the integration, in
  the versions Home Assistant uses. Home Assistant needs a newer Python than
  fhempy, uv downloads it if the system doesn't have it.
"""

import asyncio
import functools
import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile

import aiohttp

from .. import pkg_installer, utils
from ..core import low_priority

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
    "typing-extensions",
    "ulid-transform",
    "yarl",
)
ENTITY_PLATFORMS = (
    "alarm_control_panel",
    "binary_sensor",
    "button",
    "climate",
    "cover",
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


class InstallError(Exception):
    """The text is for the user."""


@functools.cache
def catalog():
    """{domain: {"title": ...}} of the integrations fhempy was tested with"""
    path = os.path.join(os.path.dirname(__file__), "catalog.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def base_dir():
    return os.path.join(os.getcwd(), ".fhempy", "ha")


def src_dir():
    return os.path.join(base_dir(), f"src-{HA_VERSION}")


def domain_dir(domain):
    return os.path.join(base_dir(), domain)


def python_path(domain):
    return os.path.join(domain_dir(domain), "venv", "bin", "python")


def _wanted(name, domains):
    if _CORE_FILES.match(name):
        return True
    parts = name.split("/")
    return (
        len(parts) > 3
        and parts[:2] == ["homeassistant", "components"]
        and parts[2] in domains
        # translations: the languages of the dialogs
        and (parts[3] != "translations" or parts[-1] in ("de.json", "en.json"))
    )


def _extract(wheel, target, domains):
    """The needed files of the wheel, complete or not at all"""
    tmp = target + ".tmp"
    pins = []
    shutil.rmtree(tmp, ignore_errors=True)
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            if ".." not in name.split("/") and _wanted(name, domains):
                archive.extract(name, tmp)
            elif name.endswith(".dist-info/METADATA"):
                pins = _pins(archive.read(name).decode("utf-8"))
        with open(os.path.join(tmp, "installed.json"), "w", encoding="utf-8") as f:
            json.dump({"domains": sorted(domains), "pins": pins}, f)
    shutil.rmtree(target, ignore_errors=True)
    os.replace(tmp, target)


def _pins(metadata):
    """Requirements of Home Assistant for the libraries of the kernel"""
    pins = []
    for req in re.findall(r"^Requires-Dist: (.+)$", metadata, re.MULTILINE):
        name = re.match(r"[A-Za-z0-9._-]+", req).group().lower().replace("_", "-")
        if name in BASE_PACKAGES:
            pins.append(req)
    return pins


def _installed_info():
    try:
        with open(os.path.join(src_dir(), "installed.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _remove_old_versions():
    for entry in os.listdir(base_dir()):
        if entry.startswith("src-") and entry != os.path.basename(src_dir()):
            shutil.rmtree(os.path.join(base_dir(), entry), ignore_errors=True)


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


_src_lock = asyncio.Lock()


async def install_src(progress):
    """Files of Home Assistant, shared by all integrations"""
    async with _src_lock:
        domains = set(ENTITY_PLATFORMS) | set(catalog())
        info = await utils.run_blocking(functools.partial(_installed_info))
        if set(info.get("domains", ())) == domains:
            return info
        await progress("downloading")
        await utils.run_blocking(
            functools.partial(os.makedirs, base_dir(), exist_ok=True)
        )
        fd, wheel = tempfile.mkstemp(dir=base_dir(), suffix=".whl")
        os.close(fd)
        try:
            digest = await _download(WHEEL_URL, wheel)
            if digest != WHEEL_SHA256:
                raise InstallError("Download of Home Assistant is damaged")
            await utils.run_blocking(
                functools.partial(_extract, wheel, src_dir(), domains)
            )
            await utils.run_blocking(functools.partial(_remove_old_versions))
        except (OSError, aiohttp.ClientError, asyncio.TimeoutError) as err:
            text = utils.describe_exception(err)
            raise InstallError(f"Download of Home Assistant failed: {text}") from err
        finally:
            await utils.run_blocking(functools.partial(_remove, wheel))
        return await utils.run_blocking(functools.partial(_installed_info))


def _remove(path):
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def uninstall(domain):
    """Everything of the integration, also its settings and logins"""
    shutil.rmtree(domain_dir(domain), ignore_errors=True)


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


def _requirements(domain, pins):
    path = os.path.join(
        src_dir(), "homeassistant", "components", domain, "manifest.json"
    )
    with open(path, encoding="utf-8") as f:
        return list(pins) + json.load(f).get("requirements", [])


def _marker(domain):
    return os.path.join(domain_dir(domain), "requirements.json")


def _is_installed(domain, reqs):
    if not os.path.isfile(python_path(domain)):
        return False
    try:
        with open(_marker(domain), encoding="utf-8") as f:
            return json.load(f) == reqs
    except (OSError, ValueError):
        return False


def _write_marker(domain, reqs):
    with open(_marker(domain), "w", encoding="utf-8") as f:
        json.dump(reqs, f)


async def install(domain, progress):
    """Makes the integration ready to start, quick if nothing is missing.
    progress: async function, called with downloading or installing"""
    info = await install_src(progress)
    reqs = await utils.run_blocking(
        functools.partial(_requirements, domain, info["pins"])
    )
    if await utils.run_blocking(functools.partial(_is_installed, domain, reqs)):
        return
    uv = await utils.run_blocking(functools.partial(pkg_installer.find_uv))
    if uv is None:
        raise InstallError(
            "uv is missing, integrations of Home Assistant need fhempy with uv"
        )
    await progress("installing")
    # settings and logins of the integration
    await utils.run_blocking(
        functools.partial(
            os.makedirs, os.path.join(domain_dir(domain), "config"), 0o700, True
        )
    )
    venv = os.path.join(domain_dir(domain), "venv")
    await _run([uv, "venv", "--quiet", "--clear", "--python", PYTHON, venv])
    constraints = os.path.join(src_dir(), "homeassistant", "package_constraints.txt")
    await _run(
        [uv, "pip", "install", "--quiet", "--python", python_path(domain)]
        + pkg_installer.UV_COMPILE_ARGS
        + ["--constraint", constraints]
        + reqs
        + pkg_installer.uv_index_args()
    )
    await utils.run_blocking(functools.partial(_write_marker, domain, reqs))
