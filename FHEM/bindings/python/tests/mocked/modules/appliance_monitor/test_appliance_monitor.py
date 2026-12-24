import json
import logging
import os

import pytest
from tests.utils import mock_fhem

from fhempy.lib.appliance_monitor import appliance_monitor as mod
from fhempy.lib.appliance_monitor import learn

from .test_learn import MINUTE, PROGRAM_LONG, PROGRAM_SHORT, finish, run_program

logger = logging.getLogger(__name__)

NAME = "Waschmaschine"
PLUG = "Plug_basement"


class Fhem:
    def __init__(self):
        self.commands = []
        self.dashboards = ""

    async def send(self, hash, cmd, fields=None):
        self.commands.append(cmd)
        if "eq 'dashboard'" in cmd:
            return self.dashboards
        return ""


@pytest.fixture
def setup(mocker, tmp_path):
    os.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.readings[PLUG] = {"ENERGY_Power": "0", "state": "on"}
    mock_fhem.attributes[NAME] = {}
    mock_fhem.attributes["global"] = {"language": "DE"}
    fake = Fhem()
    mocker.patch("fhempy.lib.fhem.sendCommandHash", fake.send)

    async def set_event_devices(hash, devices):
        fake.listening = devices
        return True

    mocker.patch("fhempy.lib.fhem.setEventDevices", set_event_devices)
    published = []

    async def publish(hash, key, title, message="", **fields):
        published.append(("publish", key, title, message, fields))

    async def withdraw(hash, key):
        published.append(("withdraw", key))

    mocker.patch("fhempy.lib.core.notify.publish", publish)
    mocker.patch("fhempy.lib.core.notify.withdraw", withdraw)
    fake.published = published
    yield fake
    mock_fhem.attributes.pop(NAME, None)
    mock_fhem.readings.pop(PLUG, None)


async def define(args=None):
    device = mod.appliance_monitor(logger)
    args = args or [NAME, "fhempy", "appliance_monitor", PLUG, "washer"]
    await device.Define({"NAME": NAME, "FHEMPYTYPE": "appliance_monitor"}, args, {})
    return device


def readings():
    return mock_fhem.readings.get(NAME, {})


async def play(device, program, start, scale=1.0, until=None):
    t = start
    for minutes, power in program:
        end = t + int(minutes * MINUTE * scale)
        while t < end:
            if until is not None and t >= until:
                return t
            await device.feed(power, t)
            t += 20
    return t


async def done(device, end, power=1.0):
    await device.feed(power, end)
    t = end
    while device.watch.start is not None:
        t += 5
        await device.handle_result(device.watch.tick(t))
    await device.update_readings()
    return t


def test_validate_define():
    assert mod.appliance_monitor.validate_define(
        [NAME, "fhempy", "appliance_monitor"], {}
    )
    assert mod.appliance_monitor.validate_define(
        [NAME, "fhempy", "appliance_monitor", PLUG, "toaster"], {}
    )
    assert (
        mod.appliance_monitor.validate_define(
            [NAME, "fhempy", "appliance_monitor", PLUG], {}
        )
        is None
    )


def test_done_by_triggers():
    assert mod.done_by_triggers("motion", "on")
    assert not mod.done_by_triggers("motion", "off")
    assert mod.done_by_triggers("contact", "open")
    assert mod.done_by_triggers("state", "closed")
    assert not mod.done_by_triggers("battery", "80")
    assert mod.learn_done_by("A:Door,Plug_basement:Motion", PLUG) == "Motion"
    assert mod.learn_done_by("A:Door", PLUG) == ""


@pytest.mark.asyncio
async def test_program_readings_and_notification(setup, mocker):
    device = await define()
    assert setup.listening == [PLUG]
    assert device._power_reading == "ENERGY_Power"
    assert readings()["state"] == "off"
    t = 1_000_000
    for program in (PROGRAM_SHORT, PROGRAM_LONG, PROGRAM_SHORT, PROGRAM_LONG):
        end = await play(device, program, t)
        t = await done(device, end) + 7200
    assert readings()["runs"] == 4
    assert readings()["programs"] == 2
    assert readings()["last_program"] == "Programm 2"
    assert readings()["state"] == "done"
    title = setup.published[-1][2]
    assert title["DE"] == "Waschmaschine ist fertig"
    await device.set_seen(device.hash, {})
    assert readings()["state"] == "off"
    assert setup.published[-1] == ("withdraw", "done")
    # running: program, time left and end
    await play(device, PROGRAM_SHORT, t, until=t + 40 * MINUTE)
    await device.update_readings(now=t + 40 * MINUTE)
    assert readings()["state"] == "running"
    assert readings()["program"] == "Programm 1"
    assert 25 <= readings()["remaining"] <= 45
    status = json.loads(readings()[".status"])
    assert status["state"] == "running" and status["what"] == "washer"
    # named programs
    await device.set_program_name(
        device.hash, {"program": 1, "name": "Pflegeleicht 40"}
    )
    await device.update_readings(now=t + 40 * MINUTE)
    assert readings()["program"] == "Pflegeleicht 40"
    assert "Pflegeleicht 40" in await device.get_programs(device.hash, {})
    assert await device.set_program_name(device.hash, {"program": 9, "name": "x"})
    # the dashboard gets the program names and the learned programs
    status = json.loads(readings()[".status"])
    assert status["program"] == 1 and status["program_name"] == "Pflegeleicht 40"
    assert [p["program"] for p in status["programs"]] == [1, 2]
    assert status["programs"][0]["name"] == "Pflegeleicht 40"
    assert status["programs"][1]["name"] == "" and status["programs"][1]["runs"] == 2
    # the detail page has a name field per program
    table = device.programs_table()
    assert 'data-program="1"' in table and 'value="Pflegeleicht 40"' in table
    assert 'placeholder="Programm 2"' in table and "program_name" in table
    # spaces are folded, a too long name is cut
    await device.set_program_name(device.hash, {"program": 2, "name": " a  b " * 20})
    assert device.names["2"] == " ".join(["a", "b"] * 20)[:40]
    await device.set_program_name(device.hash, {"program": 2, "name": ""})
    assert "2" not in device.names
    # the learned data survives a restart of fhempy, also the running program
    await device.Undefine(device.hash)
    mocker.patch("time.time", return_value=t + 41 * MINUTE)
    again = await define()
    assert again.names == {"1": "Pflegeleicht 40"}
    assert len(again.watch.runs) == 4
    assert again.watch.running
    await again.Undefine(again.hash)


@pytest.mark.asyncio
async def test_done_by_door_contact(setup):
    mock_fhem.attributes[NAME] = {"done_by": "Washer_door"}
    device = await define()
    assert setup.listening == [PLUG, "Washer_door"]
    end = await play(device, PROGRAM_SHORT, 1_000_000)
    await done(device, end)
    assert readings()["state"] == "done"
    # battery reports don't count
    await device.handle_event("Washer_door", "battery", "90")
    assert readings()["state"] == "done"
    await device.handle_event("Washer_door", "state", "open")
    assert readings()["state"] == "off"
    # the door opened before the end was sure: no message at all
    t = end + 7200
    end = await play(device, PROGRAM_SHORT, t)
    await device.feed(1.0, end)
    await device.handle_event("Washer_door", "contact", "open")
    count = len([p for p in setup.published if p[0] == "publish"])
    await done(device, end)
    assert readings()["state"] == "off"
    assert len([p for p in setup.published if p[0] == "publish"]) == count
    await device.Undefine(device.hash)


@pytest.mark.asyncio
async def test_takes_over_the_programs_of_the_dashboard(setup):
    watch = learn.ApplianceWatch("washer", [])
    t = 0
    for program in (PROGRAM_SHORT, PROGRAM_LONG):
        end = run_program(watch, program, t)
        finish(watch, end)
        t = end + 7200
    for run in watch.runs:
        run.pop("program")
    setup.dashboards = "tablets"
    mock_fhem.readings["tablets"] = {
        ".appliances": json.dumps({"runs": {PLUG: watch.runs, "Other": []}})
    }
    mock_fhem.attributes["tablets"] = {"appliance_done_by": f"{PLUG}:Washer_door"}
    mock_fhem.command_attr.clear()
    device = await define([NAME, "fhempy", "appliance_monitor", PLUG])
    assert device.what() == "washer"
    assert [r["program"] for r in device.watch.runs] == [1, 2]
    assert any("done_by Washer_door" in str(c) for c in mock_fhem.command_attr)
    assert os.path.exists(mod.data_path(NAME)) is False
    await device.Undefine(device.hash)
    assert os.path.exists(mod.data_path(NAME))
    # once taken over, the own data is used
    mock_fhem.readings["tablets"] = {}
    again = await define([NAME, "fhempy", "appliance_monitor", PLUG])
    assert len(again.watch.runs) == 2
    await again.Undefine(again.hash)
    await mod.appliance_monitor.Delete({"NAME": NAME})
    assert not os.path.exists(mod.data_path(NAME))
    mock_fhem.readings.pop("tablets", None)
    mock_fhem.attributes.pop("tablets", None)


@pytest.mark.asyncio
async def test_optimize(setup):
    device = await define()
    assert "4 learned" in await device.get_accuracy(device.hash, {})
    assert await device.optimize() == "at least 4 learned programs needed"
    t = 1_000_000
    for program in (PROGRAM_SHORT, PROGRAM_LONG) * 3:
        end = await play(device, program, t)
        t = await done(device, end) + 7200
    assert await device.optimize() is None
    assert readings()["accuracy"] >= 0
    assert "Optimized" in await device.get_accuracy(device.hash, {})
    with open(mod.data_path(NAME), encoding="utf-8") as file:
        data = json.load(file)
    assert data["params"] == device.watch.params
    assert data["stats"]["runs"] == 6
    # nothing learned since: the nightly optimization is skipped
    assert device.nightly_needed() is False
    end = await play(device, PROGRAM_SHORT, t)
    t = await done(device, end) + 7200
    assert device.nightly_needed() is True
    assert await device.optimize() is None
    assert device.nightly_needed() is False
    await device.set_forget_program(device.hash, {"program": 2})
    assert device.nightly_needed() is True
    assert {r["program"] for r in device.watch.runs} == {1}
    await device.Undefine(device.hash)
