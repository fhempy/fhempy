import asyncio
import io
import logging
import wave

import aiohttp
import pytest
import pytest_asyncio
from aiohttp import web
from tests.utils import mock_fhem

from fhempy.lib.core import tts
from fhempy.lib.pkg_installer import check_and_install_dependencies

NAME = "testpiper"


def wav_bytes(seconds=0.5, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x01\x00" * int(rate * seconds))
    return buf.getvalue()


@pytest_asyncio.fixture
async def voice_server():
    """serves voice files like huggingface"""
    requests = []

    async def handler(request):
        requests.append(request.match_info["name"])
        if "missing" in request.match_info["name"]:
            return web.Response(status=404)
        return web.Response(body=b"model-" + request.match_info["name"].encode())

    app = web.Application()
    app.router.add_get("/{name}", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    yield port, requests
    await runner.cleanup()


@pytest.fixture
def fake_piper(mocker, voice_server, tmp_path):
    """piper engine with local voice downloads and fake synthesis"""
    from fhempy.lib.piper import engine, voices

    port, requests = voice_server
    mocker.patch.object(
        voices, "url", lambda name, suffix=".onnx": f"http://127.0.0.1:{port}/{name}{suffix}"
    )
    mocker.patch.object(engine, "base_dir", lambda: tmp_path / "piper")
    loaded = []
    spoken = []

    def load(model):
        loaded.append(model)
        return {"model": model}

    def synth(voice, text, length_scale, path):
        spoken.append((voice["model"], text, length_scale))
        with open(path, "wb") as file:
            file.write(wav_bytes())

    mocker.patch.object(engine, "load_voice", load)
    mocker.patch.object(engine, "synthesize_wav", synth)
    mocker.patch.object(engine, "piper_version", lambda: "1.9.1")
    mocker.patch.object(engine, "mp3_available", lambda: False)
    return {"loaded": loaded, "spoken": spoken, "requests": requests}


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.setattr(tts, "_providers", [])
    monkeypatch.setattr(tts, "_failed", set())
    yield
    mock_fhem.attributes.pop("global", None)
    mock_fhem.attributes.pop(NAME, None)
    mock_fhem.readings.pop(NAME, None)


async def define_device(mocker, attrs=None, lang="DE"):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("piper")
    from fhempy.lib.piper.piper import piper

    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = dict(attrs or {})
    mock_fhem.attributes["global"] = {"language": lang}
    device = piper(logging.getLogger(__name__))
    await device.Define(
        {"NAME": NAME, "FHEMPYTYPE": "piper"}, [NAME, "fhempy", "piper"], {}
    )
    return device


async def wait_ready(device):
    for _ in range(200):
        if device.ready or device._state == "error":
            return
        await asyncio.sleep(0.02)


def test_voices():
    from fhempy.lib.piper import voices

    assert voices.valid("de_DE-thorsten-medium")
    assert not voices.valid("../../etc/passwd")
    assert not voices.valid("de_DE-thorsten-huge")
    assert voices.language("en_GB-alba-medium") == "en"
    assert voices.default_voice("de") == "de_DE-thorsten-medium"
    assert voices.default_voice("de", memory=1024**3) == "de_DE-thorsten-low"
    assert voices.default_voice("xx") is None
    assert voices.choose("", "en") == "en_US-lessac-medium"
    assert voices.choose("de_DE-kerstin-low, en_GB-alba-medium", "en") == "en_GB-alba-medium"
    assert voices.choose("de_DE-kerstin-low", "de") == "de_DE-kerstin-low"
    # no voice of the text language: the configured one
    assert voices.choose("de_DE-kerstin-low", "xx") == "de_DE-kerstin-low"
    assert voices.url("de_DE-thorsten-medium") == (
        "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/"
        "de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx"
    )
    with pytest.raises(ValueError):
        voices.url("bad")


@pytest.mark.asyncio
async def test_define_loads_voice_and_registers(mocker, fake_piper):
    device = await define_device(mocker)
    await wait_ready(device)
    r = mock_fhem.readings[NAME]
    assert device.ready, r.get("state")
    assert r["state"] == "bereit"
    assert r["voices_installed"] == "de_DE-thorsten-medium"
    assert r["piper_version"] == "1.9.1"
    assert r[tts.API_READING].endswith("/api/" + device.token)
    assert fake_piper["requests"] == [
        "de_DE-thorsten-medium.onnx.json",
        "de_DE-thorsten-medium.onnx",
    ]
    assert tts.providers() == [NAME]

    # every module speaks with piper now
    speech = await tts.synthesize("Die Waschmaschine ist fertig", "de")
    assert speech.provider == NAME and speech.content_type == tts.WAV
    assert speech.duration == 0.5
    assert fake_piper["spoken"][-1][1] == "Die Waschmaschine ist fertig"

    # the same text again comes from the cache
    count = len(fake_piper["spoken"])
    again = await tts.synthesize("Die Waschmaschine ist fertig", "de")
    assert again.data == speech.data and len(fake_piper["spoken"]) == count

    # English text: the English voice is loaded on first use
    await tts.synthesize("The washer is done", "en")
    assert "en_US-lessac-medium.onnx" in fake_piper["requests"]
    assert fake_piper["loaded"][-1].endswith("en_US-lessac-medium.onnx")

    await device.Undefine({"NAME": NAME})
    assert tts.providers() == []


@pytest.mark.asyncio
async def test_speed_and_say(mocker, fake_piper):
    device = await define_device(mocker, attrs={"speed": "1.25"})
    await wait_ready(device)
    assert await device.Set({"NAME": NAME}, [NAME, "say", "Hallo", "Welt"], {}) == ""
    for _ in range(100):
        if "audio_url" in mock_fhem.readings[NAME]:
            break
        await asyncio.sleep(0.02)
    r = mock_fhem.readings[NAME]
    assert fake_piper["spoken"][-1][1:] == ("Hallo Welt", 0.8)
    url = r["audio_url"].replace(r["audio_url"].split("/")[2].split(":")[0], "127.0.0.1", 1)
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as res:
            assert res.status == 200
            assert (await res.read())[:4] == b"RIFF"
    assert r["audio_duration"] == "0.5"
    await device.Undefine({"NAME": NAME})


@pytest.mark.asyncio
async def test_api_for_other_processes(mocker, fake_piper):
    device = await define_device(mocker)
    await wait_ready(device)
    api = f"http://127.0.0.1:{device.server.port}/api/{device.token}"
    async with aiohttp.ClientSession() as session:
        remote = tts.RemoteProvider(NAME, api, session)
        speech = await remote.synthesize("Hallo", "de", tts.MP3)
        assert speech.content_type == tts.WAV and speech.data[:4] == b"RIFF"
        async with session.post(
            f"http://127.0.0.1:{device.server.port}/api/wrong/synthesize",
            json={"text": "x"},
        ) as res:
            assert res.status == 404
        async with session.post(api + "/synthesize", json={"text": " "}) as res:
            assert res.status == 400
    await device.Undefine({"NAME": NAME})


@pytest.mark.asyncio
async def test_failed_download_shows_error_and_google_speaks(mocker, fake_piper):
    device = await define_device(mocker, attrs={"voice": "de_DE-missing-low"})
    await wait_ready(device)
    assert not device.ready
    assert "HTTP 404" in mock_fhem.readings[NAME]["state"]
    assert tts.providers() == []
    files = list((device.engine.voices_dir).glob("*"))
    assert files == []
    await device.Undefine({"NAME": NAME})


@pytest.mark.asyncio
async def test_get_voices(mocker, fake_piper):
    device = await define_device(mocker, lang="EN")
    await wait_ready(device)
    assert mock_fhem.readings[NAME]["state"] == "ready"
    text = await device.Get({"NAME": NAME}, [NAME, "voices"], {})
    assert "en_US-lessac-medium installed" in text
    assert "de_DE-thorsten-medium\n" in text
    await device.Undefine({"NAME": NAME})


def test_unsupported_machine(monkeypatch):
    from fhempy.lib import pkg_installer

    assert pkg_installer.unsupported_python("piper", "3.13.0", "aarch64") is None
    msg = pkg_installer.unsupported_python("piper", "3.13.0", "armv7l")
    assert "64 bit" in msg
