"""What autodiscovery of fhempy found, as Home Assistant tells it the integrations."""

import asyncio
from ipaddress import ip_address
import time

# Bluetooth devices repeat their advertisement, some only every few seconds
BLUETOOTH_WAIT = 30


async def service_info(hass, source, data):
    if source == "bluetooth":
        return await _bluetooth(hass, data["address"])
    if source == "dhcp":
        from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

        return DhcpServiceInfo(**data)
    if source == "ssdp":
        return _ssdp(data)
    from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

    addresses = [ip_address(address) for address in data["addresses"]]
    return ZeroconfServiceInfo(
        ip_address=addresses[0],
        ip_addresses=addresses,
        **{k: data[k] for k in ("port", "hostname", "type", "name", "properties")},
    )


def _ssdp(data):
    from homeassistant.helpers.service_info.ssdp import SsdpServiceInfo

    headers = data["headers"]
    udn = headers["usn"].split("::")[0]
    location = headers.get("location")
    return SsdpServiceInfo(
        ssdp_usn=headers["usn"],
        ssdp_st=headers.get("st") or headers.get("nt", ""),
        ssdp_nt=headers.get("nt"),
        ssdp_udn=udn,
        ssdp_ext=headers.get("ext"),
        ssdp_server=headers.get("server"),
        ssdp_location=location,
        ssdp_all_locations={location} if location else set(),
        ssdp_headers=headers,
        upnp={"UDN": udn, **data["upnp"]},
    )


async def _bluetooth(hass, address):
    from homeassistant.components import bluetooth

    end = time.monotonic() + BLUETOOTH_WAIT
    while True:
        info = bluetooth.async_last_service_info(hass, address, connectable=False)
        if info is not None:
            return info
        if time.monotonic() > end:
            raise RuntimeError("The device doesn't send anything at the moment")
        await asyncio.sleep(1)
