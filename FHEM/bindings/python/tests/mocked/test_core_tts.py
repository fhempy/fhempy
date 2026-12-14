import aiohttp
import pytest
from aiohttp import web

from fhempy.lib.core import tts


def test_split_text_short():
    assert tts.split_text("  Hallo   Welt ") == ["Hallo Welt"]
    assert tts.split_text("") == []


def test_split_text_long_keeps_sentences_together():
    sentence = "Das ist ein Satz mit ein paar Wörtern."
    text = " ".join([sentence] * 20)
    chunks = tts.split_text(text)
    assert len(chunks) > 1
    assert all(len(c) <= tts.GOOGLE_CHUNK_LEN for c in chunks)
    assert all(c.endswith(".") for c in chunks)
    assert " ".join(chunks) == text


def test_split_text_without_punctuation():
    text = " ".join(["Wort"] * 100)
    chunks = tts.split_text(text)
    assert all(len(c) <= tts.GOOGLE_CHUNK_LEN for c in chunks)
    assert " ".join(chunks) == text


def test_split_text_very_long_word():
    chunks = tts.split_text("x" * 450)
    assert [len(c) for c in chunks] == [200, 200, 50]


def test_shorten():
    assert tts.shorten("kurz") == "kurz"
    short = tts.shorten("Heute wird es sonnig, " * 10)
    assert len(short) <= tts.DISPLAY_LEN
    assert short.endswith("…")
    assert short.startswith("Heute wird es sonnig")


def test_tts_url_quotes_text():
    url = tts.google_url("Grüße & mehr", "de", 1, 3)
    assert url.startswith("https://translate.google.com/translate_tts?")
    assert "q=Gr%C3%BC%C3%9Fe%20%26%20mehr" in url
    assert "tl=de" in url and "idx=1" in url and "total=3" in url


def test_strip_id3():
    frames = b"\xff\xfb\x90\x00" + b"a" * 50
    id3v2 = b"ID3\x04\x00\x00\x00\x00\x00\x05" + b"12345"
    id3v1 = b"TAG" + b"\x00" * 125
    assert tts.strip_id3(id3v2 + frames + id3v1) == frames
    assert tts.strip_id3(frames) == frames


@pytest.mark.asyncio
async def test_server_serves_files_ranges_and_icon():
    server = tts.AudioServer()
    await server.start(0)
    try:
        assert server.running and server.port > 0
        base = f"http://127.0.0.1:{server.port}"
        path = server.add(b"0123456789")
        async with aiohttp.ClientSession() as session:
            async with session.get(base + path) as res:
                assert res.status == 200
                assert res.content_type == "audio/mpeg"
                assert await res.read() == b"0123456789"
            async with session.get(base + path, headers={"Range": "bytes=2-5"}) as res:
                assert res.status == 206
                assert await res.read() == b"2345"
            async with session.get(base + "/tts/unknown.mp3") as res:
                assert res.status == 404
            async with session.get(base + "/tts/") as res:
                assert res.status in (403, 404)
            async with session.get(base + tts.ICON_PATH) as res:
                assert res.status == 200
                assert (await res.read())[:8] == b"\x89PNG\r\n\x1a\n"
    finally:
        await server.stop()
        server.remove_files()
    assert not server.running
    assert not server.directory.exists()


def test_server_keeps_only_recent_files():
    server = tts.AudioServer()
    try:
        paths = [server.add(bytes([i])) for i in range(tts.MAX_STORED_FILES + 2)]
        stored = sorted(p.name for p in server.directory.iterdir())
        assert len(stored) == tts.MAX_STORED_FILES
        assert paths[0].split("/")[-1] not in stored
        assert paths[-1].split("/")[-1] in stored
    finally:
        server.remove_files()


@pytest.mark.asyncio
async def test_fetch_tts_joins_parts(monkeypatch):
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

    orig_url = tts.google_url

    def local_url(text, lang, idx=0, total=1, scheme="https"):
        return orig_url(text, lang, idx, total, "http").replace(
            "translate.google.com", f"127.0.0.1:{port}"
        )

    monkeypatch.setattr(tts, "google_url", local_url)
    try:
        async with aiohttp.ClientSession() as session:
            mp3 = await tts.fetch_google(session, "Satz eins. " * 40, "de")
    finally:
        await runner.cleanup()
    assert len(requests) > 1
    assert mp3 == "".join(str(i) for i in range(len(requests))).encode()
    assert all(r["tl"] == "de" for r in requests)


# --- providers ---------------------------------------------------------------


class FakeProvider:
    def __init__(self, name, number, formats=(tts.WAV,), fail=False):
        self.name = name
        self.number = number
        self.formats = formats
        self.fail = fail
        self.calls = []

    async def synthesize(self, text, lang, content_type):
        self.calls.append((text, lang, content_type))
        if self.fail:
            raise RuntimeError("broken")
        return tts.Speech(b"RIFF" + text.encode(), content_type, self.name, 1.0)


@pytest.fixture
def clean_registry(monkeypatch):
    monkeypatch.setattr(tts, "_providers", [])
    monkeypatch.setattr(tts, "_failed", set())
    monkeypatch.setattr(tts, "_remote", {"time": 0.0, "list": []})

    async def no_remote(hash):
        return []

    monkeypatch.setattr(tts, "_remote_providers", no_remote)

    async def google(text, lang, session=None):
        return tts.Speech(b"mp3", tts.MP3, tts.GOOGLE, 0.5)

    monkeypatch.setattr(tts, "google_speech", google)


@pytest.mark.asyncio
async def test_first_defined_provider_speaks(clean_registry):
    later = FakeProvider("tts2", 20)
    first = FakeProvider("tts1", 5)
    tts.register(later)
    tts.register(first)
    assert tts.providers() == ["tts1", "tts2"]
    speech = await tts.synthesize("  Hallo   Welt ", "de")
    assert speech.provider == "tts1"
    assert first.calls == [("Hallo Welt", "de", tts.WAV)]
    assert later.calls == []


@pytest.mark.asyncio
async def test_named_provider_and_preferred_format(clean_registry):
    first = FakeProvider("tts1", 1)
    second = FakeProvider("tts2", 2, formats=(tts.WAV, tts.MP3))
    tts.register(first)
    tts.register(second)
    speech = await tts.synthesize("x", "en", provider="tts2", formats=(tts.MP3, tts.WAV))
    assert speech.provider == "tts2"
    assert second.calls == [("x", "en", tts.MP3)]
    assert speech.suffix == ".mp3"


@pytest.mark.asyncio
async def test_fallback_to_google(clean_registry, caplog):
    broken = FakeProvider("tts1", 1, fail=True)
    tts.register(broken)
    speech = await tts.synthesize("Hallo", "de")
    assert speech.provider == tts.GOOGLE
    # a provider which only makes WAV is skipped for MP3 only players
    wav_only = FakeProvider("tts2", 2)
    tts.unregister("tts1")
    tts.register(wav_only)
    speech = await tts.synthesize("Hallo", "de", formats=(tts.MP3,))
    assert speech.provider == tts.GOOGLE and wav_only.calls == []
    with pytest.raises(tts.TTSError):
        await tts.synthesize("Hallo", "de", formats=(tts.WAV,), google=False, provider="x")
    with pytest.raises(tts.TTSError):
        await tts.synthesize("   ")


@pytest.mark.asyncio
async def test_language_from_global(clean_registry, monkeypatch):
    async def attr(name, attr, default):
        return "DE"

    monkeypatch.setattr(tts.fhem, "AttrVal", attr)
    provider = FakeProvider("tts1", 1)
    tts.register(provider)
    await tts.synthesize("Hallo")
    assert provider.calls[0][1] == "de"


@pytest.mark.asyncio
async def test_remote_provider_lookup_and_http(monkeypatch):
    received = []

    async def handler(request):
        received.append(await request.json())
        return web.Response(body=b"ID3data", content_type="audio/mpeg")

    app = web.Application()
    app.router.add_post("/api/secret/synthesize", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    commands = []

    async def send(hash, cmd):
        commands.append(cmd)
        return f"tts http://127.0.0.1:{port}/api/secret\nbroken nothing"

    monkeypatch.setattr(tts.fhem, "sendCommandHash", send)
    monkeypatch.setattr(tts, "_providers", [])
    monkeypatch.setattr(tts, "_failed", set())
    monkeypatch.setattr(tts, "_remote", {"time": 0.0, "list": []})

    async def no_google(text, lang, session=None):
        raise AssertionError(f"remote provider not used: {tts._failed}")

    monkeypatch.setattr(tts, "google_speech", no_google)
    try:
        speech = await tts.synthesize(
            "Hallo", "de", hash={"NAME": "speaker"}, formats=(tts.MP3, tts.WAV)
        )
        # cached for a minute, FHEM isn't asked again
        await tts.synthesize("Hallo", "de", hash={"NAME": "speaker"})
    finally:
        await runner.cleanup()
    assert speech.provider == "tts" and speech.data == b"ID3data"
    assert speech.content_type == tts.MP3
    assert received[0] == {"text": "Hallo", "lang": "de", "format": tts.MP3}
    assert len(commands) == 1 and tts.API_READING in commands[0]


@pytest.mark.asyncio
async def test_serve_returns_url_of_shared_server():
    speech = tts.Speech(b"RIFFdata", tts.WAV, "x", 1.0)
    try:
        url = await tts.serve(speech, host="127.0.0.1")
        assert url.startswith("http://127.0.0.1:") and url.endswith(".wav")
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as res:
                assert await res.read() == b"RIFFdata"
    finally:
        await tts.stop_server()


def test_wav_duration():
    import io
    import wave

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\0\0" * 8000)
    assert tts.audio_duration(buf.getvalue(), tts.WAV) == 0.5
    assert tts.audio_duration(b"x" * 8000, tts.MP3) == 1.0
