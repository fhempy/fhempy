import asyncio
import base64
import json
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.search import engine
from fhempy.lib.search.search import HIDDEN_ROOMS, build_catalog, search

logger = logging.getLogger(__name__)

DEVICES = {
    "wz_Lampe": {
        "TYPE": "MQTT2_DEVICE",
        "alias": "Stehlampe",
        "room": "Wohnzimmer,MQTT2",
        "readings": ["state", "brightness"],
        "sets": "on:noArg off:noArg toggle:noArg pct:slider,0,1,100",
        "gets": "",
        "attrs": "alias room devStateIcon",
    },
    "ku_Licht": {
        "TYPE": "HUEDevice",
        "alias": "Küche Decke",
        "room": "Küche",
        "readings": ["state", "pct"],
        "sets": "on off pct:slider,0,1,100",
        "gets": "",
        "attrs": "alias room",
        "genericDeviceType": "light",
    },
    "ku_Spot": {
        "TYPE": "HUEDevice",
        "alias": "Küche Spots",
        "room": "Küche",
        "readings": ["state"],
        "sets": "on off",
        "gets": "",
        "attrs": "alias room",
        "genericDeviceType": "light",
    },
    "Rollo_Bad": {
        "TYPE": "ZWave",
        "room": "Bad",
        "readings": ["state", "position"],
        "sets": "open close stop pct:slider,0,1,100",
        "gets": "config",
        "attrs": "alias",
    },
    "WEB": {"TYPE": "FHEMWEB"},
}


def catalog():
    return build_catalog(DEVICES)


def find(query, lang="DE"):
    return engine.search(catalog(), query, lang, HIDDEN_ROOMS)


def test_catalog():
    cat = catalog()
    assert [d["name"] for d in cat["devices"]] == [
        "ku_Licht",
        "ku_Spot",
        "Rollo_Bad",
        "wz_Lampe",
    ]
    assert cat["rooms"] == {"Bad": 1, "Küche": 2, "MQTT2": 1, "Wohnzimmer": 1}
    assert "HUEDevice" in cat["types"]
    lamp = cat["devices"][3]
    assert lamp["sets"][3] == {"cmd": "pct", "options": "slider,0,1,100"}
    assert lamp["attrs"] == ["alias", "room", "devStateIcon"]


def test_match_umlauts_and_word_starts():
    assert engine.match("kueche", "Küche") == 100
    assert engine.match("decke", "Küche Decke") == 75
    assert engine.match("lampe", "wz_LampeDecke") == 75
    assert engine.match("xyz", "Küche") == 0


def test_spoken_command():
    first = find("Küche Decke an")[0]
    assert first["kind"] == "action"
    assert first["go"] == {"cmd": "set ku_Licht on"}
    # the lights of a room at once
    first = find("Licht Küche aus")[0]
    assert first["go"] == {"cmd": "set ku_Licht,ku_Spot off"}
    first = find("Rollo Bad 50%")[0]
    assert first["go"] == {"cmd": "set Rollo_Bad pct 50"}
    first = find("Bad zu")[0]
    assert first["go"] == {"cmd": "set Rollo_Bad close"}


def test_devices_rooms_pages():
    results = find("Wohn")
    assert results[0]["kind"] == "room"
    assert results[0]["go"] == {"url": "?room=Wohnzimmer"}
    assert any(r.get("device") == "wz_Lampe" for r in results)
    assert find("stehlampe")[0]["go"] == {"url": "?detail=wz_Lampe"}
    assert find("event", "EN")[0]["title"] == "Event monitor"
    # technical rooms are not shown as room of a device
    lamp = next(r for r in find("stehlampe") if r["kind"] == "device")
    assert lamp["sub"].startswith("Wohnzimmer")


def test_readings_and_help():
    first = find("wz_Lampe:bri")[0]
    assert first["kind"] == "reading" and first["title"] == "wz_Lampe:brightness"
    assert any(r["kind"] == "reading" for r in find("brightness"))
    help_ = [r for r in find("HUEDevice") if r["kind"] == "help"]
    assert help_[0]["go"] == {"url": "/docs/commandref_DE.html#HUEDevice"}


def test_fhem_commands_complete():
    results = find("set ")
    assert results[0]["kind"] == "complete"
    assert {r["go"]["fill"] for r in results if r["kind"] == "complete"} >= {
        "set ku_Licht ",
        "set wz_Lampe ",
    }
    results = find("set ku_L")
    assert results[0]["go"] == {"fill": "set ku_Licht "}
    results = find("set ku_Licht ")
    assert [r["title"] for r in results if r["kind"] == "complete"] == [
        "on",
        "off",
        "pct",
    ]
    results = find("set wz_Lampe toggle")
    assert results[0] == {
        "kind": "command",
        "title": "set wz_Lampe toggle",
        "sub": "Befehl ausführen",
        "go": {"cmd": "set wz_Lampe toggle"},
        "score": 140,
    }
    assert find("attr wz_Lampe dev")[0]["go"] == {"fill": "attr wz_Lampe devStateIcon "}
    assert find("get Rollo_Bad ")[0]["go"] == {"fill": "get Rollo_Bad config "}
    assert find("list")[0]["kind"] == "command"


def test_empty():
    assert find("") == []
    assert find("   ") == []


class FakeFhem:
    def __init__(self):
        self.commands = []

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if "getAllSets" in cmd:
            return json.dumps(DEVICES)
        if "ReadingsVal($d, 'state'" in cmd:
            return json.dumps({"ku_Licht": "on"})
        if "AttrVal('global', 'language'" in cmd:
            return "DE"
        return "ok"


@pytest.mark.asyncio
async def test_module(mocker):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("search", None)
    mock_fhem.attributes["search"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    events = mocker.patch.object(
        fhem, "setEventDevices", mocker.AsyncMock(return_value=True)
    )
    module = search(logger)
    hash = {"NAME": "search", "FHEMPYTYPE": "search"}
    await module.Define(hash, ["search", "fhempy", "search"], {})
    for _ in range(100):
        if mock_fhem.readings["search"].get("state") == "ready":
            break
        await asyncio.sleep(0.05)
    assert mock_fhem.readings["search"]["devices"] == 4
    assert events.call_args[0][1] == ["global"]
    assert any(
        "/fhempy/search.js?search=search&lang=DE" in c and "FWEXT" in c
        for c in fake.commands
    )

    token = base64.urlsafe_b64encode(json.dumps({"q": "küche decke"}).encode())
    answer = json.loads(
        await module.get_query(hash, {"data": token.decode().rstrip("=")})
    )
    assert answer["lang"] == "DE"
    first = answer["results"][0]
    assert first["device"] == "ku_Licht" and first["state"] == "on"
    assert "error" in json.loads(await module.get_query(hash, {"data": "a=b"}))

    # a change in FHEM builds the list again
    count = sum("getAllSets" in c for c in fake.commands)
    mocker.patch("fhempy.lib.search.search.REBUILD_DELAY", 0)
    await module.handle_global("global", "", "DEFINED newdev")
    await module.handle_global("global", "", "ATTR wz_Lampe room Bad")
    await asyncio.sleep(0.1)
    assert sum("getAllSets" in c for c in fake.commands) == count + 1

    await module.Undefine(hash)
    assert any("delete $data{FWEXT}" in c for c in fake.commands)


def test_all_lights_temperature_pages_and_readings():
    devices = dict(DEVICES)
    devices["hz_Bad"] = {
        "TYPE": "CUL_HM",
        "room": "Bad",
        "readings": ["state", "measured-temp", "batteryLevel"],
        "sets": "desired-temp:slider,5,0.5,30",
        "gets": "",
        "attrs": "alias",
        "genericDeviceType": "thermostat",
    }
    devices["rooms"] = {"TYPE": "fhempy", "FHEMPYTYPE": "home_organizer"}
    cat = build_catalog(devices)
    first = engine.search(cat, "alle Lichter aus", "DE")[0]
    assert first["go"]["cmd"] == "set ku_Licht,ku_Spot,wz_Lampe off"
    assert first["title"].startswith("Alle: 3 Geräte")
    first = engine.search(cat, "Heizung Bad 21,5", "DE")[0]
    assert first["go"]["cmd"] == "set hz_Bad desired-temp 21.5"
    first = engine.search(cat, "Räume", "DE")[0]
    assert first["title"] == "Räume einrichten"
    titles = [r["title"] for r in engine.search(cat, "batterie", "DE")]
    assert "hz_Bad: batteryLevel" in titles
    # a long text isn't a fuzzy hit of a short word
    assert all(
        r["title"] != "Konfiguration speichern"
        for r in engine.search(cat, "küche", "DE")
    )
    assert [
        r["sub"] for r in engine.search(cat, "Bad", "DE") if r["kind"] == "room"
    ] == ["2 Geräte"]
