"""ESPs which are already in FHEM as MQTT2_DEVICE. Only FHEM access, no
aioesphomeapi: autodiscovery uses it before the module is installed."""

from .. import fhem

# attributes the user chose for the MQTT device, everything else belongs to MQTT
KEPT_ATTRS = ("alias", "room", "group", "sortby", "comment")


def find_cmd(names):
    """Perl code which returns 'esp=device' for each ESP (name in ESPHome) with
    a MQTT2_DEVICE. ESPHome's topics start with the name of the ESP."""
    quoted = ", ".join(fhem.perlString(name) for name in names)
    return (
        "my %found;; "
        "foreach my $d (sort keys %main::defs) { "
        "next if (($main::defs{$d}{TYPE} // '') ne 'MQTT2_DEVICE');; "
        "my $l = AttrVal($d, 'readingList', '');; "
        # topics are regular expressions
        "$l =~ s/\\\\//g;; "
        f"foreach my $n ({quoted}) {{ "
        "$found{$n} //= $d if ($l =~ m{(?:^|[\\s:])\\Q$n\\E/}m);; "
        "} } "
        "return join(' ', map { \"$_=$found{$_}\" } sort keys %found);;"
    )


async def find(hash, names):
    """{name of the ESP: name of its MQTT2_DEVICE}"""
    if not names:
        return {}
    result = str(await fhem.sendCommandHash(hash, find_cmd(names)) or "")
    pairs = (part.partition("=") for part in result.split())
    return {name: device for name, sep, device in pairs if sep}


def replace_cmd(new, old):
    """Perl code: the device new takes over name and attributes of the MQTT
    device old, which is deleted. It runs a moment later: rename asks fhempy
    and has to wait until the set command is done."""
    attrs = " ".join(KEPT_ATTRS)
    return (
        f"my $n = {fhem.perlString(new)};; my $o = {fhem.perlString(old)};; "
        'return "$o is no MQTT2_DEVICE (anymore)" '
        "if (($main::defs{$o}{TYPE} // '') ne 'MQTT2_DEVICE');; "
        "InternalTimer(gettimeofday() + 1, sub { "
        f"my %a = map {{ $_ => AttrVal($o, $_, '') }} qw({attrs});; "
        "my $r = CommandDelete(undef, $o);; "
        'if ($r) { Log3($n, 2, "$n: $r");; return;; } '
        "foreach my $k (sort keys %a) { "
        "CommandAttr(undef, \"$n $k $a{$k}\") if ($a{$k} ne '');; } "
        '$r = CommandRename(undef, "$n $o");; '
        'Log3($n, 2, "$n: $r") if ($r);; '
        "}, undef);; return '';;"
    )


async def replace(hash, old):
    return await fhem.run_command(hash, replace_cmd(hash["NAME"], old))


def exists_cmd(mac):
    """Perl code which returns the esphome_device with the MAC address"""
    return (
        f"my $m = {fhem.perlString(mac.lower())};; "
        "foreach my $d (sort keys %main::defs) { "
        "next if (($main::defs{$d}{FHEMPYTYPE} // '') ne 'esphome_device');; "
        "return $d if ((lc(ReadingsVal($d, 'mac', '')) =~ tr/://dr) eq $m);; "
        "} return '';;"
    )


async def native_device(hash, mac):
    """name of the esphome_device of the ESP (MAC without colons), '' if none"""
    return str(await fhem.sendCommandHash(hash, exists_cmd(mac)) or "").strip()
