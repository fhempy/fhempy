"""Search in the network, autodiscovery does this in fhempy."""

from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

__all__ = ["ZeroconfServiceInfo", "async_get_async_instance", "async_get_instance"]


async def async_get_async_instance(hass):
    """Only for integrations which bring the library along"""
    from zeroconf.asyncio import AsyncZeroconf

    if "zeroconf" not in hass.data:
        hass.data["zeroconf"] = AsyncZeroconf()
        hass.bus.async_listen_once("homeassistant_stop", _close)
    return hass.data["zeroconf"]


async def async_get_instance(hass):
    return (await async_get_async_instance(hass)).zeroconf


async def _close(event):
    from homeassistant.core import async_get_hass

    await async_get_hass().data.pop("zeroconf").async_close()


async def async_setup(hass, config):
    return True
