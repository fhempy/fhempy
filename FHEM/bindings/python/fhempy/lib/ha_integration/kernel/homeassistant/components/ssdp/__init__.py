"""Devices which announce themselves in the network (SSDP, UPnP). Many
integrations ask here for the address of their device at every start.

The search itself is the original one of Home Assistant (scanner.py). Left out: the
server which announces Home Assistant, and new setup dialogs for found devices,
autodiscovery of fhempy does this.
"""

from functools import partial
from pkgutil import extend_path

__path__ = extend_path(__path__, __name__)

from homeassistant.core import HassJob  # noqa: E402
from homeassistant.util.logging import catch_log_exception  # noqa: E402

from .const import DOMAIN, SSDP_SCANNER  # noqa: E402
from .scanner import IntegrationMatchers, Scanner, SsdpChange  # noqa: E402, F401

ATTR_SSDP_BOOTID = "BOOTID.UPNP.ORG"
ATTR_SSDP_NEXTBOOTID = "NEXTBOOTID.UPNP.ORG"


def _scanner(hass):
    return hass.data[DOMAIN][SSDP_SCANNER]


def _format_err(name, *args):
    return f"Exception in SSDP callback {name}: {args}"


async def async_register_callback(hass, callback, match_dict=None):
    """Also called for the devices which are known already. Returns the function
    which ends it."""
    job = HassJob(
        catch_log_exception(callback, partial(_format_err, str(callback))),
        f"ssdp callback {match_dict}",
    )
    return await _scanner(hass).async_register_callback(job, match_dict)


async def async_get_discovery_info_by_st(hass, st):
    return await _scanner(hass).async_get_discovery_info_by_st(st)


async def async_get_discovery_info_by_udn(hass, udn):
    return await _scanner(hass).async_get_discovery_info_by_udn(udn)


async def async_get_discovery_info_by_udn_st(hass, udn, st):
    return await _scanner(hass).async_get_discovery_info_by_udn_st(udn, st)


async def async_setup(hass, config):
    matchers = IntegrationMatchers()
    matchers.async_setup({})
    scanner = Scanner(hass, matchers)
    hass.data[DOMAIN] = {SSDP_SCANNER: scanner}
    await scanner.async_start()
    return True
