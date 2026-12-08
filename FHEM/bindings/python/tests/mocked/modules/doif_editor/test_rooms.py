import asyncio
import json
import logging

import pytest
from tests.utils import mock_fhem
from tests.utils import catalog_fake
from fhempy.lib.core import catalog

from fhempy.lib import fhem
from fhempy.lib.doif_editor import rooms
from fhempy.lib.doif_editor.doif_editor import doif_editor, encode

logger = logging.getLogger(__name__)


def dev(name, room, readings, sets="", attrs=None, type_="MQTT2_DEVICE"):
    data = {"room": room}
    data.update(attrs or {})
    return {
        "NAME": name,
        "TYPE": type_,
        "readings": readings,
        "sets": sets,
        "attrs": data,
    }


DEVICES = {
    # names say nothing, detected by readings, sets and genericDeviceType
    "a1": dev("a1", "Wohnzimmer", {"contact": "false", "temperature": "21.5"}),
    "a2": dev(
        "a2",
        "Wohnzimmer,Haus",
        {"state": "closed"},
        attrs={"genericDeviceType": "contact"},
    ),
    "a3": dev(
        "a3",
        "Wohnzimmer",
        {"state": "on", "brightness": "120"},
        sets="on off brightness:slider,0,1,254",
    ),
    "a4": dev("a4", "Wohnzimmer", {"motion": "off", "temperature": "19"}),
    "a5": dev("a5", "Bad", {"contact": "true", "humidity": "70"}),
    "a6": dev(
        "a6",
        "Wohnzimmer",
        {"measured-temp": "20.5", "desired-temp": "21"},
        sets="desired-temp:slider,5,0.5,30",
    ),
    "r1": dev("r1", "Wohnzimmer", {"state": "on"}, sets="on off", type_="DOIF"),
}


def test_validate_and_names():
    assert rooms.validate({"room": "Wohnzimmer", "kind": "open"}) == {
        "name": "Wohnzimmer_open",
        "room": "Wohnzimmer",
        "kind": "open",
        "func": "count",
    }
    assert rooms.validate({"room": "Bad", "kind": "temperature"})["name"] == (
        "Bad_temperature_min"
    )
    assert rooms.reading_name("Küche", "humidity", "max") == "Kueche_humidity_max"
    for wrong in (
        {"room": "", "kind": "open"},
        {"room": "Bad", "kind": "door"},
        {"room": "Bad", "kind": "open", "func": "min"},
        {"room": "Bad", "kind": "temperature", "func": "count"},
        {"room": "a,b", "kind": "open"},
    ):
        with pytest.raises(ValueError):
            rooms.validate(wrong)


def test_members_and_compute():
    assert rooms.members(DEVICES, "Wohnzimmer", "open") == ["a1", "a2"]
    assert rooms.members(DEVICES, "Wohnzimmer", "light") == ["a3"]
    assert rooms.members(DEVICES, "Wohnzimmer", "motion") == ["a4"]
    assert rooms.members(DEVICES, "Wohnzimmer", "temperature") == ["a1", "a4", "a6"]
    assert rooms.members(DEVICES, "Bad", "humidity") == ["a5"]
    assert rooms.members(DEVICES, "Haus", "open") == ["a2"]

    item = rooms.validate({"room": "Wohnzimmer", "kind": "open"})
    # zigbee2mqtt contact false = open
    assert rooms.compute(item, ["a1", "a2"], DEVICES) == (1, "a1")
    infos = dict(
        DEVICES, a2=dev("a2", "Wohnzimmer", {"state": "open"}, attrs={"alias": "Tür"})
    )
    assert rooms.compute(item, ["a1", "a2"], infos) == (2, "a1, Tür")
    assert rooms.readings_of(item, (2, "a1, Tür")) == {
        "Wohnzimmer_open": "2",
        "Wohnzimmer_open_devices": "a1, Tür",
    }

    low = rooms.validate({"room": "Wohnzimmer", "kind": "temperature"})
    assert rooms.compute(low, ["a1", "a4", "a6"], DEVICES) == (19, "a4")
    high = dict(low, func="max")
    assert rooms.compute(high, ["a1", "a4", "a6"], DEVICES) == (21.5, "a1")
    avg = dict(low, func="avg")
    assert rooms.compute(avg, ["a1", "a4", "a6"], DEVICES)[0] == 20.3
    assert rooms.compute(low, [], DEVICES) == (None, "")
    assert rooms.readings_of(low, (None, ""))["Wohnzimmer_temperature_min"] == ""

    light = rooms.validate({"room": "Wohnzimmer", "kind": "light"})
    assert rooms.compute(light, ["a3"], DEVICES) == (1, "a3")


def test_available():
    result = rooms.available(DEVICES)
    assert result["Wohnzimmer"] == ["light", "motion", "open", "temperature"]
    assert result["Bad"] == ["humidity", "open"]


class RoomFhem:
    def __init__(self):
        self.devices = json.loads(json.dumps(DEVICES))
        self.commands = []

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if catalog_fake.is_catalog(cmd):
            return catalog_fake.answer(cmd, self.devices)
        if "my %t = map" in cmd:
            return "{}"
        if "'webCmd'" in cmd:
            if "(sort keys %defs)" in cmd:
                selected = self.devices
            else:
                selected = {k: v for k, v in self.devices.items() if f"'{k}'" in cmd}
            if "getAllSets" not in cmd:
                selected = {
                    k: {x: y for x, y in v.items() if x != "sets"}
                    for k, v in selected.items()
                }
            return json.dumps(selected)
        return ""


@pytest.mark.asyncio
async def test_room_values_in_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("regeln", None)
    mock_fhem.attributes["regeln"] = {}
    fake = RoomFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    events = mocker.patch.object(
        fhem, "setEventDevices", mocker.AsyncMock(return_value=True)
    )
    mocker.patch.object(fhem, "CommandDeleteReading", mocker.AsyncMock())
    module = doif_editor(logger)
    hash = {"NAME": "regeln", "FHEMPYTYPE": "doif_editor"}
    await module.Define(hash, ["regeln", "fhempy", "doif_editor"], {})
    for _ in range(100):
        if mock_fhem.readings["regeln"].get("state") == "ready":
            break
        await asyncio.sleep(0.05)

    # the set command for users
    assert (
        await module.set_room_value(hash, {"room": "Wohnzimmer", "kind": "open"})
        == "reading Wohnzimmer_open"
    )
    assert mock_fhem.readings["regeln"]["Wohnzimmer_open"] == "1"
    assert mock_fhem.readings["regeln"]["Wohnzimmer_open_devices"] == "a1"
    assert set(events.call_args[0][1]) == {"a1", "a2", "global"}
    assert "unknown kind" in await module.set_room_value(
        hash, {"room": "Wohnzimmer", "kind": "door"}
    )

    # the page
    result = json.loads(
        await module.set_room_value_save(
            hash,
            {
                "data": encode(
                    {"room_value": {"room": "Wohnzimmer", "kind": "temperature"}}
                )
            },
        )
    )
    assert result["name"] == "Wohnzimmer_temperature_min"
    assert result["members"] == ["a1", "a4", "a6"]
    assert mock_fhem.readings["regeln"]["Wohnzimmer_temperature_min"] == "19"

    # an event of a member writes the reading again
    fake.devices["a2"]["readings"]["state"] = "open"
    await module.handle_event("a2", "state", "open")
    await asyncio.sleep(0.4)
    assert mock_fhem.readings["regeln"]["Wohnzimmer_open"] == "2"

    # a new device in the room counts after the global ATTR event
    fake.devices["n1"] = dev("n1", "Wohnzimmer", {"contact": "false"})
    mocker.patch.object(
        __import__("fhempy.lib.doif_editor.doif_editor", fromlist=["x"]),
        "GLOBAL_DELAY",
        0.01,
    )
    catalog.get().handle_global("global", "", "ATTR n1 room Wohnzimmer")
    module.handle_global("ATTR n1 room Wohnzimmer")
    await asyncio.sleep(0.3)
    assert mock_fhem.readings["regeln"]["Wohnzimmer_open"] == "3"
    assert "n1" in module._room_members["Wohnzimmer_open"]

    overview = json.loads(await module.get_overview(hash, {}))
    assert [r["name"] for r in overview["room_values"]] == [
        "Wohnzimmer_open",
        "Wohnzimmer_temperature_min",
    ]
    stored = json.loads(
        (tmp_path / ".fhempy" / "doif_editor" / "regeln.json").read_text()
    )
    assert len(stored["rooms"]) == 2

    # names are unique over values, inputs and room values
    answer = await module.input_save({"input": {"name": "Wohnzimmer_open"}})
    assert answer == "name in use"

    assert await module.set_room_value_delete(hash, {"name": "Wohnzimmer_open"}) == ""
    assert "Wohnzimmer_open" not in module._room_members
    assert "unknown" in await module.set_room_value_delete(hash, {"name": "x"})
    await module.Undefine(hash)
