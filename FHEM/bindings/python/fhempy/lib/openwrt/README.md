# OpenWrt router

Manage an [OpenWrt](https://openwrt.org) router from FHEM:

- **Devices in the network**: every device with name, IP address, connection (Wi-Fi 2.4/5/6 GHz or cable) and
  signal. Any of them can be watched for **presence**.
- **VPN server**: the router becomes a WireGuard VPN server. Phones and laptops get a QR code, guests can get internet
  only, other sites (a Raspberry Pi in a holiday home) are set up automatically.
- **VPN connections of the router**: connect the router to a VPN server elsewhere (FRITZ!Box, fhempy
  [wireguard](../wireguard/README.md), a VPN provider). Choose what goes through: the networks of the other side,
  everything, single devices, single services (e.g. ORF, Netflix) or an own Wi-Fi.
- **Monitoring**: which VPN device is connected, since when, from where, how much traffic. VPN connections of the
  router are restarted when they have no connection and the [notification center](../notifications/README.md) tells
  you after 5 minutes.

**Everything stays editable in LuCI.** fhempy writes normal OpenWrt settings (UCI): interfaces, peers, firewall
zones and rules, static routes, IP rules, IP sets and Wi-Fi networks. You find them in LuCI (*Network > Interfaces*,
*Network > Firewall*, *Network > Wireless*, *Network > Routing*) and can change them there. fhempy reads the settings
back from the router on every update, it only adds or deletes its own sections when you run one of its commands and
never rewrites the rest. VPN interfaces, peers and Wi-Fi networks set up in LuCI show up in fhempy too.

**What is set up already is read.** The device page shows the router as it is: all Wi-Fi networks (name, band,
encryption, password, QR code, a guest Wi-Fi is recognised by its firewall: internet only, no access to LAN), a VPN
server made in LuCI with its devices, VPN connections, fixed addresses and port forwards. The forms are filled with
the current values (Wi-Fi name and password, PPPoE login, LAN, DHCP), an unchanged Wi-Fi password is not written
again (WPA3 stays WPA3). A router without Wi-Fi chip (e.g. x86) gets no Wi-Fi cards or fields at all.

Routers whose own firmware brings a WireGuard server (e.g. GL.iNet: network interface with `proto wgserver`, settings
in `/etc/config/wireguard_server`) are recognised too: fhempy shows the server, its devices, who is connected, the live
speed and the QR code of devices with a stored key. Switching it on or off and adding or removing devices stays in the
router's own web interface, fhempy refuses these commands for such a server.

**The device page has six areas** (tabs, the browser remembers the last one): *Devices* (who is at home, data
usage, Wake-on-LAN), *VPN* (VPN server and VPN connections of the router), *Wi-Fi* (Wi-Fi networks, Wi-Fi name and
password, Wi-Fi times, guest Wi-Fi, own Wi-Fi; missing on routers without Wi-Fi), *Security* (traffic rules,
parental control, ad blocker, access from the WAN side), *Network* (internet and home network, DHCP/DNS, port
forwards, dynamic DNS, SQM) and *System* (name, time zone, root password, updates, backup, restart, more
functions). The chips at the top (internet, devices, VPN) open their area.

**Only what the router can do is shown.** A function that needs a package the router doesn't have (data usage:
nlbwmon, ad blocker: adblock, dynamic DNS: ddns-scripts, SQM: sqm-scripts, Wake-on-LAN: etherwake, firmware upgrade:
owut) has no card of its own; it is listed in *System > More functions* with the package and the free flash space,
and installed only with a click there (or the `*_install` set command). The matching LuCI app (luci-app-nlbwmon,
luci-app-adblock, luci-app-ddns, luci-app-sqm, luci-app-wol, luci-app-attendedsysupgrade) is installed with it, so
everything stays editable in LuCI.

Works with OpenWrt 22.03 and newer (firewall4). WireGuard is installed on the router by itself when needed.

## Set up

```
define router fhempy openwrt
```

Or use the *OpenWrt router* tile in *Install modules* of the fhempy device. The address of the router is the gateway
of this computer, another one: `define router fhempy openwrt 192.168.1.1`.

The device page asks once for the password of the router (the one you log in to LuCI with):

```
set router setup password=secret
```

fhempy logs in via SSH as `root` (`host=`, `user=`, `port=` for other values), adds its own SSH key to the router
(`/etc/dropbear/authorized_keys`) and uses only this key from then on. The password is neither stored nor logged. The
key is in `.fhempy/openwrt/<name>_ssh_key` (only readable for the fhempy user). To take the access away, delete the
line `... fhempy` in *System > Administration > SSH-Keys* in LuCI.

## Access from the WAN side

*System > Access from the WAN side* opens LuCI and SSH on the WAN side, only for the addresses you name:

```
set router wan_access home,203.0.113.7
set router wan_access 203.0.113.7 services=ssh
set router wan_access_off
```

`home` is the network in front of the router when it is behind another router (its WAN address is a private one,
e.g. 192.168.86.0/24), useful for a travel router or a second router at home. Further addresses or networks (e.g.
the office) can be added. `services=luci,ssh` (default), `luci` or `ssh`. fhempy writes one firewall rule
`fh_wan_access` (*Network > Firewall > Traffic Rules*, ports of uhttpd and dropbear, 80/443 if the router uses another
web server) and, for SSH, removes a dropbear `Interface` limit so SSH answers on WAN too. The router's login stays as
it is.

## Basic setup

What you do in LuCI right after flashing, on the device page in two forms: *System > Router* (name, time zone,
root password) and *Wi-Fi > Wi-Fi name and password* (open while the Wi-Fi is still off). Both use one command:

```
set router router_setup hostname=home-router timezone=Europe/Vienna ssid=Home wifi_password=secret123 root_password=...
```

Everything is optional, empty values stay as they are: name of the router, time zone (default: the one of this
computer, OpenWrt gets the zone name and its POSIX rule), Wi-Fi country (default: from the time zone), Wi-Fi name
(`ssid_5g=` for another name on 5 GHz) and password (WPA2) of the normal Wi-Fi of every radio (LuCI's
`default_radioN`), switches the Wi-Fi on, and a new root password for SSH and LuCI (fhempy keeps using its key).

## Network

The *Network* card on the device page asks how the router is used:

- **Router**: the router brings the internet (WAN port: DHCP from the modem, PPPoE with user and password, or a
  fixed address) and gives the devices at home their addresses (DHCP on or off, first address, number of
  addresses, lease time).
- **Access point / client**: another router brings the internet and gives out the addresses. This router only
  extends the network: its own DHCP and the WAN port are switched off, the LAN address is fixed (with the main
  router as gateway) or comes from the main router by DHCP.

```
set router network_setup mode=router lan_ip=192.168.1.1 wan_proto=pppoe wan_user=... wan_password=... dhcp=on dhcp_start=100 dhcp_limit=150 dhcp_leasetime=12h
set router network_setup mode=ap lan_ip=192.168.1.2 lan_gateway=192.168.1.1
set router network_setup mode=ap lan_proto=dhcp
```

Empty values stay as they are. Everything is written as normal UCI (`network.lan`, `network.wan`, `dhcp.lan`), so
it stays editable in LuCI. A wrong setting can not lock you out: before the change the router saves the old
network, DHCP and firewall settings and restores them after 3 minutes, unless fhempy reaches it again in time. When
the address changes, fhempy connects to the new one; with an address from the main router it finds the router by
its MAC address. The WAN password is not stored by fhempy.

### DHCP and DNS

*Network > DHCP and DNS* (router mode only) switches both on with one switch: the router gives the devices at home
their addresses (DHCP) and answers their name lookups (DNS), both by dnsmasq. The card shows the address range,
lease time and the upstream DNS servers; *Address range* changes first address, number and lease time.

```
set router lan_dhcp_dns on start=100 limit=150 leasetime=12h
set router lan_dhcp_dns off
```

`on` removes `ignore` from `dhcp.lan` (creates it if missing), removes a `port 0` from dnsmasq (DNS off) and starts
dnsmasq if it doesn't run. `off` only switches DHCP off (another device gives out the addresses), DNS stays because
the router itself uses it. In access point mode `on` is refused: the main router gives out the addresses.

## Devices and presence

The device page lists all devices: online first, with name (static lease or DHCP name), IP and MAC address,
connection and Wi-Fi signal. *Presence* next to a device watches it, or:

```
set router presence_add aa:bb:cc:dd:ee:ff name=Phone
set router presence_add phone-anna
```

(MAC, IP address or name from the list). The reading `presence_Phone` is `present` or `absent`,
`presence_Phone_via` the connection and `presence_Phone_ip` the address. Connecting to the Wi-Fi counts right away
(event from the router, no waiting for the next update). Absent only after `absent_after` seconds (120) without any
sign: not in the Wi-Fi, no answer in the neighbour table and no answer to a ping of the router (devices on the cable).
Phones which leave the Wi-Fi for a moment while sleeping stay present. The watched devices are in the attribute
`presence` (`MAC=name, ...`), `set router presence_remove Phone` stops watching.

### Fixed addresses

*Fixed IP* in the device list: the device always gets its current address from the router. Or with a command:

```
set router static_ip phone-anna
set router static_ip aa:bb:cc:dd:ee:ff ip=192.168.1.50 name=printer
set router static_ip_remove phone-anna
```

A static lease in the DHCP settings (LuCI: Network > DHCP and DNS > Static Leases). With another address the device
gets it when it connects again (e.g. Wi-Fi off and on). Fixed addresses made in LuCI are shown, but fhempy leaves
them alone.

### Port forwards

Make a device at home reachable from the internet (card *Port forwards*, or a command):

```
set router port_forward camera port=8443 to_port=443
set router port_forward console port=3074 proto=udp
set router port_forward_remove camera_8443
```

`proto` tcp, udp or both (default), `to_port` the port on the device (default the same), ranges like 5000-5010
work too. The device gets a fixed address first, so the forward keeps pointing to it. A normal port forward of the
firewall (LuCI: Network > Firewall > Port Forwards). fhempy refuses ports that are forwarded already or used by the
VPN, shows the forwards made in LuCI and leaves them alone. Not offered when the router is an access point (the
main router does that). Reading `port_forwards`: number of active forwards.

### New devices

When a device joins that the router has never seen, fhempy sends a notification (fhempy module `notifications`)
with the buttons *Known* and *Block*. At the first start every device there is known. The device list shows new
devices with the same buttons.

```
set router device_known aa:bb:cc:dd:ee:ff
set router device_block aa:bb:cc:dd:ee:ff
set router device_unblock aa:bb:cc:dd:ee:ff
```

A blocked device gets no internet and reaches nothing at home or on the router: two firewall rules with its MAC
address (LuCI: Network > Firewall > Traffic Rules, `fhempy block ...`). Readings `new_devices` (not yet confirmed)
and `last_new_device`. `attr router new_device_notifications off`: readings only, no notification.

## VPN server

```
set router vpn_server_on
```

creates the WireGuard interface `fhempyvpn` (port 51820, a VPN network which doesn't collide with yours, e.g.
`10.99.7.0/24`), its firewall zone (with forwarding to LAN and WAN) and a rule which opens the UDP port on WAN. No
port forwarding needed, the router is the one the internet reaches. If WireGuard isn't installed, fhempy installs
`kmod-wireguard`, `wireguard-tools` and `luci-proto-wireguard` (opkg or apk), the network of the router restarts once.

A WireGuard server set up before in LuCI (e.g. `wg0`) is found and used automatically, with its devices. To pick another one: `attr router server_interface wg0`.

The reading `problem` tells if the router can't be reached from the internet: its internet address is from the
carrier grade NAT range (100.64.0.0/10, no public IPv4 address), or it is a private address (10.x, 172.16-31.x,
192.168.x): the router is behind another router, which must forward the UDP port to it. In that case fhempy looks up
the public address once an hour and names it.

Address for the devices: attribute `endpoint`, otherwise the DynDNS name the router keeps up to date
(*Services > Dynamic DNS*), otherwise its internet address (behind another router: the public address).

### Live traffic per device

The VPN table on the device page shows for every connected device how fast data goes right now (↓ download to the
device, ↑ upload from it, in kbit/s or Mbit/s) and the total of all devices. While the page is open and visible it
asks the router every 2 seconds (`get router traffic`, the byte counters of `wg show all dump`), nothing is stored.

For notifies and plots there are the readings `vpn_<device>_down_kbit` / `_up_kbit` and the total `vpn_down_kbit` /
`vpn_up_kbit`: the average speed since the last update (attribute `interval`), 0 while the device is disconnected.
They only change (and make events) when something is transferred.

### Add a device

```
set router vpn_add_client Phone
```

shows the QR code for the WireGuard app (+ > *Scan from QR code*). The peer is a normal peer of the interface in LuCI,
with its private key, so LuCI can show its configuration and QR code too. The QR codes are also on the device page
(*QR code and configuration*). `set router vpn_remove_client Phone` removes it.

### What a device may reach at home

| Access | The device can reach |
|---|---|
| `all` (default) | everything at home |
| `fhem` | the internet of your home plus FHEM and the dashboards on this computer |
| `internet` | only the internet of your home, nothing at home (guests) |

`set router vpn_add_client Guest access=internet` or later `set router vpn_access Guest fhem` (also the dropdown in the
list). The router blocks it with firewall traffic rules named *fhempy VPN Guest ...* (DNS allowed, the router and
all private networks rejected, for `fhem` the FHEM ports of this computer allowed). Works right away, no new QR code.

`attr router client_traffic all` sends also the internet of new devices through home (safe in public Wi-Fi).
Devices with `fhem`/`internet` always send everything through home.

### Another site

```
set router vpn_add_site Holiday host=192.168.1.77 user=pi password=secret
```

fhempy logs in to the Raspberry Pi (Debian / Raspberry Pi OS) via SSH, finds its network, installs WireGuard there
and connects both networks (`network=192.168.2.0/24` sets it by hand). The router routes the network of the site
through the VPN, so every device at home reaches the devices there. The password is not stored. Every site needs its
own network. By hand: `set router vpn_add_client Holiday network=192.168.2.0/24` and put the configuration of the
device page on the Pi as `/etc/wireguard/wgfhempy.conf`.

## VPN connections of the router

Paste the WireGuard configuration of the other side, choose the `.conf` file or take a photo of its **QR code** in
*New VPN connection* on the device page. The browser reads the QR code itself where it can (Chrome on Android),
otherwise or if it finds nothing it sends a smaller copy of the photo to fhempy, which reads it (`zxing-cpp`, installed
on first use, also sharpens slightly blurred photos). A screenshot of the QR code can be pasted into the text box too. As command (the configuration base64 encoded):

```
set router tunnel_import holiday <base64>
```

creates the interface `wg_holiday` with its peer and the firewall zone `wg_holiday` (masquerading, LAN may go there),
like LuCI does it. The networks of the other side are routed through it (static routes *fh_wg_holiday_net...*),
networks which are the same as here are left out (it would cut the router off its own network).

| Command | |
|---|---|
| `tunnel_traffic wg_holiday remote\|all` | `remote`: only the networks of the other side, `all`: the internet of all devices too (two routes `0.0.0.0/1` and `128.0.0.0/1`) |
| `tunnel_devices wg_holiday devices=192.168.1.50,192.168.1.51` | the internet of only these devices goes through (own routing table and IP rules) |
| `tunnel_services wg_holiday services=orf,netflix domains=example.com` | only these services: dnsmasq puts their addresses into a firewall IP set, the router marks that traffic and sends it through. Needs `dnsmasq-full` on the router: `set router install_dnsmasq_full` (DNS pauses for a few seconds, your DHCP/DNS settings stay) |
| `tunnel_dns wg_holiday on [dns=10.8.0.1]` | every DNS lookup of the home network goes through the tunnel: dnsmasq asks only the DNS servers of the VPN (`noresolv`, `server`; default from the `DNS =` line of the imported configuration), static routes send them through the tunnel, and a redirect sends devices which ask another DNS server directly (port 53) to the router. Without VPN connection no names are resolved (no leak). `off` restores the DNS servers dnsmasq had before (also when the tunnel is removed). One tunnel at a time. On the page: *VPN > VPN connections > ⋯ Settings > DNS* |
| `tunnel_share wg_holiday on` | the other side may reach the devices here too |
| `tunnel_connect` / `tunnel_disconnect` / `tunnel_reconnect wg_holiday` | switch on (also after a reboot), off, restart now |
| `tunnel_remove wg_holiday` | delete it |

Connections set up in LuCI are listed too (every WireGuard interface whose peer has an endpoint). fhempy watches and
restarts them; devices, services and the own Wi-Fi work with them as well, fhempy adds only its own sections
(prefix `fh_<interface>`) and leaves theirs as they are. `tunnel_remove` then removes only fhempy's additions.

A connection without handshake for 3 minutes is restarted (`ifup`, a DynDNS name is resolved again), then again with
growing pauses up to 15 minutes. After 5 minutes a warning goes to the notification center with a *Reconnect* button
(`attr router notifications off` to switch it off).

## Guest Wi-Fi

A guest Wi-Fi set up in LuCI is shown (with password and QR code) and fhempy doesn't offer a second one.

```
set router guest_wifi_on ssid=Guests schedule=08:00-22:00
```

creates a guest Wi-Fi on every radio with its own network (`10.45.0.0/24`, DHCP, firewall zone `fhguest`): only the
internet, no access to the devices at home, the guests can't see each other. The password is generated if not given,
the device page shows it with a QR code to print (the phone camera joins the Wi-Fi with it). `schedule=` switches it
on and off by time with two lines in the crontab of the router (*System > Scheduled Tasks* in LuCI, marked
`# fhempy guest wifi`), so it also works while FHEM is down. `guest_wifi_off` / `guest_wifi_on` switch it,
`guest_wifi_schedule schedule=none` removes the times, `guest_wifi_remove` deletes it. Readings `guest_wifi`
(`on`, `off`, `none`) and `guest_clients`.

## Own Wi-Fi

```
set router hotspot_on ssid=HolidayTV via=wg_holiday
```

creates an extra Wi-Fi with its own network (`10.43.0.0/24`, DHCP, firewall zone `fhhs`), e.g. for a TV whose internet
should come from the other side. `via=`: through this VPN connection (no internet if it is down), without: directly to
the internet. Its devices can't reach the rest of the network and each other. The password is generated if not given,
the device page shows it with a QR code to join. Name and password can be changed in LuCI (*Network > Wireless*).
`set router hotspot_via via=` changes where it goes, `set router hotspot_off` deletes it. `radio=radio1` chooses the
Wi-Fi chip (default: the 2.4 GHz one).

## Traffic rules

*Network > Traffic rules* lists every traffic rule of the router (OpenWrt defaults, LuCI, GL.iNet interface): zones,
protocol, ports, sources (IP/MAC), action and time plan. Every rule can be switched on and off (`enabled`), fhempy's
own rules (`fh_rule_<name>`) can be added and removed:

```
set router rule_add nogames device=tv dest=wan proto=both port=3074 target=REJECT time=22:00-06:00 weekdays=Mon,Tue
set router rule_off Allow-Ping
set router rule_on Allow-Ping
set router rule_remove nogames
```

`src`/`dest` are firewall zones (default `lan` → `wan`, empty `dest`: the router itself), `device` a MAC, IP or name
of the device list (`src_mac`), `time` uses the firewall's own time plan (`start_time`/`stop_time`/`weekdays`, also
across midnight). Changes stay editable in LuCI (*Network > Firewall > Traffic Rules*).

## Parental control

- `set <name> internet_pause <device>` blocks the internet of a device at once (MAC, IP or name), running connections are cut. `internet_resume <device>` lifts it. In the device list: ⋯ → Pause internet.
- `set <name> internet_times <device> blocked=20:00-07:00 weekdays=Mon,Tue` blocks it at times (every day if `weekdays` is empty), `blocked=none` removes it.
- Both are normal firewall rules (`fh_pause_<mac>`, `fh_times_<mac>`) and can be changed or switched off in LuCI. The parental control of the GL.iNet interface is read and shown (badge "router"), fhempy does not change it.

## Data usage

- Data usage per device comes from nlbwmon, the traffic accounting of OpenWrt (also shown in LuCI). Without it the card offers `set <name> usage_install` (works on GL.iNet too).
- fhempy adds up the bytes since the last poll into today and this month, whatever accounting period nlbwmon is set to. Counting starts when fhempy first sees nlbwmon; the counters are kept in the state file.

## Ad blocker

- fhempy uses the blocker that is already on the router: AdGuard Home (built into GL.iNet firmware), adblock, simple-adblock or adblock-lean. `set <name> adblock on|off` switches it the same way LuCI or the GL.iNet interface does (option `enabled`/`adb_enabled` plus the service).
- Numbers: blocked domains (adblock) or blocked requests (AdGuard Home, via its local API when it needs no login).
- Without a blocker the card offers `set <name> adblock_install` (adblock package, lists in LuCI → Services → Adblock).

## Dynamic DNS

- All DDNS entries of the router (ddns-scripts) are shown with the address they registered, also those made in LuCI or GL.iNet's own DDNS. Any entry can be switched with `set <name> ddns_on|ddns_off <entry>`.
- `set <name> ddns_add home service=duckdns.org domain=myhome.duckdns.org password=TOKEN` adds an own entry (`fh_ddns_home`), `ddns_remove home` removes it. Behind another router the address is taken from the web instead of the WAN port.
- The VPN server uses the name of an active entry as its address. Without ddns-scripts the card offers `set <name> ddns_install`.

## Updates

- Once a day (and with `set <name> updates_check`) fhempy looks for package updates (opkg or apk) and a newer OpenWrt release.
- `set <name> updates_install all` updates the packages, except kernel modules and GL.iNet packages (they only come with a firmware update); `updates_install name1,name2` updates single packages.
- `set <name> firmware_upgrade` installs the newest release with owut (attended sysupgrade, OpenWrt 24.10+): settings and installed packages are kept, the router restarts. Make a backup first. GL.iNet firmware is only shown and updated in the GL.iNet interface.

## Backup

- fhempy saves the router's settings into FHEM every `backup_interval` days (default 7, 0 = only by hand) and with `set <name> backup`. It is the same archive as LuCI's backup (`sysupgrade -b`), also on GL.iNet. The newest `backup_keep` (default 10) are kept in `.fhempy/openwrt/<name>_backups`.
- `set <name> backup_restore <file>` puts a backup back on the router, which restarts. `backup_delete <file>` deletes one.
- Backups stay when the FHEM device is deleted, so a new device can restore them.

## Restart and internet connection

- `set <name> reboot` restarts the router. `set <name> reboot_schedule time=04:30 weekdays=Sun` restarts it regularly (every day without `weekdays`, `time=off` removes it); restarts planned in LuCI's Scheduled Tasks or the GL.iNet interface are shown.
- Readings: `internet` (ok/down, the router pings 1.1.1.1, 8.8.8.8 or 9.9.9.9), `wan_state` (up/down), `wan_uptime`, `router_uptime`, `reboot_schedule`.

## Smart queue (SQM)

- SQM (sqm-scripts with cake) keeps video calls and games smooth while someone downloads or uploads a lot. `set <name> sqm on download=90 upload=36` (Mbit/s, about 90 % of a speed test), `sqm off`.
- A queue set up in LuCI (or GL.iNet) is read and used; only without one fhempy makes `fh_sqm` for the WAN port. Without sqm-scripts the card offers `set <name> sqm_install`.

## Wake-on-LAN

- `set <name> wake <device>` lets the router wake a device (MAC, IP or name; the device must allow Wake-on-LAN). Offline devices have "Wake up" in their ⋯ menu.
- The router sends the packet with etherwake (the tool of LuCI's Wake on LAN page), installed on first use. Devices saved in `/etc/config/etherwake` are shown with a button.

## Wi-Fi times

- `set <name> wifi_schedule on=06:30-23:00` switches the normal Wi-Fi off outside these times (`weekdays=Mon,Tue` for some days only, `on=none` removes it and switches the Wi-Fi on again). Guest Wi-Fis are not touched, they have their own schedule.
- Schedules made elsewhere are shown: the wifischedule package (LuCI → Services → Wifi Schedule) and Wi-Fi lines in the crontab (LuCI Scheduled Tasks, GL.iNet).

## Attributes

| Attribute | Default | |
|---|---|---|
| `interval` | `30` | seconds between the updates (Wi-Fi connects and disconnects come right away) |
| `presence` | empty | watched devices, `MAC=name, ...` |
| `absent_after` | `120` | seconds without sign until absent |
| `server_interface` | (found) | WireGuard interface of the VPN server: empty = `fhempyvpn` or the server set up in LuCI |
| `client_traffic` | `home` | `home` or `all`, for new QR codes |
| `endpoint` | empty | internet address for the VPN devices |
| `notifications` | `on` | notification when a VPN connection is down for 5 minutes |

## Readings

- `state`: e.g. `14 devices online, VPN 1 of 3, tunnels 1 of 1`
- `model`, `firmware`, `wan_ip`, `clients`, `clients_wifi`, `clients_lan`, `problem`
- `presence_<name>`, `presence_<name>_via`, `presence_<name>_ip`
- `vpn_server` (`off`, `running`, `stopped`), `vpn_endpoint`, `vpn_clients`, `vpn_connected`
- `vpn_<device>_state`, `_last_seen`, `_from`, `_received_mb`, `_sent_mb`, `_down_kbit`, `_up_kbit` (other server
  interfaces of the router: `<interface>_<device>_...`)
- `vpn_down_kbit`, `vpn_up_kbit`: speed of all VPN devices together since the last update
- `tunnel_<interface>_state` (`connected`, `disconnected`, `off`), `_last_handshake`, `_received_mb`, `_sent_mb`
- `setup`, `setup_log`, `<site>_setup`: progress of the setup via SSH
- `traffic_rules`: number of active traffic rules
- `internet_<mac without colons>`: paused, times … or free per device with limits (`internet_<mac>_name` holds its name)
- `usage_<mac without colons>_day_mb`, `..._month_mb`, `usage_day_mb`, `usage_month_mb`: data usage (download + upload) today and this month
- `adblock` (on, off, none), `adblock_service`, `adblock_blocked_domains` or `adblock_queries` / `adblock_blocked`: ad blocker
- `ddns_<entry>`: registered address of a DDNS entry, `waiting` or `off`
- `updates_packages`, `firmware_version`, `firmware_update` (newer release, none or installing)
- `backup_last`, `backup_count`: newest backup of the router settings in FHEM
- `internet`, `wan_state`, `wan_uptime`, `router_uptime`, `reboot_schedule`: connection state and planned restart
- `sqm` (on, off, missing), `sqm_download_mbit`, `sqm_upload_mbit`
- `wake_last`: device last woken with Wake-on-LAN
- `wifi_schedule`: times of the normal Wi-Fi set by fhempy, or none

## How it works

One SSH command per update reads everything at once: DHCP leases, the neighbour table, the Wi-Fi stations of every
access point (hostapd via ubus), `wg show all dump`, the addresses, WAN status, board information and the UCI
configuration. Wi-Fi connects and disconnects come from `logread -f` (hostapd `AP-STA-CONNECTED` /
`AP-STA-DISCONNECTED`). Changes go through `uci batch`, `uci commit` and `reload_config`: OpenWrt reloads only what
changed. If the router doesn't accept a change, nothing is committed.

`.fhempy/openwrt/<name>.json` keeps the address of the router and fhempy's settings of the VPN connections (devices,
services). Everything else is on the router.
