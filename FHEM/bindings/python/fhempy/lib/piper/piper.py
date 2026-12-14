"""Local text to speech with Piper, without cloud.

The device is a text to speech provider for all fhempy modules (core/tts.py):
googlecast, bose_soundtouch, voice_assistant ... speak with Piper as soon as
the device is ready. The voice of the FHEM language is loaded automatically
when the device is defined, voices of other languages on first use. Without
this device (or if Piper fails) fhempy uses Google's online TTS.
"""

import asyncio
import functools
import secrets

import aiohttp
from aiohttp import web

from .. import fhem, generic, utils
from ..core import low_priority, tts
from . import engine, voices

MIN_SPEED = 0.5
MAX_SPEED = 2.0

TEXTS = {
    "downloading": {
        "de": "Stimme {} wird geladen…",
        "en": "Loading voice {}…",
    },
    "starting": {"de": "Piper startet…", "en": "Starting Piper…"},
    "ready": {"de": "bereit", "en": "ready"},
    "error": {
        "de": "Fehler: {} (fhempy spricht mit Google, set {} restart versucht es neu)",
        "en": "error: {} (fhempy speaks with Google, set {} restart tries again)",
    },
}


def parse_speed(value):
    speed = float(str(value).replace(",", "."))
    if not MIN_SPEED <= speed <= MAX_SPEED:
        raise ValueError(f"speed must be between {MIN_SPEED} and {MAX_SPEED}")
    return speed


class piper(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.engine = engine.Engine()
        self.server = None
        self.token = secrets.token_urlsafe(24)
        self.session = None
        self.ready = False
        self.lang = "en"
        self.number = 0
        self._setup_task = None
        self._state = ""

    # --- provider interface of core/tts.py ---

    @property
    def name(self):
        return self.hash["NAME"]

    @property
    def formats(self):
        if self.engine.mp3:
            return (tts.WAV, tts.MP3)
        return (tts.WAV,)

    async def synthesize(self, text, lang, content_type=tts.WAV):
        voice = voices.choose(self._attr_voice, lang, self._memory())
        if voice is None:
            raise tts.TTSError(f"Piper has no voice for language {lang}")
        model = await self.engine.ensure_voice(voice, self._session(), self._progress)
        if self.ready and self._state != "ready":
            await self._voices_reading()
            await self._set_state("ready")
        start = asyncio.get_running_loop().time()
        data, got, cached = await self.engine.synthesize(
            model, text, 1.0 / self._attr_speed, content_type
        )
        if not cached:
            took = int((asyncio.get_running_loop().time() - start) * 1000)
            await fhem.readingsSingleUpdateIfChanged(self.hash, "last_duration_ms", took, 1)
        return tts.Speech(data, got, self.name, tts.audio_duration(data, got))

    # --- FHEM ---

    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self.hash = hash
        await self.set_attr_config(
            {
                "voice": {
                    "default": "",
                    "options": "," + ",".join(voices.all_voices()),
                    "help": (
                        "Voice, e.g. de_DE-kerstin-low. Several separated by comma: "
                        "the one in the language of the text is used. Empty: the "
                        "best voice of each language (German: thorsten, English: "
                        "lessac). New voices are loaded automatically."
                    ),
                },
                "speed": {
                    "default": "1.0",
                    "format": parse_speed,
                    "help": f"Speaking speed, {MIN_SPEED} (slow) to {MAX_SPEED} (fast).",
                },
                "port": {
                    "default": "0",
                    "format": "int",
                    "help": (
                        "Port of the HTTP server the speakers fetch the speech "
                        "from, 0 (default): any free port."
                    ),
                },
            }
        )
        await self.set_set_config(
            {
                "say": {
                    "args": ["text"],
                    "text": True,
                    "help": (
                        "Speaks the text into a sound file, its address is in the "
                        "reading audio_url (e.g. for a speaker which plays URLs)."
                    ),
                },
                "restart": {
                    "help": "Loads the voice again, e.g. after an error."
                },
                "clear_cache": {"help": "Deletes the stored speech of recent texts."},
            }
        )
        await self.set_get_config(
            {"voices": {"help": "Voices which can be used, installed ones marked."}}
        )
        await self.set_icon("audio_volume_high")
        global_lang = await fhem.AttrVal("global", "language", "EN")
        self.lang = "de" if str(global_lang).lower() == "de" else "en"
        try:
            self.number = int(await fhem.InternalVal(hash["NAME"], "NR", 0) or 0)
        except (TypeError, ValueError):
            self.number = 0
        self._start_setup()

    async def Undefine(self, hash):
        tts.unregister(hash["NAME"])
        self.ready = False
        await super().Undefine(hash)
        await self.engine.stop()
        await self._stop_server()
        if self.session is not None:
            session, self.session = self.session, None
            await session.close()

    def _start_setup(self):
        if self._setup_task is not None and not self._setup_task.done():
            self._setup_task.cancel()
        self._setup_task = self.create_async_task(self._setup())

    async def _setup(self):
        tts.unregister(self.name)
        self.ready = False
        try:
            voice = voices.choose(self._attr_voice, self.lang, self._memory())
            if voice:
                model = await self.engine.ensure_voice(
                    voice, self._session(), self._progress
                )
                await self._set_state("starting")
                await self.engine.load(model)
            await self._start_server()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - shown in state, Google speaks
            self.logger.error(f"Piper setup failed: {exc}")
            await self._set_state("error", str(exc)[:200], self.name)
            return
        self.ready = True
        tts.register(self)
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "piper_version", self.engine.version)
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "voices_installed", await self._installed_voices()
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "mp3", "yes" if self.engine.mp3 else "no"
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
        await self._set_state("ready")

    async def _installed_voices(self):
        installed = await utils.run_blocking(
            functools.partial(self.engine.installed_voices)
        )
        return ",".join(installed)

    async def _voices_reading(self):
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "voices_installed", await self._installed_voices(), 1
        )

    async def _progress(self, step, detail=""):
        await self._set_state(step, detail)

    async def _set_state(self, key, *values):
        self._state = key
        text = TEXTS[key][self.lang].format(*values)
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", text, 1)

    def _session(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session

    @staticmethod
    def _memory():
        return low_priority.total_memory()

    # --- HTTP server: speech for speakers and the API for other processes ---

    async def _start_server(self):
        if self.server is None:
            self.server = tts.AudioServer()
        routes = [("POST", f"/api/{self.token}/synthesize", self._api_synthesize)]
        await self.server.start(self._attr_port, routes)
        base = await utils.run_blocking(functools.partial(self.server.base_url))
        await fhem.readingsSingleUpdate(
            self.hash, tts.API_READING, f"{base}/api/{self.token}", 0
        )

    async def _stop_server(self):
        server, self.server = self.server, None
        if server is not None:
            await server.stop()
            await utils.run_blocking(functools.partial(server.remove_files))

    async def _api_synthesize(self, request):
        """speech for a module in another fhempy process (core/tts.py)"""
        if not self.ready:
            return web.Response(status=503, text="Piper is not ready")
        try:
            body = await request.json()
            text = " ".join(str(body.get("text") or "").split())
            lang = str(body.get("lang") or self.lang)
            content_type = body.get("format") or tts.WAV
        except (ValueError, AttributeError):
            return web.Response(status=400, text="invalid request")
        if not text:
            return web.Response(status=400, text="no text")
        if content_type not in self.formats:
            content_type = tts.WAV
        try:
            speech = await self.synthesize(text, lang, content_type)
        except Exception as exc:  # noqa: BLE001 - answered to the caller
            return web.Response(status=500, text=str(exc)[:300])
        return web.Response(body=speech.data, content_type=speech.content_type)

    # --- set / get ---

    async def set_say(self, hash, params):
        if not self.ready:
            return "Piper is not ready yet, see state"
        self.create_async_task(self._say(params["text"]))
        return ""

    async def _say(self, text):
        try:
            speech = await self.synthesize(text, self.lang)
            path = await utils.run_blocking(
                functools.partial(self.server.add, speech.data, speech.suffix)
            )
            base = await utils.run_blocking(functools.partial(self.server.base_url))
        except Exception as exc:  # noqa: BLE001 - shown as reading
            self.logger.error(f"say failed: {exc}")
            await fhem.readingsSingleUpdate(self.hash, "last_error", str(exc)[:200], 1)
            return
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdate(self.hash, "audio_url", base + path)
            await fhem.readingsBulkUpdate(
                self.hash, "audio_duration", f"{speech.duration:.1f}"
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def set_restart(self, hash, params):
        await self.engine.stop()
        self._start_setup()
        return ""

    async def set_clear_cache(self, hash, params):
        await utils.run_blocking(functools.partial(self.engine.clear_cache))
        return ""

    async def get_voices(self, hash, params):
        installed = await utils.run_blocking(
            functools.partial(self.engine.installed_voices)
        )
        lines = []
        for voice in sorted(set(voices.all_voices()) | set(installed)):
            mark = "installed" if voice in installed else ""
            lines.append(f"{voice} {mark}".strip())
        return "\n".join(lines)

    # --- attributes ---

    async def set_attr_voice(self, hash):
        if self.ready:
            self.create_async_task(self._load_voice())

    async def _load_voice(self):
        voice = voices.choose(self._attr_voice, self.lang, self._memory())
        if not voice:
            return
        try:
            await self.engine.ensure_voice(voice, self._session(), self._progress)
        except Exception as exc:  # noqa: BLE001 - shown in state
            await self._set_state("error", str(exc)[:200], self.name)
            return
        await self._voices_reading()
        await self._set_state("ready")

    async def set_attr_port(self, hash):
        if self.ready:
            await self._start_server()
