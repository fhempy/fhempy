import asyncio
import socket

import ifaddr
from zeroconf import InterfaceChoice
from zeroconf.asyncio import AsyncServiceInfo, AsyncZeroconf

# net_device_flags from linux/if.h
IFF_LOOPBACK = 0x8
IFF_POINTOPOINT = 0x10
IFF_MULTICAST = 0x1000


def _interface_flags(name):
    # alias labels like eth0:1 belong to eth0
    name = name.split(":")[0]
    try:
        with open(f"/sys/class/net/{name}/flags", encoding="ascii") as f:
            return int(f.read().strip(), 16)
    except (OSError, ValueError):
        return None


def _skip_interface(flags):
    if flags is None or flags & IFF_LOOPBACK:
        return False
    # tunnels like WireGuard are point to point and/or without multicast,
    # mDNS can't work there and sending fails (e.g. ENOKEY without peer)
    return bool(flags & IFF_POINTOPOINT) or not flags & IFF_MULTICAST


def mdns_interfaces(logger=None):
    """IPv4 addresses zeroconf should use: all, except tunnel interfaces."""
    try:
        adapters = ifaddr.get_adapters()
    except Exception:
        return InterfaceChoice.All
    addresses = []
    skipped = []
    for adapter in adapters:
        ips = [ip.ip for ip in adapter.ips if ip.is_IPv4]
        if not ips:
            continue
        if _skip_interface(_interface_flags(adapter.name)):
            skipped.append(adapter.name)
            continue
        addresses.extend(ips)
    addresses = list(dict.fromkeys(addresses))
    if not addresses:
        return InterfaceChoice.All
    if skipped and logger:
        logger.debug("zeroconf: skip tunnel interfaces " + ", ".join(skipped))
    return addresses


class zeroconf:
    instance: "zeroconf" = None

    @staticmethod
    def get_instance(logger) -> "zeroconf":
        if zeroconf.instance is None:
            zeroconf.instance = zeroconf(logger)
        return zeroconf.instance

    def __init__(self, logger):
        self.logger = logger
        self.loop = asyncio.get_event_loop()
        self.async_zeroconf = self._create()
        self.zeroconf = self.async_zeroconf.zeroconf

    def _create(self):
        return AsyncZeroconf(interfaces=mdns_interfaces(self.logger))

    async def register_service(self, type, name, port, properties):
        # name resolution can take seconds (DNS timeout), not in the loop
        hostname = socket.gethostname()
        local_ip = await asyncio.to_thread(socket.gethostbyname, hostname)
        info = AsyncServiceInfo(
            type + "._tcp.local.",
            name + "." + type + "._tcp.local.",
            addresses=[socket.inet_aton(local_ip)],
            port=port,
            properties=properties,
            server=hostname + ".local.",
        )
        await self.async_zeroconf.async_register_service(info)
        return info

    async def unregister_service(self, info):
        await self.async_zeroconf.async_unregister_service(info)

    def _ensure_running(self):
        # a library might have closed the shared instance (e.g. pychromecast
        # CastBrowser.stop_discovery), start a new one instead of a dead one
        if self.zeroconf.done:
            self.logger.info("zeroconf was closed, start it again")
            self.async_zeroconf = self._create()
            self.zeroconf = self.async_zeroconf.zeroconf

    def get_zeroconf(self):
        self._ensure_running()
        return self.zeroconf

    def get_async_zeroconf(self):
        self._ensure_running()
        return self.async_zeroconf

    async def stop(self):
        await self.async_zeroconf.async_close()
