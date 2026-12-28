"""Messages of devices to Home Assistant's web server, which doesn't exist
here. Only for integrations which also get them in another way (WEB_OPTIONAL in
tools/ha_catalog.py): nothing arrives at this address, they notice it.
"""

import secrets

from homeassistant.core import callback

DOMAIN = "webhook"
SUPPORTED_METHODS = ("GET", "HEAD", "POST", "PUT")
# the device itself
NOWHERE = "http://127.0.0.1"


@callback
def async_register(hass, domain, name, webhook_id, handler, **kwargs):
    """Never called."""


@callback
def async_unregister(hass, webhook_id):
    """Nothing was registered."""


@callback
def async_generate_id():
    return secrets.token_hex(32)


@callback
def async_generate_path(webhook_id):
    return f"/api/webhook/{webhook_id}"


@callback
def async_generate_url(hass, webhook_id, **kwargs):
    return NOWHERE + async_generate_path(webhook_id)


async def async_setup(hass, config):
    return True
