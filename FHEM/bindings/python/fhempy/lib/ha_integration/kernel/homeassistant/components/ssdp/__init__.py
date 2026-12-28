"""Search in the network, autodiscovery does this in fhempy."""

from enum import Enum, auto

ATTR_SSDP_BOOTID = "BOOTID.UPNP.ORG"
ATTR_SSDP_NEXTBOOTID = "NEXTBOOTID.UPNP.ORG"


class SsdpChange(Enum):
    """What happened to a device."""

    ALIVE = auto()
    BYEBYE = auto()
    UPDATE = auto()


async def async_register_callback(hass, callback, match_dict=None):
    """Nothing is found, returns the function which stops the search."""
    return lambda: None


async def async_get_discovery_info_by_st(hass, st):
    return []


async def async_get_discovery_info_by_udn(hass, udn):
    return []


async def async_get_discovery_info_by_udn_st(hass, udn, st):
    return None


async def async_setup(hass, config):
    return True
