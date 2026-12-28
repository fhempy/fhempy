"""Home Assistant's web server: views are accepted, but only media.py of fhempy
serves them, for this computer.

hass.http is an instance of HomeAssistantHTTP (see ha_host.py). fhempy never opens
a port for integrations which others can reach.
"""

from aiohttp import web

KEY_AUTHENTICATED = web.AppKey("ha_authenticated", bool)
KEY_HASS = web.AppKey("hass", object)
KEY_HASS_USER = "hass_user"


class HomeAssistantView:
    """Base class of the views of integrations."""

    url = None
    extra_urls = []
    requires_auth = True
    cors_allowed = False


class HomeAssistantHTTP:
    """Remembers the views for media.py."""

    def __init__(self):
        self.views = []

    def register_view(self, view):
        # some integrations register the class
        self.views.append(view() if isinstance(view, type) else view)

    async def async_register_static_paths(self, configs):
        """Not served."""


async def async_setup(hass, config):
    return True
