import asyncio
import json
import logging
import random
import re

import pytest
from tests.utils import catalog_fake, mock_fhem

from fhempy.lib import fhem
from fhempy.lib.house_ghost import game, house_ghost as module_file
from fhempy.lib.house_ghost.house_ghost import house_ghost

logger = logging.getLogger(__name__)


def dev(name, room, sets="on off", readings=None, gdt="", type_="MQTT2_DEVICE"):
    return {
        "NAME": name,
        "TYPE": type_,
        "room": room,
        "sets": sets,
        "readings": readings if readings is not None else {"state": "off"},
        "attrs": {"genericDeviceType": gdt},
    }


def devices():
    items = [
        dev("ku_Decke", "Küche,Zigbee", gdt="light", readings={"state": "on"}),
        dev("ku_Spot", "Küche,Zigbee", "on off pct:slider,0,1,100", gdt="light"),
        dev("ku_Bewegung", "Küche", "", {"motion": "off", "state": "off"}),
        dev("ku_Fenster", "Küche", "", {"contact": "closed", "state": "closed"}),
        dev("ku_Temp", "Küche", "", {"temperature": "19.5"}),
        dev("wz_Lampe", "Wohnzimmer", gdt="light"),
        dev("wz_Temp", "Wohnzimmer", "", {"temperature": "22.1"}),
        dev("wz_Radio", "Wohnzimmer", "speak play stop volume", {"state": "idle"}),
        dev("bad_Licht", "Bad", gdt="light"),
        # never part of the game
        dev("bad_Heizung", "Bad", "desired-temp on off", {"state": "21"}),
        dev("Haustuer", "Flur", "lock unlock", {"state": "locked"}, gdt="lock"),
        dev("Steckdose", "Bad", gdt="outlet"),
        dev("Zigbee_Bridge", "Zigbee", "permit", {"state": "online"}),
    ]
    return {i["NAME"]: i for i in items}


def scanned():
    rooms, speakers = game.scan(
        {n: catalog_fake.entry(n, i) for n, i in devices().items()}
    )
    return rooms, speakers


def test_is_on():
    assert game.is_on("on")
    assert game.is_on("ON")
    assert game.is_on("dim 50%")
    assert game.is_on("80")
    assert not game.is_on("off")
    assert not game.is_on("0")
    assert not game.is_on("")
    assert not game.is_on("off-for-timer 10")


def test_scan_only_lamps():
    rooms, speakers = scanned()
    assert sorted(rooms) == ["Bad", "Küche", "Wohnzimmer"]
    lamps = {lamp["name"] for info in rooms.values() for lamp in info["lights"]}
    # heating, lock and plug are never switched by the game
    assert lamps == {"ku_Decke", "ku_Spot", "wz_Lampe", "bad_Licht"}
    assert rooms["Küche"]["motion"] == ["ku_Bewegung"]
    assert rooms["Küche"]["contacts"] == ["ku_Fenster"]
    assert rooms["Küche"]["temps"] == [19.5]
    assert [lamp["level"] for lamp in rooms["Küche"]["lights"]] == ["", "pct"]
    assert speakers == ["wz_Radio"]
    # the technical group Zigbee is no room of the home
    assert "Zigbee" not in rooms
    # excluded lamps
    rooms, _ = game.scan(
        {n: catalog_fake.entry(n, i) for n, i in devices().items()},
        exclude=("bad_Licht",),
    )
    assert "Bad" not in rooms


def test_hints():
    rooms, _ = scanned()
    hints = dict(game.hints("Küche", rooms, "DE"))
    assert hints["lights"] == "In meinem Raum gibt es 2 Lampen."
    assert hints["temp"].startswith("Brr")
    assert hints["window"].startswith("Hier kann man ein Fenster")
    assert hints["letter"] == "Mein Raum beginnt mit K."
    hints = dict(game.hints("Wohnzimmer", rooms, "EN"))
    assert hints["temp"].startswith("Ah, nice and warm")
    assert "music" in hints
    assert hints["lights"] == "My room has only one lamp."


def new_game(seed=1, minutes=10):
    rooms, _ = scanned()
    g = game.Game(rooms, "DE", minutes, "Team", rng=random.Random(seed))
    for info in rooms.values():
        for lamp in info["lights"]:
            g.lights[lamp["name"]] = False
    return g


def test_round_hints_and_ghost_moves():
    g = new_game()
    actions = g.start(0)
    assert actions[0][0] == "say" and "10 Minuten" in actions[0][1]
    assert ("flicker", g.room) in actions
    said = [a for t in range(1, 40) for a in g.tick(t) if a[0] == "say"]
    assert len(said) == 2 and len(g.given) == 2
    assert any(a == ("flicker", g.room) for t in range(40, 70) for a in g.tick(t))
    room = g.room
    actions = g.tick(game.GHOST_MOVES_AFTER + 1)
    assert actions[0] == ("say", game.text("DE", "moved"))
    assert g.room != room and g.given == []


def test_wrong_room_and_walking_through():
    g = new_game()
    g.start(0)
    other = next(r for r in g.rooms if r != g.room)
    # walking through another room: quiet, no penalty
    assert g.presence(other, 5) == []
    assert g.penalty == 0
    # tapped on the phone: penalty
    assert g.presence(other, 6, tapped=True) == [("say", game.text("DE", "wrong"))]
    assert g.penalty == game.WRONG_TAP_PENALTY


def found_with(kind, room="Küche"):
    for seed in range(200):
        g = new_game(seed)
        g.start(0)
        g.room = room
        g.hidden_since = 0
        g.found(30)
        if g.challenge["kind"] == kind:
            return g
    raise AssertionError(kind)


def test_trap():
    g = found_with("trap")
    assert g.state == "challenge"
    g.light("ku_Decke", "on", 31)
    assert g.state == "challenge"
    actions = g.light("ku_Spot", "dim 40%", 32)
    assert g.ghosts == 1 and g.points == game.points_for(30)
    assert actions[0][1].startswith("Aaah, gefangen!")
    assert g.state == "hunting" and g.room != "Küche"


def test_count_needs_exactly_n_for_a_while():
    g = found_with("count")
    assert g.challenge["target"] == 1
    g.light("ku_Decke", "on", 31)
    g.light("ku_Spot", "on", 32)
    assert g.tick(40) == [] and g.state == "challenge"
    g.light("ku_Spot", "off", 41)
    assert g.tick(42) == []
    actions = g.tick(41 + game.STABLE_FOR)
    assert g.ghosts == 1 and actions[0][0] == "say"


def test_blink():
    g = found_with("blink")
    lamp = g.challenge["lamp"]
    for t in range(game.BLINK_TIMES - 1):
        g.light(lamp, "on", 31 + t)
        g.light(lamp, "off", 31 + t)
    assert g.state == "challenge"
    g.light(lamp, "on", 40)
    assert g.ghosts == 1


def test_challenge_timeout_and_round_end():
    g = found_with("trap")
    actions = g.tick(30 + game.CHALLENGE_TIME)
    assert ("say", game.text("DE", "failed")) in actions
    assert g.state == "hunting" and g.ghosts == 0
    g.best = 50
    g.points = 60
    actions = g.tick(10 * 60)
    assert g.state == "over"
    assert actions[-1] == (
        "end",
        {"ghosts": 0, "points": 60, "player": "Team", "record": True},
    )
    assert "Neuer Rekord" in actions[0][1]
    assert g.tick(10 * 60 + 1) == []


def test_ghost_avoids_busy_rooms():
    g = new_game()
    g.start(0)
    for _ in range(10):
        g.busy = {"Küche": 100, "Bad": 100}
        g.room = "Bad"
        g.hide(101)
        assert g.room == "Wohnzimmer"


class FakeFhem:
    def __init__(self):
        self.devices = devices()
        self.commands = []
        self.sets = []

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if catalog_fake.is_catalog(cmd):
            return catalog_fake.answer(cmd, self.devices)
        if "AttrVal('global', 'language'" in cmd:
            return "DE"
        if cmd.startswith("my %r;;"):
            result = {}
            for name in re.findall(r"\$r\{'([^']+)'\}", cmd):
                readings = self.devices[name]["readings"]
                result[name] = {"state": readings.get("state", ""), "level": ""}
            return json.dumps(result)
        if cmd.startswith("CommandSet"):
            args = cmd[cmd.index("'") + 1 : cmd.index("')")]
            self.sets.append(args)
            name, _, value = args.partition(" ")
            if value in ("on", "off"):
                self.devices[name]["readings"]["state"] = value
            return ""
        return ""


@pytest.mark.asyncio
async def test_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(module_file, "TICK", 0.01)
    monkeypatch.setattr(module_file, "FLICKER_PAUSE", 0)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("geist", None)
    mock_fhem.attributes["geist"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    event_devices = mocker.patch.object(
        fhem, "setEventDevices", mocker.AsyncMock(return_value=True)
    )
    hash = {"NAME": "geist", "FHEMPYTYPE": "house_ghost"}
    module = house_ghost(logger)
    await module.Define(hash, ["geist", "fhempy", "house_ghost"], {})
    assert mock_fhem.readings["geist"]["state"] == "ready"
    assert "fhempyHouseGhost" in module.get_page(hash, {})

    setup = json.loads(await module.get_setup(hash, {}))
    assert [r["name"] for r in setup["rooms"]] == ["Bad", "Küche", "Wohnzimmer"]
    assert setup["speaker"] == ["wz_Radio"]

    # only one room: no game
    module._attr_rooms = "Küche"
    assert "at least 2 rooms" in await module.set_start(hash, {"player": ""})
    module._attr_rooms = ""

    assert await module.set_start(hash, {"player": "Anna"}) == ""
    assert "Anna" == module.game.player
    listened = event_devices.call_args_list[-1].args[1]
    assert "ku_Bewegung" in listened and "bad_Heizung" not in listened
    assert (tmp_path / ".fhempy" / "house_ghost" / "geist.restore.json").exists()
    assert await module.set_start(hash, {}) == "A round is running, set stop first"
    for _ in range(100):
        if any(s.startswith("wz_Radio speak") for s in fake.sets):
            break
        await asyncio.sleep(0.01)
    assert any("Hausgeist" in s for s in fake.sets if s.startswith("wz_Radio speak"))

    # the motion sensor of the ghost's room finds it
    module.game.room = "Küche"
    await module.handle_event("ku_Bewegung", "motion", "motion")
    assert module.game.state == "challenge"
    status = json.loads(await module.get_status(hash, {}))
    assert status["challenge"]["room"] == "Küche"

    # nobody may switch the heating, lock or plug
    await module.set_stop(hash, {})
    assert module.game.state == "over"
    assert not any(
        s.split(" ")[0] in ("bad_Heizung", "Haustuer", "Steckdose") for s in fake.sets
    )
    event_devices.assert_called_with(hash, [])
    # lamps as before: ku_Decke was on, the others off
    assert fake.devices["ku_Decke"]["readings"]["state"] == "on"
    for name in ("ku_Spot", "wz_Lampe", "bad_Licht"):
        assert fake.devices[name]["readings"]["state"] == "off"
    assert not (tmp_path / ".fhempy" / "house_ghost" / "geist.restore.json").exists()
    assert await module.set_stop(hash, {}) == "No round is running"


@pytest.mark.asyncio
async def test_round_end_keeps_score(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(module_file, "TICK", 0.01)
    monkeypatch.setattr(module_file, "FLICKER_PAUSE", 0)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("geist", None)
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    hash = {"NAME": "geist", "FHEMPYTYPE": "house_ghost"}
    module = house_ghost(logger)
    await module.Define(hash, ["geist", "fhempy", "house_ghost"], {})
    module._attr_speaker = "none"
    await module.set_start(hash, {"player": "Team"})
    module.game.points = 120
    module.game.ghosts = 2
    module.game.ends = 0
    for _ in range(300):
        if "last_points" in mock_fhem.readings["geist"]:
            break
        await asyncio.sleep(0.01)
    assert mock_fhem.readings["geist"]["last_points"] == 120
    assert mock_fhem.readings["geist"]["highscore"] == 120
    status = json.loads(await module.get_status(hash, {}))
    assert status["scores"][0]["player"] == "Team"
    assert not any(" speak " in s for s in fake.sets)


@pytest.mark.asyncio
async def test_restore_after_crash(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    fake = FakeFhem()
    fake.devices["wz_Lampe"]["readings"]["state"] = "on"
    folder = tmp_path / ".fhempy" / "house_ghost"
    folder.mkdir(parents=True)
    (folder / "geist.restore.json").write_text(
        json.dumps(
            {
                "wz_Lampe": {"state": "off", "level": "", "level_set": ""},
                "ku_Decke": {"state": "on", "level": "", "level_set": ""},
            }
        )
    )
    fake.devices["ku_Decke"]["readings"]["state"] = "on"
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    hash = {"NAME": "geist", "FHEMPYTYPE": "house_ghost"}
    module = house_ghost(logger)
    await module.Define(hash, ["geist", "fhempy", "house_ghost"], {})
    for _ in range(100):
        if not (folder / "geist.restore.json").exists():
            break
        await asyncio.sleep(0.01)
    assert fake.sets == ["wz_Lampe off"]
