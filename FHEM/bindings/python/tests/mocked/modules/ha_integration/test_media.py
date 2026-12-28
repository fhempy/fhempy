"""kernel/media.py: recordings of the integrations"""

import importlib.util
import os
import sys
import types

import pytest
import pytest_asyncio
from aiohttp import ClientSession, web

from fhempy.lib import ha_integration

PATH = os.path.join(os.path.dirname(ha_integration.__file__), "kernel", "media.py")
spec = importlib.util.spec_from_file_location("ha_media", PATH)
media = importlib.util.module_from_spec(spec)
spec.loader.exec_module(media)

PLAYLIST = """#EXTM3U
#EXT-X-MAP:URI="init.mp4"
#EXTINF:6.000,
0.m4s
#EXTINF:6.000,
1.m4s
#EXTINF:4.000,
2.m4s
#EXT-X-ENDLIST
"""


class View:
    url = "/api/cam/{token}/{filename}"
    extra_urls = []

    async def get(self, request, token, filename):
        if token != "right":
            raise web.HTTPNotFound
        if filename.endswith(".m3u8"):
            return web.Response(text=PLAYLIST, content_type=media.PLAYLIST)
        return web.Response(body=b"picture", content_type="image/jpeg")


def item(identifier, title, folder=True, thumbnail=None, kind="video"):
    return types.SimpleNamespace(
        identifier=identifier,
        title=title,
        can_expand=folder,
        thumbnail=thumbnail,
        media_class=kind,
        media_content_type=kind,
        children=[],
    )


class Source:
    def __init__(self):
        self.folders = {}

    async def async_browse_media(self, identifier):
        return self.folders[identifier]

    async def async_resolve_media(self, identifier):
        name, mime_type = identifier.split("|")
        url = f"/api/cam/right/{name}"
        return types.SimpleNamespace(url=url, mime_type=mime_type)


@pytest_asyncio.fixture
async def library(monkeypatch):
    http = types.ModuleType("homeassistant.components.http")
    http.KEY_HASS = web.AppKey("hass", object)
    for name in ("homeassistant", "homeassistant.components"):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    monkeypatch.setitem(sys.modules, http.__name__, http)
    hass = types.SimpleNamespace(http=types.SimpleNamespace(views=[View()]))
    server = media.MediaServer(hass)
    library = media.Library(hass, "cam", server)
    library._source = Source()

    async def same(identifier):
        return identifier

    monkeypatch.setattr(library, "_item", same)
    yield library
    if server._runner is not None:
        await server._runner.cleanup()


@pytest.mark.asyncio
async def test_starts_at_the_folder_of_the_camera(library):
    folders = library._source.folders
    folders[""] = root = item("", "Cameras")
    root.children = [
        item("a", "Garden", thumbnail="/api/camera_proxy/camera.garden"),
        item("b", "Gate", thumbnail="/api/camera_proxy/camera.gate"),
    ]
    folders["b"] = gate = item("b", "Gate")
    gate.children = [item("b1", "Movies")]
    folders["b1"] = movies = item("b1", "Movies")
    movies.children = [
        item("f1", "08:00", False, "/api/cam/right/f1.jpg"),
        item("f2", "09:00", False, kind="image"),
    ]
    expected = {
        "title": "Movies",
        "items": [
            {"id": "f1", "title": "08:00", "picture": "/api/cam/right/f1.jpg"},
            {"id": "f2", "title": "09:00", "image": True},
        ],
    }
    assert await library.browse("", "camera.gate", None) == expected
    assert await library.browse("", "camera.other", "Gate") == expected
    # two cameras, none of them is the device
    found = await library.browse("", "camera.other", "Other")
    assert [entry["id"] for entry in found["items"]] == ["a", "b"]
    assert found["items"][0] == {"id": "a", "title": "Garden", "folder": True}

    picture = await library.picture("/api/cam/right/f1.jpg")
    assert picture == {"type": "image/jpeg", "data": "cGljdHVyZQ=="}
    # only addresses of the integration
    with pytest.raises(RuntimeError):
        await library.picture("/api/cam/right/secret.jpg")


@pytest.mark.asyncio
async def test_play_from_a_position(library):
    image = await library.file("a.jpg|image/jpeg")
    assert image == {"type": "image/jpeg", "data": "cGljdHVyZQ=="}
    video = await library.file("list.m3u8|application/x-mpegURL")
    url = video["url"]
    assert url.startswith("http://127.0.0.1:")
    assert await library.part(url, 5) == {"url": url, "start": 5}
    part = await library.part(url, 14)
    assert part == {"url": f"{url}?{media.SKIP}=2", "start": 2}
    # the end of a recording which is longer than its playlist
    assert (await library.part(url, 99))["url"] == part["url"]
    other = "http://192.168.1.9/list.m3u8"
    assert await library.part(other, 5) == {"url": other, "start": 5}

    async with ClientSession() as session:
        async with session.get(part["url"]) as resp:
            lines = (await resp.text()).splitlines()
        assert lines[:2] == PLAYLIST.splitlines()[:2]
        assert lines[2:] == ["#EXTINF:4.000,", "2.m4s", "#EXT-X-ENDLIST"]
        # nobody can guess the address
        base = url.split("/api/")[0]
        for wrong in (base[:-3] + "/api/cam/right/a.jpg", base + "/api/other"):
            async with session.get(wrong) as resp:
                assert resp.status == 404


def test_addresses_of_the_views():
    found = media.pattern("/api/{entry}/{path:.*}.{kind:[a-z]{3}}")
    assert found.fullmatch("/api/1/a/b.mp4") is None
    match = found.fullmatch("/api/1/a/b.jpg")
    assert match.groupdict() == {"entry": "1", "path": "a/b", "kind": "jpg"}
