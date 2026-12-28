"""Messages in Home Assistant's sidebar, here they go to the log file."""

import logging

from homeassistant.core import callback

DOMAIN = "persistent_notification"
_LOGGER = logging.getLogger(__name__)


@callback
def async_create(hass, message, title=None, notification_id=None):
    _LOGGER.warning("%s: %s", title or "Message", message)


def create(hass, message, title=None, notification_id=None):
    async_create(hass, message, title, notification_id)


@callback
def async_dismiss(hass, notification_id):
    """Nothing to remove."""


async def async_setup(hass, config):
    return True
