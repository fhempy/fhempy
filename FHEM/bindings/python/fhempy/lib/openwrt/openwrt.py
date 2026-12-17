"""Manage an OpenWrt router from FHEM: devices in the network (presence),
the router as WireGuard VPN server, its VPN connections to other places
(tunnels) with devices / services / an own Wi-Fi through them, and the
monitoring of all VPN connections.

Everything is written as normal OpenWrt settings (UCI), so it shows up in
LuCI and can be changed there. fhempy reads the settings back from the
router, it only adds or deletes its own sections when one of its commands
runs."""

import asyncio
import base64
import functools
import html
import ipaddress
import json
import os
import re
import secrets
import shlex
import time

from .. import fhem, generic, utils
from ..core import notify
from ..wireguard import keys
from ..wireguard import network as wgnetwork
from ..wireguard import remote
from ..wireguard.qr_reader import read_wireguard_qr
from ..wireguard.wireguard import FHEM_PORTS_COMMAND, qr_image
from ..wireguard_client import conf as wgconf
from ..wireguard_client import services as wgservices
from . import clients as cl
from .basics import SetupMixin
from .guest import GuestMixin
from .forwards import ForwardsMixin
from .hosts import HostsMixin, static_hosts
from .newdevices import NewDevicesMixin
from . import uci, vpn
from .router import Router, RouterError

ICON = "it_router"
DEFAULT_INTERVAL = 30
DEFAULT_ABSENT_AFTER = 120
# a tunnel without handshake for this long is restarted, notification
# after NOTIFY_AFTER seconds without connection
TUNNEL_DEAD = 180
RESTART_MIN = 60
RESTART_MAX = 900
NOTIFY_AFTER = 300
# readings get the traffic in MB
MB = 1000 * 1000
# live speed of the VPN devices on the device page: it asks every
# TRAFFIC_POLL seconds while it is open, more pages at the same time share
# one wg show within TRAFFIC_CACHE seconds
TRAFFIC_POLL = 2
TRAFFIC_CACHE = 1
CLIENT_NAME = re.compile(r"^[A-Za-z0-9_]{1,20}$")
TUNNEL_NAME = re.compile(vpn.TUNNEL_NAME)
LOG_LINES = 60
DEFAULT_FHEM_PORT = 8083
EVENT_RETRY = 30
MAX_PING = 20
WIFI_PASSWORD_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def data_directory():
    return os.path.join(".fhempy", "openwrt")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_private_json(path, data):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def megabytes(value):
    return round(int(value or 0) / MB, 1)


def kbit(byte_count, seconds):
    """speed in kbit/s of byte_count bytes in seconds"""
    if seconds <= 0:
        return 0
    return round(max(0, byte_count) * 8 / seconds / 1000)


def format_time(timestamp):
    if not timestamp:
        return "never"
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(timestamp))


def js(value):
    """value for an inline onclick attribute"""
    return html.escape(json.dumps(value).replace("<", "\\u003c"))


def wifi_password():
    return "".join(secrets.choice(WIFI_PASSWORD_ALPHABET) for _ in range(12))


def wifi_qr_text(ssid, password):
    def esc(text):
        return re.sub(r'([\;,:"])', r"\\\1", text)

    return f"WIFI:T:WPA;S:{esc(ssid)};P:{esc(password)};;"


def parse_ips(value):
    """IPv4 addresses of a comma separated list, ValueError if invalid"""
    result = []
    for part in re.split(r"[\s,;]+", str(value or "")):
        if not part or part.lower() == "none":
            continue
        ip = str(ipaddress.IPv4Address(part))
        if ip not in result:
            result.append(ip)
    return result


class openwrt(
    SetupMixin,
    GuestMixin,
    HostsMixin,
    ForwardsMixin,
    NewDevicesMixin,
    generic.FhemModule,
):
    def __init__(self, logger):
        super().__init__(logger)
        self.config = {}
        self.router = None
        self.uci = {}
        self.sections = {}
        self.clients = {}
        self.presence = cl.Presence()
        self.dump = {}
        self.dump_time = 0
        # {interface: {public key: (down kbit/s, up kbit/s)}} since the last
        # update, counters of that update
        self.speeds = {}
        self.speed_dump = {}
        self.speed_time = 0
        self.board = {}
        self.wan = {}
        self.addresses = []
        self.status_time = 0
        self.fhem_ports = [DEFAULT_FHEM_PORT]
        self.log_lines = []
        self.setup_task = None
        self.has_nftset = None
        self.tunnel_state = {}
        self._lock = asyncio.Lock()
        self._presence_timers = {}

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_attr_config(
            {
                "interval": {
                    "default": DEFAULT_INTERVAL,
                    "format": "int",
                    "help": "Seconds between the updates of devices and VPN "
                    "connections, default 30. Wi-Fi connects and disconnects "
                    "come right away.",
                },
                "presence": {
                    "default": "",
                    "help": "Devices watched for presence: MAC=name, comma "
                    "separated, e.g. aa:bb:cc:dd:ee:ff=Phone. Easier: the "
                    "Presence button in the list of devices or "
                    "<code>set presence_add</code>.",
                },
                "absent_after": {
                    "default": DEFAULT_ABSENT_AFTER,
                    "format": "int",
                    "help": "Seconds without any sign of a device until it is "
                    "absent, default 120 (phones leave the Wi-Fi for short "
                    "moments while sleeping).",
                },
                "server_interface": {
                    "default": vpn.SERVER,
                    "help": "WireGuard interface of the router which is the "
                    "VPN server of fhempy, default fhempyvpn. Another one "
                    "set up in LuCI (e.g. wg0) can be used instead.",
                },
                "client_traffic": {
                    "default": "home",
                    "options": "home,all",
                    "help": "What new VPN devices send through home: home "
                    "(only to the home network) or all (also the internet, "
                    "safe in public Wi-Fi). Only for QR codes made afterwards.",
                },
                "endpoint": {
                    "default": "",
                    "help": "Internet address of your home for the VPN "
                    "devices, e.g. a DynDNS name. Empty: the DynDNS name of "
                    "the router (ddns-scripts), otherwise its internet "
                    "address.",
                },
                "notifications": {
                    "default": "on",
                    "options": "on,off",
                    "help": "Notification when a VPN connection of the router "
                    "is down for 5 minutes.",
                },
                **self.extension_config("ATTRS"),
            }
        )
        await self.set_set_config(
            {
                "setup": {
                    "argsh": ["host", "port", "user", "password"],
                    "help": "Connect the router once: <code>setup "
                    "password=secret</code> (host: the router, default the "
                    "gateway of this computer, user: root). fhempy logs in "
                    "via SSH and adds its own key, the password is not "
                    "stored.",
                },
                "presence_add": {
                    "args": ["device"],
                    "argsh": ["device", "name"],
                    "help": "Watch a device for presence (MAC, IP address or "
                    "name in the list of devices), e.g. <code>presence_add "
                    "aa:bb:cc:dd:ee:ff name=Phone</code>. Reading "
                    "presence_&lt;name&gt; present/absent.",
                },
                "presence_remove": {
                    "args": ["name"],
                    "help": "Stop watching a device for presence.",
                },
                "vpn_server_on": {
                    "argsh": ["port"],
                    "help": "Switch the VPN server of the router on (installs "
                    "WireGuard on the router if needed), default port 51820.",
                },
                "vpn_server_off": {"help": "Switch the VPN server off."},
                "vpn_add_client": {
                    "args": ["name"],
                    "argsh": ["name", "access", "network"],
                    "help": "Add a device to the VPN server, shows its QR code "
                    "for the WireGuard app. access=all (default), fhem "
                    "(internet + FHEM only) or internet (internet only). "
                    "network=192.168.2.0/24: another site with its network.",
                },
                "vpn_remove_client": {
                    "args": ["name"],
                    "help": "Remove a device from the VPN server.",
                },
                "vpn_access": {
                    "args": ["name", "access"],
                    "options": ",".join(vpn.ACCESS_OPTIONS),
                    "help": "What a VPN device may reach at home: all, fhem "
                    "(internet + FHEM) or internet. Right away, no new QR code.",
                },
                "vpn_add_site": {
                    "args": ["name"],
                    "argsh": ["name", "host", "port", "user", "password", "network"],
                    "help": "Connect another site automatically: fhempy logs in "
                    "to its Raspberry Pi via SSH, installs WireGuard and "
                    "connects both networks, e.g. <code>vpn_add_site Holiday "
                    "host=192.168.1.77 user=pi password=secret</code>. The "
                    "password is not stored.",
                },
                "tunnel_import": {
                    "args": ["name", "config"],
                    "help": "Connect the router to a VPN server elsewhere: "
                    "name (a-z, 0-9, up to 8) and the WireGuard configuration "
                    "(base64). Easier: the form on the device page.",
                },
                "tunnel_qr": {
                    "args": ["image"],
                    "help": "Reads the WireGuard QR code of a photo (base64 "
                    "image), used by the device page when the browser can't "
                    "read QR codes itself.",
                },
                "tunnel_traffic": {
                    "args": ["tunnel", "traffic"],
                    "options": ",".join(vpn.TRAFFIC_OPTIONS),
                    "help": "remote: only the networks of the other side go "
                    "through the tunnel, all: the internet of all devices too.",
                },
                "tunnel_devices": {
                    "args": ["tunnel"],
                    "argsh": ["tunnel", "devices"],
                    "help": "Devices (IP addresses) whose internet goes "
                    "through the tunnel, e.g. <code>tunnel_devices wg_holiday "
                    "devices=192.168.1.50,192.168.1.51</code>, empty: none.",
                },
                "tunnel_services": {
                    "args": ["tunnel"],
                    "argsh": ["tunnel", "services", "domains"],
                    "help": "Services and domains which go through the tunnel, "
                    "e.g. <code>tunnel_services wg_holiday services=orf,"
                    "netflix domains=example.com</code>. Needs dnsmasq-full "
                    "on the router.",
                },
                "tunnel_share": {
                    "args": ["tunnel", "share"],
                    "options": "on,off",
                    "help": "on: the other side may reach the devices of this "
                    "network too.",
                },
                "tunnel_connect": {"args": ["tunnel"], "help": "Connect a tunnel."},
                "tunnel_disconnect": {
                    "args": ["tunnel"],
                    "help": "Disconnect a tunnel (also after a reboot).",
                },
                "tunnel_reconnect": {
                    "args": ["tunnel"],
                    "help": "Restart a tunnel now.",
                },
                "tunnel_remove": {
                    "args": ["tunnel"],
                    "help": "Remove a tunnel fhempy set up. For other tunnels "
                    "only fhempy's additions are removed.",
                },
                "install_dnsmasq_full": {
                    "help": "Install dnsmasq-full on the router (needed for "
                    "services through a tunnel). DNS of the network is "
                    "interrupted for a few seconds.",
                },
                "hotspot_on": {
                    "argsh": ["ssid", "password", "via", "radio"],
                    "help": "Own Wi-Fi of the router with its own network, "
                    "e.g. <code>hotspot_on ssid=Holiday via=wg_holiday</code>: "
                    "its devices go through the tunnel (nothing if it is "
                    "down). Without via: directly to the internet.",
                },
                "hotspot_via": {
                    "argsh": ["via"],
                    "help": "Where the own Wi-Fi goes: a tunnel, empty: "
                    "directly to the internet.",
                },
                "hotspot_off": {"help": "Delete the own Wi-Fi."},
                "reboot": {"help": "Restart the router."},
                **self.extension_config("SETS"),
            }
        )
        await self.set_get_config(
            {
                "client_config": {
                    "args": ["name"],
                    "help": "WireGuard configuration of a VPN device as text.",
                },
                "clients": {"help": "All devices in the network as JSON."},
                "traffic": {
                    "help": "Byte counters of the connected VPN devices as JSON "
                    "(for the live speed on the device page)."
                },
            }
        )
        await self.set_icon(ICON)
        self.router = Router(self.logger, hash["NAME"])
        self.create_async_task(self.start(args))

    # --- extensions: every part of the module (basic setup, guest Wi-Fi, ...)
    # is a mixin class which names its attributes (ATTRS), set commands
    # (SETS), page sections (HTML) and hooks (AFTER_UPDATE, ON_WIFI_CONNECT,
    # CLIENT_BUTTONS: html for a row of the device list)

    def js_name(self):
        return js(self.hash["NAME"])

    def extension_config(self, kind):
        config = {}
        for cls in reversed(type(self).__mro__):
            config.update(cls.__dict__.get(kind, {}))
        return config

    def extension_hooks(self, kind):
        hooks = []
        for cls in reversed(type(self).__mro__):
            for name in cls.__dict__.get(kind, ()):
                if name not in hooks:
                    hooks.append(name)
        return [getattr(self, name) for name in hooks]

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await super().Undefine(hash)
        for timer in self._presence_timers.values():
            timer.cancel()
        if self.router:
            await self.router.close()

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.detail_html() + str(detail or "")

    # --- start ---

    def state_file(self):
        return os.path.join(data_directory(), self.hash["NAME"] + ".json")

    async def load_config(self):
        self.config = await utils.run_blocking(
            functools.partial(read_json, self.state_file())
        )
        self.config.setdefault("tunnels", {})

    async def save_config(self):
        await utils.run_blocking(
            functools.partial(write_private_json, self.state_file(), self.config)
        )

    async def start(self, args):
        await self.load_config()
        host = args[3] if len(args) > 3 else None
        if host and host != self.config.get("host"):
            self.config["host"] = host
            await self.save_config()
        if not self.config.get("host"):
            self.config["host"] = wgnetwork.default_gateway() or "192.168.1.1"
        self.router.configure(
            self.config["host"],
            int(self.config.get("port") or remote.DEFAULT_SSH_PORT),
            self.config.get("user") or "root",
        )
        if not self.router.has_key():
            await self.set_readings("setup needed: set setup password=...")
            return
        self.begin()

    def begin(self):
        self.poll(
            self.update,
            lambda: max(5, self._attr_interval),
            message="Router not reachable, retrying in the background",
        )
        self.create_async_task(self.event_loop())

    async def event_loop(self):
        """Wi-Fi connects and disconnects as they happen"""
        while True:
            try:
                await self.router.follow(cl.EVENT_COMMAND, self.on_event)
            except asyncio.CancelledError:
                raise
            except Exception:  # router gone or restarting: the poll reports it
                self.logger.debug("event stream ended", exc_info=True)
            await asyncio.sleep(EVENT_RETRY)

    def on_event(self, line):
        match = cl.EVENT.search(line)
        if not match:
            return
        mac = cl.normal_mac(match.group(3))
        connected = match.group(2) == "CONNECTED"
        self.presence.wifi_event(mac, connected)
        if mac in self.clients:
            self.clients[mac]["online"] = connected
        if connected:
            for hook in self.extension_hooks("ON_WIFI_CONNECT"):
                self.create_async_task(hook(mac))
        watched = cl.parse_presence_attr(self._attr_presence)
        if mac not in watched:
            return
        self.create_async_task(self.update_presence())
        if not connected:
            # absent only after absent_after without coming back
            old = self._presence_timers.pop(mac, None)
            if old:
                old.cancel()
            self._presence_timers[mac] = asyncio.get_running_loop().call_later(
                self._attr_absent_after + 1,
                lambda: self.create_async_task(self.update_presence()),
            )

    # --- status ---

    async def update(self):
        out = await self.router.check(cl.STATUS_SCRIPT)
        await self.read_status(out)
        await self.ping_watched()
        await self.update_readings()
        await self.watch_tunnels()
        for hook in self.extension_hooks("AFTER_UPDATE"):
            await hook()

    async def read_status(self, out):
        sections = cl.split_sections(out)
        self.sections = sections
        self.uci = uci.parse_show(sections.get("uci", ""))
        self.board = cl.parse_json(sections.get("board"))
        self.wan = cl.parse_json(sections.get("wan"))
        self.addresses = cl.parse_addresses(sections.get("addr", ""))
        self.set_dump(vpn.parse_dump(sections.get("wg", "")), measure=True)
        self.clients = cl.merge(
            cl.parse_leases(sections.get("leases", "")),
            cl.parse_neigh(sections.get("neigh", "")),
            cl.parse_wifi(sections),
            cl.parse_hosts(self.uci),
            self.lan_devices(),
        )
        self.presence.update(self.clients)
        self.status_time = time.time()

    def set_dump(self, dump, now=None, measure=False):
        """new WireGuard counters. measure (every update): the speed of every
        peer is the difference to the counters of the update before"""
        now = now or time.time()
        self.dump = dump
        self.dump_time = now
        if not measure:
            return
        seconds = now - self.speed_time if self.speed_time else 0
        speeds = {}
        for iface, info in dump.items():
            before = self.speed_dump.get(iface, {}).get("peers", {})
            for key, peer in info.get("peers", {}).items():
                old = before.get(key)
                if not old or seconds <= 0:
                    continue
                # tx: sent by the router = download of the device
                speeds.setdefault(iface, {})[key] = (
                    kbit(peer["tx"] - old["tx"], seconds),
                    kbit(peer["rx"] - old["rx"], seconds),
                )
        self.speeds = speeds
        self.speed_dump = dump
        self.speed_time = now

    async def refresh(self):
        out = await self.router.check(cl.STATUS_SCRIPT)
        await self.read_status(out)
        await self.update_readings()

    def wan_device(self):
        return self.wan.get("l3_device") or self.wan.get("device")

    def wan_ip(self):
        for entry in self.wan.get("ipv4-address") or []:
            if entry.get("address"):
                return entry["address"]
        return None

    def lan_devices(self):
        wan = self.wan_device()
        wg = set(vpn.wireguard_interfaces(self.uci))
        return {
            dev
            for dev, _ in self.addresses
            if dev != wan and dev != "lo" and dev not in wg
        }

    def lan_networks(self):
        wan = self.wan_device()
        wg = set(vpn.wireguard_interfaces(self.uci))
        result = []
        for dev, iface in self.addresses:
            if dev in (wan, "lo") or dev in wg or dev == vpn.HOTSPOT:
                continue
            if iface.network.prefixlen < 32 and str(iface.network) not in result:
                result.append(str(iface.network))
        return result

    def lan_ip(self):
        lan = self.uci.get("network", {}).get("lan", {})
        ip = lan.get("ipaddr")
        if isinstance(ip, list):
            ip = ip[0]
        if ip:
            return str(ip).split("/")[0]
        return self.config.get("host")

    def zones(self):
        return {
            "lan": vpn.zone_of(self.uci, "lan") or "lan",
            "wan": vpn.zone_of(self.uci, "wan") or "wan",
        }

    async def ping_watched(self):
        """devices on the cable don't tell when they leave: the router pings
        watched ones which are not obviously online"""
        watched = cl.parse_presence_attr(self._attr_presence)
        ips = []
        for mac in watched:
            client = self.clients.get(mac)
            if client and not client.get("online") and client.get("ip"):
                try:
                    ips.append(str(ipaddress.IPv4Address(client["ip"])))
                except ValueError:
                    continue
        if not ips:
            return
        script = (
            f"for ip in {' '.join(ips[:MAX_PING])}; do "
            "ping -c 1 -W 1 $ip >/dev/null 2>&1 && echo $ip & done; wait"
        )
        _, out = await self.router.run(script, limit=10)
        answered = set(out.split())
        self.presence.update(self.clients, pinged=answered)

    # --- readings ---

    async def set_readings(self, state=None, **readings):
        await fhem.readingsBeginUpdate(self.hash)
        if state is not None:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        for name, value in readings.items():
            await fhem.readingsBulkUpdateIfChanged(self.hash, name, value)
        await fhem.readingsEndUpdate(self.hash, 1)

    async def update_presence(self):
        watched = cl.parse_presence_attr(self._attr_presence)
        readings = {}
        for mac, alias in watched.items():
            client = self.clients.get(mac, {})
            present = self.presence.present(mac, self._attr_absent_after)
            readings[f"presence_{alias}"] = "present" if present else "absent"
            if present:
                readings[f"presence_{alias}_via"] = client.get("connection") or "-"
                if client.get("ip"):
                    readings[f"presence_{alias}_ip"] = client["ip"]
        if readings:
            await self.set_readings(**readings)

    async def update_readings(self):
        online = [c for c in self.clients.values() if c.get("online")]
        wifi = [c for c in online if c.get("band")]
        release = self.board.get("release") or {}
        readings = {
            "model": self.board.get("model") or "-",
            "firmware": release.get("description") or release.get("version") or "-",
            "wan_ip": self.wan_ip() or "-",
            "clients": len(online),
            "clients_wifi": len(wifi),
            "clients_lan": len(online) - len(wifi),
        }
        readings.update(self.server_readings())
        readings.update(self.tunnel_readings())
        problem = self.problem()
        readings["problem"] = problem or "none"
        await self.set_readings(self.state_text(len(online)), **readings)
        await self.update_presence()

    def state_text(self, online):
        parts = [f"{online} devices online"]
        server = self.server()
        if server and not server["disabled"]:
            connected = sum(
                1 for p in server["peers"].values() if self.peer_connected(server, p)
            )
            parts.append(f"VPN {connected} of {len(server['peers'])}")
        tunnels = self.tunnels()
        if tunnels:
            up = sum(1 for t in tunnels.values() if t["state"] == "connected")
            parts.append(f"tunnels {up} of {len(tunnels)}")
        return ", ".join(parts)

    def problem(self):
        server = self.server()
        if not server or server["disabled"]:
            return None
        ip = self.wan_ip()
        if not ip:
            return None
        return wgnetwork.public_address_problem(ip) or self.double_nat(ip)

    def double_nat(self, ip):
        try:
            address = ipaddress.IPv4Address(ip)
        except ValueError:
            return None
        if address.is_private:
            port = self.server()["port"]
            return (
                f"the router has the private internet address {ip}: it is "
                "behind another router, which must forward UDP port "
                f"{port} to it"
            )
        return None

    # --- VPN server ---

    def server_interface(self):
        return str(self._attr_server_interface or vpn.SERVER)

    def server(self):
        return vpn.server_info(self.uci, self.server_interface())

    def peer_connected(self, server, peer):
        info = (
            self.dump.get(server["interface"], {})
            .get("peers", {})
            .get(peer["public_key"])
        )
        return bool(info) and time.time() - info["handshake"] < vpn.CONNECTED_SECONDS

    def server_interfaces(self):
        """WireGuard interfaces which are servers: devices dial in"""
        result = []
        for iface, section in vpn.wireguard_interfaces(self.uci).items():
            peers = vpn.peers_of(self.uci, iface)
            if iface == self.server_interface() or (
                section.get("listen_port")
                and peers
                and not any(p.get("endpoint_host") for p in peers.values())
            ):
                result.append(iface)
        return result

    def server_readings(self):
        readings = {}
        primary = self.server_interface()
        server = self.server()
        readings["vpn_server"] = (
            "off"
            if not server
            else "stopped"
            if server["disabled"]
            else "running"
            if primary in self.dump
            else "starting"
        )
        if server:
            readings["vpn_endpoint"] = f"{self.endpoint() or '-'}:{server['port']}"
        for iface in self.server_interfaces():
            info = vpn.server_info(self.uci, iface)
            if not info:
                continue
            prefix = "vpn" if iface == primary else iface
            live = self.dump.get(iface, {}).get("peers", {})
            speeds = self.speeds.get(iface, {})
            connected = []
            total_down, total_up = 0, 0
            for name, peer in info["peers"].items():
                state = live.get(peer["public_key"]) or {}
                online = self.peer_connected(info, peer)
                if online:
                    connected.append(name)
                readings[f"{prefix}_{name}_state"] = (
                    "connected" if online else "disconnected"
                )
                down, up = speeds.get(peer["public_key"], (0, 0)) if online else (0, 0)
                total_down += down
                total_up += up
                readings[f"{prefix}_{name}_down_kbit"] = down
                readings[f"{prefix}_{name}_up_kbit"] = up
                if state.get("handshake"):
                    readings[f"{prefix}_{name}_last_seen"] = format_time(
                        state["handshake"]
                    )
                    readings[f"{prefix}_{name}_from"] = (
                        state.get("endpoint", "").rsplit(":", 1)[0] or "-"
                    )
                readings[f"{prefix}_{name}_received_mb"] = megabytes(state.get("rx"))
                readings[f"{prefix}_{name}_sent_mb"] = megabytes(state.get("tx"))
            readings[f"{prefix}_connected"] = ", ".join(connected) or "-"
            readings[f"{prefix}_down_kbit"] = total_down
            readings[f"{prefix}_up_kbit"] = total_up
            readings[f"{prefix}_clients"] = len(info["peers"])
        return readings

    def endpoint(self):
        return (
            str(self._attr_endpoint or "").strip()
            or vpn.ddns_hostname(self.uci)
            or self.wan_ip()
        )

    async def read_fhem_ports(self):
        ports = []
        try:
            out = await fhem.sendCommandHash(self.hash, FHEM_PORTS_COMMAND)
        except Exception:  # FHEM busy: keep the last known ports
            self.logger.debug("FHEM ports unknown", exc_info=True)
            return self.fhem_ports
        for word in str(out or "").split(","):
            word = word.strip()
            if word.isdigit() and 1 <= int(word) <= 65535 and int(word) not in ports:
                ports.append(int(word))
        self.fhem_ports = ports[:8] or [DEFAULT_FHEM_PORT]
        return self.fhem_ports

    def fhem_access(self):
        return {"ip": wgnetwork.local_ip(), "ports": self.fhem_ports}

    # --- apply settings on the router ---

    async def apply(self, batch):
        """writes a uci batch, commits it and lets OpenWrt reload what
        changed (reload_config). Nothing changes if a line fails."""
        if not batch:
            return
        self.logger.debug("uci batch:\n%s", batch.text())
        status, out = await self.router.run(vpn.APPLY_COMMAND, stdin=batch.text())
        if status != 0:
            await self.router.run(vpn.REVERT_COMMAND)
            lines = [x for x in out.splitlines() if x.strip()]
            raise RouterError(
                "the router didn't accept the settings: "
                + (lines[-1] if lines else f"exit code {status}")
            )

    async def ensure_state(self):
        if not self.status_time:
            await self.refresh()

    async def ensure_wireguard(self, log=None):
        status, _ = await self.router.run(vpn.HAS_WG_COMMAND)
        if status == 0:
            return
        if log:
            log("# installing WireGuard on the router, the network restarts once")
        await self.router.check(
            "sh -c " + shlex.quote(vpn.INSTALL_WG_SCRIPT), limit=600
        )
        # the network restarts: give it a moment
        self.router.drop()
        await asyncio.sleep(5)

    # --- tunnels (the router connects to other places) ---

    def tunnels(self):
        """{interface: info} of the VPN connections of the router (WireGuard
        interfaces whose peer has an endpoint)"""
        result = {}
        for iface, section in vpn.wireguard_interfaces(self.uci).items():
            peers = vpn.peers_of(self.uci, iface)
            servers = [p for p in peers.values() if p.get("endpoint_host")]
            if not servers or iface in self.server_interfaces():
                continue
            settings = self.config["tunnels"].get(iface, {})
            live = self.dump.get(iface, {}).get("peers", {})
            handshake, rx, tx = 0, 0, 0
            for peer in servers:
                info = live.get(peer.get("public_key")) or {}
                handshake = max(handshake, info.get("handshake", 0))
                rx += info.get("rx", 0)
                tx += info.get("tx", 0)
            if section.get("disabled") == "1":
                state = "off"
            elif handshake and time.time() - handshake < TUNNEL_DEAD:
                state = "connected"
            else:
                state = "disconnected"
            result[iface] = {
                "interface": iface,
                "name": settings.get("name")
                or cl.safe_name(servers[0].get("description"))
                or iface,
                "server": servers[0].get("endpoint_host"),
                "state": state,
                "handshake": handshake,
                "rx": rx,
                "tx": tx,
                "own": bool(settings.get("own")),
                "settings": settings,
            }
        return result

    def tunnel_readings(self):
        readings = {}
        for iface, tunnel in self.tunnels().items():
            readings[f"tunnel_{iface}_state"] = tunnel["state"]
            readings[f"tunnel_{iface}_last_handshake"] = format_time(
                tunnel["handshake"]
            )
            readings[f"tunnel_{iface}_received_mb"] = megabytes(tunnel["rx"])
            readings[f"tunnel_{iface}_sent_mb"] = megabytes(tunnel["tx"])
        return readings

    async def watch_tunnels(self):
        """restarts a tunnel without connection (a DynDNS name of its server
        is resolved again), with growing pauses, and tells the notification
        center after 5 minutes"""
        now = time.time()
        tunnels = self.tunnels()
        for iface, tunnel in tunnels.items():
            watch = self.tunnel_state.setdefault(
                iface,
                {"down_since": 0, "next": 0, "pause": RESTART_MIN, "notified": False},
            )
            if tunnel["state"] != "disconnected":
                if watch["notified"]:
                    await notify.withdraw(self.hash, f"tunnel_{iface}")
                watch.update(down_since=0, next=0, pause=RESTART_MIN, notified=False)
                continue
            if not watch["down_since"]:
                watch["down_since"] = now
                watch["next"] = now + TUNNEL_DEAD
                continue
            if now >= watch["next"]:
                self.logger.info(f"Tunnel {iface} has no connection, restarting it")
                await self.router.run(f"ifup {shlex.quote(iface)}")
                watch["next"] = now + watch["pause"]
                watch["pause"] = min(watch["pause"] * 2, RESTART_MAX)
            if (
                not watch["notified"]
                and self._attr_notifications == "on"
                and now - watch["down_since"] >= NOTIFY_AFTER
            ):
                watch["notified"] = True
                await self.notify_down(iface, tunnel)

    async def notify_down(self, iface, tunnel):
        name = self.hash["NAME"]
        await notify.publish(
            self.hash,
            f"tunnel_{iface}",
            {
                "DE": f"VPN {tunnel['name']} des Routers getrennt",
                "EN": f"VPN {tunnel['name']} of the router disconnected",
            },
            message={
                "DE": f"Keine Verbindung zum VPN-Server {tunnel['server']}, "
                "der Router versucht es weiter.",
                "EN": f"No connection to the VPN server {tunnel['server']}, "
                "the router keeps trying.",
            },
            level="warning",
            actions=[
                notify.action(
                    {"DE": "Neu verbinden", "EN": "Reconnect"},
                    f"set {name} tunnel_reconnect {iface}",
                )
            ],
        )

    def next_tunnel_index(self):
        used = {t.get("index") for t in self.config["tunnels"].values()}
        for index in range(1, vpn.MAX_TUNNELS + 1):
            if index not in used:
                return index
        return None

    def tunnel_settings(self, iface):
        """fhempy's settings of a tunnel, a tunnel set up in LuCI gets them
        on its first change"""
        if iface not in self.tunnels():
            known = ", ".join(self.tunnels()) or "none"
            raise ValueError(f"Unknown tunnel {iface}, known: {known}")
        settings = self.config["tunnels"].get(iface)
        if settings is None:
            index = self.next_tunnel_index()
            if index is None:
                raise ValueError("No more tunnels possible")
            settings = {"interface": iface, "index": index, "own": False}
            self.config["tunnels"][iface] = settings
        return settings

    def services_networks(self, settings):
        nets = []
        for sid in settings.get("services") or []:
            nets += wgservices.NETWORKS.get(sid, [])
        return nets

    def services_domains(self, settings):
        domains = []
        for sid in settings.get("services") or []:
            domains += wgservices.SERVICES[sid]["domains"]
        for domain in settings.get("custom_domains") or []:
            if domain not in domains:
                domains.append(domain)
        return domains

    async def apply_tunnel(self, settings):
        tunnel = dict(settings)
        tunnel["domains"] = self.services_domains(settings)
        hotspot = {"via": self.config.get("hotspot_via")}
        batch = vpn.tunnel_policy_batch(
            self.uci,
            tunnel,
            self.zones(),
            hotspot,
            self.services_networks(settings),
        )
        await self.apply(batch)
        await self.save_config()
        await self.refresh()

    # --- setup ---

    def log(self, line):
        self.log_lines.append(str(line)[:200])
        del self.log_lines[:-LOG_LINES]

    async def flush_log(self):
        await self.set_readings(setup_log="\n".join(self.log_lines))

    async def set_setup(self, hash, params):
        if not params.get("password"):
            return "Usage: set NAME setup password=... [host=192.168.1.1] [user=root]"
        if self.setup_task and not self.setup_task.done():
            return "The setup is already running"
        host = str(params.get("host") or self.config.get("host") or "")
        try:
            port = int(params.get("port") or remote.DEFAULT_SSH_PORT)
        except ValueError:
            return "Invalid port"
        user = str(params.get("user") or "root")
        self.setup_task = self.create_async_task(
            self.setup_router(host, port, user, str(params["password"]))
        )
        return "Connecting to the router, see the readings setup and setup_log"

    async def setup_router(self, host, port, user, password):
        self.log_lines = []
        await self.set_readings(setup="connecting")
        self.router.configure(host, port, user)
        try:
            openwrt_ok = await self.router.install_key(password, self.log)
        except (remote.RemoteError, RouterError, OSError) as err:
            self.log(f"# failed: {err}")
            await self.set_readings(setup=f"failed: {err}")
            await self.flush_log()
            return
        self.config.update(host=host, port=port, user=user)
        await self.save_config()
        self.log("# done, fhempy uses its own SSH key from now on")
        await self.flush_log()
        await self.set_readings(
            setup="done" if openwrt_ok else "done, but this is not OpenWrt"
        )
        self.begin()

    # --- set: presence ---

    def find_client(self, device):
        text = str(device or "").strip()
        mac = cl.normal_mac(text)
        if mac:
            return mac, self.clients.get(mac, {})
        for mac, client in self.clients.items():
            if (
                text == client.get("ip")
                or text.lower() == client.get("name", "").lower()
            ):
                return mac, client
        return None, None

    async def set_presence_add(self, hash, params):
        mac, client = self.find_client(params.get("device"))
        if not mac:
            return f"Unknown device {params.get('device')}: MAC, IP or name of the list"
        alias = cl.safe_name(params.get("name") or client.get("name")) or mac.replace(
            ":", ""
        )
        watched = cl.parse_presence_attr(self._attr_presence)
        if alias in watched.values() and watched.get(mac) != alias:
            return f"The name {alias} is used already"
        watched[mac] = alias
        await fhem.CommandAttr(
            self.hash,
            f"{self.hash['NAME']} presence {cl.format_presence_attr(watched)}",
        )
        self._attr_presence = cl.format_presence_attr(watched)
        await self.update_presence()
        return None

    async def set_presence_remove(self, hash, params):
        watched = cl.parse_presence_attr(self._attr_presence)
        alias = str(params.get("name"))
        macs = [mac for mac, a in watched.items() if a == alias or mac == alias]
        if not macs:
            return f"{alias} is not watched"
        for mac in macs:
            del watched[mac]
        value = cl.format_presence_attr(watched)
        if value:
            await fhem.CommandAttr(self.hash, f"{self.hash['NAME']} presence {value}")
        else:
            await fhem.CommandDeleteAttr(self.hash, f"{self.hash['NAME']} presence")
        self._attr_presence = value
        for reading in ("", "_via", "_ip"):
            await fhem.CommandDeleteReading(
                self.hash, f"{self.hash['NAME']} presence_{alias}{reading}"
            )
        return None

    # --- set: VPN server ---

    async def set_vpn_server_on(self, hash, params):
        try:
            port = int(params.get("port") or vpn.DEFAULT_PORT)
        except ValueError:
            return "Invalid port"
        if not 1 <= port <= 65535:
            return "Invalid port"
        async with self._lock:
            try:
                await self.ensure_wireguard()
                await self.refresh()
                used = [iface for _, iface in self.addresses]
                net = vpn.choose_network(vpn.VPN_NETWORKS, [i.network for i in used])
                batch = vpn.server_create_batch(
                    self.uci,
                    self.server_interface(),
                    keys.private_key(),
                    port,
                    str(net),
                    self.zones(),
                )
                await self.apply(batch)
                await self.refresh()
            except RouterError as err:
                return f"Failed: {err}"
        return None

    async def set_vpn_server_off(self, hash, params):
        if not self.server():
            return "The VPN server is not set up"
        batch = uci.Batch().option("network", self.server_interface(), "disabled", True)
        await self.apply(batch)
        await self.refresh()
        return None

    def check_client_name(self, name, server, exists):
        if not CLIENT_NAME.match(name or ""):
            return "Name: letters, digits and _, at most 20 characters"
        if exists and name not in server["peers"]:
            known = ", ".join(server["peers"]) or "none"
            return f"Unknown device {name}, known: {known}"
        if not exists and name in server["peers"]:
            return f"{name} exists already"
        return None

    def check_site_network(self, value, server):
        text = str(value).strip()
        if "/" not in text:
            text += "/24"
        try:
            net = ipaddress.IPv4Network(text, strict=False)
        except ValueError:
            return None, f"Invalid network {value}, e.g. 192.168.2.0/24"
        if not net.is_private:
            return None, f"{net} is not a private home network"
        others = self.lan_networks() + [server["network"]]
        others += [n for p in server["peers"].values() for n in p["networks"]]
        for other in others:
            if net.overlaps(ipaddress.IPv4Network(other)):
                return None, (
                    f"{net} overlaps {other}: every site needs its own "
                    "network, change it in the router of that site"
                )
        return str(net), None

    async def create_client(self, name, access=None, networks=()):
        """new VPN device on the router, None or the error"""
        await self.ensure_state()
        server = self.server()
        if not server or not server["network"]:
            return "Switch the VPN server on first: set vpn_server_on"
        error = self.check_client_name(name, server, exists=False)
        if error:
            return error
        if access and access not in vpn.ACCESS_OPTIONS:
            return f"access: {', '.join(vpn.ACCESS_OPTIONS)}"
        ip = vpn.next_client_ip(server)
        if ip is None:
            return "No address left in the VPN network"
        if access == vpn.ACCESS_FHEM:
            await self.read_fhem_ports()
        private = keys.private_key()
        client = {
            "private_key": private,
            "public_key": keys.public_key(private),
            "preshared_key": keys.preshared_key(),
            "ip": ip,
            "networks": list(networks),
            "access": access,
        }
        batch = vpn.peer_add_batch(
            self.uci, server["interface"], name, client, self.fhem_access()
        )
        await self.apply(batch)
        await self.refresh()
        return None

    async def set_vpn_add_client(self, hash, params):
        name = str(params.get("name") or "")
        networks = []
        if params.get("network"):
            await self.ensure_state()
            server = self.server()
            if not server:
                return "Switch the VPN server on first: set vpn_server_on"
            net, error = self.check_site_network(params["network"], server)
            if error:
                return error
            networks.append(net)
        try:
            error = await self.create_client(name, params.get("access"), networks)
        except RouterError as err:
            return f"Failed: {err}"
        if error:
            return error
        return "<html>" + self.client_html(name, open_qr=True) + "</html>"

    async def set_vpn_remove_client(self, hash, params):
        await self.ensure_state()
        server = self.server()
        name = str(params.get("name"))
        if not server:
            return "The VPN server is not set up"
        error = self.check_client_name(name, server, exists=True)
        if error:
            return error
        batch = vpn.peer_remove_batch(
            self.uci, server["interface"], name, server["peers"][name]["section"]
        )
        await self.apply(batch)
        for suffix in (
            "state",
            "last_seen",
            "from",
            "received_mb",
            "sent_mb",
            "down_kbit",
            "up_kbit",
        ):
            await fhem.CommandDeleteReading(
                self.hash, f"{self.hash['NAME']} vpn_{name}_{suffix}"
            )
        await self.refresh()
        return None

    async def set_vpn_access(self, hash, params):
        await self.ensure_state()
        server = self.server()
        name = str(params.get("name"))
        access = str(params.get("access"))
        if not server:
            return "The VPN server is not set up"
        error = self.check_client_name(name, server, exists=True)
        if error:
            return error
        if access not in vpn.ACCESS_OPTIONS:
            return f"access: {', '.join(vpn.ACCESS_OPTIONS)}"
        if access == vpn.ACCESS_FHEM:
            await self.read_fhem_ports()
        peer = server["peers"][name]
        batch = vpn.access_batch(
            self.uci, server["interface"], name, peer["ip"], access, self.fhem_access()
        )
        await self.apply(batch)
        await self.refresh()
        return None

    async def set_vpn_add_site(self, hash, params):
        name = str(params.get("name") or "")
        if (
            not params.get("host")
            or not params.get("user")
            or not params.get("password")
        ):
            return "Usage: set NAME vpn_add_site <site> host=... user=... password=..."
        if self.setup_task and not self.setup_task.done():
            return "A setup is already running"
        self.setup_task = self.create_async_task(self.setup_site(name, params))
        return f"Setting up {name}, see the readings {name}_setup and setup_log"

    async def setup_site(self, name, params):
        self.log_lines = []
        reading = f"{name}_setup"
        password = str(params["password"])
        try:
            port = int(params.get("port") or remote.DEFAULT_SSH_PORT)
            conn = await remote.connect(
                str(params["host"]), str(params["user"]), password, port, self.log
            )
            async with conn:
                site = await remote.site_info(conn, self.log)
                await self.ensure_state()
                server = self.server()
                if not server:
                    raise remote.RemoteError("switch the VPN server on first")
                net, error = self.check_site_network(
                    params.get("network") or site.get("network") or "", server
                )
                if error:
                    raise remote.RemoteError(error)
                error = await self.create_client(name, None, [net])
                if error:
                    raise remote.RemoteError(error)
                config = self.client_config(name)
                await remote.setup_site(
                    conn, str(params["user"]), password, config, self.log
                )
        except (remote.RemoteError, RouterError, ValueError) as err:
            self.log(f"# failed: {err}")
            await self.set_readings(**{reading: f"failed: {err}"})
            await self.flush_log()
            return
        self.log("# done")
        await self.set_readings(**{reading: "done"})
        await self.flush_log()

    def client_config(self, name):
        server = self.server()
        if not server or name not in server["peers"]:
            return None
        return vpn.client_conf(
            server,
            name,
            self.endpoint(),
            self.lan_networks(),
            self.lan_ip(),
            self._attr_client_traffic,
        )

    async def get_client_config(self, hash, params):
        await self.ensure_state()
        config = self.client_config(str(params.get("name")))
        return config or f"No configuration for {params.get('name')}"

    async def get_traffic(self, hash, params):
        """byte counters of the connected VPN devices for the live speed on
        the device page: the page asks every TRAFFIC_POLL seconds while it
        is open, the speed is the difference between two answers"""
        now = time.time()
        if now - self.dump_time >= TRAFFIC_CACHE:
            out = await self.router.check(vpn.DUMP_COMMAND, limit=10)
            self.set_dump(vpn.parse_dump(out), now)
        clients = {}
        for iface in self.server_interfaces():
            info = vpn.server_info(self.uci, iface)
            if not info:
                continue
            live = self.dump.get(iface, {}).get("peers", {})
            for name, peer in info["peers"].items():
                state = live.get(peer["public_key"])
                if state and self.peer_connected(info, peer):
                    # rx: received by the router = upload of the device
                    clients[f"{iface}/{name}"] = {
                        "down": state["tx"],
                        "up": state["rx"],
                    }
        return json.dumps({"time": self.dump_time, "clients": clients})

    async def get_clients(self, hash, params):
        await self.ensure_state()
        return json.dumps(list(self.clients.values()), indent=1)

    # --- set: tunnels ---

    async def set_tunnel_import(self, hash, params):
        name = str(params.get("name") or "").lower()
        if not TUNNEL_NAME.match(name):
            return "Name: a-z and 0-9, at most 8 characters"
        try:
            conf = wgconf.parse(params.get("config"))
        except wgconf.ConfError as err:
            return str(err)
        iface = f"wg_{name}"
        await self.ensure_state()
        if iface in self.uci.get("network", {}):
            return f"{iface} exists already on the router"
        index = self.next_tunnel_index()
        if index is None:
            return "No more tunnels possible"
        remote_nets = [
            n
            for n in wgconf.remote_networks(conf)
            if ipaddress.ip_network(n).version == 4
        ]
        collisions = wgconf.overlaps(remote_nets, self.lan_networks())
        remote_nets = [n for n in remote_nets if n not in {c[0] for c in collisions}]
        settings = {
            "interface": iface,
            "name": name,
            "index": index,
            "own": True,
            "traffic": (
                vpn.TRAFFIC_ALL
                if wgconf.wants_all_traffic(conf) and not remote_nets
                else vpn.TRAFFIC_REMOTE
            ),
            "remote_networks": remote_nets,
        }
        try:
            await self.ensure_wireguard()
            await self.refresh()
            await self.apply(
                vpn.tunnel_create_batch(self.uci, iface, name, conf, self.zones())
            )
            await self.refresh()
            self.config["tunnels"][iface] = settings
            await self.apply_tunnel(settings)
        except RouterError as err:
            self.config["tunnels"].pop(iface, None)
            return f"Failed: {err}"
        if collisions:
            return (
                f"Connected. Left out (same network as here): "
                f"{', '.join(c[0] for c in collisions)}"
            )
        return None

    async def set_tunnel_qr(self, hash, params):
        """the text of the WireGuard QR code in a photo, for browsers
        without BarcodeDetector (iPhone, Firefox, desktop)"""
        text, error = await read_wireguard_qr(params.get("image"), self.logger)
        if error:
            return f"ERROR: {error}"
        try:
            wgconf.parse(text)
        except wgconf.ConfError as err:
            return f"ERROR: {err}"
        return "CONF:" + text

    async def tunnel_command(self, params, change):
        await self.ensure_state()
        try:
            settings = self.tunnel_settings(str(params.get("tunnel")))
            error = change(settings)
            if error:
                return error
            await self.apply_tunnel(settings)
        except ValueError as err:
            return str(err)
        except RouterError as err:
            return f"Failed: {err}"
        return None

    async def set_tunnel_traffic(self, hash, params):
        def change(settings):
            if not settings.get("own"):
                return "Only for tunnels fhempy set up, change the others in LuCI"
            settings["traffic"] = str(params.get("traffic"))
            return None

        return await self.tunnel_command(params, change)

    async def set_tunnel_devices(self, hash, params):
        try:
            devices = parse_ips(params.get("devices"))
        except ValueError as err:
            return f"Invalid address: {err}"

        def change(settings):
            settings["devices"] = devices
            return None

        return await self.tunnel_command(params, change)

    async def set_tunnel_services(self, hash, params):
        ids = wgservices.parse_ids(params.get("services"))
        domains = wgservices.parse_domains(params.get("domains"))
        if (ids or domains) and not await self.nftset_supported():
            return (
                "Services need dnsmasq-full on the router: set "
                f"{self.hash['NAME']} install_dnsmasq_full"
            )

        def change(settings):
            settings["services"] = ids
            settings["custom_domains"] = domains
            return None

        return await self.tunnel_command(params, change)

    async def set_tunnel_share(self, hash, params):
        def change(settings):
            settings["share_network"] = params.get("share") == "on"
            return None

        return await self.tunnel_command(params, change)

    async def nftset_supported(self):
        status, _ = await self.router.run(vpn.HAS_NFTSET_COMMAND)
        self.has_nftset = status == 0
        return self.has_nftset

    async def set_install_dnsmasq_full(self, hash, params):
        try:
            await self.router.check(
                "sh -c " + shlex.quote(vpn.INSTALL_DNSMASQ_FULL_SCRIPT), limit=600
            )
        except RouterError as err:
            return f"Failed: {err}"
        await self.nftset_supported()
        return None if self.has_nftset else "dnsmasq-full has no nftset support"

    async def tunnel_updown(self, params, disabled, command):
        await self.ensure_state()
        iface = str(params.get("tunnel"))
        if iface not in self.tunnels():
            return f"Unknown tunnel {iface}"
        batch = uci.Batch()
        if disabled:
            batch.option("network", iface, "disabled", True)
        elif self.uci["network"][iface].get("disabled") == "1":
            batch.delete("network", iface, "disabled")
        try:
            await self.apply(batch)
            if command:
                await self.router.check(f"{command} {shlex.quote(iface)}")
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    async def set_tunnel_connect(self, hash, params):
        return await self.tunnel_updown(params, False, "ifup")

    async def set_tunnel_disconnect(self, hash, params):
        return await self.tunnel_updown(params, True, None)

    async def set_tunnel_reconnect(self, hash, params):
        self.tunnel_state.pop(str(params.get("tunnel")), None)
        return await self.tunnel_updown(params, False, "ifup")

    async def set_tunnel_remove(self, hash, params):
        await self.ensure_state()
        iface = str(params.get("tunnel"))
        settings = self.config["tunnels"].get(iface)
        if iface not in self.tunnels() and not settings:
            return f"Unknown tunnel {iface}"
        settings = settings or {"interface": iface, "own": False}
        if self.config.get("hotspot_via") == iface:
            return "The own Wi-Fi goes through this tunnel, change it first"
        try:
            await self.apply(vpn.tunnel_remove_batch(self.uci, settings))
        except RouterError as err:
            return f"Failed: {err}"
        self.config["tunnels"].pop(iface, None)
        await self.save_config()
        for suffix in ("state", "last_handshake", "received_mb", "sent_mb"):
            await fhem.CommandDeleteReading(
                self.hash, f"{self.hash['NAME']} tunnel_{iface}_{suffix}"
            )
        await self.refresh()
        return None

    # --- set: own Wi-Fi ---

    async def set_hotspot_on(self, hash, params):
        await self.ensure_state()
        via = str(params.get("via") or "")
        if via and via not in self.tunnels():
            return f"Unknown tunnel {via}"
        radios = vpn.radios(self.uci)
        if not radios:
            return "The router has no Wi-Fi"
        radio = str(params.get("radio") or "")
        if radio and radio not in radios:
            return f"Unknown radio {radio}, known: {', '.join(radios)}"
        if not radio:
            radio = next((r for r, b in radios.items() if b in ("2g", "11g")), None)
            radio = radio or next(iter(radios))
        try:
            if not vpn.hotspot_info(self.uci):
                ssid = str(params.get("ssid") or "fhempy")
                password = str(params.get("password") or wifi_password())
                if not 8 <= len(password) <= 63:
                    return "The Wi-Fi password needs 8 to 63 characters"
                if not 1 <= len(ssid.encode()) <= 32:
                    return "The Wi-Fi name needs 1 to 32 characters"
                used = [i.network for _, i in self.addresses]
                net = vpn.choose_network(vpn.HOTSPOT_NETWORKS, used)
                await self.apply(
                    vpn.hotspot_create_batch(self.uci, ssid, password, radio, str(net))
                )
                await self.refresh()
            return await self.route_hotspot(via)
        except RouterError as err:
            return f"Failed: {err}"

    async def set_hotspot_via(self, hash, params):
        await self.ensure_state()
        via = str(params.get("via") or "")
        if not vpn.hotspot_info(self.uci):
            return "Switch the own Wi-Fi on first: set hotspot_on"
        if via and via not in self.tunnels():
            return f"Unknown tunnel {via}"
        try:
            return await self.route_hotspot(via)
        except RouterError as err:
            return f"Failed: {err}"

    async def route_hotspot(self, via):
        old = self.config.get("hotspot_via")
        self.config["hotspot_via"] = via or None
        dest = vpn.zone_of(self.uci, via) if via else self.zones()["wan"]
        await self.apply(vpn.hotspot_route_batch(self.uci, dest))
        await self.refresh()
        for iface in {old, via} - {None, ""}:
            if iface in self.tunnels():
                await self.apply_tunnel(self.tunnel_settings(iface))
        await self.save_config()
        return None

    async def set_hotspot_off(self, hash, params):
        await self.ensure_state()
        via = self.config.pop("hotspot_via", None)
        try:
            await self.apply(vpn.hotspot_remove_batch(self.uci))
            await self.refresh()
            if via and via in self.config["tunnels"]:
                await self.apply_tunnel(self.config["tunnels"][via])
        except RouterError as err:
            return f"Failed: {err}"
        await self.save_config()
        return None

    async def set_reboot(self, hash, params):
        await self.router.run("(sleep 1; reboot) >/dev/null 2>&1 &")
        self.router.drop()
        return None

    # --- device page ---

    def detail_html(self):
        if self.router is None:
            return ""
        parts = [STYLE, SCRIPT]
        if not self.router.has_key():
            parts.append(self.setup_html())
            return "".join(parts)
        if not self.status_time:
            parts.append("<div class='owCard'>Connecting to the router ...</div>")
            return "".join(parts)
        problem = self.problem()
        if problem:
            parts.append(
                f"<div class='owProblem'><b>Problem:</b> {html.escape(problem)}</div>"
            )
        parts.append(self.clients_html())
        parts.append(self.server_html())
        parts.append(self.tunnels_html())
        parts.append(self.hotspot_html())
        for section in self.extension_hooks("HTML"):
            parts.append(section())
        parts.append(
            "<p class='owNote'>Everything fhempy sets up is a normal setting of "
            "the router: you find it in LuCI (Network &gt; Interfaces, "
            "Firewall, Wireless) and can change it there.</p>"
        )
        return "".join(parts)

    def setup_html(self):
        name = js(self.hash["NAME"])
        host = html.escape(self.config.get("host") or "")
        log = html.escape("\n".join(self.log_lines))
        return (
            "<form class='owCard' onsubmit='return owForm(this," + name + ","
            '"setup")\'><h4>Connect the router</h4><p>fhempy logs in once with '
            "the password of the router (the one of LuCI) and adds its own key. "
            "The password is not stored.</p>"
            f"<label>Address of the router<input name='host' value='{host}'>"
            "</label><label>User<input name='user' value='root'></label>"
            "<label>Password<input name='password' type='password' required "
            "autocomplete='new-password'></label><button type='submit'>Connect"
            "</button></form>" + (f"<pre class='owLog'>{log}</pre>" if log else "")
        )

    def clients_html(self):
        name = js(self.hash["NAME"])
        watched = cl.parse_presence_attr(self._attr_presence)
        rows = []
        ordered = sorted(
            self.clients.values(),
            key=lambda c: (not c.get("online"), (c.get("name") or "~").lower()),
        )
        for client in ordered:
            mac = client["mac"]
            alias = watched.get(mac)
            if alias:
                button = (
                    f"<button type='button' onclick='owCmd({name},"
                    f'"presence_remove {alias}")\'>Stop watching</button>'
                )
                present = self.presence.present(mac, self._attr_absent_after)
                status = "present" if present else "absent"
            else:
                button = (
                    f"<button type='button' onclick='owCmd({name},"
                    f'"presence_add {mac}")\'>Presence</button>'
                )
                status = "online" if client.get("online") else "offline"
            for hook in self.extension_hooks("CLIENT_BUTTONS"):
                button += " " + hook(client)
            fixed = static_hosts(self.uci).get(mac)
            ip = (client.get("ip") or "-") + (" (fixed)" if fixed else "")
            signal = (
                f" ({client['signal']} dBm)" if client.get("signal") is not None else ""
            )
            rows.append(
                "<tr><td><b>{}</b><small>{}</small></td><td>{}</td><td>{}{}</td>"
                "<td>{}</td><td>{}</td></tr>".format(
                    html.escape(client.get("name") or "-"),
                    html.escape(mac),
                    html.escape(ip),
                    html.escape(client.get("connection") or "-"),
                    html.escape(signal),
                    status,
                    button,
                )
            )
        return (
            "<details class='owCard' open><summary><b>Devices in the network</b> "
            f"({sum(1 for c in self.clients.values() if c.get('online'))} online)"
            "</summary><p>Presence: a watched device gets the reading "
            "presence_&lt;name&gt; (present right away, absent after "
            f"{self._attr_absent_after} s without any sign).</p>"
            "<table class='owTable'><thead><tr><th>Device</th><th>IP</th>"
            "<th>Connection</th><th>Status</th><th></th></tr></thead><tbody>"
            + "".join(rows)
            + "</tbody></table></details>"
        )

    def server_html(self):
        name = js(self.hash["NAME"])
        server = self.server()
        if not server or server["disabled"]:
            return (
                "<div class='owCard'><h4>VPN server</h4><p>Reach your home from "
                "anywhere: the router becomes a WireGuard VPN server, phones and "
                "laptops get a QR code. No port forwarding needed, the router "
                "opens the port itself.</p><button type='button' "
                f"onclick='owCmd({name},\"vpn_server_on\")'>Switch VPN server on"
                "</button></div>"
            )
        rows = []
        iface = server["interface"]
        live = self.dump.get(iface, {}).get("peers", {})
        for peer_name, peer in server["peers"].items():
            key = html.escape(f"{iface}/{peer_name}")
            state = live.get(peer["public_key"]) or {}
            online = self.peer_connected(server, peer)
            options = "".join(
                f"<option value='{a}'{' selected' if peer['access'] == a else ''}>"
                f"{html.escape(vpn.ACCESS_NAMES[a])}</option>"
                for a in vpn.ACCESS_OPTIONS
            )
            kind = (
                "Site " + ", ".join(peer["networks"]) if peer["networks"] else "Device"
            )
            rows.append(
                f"<tbody><tr><td><b>{html.escape(peer_name)}</b><small>"
                f"{html.escape(kind)}, {html.escape(peer['ip'])}</small></td>"
                f"<td>{'connected' if online else 'disconnected'}<small>last seen "
                f"{format_time(state.get('handshake'))}</small></td>"
                f"<td class='owNum owDown' data-client='{key}'>\u2013</td>"
                f"<td class='owNum owUp' data-client='{key}'>\u2013</td>"
                f"<td class='owNum'>↓ {megabytes(state.get('tx'))} MB<br>↑ "
                f"{megabytes(state.get('rx'))} MB</td>"
                f'<td><select onchange=\'owCmd({name},"vpn_access {peer_name} "+'
                f"this.value)'>{options}</select></td>"
                f"<td><button type='button' onclick='owCmd({name},"
                f'"vpn_remove_client {peer_name}",true)\'>Remove</button></td></tr>'
                f"<tr><td colspan='7'>{self.client_html(peer_name)}</td></tr></tbody>"
            )
        endpoint = html.escape(f"{self.endpoint() or '?'}:{server['port']}")
        return (
            "<div class='owCard'><h4>VPN server</h4><p>Address for the devices: "
            f"<b>{endpoint}</b> (interface {html.escape(server['interface'])})"
            " <button type='button' onclick='owCmd("
            f'{name},"vpn_server_off",true)\'>Switch off</button></p>'
            "<table class='owTable owVpn'><thead><tr><th>Device</th><th>Status"
            "</th><th class='owNum'>↓ Download now</th><th class='owNum'>↑ "
            "Upload now</th><th class='owNum'>Total</th><th>May reach at home"
            "</th><th></th></tr></thead>"
            + "".join(rows)
            + f"<tfoot><tr><td colspan='2'><b>All devices ({len(rows)})</b></td>"
            "<td class='owNum owDown owTotalDown'>\u2013</td>"
            "<td class='owNum owUp owTotalUp'>\u2013</td><td colspan='3'></td>"
            "</tr></tfoot></table>" + self.speed_script() + "<div class='owForms'>"
            "<form onsubmit='return owForm(this," + name + ","
            '"vpn_add_client")\'><b>Add a device</b><label>Name<input '
            "name='name' required pattern='[A-Za-z0-9_]{1,20}' placeholder='Phone'>"
            "</label><label>What may it reach at home?<select name='access'>"
            + "".join(
                f"<option value='{a}'>{html.escape(vpn.ACCESS_NAMES[a])}</option>"
                for a in vpn.ACCESS_OPTIONS
            )
            + "</select></label><button type='submit'>Add device</button></form>"
            "<form onsubmit='return owForm(this," + name + ","
            '"vpn_add_site")\'><b>Add a site</b><small>A Raspberry Pi at another '
            "place: fhempy logs in via SSH, installs WireGuard and connects both "
            "networks. The password is not stored.</small><label>Name<input "
            "name='name' required pattern='[A-Za-z0-9_]{1,20}' "
            "placeholder='Holiday'></label><label>Address of the Pi<input "
            "name='host' required placeholder='192.168.1.77'></label><label>User"
            "<input name='user' value='pi'></label><label>Password<input "
            "name='password' type='password' required autocomplete='new-password'>"
            "</label><label>Network there (optional)<input name='network' "
            "placeholder='192.168.2.0/24'></label><button type='submit'>Set up "
            "site</button></form></div></div>"
        )

    def speed_script(self):
        device = json.dumps(self.hash["NAME"]).replace("<", "\\u003c")
        return SPEED_SCRIPT.replace("DEVICE", device).replace(
            "POLL", str(TRAFFIC_POLL * 1000)
        )

    def client_html(self, peer_name, open_qr=False):
        config = self.client_config(peer_name)
        if not config:
            return "<small>Set up elsewhere, no QR code here.</small>"
        return (
            f"<details{' open' if open_qr else ''}><summary>QR code and "
            "configuration</summary><p>WireGuard app: + &gt; Scan from QR code."
            f"</p>{qr_image(config)}<pre class='owConf'>{html.escape(config)}"
            "</pre></details>"
        )

    def tunnels_html(self):
        name = js(self.hash["NAME"])
        rows = []
        tunnels = self.tunnels()
        country = None
        for iface, tunnel in tunnels.items():
            settings = tunnel["settings"]
            esc = html.escape(iface)
            connect = (
                f"<button type='button' onclick='owCmd({name},\"tunnel_connect "
                f"{iface}\")'>Connect</button>"
                if tunnel["state"] == "off"
                else f"<button type='button' onclick='owCmd({name},"
                f'"tunnel_disconnect {iface}")\'>Disconnect</button>'
            )
            traffic = ""
            if tunnel["own"]:
                traffic = (
                    "<label>What goes through<select onchange='owCmd("
                    f'{name},"tunnel_traffic {iface} "+this.value)\'>'
                    + "".join(
                        f"<option value='{t}'"
                        f"{' selected' if settings.get('traffic') == t else ''}>"
                        f"{'networks of the other side' if t == 'remote' else 'internet of all devices too'}"
                        "</option>"
                        for t in vpn.TRAFFIC_OPTIONS
                    )
                    + "</select></label>"
                )
            devices = html.escape(",".join(settings.get("devices") or []))
            services = ",".join(settings.get("services") or [])
            choices = "".join(
                f"<label class='owCheck'><input type='checkbox' value='{sid}'"
                f"{' checked' if sid in services.split(',') else ''}> "
                f"{html.escape(wgservices.SERVICES[sid]['name'])}</label>"
                for sid in wgservices.ordered(country)[:12]
            )
            domains = html.escape(",".join(settings.get("custom_domains") or []))
            rows.append(
                f"<div class='owTunnel'><b>{html.escape(tunnel['name'])}</b> "
                f"<small>{esc} → {html.escape(tunnel['server'] or '')}</small>"
                f"<p>{tunnel['state']}, last handshake "
                f"{format_time(tunnel['handshake'])}, ↓ "
                f"{megabytes(tunnel['rx'])} MB ↑ {megabytes(tunnel['tx'])} MB "
                f"{connect} <button type='button' onclick='owCmd({name},"
                f'"tunnel_reconnect {iface}")\'>Reconnect</button> '
                f"<button type='button' onclick='owCmd({name},\"tunnel_remove "
                f"{iface}\",true)'>Remove</button></p>{traffic}"
                "<label>Devices whose internet goes through (IP addresses)<input "
                f"value='{devices}' onchange='owCmd({name},\"tunnel_devices "
                f'{iface} devices="+(this.value.replace(/\\s+/g,"")||"none"))\'></label>'
                f"<div class='owServices' data-tunnel='{esc}'><b>Services through "
                f"the tunnel</b><div>{choices}</div><label>Own domains<input "
                f"class='owDomains' value='{domains}'></label><button type='button' "
                f"onclick='owServices(this,{name})'>Save services</button></div>"
                "<label class='owCheck'><input type='checkbox'"
                f"{' checked' if settings.get('share_network') else ''} "
                f'onchange=\'owCmd({name},"tunnel_share {iface} "+(this.checked?'
                '"on":"off"))\'> The other side may reach the devices here</label>'
                "</div>"
            )
        return (
            "<div class='owCard'><h4>VPN connections of the router</h4>"
            "<p>The router connects to a VPN server elsewhere (FRITZ!Box, "
            "fhempy wireguard, a VPN provider). Connections set up in LuCI are "
            "listed too: fhempy watches and reconnects them.</p>"
            + "".join(rows)
            + "<form class='owImportForm' data-dev='"
            + html.escape(self.hash["NAME"])
            + "' onsubmit='return owImport(this,"
            + name
            + ")'><b>New VPN "
            "connection</b><label>Name (a-z, 0-9)<input name='name' required "
            "pattern='[a-z0-9]{1,8}' placeholder='holiday'></label><label>"
            "WireGuard configuration<textarea name='config' rows='6' required "
            "placeholder='[Interface] ...'></textarea></label><input type='file' "
            "accept='.conf,text/plain' onchange='owFile(this)'><label>QR code "
            "(photo)<input type='file' accept='image/*' capture='environment' "
            "onchange='owQr(this," + name + ")'></label><small>Tip: a "
            "screenshot of the QR code can also be pasted into the text box."
            "</small><small class='owQrMsg'></small><button "
            "type='submit'>Connect</button></form></div>"
        )

    def hotspot_html(self):
        name = js(self.hash["NAME"])
        info = vpn.hotspot_info(self.uci)
        tunnels = self.tunnels()
        via = self.config.get("hotspot_via") or ""
        options = "<option value=''>directly to the internet</option>" + "".join(
            f"<option value='{html.escape(i)}'{' selected' if i == via else ''}>"
            f"through {html.escape(t['name'])}</option>"
            for i, t in tunnels.items()
        )
        if not info:
            return (
                "<form class='owCard' onsubmit='return owForm(this," + name + ","
                '"hotspot_on")\'><h4>Own Wi-Fi</h4><p>An extra Wi-Fi with its '
                "own network, e.g. for a TV whose internet goes through a VPN "
                "connection. Its devices can't reach the rest of the network."
                "</p><label>Wi-Fi name<input name='ssid' value='fhempy' "
                "maxlength='32'></label><label>Password (empty: generated)<input "
                "name='password' minlength='8' maxlength='63'></label><label>"
                f"Internet<select name='via'>{options}</select></label><button "
                "type='submit'>Switch on</button></form>"
            )
        text = wifi_qr_text(info["ssid"], info["password"])
        return (
            "<div class='owCard'><h4>Own Wi-Fi</h4><p><b>"
            f"{html.escape(info['ssid'])}</b>, password "
            f"<code>{html.escape(info['password'])}</code></p>{qr_image(text)}"
            f'<label>Internet<select onchange=\'owCmd({name},"hotspot_via via="+'
            f"this.value)'>{options}</select></label><button type='button' "
            f"onclick='owCmd({name},\"hotspot_off\",true)'>Delete Wi-Fi</button>"
            "</div>"
        )


STYLE = """<style>
.owCard{border:1px solid #ccc;border-radius:8px;padding:10px 14px;margin:10px 0;max-width:980px}
.owCard h4{margin:0 0 6px}
.owCard label{display:block;margin:6px 0 2px;font-weight:bold}
.owCard input:not([type=checkbox]),.owCard select,.owCard textarea{display:block;width:100%;
max-width:420px;box-sizing:border-box;margin-top:3px;padding:5px 7px;font-weight:normal}
.owCard label.owCheck{font-weight:normal;display:inline-block;margin-right:10px}
.owCard small{display:block;opacity:.7}
.owTable{border-collapse:collapse;margin:6px 0;min-width:min(100%,600px)}
.owTable th,.owTable td{padding:4px 8px;text-align:left;vertical-align:top}
.owTable thead th{border-bottom:1px solid #ccc}
.owTable tbody tr{border-bottom:1px solid #eee}
.owForms{display:flex;flex-wrap:wrap;gap:16px;margin-top:8px}
.owForms form{flex:1 1 280px}
.owTunnel{border-top:1px solid #ccc;padding:8px 0}
.owProblem{border:1px solid #c00;padding:8px;margin:8px 0}
.owConf,.owLog{white-space:pre-wrap;font-size:12px}
.owNote{opacity:.7}
.owTable .owNum{text-align:right;white-space:nowrap}
.owTable tfoot td{border-top:1px solid #ccc}
</style>"""
# live speed of the VPN devices while the page is open and visible
SPEED_SCRIPT = """<script>
(function() {
  var last = null;
  function rate(bytes, seconds) {
    var bit = bytes * 8 / seconds;
    if (bit >= 1e6) return (bit / 1e6).toFixed(1) + " Mbit/s";
    return Math.round(bit / 1e3) + " kbit/s";
  }
  function set(selector, text) {
    var e = document.querySelector(selector);
    if (e) e.textContent = text;
  }
  function show(data) {
    var seconds = last ? data.time - last.time : 0;
    var down = 0, up = 0;
    document.querySelectorAll(".owVpn td.owDown[data-client]").forEach(function(e) {
      var name = e.dataset.client, upCell = e.nextElementSibling;
      var now = data.clients[name], before = last && last.clients[name];
      if (!now) { e.textContent = "\u2013"; upCell.textContent = "\u2013"; return; }
      if (!before || seconds <= 0) return;
      var d = Math.max(0, now.down - before.down), u = Math.max(0, now.up - before.up);
      down += d; up += u;
      e.textContent = rate(d, seconds);
      upCell.textContent = rate(u, seconds);
    });
    if (seconds > 0) {
      set(".owVpn .owTotalDown", rate(down, seconds));
      set(".owVpn .owTotalUp", rate(up, seconds));
    }
    if (!last || data.time > last.time) last = data;
  }
  function poll() {
    if (!document.querySelector(".owVpn")) return;
    if (document.visibilityState == "visible") {
      FW_cmd(FW_root + "?cmd=" + encodeURIComponent("get " + DEVICE + " traffic")
        + "&XHR=1", function(r) {
          try { show(JSON.parse(r)); } catch (err) {}
        });
    }
    setTimeout(poll, POLL);
  }
  poll();
})();
</script>"""

SCRIPT = """<script>
function owAnswer(r) {
  if (r && r.indexOf("<html>") === 0) FW_okDialog(r.replace(/<\\/?html>/g, ""));
  else if (r) FW_okDialog("<pre>" + FW_htmlQuote(r) + "</pre>");
  else location.reload();
}
function owCmd(dev, cmd, ask) {
  if (ask && !confirm(cmd.split(" ")[0].replace(/_/g, " ") + "?")) return;
  FW_cmd(FW_root + "?cmd=" + encodeURIComponent("set " + dev + " " + cmd) +
    "&XHR=1", owAnswer);
}
function owNetMode(el) {
  var form = el.form, mode = form.elements.namedItem("mode").value;
  var lan = form.elements.namedItem("lan_proto").value;
  var wan = form.elements.namedItem("wan_proto").value;
  form.querySelectorAll(".owRouter").forEach(function(e) { e.hidden = mode != "router"; e.disabled = mode != "router"; });
  form.querySelectorAll(".owAp").forEach(function(e) { e.hidden = mode != "ap" || lan != "static"; });
  form.elements.namedItem("lan_ip").parentNode.hidden = lan != "static";
  form.elements.namedItem("lan_netmask").parentNode.hidden = lan != "static";
  form.querySelectorAll(".owPppoe").forEach(function(e) { e.hidden = wan != "pppoe"; });
  form.querySelectorAll(".owWanStatic").forEach(function(e) { e.hidden = wan != "static"; });
}
function owQuote(v) {
  v = v.replace(/;/g, ";;");
  if (/[\\s"]/.test(v)) v = '"' + v.replace(/"/g, '\\\\"') + '"';
  return v;
}
function owForm(form, dev, cmd) {
  var parts = [cmd];
  for (var i = 0; i < form.elements.length; i++) {
    var e = form.elements[i];
    if (!e.name || !e.value || e.disabled || e.closest("[hidden]")) continue;
    parts.push(e.name + "=" + owQuote(e.value));
  }
  owCmd(dev, parts.join(" "));
  return false;
}
function owFile(input) {
  var file = input.files[0];
  if (!file) return;
  var reader = new FileReader();
  reader.onload = function() { input.form.elements.namedItem("config").value = reader.result; };
  reader.readAsText(file);
}
function owQrMsg(input, text) {
  input.form.querySelector(".owQrMsg").textContent = text;
}
function owQrText(input, text) {
  if (!text || text.indexOf("[Interface]") < 0) {
    owQrMsg(input, "No WireGuard QR code found in the photo.");
    return;
  }
  input.form.elements.namedItem("config").value = text;
  owQrMsg(input, "QR code read, press Connect.");
}
function owQrServer(input, dev, file) {
  // the browser can't read QR codes: fhempy reads a smaller copy of the photo
  createImageBitmap(file).then(function(img) {
    var scale = Math.min(1, 1600 / Math.max(img.width, img.height));
    var canvas = document.createElement("canvas");
    canvas.width = Math.round(img.width * scale);
    canvas.height = Math.round(img.height * scale);
    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    var b64 = canvas.toDataURL("image/jpeg", 0.92).split(",")[1].replace(/=+$/, "");
    var body = new URLSearchParams();
    body.append("cmd", "set " + dev + " tunnel_qr " + b64);
    body.append("XHR", "1");
    var csrf = document.body.getAttribute("fwcsrf");
    if (csrf) body.append("fwcsrf", csrf);
    owQrMsg(input, "Reading the QR code ...");
    return fetch(FW_root, {method: "POST", body: body}).then(function(r) { return r.text(); });
  }).then(function(answer) {
    answer = (answer || "").trim();
    if (answer.indexOf("CONF:") === 0) owQrText(input, answer.substring(5));
    else owQrMsg(input, answer.replace(/^ERROR: /, "") || "QR code not readable.");
  }).catch(function(e) { owQrMsg(input, "QR code not readable: " + e); });
}
function owQrImage(el, dev, file) {
  // the browser reads it itself where it can, otherwise or if it finds
  // nothing fhempy reads it
  if (!("BarcodeDetector" in window)) { owQrServer(el, dev, file); return; }
  createImageBitmap(file).then(function(img) {
    return new BarcodeDetector({formats: ["qr_code"]}).detect(img);
  }).then(function(codes) {
    var text = codes.length ? codes[0].rawValue : "";
    if (text.indexOf("[Interface]") >= 0) owQrText(el, text);
    else owQrServer(el, dev, file);
  }).catch(function() { owQrServer(el, dev, file); });
}
function owQr(input, dev) {
  var file = input.files && input.files[0];
  if (file) owQrImage(input, dev, file);
  input.value = "";
}
if (!window.owPasteHooked) {
window.owPasteHooked = true;
document.addEventListener("paste", function(ev) {
  // a pasted screenshot of the QR code
  var form = ev.target.closest && ev.target.closest("form.owImportForm");
  if (!form || !ev.clipboardData) return;
  var items = Array.prototype.slice.call(ev.clipboardData.items || []);
  var item = items.find(function(i) { return i.type.indexOf("image/") === 0; });
  if (!item) return;
  ev.preventDefault();
  owQrImage(form.elements.namedItem("config"), form.dataset.dev, item.getAsFile());
});
}
function owImport(form, dev) {
  var text = form.elements.namedItem("config").value;
  // without "=" padding: FHEM would read "x=" as a named argument
  var b64 = btoa(unescape(encodeURIComponent(text))).replace(/=+$/, "");
  owCmd(dev, "tunnel_import " + form.elements.namedItem("name").value + " " + b64);
  return false;
}
function owServices(button, dev) {
  var box = button.parentNode, ids = [];
  box.querySelectorAll("input[type=checkbox]:checked").forEach(function(c) { ids.push(c.value); });
  var domains = box.querySelector(".owDomains").value.replace(/\\s+/g, "");
  owCmd(dev, "tunnel_services " + box.getAttribute("data-tunnel") +
    " services=" + (ids.join(",") || "none") + " domains=" + (domains || "none"));
}
</script>"""
