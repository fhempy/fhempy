import asyncio
import base64
import json
import logging
import xml.etree.ElementTree as ET

import aiohttp
import pytest
import pytest_asyncio
from aiohttp import web
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

logger = logging.getLogger(__name__)

DEVICE_ID = "A0B1C2D3E4F5"
ACCOUNT = "1234567"
NAME = "test_soundtouch"

PRESETS = f"""<presets>
<preset id="1" createdOn="1600000000" updatedOn="1600000000">
<ContentItem source="TUNEIN" type="stationurl" location="/v1/playback/station/s24896"
 sourceAccount="" isPresetable="true"><itemName>Station One</itemName>
<containerArt>http://example.com/logo.png</containerArt></ContentItem></preset>
<preset id="2" createdOn="1600000000" updatedOn="1600000000">
<ContentItem source="SPOTIFY" type="uri" location="spotify:playlist:1"
 sourceAccount="someuser" isPresetable="true"><itemName>Playlist</itemName></ContentItem>
</preset></presets>"""

RECENTS = """<recents><recent deviceID="A0B1C2D3E4F5" utcTime="1700000000" id="9">
<contentItem source="TUNEIN" type="stationurl" location="/v1/playback/station/s1"
 sourceAccount="" isPresetable="true"><itemName>Recent</itemName></contentItem>
</recent></recents>"""

SOURCES = """<sources deviceID="A0B1C2D3E4F5">
<sourceItem source="AUX" sourceAccount="AUX" status="READY" isLocal="true">AUX IN</sourceItem>
<sourceItem source="BLUETOOTH" status="UNAVAILABLE" isLocal="true">BLUETOOTH</sourceItem>
<sourceItem source="TUNEIN" status="READY" isLocal="false" />
</sources>"""

NOW_PLAYING = """<nowPlaying deviceID="A0B1C2D3E4F5" source="TUNEIN">
<ContentItem source="TUNEIN" type="stationurl" location="/v1/playback/station/s24896"
 sourceAccount="" isPresetable="true"><itemName>Station One</itemName></ContentItem>
<track>Song</track><artist>Band</artist><album /><stationName>Station One</stationName>
<art artImageStatus="IMAGE_PRESENT">http://example.com/cover.png</art>
<playStatus>PLAY_STATE</playStatus></nowPlaying>"""


class FakeSpeaker:
    """HTTP API (8090), websocket (8080) and console (17000) of a speaker"""

    def __init__(self):
        self.marge = "https://streaming.bose.com"
        self.account = ACCOUNT
        self.posts = []
        self.console_commands = []
        self.urls = {
            "margeServerUrl": "https://streaming.bose.com",
            "statsServerUrl": "https://events.api.bosecm.com",
            "swUpdateUrl": "https://worldwide.bose.com/updates/soundtouch",
            "bmxRegistryUrl": "https://content.api.bose.io/bmx/registry/v1/services",
        }
        self.rebooted = asyncio.Event()
        self.ws = None
        self.supported = ["/info"]
        self.capabilities = "<capabilities />"
        self.pages = {}

    def info(self):
        return f"""<info deviceID="{DEVICE_ID}"><name>Kitchen</name>
<type>SoundTouch 10</type><margeAccountUUID>{self.account}</margeAccountUUID>
<components><component><componentCategory>SCM</componentCategory>
<softwareVersion>27.0.6.46330 epdbuild</softwareVersion><serialNumber>S1</serialNumber>
</component></components><margeURL>{self.marge}</margeURL>
<networkInfo type="SCM"><macAddress>{DEVICE_ID}</macAddress>
<ipAddress>127.0.0.1</ipAddress></networkInfo></info>"""

    async def handle(self, request):
        path = request.path
        if request.method == "POST":
            self.posts.append((path, await request.text()))
            return web.Response(text="<status>ok</status>")
        pages = {
            "/info": self.info(),
            "/presets": PRESETS,
            "/recents": RECENTS,
            "/sources": SOURCES,
            "/now_playing": NOW_PLAYING,
            "/volume": "<volume><targetvolume>20</targetvolume><actualvolume>20</actualvolume><muteenabled>false</muteenabled></volume>",
            "/getZone": "<zone />",
            "/bassCapabilities": "<bassCapabilities><bassAvailable>false</bassAvailable></bassCapabilities>",
            "/supportedURLs": "<supportedURLs>"
            + "".join(f'<URL location="{u}"/>' for u in self.supported)
            + "</supportedURLs>",
            "/capabilities": self.capabilities,
            "/clockDisplay": '<clockDisplay><clockConfig userEnable="false"/></clockDisplay>',
            "/listMediaServers": '<ListMediaServersResponse><media_server id="uuid-1" '
            'mac="" ip="127.0.0.1" manufacturer="x" model_name="minidlna" '
            'friendly_name="Music Box" model_description="" location="" />'
            "</ListMediaServersResponse>",
        }
        pages.update(self.pages)
        if path not in pages:
            raise web.HTTPNotFound()
        return web.Response(text=pages[path], content_type="text/xml")

    async def websocket(self, request):
        ws = web.WebSocketResponse(protocols=("gabbo",))
        await ws.prepare(request)
        self.ws = ws
        async for _ in ws:
            pass
        return ws

    async def console(self, reader, writer):
        writer.write(b"-> ")
        await writer.drain()
        while True:
            line = await reader.readline()
            if not line:
                break
            cmd = line.decode().strip()
            self.console_commands.append(cmd)
            parts = cmd.split(" ")
            if parts[:2] == ["sys", "configuration"]:
                self.urls[parts[2]] = parts[3]
                writer.write(b"OK\r\n-> ")
            elif parts[:3] == ["envswitch", "boseurls", "set"]:
                writer.write(
                    f"Setting Bose Server URLs to {parts[3]} and {parts[4]}\r\nOK\r\n".encode()
                )
            elif parts[:3] == ["envswitch", "accountid", "set"]:
                self.account = parts[3]
                writer.write(b"OK\r\n")
            elif cmd == "getpdo CurrentSystemConfiguration":
                body = "".join(f'{k} {{\r\n  text: "{v}"\r\n}}\r\n' for k, v in self.urls.items())
                writer.write(body.encode())
            elif cmd == "sys reboot":
                self.marge = self.urls["margeServerUrl"]
                self.rebooted.set()
                if self.ws is not None:
                    await self.ws.close()
            else:
                writer.write(b"Command not found\r\n")
            await writer.drain()
        writer.close()


@pytest_asyncio.fixture
async def speaker(mocker, tmp_path):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("bose_soundtouch")
    from fhempy.lib.bose_soundtouch import api, bose_soundtouch, cloud

    fake = FakeSpeaker()
    app = web.Application()
    app.router.add_get("/", fake.websocket)
    app.router.add_route("*", "/{tail:.*}", fake.handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    console = await asyncio.start_server(fake.console, "127.0.0.1", 0)
    console_port = console.sockets[0].getsockname()[1]

    mocker.patch.object(api, "HTTP_PORT", port)
    mocker.patch.object(api, "WS_PORT", port)
    mocker.patch.object(api, "CONSOLE_PORT", console_port)
    mocker.patch.object(bose_soundtouch, "local_ip_for", lambda host: "127.0.0.1")
    real_init = cloud.LocalCloud.__init__

    def init(self, port, logger, directory=None):
        real_init(self, port, logger, str(tmp_path))

    mocker.patch.object(cloud.LocalCloud, "__init__", init)
    mocker.patch.object(cloud.LocalCloud, "_instances", {})
    mocker.patch.object(bose_soundtouch.bose_soundtouch, "speakers", {})
    mocker.patch.object(bose_soundtouch.bose_soundtouch, "set_icon", mocker.AsyncMock())
    mock_fhem.readings.pop(NAME, None)
    yield fake
    console.close()
    await runner.cleanup()


async def wait_for(check, timeout=10):
    for _ in range(int(timeout / 0.05)):
        if check():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("condition not reached")


def reading(name):
    return mock_fhem.readings.get(NAME, {}).get(name)


async def define(free_port):
    from fhempy.lib.bose_soundtouch import bose_soundtouch

    module = bose_soundtouch.bose_soundtouch(logger)
    mock_fhem.attributes.setdefault(NAME, {})["cloud_port"] = str(free_port)
    hash = {"NAME": NAME, "FHEMPYTYPE": "bose_soundtouch"}
    assert await module.Define(hash, ["x", "fhempy", "bose_soundtouch", "127.0.0.1"], {}) is None
    module._attr_cloud_port = free_port
    return module, hash


def free_tcp_port():
    import socket

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.mark.asyncio
async def test_define_reads_speaker_and_switches_to_local_cloud(speaker):
    port = free_tcp_port()
    module, hash = await define(port)
    try:
        await wait_for(lambda: speaker.rebooted.is_set())
        assert speaker.urls["margeServerUrl"] == f"http://127.0.0.1:{port}/marge"
        assert speaker.urls["bmxRegistryUrl"] == (
            f"http://127.0.0.1:{port}/bmx/registry/v1/services"
        )
        assert any(c.startswith("envswitch boseurls set") for c in speaker.console_commands)
        assert reading("channel_01") == "Station One"
        assert reading("channel_03") == "-"
        assert reading("recent_01") == "Recent"
        assert reading("recent_02") == "-"
        assert reading("volume") == 20
        assert reading("mute") == "off"
        assert reading("deviceID") == DEVICE_ID
        assert reading("deviceName") == "Kitchen"
        assert reading("softwareVersion") == "27.0.6.46330"
        assert reading("contentItemLocation") == "/v1/playback/station/s24896"
        assert reading("channel") == "1"

        # the speaker comes back with the local cloud
        await wait_for(lambda: reading("cloud") == "fhempy", timeout=20)
        await wait_for(lambda: reading("cloud_setup") == "done")
        assert reading("state") == "playing"
        assert reading("presence") == "online"
        # steps for the browser
        await wait_for(lambda: module.progress.phase == "done")
        status = json.loads(await module.Get(hash, ["x", "setup_status"], {}))
        assert (status["done"], status["visible"]) == (4, True)
        assert status["presets"] == {"saved": 2, "missing": 0}

        # the local cloud gives the speaker its presets back
        async with aiohttp.ClientSession() as session:
            base = f"http://127.0.0.1:{port}/marge/streaming"
            async with session.get(f"{base}/account/{ACCOUNT}/full") as resp:
                assert resp.status == 200
                root = ET.fromstring(await resp.text())
            presets = root.findall("devices/device/presets/preset")
            assert [p.attrib["buttonNumber"] for p in presets] == ["1", "2"]
            assert presets[0].find("location").text == "/v1/playback/station/s24896"
            spotify = presets[1].find("source")
            assert spotify.find("username").text == "someuser"
            assert spotify.find("sourceproviderid").text == "15"
            sources = {s.find("sourceproviderid").text for s in root.findall("sources/source")}
            assert {"9", "11", "25", "39"} <= sources

        # set commands go to the local API
        assert await module.Set(hash, ["x", "volume", "35"], {}) == ""
        assert ("/volume", "<volume>35</volume>") in speaker.posts
        assert await module.Set(hash, ["x", "volume", "+5"], {}) == ""
        assert ("/volume", "<volume>25</volume>") in speaker.posts
        assert await module.Set(hash, ["x", "channel", "2"], {}) == ""
        assert any("PRESET_2" in body for path, body in speaker.posts if path == "/key")
        assert await module.Set(hash, ["x", "recent", "1"], {}) == ""
        selected = [body for path, body in speaker.posts if path == "/select"][-1]
        assert "/v1/playback/station/s1" in selected
        # channel 7..20 are stored in attributes
        assert "channel_07 is empty" in await module.Set(hash, ["x", "channel", "7"], {})
        assert await module.Set(hash, ["x", "saveChannel", "07"], {}) == ""
        assert mock_fhem.command_attr[-1] == (
            f"{NAME} channel_07 Station One|stationurl|/v1/playback/station/s24896|TUNEIN|"
        )
        assert await module.Set(hash, ["x", "channel", "7"], {}) == ""
        selected = [body for path, body in speaker.posts if path == "/select"][-1]
        assert 's24896' in selected and 'source="TUNEIN"' in selected
        # the DLNA server on the fhempy computer was added automatically
        added = [body for path, body in speaker.posts if path == "/setMusicServiceAccount"]
        assert added and "<user>uuid-1/0</user>" in added[0] and "Music_Box" in added[0]
        # timers like SetExtensions
        assert await module.Set(hash, ["x", "off-for-timer", "60"], {}) == ""
        assert module._timer_task is not None
        assert await module.Set(hash, ["x", "play"], {}) == ""
        assert module._timer_task is None
        assert await module.Set(hash, ["x", "save_preset", "4"], {}) == ""
        stored = [body for path, body in speaker.posts if path == "/storePreset"]
        assert stored and 'id="4"' in stored[0] and "s24896" in stored[0]
        assert await module.Set(hash, ["x", "play_radio", "http://radio.example/stream.mp3"], {}) == ""
        selected = [body for path, body in speaker.posts if path == "/select"][-1]
        assert 'source="LOCAL_INTERNET_RADIO"' in selected
        assert 'location="/station?data=' in selected
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_websocket_updates_readings(speaker):
    module, hash = await define(free_tcp_port())
    try:
        await wait_for(lambda: speaker.ws is not None and reading("volume") == 20)
        await speaker.ws.send_str(
            f'<updates deviceID="{DEVICE_ID}"><volumeUpdated><volume>'
            "<targetvolume>42</targetvolume><actualvolume>42</actualvolume>"
            "<muteenabled>true</muteenabled></volume></volumeUpdated></updates>"
        )
        await wait_for(lambda: reading("volume") == 42)
        assert reading("mute") == "on"
        await speaker.ws.send_str(
            f'<updates deviceID="{DEVICE_ID}"><nowPlayingUpdated><nowPlaying '
            f'deviceID="{DEVICE_ID}" source="STANDBY"><ContentItem source="STANDBY" '
            'isPresetable="false" /></nowPlaying></nowPlayingUpdated></updates>'
        )
        await wait_for(lambda: reading("state") == "online")
        assert reading("source") == "STANDBY"
        assert reading("contentItemLocation") == ""
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_local_cloud_endpoints(mocker, tmp_path):
    await check_and_install_dependencies("bose_soundtouch")
    from fhempy.lib.bose_soundtouch import api, cloud

    mocker.patch.object(cloud.LocalCloud, "_instances", {})
    port = free_tcp_port()
    local = await cloud.LocalCloud.get(port, logger, str(tmp_path))
    try:
        info = api.parse_info(ET.fromstring(FakeSpeaker().info()))
        presets = api.parse_presets(ET.fromstring(PRESETS))
        recents = api.parse_recents(ET.fromstring(RECENTS))
        sources = api.parse_sources(ET.fromstring(SOURCES))
        local.store.add_device(ACCOUNT, info, presets, recents, sources)
        await local.store.save(ACCOUNT)
        assert (tmp_path / f"{ACCOUNT}.json").exists()
        data = local.store.account(ACCOUNT)
        tunein = local.store.source_for(data, "TUNEIN")

        base = f"http://127.0.0.1:{port}"
        async with aiohttp.ClientSession() as session:
            put = (
                f"<preset><sourceid>{tunein['id']}</sourceid><name>New</name>"
                "<location>/v1/playback/station/s99</location>"
                "<contentItemType>stationurl</contentItemType></preset>"
            )
            url = f"{base}/marge/streaming/account/{ACCOUNT}/device/{DEVICE_ID}/preset/6"
            async with session.put(url, data=put) as resp:
                assert resp.status == 200
            assert data["devices"][DEVICE_ID]["presets"]["6"]["name"] == "New"

            recent = (
                f"<recent><sourceid>{tunein['id']}</sourceid><name>R2</name>"
                "<location>/v1/playback/station/s5</location>"
                "<contentItemType>stationurl</contentItemType>"
                "<lastplayedat>2026-12-05T08:00:00+00:00</lastplayedat></recent>"
            )
            url = f"{base}/marge/streaming/account/{ACCOUNT}/device/{DEVICE_ID}/recent"
            async with session.post(url, data=recent) as resp:
                assert resp.status == 200
            assert data["devices"][DEVICE_ID]["recents"][0]["name"] == "R2"

            async with session.get(f"{base}/marge/streaming/account/{ACCOUNT}/device/{DEVICE_ID}/presets") as resp:
                root = ET.fromstring(await resp.text())
                assert resp.headers["ETag"]
            assert [p.attrib["buttonNumber"] for p in root] == ["1", "2", "6"]

            async with session.post(
                f"{base}/marge/streaming/support/power_on",
                data='<device-data><device id="FFFFFFFFFFFF" /></device-data>',
            ) as resp:
                assert resp.status == 400

            async with session.post(
                f"{base}/marge/streaming/support/power_on",
                data=f'<device-data><device id="{DEVICE_ID}" /><diagnostic-data>'
                "<device-landscape><ip-address>10.0.0.9</ip-address></device-landscape>"
                "</diagnostic-data></device-data>",
            ) as resp:
                assert resp.status == 200
            assert data["devices"][DEVICE_ID]["ip"] == "10.0.0.9"

            async with session.get(f"{base}/bmx/registry/v1/services") as resp:
                registry = await resp.json()
            names = {s["id"]["name"]: s["baseUrl"] for s in registry["bmx_services"]}
            assert names["LOCAL_INTERNET_RADIO"] == f"{base}/core02/svc-bmx-adapter-orion/prod/orion"
            assert names["TUNEIN"] == f"{base}/bmx/tunein"

            item = cloud.stream_item("My radio", "http://radio.example/live.mp3")
            async with session.get(
                f"{base}/core02/svc-bmx-adapter-orion/prod/orion" + item["location"]
            ) as resp:
                station = await resp.json()
            assert station["audio"]["streamUrl"] == "http://radio.example/live.mp3"
            assert station["name"] == "My radio"

            bad = base64.urlsafe_b64encode(json.dumps({"streamUrl": "file:///etc/passwd"}).encode()).decode()
            async with session.get(
                f"{base}/core02/svc-bmx-adapter-orion/prod/orion/station?data={bad}"
            ) as resp:
                assert resp.status == 400

            async with session.get(f"{base}/updates/soundtouch") as resp:
                assert "SoundTouch 10" in await resp.text()
            async with session.get(f"{base}/unknown/path") as resp:
                assert resp.status == 404
    finally:
        await local.release()

    # a new start reads the stored account
    mocker.patch.object(cloud.LocalCloud, "_instances", {})
    again = await cloud.LocalCloud.get(port, logger, str(tmp_path))
    try:
        assert again.store.account(ACCOUNT)["devices"][DEVICE_ID]["presets"]["6"]["name"] == "New"
    finally:
        await again.release()


@pytest.mark.asyncio
async def test_console_rejects_bad_urls():
    await check_and_install_dependencies("bose_soundtouch")
    from fhempy.lib.bose_soundtouch import api

    for url in ("http://x;reboot", "ftp://host", "http://host/a b", "http://h/?q=1"):
        with pytest.raises(api.SoundTouchError):
            api.validate_url(url)
    assert api.validate_url("http://192.168.1.5:18090/marge")
    values = api.parse_getpdo('-> margeServerUrl {\r\n  text: "http://a/marge"\r\n}\r\n')
    assert values == {"margeServerUrl": "http://a/marge"}


def test_empty_presets_never_replace_stored(tmp_path):
    from fhempy.lib.bose_soundtouch import api, cloud

    store = cloud.Store(str(tmp_path), logger)
    info = api.parse_info(ET.fromstring(FakeSpeaker().info()))
    presets = api.parse_presets(ET.fromstring(PRESETS))
    store.add_device(ACCOUNT, info, presets, [], [])
    store.add_device(ACCOUNT, info, {}, [], [])
    assert set(store.account(ACCOUNT)["devices"][DEVICE_ID]["presets"]) == {"1", "2"}


@pytest.mark.asyncio
async def test_speak_streams_even_with_notification_api(speaker, mocker):
    from fhempy.lib.core import tts

    speaker.supported = ["/info", "/speaker"]
    speaker.capabilities = "<capabilities><clockDisplay>true</clockDisplay></capabilities>"
    mocker.patch.object(
        tts,
        "synthesize",
        mocker.AsyncMock(return_value=tts.Speech(b"\xff" * 400, tts.MP3, "google", 0.1)),
    )
    port = free_tcp_port()
    module, hash = await define(port)
    try:
        await wait_for(lambda: reading("cloud") == "fhempy", timeout=20)
        assert reading("supportClockDisplay") == "true"
        assert await module.Set(hash, ["x", "clock", "enable"], {}) == ""
        assert (
            "/clockDisplay",
            '<clockDisplay><clockConfig userEnable="true"/></clockDisplay>',
        ) in speaker.posts
        assert await module.Set(hash, ["x", "speak", "Hallo Welt", "+10", "de"], {}) == ""
        # the notification API needs a Bose server that is gone: stream instead
        await wait_for(lambda: any(p == "/select" for p, _ in speaker.posts))
        assert not any(p == "/speaker" for p, _ in speaker.posts)
        assert ("/volume", "<volume>30</volume>") in speaker.posts
        tts.synthesize.assert_awaited_with(
            "Hallo Welt", "de", hash=hash, provider="", formats=(tts.MP3,)
        )
        item = ET.fromstring(next(b for p, b in speaker.posts if p == "/select"))
        assert item.attrib["source"] == "LOCAL_INTERNET_RADIO"
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_speak_without_notification_api_restores_state(speaker, mocker):
    from fhempy.lib.core import tts

    mocker.patch.object(
        tts,
        "synthesize",
        mocker.AsyncMock(return_value=tts.Speech(b"\xff" * 400, tts.MP3, "google", 0.1)),
    )
    module, hash = await define(free_tcp_port())
    try:
        await wait_for(lambda: reading("cloud") == "fhempy", timeout=20)
        await wait_for(lambda: speaker.ws is not None)
        speaker.posts.clear()
        assert await module.Set(hash, ["x", "speak", "Hallo"], {}) == ""
        await wait_for(lambda: any(p == "/select" for p, _ in speaker.posts))
        item = ET.fromstring(next(b for p, b in speaker.posts if p == "/select"))
        assert item.attrib["source"] == "LOCAL_INTERNET_RADIO"
        location = item.attrib["location"]
        for status in ("PLAY_STATE", "STOP_STATE"):
            await speaker.ws.send_str(
                f'<updates deviceID="{DEVICE_ID}"><nowPlayingUpdated><nowPlaying '
                f'deviceID="{DEVICE_ID}" source="LOCAL_INTERNET_RADIO"><ContentItem '
                f'source="LOCAL_INTERNET_RADIO" location="{location}" /><playStatus>'
                f"{status}</playStatus></nowPlaying></nowPlayingUpdated></updates>"
            )
        # the station that played before comes back
        await wait_for(
            lambda: sum(1 for p, _ in speaker.posts if p == "/select") == 2, timeout=5
        )
        restored = [b for p, b in speaker.posts if p == "/select"][-1]
        assert "s24896" in restored
        assert ("/volume", "<volume>20</volume>") in speaker.posts
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_play_everywhere_and_zone_readings(speaker):
    from types import SimpleNamespace

    from fhempy.lib.bose_soundtouch import bose_soundtouch

    module, hash = await define(free_tcp_port())
    try:
        await wait_for(lambda: module.client is not None and speaker.ws is not None)
        bose_soundtouch.bose_soundtouch.speakers["other"] = SimpleNamespace(
            device_id="112233445566", host="10.0.0.2", client=object()
        )
        assert await module.Set(hash, ["x", "playEverywhere"], {}) == ""
        zone = [b for p, b in speaker.posts if p == "/setZone"][-1]
        assert '<member ipaddress="10.0.0.2">112233445566</member>' in zone
        assert f'master="{DEVICE_ID}"' in zone
        assert await module.Set(hash, ["x", "createZone", "112233445566"], {}) == ""
        assert "no other SoundTouch" in await module.Set(
            hash, ["x", "addToZone", "FFFFFFFFFFFF"], {}
        )
        await module.update_zone(
            {
                "master": DEVICE_ID,
                "members": [
                    {"device_id": DEVICE_ID, "ip": "127.0.0.1"},
                    {"device_id": "112233445566", "ip": "10.0.0.2"},
                ],
            }
        )
        assert reading("zoneMaster") == DEVICE_ID
        assert reading("zoneMember_1") == "112233445566"
        await module.update_zone({"master": "", "members": []})
        assert reading("zoneMaster") == ""
        assert reading("zoneMember_1") == ""
    finally:
        await module.Undefine(hash)


def test_bosest_compatible_helpers():
    from datetime import datetime

    from fhempy.lib.bose_soundtouch import bose_soundtouch as bs

    assert bs.volume_value("+5", 20) == 25
    assert bs.volume_value("-30", 20) == 0
    assert bs.volume_value("70", 20) == 70
    with pytest.raises(ValueError):
        bs.volume_value("loud", 20)
    assert bs.channel_numbers("1-3,7") == {1, 2, 3, 7}
    assert bs.channel_numbers("123456") == {1, 2, 3, 4, 5, 6}
    assert bs.parse_channel("Radio|stationurl|/v1/x|TUNEIN|") == {
        "name": "Radio",
        "type": "stationurl",
        "location": "/v1/x",
        "source": "TUNEIN",
        "account": "",
    }
    assert bs.parse_channel("") is None
    assert bs.split_speak_args(["Hallo Welt", "30", "de"]) == ("Hallo Welt", "30", "de")
    assert bs.split_speak_args(["Hallo"]) == ("Hallo", None, None)
    assert bs.split_speak_args(["Hallo", "Welt", "wie", "geht's"]) == (
        "Hallo Welt wie geht's",
        None,
        None,
    )
    now = datetime(2026, 12, 5, 12, 0, 0)
    assert bs.seconds_until("13:00", now=now) == 3600
    assert bs.seconds_until("11:00", now=now) is None
    assert bs.seconds_until("11:00", overnight=True, now=now) == 23 * 3600


@pytest.mark.asyncio
async def test_other_cloud_is_not_replaced_silently(speaker):
    from fhempy.lib.bose_soundtouch import discovery, other_cloud

    async def landing(request):
        return web.Response(text="<html><title>AfterTouch</title></html>", content_type="text/html")

    reverted = []
    login = []

    async def summary(request):
        if login:
            return web.json_response({"message": "login"}, status=401)
        return web.json_response(
            {"resolv_migrated": not reverted, "ssh_success": True, "is_migrated": True}
        )

    async def revert(request):
        reverted.append(request.match_info["device"])
        return web.json_response({"ok": True, "message": "Revert started"})

    app = web.Application()
    app.router.add_get("/", landing)
    app.router.add_get("/api/setup/summary/{device}", summary)
    app.router.add_post("/api/setup/revert/{device}", revert)
    runner = web.AppRunner(app)
    await runner.setup()
    # another computer than the speaker (127.0.0.1)
    site = web.TCPSite(runner, "127.0.0.2", 0)
    await site.start()
    at_port = runner.addresses[0][1]
    speaker.marge = f"http://127.0.0.2:{at_port}/marge"
    module, hash = await define(free_tcp_port())
    try:
        await wait_for(lambda: (reading("cloud_setup") or "").startswith("waiting"))
        assert "AfterTouch" in reading("other_cloud")
        assert not speaker.rebooted.is_set()
        box = other_cloud.detail_html(module.other_cloud, NAME, german=True)
        assert "docker stop soundtouch-service" in box
        # installed on the speaker itself: remove it there first
        local = dict(module.other_cloud, on_speaker=True)
        assert "on-device-install/uninstall.sh" in other_cloud.detail_html(local, NAME)
        assert f"set {NAME} local_cloud_setup" in box
        assert "fhempy-bose-takeover" in box
        # the device page shows the box without asking FHEM (it doesn't answer then)
        page = await module.FW_detailFn(hash, ["WEB", NAME, "", None], {})
        assert "fhempy-bose-takeover" in page
        async with aiohttp.ClientSession() as session:
            info = {"marge_url": speaker.marge, "ip": "127.0.0.1"}
            assert "AfterTouch" in await discovery.hint_for(session, info)
            info["marge_url"] = "https://streaming.bose.com"
            assert await discovery.hint_for(session, info) == discovery.HINT
        # AfterTouch with login (or an older version): switched over anyway,
        # cloud_setup says what is left to do before removing AfterTouch
        login.append(True)
        assert await module.Set(hash, ["x", "local_cloud_setup"], {}) == ""
        await wait_for(lambda: speaker.rebooted.is_set())
        assert not reverted
        assert "login" in module._cloud_note
        await wait_for(lambda: (reading("cloud_setup") or "").startswith("done, but"))
        assert module.client is not None
        speaker.rebooted.clear()
        # without login AfterTouch undoes its changes on the speaker
        # (e.g. DNS redirect) before the switch over
        login.clear()
        speaker.marge = f"http://127.0.0.2:{at_port}/marge"
        assert await module.Set(hash, ["x", "local_cloud_setup"], {}) == ""
        await wait_for(lambda: speaker.rebooted.is_set())
        assert module._cloud_note is None
        assert reverted == [module.device_id]
    finally:
        await module.Undefine(hash)
        await runner.cleanup()


async def fake_root_shell(files):
    """telnet root shell of a speaker with the USB stick remote_services"""

    async def handle(reader, writer):
        writer.write(bytes([255, 253, 1]) + b"login: ")  # IAC DO ECHO
        await reader.readline()
        writer.write(b"\r\n# ")
        while line := (await reader.readline()).decode().strip():
            writer.write(line.encode() + b"\r\n")  # echo
            command = line.split(";")[0].split()
            out = ""
            if command[0] == "cat" and command[1] in files:
                out = files[command[1]] + "\r\n"
            elif command[0] == "mv":
                files[command[3]] = files.pop(command[2])
            elif command[0] == "ls" and command[1] in files:
                out = command[1] + "\r\n"
            writer.write(f"{out}__FHEMPY_DONE__\r\n# ".encode())
            await writer.drain()
        writer.close()

    return await asyncio.start_server(handle, "127.0.0.1", 0)


@pytest.mark.asyncio
async def test_override_file_of_other_cloud_is_moved(mocker):
    from fhempy.lib.bose_soundtouch import other_cloud, shell

    override = "/mnt/nv/OverrideSdkPrivateCfg.xml"
    files = {
        override: "<SoundTouchSdkPrivateCfg><margeServerUrl>"
        "http://soundcork:8000/marge</margeServerUrl></SoundTouchSdkPrivateCfg>"
    }
    server = await fake_root_shell(files)
    mocker.patch.object(shell, "SHELL_PORT", server.sockets[0].getsockname()[1])
    try:
        # the own cloud's file stays
        assert not await shell.move_override("127.0.0.1", "soundcork:8000")
        found = {"name": "soundcork", "url": "http://soundcork:8000", "reachable": True}
        async with aiohttp.ClientSession() as session:
            assert await other_cloud.undo(session, found, "AABBCCDDEEFF", "127.0.0.1") is None
        assert override not in files
        assert "soundcork" in files[override + ".fhempy-backup"]
        # nothing left to move
        assert not await shell.move_override("127.0.0.1")
    finally:
        server.close()
    # without the USB stick there is no shell
    with pytest.raises(shell.ShellError):
        await shell.move_override("127.0.0.1")
    box = other_cloud.detail_html(found, NAME, german=True)
    assert "OverrideSdkPrivateCfg.xml" in box


@pytest.mark.asyncio
async def test_unreachable_speaker_is_not_searched_again_and_again(mocker):
    from fhempy.lib.bose_soundtouch import bose_soundtouch as bs
    from fhempy.lib.bose_soundtouch import api, discovery

    module = bs.bose_soundtouch(mocker.MagicMock())
    module.hash = {"NAME": NAME}
    module.session = None
    module.host = "192.0.2.10"
    module.device_id = "AABBCCDDEEFF"
    mocker.patch.object(
        api.SoundTouchClient, "info", side_effect=api.SoundTouchError("timeout")
    )
    search = mocker.patch.object(discovery, "find_speakers", return_value={})
    with pytest.raises(api.SoundTouchError):
        await module.resolve_host()
    with pytest.raises(api.SoundTouchError):
        await module.resolve_host()
    assert search.call_count == 1
    # while the speaker restarts after the switch over: no search at all
    module._last_search = None
    module._restart_until = asyncio.get_running_loop().time() + 60
    with pytest.raises(api.SoundTouchError):
        await module.resolve_host()
    assert search.call_count == 1


def posted(speaker, path):
    return [body for p, body in speaker.posts if p == path]


@pytest.mark.asyncio
async def test_soundbar_commands_of_bosest(speaker):
    speaker.pages = {
        "/audioproducttonecontrols": '<audioproducttonecontrols><bass value="50" '
        'minValue="-100" maxValue="100" step="25"/><treble value="-25" '
        'minValue="-100" maxValue="100" step="25"/></audioproducttonecontrols>',
        "/audiodspcontrols": '<audiodspcontrols audiomode="AUDIO_MODE_NORMAL"/>',
        "/balance": "<balance><balanceAvailable>true</balanceAvailable>"
        "<actualBalance>3</actualBalance></balance>",
        "/playNotification": "<status>ok</status>",
    }
    module, hash = await define(free_tcp_port())
    try:
        await wait_for(lambda: reading("balance") == 3)
        # the commands are offered a moment after the first readings
        await wait_for(lambda: "bass" in module._conf_set)
        assert (reading("bass"), reading("treble")) == (2, -1)
        assert reading("dialog") == "off"

        async def run(*args):
            return await module.Set(hash, ["x", *args], {})

        assert await run("bass", "-4") == ""
        assert 'bass value="-100"/><treble value="-25"' in posted(
            speaker, "/audioproducttonecontrols"
        )[-1]
        assert await run("treble", "2") == ""
        assert 'bass value="50"/><treble value="50"' in posted(
            speaker, "/audioproducttonecontrols"
        )[-1]
        assert "expected -4 to 4" in await run("bass", "9")
        assert await run("dialog", "on") == ""
        assert "AUDIO_MODE_DIALOG" in posted(speaker, "/audiodspcontrols")[-1]
        assert await run("balance", "-7") == ""
        assert "<targetBalance>-7<" in posted(speaker, "/balance")[-1]
        assert "expected -7 to 7" in await run("balance", "x")
        assert await run("source", "hdmi1") == ""
        assert 'sourceAccount="HDMI_1"' in posted(speaker, "/select")[-1]
        assert reading("origin") == "HDMI1"
        assert await run("playNotification") == ""
        assert await run("reboot") == ""
        await wait_for(lambda: "sys reboot" in speaker.console_commands)
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_saved_state_and_origin(speaker, mocker):
    module, hash = await define(free_tcp_port())
    try:
        await wait_for(lambda: reading("cloud_setup") == "done", timeout=20)

        async def run(*args):
            return await module.Set(hash, ["x", *args], {})

        assert "saveState" in await run("restoreState")
        assert await run("saveState") == ""
        speaker.posts.clear()
        assert await run("restoreState", "0.1") == ""
        await wait_for(lambda: posted(speaker, "/select"))
        assert "s24896" in posted(speaker, "/select")[-1]
        assert "<volume>20</volume>" in posted(speaker, "/volume")
        assert await run("restoreVolAndOff") == ""
        await wait_for(lambda: any("POWER" in b for b in posted(speaker, "/key")))

        assert "originHandler" in await run("origin", "jazz")
        assert reading("origin") == "jazz"
        module._attr_originHandler = "myRadio('$DEVICE','$ORIGIN')"
        send = mocker.patch(
            "fhempy.lib.bose_soundtouch.bose_soundtouch.fhem.sendCommandHash",
            mocker.AsyncMock(return_value=""),
            create=True,
        )
        assert await run("origin", "jazz") == ""
        await wait_for(lambda: send.await_count == 1)
        assert "originHandler" in send.await_args.args[1]
        # it becomes Perl code
        assert "must not contain" in await run("origin", "');system('x")
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_mute_keeps_the_words_of_the_device(speaker):
    mock_fhem.readings[NAME] = {"mute": "false"}
    module, hash = await define(free_tcp_port())
    try:
        await wait_for(lambda: reading("volume") == 20)
        assert reading("mute") == "false"
        assert await module._mute_word(True) == "true"
        # names of the stored channels like BOSEST
        module._attr_channel_08 = "Jazz|stationurl|/v1/x|TUNEIN|"
        await module.update_saved_channels()
        assert reading("channel_08") == "Jazz"
        module._attr_channel_08 = ""
        await module.update_saved_channels()
        assert reading("channel_08") == "-"
        assert reading("channel_09") is None
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_speaker_does_not_repeat_the_last_speech(mocker):
    from fhempy.lib.bose_soundtouch import bose_soundtouch as bs

    module = bs.bose_soundtouch(mocker.MagicMock())
    module.client = mocker.AsyncMock()
    radio, clip = {"location": "/v1/radio"}, {"location": "/station?data=clip"}
    on, off = {"source": "TUNEIN"}, {"source": "STANDBY"}
    await module._skip_stale_clip(on, radio)
    module._clip = clip["location"]
    await module._skip_stale_clip(on, clip)
    await module._skip_stale_clip(off, {})
    assert module.client.select.await_count == 0
    # switched on again: the speaker would play the speech once more
    await module._skip_stale_clip(on, clip)
    module.client.select.assert_awaited_once_with(radio)
    await module._skip_stale_clip(on, radio)
    assert module.client.select.await_count == 1


def test_play_info_like_bosest():
    from fhempy.lib.bose_soundtouch import bose_soundtouch as bs

    playing = {
        "track": "Radio One",
        "artist": "Band - Song (2020)",
        "station": "Radio One",
        "item": {"source": "TUNEIN"},
    }
    info = bs.play_info("playing", playing)
    assert info == "playing on <i>Radio One</i>: <i>Song (2020)</i><br>by <i>Band</i>"
    assert bs.play_info_short(info) == (
        "<i>Radio&nbsp;One</i>:&nbsp;<i>Song&nbsp;</i>&nbsp;by&nbsp;<i>Band</i>"
    )
    assert bs.play_info("online", playing) == "online"
    playing["item"] = {"source": "PRODUCT", "account": "TV"}
    assert bs.play_info("playing", playing) == "playing TV"


@pytest.mark.asyncio
async def test_speakers_of_one_account_save_at_the_same_time(tmp_path):
    from fhempy.lib.bose_soundtouch import cloud

    store = cloud.Store(str(tmp_path), logger)
    store.load()
    store.account(ACCOUNT, create=True)
    await asyncio.gather(*(store.save(ACCOUNT) for _ in range(30)))
    saved = json.loads((tmp_path / f"{ACCOUNT}.json").read_text(encoding="utf-8"))
    assert saved["sources"]


@pytest.mark.asyncio
async def test_bosest_speakers_without_mdns_are_found(mocker):
    from fhempy.lib.bose_soundtouch import api, discovery

    mocker.patch.object(discovery, "_browse", side_effect=OSError("no multicast"))
    mocker.patch.object(
        discovery.fhem,
        "sendCommandHash",
        mocker.AsyncMock(return_value="192.0.2.5"),
        create=True,
    )
    mocker.patch.object(
        api.SoundTouchClient,
        "info",
        mocker.AsyncMock(
            return_value={"device_id": DEVICE_ID, "name": "Kitchen", "type": "ST 10"}
        ),
    )
    ctx = mocker.MagicMock()
    ctx.hash = {"NAME": "ad"}
    await discovery.search(ctx)
    assert ctx.found.call_args.kwargs["ip"] == "192.0.2.5"
    assert ctx.found.call_args.kwargs["device_id"] == DEVICE_ID


def test_progress_explains_what_went_wrong(mocker):
    from fhempy.lib.bose_soundtouch import progress as progress_module

    clock = mocker.patch.object(progress_module.time, "monotonic", return_value=1000.0)
    steps = progress_module.Progress()
    # not switched over in this run: nothing on the device page
    assert steps.status()["phase"] == "connect" and not steps.status()["visible"]
    clock.return_value += progress_module.CONNECT_TIME + 1
    assert steps.status()["error"] == "offline" and not steps.status()["visible"]

    steps.start()
    steps.set("restart")
    assert (steps.status()["phase"], steps.status()["done"]) == ("restart", 2)
    clock.return_value += progress_module.RESTART_TIME + 1
    status = steps.status()
    assert (status["phase"], status["error"], status["done"]) == ("failed", "not_back", 2)
    # plugged in again: it goes on by itself
    steps.set("check")
    assert steps.status()["phase"] == "check"
    steps.fail("not_kept")
    assert (steps.status()["done"], steps.status()["error"]) == (3, "not_kept")
    steps.set("done")
    assert steps.status()["visible"]
    clock.return_value += progress_module.SHOW_RESULT + 1
    assert not steps.status()["visible"]


@pytest.mark.asyncio
async def test_back_to_bosest(speaker, mocker):
    from fhempy.lib import fhem

    module, hash = await define(free_tcp_port())
    commands = []

    async def answer(hash, command, *args, **kwargs):
        commands.append(command)
        if "LoadModule" in command:
            return "BOSEST"
        if "left =>" in command:
            return '{"bosest":"yes","left":["bath"]}'
        return "exists" if "my @m" in command else ""

    try:
        mocker.patch.object(fhem, "sendCommandHash", answer)
        await wait_for(lambda: module.progress.phase == "done", timeout=20)
        await wait_for(lambda: module.progress.from_bosest)
        assert module.progress.status()["left"] == ["bath"]
        speaker.rebooted.clear()
        assert await module.Set(hash, ["x", "back_to_bosest"], {}) == ""
        await wait_for(lambda: any(f"BOSEST {DEVICE_ID}" in c for c in commands))
        # the speaker got the Bose addresses back
        assert speaker.rebooted.is_set()
        assert "bose.com" in speaker.urls["margeServerUrl"]
    finally:
        await module.Undefine(hash)
