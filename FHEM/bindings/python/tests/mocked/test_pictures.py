import asyncio

import pytest

from fhempy.lib.core import pictures


class Camera:
    def __init__(self, name="Garden"):
        self.name = name
        self.asked = []
        self.wait = asyncio.Event()
        self.wait.set()

    def pictures(self):
        return {"main": {"label": "Lawn", "camera": True}}

    async def picture(self, name, width):
        self.asked.append((name, width))
        await self.wait.wait()
        if name != "main":
            raise pictures.PictureError(f"no picture {name}")
        # more than one read of the socket
        return "image/jpeg", bytes(range(256)) * 2000

    async def live(self, name, offer):
        if offer != "offer":
            raise pictures.PictureError("camera is asleep")
        return "answer\r\n" * 2000, True


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    server = pictures._Server()
    return server


@pytest.mark.asyncio
async def test_pictures_of_another_process(server):
    camera = Camera()
    await server.offer(camera)
    content_type, data = await pictures.fetch("Garden", "main", 640)
    assert (content_type, len(data)) == ("image/jpeg", 512000)
    assert camera.asked == [("main", 640)]
    with pytest.raises(pictures.PictureError, match="no picture other"):
        await pictures.fetch("Garden", "other")
    with pytest.raises(pictures.PictureError, match="has no pictures"):
        await pictures.fetch("Unknown", "main")
    server._server.close()


@pytest.mark.asyncio
async def test_live_picture_of_another_process(server):
    await server.offer(Camera())
    answer, talk = await pictures.live("Garden", "main", "offer")
    assert (len(answer), talk) == (16000, True)
    with pytest.raises(pictures.PictureError, match="asleep"):
        await pictures.live("Garden", "main", "other" * 5000)
    server._server.close()


@pytest.mark.asyncio
async def test_no_module_offers_pictures(server):
    with pytest.raises(pictures.PictureError):
        await pictures.fetch("Garden", "main")


@pytest.mark.asyncio
async def test_everybody_gets_the_same_picture(server):
    camera = Camera()
    camera.wait.clear()
    await server.offer(camera)
    first = asyncio.create_task(server.get("Garden", "main", None))
    second = asyncio.create_task(server.get("Garden", "main", None))
    await asyncio.sleep(0)
    # the page was closed, the others still want it
    first.cancel()
    await asyncio.sleep(0)
    camera.wait.set()
    assert (await second)[0] == "image/jpeg"
    assert len(camera.asked) == 1
    server._server.close()


@pytest.mark.asyncio
async def test_watch_tells_changes(server, monkeypatch):
    monkeypatch.setattr(pictures, "RETRY_TIME", 0.01)
    watching = pictures.watch()
    async with asyncio.timeout(5):
        assert await anext(watching) == {}
        camera = Camera()
        await server.offer(camera)
        assert await anext(watching) == {"Garden": camera.pictures()}
        await server.withdraw(camera)
        assert await anext(watching) == {}
    await watching.aclose()
    server._server.close()
