import asyncio
import json
import logging

import pytest

from fhempy.lib.core import go2rtc, live

logger = logging.getLogger(__name__)
SOURCE = "rtsp://admin:secret@192.168.1.9/stream"


class FakeGo2rtc:
    instances = []

    def __init__(self, logger, name, api_port, webrtc_port):
        self.added = []
        self.running = False
        self.used = True
        self.error = None
        FakeGo2rtc.instances.append(self)

    async def start_empty(self, ffmpeg, secrets):
        self.running = True

    async def stop(self):
        self.running = False

    def is_running(self):
        return self.running

    async def is_ready(self):
        return True

    async def is_used(self):
        return self.used

    async def add(self, name, sources):
        self.added.append((name, sources))

    async def webrtc(self, name, offer):
        if self.error:
            raise go2rtc.Go2rtcError(self.error)
        return f"answer to {offer}"

    async def snapshot(self, name):
        if self.error:
            raise go2rtc.Go2rtcError(self.error)
        return "image/jpeg", b"picture"

    async def can_talk(self, name):
        return True


@pytest.fixture
def server(monkeypatch):
    FakeGo2rtc.instances = []
    monkeypatch.setattr(go2rtc, "Go2rtc", FakeGo2rtc)
    monkeypatch.setattr(live, "IDLE_TIME", 0.02)
    return live.Live()


@pytest.mark.asyncio
async def test_go2rtc_runs_while_somebody_watches(server):
    answer = await server.answer(logger, "gate", SOURCE, "offer", "/bin/ffmpeg")
    assert answer == ("answer to offer", True)
    await server.answer(logger, "gate", SOURCE, "offer", "/bin/ffmpeg")
    first = FakeGo2rtc.instances[0]
    name, sources = first.added[0]
    assert sources[0] == SOURCE
    # with more parameters go2rtc 1.11 refuses it, there is no sound then
    assert sources[1] == f"ffmpeg:{name}#audio=opus"
    assert len(first.added) == 1
    # some cameras get a new address each time
    await server.answer(logger, "gate", SOURCE + "2", "offer")
    assert first.added[1] == (name, [SOURCE + "2"])

    await asyncio.sleep(0.1)
    assert first.running
    first.used = False
    async with asyncio.timeout(5):
        while first.running:
            await asyncio.sleep(0.01)
    await server.answer(logger, "gate", SOURCE, "offer")
    assert len(FakeGo2rtc.instances) == 2
    server._watching.cancel()


@pytest.mark.asyncio
async def test_errors_for_the_user(server):
    await server.answer(logger, "gate", SOURCE, "offer")
    camera = FakeGo2rtc.instances[0]
    camera.error = f"streams: dial {SOURCE}: refused"
    with pytest.raises(live.LiveError, match="dial the stream: refused"):
        await server.answer(logger, "gate", SOURCE, "offer")
    camera.error = "streams: codecs not matched: video:H265 => video:H264"
    with pytest.raises(live.LiveError, match="can't play the video format"):
        await server.answer(logger, "gate", SOURCE, "offer")
    with pytest.raises(live.LiveError):
        await server.picture(logger, "gate", SOURCE, "/bin/ffmpeg")
    camera.error = None
    data = await server.picture(logger, "gate", SOURCE, "/bin/ffmpeg")
    assert data == b"picture"
    await server.stop()
    assert not camera.running
    server._watching.cancel()


@pytest.mark.asyncio
async def test_requests_to_go2rtc(monkeypatch):
    server = go2rtc.Go2rtc(logger)
    answers = {}

    async def request(method, path, seconds=15, **kwargs):
        return 200, "", json.dumps(answers).encode()

    monkeypatch.setattr(server, "request", request)
    assert not await server.is_used()
    answers["gate"] = {"producers": [{"medias": ["audio, recvonly, PCMA/8000"]}]}
    assert not await server.can_talk("gate")
    answers["gate"]["producers"][0]["medias"].append("audio, sendonly, PCMA/8000")
    answers["gate"]["consumers"] = [{"id": 1}]
    assert await server.can_talk("gate")
    assert not await server.can_talk("other")
    assert await server.is_used()

    async def refused(method, path, seconds=15, **kwargs):
        return 400, "", b"config file disabled\n"

    # it was added nevertheless
    monkeypatch.setattr(server, "request", refused)
    await server.add("gate", [SOURCE])
    with pytest.raises(go2rtc.Go2rtcError):
        await server.webrtc("gate", "offer")


def test_config_without_passwords_on_the_disk():
    text = go2rtc.config_text({}, (1, 2, 3), "/bin/ffmpeg")
    config = json.loads(text)
    # go2rtc takes it as text instead of a path
    assert text.startswith("{")
    assert config["rtsp"]["listen"] == "127.0.0.1:3"
    assert config["ffmpeg"]["bin"] == "/bin/ffmpeg"


@pytest.mark.asyncio
async def test_recording_from_a_position(server):
    url = "http://127.0.0.1:1/secret/video.mp4"
    for _ in range(2):
        answer = await server.play(logger, "play", url, 14.6, "offer", "/bin/ffmpeg")
        assert answer == "answer to offer"
    added = FakeGo2rtc.instances[0].added
    # always a new one, the old one may still play something else
    assert len(added) == 2
    video, audio = added[0][1]
    assert video == f"ffmpeg:{url}#input=recording#timeout=14#video=copy"
    assert audio == f"ffmpeg:{url}#input=recording#timeout=14#audio=opus"
    # go2rtc refuses spaces
    assert " " not in video + audio
    config = json.loads(go2rtc.config_text({}, (1, 2, 3), "/bin/ffmpeg"))
    assert "-ss {timeout}us" in config["ffmpeg"]["recording"]
    server._watching.cancel()
