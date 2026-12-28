"""One camera: pictures and live video, see core/device_pictures.py"""

import asyncio
import base64
import html
import time
from urllib.parse import quote

from .. import fhem
from ..core import ffmpeg, pictures
from ..core.device_pictures import KEEP, READING, DevicePictures, picture_folder
from ..core.live import LiveError
from ..home_organizer.home_organizer import page_html
from . import accounts

# Every connection needs keys of the Xiaomi cloud and wakes battery cameras:
# a picture is shown this long (s)
MAX_AGE = 30
MAX_AGE_BATTERY = 300
BATTERY_MODELS = (".cateye.", ".camera.mwc1")
LENSES = 2


def folder(did):
    return picture_folder("xiaomi_camera", did)


class Camera(DevicePictures):
    # did -> Camera
    running = {}
    port = accounts.WEBRTC_PORT

    def __init__(self, module, did):
        super().__init__(module, folder(did))
        self.did = did
        self.account = None
        self.info = None
        # picture -> (time, JPEG), and one request at a time per picture
        self._cache = {}
        self._locks = {}

    async def define(self):
        other = self.running.get(self.did)
        if other is not None and other is not self and not other.module.undefined:
            return f"{other.name} already is this camera"
        self.running[self.did] = self
        module = self.module
        await module.set_attr_config(
            {
                "quality": {
                    "default": "hd",
                    "options": "hd,sd,auto,0,1,2,3,4,5",
                    "help": "Quality of the video. The best one of some new "
                    "cameras is 3.",
                },
                "lenses": {
                    "default": "1",
                    "options": "1,2",
                    "help": "2 for cameras with two lenses, each has a picture.",
                },
            }
        )
        await module.set_set_config(
            {
                "save_picture": {
                    "help": "Stores the current picture, e.g. when a motion sensor "
                    f"reports something. The last {KEEP} are kept.",
                }
            }
        )
        await module.set_icon("it_camera")
        for account in tuple(accounts.running.values()):
            if self.did in account.cameras:
                await self.found(account, account.cameras[self.did])
        return None

    async def undefine(self):
        if self.running.get(self.did) is self:
            del self.running[self.did]
        await self.stop()

    async def found(self, account, info):
        """The account knows the camera"""
        self.account, self.info = account, info
        await self.changed()

    async def changed(self):
        if self.info is None:
            return
        await self.update()
        readings = {
            "model": self.info["model"],
            "ip": self.info.get("localip") or "none",
            READING: ",".join(self.pictures()),
        }
        await self._write(readings, self.info.get("isOnline", True))

    async def _write(self, readings, online):
        state = "online" if online else "offline"
        readings = {**readings, "state": state, "connection": state}
        hash = self.module.hash
        await fhem.readingsBeginUpdate(hash)
        try:
            for name, value in readings.items():
                await fhem.readingsBulkUpdateIfChanged(hash, name, value)
        finally:
            await fhem.readingsEndUpdate(hash, 1)

    # --- pictures -----------------------------------------------------------------------

    @property
    def max_age(self):
        battery = any(part in self.info["model"] for part in BATTERY_MODELS)
        return MAX_AGE_BATTERY if battery else MAX_AGE

    @property
    def renew(self):
        return self.max_age * 1000 if self.info else 3000

    def pictures(self):
        if self.info is None:
            return {}
        count = min(int(getattr(self.module, "_attr_lenses", 1)), LENSES)
        return {
            f"camera{number if number > 1 else ''}": {
                "label": f"{number}" if count > 1 else "",
                "camera": True,
                "live": True,
            }
            for number in range(1, count + 1)
        }

    def _source(self, name):
        """key and address for core/live.py"""
        names = list(self.pictures())
        if not names or name and name not in names:
            raise pictures.PictureError(f"{self.name} has no picture {name}")
        lens = names.index(name) + 1 if name else 1
        quality = getattr(self.module, "_attr_quality", "hd")
        source = self.account.source(self.info, quality, lens)
        if source is None:
            raise pictures.PictureError(
                "The Xiaomi cloud knows no IP address of the camera"
            )
        return f"{self.did} {lens}", source

    async def _ask(self, function, name, *args):
        """function of core/live.py, with errors for the user"""
        key, source = self._source(name)
        try:
            path = await ffmpeg.find()
            answer = await function(self.logger, key, source, *args, path)
        except (LiveError, OSError, RuntimeError, TimeoutError) as err:
            # it may have a new IP address
            self.account.module.reconnect_now()
            text = str(err).replace(source, "the camera")
            raise pictures.PictureError(text or "The camera didn't answer") from None
        await self._write({}, True)
        return answer

    async def live(self, name, offer):
        return await self._ask(accounts.server.answer, name, offer)

    async def _current(self, name, max_age):
        async with self._locks.setdefault(name, asyncio.Lock()):
            made, data = self._cache.get(name, (0, None))
            if data is None or time.monotonic() - made > max_age:
                data = await self._ask(accounts.server.picture, name)
                self._cache[name] = time.monotonic(), data
            return data

    async def image(self, name, width=None, small=None):
        name = name or "camera"
        data = await self._current(name, 1 if small else self.max_age)
        answer = {"type": "image/jpeg"}
        try:
            path = await ffmpeg.find()
            if small:
                smaller = await ffmpeg.smaller(path, data, small)
                answer["small"] = base64.b64encode(smaller).decode()
            elif width:
                data = await ffmpeg.smaller(path, data, width)
        except ffmpeg.FfmpegError as err:
            raise pictures.PictureError(str(err)) from None
        answer["data"] = base64.b64encode(data).decode()
        return answer

    # --- page ---------------------------------------------------------------------------

    def page(self):
        if self.info is None:
            return "<div>Xiaomi: camera not found in the account yet</div>"
        name = self.account.name
        return (
            f'<div>Xiaomi: <a href="?detail={quote(name)}">{html.escape(name)}</a>'
            "</div>" + page_html(self.name, "fhempyHaPictures", "ha_pictures.js")
        )
