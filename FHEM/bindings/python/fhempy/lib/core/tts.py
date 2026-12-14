"""Text to speech for all fhempy modules.

Modules which speak (googlecast, bose_soundtouch, ...) only use this
interface and don't know which engine is behind it:

    from ..core import tts

    speech = await tts.synthesize("Die Waschmaschine ist fertig", hash=self.hash)
    url = await tts.serve(speech, host=speaker_ip)

speech.data holds the audio (speech.content_type: audio/wav or audio/mpeg),
speech.duration its length in seconds. serve() stores it on a small HTTP
server of this fhempy process and returns the URL for the speaker at host.

Engines are fhempy modules of their own (piper: local, google_translate_tts:
online). Each one registers a provider here when its device is ready.
Which provider speaks:
  1. the one named by the caller (provider=<FHEM device>, e.g. from an
     attribute tts_device of the speaker)
  2. otherwise the providers in the order they were defined (lowest device
     number first), the next one if a provider fails
There is no hidden engine in here. Only when there is no provider at all on
the first speech, a google_translate_tts device is defined once (so speak
keeps working as before), it speaks right away. Deleting it is respected.

A provider device in another fhempy process (worker, remote peer) is found
through FHEM: ProviderServer publishes the hidden reading .tts_api with the
address of its HTTP interface (POST <api>/synthesize, JSON text/lang/format,
answer is the audio).
"""

import asyncio
import collections
import functools
import logging
import secrets
import shutil
import socket
import tempfile
import time
import wave
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from .. import fhem, utils

logger = logging.getLogger(__name__)

WAV = "audio/wav"
MP3 = "audio/mpeg"
SUFFIX = {WAV: ".wav", MP3: ".mp3"}

# reading of a provider device: address of its HTTP interface
API_READING = ".tts_api"
# a provider in another process is looked up again after this time (s)
LOOKUP_TTL = 60
# longest time a provider may need for one text (s)
PROVIDER_TIMEOUT = 60

# defined once on the first speech without any provider
FIRST_PROVIDER = "google_translate_tts"
FIRST_PROVIDER_KEY = "fhempy_tts_provider_defined"

MAX_STORED_FILES = 10
DISPLAY_LEN = 80
STATIC_DIR = Path(__file__).parent / "static"
ICON_PATH = "/static/fhempy_icon.png"


class TTSError(Exception):
    """no speech for the text"""


@dataclass
class Speech:
    data: bytes
    content_type: str
    provider: str
    duration: float = 0.0

    @property
    def suffix(self):
        return SUFFIX.get(self.content_type, ".bin")


# --- providers ---------------------------------------------------------------

# providers of this process, in the order they registered
_providers = []
# providers in other processes: (time, [(name, api url)])
_remote = {"time": 0.0, "list": []}
# provider names which failed recently (warn only once until they work again)
_failed = set()


def register(provider):
    """provider: object with name (FHEM device), number (FHEM device number,
    lower = defined earlier), formats (tuple of content types it can make)
    and async synthesize(text, lang, content_type) -> Speech"""
    unregister(provider.name)
    _providers.append(provider)
    _providers.sort(key=lambda p: getattr(p, "number", 0) or 0)
    _failed.discard(provider.name)


def unregister(name):
    for provider in list(_providers):
        if provider.name == name:
            _providers.remove(provider)


def providers():
    """names of the providers of this process"""
    return [p.name for p in _providers]


async def _remote_providers(hash):
    if hash is None:
        return []
    if time.monotonic() - _remote["time"] < LOOKUP_TTL:
        return _remote["list"]
    found = []
    if hash is not None:
        cmd = (
            "join(\"\\n\", map { \"$_ \" . ReadingsVal($_, '"
            + API_READING
            + "', '') } sort { ($defs{$a}{NR} // 0) <=> ($defs{$b}{NR} // 0) }"
            " grep { ReadingsVal($_, '"
            + API_READING
            + "', '') ne '' } keys %defs)"
        )
        try:
            answer = await fhem.sendCommandHash(hash, cmd)
        except Exception:  # FHEM didn't answer, no provider found
            answer = ""
        for line in str(answer or "").splitlines():
            name, _, api = line.strip().partition(" ")
            if name and api.startswith(("http:", "https:")):
                found.append((name, api))
    _remote["time"] = time.monotonic()
    _remote["list"] = found
    return found


def forget_remote():
    """look up the providers of other processes again (e.g. one was defined)"""
    _remote["time"] = 0.0


class RemoteProvider:
    """provider device in another fhempy process, through its HTTP interface"""

    formats = (WAV, MP3)

    def __init__(self, name, api, session=None):
        self.name = name
        self.api = api.rstrip("/")
        self.session = session

    async def synthesize(self, text, lang, content_type):
        import aiohttp

        body = {"text": text, "lang": lang, "format": content_type}
        session = self.session or aiohttp.ClientSession()
        url = self.api + "/synthesize"
        try:
            async with (
                asyncio.timeout(PROVIDER_TIMEOUT),
                session.post(url, json=body) as res,
            ):
                if res.status != 200:
                    raise TTSError(f"{self.name}: {(await res.text())[:200]}")
                data = await res.read()
                got = res.headers.get("Content-Type", WAV).split(";")[0]
                return Speech(data, got, self.name, audio_duration(data, got))
        finally:
            if self.session is None:
                await session.close()


async def _candidates(hash, provider):
    """providers to try, in order"""
    local = list(_providers)
    if provider:
        local = [p for p in local if p.name == provider]
        if local:
            return local
    names = {p.name for p in local}
    remote = [
        RemoteProvider(name, api)
        for name, api in await _remote_providers(hash)
        if name not in names and (not provider or name == provider)
    ]
    return local + remote


# --- synthesize --------------------------------------------------------------


async def default_language(lang=None):
    """language of the text: lang or attr global language (de, en, ...)"""
    if lang:
        return str(lang).lower()[:2]
    try:
        value = await fhem.AttrVal("global", "language", "EN")
    except Exception:  # no FHEM answer, English
        value = "EN"
    return str(value or "EN").lower()[:2]


async def synthesize(text, lang=None, *, hash=None, provider=None, formats=(WAV, MP3)):
    """Speech for text. lang: de, en, ... (default attr global language).
    hash: FHEM device of the caller (to find providers in other processes and
    to define the first provider). provider: FHEM device of the provider to
    use (empty: all in the order they were defined).
    formats: content types the caller can play, preferred first."""
    text = " ".join(str(text or "").split())
    if not text:
        raise TTSError("no text")
    lang = await default_language(lang)
    candidates = await _candidates(hash, provider)
    if not candidates and not provider:
        candidates = await _first_provider(hash)
    for candidate in candidates:
        speech = await _try_provider(candidate, text, lang, formats)
        if speech is not None:
            return speech
    if not candidates:
        raise TTSError(
            f"no text to speech device{' ' + provider if provider else ''}, "
            "define one, e.g. define tts fhempy piper"
        )
    raise TTSError("no text to speech device could speak the text")


async def _first_provider(hash):
    """no provider at all: defines google_translate_tts once (as speak did
    with Google before), returns a provider for this text"""
    if hash is None:
        return []
    cmd = (
        f'my (undef, $v) = getKeyValue("{FIRST_PROVIDER_KEY}"); return "" if ($v); '
        f'setKeyValue("{FIRST_PROVIDER_KEY}", 1); '
        f'return "" if (defined($defs{{"{FIRST_PROVIDER}"}})); '
        f'CommandDefine(undef, "{FIRST_PROVIDER} fhempy {FIRST_PROVIDER}") // "defined"'
    )
    try:
        answer = await fhem.sendCommandHash(hash, cmd)
    except Exception:  # FHEM didn't answer, nothing defined
        return []
    if answer != "defined":
        if answer:
            logger.error(f"Failed to define {FIRST_PROVIDER}: {answer}")
        return []
    logger.info(
        f"Defined {FIRST_PROVIDER} for speech (online), define a piper device "
        "for local speech without cloud"
    )
    forget_remote()
    from ..google_translate_tts import google

    return [google.GoogleTranslate(FIRST_PROVIDER)]

async def _try_provider(candidate, text, lang, formats):
    """speech of one provider, None if it can't make one of formats or fails"""
    wanted = [f for f in formats if f in candidate.formats]
    if not wanted:
        return None
    try:
        speech = await candidate.synthesize(text, lang, wanted[0])
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # next provider
        if candidate.name not in _failed:
            _failed.add(candidate.name)
            logger.warning(f"Text to speech with {candidate.name} failed: {exc}")
        if isinstance(candidate, RemoteProvider):
            forget_remote()
        return None
    _failed.discard(candidate.name)
    return speech


# --- audio helpers -------------------------------------------------------------


def audio_duration(data, content_type):
    """length of the audio in seconds (estimate for MP3)"""
    if content_type == WAV:
        try:
            with wave.open(BytesIO(data)) as wav:
                return wav.getnframes() / float(wav.getframerate() or 1)
        except (wave.Error, EOFError):
            return 0.0
    # mp3 of the providers: 64 kbit/s, Google: 32 kbit/s
    return len(data) / 8000


def shorten(text, max_len=DISPLAY_LEN):
    text = " ".join(text.split())
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1]
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,;:.") + "…"


def local_ip_for(host):
    """Return the own IP address which is used to reach host."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect((host, 8009))
        return sock.getsockname()[0]
    finally:
        sock.close()


def own_ip():
    """IP address of this host in the LAN"""
    return utils.get_local_ip()


# --- HTTP server for the speakers ---------------------------------------------


class AudioServer:
    """Serves generated sound files and static images to speakers."""

    def __init__(self, static_dir=STATIC_DIR):
        self.static_dir = Path(static_dir)
        self.runner = None
        self.port = None
        self.requested_port = None
        self.files = collections.deque()
        self.directory = Path(tempfile.mkdtemp(prefix="fhempy_tts_"))
        self.routes = []

    @property
    def running(self):
        return self.runner is not None

    async def start(self, port=0, routes=None):
        from aiohttp import web

        await self.stop()
        if not self.directory.exists():
            self.directory.mkdir(parents=True)
        app = web.Application(client_max_size=64 * 1024)
        # static routes handle Range requests and never list the directory
        app.router.add_static("/tts", self.directory)
        app.router.add_static("/static", self.static_dir)
        for method, path, handler in routes or self.routes:
            app.router.add_route(method, path, handler)
        self.routes = list(routes or self.routes)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        # IPv4 only: with port 0 an IPv6 socket would get a different port,
        # and the URL for the speaker uses the IPv4 address anyway
        site = web.TCPSite(runner, host="0.0.0.0", port=port)
        try:
            await site.start()
        except OSError:
            await runner.cleanup()
            raise
        self.runner = runner
        self.requested_port = port
        self.port = runner.addresses[0][1]

    async def stop(self):
        runner, self.runner = self.runner, None
        if runner is not None:
            await runner.cleanup()

    def add(self, data, suffix=".mp3"):
        """Store data and return its path on the server. Blocking file I/O."""
        name = secrets.token_urlsafe(16) + suffix
        (self.directory / name).write_bytes(data)
        self.files.append(name)
        while len(self.files) > MAX_STORED_FILES:
            (self.directory / self.files.popleft()).unlink(missing_ok=True)
        return "/tts/" + name

    def remove_files(self):
        """Delete all stored files. Blocking file I/O."""
        self.files.clear()
        shutil.rmtree(self.directory, ignore_errors=True)

    def base_url(self, host=None):
        from yarl import URL

        ip = local_ip_for(host) if host else own_ip()
        return str(URL.build(scheme="http", host=ip, port=self.port))


_server = None
_server_lock = None


async def server(port=0):
    """the shared audio server of this process (started on first use)"""
    global _server, _server_lock
    if _server_lock is None:
        _server_lock = asyncio.Lock()
    async with _server_lock:
        if _server is None:
            _server = AudioServer()
        if not _server.running or (port and _server.requested_port != port):
            await _server.start(port)
            logger.info(f"Speech is served on port {_server.port}")
    return _server


async def serve(speech, host=None, port=0):
    """URL of the speech for a speaker at host (IP address)"""
    srv = await server(port)
    path = await utils.run_blocking(
        functools.partial(srv.add, speech.data, speech.suffix)
    )
    base = await utils.run_blocking(functools.partial(srv.base_url, host))
    return base + path


async def stop_server():
    global _server
    srv, _server = _server, None
    if srv is not None:
        await srv.stop()
        srv.remove_files()



class ProviderServer:
    """HTTP server of a provider device: its speech for set say and the
    interface for modules in other fhempy processes (reading .tts_api)"""

    def __init__(self, provider):
        self.provider = provider
        self.token = secrets.token_urlsafe(24)
        self.audio = AudioServer()

    @property
    def port(self):
        return self.audio.port

    async def start(self, hash, port=0):
        path = f"/api/{self.token}/synthesize"
        await self.audio.start(port, [("POST", path, self._synthesize)])
        base = await utils.run_blocking(functools.partial(self.audio.base_url))
        api = f"{base}/api/{self.token}"
        await fhem.readingsSingleUpdate(hash, API_READING, api, 0)

    async def stop(self):
        await self.audio.stop()
        await utils.run_blocking(functools.partial(self.audio.remove_files))

    async def url(self, speech, host=None):
        """URL of the speech on this server"""
        path = await utils.run_blocking(
            functools.partial(self.audio.add, speech.data, speech.suffix)
        )
        base = await utils.run_blocking(functools.partial(self.audio.base_url, host))
        return base + path

    async def _synthesize(self, request):
        from aiohttp import web

        if not getattr(self.provider, "ready", True):
            return web.Response(status=503, text="not ready")
        try:
            body = await request.json()
            text = " ".join(str(body.get("text") or "").split())
            lang = str(body.get("lang") or "") or await default_language()
            content_type = body.get("format") or WAV
        except (ValueError, AttributeError):
            return web.Response(status=400, text="invalid request")
        if not text:
            return web.Response(status=400, text="no text")
        formats = list(self.provider.formats)
        if content_type not in formats:
            content_type = formats[0]
        try:
            speech = await self.provider.synthesize(text, lang, content_type)
        except Exception as exc:  # answered to the caller
            return web.Response(status=500, text=str(exc)[:300])
        return web.Response(body=speech.data, content_type=speech.content_type)
