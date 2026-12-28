"""Defines a FHEM device again for another module, used by autodiscovery and
doctor (old FHEM module -> fhempy) and by modules for the way back."""

import functools
import importlib

from .. import fhem, utils


def replace_cmd(old, legacy_type, definition, release=""):
    """Perl code which removes the device old of the old module and defines
    it again with the same name: definition is everything after the name.
    release: Perl code of the module which ends what the old device ($h)
    still has open, run once it's gone. Returns an error or ''.

    There is no DELETED event as with the delete command: structure,
    readingsGroup and LightScene would drop the device from their
    definition. Attributes and readings stay. The attributes are set before
    the define, so the module finds them, and once more with the attr command
    because FHEM prepares some of them (userReadings, event-on-...). The new
    module isn't asked about each one (it isn't loaded yet, FHEM would freeze
    for seconds per attribute). If the define fails, the old device is
    defined again."""
    return (
        f"my $o = {fhem.perlString(old)};; "
        f"my $t = {fhem.perlString(legacy_type)};; "
        f"my $def = {fhem.perlString(definition)};; "
        "my $h = $main::defs{$o};; "
        'return "$o is no $t device (anymore)" '
        "if (!$h || ($h->{TYPE} // '') ne $t);; "
        "my %attrs = %{$main::attr{$o} // {}};; "
        "my $r = CallFn($o, 'UndefFn', $h, $o);; return $r if ($r);; "
        "RemoveInternalTimer($h);; removeFromNtfyHash($o);; "
        "delete $main::defs{$o};; delete $main::attr{$o};; "
        f"{release} "
        "my $set = sub { my ($d, $io) = @_;; "
        "my %n = map { $_ => $attrs{$_} } "
        "grep { $io || $_ ne 'IODev' } keys %attrs;; "
        "$main::attr{$o} = { %n };; "
        'my $e = CommandDefine(undef, "$o $d");; return $e if ($e);; '
        "my $x = $main::defs{$o};; "
        "$x->{READINGS}{$_} //= $h->{READINGS}{$_} "
        "foreach (keys %{$h->{READINGS} // {}});; "
        "local $main::modules{$x->{TYPE}}{AttrFn} = undef;; "
        "foreach my $k (sort { ($b eq 'userattr') <=> ($a eq 'userattr') "
        "|| $a cmp $b } keys %n) { "
        'CommandAttr(undef, "-silent $o $k $n{$k}");; '
        "$main::attr{$o}{$k} = $n{$k};; "
        "} return '';; };; "
        "$r = $set->($def, 0);; return '' if (!$r);; "
        "my $e = $set->(join(' ', $t, grep { defined } $h->{DEF}), 1);; "
        'return $e ? "$r, $o could not be restored: $e" : $r;;'
    )


async def _module_discovery(module):
    """discovery.py of the module, None if it has none"""
    try:
        return await utils.run_blocking(
            functools.partial(importlib.import_module, f"fhempy.lib.{module}.discovery")
        )
    except ImportError:
        return None


async def switch_over(hash, old, legacy_type, value, definition, logger):
    """Switches the device old from the old FHEM module to the fhempy module
    in definition ("fhempy <module> ..."), it keeps its name, attributes and
    readings. value: what identifies the device in the old module. Returns an
    error or ''."""
    module = definition.split()[1]
    # imported before: nothing of the old module may run between the switch
    # over and its cleanup
    discovery = await _module_discovery(module)
    release = getattr(discovery, "release_cmd", None)
    ret = await fhem.sendCommandHash(
        hash,
        replace_cmd(
            old, legacy_type, definition, release() if release is not None else ""
        ),
    )
    if ret:
        return str(ret)
    logger.info(f"{old}: switched over from {legacy_type} to {module}")
    # the module cleans up what is left of the old module
    cleanup = getattr(discovery, "replaced_cmd", None)
    if cleanup is not None:
        ret = await fhem.sendCommandHash(hash, cleanup(old, value))
        if ret:
            logger.warning(f"Cleanup after switching over {old}: {ret}")
    return ""
