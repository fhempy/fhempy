# VPN client (WireGuard)

Connects this computer to a WireGuard VPN server somewhere else, e.g. a holiday home, the parents' house or a
second office. The server can be a FRITZ!Box, an OpenWrt router, a VPN provider or the fhempy module
[wireguard](../wireguard/README.md) at the other place. No port forwarding is needed on this side.

- **No typing**: paste the configuration, choose the `.conf` file or take a photo of its QR code on the device
  page.
- **Only what belongs there goes through the VPN**: by default only the networks of the other side, the internet
  of this computer stays direct (and keeps working when the VPN is down).
- **Site to site**: with `attr <name> share_network on` the devices of this network reach the other side through
  this computer, and the other side reaches them.
- **Network conflicts are caught**: a remote network which is the same as the local one (e.g. both sites use
  192.168.178.0/24) would cut this computer off its own network. It is left out and the device page explains what
  to change.
- **Reconnects by itself**: the connection is checked every 30 seconds. A dead tunnel is restarted (a DynDNS name
  of the server is resolved again) with the backoff all fhempy modules use, the reading `connection` shows the
  problem. After 5 minutes without connection a warning goes to the [notification center](../notifications/README.md),
  with a *Reconnect* button.

## Set up

```
define vpn_holiday fhempy wireguard_client
```

Or use the *VPN client (WireGuard)* tile in *Install modules* of the fhempy device. One device per VPN server,
several devices for several servers are fine.

Then open the device page and paste the configuration of the server. Where to get it:

- **FRITZ!Box**: *Internet > Permit Access > VPN (WireGuard) > Add connection*. *Connect networks* (site to site,
  the box asks for the network of this site) or *Set up a single device*. Download the file or show the QR code.
- **fhempy wireguard** at the other place: `set <vpn> add_client <name>` (only this computer) or
  `add_client <name> network=192.168.2.0/24` (with the network of this site), then *Download* on its device page.
- **OpenWrt, VPN provider**: export the WireGuard configuration of a new peer / device.

**Already have a VPN connection on this computer** (e.g. `/etc/wireguard/wg0.conf` set up by hand, or
`wgfhempy` which `add_site` of the module wireguard set up on this Pi)? It is simply used as it is: if exactly one
connection runs, the device takes it on define by itself, otherwise the device page lists the client connections
it finds (not the VPN server of the module wireguard, not configurations without `Endpoint`) and *Use it*
(`set <name> adopt wg0`) chooses one. Nothing of it is changed or restarted: fhempy watches it (readings,
notification) and restarts it when it has no connection. `disconnect`/`connect` stop and start it, `remove`
only forgets it (it keeps running).

To choose what goes through the VPN (only some services) or for the own Wi-Fi fhempy has to manage the connection
itself: *Let fhempy manage it* (`set <name> manage`) imports it and takes the tunnel over under its own name (e.g.
`wg0` or `wgfhempy`, no second tunnel): fhempy writes `/etc/wireguard/wg0.conf` itself from then on and keeps the
original file as `wg0.conf.before-fhempy`. If the tunnel can't be started that way, or on `set <name> remove`, the
original file comes back and the tunnel runs again as before.
The networks there come from `AllowedIPs`, or for a configuration with `Table = off` from its
`PostUp = ip route add <network> dev %i` lines (e.g. a site of the module wireguard). Its own rules which send the
internet of other devices through the VPN (`ip rule ... iif <lan>` / `from <ip>`, e.g. `via_home`) become
`traffic devices` (with `attr devices` for single devices).

`set <name> import <base64>` does the same as the form (the text base64 encoded, so that newlines survive).

### One-time setup (root)

A VPN connection needs root rights (network interface, routes, NAT). The device page asks once for a user of this
computer which may use sudo (e.g. `pi`):

```
set vpn_holiday setup user=pi password=secret
```

fhempy logs in to this computer via SSH with it and does the rest. The password is neither stored nor logged. If
fhempy itself may already use sudo without password, nothing is asked. Without SSH, run the command shown on the
device page once:

```
sudo python3 /opt/fhem/.fhempy/.../fhempy/lib/wireguard/helper.py install fhem
```

It installs `wireguard-tools` (and `iptables` if missing), copies a small helper to
`/usr/local/sbin/fhempy-wireguard` and allows `fhem` to run only this helper with sudo
(`/etc/sudoers.d/fhempy-wireguard`). It is the same helper as for the VPN server of the module wireguard (version 10
or newer is needed, an older one is installed again by the setup). The helper writes the
WireGuard configuration itself from checked values.
Commands of an imported configuration (`PostUp`, `PreUp`, ...) and `Table`, `FwMark`, `ListenPort` are never taken
over, the device page lists what was left out.

Each device gets its own interface `wgc<name>` and system service `wg-quick@wgc<name>`: the tunnel keeps running
when FHEM or fhempy restart and starts again after a reboot. The VPN server of the module wireguard (`wgfhempy`) is
not touched, both modules work side by side.

Before deleting the device, run `set <name> remove`. To remove all tunnels and the helper:
`sudo /usr/local/sbin/fhempy-wireguard uninstall` (also removes the VPN server).

## What goes through the VPN

The device page asks *What should go through the VPN?* with three tiles: *Only the network there* (default),
*Everything* and *Only some services*. `set <name> route remote|all|services` does the same.

### Only some services (e.g. Austrian TV abroad)

Choose the services as tiles (the most used ones of your country first, search for the rest) or with a quick
choice such as *Austrian TV* (ORF ON, ServusTV), *German TV*, *US streaming*. Own web addresses can be added. Only
these services go through the VPN, everything else stays direct. `set <name> services orf,servustv` does the same.

Which devices: every device which uses this computer as router. On the device (e.g. TV: network settings, manual)
set router / gateway and DNS to the address of this computer, the page shows it. *Test now* (`set <name> test`)
shows for every service whether it really goes through the VPN.

How it works: dnsmasq on this computer answers the DNS questions of the devices and puts the addresses of the
service domains into an nftables set, packets to them are marked and routed into the tunnel (the helper installs
dnsmasq and nftables if missing, dnsmasq 2.87 or newer). The domains of each service are built in and completed
by the lists of the open project [v2fly domain-list-community](https://github.com/v2fly/domain-list-community)
(updated weekly). Services with fixed address ranges (Netflix, Telegram) also work for devices with encrypted DNS.
Port 53 must be free (no Pi-hole or other DNS server on this computer).

| attr | |
|---|---|
| `traffic remote` (default) | Only the remote networks: `AllowedIPs` of the configuration without `0.0.0.0/0`. A configuration which only says "everything" (typical for FRITZ!Box single devices) uses the network of its VPN address, e.g. the home network of the box. The DNS server of the other side is not used. |
| `traffic all` | Everything, also the internet, and the DNS server of the other side (needs `resolvconf`). Without VPN connection this computer has no internet then (cloud modules!). |
| `traffic devices` | All internet of the devices which use this computer as router (gateway set on the device, or for all devices via DHCP of the router) goes through the VPN, e.g. a TV with the internet of home. This computer itself stays direct, local networks stay local. `attr devices 192.168.2.50,192.168.2.51` limits it to single devices. |
| `traffic services` | Only the services of `attr services` and `attr custom_domains`, see above. |
| `remote_networks 192.168.2.0/24,10.8.0.0/24` | Sets the remote networks by hand. |
| `share_network on` | Site to site: forwarding and NAT both ways. The devices here need a route to the remote network via this computer: add a static route in the router of this site (FRITZ!Box: *Home Network > Network > Network Settings > IPv4 Routes*), the device page shows the values. The other side reaches the devices here through this computer by itself. |
| `notifications off` | No warning in the notification center. |
| `interval 30` | Seconds between the connection checks. |

## Own Wi-Fi for the VPN (hotspot)

The Wi-Fi chip of the Raspberry Pi can open its own Wi-Fi: every device in it (TV, tablet, streaming stick) goes
through the VPN, nothing has to be set on the device. On the device page: Wi-Fi name, *Create Wi-Fi*, the password is
generated and shown with a QR code to join (`set <name> hotspot ssid=TV-VPN [password=...]`). `attr <name>
hotspot_traffic all` (default) sends everything of the hotspot devices through the VPN, `same` treats them like the
rest (e.g. only the selected services). `set <name> hotspot_off` deletes it again.

The hotspot needs a lot of power while the Pi starts: *Start the Wi-Fi when the computer starts* on the device page
(`attr <name> hotspot_delay <minutes>`) starts it later. The helper then turns off the automatic start of the
NetworkManager connection and a systemd timer (`fhempy-hotspot.timer`, `OnBootSec`) starts it, also when fhempy
doesn't run. Also for an adopted NetworkManager hotspot, not for hostapd. 0 (default) starts it right away again.

*Transmit power* (`attr <name> hotspot_power high|medium|low|minimum`) saves power too: high (default) is the maximum
of the Wi-Fi chip, medium 15 dBm, low 10 dBm, minimum 5 dBm (less range). The helper sets it right away and each time
the hotspot starts (`iw dev <wlan> set txpower fixed <mBm>` in the NetworkManager dispatcher script
`/etc/NetworkManager/dispatcher.d/90-fhempy-hotspot-power`). Some Wi-Fi chips ignore it.

Only possible if the Wi-Fi isn't the connection of this computer to the network (connect it with a cable then), the
page says so. The hotspot uses NetworkManager (Raspberry Pi OS Bookworm), connection `fhempy-hotspot`, network
10.43.0.0/24.

A hotspot set up before (NetworkManager access point or hostapd) is listed on the device page: *Use it for the
VPN* (`set <name> hotspot_adopt <name>`) only adds the VPN routing for its Wi-Fi interface, the hotspot itself stays
as it is. Routing rules for it in a taken over tunnel (`PostUp`) are not taken over, fhempy's own rules replace them.

## Commands

- `set <name> connect` / `disconnect`: the VPN on or off, also after a reboot.
- `set <name> reconnect`: restart the connection now.
- `set <name> route remote|all|services`, `set <name> services <ids>`, `set <name> test`: see above.
- `set <name> hotspot`, `hotspot_off`, `hotspot_adopt <name>`: own Wi-Fi, see above.
- `set <name> adopt <tunnel>`: use a VPN connection of this computer as it is.
- `set <name> dismiss <note>`: hides a note of the device page (its x) until the configuration changes.
- `set <name> manage`: let fhempy manage the connection used as it is (needed for services and own Wi-Fi).
- `set <name> remove`: disconnect and delete the configuration of this computer.
- `get <name> config`: the configuration as used (private key hidden).

## Readings

`state` (connected, connecting, no connection, disconnected), `connection`, `last_handshake`, `received_mb`,
`sent_mb`, `server`, `vpn_address`, `remote_networks`, `routed` (what goes through the tunnel), `interface`,
`problem`.

## Notes

- WireGuard has no events: the module reads `wg show` every `interval` seconds. The handshake is renewed every
  2 minutes while the tunnel works (`PersistentKeepalive` 25 s is added if the configuration has none), older than
  3 minutes means no connection.
- The QR code is read by the browser where it can (Chrome on Android, Safari on macOS). Otherwise, or if the browser
  finds nothing, the page sends a smaller copy of the photo to fhempy, which reads it (`zxing-cpp`, installed on first
  use, also sharpens slightly blurred photos). A screenshot of the QR code can be pasted into the text box too.
- Only IPv4 networks are checked for conflicts.
