"""What a radio stream tells about itself: title and artist of the song, and
the stream behind a playlist address (.m3u, .pls)."""

import re
from urllib.parse import urljoin, urlsplit

import aiohttp

from . import directory

TIMEOUT = aiohttp.ClientTimeout(total=12)
# stations send the title every 8 to 64 kB
MAX_INTERVAL = 256 * 1024
MAX_PLAYLIST = 64 * 1024
# the first block can be empty
BLOCKS = 2
TITLE = re.compile(r"StreamTitle='(.*?)';(?:\s*Stream|\s*$|\0)", re.DOTALL)


def split_title(text, station=""):
    """'Artist - Title' -> (title, artist), empty if it is only the station"""
    text = directory.clean(text, 160).strip(" -")
    if not text or directory.plain(text) == directory.plain(station):
        return "", ""
    artist, sep, title = text.partition(" - ")
    if not sep or not title.strip() or not artist.strip():
        return text, ""
    return title.strip(), artist.strip()


def parse_metadata(block):
    try:
        text = block.decode("utf-8")
    except UnicodeDecodeError:
        text = block.decode("latin-1")
    found = TITLE.search(text.rstrip("\0"))
    return found.group(1).strip() if found else ""


async def read_title(session, url):
    """title the stream sends right now, None if it never sends one. Only the
    first kilobytes are loaded, up to the title."""
    async with session.get(
        url,
        timeout=TIMEOUT,
        headers={"Icy-MetaData": "1", "User-Agent": directory.USER_AGENT},
    ) as resp:
        resp.raise_for_status()
        try:
            interval = int(resp.headers.get("icy-metaint", ""))
        except ValueError:
            return None
        if not 0 < interval <= MAX_INTERVAL:
            return None
        for _ in range(BLOCKS):
            await resp.content.readexactly(interval)
            size = (await resp.content.readexactly(1))[0] * 16
            if size:
                return parse_metadata(await resp.content.readexactly(size))
        return ""


def is_playlist(url):
    return urlsplit(url).path.lower().endswith((".m3u", ".pls"))


def _address(line):
    """address in a line of a playlist (.pls: File1=...), empty if none"""
    line = line.strip()
    key, sep, value = line.partition("=")
    if sep and key.strip().lower().startswith("file"):
        line = value.strip()
    if line.lower().startswith(("http://", "https://")):
        return line
    relative = "." in line and not line.startswith(("#", "[")) and "=" not in line
    return line if relative else ""


async def resolve(session, url):
    """the stream of a playlist address, other addresses stay as they are"""
    if not is_playlist(url):
        return url
    async with session.get(
        url, timeout=TIMEOUT, headers={"User-Agent": directory.USER_AGENT}
    ) as resp:
        resp.raise_for_status()
        raw = b""
        async for chunk in resp.content.iter_chunked(4096):
            raw += chunk
            if len(raw) > MAX_PLAYLIST:
                break
    for line in raw.decode("utf-8", "replace").splitlines():
        found = _address(line)
        if found:
            stream = urljoin(url, found)
            if directory.valid_url(stream):
                return stream
    return url
