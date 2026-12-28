"""Finds Bose SoundTouch speakers (mDNS _soundtouch._tcp) for autodiscovery
and for speakers whose IP address changed."""

import asyncio
import logging
import socket

import aiohttp

from .. import fhem
from . import api, progress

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


async def find_speakers(wait=3.0, session=None, known=()):
    """dict device_id -> info (with ip) of all speakers which answer.
    known: IP addresses to ask in addition to the mDNS search"""
    try:
        hosts = await _browse(wait)
    except Exception:
        logger.debug("mDNS search for SoundTouch speakers failed", exc_info=True)
        hosts = set()
    hosts.update(known)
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


def bosest_ips_cmd():
    """Perl code which returns the IP addresses of the BOSEST speakers"""
    return (
        "join(' ', grep { /^\\d+\\.\\d+\\.\\d+\\.\\d+$/ } "
        "map { ReadingsVal($_, 'IP', '') } "
        "grep { ($main::defs{$_}{TYPE} // '') eq 'BOSEST' } keys %main::defs)"
    )


async def bosest_ips(hash):
    """BOSEST finds speakers in other networks with its attribute staticIPs,
    mDNS doesn't: they should be offered for the switch over as well"""
    if hash is None:
        return []
    return str(await fhem.sendCommandHash(hash, bosest_ips_cmd()) or "").split()


async def search(ctx):
    known = await bosest_ips(ctx.hash)
    async with aiohttp.ClientSession() as session:
        speakers = await find_speakers(session=session, known=known)
        for device_id, info in speakers.items():
            ctx.found(
                ip=info["ip"],
                device_id=device_id,
                title=info["name"] or "SoundTouch",
                model=info["type"] or "Bose SoundTouch",
                hint=await hint_for(session, info),
            )


def release_cmd():
    """Perl code run after a BOSEST speaker ($h) was removed: BOSEST leaves its
    websocket open, so it would go on reporting events under the name of the
    new device (and speak channels, start groups...)."""
    return (
        "eval { Mojo::IOLoop->remove($h->{helper}{mojoping}) "
        "if ($h->{helper}{mojoping});; "
        # closes its connections when it's destroyed, BOSEST reports that once
        # more: without userReadings, FHEM would log a stack trace for them
        "delete $h->{'.userReadings'};; "
        "delete $h->{helper}{useragent};; };; "
    )


def replaced_cmd(old_name, device_id):
    """Perl code run after a BOSEST speaker was switched over: the BOSEST
    main device must not define the speaker again (attribute
    ignoreDeviceIDs), without BOSEST speakers left it is deleted. Remembers
    what set back_to_bosest needs."""
    return (
        f"{progress.remember_cmd(device_id)}"
        f"my $id = {fhem.perlString(device_id)};; "
        "foreach my $d (sort keys %main::defs) { "
        "next if (($main::defs{$d}{TYPE} // '') ne 'BOSEST');; "
        "next if (($main::defs{$d}{DEVICEID} // '0') ne '0');; "
        "if (grep { ($main::defs{$_}{TYPE} // '') eq 'BOSEST' && "
        "($main::defs{$_}{DEVICEID} // '0') ne '0' } keys %main::defs) { "
        "my $ig = AttrVal($d, 'ignoreDeviceIDs', '');; "
        "next if (index($ig, $id) >= 0);; "
        # BOSEST reads it from the main device, but only speakers have it
        "addToDevAttrList($d, 'ignoreDeviceIDs');; "
        "my $e = CommandAttr(undef, \"$d ignoreDeviceIDs \" . join(',', "
        "grep { $_ ne '' } (split(',', $ig), $id)));; return $e if ($e);; "
        "} else { "
        f"{progress.remember_main_cmd()}"
        "CommandDelete(undef, $d);; } "
        "} return '';;"
    )
