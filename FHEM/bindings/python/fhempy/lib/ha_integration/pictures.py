"""Pictures of a device: its cameras and images (e.g. the map of a robot)."""

from ..core import live, pictures
from ..core.device_pictures import KEEP, READING, DevicePictures, forget, picture_folder
from . import process

__all__ = ["KEEP", "READING", "Pictures", "folder", "forget"]

TRIGGER_CLASSES = {"motion", "occupancy", "sound", "presence", "tamper"}
# supported_features of a camera
STREAM = 2


def has_stream(entity):
    features = int(entity.attributes.get("supported_features") or 0)
    return entity.domain == "camera" and bool(features & STREAM)


def folder(domain, key):
    return picture_folder("ha", f"{domain}_{key}")


class Pictures(DevicePictures):
    """Pictures of one Device of ha_integration.py"""

    def __init__(self, device):
        super().__init__(device.module, folder(device.domain, device.key))
        self.device = device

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

    def saved_names(self):
        entities = self._entities()
        cameras = [e for e in entities if e.domain == "camera" and e.available]
        return [entity.name for entity in cameras or entities]

    def attributes(self):
        if not any(e.domain == "camera" for e in self._entities()):
            return None
        return {
            "save_pictures_on": {
                "default": "",
                "help": "Readings, comma separated, e.g. motion,person: "
                "a picture is stored when one of them changes to on. "
                f"The last {KEEP} pictures are kept.",
            }
        }

    # --- current picture --------------------------------------------------------------

    def _entity(self, name):
        entities = self._by_name()
        entity = entities.get(name) if name else next(iter(entities.values()), None)
        if entity is None:
            raise pictures.PictureError(f"{self.name} has no picture {name}")
        return entity

    async def image(self, name, width=None, small=None):
        params = {"small": small} if small else {"width": width}
        return await self._request(self._entity(name), **params)

    async def live(self, name, offer):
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

    async def _request(self, entity, cmd="picture", **params):
        try:
            return await self.device.request(cmd, entity_id=entity.entity_id, **params)
        except process.RequestError as err:
            raise pictures.PictureError(str(err)) from None
