"""Functions Home Assistant tries out, all of them are off."""

from homeassistant.core import callback

EventLabsUpdatedData = dict


@callback
def async_is_preview_feature_enabled(hass, domain, preview_feature):
    return False


@callback
def async_listen(hass, domain, preview_feature, listener):
    return lambda: None


@callback
def async_subscribe_preview_feature(hass, domain, preview_feature, listener):
    return lambda: None


async def async_setup(hass, config):
    return True
