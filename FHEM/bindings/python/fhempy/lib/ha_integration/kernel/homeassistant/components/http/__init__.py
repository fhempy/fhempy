"""Home Assistant's web server: views are accepted, but nothing is served.

hass.http is an instance of HomeAssistantHTTP (see host.py). fhempy never opens
a port for integrations.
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
    """Forgets everything integrations register."""

    def register_view(self, view):
        """Not served."""

    async def async_register_static_paths(self, configs):
        """Not served."""


async def async_setup(hass, config):
    return True
