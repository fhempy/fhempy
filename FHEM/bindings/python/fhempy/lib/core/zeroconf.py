import asyncio
import socket

from zeroconf import Zeroconf
from zeroconf.asyncio import AsyncServiceInfo, AsyncZeroconf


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
        self.async_zeroconf = AsyncZeroconf()
        self.zeroconf = self.async_zeroconf.zeroconf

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
            self.async_zeroconf = AsyncZeroconf()
            self.zeroconf = self.async_zeroconf.zeroconf

    def get_zeroconf(self):
        self._ensure_running()
        return self.zeroconf

    def get_async_zeroconf(self):
        self._ensure_running()
        return self.async_zeroconf

    async def stop(self):
        await self.async_zeroconf.async_close()
