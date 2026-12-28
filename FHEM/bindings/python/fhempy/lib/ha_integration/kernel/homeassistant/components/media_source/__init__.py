"""Media library of Home Assistant, there is none."""

from dataclasses import dataclass

from homeassistant.components.media_player import BrowseMedia
from homeassistant.exceptions import HomeAssistantError

URI_SCHEME = "media-source://"


class MediaSourceError(HomeAssistantError):
    """Base class of the errors."""


class Unresolvable(MediaSourceError):
    """The media library doesn't have it."""


class BrowseMediaSource(BrowseMedia):
    """Folder of the library."""


@dataclass(slots=True)
class PlayMedia:
    """Address of a file."""

    url: str
    mime_type: str


@dataclass(slots=True)
class MediaSourceItem:
    """File of the library."""

    hass: object
    domain: str | None
    identifier: str
    target_media_player: str | None


class MediaSource:
    """Base class of the libraries of integrations."""

    name = None

    def __init__(self, domain):
        self.domain = domain


def is_media_source_id(media_content_id):
    return str(media_content_id).startswith(URI_SCHEME)


async def async_browse_media(hass, media_content_id, **kwargs):
    raise MediaSourceError("fhempy has no media library")


async def async_resolve_media(hass, media_content_id, target_media_player=None):
    raise Unresolvable("fhempy has no media library")


async def async_get_media_image(hass, media_content_id):
    raise Unresolvable("fhempy has no media library")


async def async_setup(hass, config):
    return True
