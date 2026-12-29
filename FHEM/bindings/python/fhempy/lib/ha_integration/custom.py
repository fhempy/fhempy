"""Integrations from GitHub, written for Home Assistant and its HACS.

Like HACS it takes the newest release, or the default branch if there is none. The
addresses are the ones a browser uses: GitHub's API only allows 60 requests per hour.
"""

import json
import os
import re
import stat
import zipfile
from urllib.parse import quote

from . import needs
from .download import NotPossible, download

GITHUB = "https://github.com"
RAW = "https://raw.githubusercontent.com"
ARCHIVE = "https://codeload.github.com"
# whole repositories, some contain pictures and manuals
MAX_DOWNLOAD = 300 * 1024 * 1024
MAX_FILES = 5000
MAX_UNPACKED = 200 * 1024 * 1024
MAX_TEXT = 1024 * 1024

_REPO = re.compile(r"[A-Za-z0-9-]+/(?!\.{1,2}$)[A-Za-z0-9._-]+")
_DOMAIN = re.compile(r"[a-z0-9_]+")
# folders next to the ones of the integrations, see installer.py
_RESERVED = {"config", "venv", "pictures"}
_MANIFEST = re.compile(
    r"(?P<folder>(?:[^/]+/)?(?:custom_components/[^/]+/)?)manifest\.json"
)
_REQUIREMENT = re.compile(r"[A-Za-z0-9].*")


def is_repo(text):
    """owner/name"""
    return bool(_REPO.fullmatch(text))


def is_domain(text):
    return bool(_DOMAIN.fullmatch(text)) and text not in _RESERVED


async def _text(session, repo, ref, path):
    """A file of the repository, None if it doesn't exist"""
    async with session.get(f"{RAW}/{repo}/{quote(ref)}/{quote(path)}") as resp:
        if resp.status == 404:
            return None
        resp.raise_for_status()
        return (await resp.content.read(MAX_TEXT)).decode("utf-8", "replace")


async def _json(session, repo, ref, path):
    try:
        data = json.loads(await _text(session, repo, ref, path) or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


async def _release(session, repo):
    """Tag of the newest release, "" without releases"""
    async with session.get(f"{GITHUB}/{repo}/releases/latest") as resp:
        if resp.status == 404:
            raise NotPossible(f"{GITHUB}/{repo} doesn't exist", "not_found")
        resp.raise_for_status()
        # GitHub forwards to the release, or to the empty list of them
        return resp.url.path.partition("/releases/tag/")[2]


def _ref(tag):
    return f"refs/tags/{tag}" if tag else "HEAD"


async def newest_version(session, repo, folder):
    """folder: of the integration in the repository. None if it has no version"""
    if tag := await _release(session, repo):
        return tag
    manifest = await _json(session, repo, "HEAD", f"{folder}manifest.json")
    return str(manifest["version"]) if manifest.get("version") else None


async def fetch(session, repo, path, ha_version):
    """Stores the newest version as zip file, returns the tag of its release"""
    tag = await _release(session, repo)
    hacs = await _json(session, repo, _ref(tag), "hacs.json")
    needed = str(hacs.get("homeassistant") or "")
    if _numbers(needed) > _numbers(ha_version):
        raise NotPossible(
            f"{repo} needs Home Assistant {needed}, fhempy has the parts of "
            f"{ha_version}",
            "version",
            needed,
        )
    if tag and hacs.get("zip_release") and hacs.get("filename"):
        # only a name, it must not lead to another repository
        name = quote(str(hacs["filename"]), safe="")
        url = f"{GITHUB}/{repo}/releases/download/{quote(tag)}/{name}"
    else:
        url = f"{ARCHIVE}/{repo}/zip/{quote(_ref(tag))}"
    await download(session, url, path, MAX_DOWNLOAD)
    return tag


def _numbers(version):
    return [int(n) for n in re.findall(r"\d+", version)[:3]]


def unpack(archive_path, domain, target):
    """Files of the integration into target, returns its folder in the repository. A
    release may only contain the files of the integration."""
    with zipfile.ZipFile(archive_path) as archive:
        folder = _find(archive, domain)
        members = [
            info
            for info in archive.infolist()
            if info.filename.startswith(folder)
            and not info.is_dir()
            and not stat.S_ISLNK(info.external_attr >> 16)
        ]
        if len(members) > MAX_FILES or sum(m.file_size for m in members) > MAX_UNPACKED:
            raise NotPossible(f"{domain} is too big", "invalid", "too big")
        for info in members:
            parts = info.filename[len(folder) :].split("/")
            if ".." in parts or "" in parts or "\\" in info.filename:
                continue
            path = os.path.join(target, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                # reads at most file_size, which was checked above
                f.write(archive.read(info))
    # without the folder GitHub adds
    match = re.search(r"custom_components/[^/]+/$", folder)
    return match[0] if match else ""


def _find(archive, domain):
    for name in sorted(archive.namelist(), key=lambda n: (-n.count("/"), n)):
        match = _MANIFEST.fullmatch(name)
        if match is None or archive.getinfo(name).file_size > MAX_TEXT:
            continue
        try:
            manifest = json.loads(archive.read(name))
        except ValueError:
            continue
        if isinstance(manifest, dict) and manifest.get("domain") == domain:
            return match["folder"]
    raise NotPossible(
        f"The repository has no integration {domain}", "no_integration", domain
    )


def read_manifest(folder):
    with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as f:
        return json.load(f)


def requirements(folder):
    """Libraries, only names: uv would take a leading - as an option"""
    reqs = read_manifest(folder).get("requirements") or []
    return [str(req) for req in reqs if _REQUIREMENT.fullmatch(str(req))]


def check(manifest, folder, platforms):
    """What is known without the files of Home Assistant"""
    title = manifest.get("name") or manifest["domain"]
    if not manifest.get("config_flow"):
        raise NotPossible(
            f"{title} has no setup dialog, it is configured in files of Home Assistant",
            "yaml",
        )
    if manifest.get("integration_type") in needs.OTHER_TYPES:
        raise NotPossible(
            f"{title} only calculates with values in Home Assistant", "helper"
        )
    if not manifest.get("version"):
        raise NotPossible(
            f"{title} has no version in its manifest.json", "invalid", "version"
        )
    if not any(
        os.path.isfile(os.path.join(folder, f"{name}.py"))
        or os.path.isfile(os.path.join(folder, name, "__init__.py"))
        for name in platforms
    ):
        raise NotPossible(f"{title} has nothing FHEM can show or switch", "nothing")


def check_parts(manifest, used):
    """used: result of needs.py"""
    title = manifest.get("name") or manifest["domain"]
    parts = {*used["needs"], *used["dependencies"]} & set(needs.BLOCKED)
    # sensors which send by themselves, see bluetooth.py
    matchers = manifest.get("bluetooth") or []
    if matchers and all(m.get("connectable") is False for m in matchers):
        parts = {part for part in parts if needs.BLOCKED[part] != "bluetooth"}
    if parts:
        part = min(parts)
        raise NotPossible(
            f"{title} needs {part} of Home Assistant", needs.BLOCKED[part], part
        )
    if used["missing"]:
        names = ", ".join(used["missing"])
        raise NotPossible(f"{title} needs {names} of Home Assistant", "part", names)
