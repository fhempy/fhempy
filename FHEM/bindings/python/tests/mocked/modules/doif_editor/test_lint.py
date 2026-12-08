import asyncio
import json
import logging

import pytest
from tests.utils import mock_fhem
from tests.utils import catalog_fake

from fhempy.lib import fhem
from fhempy.lib.doif_editor import lint
from fhempy.lib.doif_editor.doif_editor import doif_editor, encode

logger = logging.getLogger(__name__)

DEVICES = {
    "motion": {"readings": {"state", "battery"}, "sets": set()},
    "light": {"readings": {"state", "pct"}, "sets": {"on", "off", "pct"}},
}


def test_brackets():
    assert lint.brackets('([motion] eq "on") (set light on)') == []
    problems = lint.brackets('([motion] eq "on" (set light on)')
    assert [(p["line"], p["col"], p["msg"]) for p in problems] == [
        (1, 1, "“(” is not closed")
    ]
    problems = lint.brackets("([a] eq 1)\n  (set b on]", lang="DE")
    assert problems[0]["line"] == 2 and problems[0]["col"] == 12
    assert "passt nicht zu „(“ in Zeile 2" in problems[0]["msg"]
    assert lint.brackets(")")[0]["msg"] == "“)” closes nothing"
    # brackets in strings and comments don't count
    assert lint.brackets('## (comment\n([a] eq ")") (set b on)') == []
    assert lint.brackets('([a] eq "x) (set b on)')[0]["msg"] == "quote is not closed"
    # Perl: # comment, ' strings
    assert lint.brackets("my $x = ')'; # (\n", mode="perl") == []


def test_references():
    text = (
        '([motion] eq "on" and [motion:battery] < 10 and [lamp:state] eq "on"'
        " and [motion:batery] < 5 and [08:00] and [$SELF:x])\n"
        "(set light on, set light blink, set light dimm 5, set lamp on)"
    )
    problems = lint.check(text, DEVICES, self_name="di")
    found = [(p["line"], p["col"], p["level"], p["msg"]) for p in problems]
    assert found == [
        (1, 50, "warning", "device “lamp” doesn't exist"),
        (1, 82, "warning", "“motion” has no reading “batery”"),
        (2, 43, "warning", "“light” doesn't know the command “dimm”"),
        (2, 55, "warning", "device “lamp” doesn't exist"),
    ]


def test_fhem_error_line():
    text = '([a] eq "on")\n  (set b on)\nDOELSEIF ([c] eq foo bar)\n  (set d)'
    message = "DOIF check: syntax error in condition: ([c] eq foo bar)"
    assert lint.fhem_error_line(text, message) == 3
    assert lint.fhem_error_line(text, "something else") == 1


LINT_DEVICES = {
    "light": {
        "NAME": "light",
        "TYPE": "dummy",
        "readings": {"state": "off"},
        "attrs": {},
        "sets": "on off",
    }
}


class FakeFhem:
    def __init__(self):
        self.commands = []

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if catalog_fake.is_catalog(cmd):
            return catalog_fake.answer(cmd, LINT_DEVICES)
        if "getAllSets" in cmd:
            return json.dumps(LINT_DEVICES)
        if "-temporary" in cmd:
            if "foo bar" in cmd:
                return "check_doif_editor_check: syntax error in ([light] eq foo bar)"
            return ""
        return ""


@pytest.mark.asyncio
async def test_get_check(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("regeln", None)
    mock_fhem.attributes["regeln"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    mocker.patch.object(fhem, "CommandDeleteReading", mocker.AsyncMock())
    module = doif_editor(logger)
    hash = {"NAME": "regeln", "FHEMPYTYPE": "doif_editor"}
    await module.Define(hash, ["regeln", "fhempy", "doif_editor"], {})
    for _ in range(100):
        if mock_fhem.readings["regeln"].get("state") == "ready":
            break
        await asyncio.sleep(0.05)
    await module._catalog_task

    async def check(text, **extra):
        data = {"text": text, "mode": "doif", "type": "DOIF", "fhem": True}
        data.update(extra)
        return json.loads(await module.get_check(hash, {"data": encode(data)}))

    result = await check('([light] eq "on") (set light off)')
    assert result == {"problems": [], "checked": True}
    temp = [c for c in fake.commands if "-temporary" in c][-1]
    assert "check_doif_editor_check" in temp and "CommandDelete" in temp

    result = await check('([light] eq "on")\n(set light dimm 5)')
    assert result["problems"][0]["msg"] == "“light” doesn't know the command “dimm”"
    assert result["checked"]

    # FHEM's own error, on the line it is about
    result = await check(
        '([light] eq "on") (set light off)\nDOELSEIF ([light] eq foo bar)'
    )
    error = result["problems"][0]
    assert error["fhem"] and error["line"] == 2 and error["level"] == "error"
    assert error["msg"].startswith("DOIF: syntax error")  # no name given

    # brackets wrong: FHEM isn't asked
    count = sum("-temporary" in c for c in fake.commands)
    result = await check('([light] eq "on" (set light off)')
    assert not result["checked"] and result["problems"][0]["level"] == "error"
    assert sum("-temporary" in c for c in fake.commands) == count
    # only the local checks without fhem
    result = await check("(set nope on)", fhem=False, mode="fhem")
    assert result["problems"][0]["msg"] == "device “nope” doesn't exist"
    assert "error" in json.loads(await module.get_check(hash, {"data": "x=y"}))
