"""Live pictures of cameras for the browser: the camera sends its stream to
go2rtc, which passes it on with WebRTC, without converting the video.

    answer, talk = await live.answer(logger, key, source, offer, ffmpeg)

go2rtc only runs while somebody watches. Must be used in one process of fhempy
only, the one of the cameras, others ask with core.pictures.live().
"""

import asyncio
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


class _Live:
    def __init__(self):
        self._go2rtc = None
        self._sources = {}
        self._lock = asyncio.Lock()
        self._watching = None

    async def answer(self, logger, key, source, offer, ffmpeg=None):
        """SDP answer, and if the camera has a speaker"""
        name = hashlib.sha256(key.encode()).hexdigest()[:16]
        sources = [source]
        if ffmpeg:
            # browsers don't play the sound of most cameras (AAC). ffmpeg only
            # runs if it is needed and converts nothing but the sound
            sources.append(f"ffmpeg:{name}#audio=opus#query=log_level=debug")
        async with self._lock:
            await self._start(logger, ffmpeg)
            if self._sources.get(name) != sources:
                await self._go2rtc.add(name, sources)
                self._sources[name] = sources
            server = self._go2rtc
        try:
            answer = await server.webrtc(name, offer)
        except go2rtc.Go2rtcError as err:
            text = str(err).replace(source, "the stream")
            if NOT_PLAYABLE in text:
                text = "This browser can't play the video format of the camera"
            raise LiveError(text) from None
        return answer, await server.can_talk(name)

    async def _start(self, logger, ffmpeg):
        if self._go2rtc is not None and self._go2rtc.is_running():
            return
        self._sources = {}
        self._go2rtc = go2rtc.Go2rtc(logger, "live", API_PORT, WEBRTC_PORT)
        await self._go2rtc.start_empty(ffmpeg)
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
                was_unused, unused = unused, not await self._go2rtc.is_used()
                if was_unused and unused:
                    server, self._go2rtc = self._go2rtc, None
                    await server.stop()


_live = _Live()
answer = _live.answer
