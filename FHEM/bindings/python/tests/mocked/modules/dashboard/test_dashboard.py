import asyncio
import datetime
import gzip
import json
import logging
import os
import socket

import aiohttp
import pytest
import pytest_asyncio
from tests.utils import mock_fhem

from fhempy.lib.appliance_monitor import learn
from fhempy.lib.dashboard import dashboard as dash_module
from fhempy.lib.core import go2rtc
from fhempy.lib.dashboard import model
from fhempy.lib.dashboard.dashboard import clean_layout, dashboard, parse_opener
from fhempy.lib.dashboard.tablet_view import TabletView
from fhempy.lib.pkg_installer import check_and_install_dependencies

from . import fake_home
from .fake_home import FakeFhem, set_default_attrs, set_event_devices

logger = logging.getLogger(__name__)

NAME = "tablets"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest_asyncio.fixture
async def module(mocker):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = {"port": str(free_port()), "https_port": "0"}
    fake = FakeFhem()
    mocker.patch("fhempy.lib.fhem.sendCommandHash", fake.send)
    mocker.patch("fhempy.lib.fhem.setEventDevices", set_event_devices)
    mocker.patch("fhempy.lib.fhem.setDefaultAttrs", set_default_attrs)
    mod = dashboard(logger)
    fake.module = mod
    await mod.Define({"NAME": NAME, "FHEMPYTYPE": "dashboard"}, [], {})
    mod.fake = fake
    yield mod
    await mod.Undefine(mod.hash)
    mock_fhem.attributes.pop(NAME, None)


def base(mod):
    return f"http://127.0.0.1:{mod._attr_port}/"


async def pair(mod, code=None):
    code = code or mod.new_pair_code()
    async with aiohttp.ClientSession() as session:
        async with session.post(base(mod) + "api/pair", json={"code": code}) as resp:
            return resp.status, await resp.json()


async def connect(session, mod, token):
    ws = await session.ws_connect(base(mod) + "api/ws")
    await ws.send_json({"type": "hello", "token": token})
    return ws, await ws.receive_json(timeout=5)


async def next_of(ws, kind):
    while True:
        message = await ws.receive_json(timeout=5)
        if message["type"] == kind:
            return message


def test_model_rooms_and_tiles():
    fake = FakeFhem()
    infos = fake.infos(fake.devices)
    data = model.build(infos)
    names = [r["name"] for r in data["rooms"]]
    # the room with most devices first, ROOMMATE and weather have no tiles
    assert names[0] == "Wohnzimmer"
    assert "rr_Anna" not in data["tiles"]
    living = data["rooms"][0]["tiles"]
    # lights first, sensors last
    assert data["tiles"][living[0]]["kind"] in ("light", "dimmer")
    assert data["tiles"]["wz_Deckenlicht"]["name"] == "Deckenlicht"
    assert data["tiles"]["wz_Deckenlicht"]["state"] == {
        "on": True,
        "level": 70,
        "rgb": "#ffb070",
        "ct": 2703,
    }
    assert data["tiles"]["wz_Fernseher"]["kind"] == "outlet"
    assert data["tiles"]["bad_Fenster"]["state"]["tilted"] is True
    assert data["tiles"]["bad_Heizung"]["state"]["battery_low"] is True
    assert data["tiles"]["fl_Haustuer"]["kind"] == "lock"
    assert [s["name"] for s in data["scenes"]] == ["Filmabend", "Gemütlich", "Hell"]


def test_display_name():
    assert model.display_name({"NAME": "wz_LampeDecke"}) == "Lampe Decke"
    assert model.display_name({"NAME": "TV_Licht_links"}) == "Licht Links"
    assert model.display_name({"NAME": "Wohnzimmer_Lampe"}, "Wohnzimmer") == "Lampe"
    assert model.display_name({"NAME": "x", "alias": "Mein Licht"}) == "Mein Licht"


def test_header():
    fake = FakeFhem()
    infos = fake.infos(fake.devices)
    data = model.build(infos)
    head = model.header(infos, data["tiles"])
    assert head["weather"]["temperature"] == 9
    assert [p["name"] for p in head["presence"]["home"]] == ["Anna", "Max"]
    assert head["presence"]["total"] == 3
    # the window open longest first
    assert [o["name"] for o in head["open"]] == ["Fenster Bad", "Fenster Garten"]
    assert head["open"][0]["tilted"] is True
    assert head["energy"] == {"solar": 3400, "load": 1200, "battery": 82}
    assert {r["id"] for r in head["running"]} >= {"wz_Deckenlicht", "ku_Kaffeemaschine"}
    assert head["battery"][0]["id"] == "bad_Heizung"


def test_low_batteries_also_without_tile():
    devices = dict(fake_home.DEVICES)
    devices["fl_Rauchmelder"] = fake_home.device(
        "dummy", "Flur", "", {"batteryLevel": "12"}, alias="Rauchmelder"
    )
    fake = FakeFhem(devices)
    infos = fake.infos(fake.devices)
    data = model.build(infos)
    assert "fl_Rauchmelder" not in data["tiles"]
    low = model.header(infos, data["tiles"])["battery"]
    # sorted by room
    assert [b["id"] for b in low] == ["bad_Heizung", "fl_Rauchmelder"]
    assert low[1] == {
        "id": "fl_Rauchmelder",
        "name": "Rauchmelder",
        "room": "Flur",
        "level": 12,
        "since": fake_home.ts(90),
    }
    assert low[0]["level"] is None


def _blind(type_, readings, attrs=None):
    return {
        "NAME": "cover",
        "TYPE": type_,
        "sets": "open close stop position:slider,0,1,100",
        "readings": readings,
        "attrs": attrs or {},
        "blind_learned": {},
    }


def test_blind_position_follows_the_state_of_the_device():
    # zigbee2mqtt/MQTT: 0 = closed, state CLOSE says so
    info = _blind("MQTT2_DEVICE", {"state": "CLOSE", "position": "0"})
    assert model.tile_state("blind", info)["position"] == 0
    # counts from open (like Matter or ROLLO) but its module isn't known
    info = _blind("MQTT2_DEVICE", {"state": "closed", "position": "100"})
    assert model.tile_state("blind", info)["position"] == 0
    tile = {"id": "cover", "kind": "blind", "state": {"position": 0}}
    assert model.command(tile, info, "position", 100) == ["position 0"]
    # learned at the end, kept while it moves (state without an end)
    info["readings"] = {"state": "stopped", "position": "30"}
    assert model.tile_state("blind", info)["position"] == 70
    assert model.command(tile, info, "position", 20) == ["position 80"]
    # the state wins over matterInvert and the module
    info = _blind("ROLLO", {"state": "CLOSE", "position": "0"}, {"matterInvert": "1"})
    assert model.tile_state("blind", info)["position"] == 0
    info = _blind("MQTT2_DEVICE", {"state": "open", "position": "0"})
    assert model.tile_state("blind", info)["position"] == 100
    # nothing to learn: matterInvert or the module as before
    info = _blind("ROLLO", {"state": "position-30", "position": "30"})
    assert model.tile_state("blind", info)["position"] == 70
    info = _blind("MQTT2_DEVICE", {"state": "stopped", "position": "30"})
    assert model.tile_state("blind", info)["position"] == 30


def test_blind_slats():
    info = _blind("MQTT2_DEVICE", {"state": "open", "position": "100", "tilt": "40"})
    info["sets"] = "open close stop position:slider,0,1,100 tilt:slider,0,1,100"
    assert model.slat_set(info) == "tilt"
    tile = model.tile(info)
    assert tile["slats"] is True and tile["state"]["slats"] == 40
    assert model.command(tile, info, "slats", 75) == ["tilt 75"]
    assert model.command(tile, info, "slats", 300) == ["tilt 100"]
    # HomeMatic IP via CCU: pct_slats without a reading yet
    info["sets"] = "open close stop pct:slider,0,1,100 pct_slats:slider,0,1,100"
    info["readings"] = {"state": "open", "pct": "100"}
    assert model.slat_set(info) == "pct_slats"
    assert "slats" not in model.tile(info)["state"]
    # a tilt with words is no slat command, a blind without slats sends none
    info["sets"] = "open close stop pct:slider,0,1,100 tilt:up,down"
    assert model.slat_set(info) is None
    tile = model.tile(info)
    assert "slats" not in tile
    assert model.command(tile, info, "slats", 50) == []


def test_commands():
    fake = FakeFhem()
    infos = fake.infos(fake.devices)
    tiles = model.build(infos)["tiles"]
    dimmer = tiles["wz_Deckenlicht"]
    assert model.command(dimmer, infos["wz_Deckenlicht"], "toggle") == ["off"]
    assert model.command(dimmer, infos["wz_Deckenlicht"], "level", 35) == ["pct 35"]
    assert model.command(dimmer, infos["wz_Deckenlicht"], "level", 0) == ["off"]
    assert model.command(dimmer, infos["wz_Deckenlicht"], "level", 500) == ["pct 100"]
    blind = tiles["wz_Rollladen"]
    assert model.command(blind, infos["wz_Rollladen"], "toggle") == ["pct 0"]
    assert model.command(blind, infos["wz_Rollladen"], "stop") == ["stop"]
    heat = tiles["wz_Heizung"]
    assert model.command(heat, infos["wz_Heizung"], "target", "21.3") == [
        "desired-temp 21.5"
    ]
    # never anything else than the tile allows
    assert model.command(heat, infos["wz_Heizung"], "delete") == []
    with pytest.raises(ValueError):
        model.command(heat, infos["wz_Heizung"], "target", "x; shutdown")
    contact = tiles["wz_Fenster"]
    assert model.command(contact, infos["wz_Fenster"], "toggle") == []
    lock = tiles["fl_Haustuer"]
    assert model.command(lock, infos["fl_Haustuer"], "unlock") == ["unlock"]


def test_zigbee2mqtt_dimmer_channel():
    # MQTT2_DEVICE of the second channel of a zigbee2mqtt dimmer: brightness
    # 0..254 stays when the light is off
    info = {
        "NAME": "light_ch2",
        "TYPE": "MQTT2_DEVICE",
        "room": "Wohnzimmer",
        "sets": "on:noArg off:noArg toggle:noArg brightness:colorpicker,BRI,0,1,254",
        "readings": {"state": "off", "brightness": "254", "action": "off_l1"},
        "attrs": {"genericDeviceType": "light"},
    }
    item = model.tile(info)
    assert item["kind"] == "dimmer"
    assert item["state"]["on"] is False
    # until the device confirms the command of the tablet: unknown, not on
    # because of the brightness
    info["readings"]["state"] = "set_off"
    assert "on" not in model.tile(info)["state"]
    # 127 of 254 is half
    info["readings"].update(state="on", brightness="127")
    assert model.tile(info)["state"] == {"on": True, "level": 50}
    assert model.command(item, info, "level", 50) == ["brightness 127"]
    assert model.command(item, info, "level", 100) == ["brightness 254"]
    assert model.command(item, info, "level", 0) == ["off"]


def test_doorbell_and_energy_helpers():
    assert model.is_doorbell({"NAME": "fl_Klingel"})
    assert model.is_doorbell({"NAME": "x", "FHEMPYTYPE": "ring"})
    assert not model.is_doorbell({"NAME": "Licht"})
    assert model.rings("state", "ding")
    assert model.rings("action", "single")
    assert not model.rings("battery", "on")
    assert not model.rings("state", "idle")
    assert model.watts("3.4") == 3400
    assert model.watts("1200 W") == 1200
    assert model.watts("1.5 kW") == 1500
    assert model.watts(None) is None


def test_filter_rooms():
    fake = FakeFhem()
    data = model.build(fake.infos(fake.devices))
    kids = model.filter_rooms(data, ["Bad"])
    assert [r["name"] for r in kids["rooms"]] == ["Bad"]
    assert set(kids["tiles"]) == {"bad_Fenster", "bad_Heizung"}
    assert kids["scenes"] == []
    assert model.filter_rooms(data, []) is data


def test_clean_layout_and_opener():
    layout = clean_layout(
        {
            "hidden_tiles": ["a", 1],
            "room_order": "nope",
            "tile_order": {"Bad": ["x"], "Küche": "y"},
            "theme": "light",
            "evil": ["x"],
        }
    )
    assert layout == {
        "hidden_tiles": ["a", "1"],
        "tile_order": {"Bad": ["x"]},
        "theme": "light",
    }
    assert clean_layout("x") == {}
    assert parse_opener("Opener on") == ("Opener", "on")
    assert parse_opener("Opener") is None


@pytest.mark.asyncio
async def test_cameras_of_other_modules(module, mocker):
    cameras = {"main": {"label": "Lawn", "camera": True}}
    two = {
        "wide": {"label": "Wide", "camera": True},
        "zoom": {"label": "", "camera": True},
    }
    robot = {"map": {"label": "Map", "camera": False}}
    module.camera_devices = await module.name_cameras(
        {"Garden": cameras, "Gate": two, "Robot": robot}
    )
    assert module.camera_devices == {
        "Garden": ("Garden", "main"),
        "Gate Wide": ("Gate", "wide"),
        "Gate zoom": ("Gate", "zoom"),
    }
    assert module.door()["cameras"] == ["Garden", "Gate Wide", "Gate zoom"]
    await module.show_cameras()
    assert mock_fhem.readings[NAME]["cameras"] == "Garden,Gate Wide,Gate zoom"

    async def fetch(device, picture, width):
        assert (device, picture) == ("Gate", "wide")
        return "image/jpeg", b"picture"

    mocker.patch.object(dash_module.pictures, "fetch", fetch)
    _, body = await pair(module)
    auth = {"Authorization": f"Bearer {body['token']}"}
    async with aiohttp.ClientSession() as session:
        url = base(module) + "api/snapshot?stream="
        async with session.get(url + "Gate Wide", headers=auth) as resp:
            assert await resp.read() == b"picture"

        async def live(device, picture, offer):
            assert (device, picture, offer) == ("Gate", "wide", "offer")
            return "answer", False

        mocker.patch.object(dash_module.pictures, "live", live)
        rtc = base(module) + "api/webrtc?stream=Gate Wide"
        async with session.post(rtc, headers=auth, data="offer") as resp:
            assert await resp.text() == "answer"
        async with session.get(url + "Other", headers=auth) as resp:
            assert resp.status == 404
        async with session.get(url + "Gate Wide") as resp:
            assert resp.status in (401, 403)


def test_go2rtc_config():
    cameras = go2rtc.parse_cameras(
        "Door=rtsp://u:p@1.2.3.4/s1 b%d=x Garden=onvif://5.6.7.8"
    )
    assert cameras == {"Door": "rtsp://u:p@1.2.3.4/s1", "Garden": "onvif://5.6.7.8"}
    config = json.loads(go2rtc.config_text(cameras))
    assert config["api"]["listen"].startswith("127.0.0.1:")
    assert config["streams"] == cameras


def test_pair_codes(module):
    code = module.new_pair_code()
    assert len(code) == 6
    assert module.check_pair_code(code)
    # only once
    assert not module.check_pair_code(code)
    # too many wrong codes: even a right one is refused for a minute
    good = module.new_pair_code()
    for _ in range(dash_module.PAIR_FAILS_MAX):
        module.check_pair_code("000000x")
    assert not module.check_pair_code(good)


@pytest.mark.asyncio
async def test_pair_and_websocket(module):
    status, answer = await pair(module, "123")
    assert status == 403
    status, answer = await pair(module)
    assert status == 200
    token = answer["token"]
    assert answer["tablet"]["name"] == "Tablet1"
    # only the hash of the token is stored
    stored = json.loads(mock_fhem.readings[NAME][".tablets"])
    assert token not in json.dumps(stored)

    async with aiohttp.ClientSession() as session:
        ws, welcome = await connect(session, module, "wrong")
        assert welcome["type"] == "unknown"
        await ws.close()

        ws, welcome = await connect(session, module, token)
        assert welcome["type"] == "welcome"
        assert "wz_Deckenlicht" in welcome["tiles"]
        assert welcome["header"]["weather"]["temperature"] == 9

        await ws.send_json(
            {"type": "setup", "place": "door", "room": "Flur", "name": "Flur Tür"}
        )
        tablet = (await next_of(ws, "tablet"))["tablet"]
        assert tablet["place"] == "door" and tablet["name"] == "Flur Tür"

        # tap on the light: FHEM gets set, all tablets get the new state
        await ws.send_json(
            {"type": "action", "id": "wz_Deckenlicht", "action": "toggle"}
        )
        tile = (await next_of(ws, "tile"))["tile"]
        assert tile["id"] == "wz_Deckenlicht" and tile["state"]["on"] is False
        assert "wz_Deckenlicht off" in module.fake.sets

        # nothing else than the commands of the tiles
        await ws.send_json({"type": "action", "id": "global", "action": "toggle"})
        await ws.send_json({"type": "action", "id": "fl_Haustuer", "action": "delete"})
        await asyncio.sleep(0.1)
        assert not any(
            s.startswith(("global", "fl_Haustuer")) for s in module.fake.sets
        )

        # per tablet layout
        await ws.send_json({"type": "layout", "layout": {"hidden_rooms": ["Bad"]}})
        tablet = (await next_of(ws, "tablet"))["tablet"]
        assert tablet["layout"] == {"hidden_rooms": ["Bad"]}

        # doorbell
        await module.handle_event("fl_Klingel", "state", "ding")
        ring = await next_of(ws, "ring")
        assert ring["name"] == "Klingel"
        await ws.close()


@pytest.mark.asyncio
async def test_restricted_tablet(module):
    _, answer = await pair(module)
    token = answer["token"]
    await module.set_tablet_rooms(module.hash, {"tablet": "Tablet1", "rooms": "Bad"})
    await module.set_tablet_readonly(
        module.hash, {"tablet": "Tablet1", "readonly": "1"}
    )
    async with aiohttp.ClientSession() as session:
        ws, welcome = await connect(session, module, token)
        assert set(welcome["tiles"]) == {"bad_Fenster", "bad_Heizung"}
        await ws.send_json(
            {"type": "action", "id": "bad_Heizung", "action": "target", "value": 20}
        )
        await asyncio.sleep(0.1)
        assert module.fake.sets == []
        await module.set_tablet_readonly(
            module.hash, {"tablet": "Tablet1", "readonly": "0"}
        )
        # other rooms stay forbidden
        await ws.send_json(
            {"type": "action", "id": "wz_Deckenlicht", "action": "toggle"}
        )
        await ws.send_json({"type": "action", "action": "all_off", "room": None})
        await asyncio.sleep(0.1)
        assert module.fake.sets == []
        await ws.close()


@pytest.mark.asyncio
async def test_remove_tablet(module):
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await module.set_remove_tablet(module.hash, {"tablet": "Tablet1"})
        await asyncio.sleep(0.1)
        assert ws.closed or (await ws.receive(timeout=2)).type in (
            aiohttp.WSMsgType.CLOSE,
            aiohttp.WSMsgType.CLOSED,
            aiohttp.WSMsgType.CLOSING,
        )
        ws, welcome = await connect(session, module, answer["token"])
        assert welcome["type"] == "unknown"
        await ws.close()


@pytest.mark.asyncio
async def test_static_and_api_auth(module):
    async with aiohttp.ClientSession() as session:
        async with session.get(base(module)) as resp:
            assert resp.status == 200
            assert "app.js" in await resp.text()
        async with session.get(base(module) + "app.js") as resp:
            assert resp.status == 200
        async with session.get(base(module) + "..%2Fdashboard.py") as resp:
            assert resp.status == 404
        async with session.get(base(module) + "api/timeline") as resp:
            assert resp.status == 401
        async with session.post(
            base(module) + "api/pair",
            json={"code": module.new_pair_code()},
            headers={"Origin": "http://evil.example"},
        ) as resp:
            assert resp.status == 403


@pytest.mark.asyncio
async def test_detail_page(module):
    # segno for the QR code
    await check_and_install_dependencies("dashboard")
    page = module.setup_html()
    assert "data:image/png;base64" in page
    assert str(module._attr_port) in page


@pytest.mark.asyncio
async def test_detail_page_while_starting(mocker):
    # FHEMWEB can ask for the device page before Define is done
    mock_fhem.mock_module(mocker)
    mod = dashboard(logging.getLogger(__name__))
    mod.hash = {"NAME": NAME}
    mocker.patch("fhempy.lib.generic.FhemModule.FW_detailFn", return_value="")
    page = await mod.FW_detailFn({"NAME": NAME}, [], {})
    assert "starting" in page
    assert mod.url().endswith(f":{dash_module.DEFAULT_PORT}/")


@pytest.mark.asyncio
async def test_reload_sends_model_only_on_changes(module, mocker):
    # helper devices come and go in FHEM, the tablets must not redraw for them
    module.tablets["t1"] = {"id": "t1", "name": "Wall"}
    connected = mocker.patch.object(module, "connected", return_value=[("ws", "t1")])
    send = mocker.patch.object(module, "send", mocker.AsyncMock())
    await module.reload()
    send.assert_not_called()
    module.fake.devices["ku_Licht"]["readings"]["state"] = "off"
    await module.reload()
    assert send.await_args.args[1]["type"] == "model"
    connected.return_value = []


def test_sparks_temperature_and_humidity_per_device():
    trends = [
        {"device": "wz_Heizung", "reading": "desired-temp", "points": [20, 21]},
        {
            "device": "wz_Heizung",
            "reading": "measured-temp",
            "points": [20.5, None, 21],
        },
        {
            "device": "wz_Heizung",
            "reading": "humidity",
            "points": [[0, 48], [3600, 50]],
        },
        {"device": "kue_Klima", "reading": "temperature", "points": [22, None]},
        {"device": "other", "reading": "temperature", "points": [1, 2]},
    ]
    result = model.sparks(trends, {"wz_Heizung", "kue_Klima"})
    assert result == {"wz_Heizung": {"t": [20.5, None, 21], "h": [48, 50]}}


def test_room_suggestions_and_moves():
    rooms = ["Bad", "Wohnzimmer"]
    assert model.suggest_room({"NAME": "wz_Lampe"}, rooms) == "Wohnzimmer"
    assert model.suggest_room({"NAME": "Licht_Badezimmer"}, rooms) == "Bad"
    assert model.suggest_room({"NAME": "x", "alias": "Lampe Bad"}, rooms) == "Bad"
    assert model.suggest_room({"NAME": "ku_Licht"}, rooms) == "Küche"
    assert model.suggest_room({"NAME": "Steckdose"}, rooms) == ""
    assert model.moved_rooms("Licht,Wohnzimmer,fhempy", "Licht", "Küche") == (
        "Küche,Wohnzimmer,fhempy"
    )
    assert model.moved_rooms("fhempy", "", "Bad") == "Bad,fhempy"
    assert model.moved_rooms("Bad", "Bad", "") == ""
    assert model.moved_rooms("Bad,Flur", "Bad", "Flur") == "Flur"
    assert model.clean_room(" Gäste WC ") == "Gäste WC"
    assert model.clean_room("Bad,Flur") is None
    assert model.clean_room("Bad; delete x") is None
    assert model.clean_room("hidden") is None
    assert model.clean_room("", allow_empty=True) == ""
    layout = {"room_order": ["Bad", "Flur"], "tile_order": {"Bad": ["a"]}}
    assert model.renamed_layout(layout, "Bad", "Badezimmer") == {
        "room_order": ["Badezimmer", "Flur"],
        "tile_order": {"Badezimmer": ["a"]},
    }


@pytest.mark.asyncio
async def test_arrange_rooms(module):
    module.fake.devices["wz_Stehlampe2"] = fake_home.device(
        "dummy", "fhempy", "on off", {"state": "off"}
    )
    module.fake.devices["Lampe_versteckt"] = fake_home.device(
        "dummy", "hidden", "on off", {"state": "off"}
    )
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, welcome = await connect(session, module, answer["token"])
        assert welcome["tablet"]["arrange"] is True
        await ws.send_json({"type": "rooms_setup"})
        setup = await next_of(ws, "rooms_setup")
        unassigned = {d["id"]: d for d in setup["unassigned"]}
        assert unassigned["wz_Stehlampe2"]["suggestion"] == "Wohnzimmer"
        assert "Lampe_versteckt" not in unassigned
        assert "Bad" in [r["name"] for r in setup["rooms"]]

        move = {"type": "move_device", "id": "wz_Stehlampe2", "from": ""}
        await ws.send_json({**move, "to": "Wohnzimmer"})
        setup = await next_of(ws, "rooms_setup")
        assert module.fake.devices["wz_Stehlampe2"]["room"] == "Wohnzimmer,fhempy"
        assert "wz_Stehlampe2" not in [d["id"] for d in setup["unassigned"]]

        # FHEM commands can't be smuggled in with a room name
        move = {"type": "move_device", "id": "bad_Fenster", "from": "Bad"}
        await ws.send_json({**move, "to": "x;shutdown"})
        await next_of(ws, "rooms_setup")
        assert module.fake.devices["bad_Fenster"]["room"] == "Bad"

        module.tablets[welcome["tablet"]["id"]]["layout"] = {"room_order": ["Bad"]}
        await ws.send_json({"type": "rename_room", "from": "Bad", "to": "Badezimmer"})
        setup = await next_of(ws, "rooms_setup")
        assert module.fake.devices["bad_Fenster"]["room"] == "Badezimmer"
        assert "Badezimmer" in [r["name"] for r in setup["rooms"]]
        tablet = module.tablets[welcome["tablet"]["id"]]
        assert tablet["layout"]["room_order"] == ["Badezimmer"]
        await ws.close()


@pytest.mark.asyncio
async def test_restricted_tablet_cannot_arrange_rooms(module):
    _, answer = await pair(module)
    await module.set_tablet_rooms(module.hash, {"tablet": "Tablet1", "rooms": "Bad"})
    async with aiohttp.ClientSession() as session:
        ws, welcome = await connect(session, module, answer["token"])
        assert welcome["tablet"]["arrange"] is False
        await ws.send_json({"type": "rename_room", "from": "Bad", "to": "Badezimmer"})
        await ws.send_json({"type": "rooms_setup"})
        await asyncio.sleep(0.2)
        assert module.fake.devices["bad_Fenster"]["room"] == "Bad"
        await ws.close()


def test_all_off_leaves_heating_on():
    infos = {
        "Heizstab": {
            "NAME": "Heizstab",
            "TYPE": "dummy",
            "room": "Keller",
            "sets": "on off",
            "readings": {"state": "on"},
        },
        "Plug_TV": {
            "NAME": "Plug_TV",
            "TYPE": "dummy",
            "room": "Keller",
            "sets": "on off",
            "readings": {"state": "on"},
        },
        "sw1": {
            "NAME": "sw1",
            "TYPE": "dummy",
            "room": "Keller",
            "alias": "FRITZ!Box",
            "sets": "on off",
            "readings": {"state": "on"},
        },
        "Heimtheater": {
            "NAME": "Heimtheater",
            "TYPE": "dummy",
            "room": "Keller",
            "sets": "on off",
            "readings": {"state": "on"},
        },
    }
    tiles = model.build(infos)["tiles"]
    assert sorted(model.all_off(tiles)) == ["Heimtheater", "Plug_TV"]
    kept = {r["id"]: r["keep_on"] for r in model.running(tiles)}
    assert kept["Heizstab"] is True and kept["Plug_TV"] is False
    # chosen on a tablet: only these stay on
    tiles = model.build(infos, keep_on={"Plug_TV"})["tiles"]
    assert sorted(model.all_off(tiles)) == ["Heimtheater", "Heizstab", "sw1"]


@pytest.mark.asyncio
async def test_keep_on_from_tablet(module):
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "keep_on", "id": "ku_Kaffeemaschine", "keep": True})
        model_msg = await next_of(ws, "model")
        assert model_msg["tiles"]["ku_Kaffeemaschine"]["keep_on"] is True
        assert "ku_Kaffeemaschine" in module._attr_keep_on
        await ws.send_json({"type": "action", "action": "all_off", "room": None})
        await asyncio.sleep(0.2)
        assert not any(s.startswith("ku_Kaffeemaschine") for s in module.fake.sets)
        await ws.close()


def test_christmas_season():
    import datetime

    assert model.first_advent(2026) == datetime.date(2026, 11, 29)
    # Christmas Eve on a Sunday is the fourth Sunday of Advent
    assert model.first_advent(2023) == datetime.date(2023, 12, 3)
    assert not model.christmas_season(datetime.date(2026, 11, 28))
    assert model.christmas_season(datetime.date(2026, 11, 29))
    assert model.christmas_season(datetime.date(2027, 1, 6))
    assert not model.christmas_season(datetime.date(2027, 1, 7))
    assert model.christmas_season(datetime.date(2026, 7, 1), "on")
    assert not model.christmas_season(datetime.date(2026, 12, 24), "off")
    fake = FakeFhem()
    infos = fake.infos(fake.devices)
    tiles = model.build(infos, christmas={"ku_Kaffeemaschine", "Kalender"})["tiles"]
    assert tiles["ku_Kaffeemaschine"]["christmas"] is True
    assert "christmas" not in tiles["wz_Deckenlicht"]
    head = model.christmas_header(datetime.date(2026, 12, 20), "auto", tiles)
    assert head == {
        "season": True,
        "mode": "auto",
        "days": 4,
        "ids": ["ku_Kaffeemaschine"],
    }
    after = model.christmas_header(datetime.date(2026, 12, 25), "x", tiles)
    assert after["days"] is None and after["mode"] == "auto"
    running = {r["id"]: r["christmas"] for r in model.running(tiles)}
    assert running["ku_Kaffeemaschine"] is True
    # a name is only a hint for a suggestion
    assert model.christmas_hint({"NAME": "Lichterkette_Balkon"})
    assert not model.christmas_hint({"NAME": "Stehlampe", "alias": ""})


@pytest.mark.asyncio
async def test_christmas_from_tablet_and_set(module):
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "christmas", "id": "ku_Kaffeemaschine", "on": True})
        model_msg = await next_of(ws, "model")
        assert model_msg["tiles"]["ku_Kaffeemaschine"]["christmas"] is True
        assert module._attr_christmas == "ku_Kaffeemaschine"
        await ws.send_json({"type": "christmas", "season": "on"})
        head = await next_of(ws, "header")
        assert head["header"]["christmas"]["season"] is True
        await ws.send_json({"type": "christmas", "season": "never"})
        await ws.close()
    assert module._attr_christmas_season == "on"
    module.fake.sets.clear()
    await module.set_christmas_lights(module.hash, {"state": "off"})
    assert module.fake.sets == ["ku_Kaffeemaschine off"]
    with pytest.raises(ValueError):
        await module.set_christmas_lights(module.hash, {"state": "blink"})


def test_arrangement_only_offers_devices_shown_on_tablets():
    infos = {
        "di_Licht": {"NAME": "di_Licht", "TYPE": "DOIF", "room": "", "sets": ""},
        "at_Abend": {"NAME": "at_Abend", "TYPE": "at", "room": "", "sets": ""},
        "Lampe": {"NAME": "Lampe", "TYPE": "dummy", "room": "", "sets": "on off"},
    }
    data = model.arrangement(infos)
    assert [d["id"] for d in data["unassigned"]] == ["Lampe"]


def test_idle_devices_when_arranging():
    now = model.datetime.datetime(2026, 11, 2, 12, 0, 0)
    infos = {
        "old": {
            "NAME": "old",
            "TYPE": "dummy",
            "room": "Bad",
            "sets": "on off",
            "readings": {"state": "off"},
            "last": "2026-09-01 10:00:00",
        },
        "new": {
            "NAME": "new",
            "TYPE": "dummy",
            "room": "Bad",
            "sets": "on off",
            "readings": {"state": "off"},
            "last": "2026-10-30 10:00:00",
        },
        "none": {"NAME": "none", "TYPE": "dummy", "room": "", "sets": "on off"},
    }
    data = model.arrangement(infos, now)
    devices = {d["id"]: d for d in data["rooms"][0]["devices"]}
    assert devices["old"]["idle"] == 62
    assert "idle" not in devices["new"]
    assert "idle" not in data["unassigned"][0]


@pytest.mark.asyncio
async def test_delete_idle_device(module):
    module.fake.devices["alt_Lampe"] = fake_home.device(
        "dummy", "Bad", "on off", {"state": "off"}
    )
    module.fake.devices["alt_Lampe"]["idle_minutes"] = 60 * 24 * 90
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "rooms_setup"})
        setup = await next_of(ws, "rooms_setup")
        bad = next(r for r in setup["rooms"] if r["name"] == "Bad")
        assert next(d for d in bad["devices"] if d["id"] == "alt_Lampe")["idle"] >= 89
        # only devices offered there can be deleted, never the dashboard
        await ws.send_json({"type": "delete_device", "id": NAME})
        await next_of(ws, "rooms_setup")
        await ws.send_json({"type": "delete_device", "id": "alt_Lampe"})
        setup = await next_of(ws, "rooms_setup")
        assert "alt_Lampe" not in module.fake.devices
        bad = next(r for r in setup["rooms"] if r["name"] == "Bad")
        assert "alt_Lampe" not in [d["id"] for d in bad["devices"]]
        await ws.close()


def test_presence_people_with_arrival_and_departure():
    infos = {
        "rr_A": {
            "NAME": "rr_A",
            "TYPE": "ROOMMATE",
            "alias": "Anna",
            "readings": {"state": "awoken", "lastArrival": "2026-11-02 18:42:00"},
            "times": {"state": "2026-11-02 20:00:00"},
        },
        "rr_L": {
            "NAME": "rr_L",
            "TYPE": "ROOMMATE",
            "alias": "Lea",
            "readings": {"state": "absent"},
            "times": {"state": "2026-11-01 07:10:00"},
        },
    }
    people = model.presence(infos)["people"]
    assert [(p["name"], p["home"], p["since"]) for p in people] == [
        ("Anna", True, "2026-11-02 18:42:00"),
        ("Lea", False, "2026-11-01 07:10:00"),
    ]


@pytest.mark.asyncio
async def test_tablet_without_timeline(module):
    async def day(d):
        return {
            "day": d,
            "periods": [{"start": "2026-10-01", "end": "2026-10-05"}],
            "entries": [
                {"ts": 1, "text": "Light on", "room": "Wohnzimmer"},
                {"ts": 2, "text": "Door open", "room": "Flur,Haus"},
            ],
            "trends": [],
        }

    async def history(device):
        return {"activity": [{"segments": []}], "trends": [], "to": 10}

    module.timeline_day = day
    module.timeline_device_history = history
    _, answer = await pair(module)
    auth = {"Authorization": "Bearer " + answer["token"]}
    tile = next(iter(module.data["tiles"]))
    async with aiohttp.ClientSession() as session:
        async with session.get(base(module) + "api/timeline", headers=auth) as resp:
            assert resp.status == 200
            assert len((await resp.json())["entries"]) == 2
        # a tablet for some rooms only sees what happened there
        await module.set_tablet_rooms(
            module.hash, {"tablet": "Tablet1", "rooms": "Wohnzimmer"}
        )
        async with session.get(base(module) + "api/timeline", headers=auth) as resp:
            data = await resp.json()
            assert [e["text"] for e in data["entries"]] == ["Light on"]
            assert data["periods"] == []
        await module.set_tablet_rooms(
            module.hash, {"tablet": "Tablet1", "rooms": "all"}
        )
        await module.set_tablet_timeline(
            module.hash, {"tablet": "Tablet1", "timeline": "0"}
        )
        ws, welcome = await connect(session, module, answer["token"])
        assert welcome["tablet"]["timeline"] is False
        await ws.close()
        async with session.get(base(module) + "api/timeline", headers=auth) as resp:
            assert resp.status == 403
        async with session.get(
            base(module) + "api/history?id=" + tile, headers=auth
        ) as resp:
            data = await resp.json()
            assert "activity" not in data and data["to"] == 10
        assert "(no timeline)" in module.setup_html()
        await module.set_tablet_timeline(
            module.hash, {"tablet": "Tablet1", "timeline": "1"}
        )
        async with session.get(base(module) + "api/timeline", headers=auth) as resp:
            assert resp.status == 200


@pytest.mark.asyncio
async def test_event_filter_and_global_events(module):
    import re

    flt = re.compile(module.event_filter())
    assert flt.search("wz_Deckenlicht:state: on")
    assert flt.search("global:DEFINED at_1")
    assert not flt.search("wz_Deckenlicht:linkquality: 120")
    assert not flt.search("wz_Deckenlicht:state_x: 1")
    # state events without "state: "
    assert flt.search("wz_Deckenlicht:off")
    assert flt.search("wz_Deckenlicht:on-for-timer 12:30")
    # set_off until the device confirms: the tile stays as it was
    await module.handle_event("wz_Deckenlicht", "state", "set_off")
    assert module.data["tiles"]["wz_Deckenlicht"]["state"]["on"] is True
    await module.handle_event("wz_Deckenlicht", "state", "off")
    assert module.data["tiles"]["wz_Deckenlicht"]["state"]["on"] is False

    reloads = []
    module.schedule_reload = lambda names=None: reloads.append(names)
    # helper devices FHEM defines and deletes all the time: no reading again
    await module.handle_global_event("global", "state", "DEFINED at_123")
    await module.handle_global_event("global", "state", "DELETED at_123")
    await module.handle_global_event("global", "state", "MODIFIED at_7")
    assert reloads == []
    await module.handle_global_event("global", "state", "DELETED wz_Deckenlicht")
    await module.handle_global_event("global", "state", "ATTR wz_Deckenlicht room Bad")
    await module.handle_global_event(
        "global", "state", "ATTR wz_Deckenlicht alias Licht"
    )
    # only the changed device, except for rooms: other devices might be shown
    assert reloads == [["wz_Deckenlicht"], None, ["wz_Deckenlicht"]]


@pytest.mark.asyncio
async def test_change_of_one_device_reads_only_this_device(module, mocker):
    """a full reload kept FHEM busy for ~0.5s on a Raspberry Pi 2, for every
    modified DOIF or changed alias"""
    resolve = mocker.spy(module, "resolve_devices")
    fetch = mocker.spy(module, "fetch_infos")
    module.fake.devices["wz_Deckenlicht"]["alias"] = "Neues Licht"
    await module.reload({"wz_Deckenlicht"})
    resolve.assert_not_called()
    assert fetch.call_args.args[0] == ["wz_Deckenlicht"]
    assert module.infos["wz_Deckenlicht"]["alias"] == "Neues Licht"
    assert len(module.infos) > 1
    # deleted: gone from the tiles
    del module.fake.devices["wz_Deckenlicht"]
    await module.reload({"wz_Deckenlicht"})
    assert "wz_Deckenlicht" not in module.infos
    assert "wz_Deckenlicht" not in module.data["tiles"]
    # unknown device: everything is read
    await module.reload({"new_device"})
    resolve.assert_called_once()


@pytest.mark.asyncio
async def test_all_off_only_devices_the_tablet_shows(module):
    _, answer = await pair(module)
    on = model.all_off(module.data["tiles"])
    assert len(on) >= 2
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json(
            {"type": "action", "action": "all_off", "room": None, "ids": on[:1]}
        )
        await asyncio.sleep(0.2)
        switched = [s.split(" ")[0] for s in module.fake.sets]
        assert switched == on[:1]
        await ws.close()


BOSE_SETS = (
    "on off play pause stop playpause nextTrack prevTrack channel:1,2,3,4,5,6"
    " volume:slider,0,1,100 mute:on,off"
)


def bose(**readings):
    values = {
        "state": "playing",
        "playStatus": "PLAY_STATE",
        "artStatus": "IMAGE_PRESENT",
        "art": "http://speaker.local/art/station.png",
        "artist": "Artist",
        "track": "Track",
        "stationName": "Station Two",
        "channel": "2",
        "volume": "24",
        "channel_01": "Station One",
        "channel_02": "Station Two",
        "channel_03": "-",
    }
    values.update(readings)
    return fake_home.device("BOSEST", "Wohnzimmer", BOSE_SETS, values)


def test_media_players():
    from fhempy.lib.dashboard import media

    cast = fake_home.device(
        "fhempy",
        "Küche",
        "play pause stop next prev volume:slider,0,1,100 playFavorite:1,2,3",
        {
            "state": "paused",
            "mediaTitle": "Song",
            "mediaArtist": "Band",
            "mediaImageUrl": "https://img.example/cover.jpg",
        },
        fhempytype="googlecast",
    )
    cast["NAME"] = "cast"
    speaker = bose()
    speaker["NAME"] = "speaker"
    assert model.kind_of(cast) == "media" and model.kind_of(speaker) == "media"
    # a plain switch with on/off stays a switch
    assert model.kind_of({"NAME": "x", "sets": "on off", "readings": {}}) == "switch"
    # play and pause plus next is enough without a known type
    assert media.is_media({"TYPE": "dummy", "sets": "play pause next", "attrs": {}})

    state = model.tile_state("media", speaker)
    assert state["playing"] and state["on"] and state["channel"] == 2
    assert state["title"] == "Track" and state["station"] == "Station Two"
    assert [p["n"] for p in state["presets"]] == [1, 2]
    assert state["art"] == media.art_key("http://speaker.local/art/station.png")
    # BOSEST: 'online' is switched off
    off = bose(state="online", playStatus="STANDBY")
    off["NAME"] = "speaker"
    assert model.tile_state("media", off)["on"] is False
    assert media.command(off, "toggle") == ["on"]

    cast_state = model.tile_state("media", cast)
    assert cast_state["paused"] and not cast_state["playing"]
    assert cast_state["title"] == "Song" and cast_state["artist"] == "Band"

    item = model.tile(speaker, "Wohnzimmer")
    assert item["media"] == {"next": True, "prev": True, "volume": True, "power": True}
    assert model.command(item, speaker, "toggle") == ["pause"]
    assert model.command(item, speaker, "next") == ["nextTrack"]
    assert model.command(item, speaker, "prev") == ["prevTrack"]
    assert model.command(item, speaker, "volume", 130) == ["volume 100"]
    assert model.command(item, speaker, "preset", 1) == ["channel 1"]
    # empty presets and free commands are not allowed
    assert model.command(item, speaker, "preset", 3) == []
    assert model.command(item, speaker, "preset", "1; shutdown") == ["channel 1"]
    assert model.command(item, speaker, "shutdown") == []
    cast_item = model.tile(cast, "Küche")
    assert model.command(cast_item, cast, "toggle") == ["play"]
    assert model.command(cast_item, cast, "next") == ["next"]
    assert model.command(cast_item, cast, "preset", 2) == ["playFavorite 2"]

    # only http(s) covers
    bad = bose(art="javascript:alert(1)")
    assert media.art_url(bad) is None
    assert media.art_url(bose(artStatus="SHOW_DEFAULT_IMAGE")) is None


def test_learn_preset_art():
    from fhempy.lib.dashboard import media

    old = "http://speaker.local/art/old.png"
    one = "http://speaker.local/art/one.png"
    song = "http://speaker.local/art/song.png"
    known = {}
    learner = media.PresetArtLearner()
    # first event since the start: the cover may still be the old station's
    assert not learner.update(known, bose(channel="1", art=old), 0)
    assert learner.update(known, bose(channel="1", art=one), 1)
    assert known == {"1": one}
    # later covers of a playlist on the preset don't replace the logo
    assert not learner.update(known, bose(channel="1", art=song), 100)
    assert known == {"1": one}
    # after a restart a known logo isn't replaced by the next song
    learner = media.PresetArtLearner()
    assert not learner.update(known, bose(channel="1", art=one), 200)
    assert not learner.update(known, bose(channel="1", art=song), 210)
    assert known == {"1": one}
    info = bose(channel="1", art=one)
    info["preset_art"] = known
    presets = media.presets(info)
    assert presets[0]["art"] == media.art_key(one)
    assert "art" not in presets[1]
    # paused or no preset: nothing is learned
    paused = bose(playStatus="PAUSE_STATE", state="paused")
    assert not media.PresetArtLearner().update({}, paused, 0)
    assert not media.PresetArtLearner().update({}, bose(channel=""), 0)


def test_preset_art_not_taken_from_previous_station():
    from fhempy.lib.dashboard import media

    one = "http://speaker.local/art/one.png"
    two = "http://speaker.local/art/two.png"
    song = "http://speaker.local/art/song.png"
    known = {"1": one}
    learner = media.PresetArtLearner()
    learner.update(known, bose(channel="1", art=one), 0)
    # switch to preset 2: the channel comes first, the old cover is still there
    assert not learner.update(known, bose(channel="2", art=one), 100)
    assert "2" not in known
    # then the logo of the new station: learned, a later song cover is not
    assert learner.update(known, bose(channel="2", art=two), 101)
    assert not learner.update(known, bose(channel="2", art=song), 110)
    assert known == {"1": one, "2": two}

    # cover first, channel a moment later: the new cover is still the logo
    known = {}
    learner = media.PresetArtLearner()
    learner.update(known, bose(channel="1", art=one), 0)
    learner.update(known, bose(channel="1", art=two), 100)
    assert learner.update(known, bose(channel="2", art=two), 100.5)
    assert known["2"] == two

    # a wrong logo learned earlier is corrected when the preset is chosen again
    known = {"1": one, "2": one}
    learner = media.PresetArtLearner()
    learner.update(known, bose(channel="1", art=one), 0)
    assert not learner.update(known, bose(channel="2", art=one), 100)
    assert learner.update(known, bose(channel="2", art=two), 102)
    assert known["2"] == two


@pytest.mark.asyncio
async def test_media_cover_through_fhempy(module):
    module.fake.devices["wz_Radio"] = bose()
    await module.reload()
    assert module.data["tiles"]["wz_Radio"]["kind"] == "media"
    loaded = []

    async def fetch(url):
        loaded.append(url)
        return "image/png", b"png"

    module.fetch_image = fetch
    _, answer = await pair(module)
    auth = {"Authorization": "Bearer " + answer["token"]}
    async with aiohttp.ClientSession() as session:
        url = base(module) + "api/image?id=wz_Radio"
        async with session.get(url) as resp:
            assert resp.status == 401
        async with session.get(url, headers=auth) as resp:
            assert resp.status == 200 and await resp.read() == b"png"
        # no covers of other devices, no URLs from the tablet
        async with session.get(
            base(module) + "api/image?id=wz_Deckenlicht", headers=auth
        ) as resp:
            assert resp.status == 404
        async with session.get(url + "&preset=1", headers=auth) as resp:
            assert resp.status == 404
        # the cover of a preset is learned while it plays
        await module.handle_event("wz_Radio", "channel", "1")
        await module.handle_event("wz_Radio", "art", "http://speaker.local/art/one.png")
        assert module.preset_art["wz_Radio"]["1"] == "http://speaker.local/art/one.png"
        assert "wz_Radio" in mock_fhem.readings[NAME][".preset_art"]
        async with session.get(url + "&preset=1", headers=auth) as resp:
            assert resp.status == 200
        presets = module.data["tiles"]["wz_Radio"]["state"]["presets"]
        assert "art" in presets[0]
        # a song cover: the tile also gets the station logo, served as preset=logo
        await module.handle_event(
            "wz_Radio", "art", "http://speaker.local/album/song.jpg"
        )
        state = module.data["tiles"]["wz_Radio"]["state"]
        assert state["logo"] == presets[0]["art"] != state["art"]
        async with session.get(url + "&preset=logo", headers=auth) as resp:
            assert resp.status == 200
        # a tablet for other rooms gets nothing
        await module.set_tablet_rooms(
            module.hash, {"tablet": "Tablet1", "rooms": "Küche"}
        )
        async with session.get(url, headers=auth) as resp:
            assert resp.status == 404
    assert loaded == [
        "http://speaker.local/art/station.png",
        "http://speaker.local/art/one.png",
        "http://speaker.local/art/one.png",
    ]


FAN_SETS = "fan_pct:slider,0,1,100 fan_mode:off,low,medium,high"


def test_fans():
    fan = fake_home.device(
        "dummy",
        "Schlafzimmer",
        "on off " + FAN_SETS,
        {"state": "on", "fan_pct": "66", "fan_mode": "medium"},
        attrs={"genericDeviceType": "fan"},
    )
    fan["NAME"] = "fan"
    item = model.tile(fan, "Schlafzimmer")
    assert item["kind"] == "fan" and item["fan"] is True
    assert item["state"]["on"] and item["state"]["mode"] == "medium"
    assert model.command(item, fan, "toggle") == ["fan_mode off"]
    assert model.command(item, fan, "fan_percent", 120) == ["fan_pct 100"]
    assert model.command(item, fan, "fan_mode", "low") == ["fan_mode low"]
    with pytest.raises(ValueError):
        model.command(item, fan, "fan_mode", "turbo; shutdown")
    off = dict(fan, readings={"state": "off", "fan_pct": "0", "fan_mode": "off"})
    off_item = model.tile(off, "Schlafzimmer")
    assert not off_item["state"]["on"]
    assert model.command(off_item, off, "toggle") == ["fan_mode medium"]
    assert "fan_pct" in model.READINGS and "fan_mode" in model.READINGS

    # a ceiling fan with light stays a light, the fan is a part of it
    ceiling = fake_home.device(
        "mantra_ble",
        "Wohnzimmer",
        "on off pct:slider,0,1,100 " + FAN_SETS,
        {"state": "on", "pct": "40", "fan_pct": "33", "fan_mode": "low"},
    )
    ceiling["NAME"] = "ceiling"
    light = model.tile(ceiling, "Wohnzimmer")
    assert light["kind"] == "dimmer" and light["fan"] is True
    assert light["state"]["fan"]["mode"] == "low"
    assert model.command(light, ceiling, "fan_mode", "high") == ["fan_mode high"]
    assert model.command(light, ceiling, "level", 60) == ["pct 60"]
    # lights without fan know no fan commands
    plain = model.tile(
        fake_home.DEVICES["wz_Deckenlicht"] | {"NAME": "x"}, "Wohnzimmer"
    )
    assert "fan" not in plain
    assert model.command(plain, {"sets": "on off pct"}, "fan_mode", "high") == []


def doif_with_inputs():
    doif = fake_home.device(
        "DOIF",
        "Garten",
        "Dauer Modus Start Notiz Los disable enable checkall cmd_1",
        {"state": "cmd_1", "Dauer": "15", "Modus": "auto", "Start": "06:30"},
        attrs={
            "readingList": "Dauer Modus Start Notiz",
            "setList": "Dauer:slider,5,5,60 Modus:auto,an,aus Start:time"
            " Notiz:textField Los:noArg disable:noArg Licht:on,off",
        },
    )
    doif["NAME"] = "di_Garten"
    return doif


def test_doif_inputs():
    from fhempy.lib.dashboard import inputs

    doif = doif_with_inputs()
    item = model.tile(doif, "Garten")
    assert item["kind"] == "inputs"
    assert [(i["name"], i["type"]) for i in item["inputs"]] == [
        ("Dauer", "slider"),
        ("Modus", "select"),
        ("Start", "time"),
        ("Notiz", "text"),
        ("Los", "button"),
        ("Licht", "switch"),
    ]
    assert item["state"]["values"] == {"Dauer": "15", "Modus": "auto", "Start": "06:30"}
    assert {"Dauer", "Modus", "Notiz"} <= model.device_readings(doif)

    def run(name, value):
        return model.command(item, doif, "input", {"name": name, "value": value})

    assert run("Dauer", 33) == ["Dauer 35"]
    assert run("Dauer", 500) == ["Dauer 60"]
    assert run("Modus", "an") == ["Modus an"]
    assert run("Start", "7:05") == ["Start 7:05"]
    assert run("Notiz", "Tomaten") == ["Notiz Tomaten"]
    assert run("Los", None) == ["Los"]
    for name, value in (
        ("Modus", "kaputt"),
        ("Start", "25:00"),
        ("Dauer", "viel"),
        ("Notiz", "a\nb"),
    ):
        with pytest.raises(ValueError):
            run(name, value)
    # only the inputs, no DOIF commands or other actions
    assert run("disable", None) == []
    assert run("cmd_1", None) == []
    assert model.command(item, doif, "toggle") == []
    # a DOIF without setList is no tile
    plain = dict(doif, attrs={})
    assert not inputs.has_inputs(plain)


@pytest.mark.asyncio
async def test_doif_inputs_live(module):
    module.fake.devices["di_Garten"] = doif_with_inputs()
    await module.reload()
    assert module.data["tiles"]["di_Garten"]["kind"] == "inputs"
    assert "di_Garten" in module.event_filter()
    await module.handle_event("di_Garten", "Dauer", "40")
    assert module.data["tiles"]["di_Garten"]["state"]["values"]["Dauer"] == "40"
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json(
            {
                "type": "action",
                "action": "input",
                "id": "di_Garten",
                "value": {"name": "Modus", "value": "aus"},
            }
        )
        await asyncio.sleep(0.2)
        assert module.fake.sets[-1] == "di_Garten Modus aus"
        await ws.close()


@pytest.mark.asyncio
async def test_header_built_once_for_many_events(module, mocker):
    built = []
    make = module.make_header

    def counting():
        built.append(1)
        return make()

    module.make_header = counting
    mocker.patch.object(dash_module, "HEADER_DELAY", 0.05)
    # only devices for weather, energy, people and batteries, not all
    assert len(module._head_infos) < len(module.infos)
    for value in range(50):
        await module.handle_event("wz_Fernseher", "power", str(value))
    await module.handle_event("wz_Fenster", "contact", "open")
    assert built == []
    await asyncio.sleep(0.2)
    assert len(built) == 1
    assert "wz_Fenster" in [c["id"] for c in module.head["open"]]
    # a battery which becomes low is in the header too
    await module.handle_event("wz_Deckenlicht", "battery", "low")
    await asyncio.sleep(0.2)
    assert "wz_Deckenlicht" in [b["id"] for b in module.head["battery"]]


async def chunked_image_server(body, chunk=1000):
    """serves body in small pieces with pauses, like a slow music player"""
    from aiohttp import web

    async def handler(request):
        resp = web.StreamResponse(headers={"Content-Type": "image/jpeg"})
        await resp.prepare(request)
        for start in range(0, len(body), chunk):
            await resp.write(body[start : start + chunk])
            await asyncio.sleep(0.01)
        await resp.write_eof()
        return resp

    app = web.Application()
    app.router.add_get("/cover.jpg", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    port = free_port()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    return runner, f"http://127.0.0.1:{port}/cover.jpg"


@pytest.mark.asyncio
async def test_cover_is_loaded_completely(module):
    body = bytes(range(256)) * 200
    runner, url = await chunked_image_server(body)
    try:
        content_type, loaded = await module.fetch_image(url)
    finally:
        await runner.cleanup()
    assert content_type == "image/jpeg"
    assert loaded == body


@pytest.mark.asyncio
async def test_too_big_cover_is_refused(module, mocker):
    mocker.patch.object(dash_module, "MAX_IMAGE_SIZE", 5000)
    runner, url = await chunked_image_server(b"x" * 6000)
    try:
        with pytest.raises(ValueError):
            await module.fetch_image(url)
    finally:
        await runner.cleanup()
    assert url not in module._images


def test_station_logo_and_song_cover():
    from fhempy.lib.dashboard import media

    logo = "http://cdn-profiles.example.com/s1/images/logog.png"
    other = "http://cdn-profiles.example.com/s2/images/logog.png"
    song = "http://cdn-albums.example.com/1234.jpg"
    assert media.image_kind(logo) == "logo"
    assert media.image_kind(song) == "cover"
    assert media.image_kind("http://speaker.local/art/x.png") is None

    known = {"2": song}
    learner = media.PresetArtLearner()
    learner.update(known, bose(channel="1", art=other), 0)
    # switch to preset 2: the old logo and song covers are never learned
    assert not learner.update(known, bose(channel="2", art=other), 100)
    assert not learner.update(known, bose(channel="2", art=song), 101)
    assert known["2"] == song
    # the station logo is learned whenever it shows, also after 30 s
    assert learner.update(known, bose(channel="2", art=logo), 200)
    assert known["2"] == logo and learner.logo == logo
    assert not learner.update(known, bose(channel="2", art=song), 210)
    assert known["2"] == logo

    # while a song plays, the tile shows its cover and the station logo
    info = bose(channel="2", art=song)
    info["preset_art"] = known
    info["station_logo"] = learner.logo
    state = media.state(info)
    assert state["art"] == media.art_key(song)
    assert state["logo"] == media.art_key(logo)
    # no extra logo when the logo itself is the cover
    info = bose(channel="2", art=logo)
    info["preset_art"] = known
    assert media.state(info)["logo"] is None
    # without a logo seen since the switch: the one learned for the preset
    info = bose(channel="2", art=song)
    info["preset_art"] = known
    assert media.logo_url(info) == logo
    assert media.logo_url(bose(channel="", art=song)) is None


def test_short_error():
    assert model.short_error("Unknown argument foo, choose one of on off") == (
        "Unknown argument foo"
    )
    assert model.short_error("x" * 300).endswith("…")
    assert len(model.short_error("x" * 300)) == 120


@pytest.mark.asyncio
async def test_failed_set_is_told_to_the_tablet(module):
    _, answer = await pair(module)
    switch = next(
        t for t in module.data["tiles"].values() if t["kind"] in ("switch", "outlet")
    )
    module.fake.fail[switch["id"]] = "No answer from the device, choose one of on off"
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "action", "action": "toggle", "id": switch["id"]})
        message = await next_of(ws, "failed")
        assert message["id"] == switch["id"]
        assert message["name"] == switch["name"]
        assert message["reason"] == "No answer from the device"
        # the real state follows
        assert (await next_of(ws, "tile"))["tile"]["id"] == switch["id"]


def test_timer_definition():
    assert model.timer_name("wz.Lamp-1") == "dashboard_timer_wz.Lamp_1"
    assert model.timer_definition("lamp", 90, ["off"]) == (
        "dashboard_timer_lamp at +01:30:00 set lamp off"
    )
    assert model.timer_definition("fan", 15, ["fan_mode off", "off"]).endswith(
        "set fan fan_mode off; set fan off"
    )
    assert model.timer_minutes("30") == 30
    assert model.timer_minutes("x") == 0
    assert model.timer_minutes(99999) == 1440
    assert model.running_timers({"a": 10, "b": 30, "c": "x"}, 20) == {"b": 30}


@pytest.mark.asyncio
async def test_timer_switches_off_later(module, mocker):
    _, answer = await pair(module)
    lamp = next(
        t
        for t in module.data["tiles"].values()
        if t["kind"] == "light" and not t["state"].get("on")
    )
    sent = []
    send = module.fake.send

    async def spy(hash, code):
        sent.append(code)
        return await send(hash, code)

    mocker.patch("fhempy.lib.fhem.sendCommandHash", spy)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json(
            {"type": "action", "action": "timer", "id": lamp["id"], "value": 30}
        )
        while True:
            tile = (await next_of(ws, "tile"))["tile"]
            if tile["id"] == lamp["id"] and tile.get("timer"):
                break
        # off before: "on for 30 min" switches it on first
        assert f"{lamp['id']} on" in module.fake.sets
        assert any(
            f"dashboard_timer_{lamp['id']} at +00:30:00 set {lamp['id']} off" in c
            for c in sent
        )
        assert lamp["id"] in json.loads(mock_fhem.readings[NAME][".timers"])
        # switching off by hand ends the timer
        await ws.send_json({"type": "action", "action": "off", "id": lamp["id"]})
        while True:
            tile = (await next_of(ws, "tile"))["tile"]
            if tile["id"] == lamp["id"] and not tile["state"].get("on"):
                break
        assert "timer" not in tile
        assert lamp["id"] not in module.timers
        assert any(f"'dashboard_timer_{lamp['id']}'; CommandDelete" in c for c in sent)
        await ws.close()


def light(sets, readings=None):
    info = fake_home.device("dummy", "Wohnzimmer", "on off pct:slider,0,1,100 " + sets)
    info.update({"NAME": "lamp", "readings": readings or {"state": "on", "pct": "50"}})
    return info


def test_colour_lights():
    hue = light(
        "rgb:colorpicker,RGB ct:colorpicker,CT,154,1,500 hue:colorpicker,HUE,0,1,65535",
        {"state": "on", "pct": "50", "rgb": "FF8800", "ct": "250"},
    )
    item = model.tile(hue)
    assert item["kind"] == "dimmer"
    assert item["color"] == {"rgb": True, "ct": [2000, 6494]}
    assert item["state"]["rgb"] == "#ff8800"
    assert item["state"]["ct"] == 4000
    assert model.command(item, hue, "rgb", "#00ff00") == ["rgb 00FF00"]
    # kelvin to mired, within the range of the lamp
    assert model.command(item, hue, "ct", 2700) == ["ct 370"]
    assert model.command(item, hue, "ct", 10000) == ["ct 154"]
    with pytest.raises(ValueError):
        model.command(item, hue, "rgb", "red; set x")

    # zigbee2mqtt: hex and color_temp in mired
    z2m = light("hex:colorpicker,RGB color_temp:colorpicker,CT,250,1,454")
    assert model.color_caps(z2m)["ct"] == [2203, 4000]
    assert model.command(model.tile(z2m), z2m, "rgb", "123abc") == ["hex 123ABC"]

    # Shelly: colour temperature in kelvin
    shelly = light("ct:slider,3000,100,6500", {"state": "on", "ct": "4000"})
    item = model.tile(shelly)
    assert item["color"] == {"ct": [3000, 6500]}
    assert item["state"]["ct"] == 4000
    assert model.command(item, shelly, "ct", 2700) == ["ct 3000"]

    # a plain dimmer has no colour
    plain = light("")
    assert "color" not in model.tile(plain)
    assert model.command(model.tile(plain), plain, "rgb", "ffffff") == []


def test_connection_reading_means_unreachable():
    assert model.unreachable({"readings": {"connection": "offline"}})
    assert model.unreachable({"readings": {"connection": "auth_error"}})
    assert not model.unreachable({"readings": {"connection": "online"}})


def test_reachable_and_lwt_readings_mean_unreachable():
    # HUEDevice/deCONZ: reachable 0, Tasmota: LWT Offline
    assert model.unreachable({"readings": {"reachable": "0"}})
    assert model.unreachable({"readings": {"reachable": "false"}})
    assert not model.unreachable({"readings": {"reachable": "1"}})
    assert model.unreachable({"readings": {"LWT": "Offline"}})
    assert not model.unreachable({"readings": {"LWT": "Online"}})
    assert "reachable" in model.READINGS and "LWT" in model.READINGS


def test_maintenance_and_co2():
    fake = FakeFhem()
    tiles = model.build(fake.infos(fake.devices))["tiles"]
    assert tiles["ku_Klima"]["state"]["co2"] == 1650
    assert tiles["ga_Steckdose"]["state"]["unreachable"] is True
    assert "unreachable" not in tiles["ku_Licht"]["state"]
    # the hour of the newest value of a sensor
    seen = tiles["ga_Aussen"]["state"]["seen"]
    assert len(seen) == 13 and seen == fake_home.ts(3 * 24 * 60)[:13]
    assert "seen" not in tiles["ku_Licht"]["state"]
    for readings in (
        {"Activity": "dead"},
        {"state": "unreachable"},
        {"availability": "offline"},
    ):
        assert model.unreachable({"readings": readings})
    assert not model.unreachable({"readings": {"Activity": "alive", "state": "on"}})


@pytest.mark.asyncio
async def test_static_files_gzip_and_etag(module):
    raw = open(os.path.join(dash_module.WWW_DIR, "app.js"), "rb").read()
    async with aiohttp.ClientSession(auto_decompress=False) as session:
        async with session.get(
            base(module) + "app.js", headers={"Accept-Encoding": "gzip"}
        ) as resp:
            assert resp.status == 200
            assert resp.headers["Content-Encoding"] == "gzip"
            packed = await resp.read()
            etag = resp.headers["ETag"]
        assert len(packed) < len(raw) / 2
        assert gzip.decompress(packed).startswith(raw[:100])
        # unchanged: only 304, no body
        async with session.get(
            base(module) + "app.js",
            headers={"Accept-Encoding": "gzip", "If-None-Match": etag},
        ) as resp:
            assert resp.status == 304
            assert await resp.read() == b""
        # clients without gzip get the plain file
        async with session.get(
            base(module) + "app.js", headers={"Accept-Encoding": "identity"}
        ) as resp:
            assert "Content-Encoding" not in resp.headers
            assert len(await resp.read()) > len(packed)
        # images aren't compressed again
        async with session.get(
            base(module) + "icon-192.png", headers={"Accept-Encoding": "gzip"}
        ) as resp:
            assert "Content-Encoding" not in resp.headers


def test_accept_encoding_and_etag_parsing():
    assert dash_module.accepts_gzip("gzip, deflate, br")
    assert dash_module.accepts_gzip("br;q=1.0, gzip;q=0.8")
    assert not dash_module.accepts_gzip("gzip;q=0")
    assert not dash_module.accepts_gzip("identity")
    assert not dash_module.accepts_gzip(None)
    assert dash_module.etag_matches('W/"abc-gz"', "abc")
    assert dash_module.etag_matches('"x", "abc"', "abc")
    assert not dash_module.etag_matches('"abd"', "abc")


@pytest.mark.asyncio
async def test_build_of_the_app_files(module):
    build = module.build
    assert len(build) == 12 and build == dash_module.www_build()
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        async with session.get(base(module) + "app.js") as resp:
            code = await resp.text()
        assert f'var BUILD = "{build}";' in code
        assert "__DASHBOARD_BUILD__" not in code
        ws, welcome = await connect(session, module, answer["token"])
        assert welcome["build"] == build
        await ws.close()


@pytest.mark.asyncio
async def test_all_off_in_groups_tells_what_stayed_on(module, mocker):
    mocker.patch.object(dash_module, "ALL_OFF_CHECK", 0.1)
    mocker.patch.object(dash_module, "ALL_OFF_PAUSE", 0.01)
    mocker.patch.object(dash_module, "ALL_OFF_GROUP", 2)
    sleeps = []
    real_sleep = asyncio.sleep

    async def spy(delay, *args):
        sleeps.append(delay)
        await real_sleep(delay, *args)

    mocker.patch.object(dash_module.asyncio, "sleep", spy)
    _, answer = await pair(module)
    on = model.all_off(module.data["tiles"])
    assert len(on) >= 4
    module.fake.fail[on[0]] = "No answer, choose one of on off"
    module.fake.silent.add(on[1])
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "action", "action": "all_off", "room": None})
        result = await next_of(ws, "all_off")
    assert sorted(x["id"] for x in result["left"]) == sorted(on[:2])
    assert result["done"] == len(on) - 2
    # groups of two with a pause between them
    assert sleeps.count(0.01) == (len(on) + 1) // 2 - 1


def test_clean_pin():
    assert model.clean_pin(" 1234 ") == "1234"
    assert model.clean_pin("12345678") == "12345678"
    assert model.clean_pin("123") is None
    assert model.clean_pin("12a4") is None
    assert model.clean_pin("") is None


@pytest.mark.asyncio
async def test_settings_pin(module):
    _, answer = await pair(module)
    tablet = next(iter(module.tablets.values()))
    tablet["place"] = "wall"
    async with aiohttp.ClientSession() as session:
        ws, welcome = await connect(session, module, answer["token"])
        assert welcome["tablet"]["pin"] is False
        module._attr_settings_pin = "4711"
        module.set_attr_settings_pin(module.hash)
        assert (await next_of(ws, "tablet"))["tablet"]["pin"] is True
        # locked: the layout does not change
        await ws.send_json({"type": "layout", "layout": {"theme": "light"}})
        await next_of(ws, "locked")
        assert (tablet.get("layout") or {}).get("theme") != "light"
        await ws.send_json({"type": "unlock", "pin": "0000"})
        wrong = await next_of(ws, "unlocked")
        assert wrong["ok"] is False and wrong["wait"] is False
        await ws.send_json({"type": "unlock", "pin": "4711"})
        assert (await next_of(ws, "unlocked"))["ok"] is True
        await ws.send_json({"type": "layout", "layout": {"theme": "light"}})
        assert (await next_of(ws, "tablet"))["tablet"]["layout"]["theme"] == "light"
        # too many wrong PINs: even the right one waits
        module.unlocked = {}
        for _ in range(dash_module.PIN_TRIES):
            await ws.send_json({"type": "unlock", "pin": "0000"})
            last = await next_of(ws, "unlocked")
        assert last["wait"] is True
        await ws.send_json({"type": "unlock", "pin": "4711"})
        assert (await next_of(ws, "unlocked"))["ok"] is False


def test_bins_and_calendar():
    assert model.is_bin("Gelbe Tonne")
    assert model.is_bin("Biotonne") and model.is_bin("Restmüll")
    assert model.is_bin("Altpapier") and model.is_bin("Gelber Sack")
    assert model.is_bin("Recycling bin")
    assert not model.is_bin("Biologie Nachhilfe")
    assert not model.is_bin("Zahnarzt")
    fake = FakeFhem()
    text = "\n".join(f"{c}|{e[0]}|{e[1]}|{e[2]}" for c, e in fake.calendar)
    events = model.parse_calendar(text + "\nbroken line\nX|a|b|c")
    assert len(events) == 7
    # "Gelb" alone is a pickup: most entries of its calendar are
    assert model.bin_calendars(events) == {"Muell"}
    result = model.calendar(events, fake_home.NOW)
    assert result["bins"] == [{"what": "Gelb", "day": 1}]
    names = [(e["summary"], e["day"]) for e in result["entries"]]
    assert ("Geburtstag Oma", 0) in names and ("Zahnarzt", 1) in names
    # the later days too: each tablet chooses how far ahead it shows them
    # (in the hour before midnight the parents' evening in an hour is tomorrow)
    evening_day = (
        datetime.date.fromtimestamp(fake_home.NOW + 3600)
        - datetime.date.fromtimestamp(fake_home.NOW)
    ).days
    assert ("Elternabend", evening_day) in names and ("Urlaub", 5) in names
    oma = next(e for e in result["entries"] if e["summary"] == "Geburtstag Oma")
    assert oma["allday"] and oma["at"] == ""


def test_bin_devices():
    infos = {
        "abfall": {
            "NAME": "abfall",
            "TYPE": "ABFALL",
            "readings": {"next_text": "Biotonne", "next_days": "1"},
        },
        "later": {
            "NAME": "later",
            "TYPE": "ABFALL",
            "readings": {"next_text": "Papier", "next_days": "4"},
        },
    }
    assert model.in_header(infos["abfall"])
    assert model.bin_devices(infos) == [{"what": "Biotonne", "day": 1}]


@pytest.mark.asyncio
async def test_calendar_in_header(module):
    module.calendar_events = await module.fetch_calendars()
    head = module.make_header()
    assert head["calendar"]["bins"] == [{"what": "Gelb", "day": 1}]
    assert any(e["summary"] == "Zahnarzt" for e in head["calendar"]["entries"])
    assert head["calendar"]["failed"] == []


def test_calendar_failures():
    text = "\n".join(
        [
            "Familie|1|2|Zahnarzt",
            "#state|Familie|triggered",
            "#state|Arbeit|error (no or empty data)",
            "#state|Schule|Error (could not open file)",
            "#state||error (no name)",
        ]
    )
    assert model.calendar_failures(text) == ["Arbeit", "Schule"]
    # the state lines are no entries
    assert [e["summary"] for e in model.parse_calendar(text)] == ["Zahnarzt"]
    assert model.calendar([], 0, ["Arbeit"])["failed"] == ["Arbeit"]


@pytest.mark.asyncio
async def test_failed_calendar_in_header(module, mocker):
    module.fake.calendar_states = {"Familie": "error (no or empty data)"}
    module.calendar_events = await module.fetch_calendars()
    head = module.make_header()
    assert head["calendar"]["failed"] == ["Familie"]
    # the entries of the last good read stay
    assert head["calendar"]["entries"]
    # FHEM gave no answer at all: the old entries stay, all may be outdated
    mocker.patch("fhempy.lib.fhem.sendCommandHash", side_effect=RuntimeError("gone"))
    events = await module.fetch_calendars()
    assert events == module.calendar_events
    assert module.make_header()["calendar"]["failed"] == [model.CALENDAR_ALL]


def test_weather_warning():
    def forecast(**hours):
        readings = {}
        for i, values in hours.items():
            prefix = f"next_hours_{int(i[1:]):02d}_"
            readings[prefix + "time"] = f"Di {values.get('at', '18:00')}"
            for key in ("condition", "precipitation", "temperature", "windspeed"):
                if key in values:
                    readings[prefix + key] = values[key]
        return {"readings": readings}

    assert model.weather_warning({"readings": {}}) is None
    assert (
        model.weather_warning(forecast(h0={"precipitation": "10", "temperature": "5"}))
        is None
    )
    assert model.weather_warning(
        forecast(
            h0={"precipitation": "10", "temperature": "5"},
            h1={"at": "19:00", "precipitation": "70", "temperature": "5"},
        )
    ) == {"kind": "rain", "at": "19:00"}
    assert model.weather_warning(forecast(h0={"temperature": "-1"}))["kind"] == "frost"
    assert model.weather_warning(forecast(h0={"windspeed": "75"}))["kind"] == "storm"
    assert (
        model.weather_warning(forecast(h0={"condition": "Leichtes Gewitter"}))["kind"]
        == "storm"
    )


def test_weather_warning_in_header():
    infos = FakeFhem().infos(["Wetter"])
    assert model.weather(infos)["warn"] == {"kind": "rain", "at": "20:00"}


def test_routine_left():
    tiles = {
        "lamp": {"id": "lamp", "name": "Lamp", "kind": "light", "state": {"on": True}},
        "plug": {"id": "plug", "name": "Plug", "kind": "outlet", "state": {}},
        "door": {
            "id": "door",
            "name": "Door",
            "kind": "lock",
            "state": {"locked": False},
        },
        "blind": {
            "id": "blind",
            "name": "Blind",
            "kind": "blind",
            "state": {"position": 80},
        },
        "tv": {"id": "tv", "name": "TV", "kind": "outlet", "state": {"on": False}},
    }
    steps = [
        ("lamp", "off", None),
        ("plug", "off", None),
        ("door", "lock", None),
        ("blind", "position", 0),
        ("tv", "off", None),
    ]
    # the blind is still moving, the TV failed although it is off now
    left = model.routine_left(tiles, steps, ["tv"])
    assert [x["id"] for x in left] == ["lamp", "door", "tv"]
    assert left[1] == {"id": "door", "name": "Door", "kind": "lock"}


@pytest.mark.asyncio
async def test_routine_names_what_stayed_on_and_again_keeps_undo(module):
    _, answer = await pair(module)
    tiles = module.data["tiles"]
    on = [
        i
        for i, t in tiles.items()
        if t["kind"] in model.SWITCHABLE and t["state"].get("on")
    ]
    assert len(on) >= 2
    module.fake.silent.add(on[0])
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        base_msg = {"type": "action", "action": "routine", "mode": "night"}
        await ws.send_json({**base_msg, "off": on, "close": []})
        done = await next_of(ws, "routine")
        # set worked, but the device did not switch: not counted as done
        assert [x["id"] for x in done["left"]] == [on[0]]
        assert done["failed"] == [] and done["done"] == len(on) - 1
        undo = module.undo[module.tablet_by_token(answer["token"])["id"]]
        assert len(undo["steps"]) == len(on)
        # "Try again" for just that device, undo stays the one of the routine
        module.fake.silent.clear()
        module.fake.sets.clear()
        await ws.send_json({**base_msg, "off": [on[0]], "close": [], "again": True})
        again = await next_of(ws, "routine")
        assert again["again"] and again["left"] == [] and again["done"] == 1
        assert module.fake.sets == [f"{on[0]} off"]
        assert module.undo[module.tablet_by_token(answer["token"])["id"]] is undo
        assert again["undo"]
        await ws.close()


@pytest.mark.asyncio
async def test_failed_scene_can_be_tried_again(module):
    _, answer = await pair(module)
    scene = module.data["scenes"][0]
    module.fake.fail[scene["device"]] = "Unknown scene"
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "action", "action": "scene", "id": scene["id"]})
        failed = await next_of(ws, "failed")
        assert failed["retry"] == {
            "type": "action",
            "action": "scene",
            "id": scene["id"],
        }
        await ws.close()


def test_routine_steps():
    tiles = {
        "lamp": {"id": "lamp", "kind": "light", "state": {"on": True}},
        "fridge": {
            "id": "fridge",
            "kind": "outlet",
            "state": {"on": True},
            "keep_on": True,
        },
        "dark": {"id": "dark", "kind": "light", "state": {"on": False}},
        "blind": {"id": "blind", "kind": "blind", "state": {"position": 60}},
        "shut": {"id": "shut", "kind": "blind", "state": {"position": 0}},
    }
    off, close = ["lamp", "fridge", "dark", "gone"], ["blind", "shut"]
    steps, undo = model.routine_steps(tiles, "away", off, close)
    assert steps == [("lamp", "off", None)]
    assert undo == [("lamp", "on", None)]
    steps, undo = model.routine_steps(tiles, "night", off, close)
    assert steps == [("lamp", "off", None), ("blind", "position", 0)]
    assert undo == [("lamp", "on", None), ("blind", "position", 60)]


def test_routine_switches_off_media():
    tiles = {
        # with on/off: off when on, even if nothing plays
        "bose": {
            "id": "bose",
            "kind": "media",
            "media": {"power": True},
            "state": {"on": True, "playing": False},
        },
        "bose_off": {
            "id": "bose_off",
            "kind": "media",
            "media": {"power": True},
            "state": {"on": False},
        },
        # without on/off: pause what plays
        "cast": {
            "id": "cast",
            "kind": "media",
            "media": {"power": False},
            "state": {"on": True, "playing": True},
        },
        "cast_idle": {
            "id": "cast_idle",
            "kind": "media",
            "media": {"power": False},
            "state": {"on": True, "playing": False},
        },
        "kept": {
            "id": "kept",
            "kind": "media",
            "media": {"power": True},
            "state": {"on": True},
            "keep_on": True,
        },
    }
    off = list(tiles)
    for mode in model.ROUTINES:
        steps, undo = model.routine_steps(tiles, mode, off, [])
        assert steps == [("bose", "off", None), ("cast", "pause", None)]
        assert undo == [("bose", "on", None), ("cast", "play", None)]
    assert [i for i, t in tiles.items() if model.media_goes_off(t)] == ["bose", "cast"]


def test_routine_switches_off_fans():
    tiles = {
        "fan": {
            "id": "fan",
            "kind": "fan",
            "fan": True,
            "state": {"on": True, "mode": "high", "percent": 100},
        },
        "still": {
            "id": "still",
            "kind": "fan",
            "fan": True,
            "state": {"on": False, "mode": "off", "percent": 0},
        },
        "ceiling": {
            "id": "ceiling",
            "kind": "light",
            "fan": True,
            "state": {"on": False, "fan": {"mode": "low", "percent": 33}},
        },
    }
    steps, undo = model.routine_steps(tiles, "away", list(tiles), [])
    assert steps == [("fan", "off", None), ("ceiling", "fan_percent", 0)]
    assert undo == [("fan", "fan_percent", 100), ("ceiling", "fan_percent", 33)]
    info = {
        "NAME": "fan",
        "sets": "on off fan_mode:off,low,medium,high pct:slider,0,1,100",
        "readings": {"pct": "100"},
        "attrs": {},
    }
    assert model.command(tiles["fan"], info, "off") != []


def test_routine_media_commands():
    bose_dev = bose()
    bose_dev["NAME"] = "speaker"
    item = model.tile(bose_dev, "Wohnzimmer")
    assert model.media_goes_off(item)
    steps, _ = model.routine_steps({item["id"]: item}, "away", [item["id"]], [])
    assert [model.command(item, bose_dev, a, v) for _, a, v in steps] == [["off"]]
    cast = fake_home.device(
        "PythonModule",
        "Küche",
        "play pause stop next volume:slider,0,1,100",
        {"state": "playing", "playStatus": "PLAYING"},
        fhempytype="googlecast",
    )
    cast["NAME"] = "cast"
    item = model.tile(cast, "Küche")
    steps, _ = model.routine_steps({item["id"]: item}, "night", [item["id"]], [])
    assert [model.command(item, cast, a, v) for _, a, v in steps] == [["pause"]]


@pytest.fixture(autouse=True)
def quick_routine_check(mocker):
    mocker.patch.object(dash_module, "ROUTINE_CHECK", 0.05)


@pytest.mark.asyncio
async def test_good_night_and_undo(module):
    _, answer = await pair(module)
    tiles = module.data["tiles"]
    on = [
        i
        for i, t in tiles.items()
        if t["kind"] in model.SWITCHABLE and t["state"].get("on")
    ]
    blinds = [i for i, t in tiles.items() if t["kind"] == "blind"]
    open_blind = next(i for i in blinds if tiles[i]["state"].get("position"))
    position = tiles[open_blind]["state"]["position"]
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        module.fake.sets.clear()
        await ws.send_json(
            {
                "type": "action",
                "action": "routine",
                "mode": "night",
                "off": on,
                "close": blinds,
            }
        )
        done = await next_of(ws, "routine")
        assert done["mode"] == "night" and done["undo"] and done["failed"] == []
        assert done["left"] == [] and done["done"] >= len(on)
        assert f"{on[0]} off" in module.fake.sets
        assert f"{open_blind} pct 0" in module.fake.sets
        module.fake.sets.clear()
        await ws.send_json({"type": "action", "action": "undo"})
        assert (await next_of(ws, "undone"))["failed"] == []
        assert f"{on[0]} on" in module.fake.sets
        assert f"{open_blind} pct {position}" in module.fake.sets
        # only once
        module.fake.sets.clear()
        await ws.send_json({"type": "action", "action": "undo"})
        await asyncio.sleep(0.2)
        assert module.fake.sets == []


def test_weather_forecast():
    weather = model.weather(FakeFhem().infos(["Wetter"]))
    assert len(weather["hours"]) == 24
    assert weather["hours"][0] == {
        "at": "17:00",
        "temp": 9,
        "rain": 10,
        "condition": "Bewölkt",
    }
    assert len(weather["days"]) == 7
    assert weather["days"][1] == {
        "name": "Dienstag",
        "condition": "Regen",
        "high": 11,
        "low": 6,
        "rain": 90,
    }
    # the FHEM Weather module, here counting from fc1
    info = {
        "TYPE": "Weather",
        "NAME": "w",
        "readings": {
            "fc1_day_of_week": "Mo",
            "fc1_condition": "sonnig",
            "fc1_high_c": "12",
            "fc1_low_c": "3",
            "fc2_day_of_week": "Di",
            "fc2_high_c": "10",
            "fc2_low_c": "2",
        },
    }
    days = model.weather({"w": info})["days"]
    assert [d["name"] for d in days] == ["Mo", "Di"]
    assert days[0]["rain"] is None


def test_parse_notices():
    notices = model.parse_notices(
        "Briefkasten Post ist da; Keller:water=wet Wasser im Keller\nGarage"
    )
    assert notices == [
        {
            "device": "Briefkasten",
            "reading": "state",
            "value": None,
            "text": "Post ist da",
        },
        {
            "device": "Keller",
            "reading": "water",
            "value": "wet",
            "text": "Wasser im Keller",
        },
        {"device": "Garage", "reading": "state", "value": None, "text": ""},
    ]
    assert model.parse_notices(model.format_notices(notices)) == notices

    def info(readings, sets=""):
        return {"NAME": "x", "sets": sets, "readings": readings, "times": {}}

    assert model.notice_active(notices[0], info({"state": "on"}))
    assert not model.notice_active(notices[0], info({"state": "off"}))
    assert model.notice_active(notices[1], info({"water": "WET"}))
    assert not model.notice_active(notices[1], info({"water": "on"}))
    assert model.notice_reset(notices[0], info({}, "on off")) == "off"
    assert model.notice_reset(notices[0], info({}, "")) is None
    assert model.notice_reset(notices[1], info({}, "on off")) is None


@pytest.mark.asyncio
async def test_notice_shown_and_ticked_off(module):
    module._attr_notices = (
        "Briefkasten Post ist da; wz_Fenster:contact=open Fenster zu!"
    )
    await module.reload()
    texts = [n["text"] for n in module.head["notices"]]
    assert sorted(texts) == ["Fenster zu!", "Post ist da"]
    mail = next(n for n in module.head["notices"] if n["id"] == "Briefkasten")
    assert mail["reset"] is True
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        # the tick sets the dummy off, its event takes the notice away
        module.fake.sets.clear()
        await ws.send_json(
            {"type": "action", "action": "notice_done", "id": "Briefkasten"}
        )
        await asyncio.sleep(0.1)
        assert module.fake.sets == ["Briefkasten off"]
        await module.handle_event("Briefkasten", "state", "off")
        await module.update_header()
        assert [n["id"] for n in module.head["notices"]] == ["wz_Fenster"]
        # no command to reset a window: hidden until it reports again
        await ws.send_json(
            {"type": "action", "action": "notice_done", "id": "wz_Fenster"}
        )
        await asyncio.sleep(0.1)
        assert module.head["notices"] == []
        # a tablet adds a notice in the details of a device
        await ws.send_json(
            {"type": "notice", "id": "wz_Stehlampe", "on": True, "text": "Lampe an"}
        )
        await asyncio.sleep(0.1)
        assert module.head["notice_setup"]["wz_Stehlampe"] == "Lampe an"
        assert any(n["id"] == "wz_Stehlampe" for n in module.head["notices"])
        await ws.send_json({"type": "notice", "id": "wz_Stehlampe", "on": False})
        await asyncio.sleep(0.1)
        assert "wz_Stehlampe" not in module.head["notice_setup"]


def test_thermostat_heats_and_range():
    fake = FakeFhem()
    tiles = model.build(fake.infos(fake.devices))["tiles"]
    living = tiles["wz_Heizung"]
    assert living["state"]["valve"] == 35 and living["state"]["heating"] is True
    assert (living["min"], living["max"], living["step"]) == (4.5, 30, 0.5)
    # no valve, no action: the tablets guess from the temperatures
    assert "heating" not in tiles["bad_Heizung"]["state"]

    def thermostat(readings, sets="desired-temp:slider,5,0.5,29"):
        return {"NAME": "t", "TYPE": "x", "sets": sets, "readings": readings}

    assert model.heating_state(thermostat({"actuator": "0 %"})) == {
        "valve": 0,
        "heating": False,
    }
    assert model.heating_state(thermostat({"hvac_action": "heating"})) == {
        "heating": True
    }
    assert model.heating_state(thermostat({"running_state": "idle"})) == {
        "heating": False
    }
    assert model.heating_state(thermostat({})) == {}
    assert model.target_range(thermostat({})) == (5, 29, 0.5)
    assert model.target_range(thermostat({}, "desired-temp:4.5,5.0,6.0,30.5")) == (
        4.5,
        30.5,
        0.5,
    )
    assert model.target_range(thermostat({}, "desired-temp")) == (4.5, 30.0, 0.5)


def test_appliance_watch():
    watch = model.ApplianceWatch()
    minute = 60
    assert watch.feed(2, 0) is None
    assert watch.feed(2100, 0) is None
    # shown as running after a few minutes: no kettle, no drum against creases
    assert not watch.running
    assert watch.next_check() == learn.APPLIANCE_CONFIRM_SECONDS
    assert watch.tick(3 * minute) == "start" and watch.running
    assert watch.feed(150, 30 * minute) is None
    assert watch.feed(3, 45 * minute) is None
    # nothing learned yet: a pause may follow, wait
    assert watch.tick(50 * minute) is None
    assert watch.next_check() == 55 * minute
    assert watch.tick(56 * minute) == "done" and watch.seconds == 45 * minute
    assert watch.runs[0]["seconds"] == 45 * minute
    assert len(watch.runs[0]["bins"]) == 45
    assert watch.runs[0]["bins"][0] == 2100 and watch.runs[0]["bins"][40] == 150
    # a coffee machine: high power, but short
    assert watch.feed(1200, 0) is None
    assert watch.feed(1200, 4 * minute) == "start"
    assert watch.feed(1, 6 * minute) is None
    assert watch.tick(20 * minute) == "short"
    # a TV: long, but never much power
    watch.feed(90, 0)
    watch.feed(110, 120 * minute)
    watch.feed(2, 125 * minute)
    assert watch.tick(140 * minute) == "short"
    assert len(watch.runs) == 1
    assert model.parse_appliances("A:washer, B:none,C:toaster") == {
        "A": "washer",
        "B": "none",
    }
    assert model.format_appliances({"B": "none", "A": "washer"}) == "A:washer,B:none"
    assert model.typical_seconds([3000, 3600, 4000]) == 3600
    assert model.typical_seconds([]) is None
    assert model.appliance_guess("Steckdose Waschmaschine") == "washer"
    assert model.appliance_guess("Plug 3") is None


def appliance_status(state, **fields):
    return json.dumps({"what": "washer", "state": state, "by": "", **fields})


@pytest.mark.asyncio
async def test_appliance_device_per_plug(module):
    mock_fhem.command_define.clear()
    module._attr_appliances = "wz_Fernseher:dryer,ku_Licht:none"
    await module.appliances_changed()
    # the appliance device learns, the dashboard shows what it tells
    assert mock_fhem.command_define == [
        "appliance_wz_Fernseher fhempy appliance_monitor wz_Fernseher dryer"
    ]
    assert module.appliance_devices == {"wz_Fernseher": "appliance_wz_Fernseher"}
    assert "appliance_wz_Fernseher" in module._listening
    assert "appliance_wz_Fernseher" in module.event_filter()
    # defined only once, also when FHEM did not report it yet
    module.fake.appliances = {}
    await module.sync_appliances()
    assert len(mock_fhem.command_define) == 1
    # the power of an appliance plug is not watched by the dashboard
    await module.handle_event("wz_Fernseher", "power", "800")
    assert "wz_Fernseher" not in module.watches


@pytest.mark.asyncio
async def test_appliance_running_and_done(module):
    module.fake.appliances = {"appliance_wz_Fernseher": ("wz_Fernseher", "")}
    module._attr_appliances = "wz_Fernseher:washer"
    await module.appliances_changed()
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await module.handle_event(
            "appliance_wz_Fernseher",
            ".status",
            appliance_status(
                "running",
                since=1000,
                end=5000,
                typical=4000,
                like={"at": 1, "seconds": 4000},
            ),
        )
        running = module.make_header()["appliances"]["running"][0]
        assert running["id"] == "wz_Fernseher" and running["what"] == "washer"
        assert running["since"] == 1000 and running["end"] == 5000
        await module.handle_event(
            "appliance_wz_Fernseher",
            ".status",
            appliance_status("paused", since=1000, idle=3000),
        )
        assert module.make_header()["appliances"]["running"][0]["idle"] == 3000
        # done: the big message on the tablets
        await module.handle_event(
            "appliance_wz_Fernseher", ".status", appliance_status("done", at=5100)
        )
        done = await next_of(ws, "appliance_done")
        assert done["what"] == "washer" and done["id"] == "wz_Fernseher"
        assert module.make_header()["appliances"]["done"][0]["at"] == 5100
        # Erledigt on a tablet sets the appliance device to seen
        await ws.send_json({"type": "appliance_seen", "id": "wz_Fernseher"})
        head = (await next_of(ws, "header"))["header"]
        assert head["appliances"]["done"] == []
        assert "appliance_wz_Fernseher seen" in module.fake.sets
        # a tablet names a learned program of the appliance
        await module.handle_event(
            "appliance_wz_Fernseher",
            ".status",
            appliance_status(
                "running",
                since=6000,
                program=2,
                program_name="Programm 2",
                programs=[
                    {"program": 1, "name": "Eco", "runs": 3, "minutes": 180},
                    {"program": 2, "name": "", "runs": 2, "minutes": 60},
                ],
            ),
        )
        head = module.make_header()["appliances"]
        assert head["running"][0]["program"] == 2
        assert head["running"][0]["program_name"] == "Programm 2"
        assert [p["program"] for p in head["known"][0]["programs"]] == [1, 2]
        await ws.send_json(
            {
                "type": "appliance_program_name",
                "id": "wz_Fernseher",
                "program": 2,
                "name": "  Kurz  30 ",
            }
        )
        await ws.send_json(
            {"type": "appliance_program_name", "id": "wz_Fernseher", "program": 7}
        )
        await ws.send_json(
            {"type": "appliance_program_name", "id": "wz_Fernseher", "program": 1}
        )
        for _ in range(50):
            if "appliance_wz_Fernseher program_name 1" in module.fake.sets:
                break
            await asyncio.sleep(0.02)
        assert "appliance_wz_Fernseher program_name 2 Kurz 30" in module.fake.sets
        assert "appliance_wz_Fernseher program_name 1" in module.fake.sets
        assert not any("program_name 7" in x for x in module.fake.sets)


@pytest.mark.asyncio
async def test_appliance_asked_then_done(module, mocker):
    clock = [100000.0]
    mocker.patch.object(dash_module.time, "time", lambda: clock[0])
    minute = 60
    mock_fhem.command_define.clear()

    async def power(value, minutes):
        clock[0] = 100000.0 + minutes * minute
        await module.handle_event("wz_Fernseher", "power", str(value))

    async def tick(minutes):
        clock[0] = 100000.0 + minutes * minute
        for name, watch in list(module.watches.items()):
            await module.appliance_result(name, watch, watch.tick(clock[0]))

    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        # the first long program with a peak: the tablets ask
        await power(2000, 0)
        await power(400, 30)
        await power(2, 40)
        await tick(52)
        ask = module.make_header()["appliances"]["ask"]
        assert [a["id"] for a in ask] == ["wz_Fernseher"]
        # learned until here: the appliance device takes it over
        runs = module.appliance_data["runs"]["wz_Fernseher"]
        assert runs[0]["seconds"] == 40 * minute
        await ws.send_json(
            {"type": "appliance", "id": "wz_Fernseher", "what": "washer"}
        )
        head = (await next_of(ws, "header"))["header"]
        assert head["appliances"]["ask"] == []
        assert module._attr_appliances == "wz_Fernseher:washer"
        assert mock_fhem.command_define == [
            "appliance_wz_Fernseher fhempy appliance_monitor wz_Fernseher washer"
        ]
        assert "wz_Fernseher" not in module.watches


def test_smoke_and_water_detectors():
    fake = FakeFhem()
    tiles = model.build(fake.infos(fake.devices))["tiles"]
    assert tiles["ku_Rauchmelder"]["kind"] == "smoke"
    assert tiles["ku_Rauchmelder"]["state"]["alarm"] is False
    assert tiles["ku_Wasser"]["kind"] == "water"
    assert model.alarms(tiles) == []

    def detector(readings, sets=""):
        return {"NAME": "d", "TYPE": "dummy", "sets": sets, "readings": readings}

    for readings in (
        {"smoke": "true"},
        {"smoke_detect": "Melder_Flur"},
        {"fire": "ALARM"},
        {"smoke": "on", "temperature": "21"},
    ):
        info = detector(readings)
        assert model.kind_of(info) == "smoke"
        assert model.hazard_alarm("smoke", info) is True
    assert model.hazard_alarm("smoke", detector({"smoke_detect": "none"})) is False
    assert model.hazard_alarm("water", detector({"water_leak": "wet"})) is True
    assert model.hazard_alarm("water", detector({"moistureDetected": "no"})) is False
    # a valve with a leak reading is no detector
    assert model.kind_of(detector({"leak": "false"}, "on off")) != "water"


def test_alarm_system_modes():
    def system(state, sets="armAway armHome disarm"):
        return {
            "NAME": "a",
            "TYPE": "dummy",
            "sets": sets,
            "readings": {"state": state},
        }

    assert model.alarm_mode(system("disarmed")) == "off"
    assert model.alarm_mode(system("armed_away")) == "away"
    assert model.alarm_mode(system("armed home")) == "home"
    assert model.alarm_mode(system("triggered")) == "triggered"
    assert model.alarm_mode(system("Alarm")) == "triggered"
    assert model.alarm_mode(system("on", "on off")) == "away"
    assert model.alarm_commands(system("off")) == {
        "away": "armAway",
        "home": "armHome",
        "off": "disarm",
    }
    assert model.alarm_commands(system("off", "on off")) == {"away": "on", "off": "off"}
    found = model.alarm_system(system("triggered"))
    assert found["modes"] == ["away", "home", "off"]
    assert model.alarms({}, found)[0]["kind"] == "intrusion"
    assert model.alarm_system(None) is None


@pytest.mark.asyncio
async def test_alarm_on_all_tablets(module):
    _, answer = await pair(module)
    tablet = next(iter(module.tablets.values()))
    # a tablet of another room also gets the alarm
    tablet["rooms"] = ["Bad"]
    async with aiohttp.ClientSession() as session:
        ws, welcome = await connect(session, module, answer["token"])
        assert welcome["header"]["alarm"]["alarms"] == []
        await module.handle_event("ku_Rauchmelder", "smoke", "true")
        head = (await next_of(ws, "header"))["header"]
        alarm = head["alarm"]["alarms"][0]
        assert alarm["id"] == "ku_Rauchmelder" and alarm["kind"] == "smoke"
        assert alarm["room"] == "Küche"
        await module.handle_event("ku_Rauchmelder", "smoke", "false")
        assert (await next_of(ws, "header"))["header"]["alarm"]["alarms"] == []
        await ws.close()


@pytest.mark.asyncio
async def test_arm_and_disarm_with_pin(module):
    module._attr_alarm_system = "Alarmanlage"
    module._attr_alarm_pin = "2580"
    await module.reload()
    # no tile, "All off" must never disarm it
    assert "Alarmanlage" not in module.data["tiles"]
    system = module.head["alarm"]["system"]
    assert system["mode"] == "off" and system["pin"] is True
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        module.fake.sets.clear()
        await ws.send_json({"type": "action", "action": "alarm_mode", "mode": "away"})
        assert (await next_of(ws, "alarm_mode"))["ok"] is True
        assert module.fake.sets == ["Alarmanlage armAway"]
        await module.handle_event("Alarmanlage", "state", "triggered")
        head = (await next_of(ws, "header"))["header"]
        assert head["alarm"]["alarms"][0]["kind"] == "intrusion"
        # disarming needs the PIN
        module.fake.sets.clear()
        await ws.send_json({"type": "action", "action": "alarm_mode", "mode": "off"})
        wrong = await next_of(ws, "alarm_mode")
        assert wrong["ok"] is False and wrong["wrong"] is True
        await ws.send_json(
            {"type": "action", "action": "alarm_mode", "mode": "off", "pin": "2580"}
        )
        assert (await next_of(ws, "alarm_mode"))["ok"] is True
        assert module.fake.sets == ["Alarmanlage disarm"]
        await ws.close()


def test_routine_locks_only_with_doors_closed():
    tiles = {
        "front": {"id": "front", "kind": "lock", "state": {"locked": False}},
        "back": {"id": "back", "kind": "lock", "state": {"locked": True}},
        "door": {
            "id": "door",
            "kind": "contact",
            "door": True,
            "state": {"closed": True},
        },
        "window": {
            "id": "window",
            "kind": "contact",
            "door": False,
            "state": {"closed": False},
        },
    }
    for mode in model.ROUTINES:
        steps, undo = model.routine_steps(
            tiles, mode, [], [], ["front", "back", "door"]
        )
        assert steps == [("front", "lock", None)] and undo == []
    # an open door: nothing is locked
    tiles["door"]["state"]["closed"] = False
    assert model.routine_steps(tiles, "away", [], [], ["front"]) == ([], [])
    info = {
        "NAME": "front",
        "sets": "lock unlock",
        "readings": {"state": "unlocked"},
        "attrs": {},
    }
    assert model.command(tiles["front"], info, "lock") == ["lock"]


def test_leaving_home_closes_blinds_only_against_heat():
    tiles = {"blind": {"id": "blind", "kind": "blind", "state": {"position": 80}}}
    assert model.routine_steps(tiles, "away", [], ["blind"]) == ([], [])
    steps, undo = model.routine_steps(tiles, "away", [], ["blind"], heat=True)
    assert steps == [("blind", "position", 0)] and undo == [("blind", "position", 80)]


def test_routine_alarm_mode():
    system = {"modes": ["away", "home", "off"], "mode": "off"}
    assert model.routine_alarm(system, "away") == "away"
    assert model.routine_alarm(system, "night") == "home"
    assert model.routine_alarm({**system, "mode": "away"}, "away") is None
    assert model.routine_alarm({**system, "mode": "triggered"}, "night") is None
    assert (
        model.routine_alarm({"modes": ["away", "off"], "mode": "off"}, "night") is None
    )
    assert model.routine_alarm(None, "away") is None


@pytest.mark.asyncio
async def test_leaving_home_arms_alarm(module):
    module._attr_alarm_system = "Alarmanlage"
    await module.reload()
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        module.fake.sets.clear()
        # not asked: stays as it is
        await ws.send_json(
            {
                "type": "action",
                "action": "routine",
                "mode": "away",
                "off": [],
                "close": [],
            }
        )
        assert (await next_of(ws, "routine"))["alarm"] is None
        assert module.fake.sets == []
        # a mode that doesn't fit the routine is ignored
        await ws.send_json(
            {
                "type": "action",
                "action": "routine",
                "mode": "away",
                "off": [],
                "close": [],
                "alarm": "off",
            }
        )
        assert (await next_of(ws, "routine"))["alarm"] is None
        await ws.send_json(
            {
                "type": "action",
                "action": "routine",
                "mode": "away",
                "off": [],
                "close": [],
                "alarm": "away",
            }
        )
        assert (await next_of(ws, "routine"))["alarm"] == "away"
        assert module.fake.sets == ["Alarmanlage armAway"]
        # undo never disarms
        module.fake.sets.clear()
        await ws.send_json({"type": "action", "action": "undo"})
        await asyncio.sleep(0.2)
        assert module.fake.sets == []
        await ws.close()


def test_languages():
    import os
    import re

    assert dash_module.choose_language("fr", "de-DE,de;q=0.9") == "fr"
    assert dash_module.choose_language("", "nl-BE,nl;q=0.9,en;q=0.8") == "nl"
    assert dash_module.choose_language("xx", "pt-BR,it;q=0.8") == "it"
    assert dash_module.choose_language("", "") == "en"
    assert dash_module.lang_script("de") == b'window.DASH_LANG = {"code":"de"};\n'
    texts = {}
    for code in dash_module.LANGUAGES[2:]:
        script = dash_module.lang_script(code).decode()
        data = json.loads(script[len("window.DASH_LANG = ") : -2])
        assert data["code"] == code and data["name"] and data["texts"]
        texts[code] = data["texts"]
        assert len(data["texts"]["weekdays"]) == 7
        assert len(data["texts"]["months"]) == 12
    # the same keys and placeholders in every language as in English
    source = open(os.path.join(dash_module.WWW_DIR, "app.js"), encoding="utf-8").read()
    english = source[source.index("var EN = {") : source.index("var LANG = ")]
    for code, found in texts.items():
        for key, value in found.items():
            assert re.search(r"[\s{]" + key + ":", english), f"{code}: {key}"
            if isinstance(value, str):
                match = re.search(r"[\s{]" + key + r': "((?:[^"\\]|\\.)*)"', english)
                wanted = set(re.findall(r"\{\w+\}", match.group(1)))
                assert set(re.findall(r"\{\w+\}", value)) == wanted, f"{code}: {key}"
    # and every English text is translated
    english = english[: english.index("\n  };")]
    keys = set(re.findall(r"(?:^|\{|, |\n\s+)(\w+): [\[\"']", english))
    assert len(keys) > 400
    for code, found in texts.items():
        assert not keys - set(found), f"{code}: {sorted(keys - set(found))}"


@pytest.mark.asyncio
async def test_lang_script_served(module):
    async with aiohttp.ClientSession() as session:
        async with session.get(
            base(module) + "lang.js", headers={"Accept-Language": "it-IT"}
        ) as resp:
            assert "Italiano" in await resp.text()
        async with session.get(
            base(module) + "lang.js",
            headers={"Accept-Language": "it-IT", "Cookie": "dashLang=de"},
        ) as resp:
            assert await resp.text() == 'window.DASH_LANG = {"code":"de"};\n'


def view_device(name, sets="", readings=None, **extra):
    return {
        "NAME": name,
        "TYPE": extra.pop("TYPE", "MQTT2_DEVICE"),
        "FHEMPYTYPE": extra.pop("FHEMPYTYPE", ""),
        "alias": "",
        "room": "Haus",
        "sets": sets,
        "readings": readings or {},
        "attrs": extra.pop("attrs", {}),
    }


def test_device_views_found_by_commands_and_readings():
    from fhempy.lib.dashboard import views

    vacuum = view_device(
        "robby",
        "start stop pause dock locate fan_speed:quiet,balanced,turbo",
        {"state": "cleaning", "batteryPercent": "81", "cleaned_area": "23.5"},
    )
    car = view_device(
        "x1",
        "lock unlock start_charging stop_charging update",
        {
            "soc": "64",
            "range": "212 km",
            "mileage": "12345",
            "charging_status": "CHARGING",
            "locked": "true",
            "charging_power": "7.4",
        },
    )
    kia = view_device("ev", "", {"soc": "50"}, TYPE="fhempy", FHEMPYTYPE="kia_hyundai")
    wallbox = view_device(
        "wb",
        "charge_mode:Fast,Eco,Eco+,Stop",
        {
            "plug_status": "EV Connected",
            "charge_mode": "Eco",
            "power_ct": "3.7",
            "energy_today": "8.2",
        },
    )
    heatpump = view_device(
        "wp",
        "",
        {
            "flow_temperature": "35.2",
            "return_temperature": "30.1",
            "outside_temperature": "4",
            "compressor": "on",
            "cop": "3.9",
        },
    )
    valve = view_device("garden", "on off", {"state": "off", "soil_moisture": "31"})
    plug = view_device("plug", "on off", {"state": "on", "power": "12"})
    # a name says nothing
    named = view_device("Saugroboter_Auto_Wallbox", "on off", {"state": "on"})
    assert views.detect(vacuum) == "vacuum"
    assert views.detect(car) == "car"
    assert views.detect(kia) == "car"
    assert views.detect(wallbox) == "wallbox"
    assert views.detect(heatpump) == "heatpump"
    assert views.detect(valve) == "irrigation"
    assert views.detect(plug) is None
    assert views.detect(named) is None
    assert (
        views.detect(view_device("v", "", attrs={"genericDeviceType": "vacuum"}))
        == "vacuum"
    )

    assert views.state("vacuum", vacuum) == {
        "status": "cleaning",
        "battery": 81,
        "area": 23.5,
    }
    assert views.features("vacuum", vacuum) == {
        "view": "vacuum",
        "actions": ["start", "pause", "stop", "dock", "locate"],
        "modes": ["quiet", "balanced", "turbo"],
    }
    state = views.state("car", car)
    assert state["charging"] is True and state["locked"] is True
    assert state["soc"] == 64 and state["range"] == 212 and state["mileage"] == 12345
    assert state["power"] == 7400
    assert views.state("wallbox", wallbox)["power"] == 3700
    assert views.state("wallbox", wallbox)["mode"] == "Eco"
    hp = views.state("heatpump", heatpump)
    assert hp["compressor"] is True and hp["flow"] == 35.2 and hp["cop"] == 3.9
    heatpump["readings"]["compressor"] = "62"
    assert views.state("heatpump", heatpump)["compressor_pct"] == 62
    heatpump["readings"]["compressor"] = "0"
    assert views.state("heatpump", heatpump)["compressor"] is False
    assert views.state("irrigation", valve) == {"moisture": 31, "on": False}

    # only commands the device has, modes only from its list
    assert views.command("vacuum", vacuum, "dock") == ["dock"]
    assert views.command("vacuum", vacuum, "mode", "turbo") == ["fan_speed turbo"]
    assert views.command("vacuum", vacuum, "mode", "rm -rf") == []
    assert views.command("car", car, "unlock") == ["unlock"]
    assert views.command("car", car, "climate_start") == []
    assert views.command("wallbox", wallbox, "mode", "Eco+") == ["charge_mode Eco+"]
    assert views.command("irrigation", valve, "toggle") == ["on"]
    assert views.command("irrigation", valve, "shell") == []

    assert views.parse_views("robby:vacuum, plug:none,bad:rocket,:car") == {
        "robby": "vacuum",
        "plug": "none",
    }
    assert views.format_views({"b": "car", "a": "none"}) == "a:none,b:car"

    # in the model: own kind, 'none' keeps the normal tile, chosen wins
    built = model.build(
        {"robby": vacuum, "garden": valve, "plug": plug},
        device_views={"garden": "none", "plug": "irrigation"},
    )
    tiles = built["tiles"]
    assert tiles["robby"]["kind"] == "vacuum" and tiles["robby"]["detected"] is True
    assert tiles["garden"]["kind"] == "switch"
    assert tiles["plug"]["kind"] == "irrigation" and tiles["plug"]["detected"] is False
    assert tiles["plug"]["state"]["on"] is True
    assert model.command(tiles["robby"], vacuum, "start") == ["start"]
    assert "irrigation" in model.TIMER_KINDS
    assert "cleaned_area" in model.READINGS


@pytest.mark.asyncio
async def test_device_view_chosen_on_tablet(module):
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json(
            {"type": "device_view", "id": "ku_Kaffeemaschine", "view": "irrigation"}
        )
        tile = (await next_of(ws, "model"))["tiles"]["ku_Kaffeemaschine"]
        assert tile["kind"] == "irrigation"
        assert module._attr_device_views == "ku_Kaffeemaschine:irrigation"
        await ws.send_json(
            {"type": "device_view", "id": "ku_Kaffeemaschine", "view": "rocket"}
        )
        await ws.send_json(
            {"type": "device_view", "id": "ku_Kaffeemaschine", "view": ""}
        )
        tile = (await next_of(ws, "model"))["tiles"]["ku_Kaffeemaschine"]
        assert tile["kind"] == "outlet"
        assert module._attr_device_views == ""


def test_energy_report_from_hourly_values():
    hour = 1_800_000_000
    now = hour + 3 * 3600 + 1800
    buckets = [(hour + i * 3600, hour + (i + 1) * 3600) for i in range(4)]
    sources = {"solar": ("PV", "pv", None), "grid": ("Meter", "grid", 1)}
    series = {
        # kW without unit: 2 kW all the time
        ("PV", "pv"): {"carry": 2.5, "rows": [(hour, 1.5, 1, 1.5, 1.5)]},
        # 1000 W from the grid, then 500 W fed in from the second hour on
        ("Meter", "grid"): {
            "carry": 1000.0,
            "rows": [(hour + 3600, -500.0, 1, -500.0, -500.0)],
        },
        ("Plug", "power"): {
            "carry": None,
            "rows": [(hour + 7200, 200.0, 1, 200.0, 200.0)],
        },
    }
    consumers = [
        ("Plug", "Kaffee", "Plug", "power"),
        ("Quiet", "Quiet", "Quiet", "power"),
    ]
    report = model.energy_report(series, sources, consumers, buckets, now, (0.3, 0.08))
    totals = report["totals"]
    # solar: 2 + 1.5 + 1.5 + 0.75 (half an hour so far)
    assert totals["solar"] == pytest.approx(5.75)
    # first hour average of 1000 W at the start and 1000 W: 1 kWh
    assert totals["import"] == pytest.approx(1.25)
    # 250 W import in the second hour, then 500 W and half an hour fed in
    assert totals["export"] == pytest.approx(0.5 + 0.25)
    assert totals["load"] == pytest.approx(5.75 + 1.25 - 0.75)
    assert totals["cost"] == pytest.approx(1.25 * 0.3, abs=0.01)
    assert totals["revenue"] == pytest.approx(0.75 * 0.08, abs=0.01)
    assert totals["autarky"] == 80
    assert [b["at"] for b in report["bars"]] == [b[0] for b in buckets]
    assert report["bars"][0]["import"] == pytest.approx(1.0)
    assert report["consumers"] == [
        {"id": "Plug", "name": "Kaffee", "kwh": 0.3, "cost": pytest.approx(0.09)}
    ]
    assert report["price"] == "attr"
    # a price reading wins over the attribute
    sources["price"] = ("Meter", "price", 1)
    series[("Meter", "price")] = {"carry": 0.4, "rows": []}
    report = model.energy_report(series, sources, [], buckets, now, (0.3, None))
    assert report["price"] == "reading"
    assert report["totals"]["cost"] == pytest.approx(1.25 * 0.4, abs=0.01)
    assert "revenue" not in report["totals"]
    # without a grid meter the cost is what the house used
    report = model.energy_report(
        {("PV", "load"): {"carry": 1000.0, "rows": []}},
        {"load": ("PV", "load", 1)},
        [],
        buckets,
        now,
        (0.3, None),
    )
    assert report["totals"]["cost"] == pytest.approx(3.5 * 0.3, abs=0.01)


def test_energy_price_attribute():
    assert model.parse_energy_price("0.32") == (0.32, None)
    assert model.parse_energy_price("0.32,0.08") == (0.32, 0.08)
    assert model.parse_energy_price("") is None
    assert model.parse_energy_price("abc") is None
    assert model.parse_energy_price("0.3,0.1,1") is None
    assert model.parse_energy_price("20") is None
    assert model.format_energy_price(0.32, 0.08) == "0.32,0.08"
    infos = {"PV": {**fake_home.DEVICES["PV"], "NAME": "PV"}}
    assert model.energy_sources(infos) == {
        "solar": ("PV", "inverter_output_power", None),
        "load": ("PV", "electrical_load", None),
    }


@pytest.mark.asyncio
async def test_energy_page(module, mocker):
    asked = []

    class FakeTimeline:
        async def hourly_values(self, readings, start, end):
            asked.append((sorted(readings), start, end))
            return {r: {"carry": 1.0, "rows": []} for r in readings}

    mocker.patch.object(module, "timeline_device", return_value=FakeTimeline())
    _, answer = await pair(module)
    auth = {"Authorization": "Bearer " + answer["token"]}
    async with aiohttp.ClientSession() as session:
        async with session.get(
            base(module) + "api/energy?range=week", headers=auth
        ) as resp:
            data = await resp.json()
        assert len(data["bars"]) == 7
        assert data["range"] == "week"
        assert data["sources"] == ["load", "solar"]
        assert ("ku_Kaffeemaschine", "power") in asked[0][0]
        assert asked[0][2] - asked[0][1] >= 7 * 86400 - 3600
        async with session.get(
            base(module) + "api/energy?range=year", headers=auth
        ) as resp:
            assert resp.status == 400
        async with session.get(base(module) + "api/energy") as resp:
            assert resp.status == 401

        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "energy_price", "price": "0,32", "feed_in": "0,08"})
        for _ in range(50):
            if module._attr_energy_price:
                break
            await asyncio.sleep(0.02)
        assert module._attr_energy_price == "0.32,0.08"
        async with session.get(
            base(module) + "api/energy?range=day", headers=auth
        ) as resp:
            data = await resp.json()
        assert len(data["bars"]) in (23, 24, 25)
        assert data["price_attr"] == "0.32,0.08"
        # nonsense is ignored, empty deletes
        await ws.send_json({"type": "energy_price", "price": "viel"})
        await ws.send_json({"type": "energy_price", "price": ""})
        for _ in range(50):
            if not module._attr_energy_price:
                break
            await asyncio.sleep(0.02)
        assert module._attr_energy_price == ""
        await ws.close()

    mocker.patch.object(module, "timeline_device", return_value=None)
    async with aiohttp.ClientSession() as session:
        async with session.get(base(module) + "api/energy", headers=auth) as resp:
            assert (await resp.json()) == {"error": "no timeline"}


def test_layout_start_page():
    assert clean_layout({"start": "cameras"}) == {"start": "cameras"}
    assert clean_layout({"start": "history"}) == {}


def test_layout_calendar_days():
    assert clean_layout({"cal_days": 7}) == {"cal_days": 7}
    assert clean_layout({"cal_days": 5}) == {}
    assert clean_layout({"cal_days": True}) == {}


def test_layout_home_columns():
    layout = clean_layout(
        {
            "home": {
                "left": ["rooms", "cam:Door", 5, "x" * 300],
                "right": ["#Garden", "tile:lamp"],
                "middle": ["weather"],
            }
        }
    )
    assert layout == {
        "home": {
            "left": ["rooms", "cam:Door", "x" * 200],
            "right": ["#Garden", "tile:lamp"],
        }
    }
    assert clean_layout({"home": ["rooms"]}) == {}
    assert len(clean_layout({"home": {"left": ["a"] * 100}})["home"]["left"]) == 60


def test_parse_floors():
    floors = model.parse_floors("EG=Küche, Wohnzimmer;OG=Bad,Küche;EG=Flur; =x")
    assert floors == [
        {"name": "EG", "rooms": ["Küche", "Wohnzimmer"]},
        {"name": "OG", "rooms": ["Bad"]},
    ]
    assert model.parse_floors(model.format_floors(floors)) == floors
    assert model.format_floors([{"name": "A;B=", "rooms": ["x,y"]}]) == "A B=x y"


@pytest.mark.asyncio
async def test_floors_set_on_tablet(module):
    _, answer = await pair(module)
    module.tablets[answer["tablet"]["id"]]["rooms"] = []
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        floors = [{"name": "EG", "rooms": ["Küche", "Wohnzimmer"]}]
        await ws.send_json({"type": "floors", "floors": floors})
        await asyncio.sleep(0.1)
        assert module._attr_floors == "EG=Küche,Wohnzimmer"
        assert module.head["floors"] == floors
        await ws.send_json({"type": "floors", "floors": []})
        await asyncio.sleep(0.1)
        assert module.head["floors"] == []


def test_layout_tile_sizes_and_headings():
    layout = clean_layout(
        {
            "tile_size": {"wz_Licht": "b", "wz_Tv": "huge"},
            "tile_order": {"Wohnzimmer": ["#Decke", "wz_Licht"]},
        }
    )
    assert layout["tile_size"] == {"wz_Licht": "b"}
    assert layout["tile_order"] == {"Wohnzimmer": ["#Decke", "wz_Licht"]}


def test_layout_accent_colour():
    for value in ("amber", "teal", "lamps"):
        assert clean_layout({"accent": value}) == {"accent": value}
    assert clean_layout({"accent": "#ff0000"}) == {}


@pytest.mark.asyncio
async def test_bug_info_has_versions_but_no_names(module):
    module._attr_alarm_pin = "1234"
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "bug_info"})
        while True:
            message = await ws.receive_json(timeout=2)
            if message["type"] == "bug_info":
                break
        info = message["info"]
        assert info["fhempy"] and info["python"]
        assert info["tiles"] == len(module.data["tiles"])
        assert "alarm_pin" in info["attrs"]
        text = json.dumps(info)
        # neither device names nor the PIN
        assert "1234" not in text and "wz_" not in text


def test_layout_simple_display():
    for value in ("auto", "on", "off"):
        assert clean_layout({"lite": value}) == {"lite": value}
    assert clean_layout({"lite": "fast"}) == {}


def test_layout_screensaver_minutes():
    assert clean_layout({"saver": 10}) == {"saver": 10}
    assert clean_layout({"saver": 0}) == {"saver": 0}
    for bad in (7, "5", False, True, None, 300):
        assert clean_layout({"saver": bad}) == {}


def test_motion_tile_knows_since_when():
    fake = FakeFhem()
    tiles = model.build(fake.infos(fake.devices))["tiles"]
    motion = next(t for t in tiles.values() if t["kind"] == "motion")
    assert motion["state"]["occupied"] is False
    assert motion["state"]["since"]


def test_may_open_windows():
    assert model.clean_window("7:00-20:00") == "07:00-20:00"
    assert model.clean_window("22:00 - 6:30") == "22:00-06:30"
    for bad in ("", "7-20", "25:00-06:00", "08:00-08:00", "08:61-09:00", None):
        assert model.clean_window(bad) is None
    windows = model.parse_may_open("Hoftor=07:00-20:00, Garage=8:00-18:00,Tor=x")
    assert windows == {"Hoftor": "07:00-20:00", "Garage": "08:00-18:00"}
    assert model.parse_may_open(model.format_may_open(windows)) == windows
    assert model.may_open_now("07:00-20:00", 7 * 60)
    assert not model.may_open_now("07:00-20:00", 20 * 60)
    # over midnight
    assert model.may_open_now("22:00-06:00", 23 * 60)
    assert model.may_open_now("22:00-06:00", 60)
    assert not model.may_open_now("22:00-06:00", 12 * 60)


@pytest.mark.asyncio
async def test_may_open_set_on_tablet(module):
    module._attr_may_open = "wz_Fenster=07:00-20:00,wz_Stehlampe=07:00-20:00"
    await module.reload()
    assert module.data["tiles"]["wz_Fenster"]["may_open"] == "07:00-20:00"
    # only doors and windows
    assert "may_open" not in module.data["tiles"]["wz_Stehlampe"]
    window = next(o for o in module.head["open"] if o["id"] == "wz_Fenster")
    assert window["may_open"] == "07:00-20:00"
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json(
            {"type": "may_open", "id": "bad_Fenster", "window": "9:00-17:30"}
        )
        await asyncio.sleep(0.1)
        assert module.data["tiles"]["bad_Fenster"]["may_open"] == "09:00-17:30"
        await ws.send_json({"type": "may_open", "id": "wz_Fenster", "window": ""})
        await asyncio.sleep(0.1)
        assert "may_open" not in module.data["tiles"]["wz_Fenster"]
        assert module.may_open() == {
            "bad_Fenster": "09:00-17:30",
            "wz_Stehlampe": "07:00-20:00",
        }
        await ws.close()


@pytest.mark.asyncio
async def test_measure_only_plug_is_never_switched(module):
    module._attr_measure_only = "ku_Kaffeemaschine"
    await module.reload()
    plug = module.data["tiles"]["ku_Kaffeemaschine"]
    assert plug["measure"] is True and plug["keep_on"] is True
    info = module.infos["ku_Kaffeemaschine"]
    for action in ("on", "off", "toggle"):
        assert model.command(plug, info, action) == []
    running = next(r for r in module.head["running"] if r["id"] == "ku_Kaffeemaschine")
    assert running["measure"] is True
    _, answer = await pair(module)
    module.tablets[answer["tablet"]["id"]]["rooms"] = []
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        module.fake.sets.clear()
        await ws.send_json(
            {"type": "action", "action": "off", "id": "ku_Kaffeemaschine"}
        )
        await asyncio.sleep(0.1)
        assert module.fake.sets == []
        await ws.send_json(
            {"type": "measure_only", "id": "ku_Kaffeemaschine", "measure": False}
        )
        await asyncio.sleep(0.1)
        assert "measure" not in module.data["tiles"]["ku_Kaffeemaschine"]
        await ws.close()


def test_header_lists_playing_media():
    speaker = bose()
    speaker["NAME"] = "speaker"
    paused = bose(state="paused", playStatus="PAUSE_STATE")
    paused["NAME"] = "paused"
    infos = {"speaker": speaker, "paused": paused}
    data = model.build(infos)
    head = model.header(infos, data["tiles"])
    assert [p["id"] for p in head["playing"]] == ["speaker"]
    playing = head["playing"][0]
    assert playing["title"] == "Track" and playing["artist"] == "Artist"
    assert playing["room"] == "Wohnzimmer"
    # playing music is not switched off by "All off"
    assert "speaker" not in {r["id"] for r in head["running"]}


def test_power_from_other_reading_names():
    plug = {
        "NAME": "p",
        "TYPE": "dummy",
        "sets": "on off",
        "readings": {"state": "on", "cur_power": "650.5"},
    }
    assert model.power_reading(plug) == "cur_power"
    assert model.tile_state("outlet", plug)["power"] == 650.5
    assert "cur_power" in model.READING_SET
    # "power" wins when a device has both
    plug["readings"]["power"] = "12"
    assert model.power_reading(plug) == "power"
    assert model.tile_state("outlet", plug)["power"] == 12
    assert model.power_reading({"readings": {"state": "on"}}) is None


def test_tasmota_plug_shows_power_voltage_current_energy():
    # Tasmota plug via MQTT2_DEVICE: ENERGY_* readings from tele/.../SENSOR
    plug = {
        "NAME": "p",
        "TYPE": "MQTT2_DEVICE",
        "sets": "on:noArg off:noArg toggle:noArg",
        "readings": {
            "state": "on",
            "ENERGY_Power": "39",
            "ENERGY_Voltage": "230",
            "ENERGY_Current": "0.264",
            "ENERGY_Today": "0.698",
            "ENERGY_Total": "119.101",
        },
    }
    assert model.power_reading(plug) == "ENERGY_Power"
    state = model.tile_state("switch", plug)
    assert state["power"] == 39
    assert state["voltage"] == 230
    assert state["current"] == 0.264
    assert state["energy_today"] == 0.698
    assert state["energy_total"] == 119.101
    for name in (
        "ENERGY_Power",
        "ENERGY_Voltage",
        "ENERGY_Current",
        "ENERGY_Today",
        "ENERGY_Total",
    ):
        assert name in model.READING_SET
    # a voltage below the mains is the one of a battery: not shown
    remote = {
        "NAME": "r",
        "sets": "on off",
        "readings": {"state": "on", "voltage": "3.0"},
    }
    assert "voltage" not in model.tile_state("switch", remote)
    # plugs without these readings stay as before
    assert (
        set(model.tile_state("outlet", {"readings": {"state": "on"}}))
        & set(model.METER_READINGS)
        == set()
    )


@pytest.mark.asyncio
async def test_tasmota_power_event_updates_tile(module):
    info = module.infos["wz_Fernseher"]
    info["readings"].pop("power")
    info["readings"]["ENERGY_Power"] = "0"
    await module.handle_event("wz_Fernseher", "ENERGY_Power", "1200")
    await module.handle_event("wz_Fernseher", "ENERGY_Total", "12.5")
    item = module.data["tiles"]["wz_Fernseher"]
    assert item["state"]["power"] == 1200
    assert item["state"]["energy_total"] == 12.5
    consumers = module.energy_consumers({})
    assert ("wz_Fernseher", item["name"], "wz_Fernseher", "ENERGY_Power") in consumers


@pytest.mark.asyncio
async def test_cur_power_updates_tile_watch_and_energy(module):
    info = module.infos["wz_Fernseher"]
    info["readings"].pop("power")
    info["readings"]["cur_power"] = "0"
    await module.handle_event("wz_Fernseher", "cur_power", "1500")
    item = module.data["tiles"]["wz_Fernseher"]
    assert item["state"]["power"] == 1500
    assert "wz_Fernseher" in module.watches
    consumers = module.energy_consumers({})
    assert ("wz_Fernseher", item["name"], "wz_Fernseher", "cur_power") in consumers


def test_appliance_done_by_parsing():
    assert model.parse_done_by("A:Door, B:Motion,C:,:x") == {"A": "Door", "B": "Motion"}
    assert (
        model.format_done_by({"B": "Motion", "A": "Door", "C": ""}) == "A:Door,B:Motion"
    )
    # motion: only when somebody comes, not when the room gets quiet
    assert model.done_by_triggers("motion", {"occupied": False}, {"occupied": True})
    assert not model.done_by_triggers("motion", {"occupied": True}, {"occupied": False})
    # a door contact: opened or closed
    assert model.done_by_triggers("contact", {"closed": True}, {"closed": False})
    assert model.done_by_triggers("contact", {"closed": False}, {"closed": True})
    assert not model.done_by_triggers(
        "contact", {"closed": True}, {"closed": True, "since": "x"}
    )
    # anything else: any change, but no battery or time only
    assert model.done_by_triggers("switch", {"on": False}, {"on": True})
    assert not model.done_by_triggers(
        "switch", {"on": True}, {"on": True, "battery_low": True}
    )
    assert clean_layout({"speak": True})["speak"] is True
    assert "speak" not in clean_layout({"speak": "yes"})


@pytest.mark.asyncio
async def test_appliance_done_by_door_contact(module):
    module.fake.appliances = {"appliance_wz_Fernseher": ("wz_Fernseher", "")}
    module._attr_appliances = "wz_Fernseher:dryer"
    await module.appliances_changed()
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        # the tablet chooses the window contact as "done by" device
        await ws.send_json(
            {"type": "appliance_done_by", "id": "wz_Fernseher", "by": "wz_Fenster"}
        )
        head = (await next_of(ws, "header"))["header"]
        known = head["appliances"]["known"]
        assert (
            known[0]["by"] == "wz_Fenster" and known[0]["by_name"] == "Fenster Garten"
        )
        assert any(
            "appliance_wz_Fernseher done_by wz_Fenster" in c for c in module.fake.codes
        )
        # unknown devices and the plug itself are refused
        count = len(module.fake.codes)
        for by in ("nothing_here", "wz_Fernseher"):
            await module.set_appliance_done_by(
                {"name": "t"}, {"id": "wz_Fernseher", "by": by}
            )
        assert len(module.fake.codes) == count
        # what the appliance device tells wins
        await module.handle_event(
            "appliance_wz_Fernseher",
            ".status",
            json.dumps({"what": "dryer", "state": "off", "by": "wz_Fenster"}),
        )
        assert module.make_header()["appliances"]["known"][0]["by"] == "wz_Fenster"
        # no "done by" device any more
        await ws.send_json(
            {"type": "appliance_done_by", "id": "wz_Fernseher", "by": ""}
        )
        while (await next_of(ws, "header"))["header"]["appliances"]["known"][0]["by"]:
            pass
        assert any(
            "CommandDeleteAttr(undef, 'appliance_wz_Fernseher done_by')" in c
            for c in module.fake.codes
        )


def test_fhem_state_parts():
    assert model.fhem_state("on") == [{"text": "on"}]
    assert model.fhem_state(
        '<a href="https://example.org/a?b=1&amp;c=2">Open</a> 21 &deg;C'
    ) == [
        {"text": "Open", "href": "https://example.org/a?b=1&c=2"},
        {"text": " 21 °C"},
    ]
    assert model.fhem_state("<div>T: 21<br>H: 40</div>") == [{"text": "T: 21 H: 40"}]
    assert model.fhem_state("see https://example.org/x. ok") == [
        {"text": "see "},
        {"text": "https://example.org/x", "href": "https://example.org/x"},
        {"text": ". ok"},
    ]
    # never a script as link
    assert model.fhem_state("<a href='javascript:alert(1)'>bad</a>") == [
        {"text": "bad"}
    ]
    assert model.fhem_state('<img src="x.png">') is None
    assert model.fhem_state(None) is None
    long = model.fhem_state("x" * 500)
    assert len(long[0]["text"]) == model.FHEM_STATE_MAX


@pytest.mark.asyncio
async def test_fhem_state_shown_on_tile(module):
    module.fake.devices["wz_Stehlampe"]["STATE"] = (
        'An <a href="https://example.org/lamp">Info</a>'
    )
    module._attr_fhem_state = "wz_Stehlampe"
    await module.reload()
    lamp = module.data["tiles"]["wz_Stehlampe"]
    assert lamp["fhem_state"] is True
    assert lamp["state"]["fhem"] == [
        {"text": "An "},
        {"text": "Info", "href": "https://example.org/lamp"},
    ]
    # STATE has no event of its own: read again after an event of the device
    assert "wz_Stehlampe" in module.event_filter()
    module.fake.devices["wz_Stehlampe"]["STATE"] = "Aus"
    module.fake.devices["wz_Stehlampe"]["readings"]["state"] = "off"
    await module.handle_event("wz_Stehlampe", "state", "off")
    assert lamp["state"]["fhem"][0]["text"] == "An "
    await asyncio.sleep(dash_module.FHEM_STATE_DELAY + 0.2)
    assert lamp["state"]["fhem"] == [{"text": "Aus"}]
    assert lamp["state"]["on"] is False
    # other tiles keep their own state
    assert "fhem" not in module.data["tiles"]["wz_Deckenlicht"]["state"]


@pytest.mark.asyncio
async def test_fhem_state_switched_on_tablet(module):
    _, answer = await pair(module)
    module.tablets[answer["tablet"]["id"]]["rooms"] = []
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "fhem_state", "id": "wz_Stehlampe", "on": True})
        await asyncio.sleep(0.1)
        assert module._attr_fhem_state == "wz_Stehlampe"
        lamp = module.data["tiles"]["wz_Stehlampe"]
        assert lamp["fhem_state"] is True
        assert lamp["state"]["fhem"] == [{"text": "on"}]
        await ws.send_json({"type": "fhem_state", "id": "wz_Stehlampe", "on": False})
        await asyncio.sleep(0.1)
        assert module._attr_fhem_state == ""
        assert "fhem_state" not in module.data["tiles"]["wz_Stehlampe"]
        await ws.close()


@pytest.mark.asyncio
async def test_undefine_during_define_keeps_the_port_free(mocker):
    """the dashboard moved to a worker process while its Define was still
    running: Define started the web server after Undefine, the old instance
    kept the port forever and the new one couldn't start"""
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    port = free_port()
    mock_fhem.attributes[NAME] = {"port": str(port), "https_port": "0"}
    fake = FakeFhem()
    mocker.patch("fhempy.lib.fhem.sendCommandHash", fake.send)
    mocker.patch("fhempy.lib.fhem.setEventDevices", set_event_devices)
    mocker.patch("fhempy.lib.fhem.setDefaultAttrs", set_default_attrs)
    mod = dashboard(logger)
    fake.module = mod
    started = asyncio.Event()
    original = mod.start_server

    async def slow_start_server():
        started.set()
        await asyncio.sleep(0.2)
        await original()

    mocker.patch.object(mod, "start_server", slow_start_server)
    define = asyncio.create_task(
        mod.Define({"NAME": NAME, "FHEMPYTYPE": "dashboard"}, [], {})
    )
    await started.wait()
    await mod.Undefine(mod.hash)
    await define
    assert mod.runners == []
    # the port is free for the new instance
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", port))
    mock_fhem.attributes.pop(NAME, None)


@pytest.mark.asyncio
async def test_hidden_tablet_gets_changes_when_it_shows_again(module):
    """A hidden page (phone locked, other tab) gets no tile and header updates.
    When it shows again it gets the newest state of what changed, other
    messages always go out."""
    _, answer = await pair(module)
    async with aiohttp.ClientSession() as session:
        ws, welcome = await connect(session, module, answer["token"])
        assert welcome["type"] == "welcome"
        await ws.send_json({"type": "view", "visible": False})
        await asyncio.sleep(0.1)
        item = module.data["tiles"]["wz_Deckenlicht"]
        for on in (False, True, False):
            item["state"] = {**item["state"], "on": on}
            await module.send_tile(item, {"on"})
        module.head = {**module.head, "test": 1}
        await module.send_header()
        await module.broadcast({"type": "motion", "rooms": ["Flur"]})
        # only the message which isn't a tile or the header came through
        assert (await ws.receive_json(timeout=5))["type"] == "motion"

        await ws.send_json({"type": "view"})
        tiles = await ws.receive_json(timeout=5)
        assert tiles["type"] == "tiles"
        assert [t["id"] for t in tiles["tiles"]] == ["wz_Deckenlicht"]
        assert tiles["tiles"][0]["state"]["on"] is False
        head = await ws.receive_json(timeout=5)
        assert head["type"] == "header" and head["header"]["test"] == 1

        # visible again: every change goes out right away
        await module.send_tile(item, {"on"})
        assert (await ws.receive_json(timeout=5))["type"] == "tile"
        await ws.close()
    await asyncio.sleep(0.1)
    assert not module.views


@pytest.mark.asyncio
async def test_numbers_only_for_tiles_on_the_page(module):
    """The watts of a plug in another room are not sent until the tablet shows
    the plug, on and off always are (counters of all pages)."""
    _, answer = await pair(module)
    plug = module.data["tiles"]["ku_Kaffeemaschine"]
    async with aiohttp.ClientSession() as session:
        ws, _ = await connect(session, module, answer["token"])
        await ws.send_json({"type": "view", "ids": ["wz_Deckenlicht"]})
        await asyncio.sleep(0.1)
        for power in ("11", "12"):
            await module.handle_event("ku_Kaffeemaschine", "power", power)
        assert plug["state"]["power"] == 12
        view = next(iter(module.views.values()))
        assert view.kept == {"ku_Kaffeemaschine": {"power"}}

        # shown now: the newest value comes at once
        await ws.send_json({"type": "view", "ids": ["ku_Kaffeemaschine"]})
        message = await next_of(ws, "tiles")
        assert [t["state"]["power"] for t in message["tiles"]] == [12]
        await module.handle_event("ku_Kaffeemaschine", "power", "13")
        assert (await next_of(ws, "tile"))["tile"]["state"]["power"] == 13
        await ws.close()


def test_tablet_view_needs():
    plug = {"id": "plug", "kind": "outlet"}
    sensor = {"id": "temp", "kind": "temperature"}
    view = TabletView()
    # a tablet which doesn't tell what it shows gets everything
    assert view.needs(plug, {"power"})
    # home page: climate of the rooms, no watts
    view.update({"ids": [], "climate": True})
    assert not view.needs(plug, {"power", "current"})
    assert view.needs(plug, {"power", "on"})
    assert view.needs(sensor, {"temperature"})
    # a room
    view.update({"ids": ["x"], "climate": False})
    assert not view.needs(sensor, {"temperature", "seen"})
    assert view.needs(sensor, {"battery_low"})
    assert view.needs(sensor, None)
    # kept back numbers go out with the next real change
    assert view.keeps_back(plug, {"power"})
    assert not view.keeps_back(plug, {"on"})
    assert not view.kept
    # wrong ids: everything
    view.update({"ids": "plug"})
    assert view.ids is None


def test_fhem_state_link_after_anchor_without_href():
    assert model.fhem_state(
        '<a name="x">top</a> <a title=t href=http://a.b>go</a>'
    ) == [
        {"text": "top "},
        {"text": "go", "href": "http://a.b"},
    ]
    # never closed, shown as text
    assert model.fhem_state('<a href="http://a.b">open') == [{"text": "open"}]
