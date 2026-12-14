"""Speech of Google Translate (translate.google.com/translate_tts).

Unofficial and without account: the endpoint only accepts about 200
characters per request. Long texts are split at sentence boundaries, every
part is downloaded and the MP3 parts are joined to one file.
"""

import asyncio
import re
from urllib.parse import quote

import aiohttp

from ..core import tts

CHUNK_LEN = 200
# Google speech: 32 kbit/s mp3
BYTES_PER_SECOND = 4000
TIMEOUT = 30


def split_text(text, max_len=CHUNK_LEN):
    """Split text into parts of at most max_len characters.

    Splits after sentence ends first, then after commas/semicolons/colons,
    then at spaces and only as a last resort inside a word.
    """
    text = " ".join(text.split())
    chunks = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        _add_part(chunks, sentence, max_len, [r"(?<=[,;:])\s+", r"\s+"])
    return chunks


def _add_part(chunks, part, max_len, separators):
    if not part:
        return
    if len(part) > max_len:
        if separators:
            for sub in re.split(separators[0], part):
                _add_part(chunks, sub, max_len, separators[1:])
        else:
            for i in range(0, len(part), max_len):
                chunks.append(part[i : i + max_len])
        return
    if chunks and len(chunks[-1]) + 1 + len(part) <= max_len:
        chunks[-1] += " " + part
    else:
        chunks.append(part)


def google_url(text, lang, idx=0, total=1, scheme="https"):
    return (
        f"{scheme}://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob"
        f"&tl={quote(lang)}&q={quote(text)}"
        f"&total={total}&idx={idx}&textlen={len(text)}"
    )


def strip_id3(data):
    """Remove ID3v2 header and ID3v1 trailer so MP3 parts can be joined."""
    if len(data) > 10 and data[:3] == b"ID3":
        size = 0
        for byte in data[6:10]:
            size = (size << 7) | (byte & 0x7F)
        footer = 10 if data[5] & 0x10 else 0
        data = data[10 + size + footer :]
    if len(data) >= 128 and data[-128:-125] == b"TAG":
        data = data[:-128]
    return data


async def fetch(session, text, lang):
    """Download the speech for text, one MP3 file as bytes."""
    chunks = split_text(text)
    parts = []
    for idx, chunk in enumerate(chunks):
        url = google_url(chunk, lang, idx, len(chunks))
        async with session.get(url, headers={"User-Agent": "Mozilla/5.0"}) as res:
            res.raise_for_status()
            parts.append(strip_id3(await res.read()))
    return b"".join(parts)


class GoogleTranslate:
    """text to speech provider (core/tts.py) with Google Translate"""

    formats = (tts.MP3,)
    ready = True

    def __init__(self, name, number=0):
        self.name = name
        self.number = number

    async def synthesize(self, text, lang, content_type=tts.MP3):
        try:
            async with aiohttp.ClientSession() as session, asyncio.timeout(TIMEOUT):
                data = await fetch(session, text, lang)
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise tts.TTSError(f"Google Translate: {exc}") from exc
        if not data:
            raise tts.TTSError("Google Translate: no speech received")
        return tts.Speech(data, tts.MP3, self.name, len(data) / BYTES_PER_SECOND)
