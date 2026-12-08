import asyncio
import json
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.getting_started import first_start, steps
from fhempy.lib.getting_started.getting_started import getting_started

logger = logging.getLogger(__name__)


class FakeFhem:
    def __init__(self):
        self.lang = ""
        self.types = {"getting_started": "fhempy_start", "autodiscovery": "fhempy_discovery"}
        self.commands = []

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if "types =>" in cmd:
            return json.dumps({"lang": self.lang, "types": self.types})
        if "global language" in cmd:
            self.lang = cmd.split("global language ")[1][:2]
            return ""
        return ""


def test_status():
    info = {"lang": "", "types": {"doctor": "doc", "timeline": "tl"}}
    items = steps.status(steps.STEPS, info, {"backup"})
    by_id = {i["id"]: i for i in items}
    assert by_id["doctor"] == {
        "id": "doctor",
        "icon": "🩺",
        "module": "doctor",
        "device": "doc",
        "done": True,
        "skipped": False,
    }
    assert not by_id["language"]["done"]
    assert by_id["backup"]["skipped"]
    assert steps.summary(items) == (3, 8)
    # all steps have texts in both languages
    for step in steps.STEPS:
        assert len(step["DE"]) == 2 and len(step["EN"]) == 2


@pytest.mark.asyncio
async def test_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("fhempy_start", None)
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    events = mocker.patch.object(
        fhem, "setEventDevices", mocker.AsyncMock(return_value=True)
    )
    module = getting_started(logger)
    hash = {"NAME": "fhempy_start", "FHEMPYTYPE": "getting_started"}
    await module.Define(hash, ["fhempy_start", "fhempy", "getting_started"], {})
    for _ in range(100):
        if "state" in mock_fhem.readings["fhempy_start"]:
            break
        await asyncio.sleep(0.02)
    assert events.call_args[0][1] == ["global"]
    assert mock_fhem.readings["fhempy_start"]["state"] == "1/8 done"

    status = json.loads(await module.get_status(hash, {}))
    assert status["lang"] == "EN" and status["handled"] == 1
    discovery = [s for s in status["steps"] if s["id"] == "discovery"][0]
    assert discovery["done"] and discovery["device"] == "fhempy_discovery"
    assert discovery["title"] == "Find devices"

    assert await module.set_language(hash, {"language": "DE"}) == ""
    status = json.loads(await module.get_status(hash, {}))
    assert status["lang"] == "DE"
    assert status["steps"][0]["title"] == "Sprache wählen" and status["steps"][0]["done"]

    await module.set_skip(hash, {"step": "backup"})
    assert "unknown step" in await module.set_skip(hash, {"step": "nope"})
    assert mock_fhem.readings["fhempy_start"]["state"] == "3/8 done"
    assert "backup" not in mock_fhem.readings["fhempy_start"]["open_steps"]

    # skipped steps survive a restart
    again = getting_started(logger)
    again.hash = hash
    again.load()
    assert again.skipped == {"backup"}
    await module.set_unskip(hash, {"step": "backup"})
    assert mock_fhem.readings["fhempy_start"]["state"] == "2/8 done"

    # all modules there: done
    fake.types.update(
        {m: m for m in ("home_organizer", "dashboard", "notifications", "doctor", "timeline", "github_backup")}
    )
    module.handle_global("global", "", "DEFINED timeline")
    await asyncio.sleep(0)
    await module.refresh()
    assert mock_fhem.readings["fhempy_start"]["state"] == "done"
    assert mock_fhem.readings["fhempy_start"]["open_steps"] == "none"
    await module.Undefine(hash)


def test_defined_only_on_new_installations():
    cmd = first_start.define_command()
    # once (key value), not if there are fhempy devices of the user
    assert 'getKeyValue("fhempy_getting_started_defined")' in cmd
    assert "!~ /^(autodiscovery|" in cmd
    assert 'CommandDefine(undef, "fhempy_start fhempy getting_started")' in cmd
