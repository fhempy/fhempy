"""Recordings of cameras: the original media library (media_source.py) of an
integration, and the addresses of its files.

Many integrations only offer files at the web server of Home Assistant. Here
they are served for this computer only, behind an address nobody can guess:
ffmpeg gets the video there.
"""

import base64
import re
import secrets
from contextlib import asynccontextmanager
from inspect import isawaitable

from aiohttp import ClientSession, ClientTimeout, web

# folders with a single folder in it are opened right away, at most this many
MAX_SKIPPED = 5
# some have to wait for the camera (s)
TIMEOUT = 40
PLAYLIST = "application/vnd.apple.mpegurl"
# parameter of the address of a playlist: the number of segments to leave out
SKIP = "fhempy_skip"
CAMERA_PICTURE = "/api/camera_proxy/"


def pattern(url):
    """'/api/{a}/{b:.*}' -> regular expression"""
    parts = re.split(r"\{(\w+)(?::((?:[^{}]|\{[^{}]*\})+))?\}", url)
    text = re.escape(parts[0])
    for name, expression, rest in zip(parts[1::3], parts[2::3], parts[3::3]):
        text += f"(?P<{name}>{expression or '[^/]+'})" + re.escape(rest)
    return re.compile(text)


class MediaServer:
    """Serves the views the integrations registered"""

    def __init__(self, hass):
        self._hass = hass
        self._base = None
        self._runner = None

    async def base(self):
        """http://127.0.0.1:<port>/<secret>"""
        if self._base is None:
            from homeassistant.components.http import KEY_HASS

            secret = secrets.token_urlsafe(24)
            app = web.Application()
            app[KEY_HASS] = self._hass
            app.router.add_get(f"/{secret}{{path:/.*}}", self._get)
            self._runner = web.AppRunner(app, access_log=None)
            await self._runner.setup()
            site = web.TCPSite(self._runner, "127.0.0.1", 0)
            await site.start()
            port = self._runner.addresses[0][1]
            self._base = f"http://127.0.0.1:{port}/{secret}"  # NOSONAR local only
        return self._base

    async def _get(self, request):
        path = request.match_info["path"]
        if skip := request.query.get(SKIP):
            async with self._open(await self.address(path)) as resp:
                text = without(await resp.text(), int(skip))
            return web.Response(text=text, content_type=PLAYLIST)
        for view in self._hass.http.views:
            for url in (view.url, *view.extra_urls):
                found = pattern(url).fullmatch(path) if url else None
                if found and hasattr(view, "get"):
                    result = view.get(request, **found.groupdict())
                    if isawaitable(result):
                        result = await result
                    if isinstance(result, web.StreamResponse):
                        return result
                    if isinstance(result, bytes):
                        return web.Response(body=result)
                    return web.Response(text=str(result or ""))
        raise web.HTTPNotFound

    async def address(self, url):
        return await self.base() + url if url.startswith("/") else url

    @asynccontextmanager
    async def _open(self, address):
        timeout = ClientTimeout(total=TIMEOUT)
        async with (
            ClientSession(timeout=timeout) as session,
            session.get(address) as resp,
        ):
            if resp.status != 200:
                raise RuntimeError(f"it can't be loaded ({resp.status})")
            yield resp

    async def fetch(self, url):
        """For pictures: {"type", "data"}"""
        async with self._open(await self.address(url)) as resp:
            data = base64.b64encode(await resp.read()).decode()
            return {"type": resp.content_type, "data": data}

    async def part(self, address, start):
        """HLS: ffmpeg before version 7 can't jump to another segment than the
        first one. So it gets a playlist which begins with the right one.
        {"url", "start"}: the rest it has to skip"""
        async with self._open(address) as resp:
            segments = split(await resp.text())[1]
        skip = 0
        while skip < len(segments) - 1 and start >= segments[skip][0]:
            start -= segments[skip][0]
            skip += 1
        return {"url": f"{address}?{SKIP}={skip}" if skip else address, "start": start}


def split(playlist):
    """HLS playlist -> lines before the segments, [(duration, lines)], end"""
    head, segments, lines = [], [], []
    duration = None
    for line in playlist.splitlines():
        lines.append(line)
        if line.startswith("#EXTINF:"):
            duration = float(line[8:].split(",")[0])
            if not segments:
                head, lines = lines[:-1], lines[-1:]
        elif duration is not None and line and not line.startswith("#"):
            segments.append((duration, lines))
            duration, lines = None, []
    return head, segments, lines


def without(playlist, skip):
    """The playlist without its first segments"""
    head, segments, end = split(playlist)
    kept = [line for _, lines in segments[skip:] for line in lines]
    return "\n".join([*head, *kept, *end]) + "\n"


def _belongs_to(folder, entity_id, name):
    return folder.thumbnail == CAMERA_PICTURE + entity_id or folder.title == name


class Library:
    """The recordings of one integration"""

    def __init__(self, hass, domain, server):
        self._hass = hass
        self._domain = domain
        self._server = server
        self._source = None
        # only addresses the integration named can be fetched
        self._pictures = set()

    async def _item(self, identifier):
        from homeassistant.components.media_source import MediaSourceItem
        from homeassistant.loader import async_get_integration

        if self._source is None:
            integration = await async_get_integration(self._hass, self._domain)
            platform = await integration.async_get_platform("media_source")
            self._source = await platform.async_get_media_source(self._hass)
        # the integrations expect "" or None for the first folder
        return MediaSourceItem(self._hass, self._domain, identifier or "", None)

    async def _folder(self, identifier):
        item = await self._item(identifier)
        return await self._source.async_browse_media(item)

    async def browse(self, identifier, entity_id, name):
        """The folder identifier. "": the one of the camera entity_id of the
        device name, otherwise the folder which contains everything."""
        folder = await self._folder(identifier)
        for _ in range(0 if identifier else MAX_SKIPPED):
            children = folder.children or ()
            chosen = [c for c in children if _belongs_to(c, entity_id, name)]
            if not chosen and len(children) == 1:
                chosen = children
            if not chosen or not chosen[0].can_expand:
                break
            folder = await self._folder(chosen[0].identifier)
        return {
            "title": folder.title,
            "items": [self._entry(child) for child in folder.children or ()],
        }

    def _entry(self, child):
        entry = {"id": child.identifier, "title": child.title}
        if child.can_expand:
            entry["folder"] = True
        elif "image" in (str(child.media_class), str(child.media_content_type)[:5]):
            entry["image"] = True
        picture = child.thumbnail
        if picture and not picture.startswith(CAMERA_PICTURE):
            self._pictures.add(picture)
            entry["picture"] = picture
        return entry

    async def picture(self, url):
        if url not in self._pictures:
            raise RuntimeError("there is no picture")
        return await self._server.fetch(url)

    async def part(self, address, start):
        base = await self._server.base()
        if not address.startswith(base) or "?" in address:
            return {"url": address, "start": start}
        return await self._server.part(address, start)

    async def file(self, identifier):
        """{"url", "type"} of a video, a picture also has "data" """
        item = await self._item(identifier)
        media = await self._source.async_resolve_media(item)
        if media.mime_type.startswith("image/"):
            return await self._server.fetch(media.url)
        return {"url": await self._server.address(media.url), "type": media.mime_type}
