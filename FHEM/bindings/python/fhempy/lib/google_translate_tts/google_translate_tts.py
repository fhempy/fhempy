"""Speech output with Google Translate (online, no account).

The device is a text to speech provider for all fhempy modules (core/tts.py),
like piper. fhempy defines it once by itself when something speaks and there
is no text to speech device yet. Delete it to send no text to Google.
"""

from .. import fhem, generic
from ..core import tts
from .google import GoogleTranslate


class google_translate_tts(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.provider = None
        self.server = None

    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self.hash = hash
        await self.set_attr_config(
            {
                "port": {
                    "default": "0",
                    "format": "int",
                    "help": (
                        "Port of the HTTP server for set say and for modules in "
                        "other fhempy processes, 0 (default): any free port."
                    ),
                }
            }
        )
        await self.set_set_config(
            {
                "say": {
                    "args": ["text"],
                    "text": True,
                    "help": (
                        "Speaks the text into a sound file, its address is in the "
                        "reading audio_url."
                    ),
                }
            }
        )
        await self.set_icon("audio_volume_high")
        try:
            number = int(await fhem.InternalVal(hash["NAME"], "NR", 0) or 0)
        except (TypeError, ValueError):
            number = 0
        self.provider = GoogleTranslate(hash["NAME"], number)
        self.server = tts.ProviderServer(self.provider)
        try:
            await self.server.start(hash, self._attr_port)
        except OSError as exc:
            await fhem.readingsSingleUpdate(hash, "state", f"error: {exc}", 1)
            return
        tts.register(self.provider)
        await fhem.readingsSingleUpdate(hash, "state", "ready", 1)

    async def Undefine(self, hash):
        tts.unregister(hash["NAME"])
        await super().Undefine(hash)
        if self.server is not None:
            server, self.server = self.server, None
            await server.stop()

    def set_say(self, hash, params):
        if self.server is None:
            return "not ready, see state"
        self.create_async_task(self._say(params["text"]))
        return ""

    async def _say(self, text):
        try:
            lang = await tts.default_language()
            speech = await self.provider.synthesize(text, lang)
            url = await self.server.url(speech)
        except tts.TTSError as exc:
            await fhem.readingsSingleUpdate(self.hash, "last_error", str(exc)[:200], 1)
            return
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdate(self.hash, "audio_url", url)
            await fhem.readingsBulkUpdate(
                self.hash, "audio_duration", f"{speech.duration:.1f}"
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def set_attr_port(self, hash):
        if self.server is not None and self.server.audio.running:
            await self.server.start(hash, self._attr_port)
