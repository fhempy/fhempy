"""Text to speech of googlecast, uses the shared core/tts.py.

Kept for the googlecast module until it uses core tts.synthesize() itself.
"""

from pathlib import Path

from ..core import tts as core_tts
from ..core.tts import (  # noqa: F401 - used by googlecast and bose_soundtouch
    DISPLAY_LEN,
    ICON_PATH,
    MAX_STORED_FILES,
    local_ip_for,
    shorten,
    split_text,
    strip_id3,
)

MAX_CHUNK_LEN = core_tts.GOOGLE_CHUNK_LEN
STATIC_DIR = Path(__file__).parent / "static"


def tts_url(text, lang, idx=0, total=1, scheme="https"):
    return core_tts.google_url(text, lang, idx, total, scheme)


async def fetch_tts(session, text, lang):
    """Download the speech for text and return one MP3 file as bytes."""
    return await core_tts.fetch_google(session, text, lang)


class TTSServer(core_tts.AudioServer):
    """Serves generated sound files, the fhempy icon and the alarm image."""

    def __init__(self):
        super().__init__(STATIC_DIR)
