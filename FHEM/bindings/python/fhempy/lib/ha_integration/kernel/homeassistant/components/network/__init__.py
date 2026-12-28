"""Addresses of this computer."""

import socket
from ipaddress import IPv4Address

MDNS_TARGET_IP = "224.0.0.251"
PUBLIC_TARGET_IP = "8.8.8.8"


def _source_ip(target_ip):
    # connecting a UDP socket sends nothing, it only asks for the route
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect((target_ip, 1))
            return sock.getsockname()[0]
        except OSError:
            return "127.0.0.1"


async def async_get_source_ip(hass, target_ip=PUBLIC_TARGET_IP):
    return _source_ip(target_ip)


async def async_get_adapters(hass):
    address = {"address": _source_ip(PUBLIC_TARGET_IP), "network_prefix": 24}
    return [
        {
            "name": "default",
            "index": 0,
            "enabled": True,
            "auto": True,
            "default": True,
            "ipv4": [address],
            "ipv6": [],
        }
    ]


async def async_get_enabled_source_ips(hass):
    return [IPv4Address(_source_ip(PUBLIC_TARGET_IP))]


async def async_get_announce_addresses(hass):
    return [_source_ip(PUBLIC_TARGET_IP)]


async def async_get_ipv4_broadcast_addresses(hass):
    return {IPv4Address("255.255.255.255")}


def async_only_default_interface_enabled(adapters):
    return True


async def async_setup(hass, config):
    return True
