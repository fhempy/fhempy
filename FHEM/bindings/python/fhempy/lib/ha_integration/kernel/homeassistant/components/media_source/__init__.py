"""Media library of Home Assistant: there is none of its own, media.py of fhempy
opens the ones of the integrations."""

from dataclasses import dataclass

from homeassistant.components.media_player import BrowseMedia
from homeassistant.exceptions import HomeAssistantError

URI_SCHEME = "media-source://"
NO_LIBRARY = "fhempy has no media library"


class MediaSourceError(HomeAssistantError):
    """Base class of the errors."""


class Unresolvable(MediaSourceError):
    """The media library doesn't have it."""


class BrowseMediaSource(BrowseMedia):
    """Folder or file of the library."""

    def __init__(self, *, domain, identifier, **kwargs):
        content_id = f"{URI_SCHEME}{domain}"
        if identifier:
            content_id += f"/{identifier}"
        super().__init__(media_content_id=content_id, **kwargs)
        self.domain = domain
        self.identifier = identifier


@dataclass(slots=True)
class PlayMedia:
    """Address of a file."""

    url: str
    mime_type: str
    path: object = None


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
    raise MediaSourceError(NO_LIBRARY)


async def async_resolve_media(hass, media_content_id, target_media_player=None):
    raise Unresolvable(NO_LIBRARY)


async def async_get_media_image(hass, media_content_id):
    raise Unresolvable(NO_LIBRARY)


async def async_setup(hass, config):
    return True
