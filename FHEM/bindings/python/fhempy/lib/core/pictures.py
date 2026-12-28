"""Current pictures of devices, e.g. cameras, for other modules of the same
fhempy: every module can offer them, the dashboard shows them.

    await pictures.offer(device)      # has name, pictures() and picture()
    await pictures.withdraw(device)

    # {"Garden": {"main": {"label": "Lawn", "camera": True}}}, camera: no map or so
    async for devices in pictures.watch(): ...
    content_type, data = await pictures.fetch("Garden", "main", width=640)
    # WebRTC: the browser and the camera agree on a connection. Devices with
    # live pictures have live(), it returns the same
    answer, talk = await pictures.live("Garden", "main", offer)

Modules may run in different worker processes. They talk over a Unix socket in
.fhempy, so the pictures don't have to go through FHEM, which would wait for
them, and no network port is opened.
"""

import asyncio
import contextlib
import functools
import json
import os
import time

from .. import utils

# relative: the path of a socket is limited to about 100 characters and all
# processes of fhempy have the same working directory
SOCKET = os.path.join(".fhempy", "pictures.sock")
FETCH_TIMEOUT = 30
RETRY_TIME = 10
# with the WebRTC offer of a browser
MAX_REQUEST = 200000
# several tablets and browsers show the same camera (s)
MAX_AGE = 1


class PictureError(Exception):
    """There is no picture, the text is for the user."""


class _Server:
    def __init__(self):
        self._devices = []
        self._server = None
        self._lock = asyncio.Lock()
        self._changed = asyncio.Event()
        self._running = {}

    def names(self):
        return {device.name: device.pictures() for device in self._devices}

    async def offer(self, device):
        """also again after a change"""
        if device not in self._devices:
            self._devices.append(device)
        async with self._lock:
            if self._server is None:
                self._server = await _start_server(self._client)
        self._notify()

    async def withdraw(self, device):
        if device in self._devices:
            self._devices.remove(device)
            self._notify()

    def _notify(self):
        changed, self._changed = self._changed, asyncio.Event()
        changed.set()

    def _device(self, name):
        for device in self._devices:
            if device.name == name:
                return device
        raise PictureError(f"{name} has no pictures")

    async def get(self, name, picture, width):
        """Everybody who asks at the same time gets the same picture"""
        now = time.monotonic()
        for key, (task, done) in list(self._running.items()):
            if task.done() and now - done[0] > MAX_AGE:
                del self._running[key]
        key = name, picture, width
        if key not in self._running:
            device = self._device(name)
            task = asyncio.create_task(device.picture(picture, width))
            done = [now]

            def finished(task):
                done[0] = time.monotonic()
                if task.cancelled() or task.exception() is not None:
                    self._running.pop(key, None)

            task.add_done_callback(finished)
            self._running[key] = task, done
        # a client which goes away doesn't stop it for the others
        return await asyncio.shield(self._running[key][0])

    async def _client(self, reader, writer):
        with contextlib.suppress(OSError, ValueError, asyncio.IncompleteReadError):
            request = json.loads(await reader.readline())
            if request.get("watch"):
                await self._send_names(writer)
            elif "offer" in request:
                await self._send_live(writer, request)
            else:
                await self._send_picture(writer, request)
        writer.close()

    async def _send_names(self, writer):
        while not writer.is_closing():
            changed = self._changed
            writer.write(json.dumps(self.names()).encode() + b"\n")
            await writer.drain()
            await changed.wait()

    async def _send_live(self, writer, request):
        try:
            device = self._device(request["device"])
            answer, talk = await device.live(request["picture"], request["offer"])
            head = {"answer": answer, "talk": talk}
        except Exception as err:
            head = {"error": str(err) or type(err).__name__}
        writer.write(json.dumps(head).encode() + b"\n")
        await writer.drain()

    async def _send_picture(self, writer, request):
        data = b""
        try:
            content_type, data = await self.get(
                request["device"], request["picture"], request.get("width")
            )
            head = {"type": content_type, "size": len(data)}
        except Exception as err:
            head = {"error": str(err) or type(err).__name__}
        writer.write(json.dumps(head).encode() + b"\n" + data)
        await writer.drain()


async def _start_server(client):
    await utils.run_blocking(functools.partial(_prepare))
    server = await asyncio.start_unix_server(client, SOCKET, limit=MAX_REQUEST)
    await utils.run_blocking(functools.partial(os.chmod, SOCKET, 0o600))
    return server


def _prepare():
    os.makedirs(os.path.dirname(SOCKET), exist_ok=True)
    with contextlib.suppress(FileNotFoundError):
        # of the last fhempy
        os.remove(SOCKET)


_server = _Server()
offer = _server.offer
withdraw = _server.withdraw
get = _server.get


async def watch():
    """The devices with pictures: {device: pictures()}, now and after
    every change. Ends never, an empty result means that there are none."""
    last = None
    while True:
        try:
            reader, writer = await asyncio.open_unix_connection(SOCKET)
        except OSError:
            names = {}
            if names != last:
                last = names
                yield names
        else:
            try:
                writer.write(b'{"watch": true}\n')
                while line := await reader.readline():
                    names = json.loads(line)
                    if names != last:
                        last = names
                        yield names
            except (OSError, ValueError):
                pass
            finally:
                writer.close()
        # no module offers pictures yet or fhempy restarts
        await asyncio.sleep(RETRY_TIME)


async def fetch(device, picture, width=None):
    """content type and data"""
    request = {"device": device, "picture": picture, "width": width}
    head, data = await _ask(device, request)
    return head["type"], data


async def live(device, picture, offer):
    """SDP answer, and if the camera has a speaker"""
    request = {"device": device, "picture": picture, "offer": offer}
    head, _ = await _ask(device, request)
    return head["answer"], head["talk"]


async def _ask(device, request):
    try:
        async with asyncio.timeout(FETCH_TIMEOUT):
            return await _request(request)
    except TimeoutError:
        raise PictureError(f"{device} didn't answer") from None
    except (OSError, ValueError, asyncio.IncompleteReadError):
        raise PictureError(f"{device} has no pictures") from None


async def _request(request):
    reader, writer = await asyncio.open_unix_connection(SOCKET, limit=MAX_REQUEST)
    try:
        writer.write(json.dumps(request).encode() + b"\n")
        head = json.loads(await reader.readline())
        if "error" in head:
            raise PictureError(head["error"])
        return head, await reader.readexactly(head.get("size", 0))
    finally:
        writer.close()
