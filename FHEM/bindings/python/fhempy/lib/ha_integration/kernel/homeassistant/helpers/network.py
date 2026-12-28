"""Address of Home Assistant's web server: there is none."""

from homeassistant.exceptions import HomeAssistantError


class NoURLAvailableError(HomeAssistantError):
    """An URL to the Home Assistant instance is not available."""


def is_internal_request(hass):
    return False


def is_cloud_connection(hass):
    return False


def is_hass_url(hass, url):
    return False


def get_supervisor_network_url(hass, *, allow_ssl=False):
    return None


def get_url(hass, **kwargs):
    raise NoURLAvailableError
