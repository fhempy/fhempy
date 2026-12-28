"""Pictures of a device with cameras: the page, the get commands and the
pictures stored at an event. www/fhempy/ha_pictures.js is the page.

They are only fetched while somebody looks at them. With the attribute
save_pictures_on the pictures at an event (motion, doorbell) are stored, the
last ones are kept.
"""

import base64
import contextlib
import functools
import os
import re
import shutil
import time

from .. import fhem, utils
from ..home_organizer.home_organizer import dumps, page_language
from . import live, page_answers, pictures

READING = "pictures"
# folder of the small versions for the list
SMALL = "small"
KEEP = 20
# a doorbell with two lenses has two cameras, more are the same in other sizes
SAVED_CAMERAS = 2
MAX_WIDTH = 4000
SMALL_WIDTH = 240
# answered at once: FHEM doesn't wait for the camera, the page asks again
GET_WAIT = 0.02
SAVED_NAME = re.compile(r"\d{8}-\d{6}_[A-Za-z0-9_.-]+\.(?:jpg|png|gif|webp|svg)")
SUFFIXES = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/gif": "gif",
    "image/webp": "webp",
    "image/svg+xml": "svg",
}
TYPES = {suffix: name for name, suffix in reversed(SUFFIXES.items())}


def data_uri(content_type, data):
    return f"data:{content_type};base64,{base64.b64encode(data).decode()}"


class DevicePictures:
    """The device of a module offers its pictures, see core/pictures.py"""

    # the page asks for a new picture after this time (ms)
    renew = 3000
    # the browser gets the live picture there
    port = live.WEBRTC_PORT

    def __init__(self, module, folder):
        self.module = module
        self.logger = module.logger
        self.folder = folder
        self._answers = page_answers.PageAnswers(module)
        self._offered = None
        self._saving = None

    @property
    def name(self):
        return self.module.hash["NAME"]

    # --- of the module ----------------------------------------------------------------

    def pictures(self):
        """{name: {"label": ..., "camera": bool, "live": bool}}"""
        raise NotImplementedError

    def triggers(self):
        """{reading: label} of the events which can store a picture"""
        return {}

    def attributes(self):
        """For set_attr_config, None: the module cares for them"""
        return None

    def saved_names(self):
        """The pictures to store"""
        return list(self.pictures())

    async def image(self, name, width=None, small=None):
        """{"type": ..., "data": base64}, with small (width) also "small".
        name None: the first one. Raises pictures.PictureError"""
        raise NotImplementedError

    async def live(self, name, offer):
        """SDP answer and if the camera has a speaker"""
        raise NotImplementedError

    # the camera stores videos: folder_of(), recording(),
    # play() and recording_picture() exist
    recordings = False

    # --- offered pictures -------------------------------------------------------------

    async def update(self):
        """The pictures may have changed"""
        offered = self.name, self.pictures()
        if offered == self._offered:
            return
        self._offered = offered
        if not offered[1]:
            await pictures.withdraw(self)
            return
        await self.module.set_get_config(self.get_config())
        if (attributes := self.attributes()) is not None:
            await self.module.set_attr_config(attributes)
        await pictures.offer(self)

    async def stop(self):
        await pictures.withdraw(self)
        self._offered = None

    def get_config(self):
        config = {
            "picture": {
                "args": ["name", "width"],
                "params": {
                    "name": {"default": "", "optional": True},
                    "width": {"default": 0, "optional": True, "format": "int"},
                },
                "help": "Current picture as JSON (used by FHEMWEB). The names "
                f"are in the reading {READING}.",
            },
            "live": {
                "args": ["name", "offer"],
                "help": "Starts the live picture, WebRTC (used by FHEMWEB).",
            },
            "saved": {
                "args": ["id", "small"],
                "params": {"small": {"default": "", "optional": True}},
                "help": "Stored picture as JSON (used by FHEMWEB).",
            },
            "status": {"help": "Pictures and stored pictures as JSON."},
            "page": {"help": "The page (used by FHEMWEB)."},
        }
        if self.recordings:
            config["recordings"] = {
                "args": ["folder"],
                "params": {"folder": {"default": "", "optional": True}},
                "help": "Recordings of the camera as JSON (used by FHEMWEB).",
            }
            config["recording_picture"] = {
                "args": ["id"],
                "help": "Small picture of a recording (used by FHEMWEB).",
            }
            config["play"] = {
                "args": ["id", "start", "offer"],
                "params": {
                    "start": {"default": 0, "optional": True, "format": "float"},
                    "offer": {"default": "", "optional": True},
                },
                "help": "Plays a recording (used by FHEMWEB).",
            }
        return config

    # --- current picture --------------------------------------------------------------

    async def picture(self, name, width=None):
        """content type and data for core.pictures"""
        answer = await self.image(name, width)
        return answer["type"], base64.b64decode(answer["data"])

    async def get_live(self, name, offer):
        async def call():
            answer, talk = await self.live(name, _text(offer))
            return {"answer": answer, "talk": talk}

        return await self._reply(("live", name, hash(offer)), call)

    async def _reply(self, key, call):
        """The result of call as JSON as soon as it is known"""

        async def build():
            try:
                return dumps(await call())
            except (pictures.PictureError, ValueError) as err:
                return dumps({"error": str(err)})

        return await self._answers.get(key, build, GET_WAIT)

    async def get_picture(self, name, width):
        width = min(int(width), MAX_WIDTH) if width else None

        async def call():
            return {"image": data_uri(*await pictures.get(self.name, name, width))}

        return await self._reply(("picture", name, width), call)

    # --- recordings of the camera -------------------------------------------------------

    async def get_recordings(self, folder):
        """folder: base64url, empty: the first one"""

        async def call():
            return await self.folder_of(_text(folder))

        return await self._reply(("recordings", folder), call)

    async def get_recording_picture(self, url):
        async def call():
            answer = await self.recording_picture(_text(url))
            return {"image": f"data:{answer['type']};base64,{answer['data']}"}

        return await self._reply(("recording_picture", url), call)

    async def get_play(self, id, start, offer):
        """offer empty: only the length, or the picture"""

        async def call():
            if not offer:
                return await self.recording(_text(id))
            return {"answer": await self.play(_text(id), start, _text(offer))}

        return await self._reply(("play", id, start, hash(offer)), call)

    # --- stored pictures ---------------------------------------------------------------

    def event(self, readings):
        """readings: {name: value}, what just happened"""
        wanted = getattr(self.module, "_attr_save_pictures_on", "") or ""
        wanted = [name for name in re.split(r"[\s,]+", wanted) if name]
        for name in wanted:
            if name in readings and readings[name] not in ("off", ""):
                self.save(name)
                return

    def save(self, cause):
        if self._saving is None or self._saving.done():
            self._saving = self.module.create_async_task(self._save(cause))

    async def _save(self, cause):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        saved = []
        for number, picture in enumerate(self.saved_names()[:SAVED_CAMERAS]):
            try:
                answer = await self.image(picture, small=SMALL_WIDTH)
            except pictures.PictureError as err:
                self.logger.warning(f"No picture of {self.name}: {err}")
                continue
            suffix = SUFFIXES.get(answer["type"].split(";")[0])
            if suffix is None:
                continue
            extra = f".{number + 1}" if number else ""
            name = f"{stamp}_{cause}{extra}.{suffix}"
            await utils.run_blocking(
                functools.partial(_store, self.folder, name, answer)
            )
            saved.append(name)
        if saved:
            await fhem.readingsSingleUpdate(
                self.module.hash, "last_picture", saved[0], 1
            )

    async def get_saved(self, name, small):
        if not SAVED_NAME.fullmatch(name):
            return dumps({"error": f"{name} doesn't exist"})
        folder = os.path.join(self.folder, SMALL) if small else self.folder
        try:
            data = await utils.run_blocking(
                functools.partial(_read, os.path.join(folder, name))
            )
        except OSError:
            return dumps({"error": f"{name} doesn't exist"})
        return dumps({"image": data_uri(TYPES[name.rsplit(".", 1)[1]], data)})

    async def status(self):
        wanted = getattr(self.module, "_attr_save_pictures_on", "") or ""
        return dumps(
            {
                "lang": await page_language(self.module.hash, ""),
                "pictures": self.pictures(),
                "triggers": self.triggers(),
                "save_on": [name for name in re.split(r"[\s,]+", wanted) if name],
                "keep": KEEP,
                "renew": self.renew,
                "port": self.port,
                "recordings": self.recordings,
                "saved": await utils.run_blocking(
                    functools.partial(_saved, self.folder)
                ),
            }
        )


def _text(data):
    """base64url without = at the end"""
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode()


def picture_folder(module, name):
    name = re.sub(r"[^A-Za-z0-9-]", "_", name)
    return os.path.join(os.getcwd(), ".fhempy", module, "pictures", name)


async def forget(folder):
    """The user deleted the device"""
    await utils.run_blocking(
        functools.partial(shutil.rmtree, folder, ignore_errors=True)
    )


def _saved(folder):
    """The newest first"""
    with contextlib.suppress(FileNotFoundError):
        return sorted(filter(SAVED_NAME.fullmatch, os.listdir(folder)), reverse=True)
    return []


def _store(folder, name, answer):
    small = os.path.join(folder, SMALL)
    os.makedirs(small, mode=0o700, exist_ok=True)
    for path, key in ((small, "small"), (folder, "data")):
        with open(os.path.join(path, name), "wb") as f:
            f.write(base64.b64decode(answer[key]))
    for old in _saved(folder)[KEEP:]:
        for path in (small, folder):
            with contextlib.suppress(FileNotFoundError):
                os.remove(os.path.join(path, old))


def _read(path):
    with open(path, "rb") as f:
        return f.read()
