"""Integrations from GitHub: which version is taken and what is refused"""

import io
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from urllib.parse import quote

import pytest
from yarl import URL

from fhempy.lib.ha_integration import custom, installer, needs
from fhempy.lib.ha_integration import ha_integration as module
from fhempy.lib.ha_integration.download import InstallError, NotPossible

REPO = "owner/ha-pump"
MANIFEST = {
    "domain": "pump",
    "name": "Pump",
    "version": "1.0",
    "config_flow": True,
    "requirements": ["pumplib==1", "--index-url=http://evil"],
}


def archive(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as result:
        for name, content in files.items():
            result.writestr(name, content)
    return data.getvalue()


def source(manifest=None, top="ha-pump-HEAD/custom_components/pump/", **files):
    text = json.dumps({**MANIFEST, **(manifest or {})})
    files = {"manifest.json": text, "sensor.py": "", **files}
    return archive({top + name: content for name, content in files.items()})


class Response:
    def __init__(self, url, body):
        self.url, self.body = URL(url), body
        self.status = 404 if body is None else 200
        self.content = self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    def raise_for_status(self):
        if self.status != 200:
            raise OSError("404")

    async def read(self, size):
        return self.body[:size]

    async def iter_chunked(self, size):
        yield self.body


class GitHub:
    """Session which only knows the addresses in pages"""

    def __init__(self):
        self.pages = {}
        self.asked = []
        self.release("")

    def release(self, tag):
        page = f"tag/{tag}" if tag else ""
        self.latest = f"{custom.GITHUB}/{REPO}/releases/{page}"

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    def get(self, url):
        self.asked.append(url)
        if url == f"{custom.GITHUB}/{REPO}/releases/latest":
            return Response(self.latest, b"")
        return Response(url, self.pages.get(url))


def write(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("{}")


def names(*path):
    """Files and folders in a folder of .fhempy/ha"""
    folder = Path(*path)
    return {entry.name for entry in folder.iterdir()} if folder.exists() else set()


@pytest.fixture
def github(tmp_path, monkeypatch, mocker):
    monkeypatch.chdir(tmp_path)
    session = GitHub()
    mocker.patch.object(installer, "new_session", lambda: session)
    session.used = {"needs": [], "missing": [], "dependencies": [], "ffmpeg": False}
    session.failing = False

    async def run(args):
        if needs.__file__ in args:
            return json.dumps(session.used)
        if args[1] == "venv":
            write(installer.python_path())
        elif session.failing and "pip" in args:
            raise InstallError("no connection")
        return ""

    async def provide_wheel(progress):
        """not needed"""

    async def install_src(domain, progress):
        return ["aiohttp"]

    mocker.patch.object(installer, "_run", run)
    mocker.patch.object(installer, "_provide_wheel", provide_wheel)
    mocker.patch.object(installer, "_install_src", install_src)
    mocker.patch.object(installer.pkg_installer, "find_uv", return_value="uv")
    return session


async def progress(phase):
    """not needed"""


def install(**kwargs):
    return installer.install("pump", progress, REPO, **kwargs)


HEAD = f"{custom.ARCHIVE}/{REPO}/zip/HEAD"


@pytest.mark.asyncio
async def test_default_branch_without_releases(github):
    github.pages[HEAD] = source()
    assert await install() == installer.CODE
    info = installer.from_github()["pump"]
    assert (info["title"], info["version"]) == ("Pump", "1.0")
    assert info["path"] == "custom_components/pump/"
    assert names(installer.config_dir(), "custom_components") == {"pump"}
    assert installer.is_offered("pump")
    # a newer version there
    manifest = f"{custom.RAW}/{REPO}/HEAD/custom_components/pump/manifest.json"
    github.pages[manifest] = b'{"version": "1.1"}'
    assert await installer.newest_version("pump", REPO) == "1.1"
    # after a restart nothing is asked
    github.asked.clear()
    installer._read_from_github.cache_clear()
    assert not await install()
    assert not github.asked
    # uv must not take a requirement as an option
    assert installer._requirements("pump", ["aiohttp"]) == ["aiohttp", "pumplib==1"]
    await installer.uninstall("pump", False)
    assert not installer.info("pump")
    assert not names(installer.base_dir())


@pytest.mark.asyncio
async def test_file_of_a_release(github):
    github.release("v2/beta")
    raw = f"{custom.RAW}/{REPO}/refs/tags/v2/beta/hacs.json"
    github.pages[raw] = b'{"zip_release": true, "filename": "pump.zip"}'
    url = f"{custom.GITHUB}/{REPO}/releases/download/v2/beta/pump.zip"
    github.pages[url] = source(top="")
    await install()
    assert installer.info("pump")["version"] == "v2/beta"
    assert installer.info("pump")["path"] == ""


@pytest.mark.asyncio
async def test_release_file_stays_in_the_repository(github):
    github.release("v1")
    raw = f"{custom.RAW}/{REPO}/refs/tags/v1/hacs.json"
    name = b"../../../../../other/repo/releases/download/v1/x.zip"
    github.pages[raw] = b'{"zip_release": true, "filename": "' + name + b'"}'
    asked = f"{custom.GITHUB}/{REPO}/releases/download/v1/{quote(name, safe='')}"
    github.pages[asked] = source(top="")
    await install()
    assert installer.info("pump")["version"] == "v1"


@pytest.mark.asyncio
async def test_update(github):
    github.release("v1")
    tag = f"{custom.ARCHIVE}/{REPO}/zip/refs/tags/"
    github.pages[f"{tag}v1"] = source(**{"old.py": ""})
    await install()
    folder = installer._github_dir("pump")
    assert not await install(update=True)
    github.release("v2")
    assert await installer.newest_version("pump", REPO) == "v2"
    # not looked for without the user
    assert not await install()
    # libraries which can't be installed: the last version stays
    github.pages[f"{tag}v2"] = source({"requirements": ["pumplib==2"]})
    github.failing = True
    with pytest.raises(InstallError):
        await install(update=True)
    assert installer.info("pump")["version"] == "v1"
    assert "old.py" in names(folder)
    github.failing = False
    assert await install(update=True)
    assert installer.info("pump")["version"] == "v2"
    assert "old.py" not in names(folder)
    assert not names(installer._backup_dir("pump"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "manifest, used, reason",
    [
        ({"config_flow": False}, {}, "yaml"),
        ({"integration_type": "helper"}, {}, "helper"),
        ({"version": None}, {}, "invalid"),
        ({"domain": "other"}, {}, "no_integration"),
        ({}, {"dependencies": ["webhook"]}, "web"),
        ({}, {"dependencies": ["application_credentials"]}, "login"),
        ({}, {"needs": ["bluetooth"]}, "bluetooth"),
        ({"bluetooth": [{"connectable": False}]}, {"needs": ["bluetooth"]}, None),
        ({}, {"missing": ["frontend", "lovelace"]}, "part"),
    ],
)
async def test_what_cannot_run(github, manifest, used, reason):
    github.pages[HEAD] = source(manifest)
    github.used.update(used)
    if reason is None:
        write(f"{installer.src_dir()}/homeassistant/components/bluetooth/manifest.json")
        await install()
        assert installer.uses_bluetooth("pump")
        return
    with pytest.raises(NotPossible) as err:
        await install()
    assert err.value.reason == reason
    assert not installer.info("pump")
    # nothing of it stays
    assert not any(name.startswith("new-") for name in names(installer.base_dir()))
    texts = module_js().split("why: {")[1].split("remove_device")[0]
    assert f"{reason}: [" in texts


def module_js():
    root = Path(__file__).resolve().parents[7]
    return (root / "www/fhempy/ha_integration.js").read_text("utf-8")


@pytest.mark.asyncio
async def test_newer_home_assistant(github):
    hacs = f"{custom.RAW}/{REPO}/HEAD/hacs.json"
    github.pages[HEAD] = source()
    github.pages[hacs] = b'{"homeassistant": "2099.1.0"}'
    with pytest.raises(NotPossible) as err:
        await install()
    assert (err.value.reason, err.value.detail) == ("version", "2099.1.0")
    github.pages[hacs] = b'{"homeassistant": "2024.1.0b2"}'
    assert await install()


@pytest.mark.asyncio
async def test_home_assistant_wins_over_github(github, mocker):
    """An integration from GitHub with other libraries doesn't stop the others"""
    github.pages[HEAD] = source()
    await install()
    run = installer._run

    async def conflict(args):
        if "pip" in args and "pumplib==1" in args:
            raise NotPossible("No solution found", "libraries")
        return await run(args)

    mocker.patch.object(installer, "_run", conflict)
    mocker.patch.object(
        installer,
        "_requirements",
        lambda name, pins: ["pumplib==1"] if name == "pump" else ["lib"],
    )
    await installer.install("wled", progress)
    assert list(installer._installed_reqs()) == ["wled"]


def test_only_its_own_files_are_unpacked(tmp_path):
    path = tmp_path / "x.zip"
    top = "ha-pump-HEAD/"
    files = {
        "custom_components/pump/manifest.json": json.dumps(MANIFEST),
        "custom_components/pump/lib/api.py": "x",
        "custom_components/pump/../../evil.py": "x",
        "custom_components/other/sensor.py": "x",
        "docs/manual.pdf": "x",
    }
    path.write_bytes(archive({top + name: text for name, text in files.items()}))
    with zipfile.ZipFile(path, "a") as result:
        link = zipfile.ZipInfo(top + "custom_components/pump/link")
        link.external_attr = 0o120777 << 16
        result.writestr(link, "/etc/passwd")
    target = tmp_path / "a" / "b" / "pump"
    assert custom.unpack(path, "pump", target) == "custom_components/pump/"
    found = {str(f.relative_to(tmp_path)) for f in tmp_path.rglob("*") if f.is_file()}
    assert found == {"x.zip", "a/b/pump/manifest.json", "a/b/pump/lib/api.py"}


@pytest.mark.parametrize(
    "args, ok",
    [
        (["pump", REPO], True),
        (["pump", "owner/.."], False),
        (["pump", "owner/a/b"], False),
        (["../x", REPO], False),
        (["config", REPO], False),
        # its integration may be defined later
        (["pump", "abc"], True),
        (["pump"], False),
    ],
)
def test_define_arguments(args, ok, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = ["ha", "fhempy", "ha_integration", *args]
    assert (module.ha_integration.validate_define(args, {}) is None) == ok
    if ok:
        part = module.Hub if "/" in args[4] else module.Device
        fake = type("Module", (), {"logger": None})()
        assert isinstance(module.create_part(fake, args), part)


def test_used_parts_are_found(tmp_path):
    """needs.py, only the start of the files counts"""
    folder = tmp_path / "pump"
    (folder / "api").mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps(MANIFEST))
    (folder / "__init__.py").write_text(
        "from custom_components.pump.api import client\n"
        "def later():\n    from homeassistant.components.lovelace import x\n"
    )
    (folder / "api" / "__init__.py").write_text("")
    (folder / "api" / "client.py").write_text(
        "from ..const import X\nfrom homeassistant.components import mqtt, sensor\n"
    )
    (folder / "const.py").write_text(
        "from homeassistant.components.frontend import add\n"
    )
    (folder / "unused.py").write_text("from homeassistant.components.hue import x\n")
    wheel = tmp_path / "ha.whl"
    parts = "homeassistant/components/"
    wheel.write_bytes(
        archive(
            {
                f"{parts}mqtt/manifest.json": '{"config_flow": true}',
                f"{parts}mqtt/__init__.py": "",
                # only for Home Assistant itself
                f"{parts}frontend/manifest.json": "{}",
            }
        )
    )
    result = subprocess.run(
        [sys.executable, "-I", needs.__file__, wheel, folder, "sensor,switch"],
        capture_output=True,
        text=True,
        check=True,
    )
    result = json.loads(result.stdout)
    assert result["needs"] == ["mqtt"]
    assert result["missing"] == ["frontend"]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_links_in_the_module_installer():
    root = Path(__file__).resolve().parents[7]
    source = (root / "www/fhempy/modules.js").read_text("utf-8")
    code = "function ghRepo" + source.split("function ghRepo")[1].split("\n  }\n")[0]
    links = {
        "https://github.com/owner/ha-pump": REPO,
        " github.com/owner/ha-pump.git ": REPO,
        "https://github.com/owner/ha-pump/tree/main?x=1#readme": REPO,
        "https://my.home-assistant.io/redirect/hacs_repository/"
        "?owner=owner&repository=ha-pump&category=integration": REPO,
        "https://gitlab.com/owner/ha-pump": "",
        "https://github.com/owner": "",
        "https://github.com/owner/..": "",
        "wled": "",
    }
    script = (
        f"{code}}}\nconsole.log(JSON.stringify({json.dumps(list(links))}.map(ghRepo)))"
    )
    result = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, check=True
    )
    assert json.loads(result.stdout) == list(links.values())
