"""Defines the getting started checklist once on a new installation (the
local fhempy without any fhempy device yet). Existing installations don't get
it, deleting it is respected."""

import asyncio

from .. import fhem

KEY = "fhempy_getting_started_defined"
NAME = "fhempy_start"
# fhempy defines the autodiscovery itself on the first start
OWN_TYPES = "autodiscovery|discover_mdns|discover_ble|discover_upnp|getting_started"
# FHEM might still define the devices of fhem.cfg
DELAY = 60


def define_command():
    return (
        f'my ($e, $v) = getKeyValue("{KEY}");; return "" if ($v);; '
        f'setKeyValue("{KEY}", 1);; '
        "my @d = grep { ($main::defs{$_}{FHEMPYTYPE} // '') ne '' && "
        f"($main::defs{{$_}}{{FHEMPYTYPE}} // '') !~ /^({OWN_TYPES})$/ }} "
        "keys %main::defs;; "
        'return "" if (@d || defined($main::defs{"' + NAME + '"}));; '
        f'CommandDefine(undef, "{NAME} fhempy getting_started") // "defined"'
    )


async def define_once(logger):
    await asyncio.sleep(DELAY)
    try:
        ret = await fhem.sendCommandName(NAME, define_command())
        if ret == "defined":
            logger.info(f"Defined {NAME}, the getting started checklist")
        elif ret:
            logger.error(f"Failed to define {NAME}: {ret}")
    except Exception:
        logger.exception(f"Failed to define {NAME}")
