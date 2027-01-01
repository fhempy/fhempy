import asyncio
import base64
import json
import logging
import re
import time
from pathlib import Path

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from fhempy.lib import fhem
from fhempy.lib.core import catalog
from fhempy.lib.dashboard import media
from fhempy.lib.radio import directory, speakers, stream
from fhempy.lib.radio import radio as radio_module

from tests.utils import catalog_fake, mock_fhem

logger = logging.getLogger(__name__)
NAME = "testradio"
STATIONS = [
    ("Radio North", "AT", "http://stream.example/north", "pop,hits"),
    ("Radio South", "DE", "https://stream.example/south", "rock"),
    ("Hitradio Lake", "AT", "http://stream.example/lake", ""),
]


def entry(number, name, country, url, tags="", **extra):
    return {
        "stationuuid": f"00000000-0000-0000-0000-{number:012d}",
        "name": name,
        "url": url,
        "url_resolved": url,
        "favicon": f"https://logo.example/{number}.png",
        "countrycode": country,
        "tags": tags,
        "codec": "MP3",
        "bitrate": 128,
        "hls": 0,
        **extra,
    }


ENTRIES = [entry(n, *s) for n, s in enumerate(STATIONS, start=1)]


def player(alias, **extra):
    return {
        "TYPE": "dummy",
        "sets": "play_media stop:noArg volume:slider,0,1,100",
        "readings": {"state": "idle", "volume": "20"},
        "attrs": {"alias": alias, "room": alias},
        **extra,
    }


# --- directory ------------------------------------------------------------


def test_station():
    found = directory.station(ENTRIES[0])
    assert found["name"] == "Radio North" and found["tags"] == ["pop", "hits"]
    assert directory.station({**ENTRIES[0], "hls": 1}) is None
    assert directory.station({**ENTRIES[0], "name": " "}) is None
    bad = "http://x.example/a b';{shutdown}"
    assert directory.station({**ENTRIES[0], "url": bad, "url_resolved": bad}) is None
    found = directory.station(
        {**ENTRIES[0], "name": "<b>A\nB</b>", "favicon": "javascript:1", "bitrate": "x"}
    )
    assert found["name"] == "b A B /b" and found["logo"] == ""
    assert found["bitrate"] == 0


def test_unique_prefers_encrypted_stream():
    plain = directory.station(entry(1, "Radio One", "AT", "http://a.example/1"))
    safe = directory.station(
        entry(2, "radio one", "AT", "https://a.example/1", favicon="")
    )
    other = directory.station(entry(3, "Radio One", "DE", "http://a.example/2"))
    found = directory.unique([plain, safe, other])
    assert [s["url"] for s in found] == ["https://a.example/1", "http://a.example/2"]
    assert found[0]["logo"] == plain["logo"]


def test_best():
    stations = [directory.station(e) for e in ENTRIES]
    assert directory.best(stations, "radio_south", "AT")["name"] == "Radio South"
    assert directory.best(stations, "radio", "AT")["name"] == "Radio North"
    # the own country before a station far away which begins with the name
    far = directory.station(entry(4, "Lake FM", "US", "http://a.example/3"))
    assert directory.best([far, *stations], "lake", "AT")["name"] == "Hitradio Lake"
    assert directory.best([], "lake") is None
    # whole words before a longer word which begins the same
    longer = directory.station(
        entry(5, "Radio Northern City", "AT", "http://a.example/4")
    )
    whole = directory.station(
        entry(6, "FM Radio North | HQ", "AT", "http://a.example/5")
    )
    assert directory.best([longer, whole], "Radio North", "AT") == whole


@pytest.mark.asyncio
async def test_servers(mocker):
    found = directory.Directory(logger)
    asked = []

    async def ask(server, path, params):
        asked.append(server)
        if path == "servers":
            return [
                {"name": "de9.api.radio-browser.info"},
                {"name": "evil.example"},
                {"name": "at9.api.radio-browser.info"},
            ]
        if server.startswith("de9"):
            raise TimeoutError
        return ENTRIES

    mocker.patch.object(found, "_ask", ask)
    mocker.patch.object(directory.random, "randrange", return_value=1)
    stations, more = await found.search("radio", "AT", "pop")
    assert len(stations) == 3 and not more
    assert asked[0] == directory.ENTRY and "evil.example" not in asked
    # a server which didn't answer is the last choice from now on
    asked.clear()
    await found.search("radio")
    assert asked == ["at9.api.radio-browser.info"]

    mocker.patch.object(found, "_ask", mocker.AsyncMock(side_effect=TimeoutError))
    with pytest.raises(directory.DirectoryError):
        await found.search("radio")
    await found.clicked("no id")


# --- stream ---------------------------------------------------------------


def test_titles():
    assert stream.split_title("Band - Song") == ("Song", "Band")
    assert stream.split_title("News") == ("News", "")
    assert stream.split_title("RADIO north", "Radio North") == ("", "")
    block = "StreamTitle='It's you - Öl';StreamUrl='';".encode()
    assert stream.parse_metadata(block + b"\0\0") == "It's you - Öl"
    assert stream.parse_metadata("StreamTitle='Öl';".encode("latin-1")) == "Öl"
    assert stream.parse_metadata(b"") == ""


@pytest.mark.asyncio
async def test_read_title_and_playlist():
    import aiohttp

    title = b"StreamTitle='Band - Song';".ljust(32, b"\0")

    async def icy(request):
        assert request.headers["Icy-MetaData"] == "1"
        return web.Response(
            body=b"x" * 64 + b"\0" + b"x" * 64 + b"\2" + title,
            headers={"icy-metaint": "64"},
        )

    async def silent(request):
        return web.Response(body=b"x")

    async def pls(request):
        return web.Response(text="[playlist]\nFile1=http://a.example/live\n")

    async def m3u(request):
        return web.Response(text="#EXTM3U\nlive.mp3\n")

    app = web.Application()
    for path, handler in (("icy", icy), ("no", silent), ("a.pls", pls), ("b.m3u", m3u)):
        app.router.add_get("/" + path, handler)
    async with TestServer(app) as server, aiohttp.ClientSession() as session:
        assert await stream.read_title(session, str(server.make_url("/icy"))) == (
            "Band - Song"
        )
        assert await stream.read_title(session, str(server.make_url("/no"))) is None
        found = await stream.resolve(session, str(server.make_url("/a.pls")))
        assert found == "http://a.example/live"
        found = await stream.resolve(session, str(server.make_url("/b.m3u")))
        assert found == str(server.make_url("/live.mp3"))


# --- speakers -------------------------------------------------------------


def test_find_speakers():
    infos = {
        "cast": player(
            "Cast", TYPE="fhempy", FHEMPYTYPE="googlecast", sets="play stop"
        ),
        "bose": player(
            "Bose", TYPE="fhempy", FHEMPYTYPE="bose_soundtouch", sets="play_radio off"
        ),
        "sonos": player("Sonos", TYPE="SONOSPLAYER", sets="PlayURI Stop Volume"),
        "tv": player("TV"),
        "lamp": {"TYPE": "dummy", "sets": "on off", "readings": {}, "attrs": {}},
        "garden": {"TYPE": "dummy", "sets": "stream off", "readings": {}, "attrs": {}},
        "old": player("Old", attrs={"disable": "1"}),
    }
    infos["tv"]["readings"]["state"] = "unavailable"
    infos["bose"]["readings"]["cloud"] = "bose"
    own = speakers.parse_own("garden:stream $URL, nonsense")
    found = speakers.find(infos, own)
    assert list(found) == ["bose", "cast", "garden", "sonos", "tv"]
    assert found["tv"].problem == "offline" and found["bose"].problem == "setup"
    station = {"name": "A = B: Ö", "url": "https://a.example/1?x=y"}
    assert speakers.play_args(found["cast"], station) == "play https://a.example/1?x=y"
    assert speakers.play_args(found["garden"], station) == (
        "stream https://a.example/1?x=y"
    )
    assert speakers.play_args(found["bose"], station) == (
        "play_radio https://a.example/1?x=y A B Ö"
    )
    assert speakers.play_args(found["sonos"], station) == (
        "PlayURI x-rincon-mp3radio://a.example/1?x=y"
    )
    assert found["bose"].stop == "off" and found["sonos"].volume == "Volume"


def test_speaker_state():
    assert speakers.playing({"state": "playing"}) is True
    assert speakers.playing({"playStatus": "PLAY_STATE", "state": "online"}) is True
    assert speakers.playing({"state": "idle"}) is False
    assert speakers.playing({"state": "offline"}) is False
    assert speakers.playing({"state": "???"}) is None
    assert speakers.volume({"volume": "30.4"}) == 30
    assert speakers.volume({"volume": "-"}) is None


# --- module ---------------------------------------------------------------


class Home:
    """FHEM with speakers which do what they are told"""

    def __init__(self):
        self.devices = {"sp_bath": player("Bath"), "sp_living": player("Living Room")}
        self.commands = []
        self.errors = {}
        self.silent = False

    async def send(self, hash, cmd, fields=None):
        if catalog_fake.is_catalog(cmd):
            return catalog_fake.answer(cmd, self.devices)
        found = re.match(r"CommandSet\(undef, '(\S+) (.*)'\)", cmd)
        if found:
            name, args = found.groups()
            self.commands.append(f"{name} {args}")
            if name in self.errors:
                return self.errors[name]
            if args.startswith("play_media") and not self.silent:
                self.event(name, "state", "playing")
            elif args == "stop":
                self.event(name, "state", "idle")
            elif args.startswith("volume"):
                self.event(name, "volume", args.split()[1])
        return ""

    def event(self, name, reading, value):
        self.devices[name]["readings"][reading] = value
        for callback in list(fhem.event_listeners.get(name, [])):
            asyncio.get_running_loop().create_task(callback(name, reading, value))


@pytest.fixture
def home(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = {}
    fake = Home()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    mocker.patch.object(fhem, "setDefaultAttrs", mocker.AsyncMock())
    mocker.patch.object(catalog, "_catalog", catalog.Catalog())

    async def ask(self, path, params=None):
        name = directory.plain((params or {}).get("name", ""))
        return [e for e in ENTRIES if name in directory.plain(e["name"])]

    mocker.patch.object(directory.Directory, "ask", ask)
    fake.title = "Band - Song"

    async def title(session, url):
        return fake.title

    mocker.patch.object(stream, "read_title", title)
    return fake


async def until(check):
    for _ in range(300):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError(mock_fhem.readings.get(NAME))


async def start():
    hash = {"NAME": NAME, "FHEMPYTYPE": "radio"}
    module = radio_module.radio(logger)
    await module.Define(hash, [NAME, "fhempy", "radio"], {})
    await until(lambda: module.speakers and "speaker" in mock_fhem.readings[NAME])
    return module, hash


async def command(module, hash, text):
    """like a set command of FHEM"""
    args, argsh = [NAME], {}
    for word in text.split():
        key, sep, value = word.partition("=")
        if sep and re.fullmatch(r"\w+", key):
            argsh[key] = value
        else:
            args.append(word)
    return await module.Set(hash, args, argsh)


async def page(module, hash, **data):
    """a change of the page with its answer"""
    data["rid"] = "r1"
    text = base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    assert await module.Set(hash, [NAME, "apply", text], {}) == ""
    return json.loads(await module.Get(hash, [NAME, "reply", "r1"], {}))


@pytest.mark.asyncio
async def test_set_commands(home):
    module, hash = await start()
    now = mock_fhem.readings[NAME]
    try:
        assert await command(module, hash, "on") == (
            "No station yet, e.g. play Radio Wien"
        )
        text = "play radio north speaker=livingroom volume=30 sleep=15"
        assert not await command(module, hash, text)
        assert home.commands == [
            "sp_living volume 30",
            "sp_living play_media http://stream.example/north",
        ]
        await until(lambda: now["title"] == "Song")
        assert now["state"] == "playing" and now["station"] == "Radio North"
        assert now["artist"] == "Band" and now["volume"] == 30
        assert now["sleep_until"] != "off" and now["favorite"] == 0

        assert not await command(module, hash, "add_favorite")
        assert not await command(module, hash, "add_favorite Radio South")
        assert now["favorite"] == 1 and now["favorites"] == "Radio North,Radio South"
        assert not await command(module, hash, "next")
        assert now["station"] == "Radio South" and now["favorite"] == 2
        assert not await command(module, hash, "favorite Radio_North")
        assert now["station"] == "Radio North"
        assert await command(module, hash, "favorite 7") == "No favorite 7"

        # the music moves along
        home.commands.clear()
        assert not await command(module, hash, "speaker Bath")
        assert home.commands == [
            "sp_living stop",
            "sp_bath play_media http://stream.example/north",
        ]
        assert now["speaker"] == "sp_bath"
        assert await command(module, hash, "speaker Cellar") == "No speaker Cellar"
        assert not await command(module, hash, "volume_up")
        assert home.commands[-1] == "sp_bath volume 25"

        assert await command(module, hash, "sleep never")
        assert not await command(module, hash, "sleep off")
        assert now["sleep_until"] == "off"
        assert not await command(module, hash, "off")
        assert home.commands[-1] == "sp_bath stop" and now["state"] == "off"
        assert await command(module, hash, "sleep 10") == "The radio doesn't play"
        assert not await command(module, hash, "toggle")
        assert now["state"] == "playing"
        assert await command(module, hash, "play Nowhere") == "No station Nowhere found"
        assert not await command(module, hash, "remove_favorite Radio South")
        assert now["favorites"] == "Radio North"
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_speaker_stops_or_fails(home, mocker):
    mocker.patch.object(radio_module, "STOP_DELAY", 0.05)
    mocker.patch.object(radio_module, "START_TIMEOUT", 0.05)
    module, hash = await start()
    now = mock_fhem.readings[NAME]
    try:
        await command(module, hash, "play Radio North speaker=Bath")
        await until(lambda: now["state"] == "playing")
        # a short break isn't the end
        home.event("sp_bath", "state", "idle")
        home.event("sp_bath", "state", "buffering")
        await asyncio.sleep(0.1)
        assert now["state"] == "playing"
        # somebody stops the speaker itself
        home.event("sp_bath", "state", "idle")
        await until(lambda: now["state"] == "off")
        assert now["error"] == ""

        home.silent = True
        await command(module, hash, "play Radio South")
        await until(lambda: now["state"] == "off" and now["error"])
        assert now["error"] == "Bath doesn't play Radio South"
        assert module.status()["problem"]["code"] == "silent"

        home.errors["sp_bath"] = "not connected"
        assert await command(module, hash, "play Radio South") == "Bath: not connected"
        assert now["state"] == "off"
        # the other one of two speakers plays
        home.silent = False
        assert not await command(
            module, hash, "play Radio South speaker=Bath,sp_living"
        )
        assert now["state"] == "playing" and now["speaker"] == "sp_living"
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_sleep_timer(home):
    module, hash = await start()
    now = mock_fhem.readings[NAME]
    try:
        await command(module, hash, "play Radio North")
        async with module._lock:
            await module.sleep_in(0.05 / 60)
        await until(lambda: home.commands[-1] == "sp_bath stop")
        assert now["state"] == "off" and now["sleep_until"] == "off"
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_page(home):
    module, hash = await start()
    try:
        query = base64.urlsafe_b64encode(b'{"name": "radio"}').decode().rstrip("=")
        answer = json.loads(await module.Get(hash, [NAME, "stations", query], {}))
        ids = [s["id"] for s in answer["stations"]]
        assert len(ids) == 3
        for station_id in ids:
            status = await page(module, hash, action="add", id=station_id)
        status = await page(module, hash, action="order", ids=ids[::-1])
        assert [s["id"] for s in status["favorites"]] == ids[::-1]
        status = await page(module, hash, action="play", id=ids[0])
        assert status["state"] == "playing" and status["station"]["id"] == ids[0]
        status = await page(
            module, hash, action="speakers", names=["sp_bath", "sp_living"]
        )
        assert [s["on"] for s in status["speakers"]] == [True, True]
        status = await page(module, hash, action="loudness", volume=33)
        assert status["volume"] == 33
        status = await page(module, hash, action="stop")
        assert status["state"] == "off"
        status = await page(module, hash, action="heard", id=ids[2])
        assert status["recent"][0]["id"] == ids[2]
        status = await page(module, hash, action="remove", id=ids[1])
        assert len(status["favorites"]) == 2
        status = await page(module, hash, action="own", name="Mine", url="ftp://x")
        assert status["problem"]["code"] == "bad_url"
        status = await page(
            module, hash, action="own", name="Mine", url="https://a.example/x"
        )
        assert status["favorites"][-1]["name"] == "Mine" and not status["problem"]
        status = await page(module, hash, action="country", country="AT")
        assert status["country"] == "AT"
        status = await page(module, hash, action="play", id="unknown")
        assert status["problem"]["code"] == "not_found"
        assert "fhempyRadio" in module.get_page(hash, {})
        assert "Hitradio Lake (AT)" in await module.Get(
            hash, [NAME, "search", "lake"], {}
        )
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_restart(home, mocker):
    mocker.patch.object(radio_module, "RESUME_DELAY", 0.02)
    module, hash = await start()
    await command(module, hash, "add_favorite Radio North")
    await command(module, hash, "play Radio North speaker=Bath sleep=30")
    await module.Undefine(hash)
    # the speaker isn't connected again yet
    home.devices["sp_bath"]["readings"]["state"] = "offline"
    catalog.get().invalidate(["sp_bath"])
    module, hash = await start_again()
    now = mock_fhem.readings[NAME]
    try:
        home.event("sp_bath", "state", "playing")
        await until(lambda: now.get("state") == "playing")
        assert now["station"] == "Radio North" and now["favorites"] == "Radio North"
        assert module.sleep_until > time.time()
        home.commands.clear()
        await command(module, hash, "stop")
        assert home.commands == ["sp_bath stop"]
    finally:
        await module.Undefine(hash)
    path = Path(module.path_of(NAME))
    assert json.loads(path.read_text())["station"]["name"] == "Radio North"
    await radio_module.radio.Delete(hash)
    assert not path.exists()
    await radio_module.radio.Delete(hash)


async def start_again():
    mock_fhem.readings.pop(NAME, None)
    hash = {"NAME": NAME, "FHEMPYTYPE": "radio"}
    module = radio_module.radio(logger)
    await module.Define(hash, [NAME, "fhempy", "radio"], {})
    await until(lambda: module.speakers)
    return module, hash


# --- tile of the dashboard --------------------------------------------------


def test_dashboard_tile():
    tile = {
        "favorites": [
            {"n": 1, "name": "Radio North", "logo": "https://logo.example/1.png"},
            {"n": 2, "name": "Radio South", "logo": ""},
        ],
        "speakers": [{"name": "sp_bath", "label": "Bath"}],
    }
    info = {
        "NAME": NAME,
        "TYPE": "fhempy",
        "FHEMPYTYPE": "radio",
        "sets": "play stop next prev toggle volume:slider,0,1,100 on off",
        "attrs": {},
        "readings": {
            "state": "playing",
            "station": "Radio South",
            "favorite": "2",
            "speaker": "sp_bath",
            "tile": json.dumps(tile),
        },
    }
    assert media.is_media(info)
    assert media.preset_url(info, 1) == "https://logo.example/1.png"
    assert media.preset_url(info, 2) is None
    assert media.speakers(info) == [{"name": "sp_bath", "label": "Bath", "on": True}]
    assert [p["name"] for p in media.presets(info)] == ["Radio North", "Radio South"]
    assert media.command(info, "preset", 1) == ["favorite 1"]
    assert media.command(info, "preset", 9) == []
    assert media.command(info, "speaker", "sp_bath") == ["speaker sp_bath"]
    assert media.command(info, "speaker", "x; shutdown") == []
    info["readings"]["tile"] = "broken"
    assert media.speakers(info) == []
