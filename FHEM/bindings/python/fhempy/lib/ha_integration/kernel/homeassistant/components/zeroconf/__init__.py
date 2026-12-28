"""Search in the network, autodiscovery does this in fhempy."""

from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

__all__ = ["ZeroconfServiceInfo"]


async def async_setup(hass, config):
    return True
