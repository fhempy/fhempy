"""Pictures of a device: its cameras and images (e.g. the map of a robot).

They are only fetched while somebody looks at them. With the attribute
save_pictures_on the pictures at an event (motion, doorbell) are stored in
.fhempy/ha/pictures, the last ones are kept.
"""

import asyncio
import base64
import contextlib
import functools
import os
import re
import shutil
import time

from .. import fhem, utils
from ..core import live, page_answers, pictures
from ..home_organizer.home_organizer import dumps, page_language
from . import process

READING = "pictures"
# folder of the small versions for the list
SMALL = "small"
KEEP = 20
# a doorbell with two lenses has two cameras, more are the same in other sizes
SAVED_CAMERAS = 2
MAX_WIDTH = 4000
SMALL_WIDTH = 240
TRIGGER_CLASSES = {"motion", "occupancy", "sound", "presence", "tamper"}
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


# supported_features of a camera
STREAM = 2


def has_stream(entity):
    features = int(entity.attributes.get("supported_features") or 0)
    return entity.domain == "camera" and bool(features & STREAM)


def data_uri(content_type, data):
    return f"data:{content_type};base64,{base64.b64encode(data).decode()}"


class Pictures:
    """Pictures of one Device of ha_integration.py"""

    def __init__(self, device):
        self.device = device
        self.module = device.module
        self._answers = page_answers.PageAnswers(self.module)
        self._offered = None
        self._saving = None

    @property
    def name(self):
        return self.device.name

    # --- which pictures there are ---------------------------------------------------

    def _entities(self):
        entry = self.device.entry
        if entry is None:
            return []
        entities = entry["device"].entities.values()
        order = {"camera": 0, "image": 1}
        found = [e for e in entities if e.domain in order and e.state is not None]
        return sorted(found, key=lambda e: (order[e.domain], e.name))

    def _by_name(self):
        return {e.name: e for e in self._entities()}

    def pictures(self):
        """for core.pictures"""
        return {
            name: {
                "label": entity.info.get("label") or "",
                "camera": entity.domain == "camera",
                "live": has_stream(entity),
            }
            for name, entity in self._by_name().items()
        }

    def triggers(self):
        """{reading: label} of the events which can store a picture"""
        entry = self.device.entry
        if entry is None or not any(e.domain == "camera" for e in self._entities()):
            return {}
        result = {}
        for entity in entry["device"].entities.values():
            if entity.domain == "event" or (
                entity.domain == "binary_sensor" and self._is_detection(entity)
            ):
                label = entity.info.get("label") or entity.name.replace("_", " ")
                result[entity.name] = label
        return dict(sorted(result.items()))

    @staticmethod
    def _is_detection(entity):
        """Cameras have own sensors for what they saw, e.g. a person, without
        a class. Those of the category diagnostic are about the camera."""
        if entity.info.get("category"):
            return False
        device_class = entity.attributes.get("device_class")
        return device_class is None or device_class in TRIGGER_CLASSES

    async def update(self):
        """The entities of the device may have changed"""
        offered = self.name, self.pictures()
        if offered == self._offered:
            return
        self._offered = offered
        if not offered[1]:
            await pictures.withdraw(self)
            return
        await self.module.set_get_config(self.get_config())
        if any(e.domain == "camera" for e in self._entities()):
            await self.module.set_attr_config(
                {
                    "save_pictures_on": {
                        "default": "",
                        "help": "Readings, comma separated, e.g. motion,person: "
                        "a picture is stored when one of them changes to on. "
                        f"The last {KEEP} pictures are kept.",
                    }
                }
            )
        await pictures.offer(self)

    async def stop(self):
        await pictures.withdraw(self)
        self._offered = None

    @staticmethod
    def get_config():
        return {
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

    # --- current picture --------------------------------------------------------------

    def _entity(self, name):
        entities = self._by_name()
        entity = entities.get(name) if name else next(iter(entities.values()), None)
        if entity is None:
            raise pictures.PictureError(f"{self.name} has no picture {name}")
        return entity

    async def picture(self, name, width=None):
        """content type and data for core.pictures"""
        answer = await self._request(self._entity(name), width=width)
        return answer["type"], base64.b64decode(answer["data"])

    async def live(self, name, offer):
        """SDP answer and if the camera has a speaker, for core.pictures"""
        entity = self._entity(name)
        if not has_stream(entity):
            raise pictures.PictureError(f"{self.name} has no live picture")
        found = await self._request(entity, "live", offer=offer)
        if "answer" in found:
            return found["answer"], found["talk"]
        key = f"{self.device.domain} {self.device.key} {entity.name}"
        try:
            return await live.answer(
                self.device.logger, key, found["source"], offer, found["ffmpeg"]
            )
        except (live.LiveError, OSError, RuntimeError, TimeoutError) as err:
            text = str(err).replace(found["source"], "the stream")
            raise pictures.PictureError(text or "The camera didn't answer") from None

    async def get_live(self, name, offer):
        async def build():
            try:
                sdp = base64.urlsafe_b64decode(offer + "=" * (-len(offer) % 4))
                answer, talk = await self.live(name, sdp.decode())
            except (pictures.PictureError, ValueError) as err:
                return dumps({"error": str(err)})
            return dumps({"answer": answer, "talk": talk})

        return await self._answers.get(("live", name, offer), build, GET_WAIT)

    async def _request(self, entity, cmd="picture", **params):
        try:
            return await self.device.request(cmd, entity_id=entity.entity_id, **params)
        except process.RequestError as err:
            raise pictures.PictureError(str(err)) from None

    async def get_picture(self, name, width):
        width = min(int(width), MAX_WIDTH) if width else None

        async def build():
            try:
                image = await pictures.get(self.name, name, width)
            except pictures.PictureError as err:
                return dumps({"error": str(err)})
            return dumps({"image": data_uri(*image)})

        return await self._answers.get(("picture", name, width), build, GET_WAIT)

    # --- stored pictures ---------------------------------------------------------------

    @property
    def folder(self):
        return picture_folder(self.device.domain, self.device.key)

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
        cameras = [e for e in self._entities() if e.domain == "camera" and e.available]
        cameras = cameras or self._entities()
        stamp = time.strftime("%Y%m%d-%H%M%S")
        saved = []
        for number, entity in enumerate(cameras[:SAVED_CAMERAS]):
            try:
                answer = await self._request(entity, small=SMALL_WIDTH)
            except pictures.PictureError as err:
                self.device.logger.warning(f"No picture of {self.name}: {err}")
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
                "saved": await utils.run_blocking(
                    functools.partial(_saved, self.folder)
                ),
            }
        )


def picture_folder(domain, key):
    name = re.sub(r"[^A-Za-z0-9-]", "_", f"{domain}_{key}")
    return os.path.join(os.getcwd(), ".fhempy", "ha", "pictures", name)


async def forget(domain, key):
    """The user deleted the device"""
    folder = picture_folder(domain, key)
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
