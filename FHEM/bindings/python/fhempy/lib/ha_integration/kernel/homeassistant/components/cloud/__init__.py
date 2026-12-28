"""Subscription of Nabu Casa, never active here."""

from enum import Enum

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError

DOMAIN = "cloud"


class CloudNotAvailable(HomeAssistantError):
    """There is no cloud."""


class CloudNotConnected(CloudNotAvailable):
    """There is no connection."""


class CloudConnectionState(Enum):
    """State of the connection."""

    CLOUD_CONNECTED = "cloud_connected"
    CLOUD_DISCONNECTED = "cloud_disconnected"


@callback
def async_active_subscription(hass):
    return False


@callback
def async_is_logged_in(hass):
    return False


@callback
def async_is_connected(hass):
    return False


@callback
def async_listen_connection_change(hass, target):
    return lambda: None


async def async_create_cloudhook(hass, webhook_id):
    raise CloudNotAvailable


async def async_get_or_create_cloudhook(hass, webhook_id):
    raise CloudNotAvailable


async def async_delete_cloudhook(hass, webhook_id):
    """Nothing to remove."""


async def async_setup(hass, config):
    return True
