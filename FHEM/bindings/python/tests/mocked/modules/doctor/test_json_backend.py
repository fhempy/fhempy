import asyncio
import json
import logging
import sys

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.doctor import json_backend
from fhempy.lib.doctor.doctor import doctor

from .test_doctor import FakeFhem, assert_valid_perl

logger = logging.getLogger(__name__)


def test_no_finding_with_xs():
    assert json_backend.findings({"json_slow": []}, "DE") == []
    assert json_backend.findings({}, "DE") == []


def test_local_finding_offers_install():
    found = json_backend.findings(
        {"json_slow": ["fhempy_local"], "json_local": 1}, "DE"
    )
    assert len(found) == 1
    finding = found[0]
    assert finding["id"] == "json" and finding["level"] == "warning"
    assert "fhempy_local" in finding["detail"]
    assert finding["fixes"] == [{"fix": "json_xs", "label": "jsonXs"}]
    assert json_backend.PACKAGE in finding["help"]


def test_remote_finding_shows_command():
    finding = json_backend.findings({"json_slow": ["peer"], "json_local": 0}, "EN")[0]
    assert finding["fixes"] == []
    assert json_backend.MANUAL_COMMAND in finding["help"]


def test_running_and_failed_installation():
    data = {"json_slow": ["fhempy_local"], "json_local": 1}
    running = json_backend.findings(data, "EN", running=True)[0]
    assert running["fixes"] == [] and "Installing" in running["detail"]
    failed = json_backend.findings(data, "EN", error="it broke")[0]
    assert "it broke" in failed["detail"] and failed["fixes"]


def _which(found):
    return lambda tool: f"/usr/bin/{tool}" if tool in found else None


def test_install_command():
    as_root = json_backend.install_command(True, _which({"apt-get"}))
    assert as_root[:2] == ["apt-get", "install"]
    assert as_root[-1] == json_backend.PACKAGE
    with_sudo = json_backend.install_command(False, _which({"apt-get", "sudo"}))
    assert with_sudo[:2] == ["/usr/bin/sudo", "-n"]
    assert json_backend.install_command(False, _which({"apt-get"})) is None
    assert json_backend.install_command(True, _which({"sudo"})) is None


@pytest.mark.asyncio
async def test_install_reports_errors():
    assert await json_backend.install([sys.executable, "-c", "pass"]) == ""
    error = await json_backend.install(
        [sys.executable, "-c", "import sys; print('E: no root'); sys.exit(100)"]
    )
    assert error == "E: no root"
    assert await json_backend.install(["/nonexistent/apt-get"]) != ""


def test_reload_perl_is_valid():
    assert_valid_perl(json_backend.RELOAD_PERL)


class JsonFhem(FakeFhem):
    def __init__(self):
        super().__init__()
        self.backend = "JSON::Backend::PP"

    async def send(self, hash, cmd):
        if "structChangeHist" in cmd:
            assert_valid_perl(cmd)
            data = json.loads(await super().send(hash, cmd))
            data["json_slow"] = ["fhempy_local"] if "PP" in self.backend else []
            data["json_local"] = 1
            return json.dumps(data)
        if "CommandReload(undef, '10_BindingsIo')" in cmd:
            self.commands.append(cmd)
            self.backend = "Cpanel::JSON::XS"
            return "reload"
        if cmd == json_backend.BACKEND_PERL:
            return self.backend
        return await super().send(hash, cmd)


async def _defined_doctor(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(json_backend, "RELOAD_WAIT", 0)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("doc", None)
    mock_fhem.attributes["doc"] = {}
    fake = JsonFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    module = doctor(logger)
    hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    await module.Define(hash, ["doc", "fhempy", "doctor"], {})
    for _ in range(100):
        if module.checked:
            break
        await asyncio.sleep(0.05)
    return module, hash, fake


async def _ids(module, hash):
    return [
        f["id"] for f in json.loads(await module.get_findings(hash, {}))["findings"]
    ]


@pytest.mark.asyncio
async def test_install_and_reload(mocker, tmp_path, monkeypatch):
    module, hash, fake = await _defined_doctor(mocker, tmp_path, monkeypatch)
    assert "json" in await _ids(module, hash)

    done = asyncio.Event()

    async def install(command):
        await done.wait()
        return ""

    mocker.patch.object(json_backend, "install_command", return_value=["apt-get"])
    mocker.patch.object(json_backend, "install", install)
    # FHEM gets the answer right away, apt runs in the background
    assert await module.set_fix(hash, {"id": "json_xs"}) == ""
    assert module.json_xs_running
    done.set()
    for _ in range(100):
        if not module.json_xs_running:
            break
        await asyncio.sleep(0.02)
    assert not module.json_xs_running
    assert module.json_xs_error == ""
    assert any("CommandReload" in c for c in fake.commands)
    assert "json" not in await _ids(module, hash)
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_failed_install_is_shown(mocker, tmp_path, monkeypatch):
    module, hash, fake = await _defined_doctor(mocker, tmp_path, monkeypatch)
    mocker.patch.object(json_backend, "install_command", return_value=["apt-get"])
    mocker.patch.object(
        json_backend, "install", mocker.AsyncMock(return_value="sudo: a password")
    )
    assert await module.set_fix(hash, {"id": "json_xs"}) == ""
    for _ in range(100):
        if not module.json_xs_running:
            break
        await asyncio.sleep(0.02)
    findings = json.loads(await module.get_findings(hash, {}))["findings"]
    finding = next(f for f in findings if f["id"] == "json")
    assert "sudo: a password" in finding["detail"]
    assert not any("CommandReload" in c for c in fake.commands)
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_no_apt_answers_at_once(mocker, tmp_path, monkeypatch):
    module, hash, _ = await _defined_doctor(mocker, tmp_path, monkeypatch)
    mocker.patch.object(json_backend, "install_command", return_value=None)
    result = await module.set_fix(hash, {"id": "json_xs"})
    assert json_backend.PACKAGE in result
    assert not module.json_xs_running
    await module.Undefine(hash)
