"""Live pictures of cameras for the browser: the camera sends its stream to
go2rtc, which passes it on with WebRTC, without converting the video.

    answer, talk = await live.answer(logger, key, source, offer, ffmpeg)

go2rtc only runs while somebody watches. Must be used in one process of fhempy
only, the one of the cameras, others ask with core.pictures.live().
"""

import asyncio
import contextlib
import hashlib

from . import go2rtc

# next to the ones of the dashboard, which has a go2rtc of its own for the
# cameras of its attributes
API_PORT = 11985
WEBRTC_PORT = 18556
START_TIMEOUT = 10
# nobody watches: go2rtc is stopped after this time (s)
IDLE_TIME = 60
NOT_PLAYABLE = "codecs not matched"


class LiveError(Exception):
    """There is no live picture, the text is for the user."""


def _stream(key):
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def _sources(name, source, ffmpeg):
    if not ffmpeg:
        return [source]
    # browsers don't play the sound of most cameras (AAC). ffmpeg only runs if
    # it is needed and converts nothing but the sound
    return [source, f"ffmpeg:{name}#audio=opus"]


@contextlib.contextmanager
def _errors(source):
    """Texts for the user, the address contains the password"""
    try:
        yield
    except go2rtc.Go2rtcError as err:
        text = str(err).replace(source, "the stream")
        if NOT_PLAYABLE in text:
            text = "This browser can't play the video format of the camera"
        raise LiveError(text) from None
    except (OSError, TimeoutError):
        raise LiveError("The camera didn't answer") from None


class Live:
    """secrets: returns YAML for go2rtc, e.g. the logins of its sources"""

    def __init__(
        self, name="live", api_port=API_PORT, webrtc_port=WEBRTC_PORT, secrets=str
    ):
        self.name = name
        self.api_port = api_port
        self.webrtc_port = webrtc_port
        self._secrets = secrets
        self._go2rtc = None
        self._sources = {}
        self._lock = asyncio.Lock()
        self._watching = None

    async def answer(self, logger, key, source, offer, ffmpeg=None):
        """SDP answer, and if the camera has a speaker"""
        name = _stream(key)
        sources = _sources(name, source, ffmpeg)
        server = await self._server(logger, name, sources, ffmpeg)
        with _errors(source):
            answer = await server.webrtc(name, offer)
        return answer, await server.can_talk(name)

    async def play(self, logger, key, url, start, offer, ffmpeg):
        """SDP answer, plays a recording from start (s). It ends with a new
        call for the key, or when the browser closes the connection."""
        sources = go2rtc.recording_sources(url, start)
        name = _stream(key)
        # always a new stream: the old one may still run, somewhere else
        self._sources.pop(name, None)
        server = await self._server(logger, name, sources, ffmpeg)
        with _errors(url):
            return await server.webrtc(name, offer)

    async def picture(self, logger, key, source, ffmpeg):
        """The current picture, JPEG"""
        name = _stream(key)
        server = await self._server(
            logger, name, _sources(name, source, ffmpeg), ffmpeg
        )
        with _errors(source):
            _, data = await server.snapshot(name)
        return data

    async def stop(self):
        """The next one who wants to watch starts it again, with new secrets"""
        async with self._lock:
            server, self._go2rtc = self._go2rtc, None
            if server is not None:
                await server.stop()

    async def _server(self, logger, name, sources, ffmpeg):
        async with self._lock:
            await self._start(logger, ffmpeg)
            if self._sources.get(name) != sources:
                await self._go2rtc.add(name, sources)
                self._sources[name] = sources
            return self._go2rtc

    async def _start(self, logger, ffmpeg):
        if self._go2rtc is not None and self._go2rtc.is_running():
            return
        self._sources = {}
        self._go2rtc = go2rtc.Go2rtc(logger, self.name, self.api_port, self.webrtc_port)
        await self._go2rtc.start_empty(ffmpeg, self._secrets())
        async with asyncio.timeout(START_TIMEOUT):
            while not await self._go2rtc.is_ready():
                await asyncio.sleep(0.1)
        if self._watching is None or self._watching.done():
            self._watching = asyncio.create_task(self._stop_unused())

    async def _stop_unused(self):
        unused = False
        while self._go2rtc is not None:
            await asyncio.sleep(IDLE_TIME)
            async with self._lock:
                if self._go2rtc is None:
                    return
                was_unused, unused = unused, not await self._go2rtc.is_used()
                if was_unused and unused:
                    server, self._go2rtc = self._go2rtc, None
                    await server.stop()


_live = Live()
answer = _live.answer
play = _live.play
