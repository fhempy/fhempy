import asyncio
import logging

import aiohttp
import pytest
import pytest_asyncio
from aiohttp import web
from tests.utils import mock_fhem

from fhempy.lib.core import tts
from fhempy.lib.google_translate_tts import google

NAME = "google_translate_tts"


def test_split_text_short():
    assert google.split_text("  Hallo   Welt ") == ["Hallo Welt"]
    assert google.split_text("") == []


def test_split_text_long_keeps_sentences_together():
    sentence = "Das ist ein Satz mit ein paar Wörtern."
    text = " ".join([sentence] * 20)
    chunks = google.split_text(text)
    assert len(chunks) > 1
    assert all(len(c) <= google.CHUNK_LEN for c in chunks)
    assert all(c.endswith(".") for c in chunks)
    assert " ".join(chunks) == text


def test_split_text_without_punctuation():
    text = " ".join(["Wort"] * 100)
    chunks = google.split_text(text)
    assert all(len(c) <= google.CHUNK_LEN for c in chunks)
    assert " ".join(chunks) == text


def test_split_text_very_long_word():
    chunks = google.split_text("x" * 450)
    assert [len(c) for c in chunks] == [200, 200, 50]


def test_url_quotes_text():
    url = google.google_url("Grüße & mehr", "de", 1, 3)
    assert url.startswith("https://translate.google.com/translate_tts?")
    assert "q=Gr%C3%BC%C3%9Fe%20%26%20mehr" in url
    assert "tl=de" in url and "idx=1" in url and "total=3" in url


def test_strip_id3():
    frames = b"\xff\xfb\x90\x00" + b"a" * 50
    id3v2 = b"ID3\x04\x00\x00\x00\x00\x00\x05" + b"12345"
    id3v1 = b"TAG" + b"\x00" * 125
    assert google.strip_id3(id3v2 + frames + id3v1) == frames
    assert google.strip_id3(frames) == frames


@pytest_asyncio.fixture
async def google_server(monkeypatch):
    """answers like translate.google.com"""
    requests = []

    async def handler(request):
        requests.append(dict(request.query))
        return web.Response(
            body=b"ID3\x04\x00\x00\x00\x00\x00\x01X" + request.query["idx"].encode(),
            content_type="audio/mpeg",
        )

    app = web.Application()
    app.router.add_get("/translate_tts", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    orig_url = google.google_url

    def local_url(text, lang, idx=0, total=1, scheme="https"):
        return orig_url(text, lang, idx, total, "http").replace(
            "translate.google.com", f"127.0.0.1:{port}"
        )

    monkeypatch.setattr(google, "google_url", local_url)
    yield requests
    await runner.cleanup()


@pytest.mark.asyncio
async def test_fetch_joins_parts(google_server):
    async with aiohttp.ClientSession() as session:
        mp3 = await google.fetch(session, "Satz eins. " * 40, "de")
    assert len(google_server) > 1
    assert mp3 == "".join(str(i) for i in range(len(google_server))).encode()
    assert all(r["tl"] == "de" for r in google_server)


@pytest.mark.asyncio
async def test_define_registers_and_says(mocker, google_server, monkeypatch):
    monkeypatch.setattr(tts, "_providers", [])
    monkeypatch.setattr(tts, "_failed", set())
    mock_fhem.mock_module(mocker)
    from fhempy.lib.google_translate_tts.google_translate_tts import (
        google_translate_tts,
    )

    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = {}
    monkeypatch.setitem(mock_fhem.attributes, "global", {"language": "DE"})
    device = google_translate_tts(logging.getLogger(__name__))
    hash = {"NAME": NAME, "FHEMPYTYPE": NAME}
    await device.Define(hash, [NAME, "fhempy", NAME], {})
    try:
        r = mock_fhem.readings[NAME]
        assert r["state"] == "ready"
        assert r[tts.API_READING].endswith("/api/" + device.server.token)
        assert tts.providers() == [NAME]

        speech = await tts.synthesize("Hallo Welt", "de", formats=(tts.MP3,))
        assert speech.provider == NAME and speech.content_type == tts.MP3
        assert speech.data == b"0"
        # Google makes no WAV
        with pytest.raises(tts.TTSError):
            await tts.synthesize("Hallo", "de", formats=(tts.WAV,))

        assert await device.Set(hash, [NAME, "say", "Hallo", "Welt"], {}) == ""
        for _ in range(100):
            if "audio_url" in r:
                break
            await asyncio.sleep(0.02)
        url = r["audio_url"].replace(r["audio_url"].split("/")[2].split(":")[0], "127.0.0.1", 1)
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as res:
                assert res.status == 200
                assert await res.read() == b"0"
        assert google_server[-1]["q"] == "Hallo Welt"
    finally:
        await device.Undefine(hash)
    assert tts.providers() == []
