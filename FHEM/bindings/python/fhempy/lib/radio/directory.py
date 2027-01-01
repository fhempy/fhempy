"""Radio stations of radio-browser.info, a free directory kept by its users.

The directory runs on several servers, the list of them comes from the
directory itself. A server which doesn't answer is skipped.
"""

import asyncio
import random
import re
import unicodedata

import aiohttp

from ..version import __version__

USER_AGENT = f"fhempy-radio/{__version__}"
ENTRY = "all.api.radio-browser.info"
FALLBACK = ("de1.api.radio-browser.info", "fi1.api.radio-browser.info")
SERVER_NAME = re.compile(r"[a-z0-9-]+\.api\.radio-browser\.info")
TIMEOUT = aiohttp.ClientTimeout(total=10)
# the same station is often listed several times, so ask for more than is shown
PAGE = 60
STATION_ID = re.compile(r"[0-9a-fA-F-]{36}")
# no spaces, quotes or brackets: the address becomes part of commands
STREAM_URL = re.compile(r"https?://[^\s\"'<>{}\\|`]+", re.IGNORECASE)
COUNTRY = re.compile(r"[A-Z]{2}")


class DirectoryError(Exception):
    """no server of the directory answered"""


def clean(text, length=80):
    """text of strangers: one line without HTML and control characters"""
    text = "".join(
        " " if unicodedata.category(c).startswith("C") else c for c in str(text or "")
    )
    return " ".join(re.sub(r"[<>]", " ", text).split())[:length].strip()


def plain(text):
    """for comparing names: 'Radio_Wien' and 'radio wien' are the same"""
    return "".join(c for c in str(text).casefold() if c.isalnum())


def valid_url(url):
    return bool(STREAM_URL.fullmatch(str(url or "")))


def station(entry):
    """station of the directory, None if it can't be played everywhere"""
    url = str(entry.get("url_resolved") or entry.get("url") or "").strip()
    name = clean(entry.get("name"))
    if not name or not valid_url(url) or entry.get("hls") in (1, True):
        return None
    logo = str(entry.get("favicon") or "").strip()
    return {
        "id": str(entry.get("stationuuid") or ""),
        "name": name,
        "url": url,
        "logo": logo if valid_url(logo) else "",
        "country": clean(entry.get("countrycode"), 2).upper(),
        "tags": [
            tag
            for tag in (clean(t, 24) for t in str(entry.get("tags") or "").split(","))
            if tag
        ][:3],
        "codec": clean(entry.get("codec"), 12),
        "bitrate": _number(entry.get("bitrate")),
    }


def _number(value):
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def unique(stations):
    """each station once. The most popular entry comes first, a later one only
    replaces its stream if that is encrypted: browsers need this with https"""
    found = {}
    for entry in stations:
        key = (plain(entry["name"]) or entry["name"], entry["country"])
        first = found.setdefault(key, entry)
        if first["url"].startswith("http:") and entry["url"].startswith("https:"):
            found[key] = {**entry, "logo": first["logo"] or entry["logo"]}
        elif not first["logo"] and entry["logo"]:
            found[key] = {**first, "logo": entry["logo"]}
    return list(found.values())


def _words(text):
    words = "".join(c if c.isalnum() else " " for c in str(text).casefold())
    return f" {' '.join(words.split())} "


def best(stations, name, country=""):
    """the station somebody means with name: the same name, then names with
    these whole words ("Radio Wien": ORF Radio Wien, not Radio Wiener
    Neustadt), then names which begin with it or contain it; then the own
    country, then the order of the list (popularity)"""
    wanted = plain(name)

    def rank(item):
        index, entry = item
        found = plain(entry["name"])
        if found == wanted:
            match = 0
        elif _words(name) in _words(entry["name"]):
            match = 1
        elif found.startswith(wanted):
            match = 2
        else:
            match = 3 if wanted in found else 4
        foreign = bool(country) and entry.get("country") != country
        # a station of the own country which contains the name is meant rather
        # than one far away which begins with it ("Ö3": Hitradio Ö3)
        return (match == 4, match != 0 and foreign, match, foreign, index)

    if not stations or not wanted:
        return None
    return min(enumerate(stations), key=rank)[1]


class Directory:
    def __init__(self, logger):
        self._logger = logger
        self._session = None
        self._servers = []

    async def close(self):
        session, self._session = self._session, None
        if session is not None:
            await session.close()

    async def _ask(self, server, path, params):
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}
            )
        async with self._session.get(
            f"https://{server}/json/{path}", params=params
        ) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)

    async def _find_servers(self):
        try:
            answer = await self._ask(ENTRY, "servers", None)
            names = {str(e.get("name")) for e in answer if isinstance(e, dict)}
            found = sorted(n for n in names if SERVER_NAME.fullmatch(n))
        except (aiohttp.ClientError, TimeoutError, ValueError, TypeError) as exc:
            self._logger.debug(f"No list of servers: {exc!r}")
            found = []
        # not for security, only spreads the load
        offset = random.randrange(len(found)) if found else 0  # NOSONAR
        self._servers = found[offset:] + found[:offset] or [ENTRY, *FALLBACK]

    async def ask(self, path, params=None):
        if not self._servers:
            await self._find_servers()
        error = None
        for server in list(self._servers[:3]):
            try:
                answer = await self._ask(server, path, params)
            except asyncio.CancelledError:
                raise
            except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
                error = exc
                # last choice from now on
                self._servers.remove(server)
                self._servers.append(server)
                continue
            return answer
        self._servers = []
        raise DirectoryError(f"radio-browser.info didn't answer: {error!r}")

    async def search(self, name="", country="", tag="", offset=0):
        """(stations, more)"""
        params = {
            "order": "clickcount",
            "reverse": "true",
            "hidebroken": "true",
            "limit": str(PAGE),
            "offset": str(max(0, int(offset))),
        }
        if name:
            params["name"] = name[:80]
        if tag:
            params["tag"] = tag[:40]
        if COUNTRY.fullmatch(country or ""):
            params["countrycode"] = country
        answer = await self.ask("stations/search", params)
        if not isinstance(answer, list):
            raise DirectoryError("radio-browser.info sent an unexpected answer")
        found = [station(e) for e in answer if isinstance(e, dict)]
        return unique([s for s in found if s]), len(answer) >= PAGE

    async def find(self, name, country=""):
        """the station with this name or None"""
        stations, _ = await self.search(name)
        if country:
            own, _ = await self.search(name, country)
            stations = own + stations
        return best(stations, name, country)

    async def clicked(self, station_id):
        """tells the directory what is heard, it sorts by popularity"""
        if not STATION_ID.fullmatch(station_id or ""):
            return
        try:
            await self.ask(f"url/{station_id}")
        except DirectoryError as exc:
            self._logger.debug(str(exc))
