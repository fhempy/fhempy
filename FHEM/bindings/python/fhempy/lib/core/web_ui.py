"""Web pages of fhempy modules (ESPHome, Zigbee2MQTT) in device_pages.

The module tells its address in the reading web_ui, device_pages reads it and
puts the page into the menu of Fresh UI. Before that these modules created a
weblink, it is replaced.
"""

import functools
from urllib.parse import urlunsplit

import ifaddr

from .. import fhem, utils

READING = "web_ui"
NAME = "geraeteseiten"

# Devices of device_pages, one per line. With Fresh UI one is defined if there is
# none yet: the first time ($first) and instead of the weblink. The weblink is
# only removed as it was created by the module, to this computer ($hosts).
_PAGES = r"""
my $find = sub { my ($t) = @_; grep { ($defs{$_}{TYPE} // '') eq 'fhempy' && ($defs{$_}{FHEMPYTYPE} // '') eq $t } sort keys %defs };
my @d = $find->('device_pages');
if ($find->('fresh_ui')) {
  my $l = $defs{$weblink};
  my $a = $attr{$weblink} || {};
  my $old = $l && ($l->{TYPE} // '') eq 'weblink' && ($l->{WLTYPE} // '') eq 'iframe'
    && ($l->{LINK} // '') =~ m{^http://([\d.]+):(\d+)/$} && $2 == $port && grep({ $_ eq $1 } split(' ', $hosts))
    && ($a->{room} // '') eq $room && !grep({ $_ ne 'room' && $_ ne 'htmlattr' } keys %$a);
  if (!@d && ($first || $old) && !$defs{$name}) {
    my $e = CommandDefine(undef, "$name fhempy device_pages");
    Log3($name, 2, "$name: $e") if ($e);
    @d = ($name) if ($defs{$name});
  }
  if (@d && $old) {
    Log3($d[0], 2, "$d[0]: the page of $weblink ($l->{LINK}) is in the menu now, the weblink is removed");
    CommandDelete(undef, $weblink);
  }
}
join("\n", @d)
"""


def pages_cmd(first, port, weblink, room, hosts):
    values = {"weblink": weblink, "room": room, "hosts": " ".join(hosts)}
    values["name"] = NAME
    return (
        f"my $first = {int(first)}; my $port = {int(port)}; "
        + "".join(f"my ${k} = {fhem.perlString(v)}; " for k, v in values.items())
        + _PAGES.strip()
    )


def own_hosts():
    """addresses a weblink to this computer may have"""
    found = {"127.0.0.1", "127.0.1.1"}
    for adapter in ifaddr.get_adapters():
        found.update(ip.ip for ip in adapter.ips if isinstance(ip.ip, str))
    return sorted(found)


async def show(hash, port, path, weblink, room, weblink_port=None):
    """Tell the address of the page of this device. True: the module has to
    create its weblink, there is no Fresh UI and it wasn't created before"""
    host = await utils.run_blocking(functools.partial(utils.get_local_ip))
    hosts = await utils.run_blocking(functools.partial(own_hosts))
    # what the user removes later is not created again
    first = not await fhem.ReadingsVal(hash["NAME"], READING, "")
    answer = await fhem.sendCommandHash(
        hash, pages_cmd(first, weblink_port or port, weblink, room, hosts)
    )
    await fhem.readingsSingleUpdateIfChanged(
        hash, READING, urlunsplit(("http", f"{host}:{port}", path, "", "")), 1
    )
    names = str(answer or "").split()
    for name in names:
        # a new device_pages reads the address itself when it starts
        await fhem.run_command(
            hash, f"CommandSet(undef, {fhem.perlString(name + ' known')})"
        )
    if names or not first:
        return False
    return not await fhem.checkIfDeviceExists(hash, "TYPE", "weblink", "NAME", weblink)
