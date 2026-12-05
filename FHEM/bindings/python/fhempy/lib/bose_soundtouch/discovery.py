"""Finds Bose SoundTouch speakers (mDNS _soundtouch._tcp) for autodiscovery
and for speakers whose IP address changed."""

import asyncio
import logging
import socket

import aiohttp

from . import api

SERVICE_TYPE = "_soundtouch._tcp.local."
logger = logging.getLogger(__name__)


async def _browse(wait):
    from zeroconf import ServiceStateChange
    from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo

    from ..core.zeroconf import zeroconf

    azc = zeroconf.get_instance(logger).get_async_zeroconf()
    names = set()

    def changed(zeroconf, service_type, name, state_change):
        if state_change is not ServiceStateChange.Removed:
            names.add(name)

    browser = AsyncServiceBrowser(azc.zeroconf, [SERVICE_TYPE], handlers=[changed])
    try:
        await asyncio.sleep(wait)
    finally:
        await browser.async_cancel()

    hosts = set()
    for name in names:
        info = AsyncServiceInfo(SERVICE_TYPE, name)
        if await info.async_request(azc.zeroconf, 3000):
            for address in info.addresses:
                if len(address) == 4:
                    hosts.add(socket.inet_ntoa(address))
    return hosts


async def find_speakers(wait=3.0, session=None):
    """dict device_id -> info (with ip) of all speakers which answer"""
    try:
        hosts = await _browse(wait)
    except Exception:
        logger.debug("mDNS search for SoundTouch speakers failed", exc_info=True)
        return {}
    own = session is None
    if own:
        session = aiohttp.ClientSession()
    speakers = {}
    try:

        async def info(host):
            try:
                found = await api.SoundTouchClient(session, host).info()
            except api.SoundTouchError:
                return
            found["ip"] = host
            if found["device_id"]:
                speakers[found["device_id"].upper()] = found

        await asyncio.gather(*(info(host) for host in hosts))
    finally:
        if own:
            await session.close()
    return speakers


async def search(ctx):
    for device_id, info in (await find_speakers()).items():
        ctx.found(
            ip=info["ip"],
            device_id=device_id,
            title=info["name"] or "SoundTouch",
            model=info["type"] or "Bose SoundTouch",
        )
