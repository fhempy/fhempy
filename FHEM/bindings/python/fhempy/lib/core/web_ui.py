"""Web pages of fhempy modules (ESPHome, Zigbee2MQTT) in device_pages.

The module tells its address in the reading web_ui, device_pages reads it and
puts the page into the menu of Fresh UI.
"""

import functools

from .. import fhem, utils

READING = "web_ui"
NAME = "geraeteseiten"

# devices of device_pages, one per line. With $create and Fresh UI one is defined
# if there is none yet
_PAGES = r"""
my $find = sub { my ($t) = @_; grep { ($defs{$_}{TYPE} // '') eq 'fhempy' && ($defs{$_}{FHEMPYTYPE} // '') eq $t } sort keys %defs };
my @d = $find->('device_pages');
if (!@d && $create && $find->('fresh_ui') && !$defs{$name}) {
  my $e = CommandDefine(undef, "$name fhempy device_pages");
  Log3($name, 2, "$name: $e") if ($e);
  @d = ($name) if ($defs{$name});
}
join("\n", @d)
"""


def pages_cmd(create):
    return (
        f"my $create = {int(create)}; my $name = {fhem.perlString(NAME)}; "
        + _PAGES.strip()
    )


async def show(hash, port, path="/", scheme="http", create=False):
    """Tell the address of the page of this device. True if it is in
    device_pages, create: define device_pages if Fresh UI is used"""
    host = await utils.run_blocking(functools.partial(utils.get_local_ip))
    await fhem.readingsSingleUpdateIfChanged(
        hash, READING, f"{scheme}://{host}:{port}{path}", 1
    )
    answer = await fhem.sendCommandHash(hash, pages_cmd(create))
    names = str(answer or "").split()
    for name in names:
        # a new device_pages reads the address itself when it starts
        await fhem.run_command(
            hash, f"CommandSet(undef, {fhem.perlString(name + ' known')})"
        )
    return bool(names)
