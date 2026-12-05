"""Finds Bose SoundTouch speakers (mDNS _soundtouch._tcp) for autodiscovery
and for speakers whose IP address changed."""

import asyncio
import logging
import socket

import aiohttp

from .. import fhem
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


HINT = (
    "fhempy replaces the Bose cloud. The speaker is switched over automatically "
    "and restarts once."
)


async def hint_for(session, info):
    """another cloud replacement like AfterTouch has to be removed first"""
    from . import other_cloud

    marge = info.get("marge_url", "")
    host, port, _ = other_cloud.server_of(marge)
    if not host or host == "streaming.bose.com":
        return HINT
    found = await other_cloud.identify(session, marge, info.get("ip", ""))
    if not other_cloud.blocks(found):
        return HINT
    return (
        f"{other_cloud.summary(found)} controls this speaker now. Create the device, "
        "its page explains how to remove it, then fhempy switches the speaker over."
    )


async def search(ctx):
    async with aiohttp.ClientSession() as session:
        speakers = await find_speakers(session=session)
        for device_id, info in speakers.items():
            ctx.found(
                ip=info["ip"],
                device_id=device_id,
                title=info["name"] or "SoundTouch",
                model=info["type"] or "Bose SoundTouch",
                hint=await hint_for(session, info),
            )


def replaced_cmd(old_name, device_id):
    """Perl code run after a BOSEST speaker was switched over: the BOSEST
    main device must not define the speaker again (attribute
    ignoreDeviceIDs), without BOSEST speakers left it is deleted."""
    return (
        f"my $id = {fhem.perlString(device_id)};; "
        "foreach my $d (sort keys %main::defs) { "
        "next if (($main::defs{$d}{TYPE} // '') ne 'BOSEST');; "
        "next if (($main::defs{$d}{DEVICEID} // '0') ne '0');; "
        "if (grep { ($main::defs{$_}{TYPE} // '') eq 'BOSEST' && "
        "($main::defs{$_}{DEVICEID} // '0') ne '0' } keys %main::defs) { "
        "my $ig = AttrVal($d, 'ignoreDeviceIDs', '');; "
        "next if (index($ig, $id) >= 0);; "
        "CommandAttr(undef, \"$d ignoreDeviceIDs \" . join(',', grep { $_ ne '' } "
        "(split(',', $ig), $id)));; "
        "} else { CommandDelete(undef, $d);; } "
        "} return '';;"
    )
