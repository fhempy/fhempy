"""WireGuard VPN client (site to site, client side).

This computer connects to a WireGuard VPN server somewhere else: a
FRITZ!Box, an OpenWrt router, a VPN provider or fhempy's own module
wireguard at another place. The configuration is pasted, uploaded as .conf
file or read from the QR code on the device page, nothing has to be typed.

- Only the remote networks go through the tunnel (attr traffic remote,
  default), the internet of this computer stays direct. attr traffic all
  sends everything through the VPN.
- attr share_network on: the devices of the local network reach the remote
  network through this computer (site to site).
- Remote networks which are the same as the local network are left out
  with a warning, they would cut this computer off its own network.
- The connection is watched (handshake), a dead tunnel is restarted with
  the backoff of all fhempy modules, a warning goes to the notification
  center after a few minutes.

Root rights (interface, routes, NAT) only through the small helper
helper.py, installed once with sudo or through the form on the device page.
"""

import asyncio
import functools
import hashlib
import html
import ipaddress
import json
import os
import re
import secrets
import time

from .. import fhem, generic, utils
from ..core import notify
from ..wireguard import helper, remote
from ..wireguard import wireguard as server
from ..wireguard.qr_reader import read_wireguard_qr
from ..wireguard.root import RootHelper
from . import conf, services

ICON = "secur_locked"
JSON_LT = "\\u003c"  # no </script> inside JSON in HTML
# WireGuard renews the handshake every 2 minutes while packets flow (the
# keepalive makes sure they do): older means the tunnel is dead
STALE_SECONDS = 180
# longest delay of the hotspot after the start of the computer, minutes
HOTSPOT_DELAY_MAX = 24 * 60
# transmit power of the hotspot: attr value -> label
POWER_LEVELS = {
    "high": "high (maximum)",
    "medium": "medium (15 dBm)",
    "low": "low (10 dBm)",
    "minimum": "minimum (5 dBm)",
}
# after a (re)start: time for the first handshake
CONNECT_GRACE = 45
# warning in the notification center when the tunnel is down this long
NOTIFY_AFTER = 300
SETUP_INTERVAL = 10
LOG_LINES = 40
NOT_CONFIGURED = "waiting for configuration: paste or upload it on the device page"
TRAFFIC_OPTIONS = ("remote", "all", "devices", "services")
# the domain lists of the selected services are checked once a day
CATALOG_INTERVAL = 24 * 3600

run_command = server.run_command
tool = server.tool
is_root = server.is_root
last_line = server.last_line
current_user = server.current_user


def interface_name(device):
    """wgc + the device name (letters and digits, 15 characters at most)"""
    short = re.sub(r"[^a-z0-9]", "", device.lower())[:12]
    return "wgc" + (short or "0")


def data_directory():
    return os.path.join(os.getcwd(), ".fhempy", "wireguard_client")


def local_networks(exclude):
    """IPv4/IPv6 networks of this computer without the tunnel itself"""
    import ifaddr

    networks = []
    for adapter in ifaddr.get_adapters():
        if adapter.nice_name == exclude or adapter.name == exclude:
            continue
        for ip in adapter.ips:
            address = ip.ip if isinstance(ip.ip, str) else ip.ip[0]
            try:
                iface = ipaddress.ip_interface(f"{address}/{ip.network_prefix}")
            except ValueError:
                continue
            if iface.is_loopback or iface.is_link_local:
                continue
            if str(iface.network) not in networks:
                networks.append(str(iface.network))
    return networks


def parse_status(text):
    """first peer of wg show <interface> dump"""
    lines = text.splitlines()
    for line in lines[1:]:
        fields = line.split("\t")
        if len(fields) >= 8:
            return {
                "endpoint": fields[2] if fields[2] != "(none)" else "",
                "handshake": int(fields[4] or 0),
                "rx": int(fields[5] or 0),
                "tx": int(fields[6] or 0),
            }
    return {}


def remove_file(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def wifi_password():
    """easy to type: 3 groups of 4 letters/digits without look-alikes"""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return "-".join(
        "".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3)
    )


def wifi_qr_text(ssid, password):
    """text of a Wi-Fi QR code (phones join the network with it)"""

    def esc(value):
        return re.sub(r'([\\;,:"])', r"\\\1", value)

    return f"WIFI:T:WPA;S:{esc(ssid)};P:{esc(password)};;"


TIMEZONE_COUNTRY = {
    "Europe/Vienna": "AT",
    "Europe/Berlin": "DE",
    "Europe/Busingen": "DE",
}


def country():
    """country of this computer from its time zone (order of the tiles)"""
    try:
        zone = os.path.realpath("/etc/localtime").split("zoneinfo/", 1)[1]
    except (IndexError, OSError):
        zone = os.environ.get("TZ", "")
    return TIMEZONE_COUNTRY.get(zone)


class TunnelDown(ConnectionError):
    pass


class wireguard_client(RootHelper, generic.FhemModule):
    # the client-* commands came with version 3 of the helper
    # client-* commands came with version 3, services 4, hotspot 5
    min_helper_version = 10
    root_reason = "A VPN connection needs root rights."

    def __init__(self, logger):
        super().__init__(logger)
        self._lock = asyncio.Lock()
        self.config = {}
        self.local = []
        self.conflicts = []
        self.notes = []
        self.status = {}
        self.user = current_user()
        self.started_at = 0
        self.down_since = None
        self.notified = False
        self.setup_task = None
        self.setup_lines = []
        self._started = False
        self.session = None
        self.state = "-"
        self.found = []
        self.manage_error = ""
        self.hotspot_delay_error = ""
        self.hotspot_power_note = ""
        self.managing = False
        self.catalog = services.Catalog(
            os.path.join(data_directory(), "services"), logger
        )
        self.test_results = {}
        self.wifi = {}

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_attr_config(
            {
                "traffic": {
                    "default": "remote",
                    "options": ",".join(TRAFFIC_OPTIONS),
                    "help": "What goes through the VPN:<br>remote: only the "
                    "networks of the other side, the internet of this "
                    "computer stays direct (default).<br>all: everything, "
                    "also the internet. Without VPN connection this computer "
                    "then has no internet (cloud modules!).<br>devices: all "
                    "internet of the devices which use this computer as "
                    "router (gateway) goes through the VPN (e.g. a TV with "
                    "the internet of home), this computer itself stays "
                    "direct. attr devices limits it to some devices.<br>"
                    "services: "
                    "only the services of attr services (e.g. ORF ON, "
                    "Netflix) for the devices which use this computer as "
                    "router and DNS, everything else stays direct.",
                },
                "services": {
                    "default": "",
                    "help": "Services through the VPN with traffic services, "
                    "comma separated, e.g. orf,servustv,netflix. Easiest: the "
                    "tiles on the device page. Known: " + ", ".join(services.SERVICES),
                },
                "devices": {
                    "default": "",
                    "help": "With traffic devices: addresses of the devices "
                    "whose internet goes through the VPN, e.g. "
                    "192.168.2.50,192.168.2.51. Empty (default): all devices "
                    "which use this computer as router.",
                },
                "hotspot_delay": {
                    "default": "0",
                    "help": "Start the Wi-Fi hotspot this many minutes after "
                    "the computer started (it needs a lot of power while the "
                    "computer starts), 0 (default): right away. Also works "
                    "when fhempy doesn't run (systemd timer).",
                },
                "hotspot_power": {
                    "default": "high",
                    "options": ",".join(POWER_LEVELS),
                    "help": "Transmit power of the Wi-Fi hotspot: high "
                    "(default, the maximum of the Wi-Fi chip), medium (15 dBm), "
                    "low (10 dBm), minimum (5 dBm, least power and range). "
                    "Set each time the hotspot starts.",
                },
                "hotspot_traffic": {
                    "default": "all",
                    "options": "all,same",
                    "help": "Wi-Fi hotspot of this computer: all (default): "
                    "its devices send everything through the VPN. same: like "
                    "attr traffic (e.g. only the selected services).",
                },
                "custom_domains": {
                    "default": "",
                    "help": "Own web addresses through the VPN with traffic "
                    "services, e.g. example.com (also covers www.example.com).",
                },
                "remote_networks": {
                    "default": "",
                    "help": "Networks of the other side, comma separated, "
                    "e.g. 192.168.2.0/24. Empty (default): from AllowedIPs "
                    "of the configuration.",
                },
                "share_network": {
                    "default": "off",
                    "options": "off,on",
                    "help": "on: the devices of the local network reach the "
                    "other side through this computer (site to site) and the "
                    "other side reaches them. The router here needs a route "
                    "to the remote network via this computer (shown on the "
                    "device page). off (default): only this computer.",
                },
                "notifications": {
                    "default": "on",
                    "options": "on,off",
                    "format": "bool",
                    "help": "Warning in the notification center when the VPN "
                    "is down for 5 minutes (default on).",
                },
                "interval": {
                    "default": 30,
                    "format": "int",
                    "help": "Seconds between the connection checks, default 30.",
                },
            }
        )
        await self.set_set_config(
            {
                "import": {
                    "args": ["config"],
                    "help": "WireGuard configuration of the VPN server "
                    "(FRITZ!Box, OpenWrt, fhempy wireguard...), easiest "
                    "through the device page (paste, file or QR code). Here: "
                    "the text base64 encoded.",
                },
                "read_qr": {
                    "args": ["image"],
                    "help": "Reads the WireGuard QR code of a photo (base64 "
                    "image), used by the device page when the browser can't "
                    "read the QR code itself.",
                },
                "connect": {"help": "Connect the VPN (also after a reboot)."},
                "route": {
                    "args": ["what"],
                    "options": ",".join(TRAFFIC_OPTIONS),
                    "help": "What goes through the VPN (sets attr traffic): "
                    "remote (the network of the other side), all, devices "
                    "(internet of the devices which use this computer as "
                    "router), services (only selected services).",
                },
                "services": {
                    "args": ["ids"],
                    "help": "Services through the VPN (sets attr services), "
                    "e.g. <code>services orf,servustv</code>, "
                    "<code>services none</code>.",
                },
                "hotspot": {
                    "argsh": ["ssid", "password"],
                    "help": "Own Wi-Fi of this computer whose devices go "
                    "through the VPN, e.g. <code>hotspot ssid=TV-VPN</code> "
                    "(password generated if missing). Only if the Wi-Fi of "
                    "this computer isn't its own connection.",
                },
                "hotspot_off": {"help": "Switch the own Wi-Fi off and delete it."},
                "hotspot_adopt": {
                    "args": ["name"],
                    "help": "Take over a hotspot set up before (shown on the "
                    "device page): its devices go through the VPN.",
                },
                "test": {
                    "help": "Checks for every selected service if it goes "
                    "through the VPN (result on the device page).",
                },
                "disconnect": {
                    "help": "Disconnect the VPN, it stays off after a reboot."
                },
                "reconnect": {"help": "Restart the VPN connection now."},
                "setup": {
                    "argsh": ["user", "password"],
                    "help": "One-time setup of this computer without "
                    "command line: <code>setup user=pi password=secret</code> "
                    "(a user with sudo rights, SSH must be enabled). The "
                    "password is not stored.",
                },
                "adopt": {
                    "args": ["name"],
                    "help": "Use a VPN connection which is already set up "
                    "in /etc/wireguard, e.g. <code>adopt wg0</code>: it keeps "
                    "running as it is, fhempy watches and reconnects it. "
                    "fhempy does this by itself when it finds one.",
                },
                "dismiss": {
                    "args": ["note"],
                    "help": "Hides a note on the device page (the x of the "
                    "note) until the configuration changes.",
                },
                "manage": {
                    "help": "Let fhempy manage the connection which is used "
                    "as it is (adopt): needed to choose what goes through "
                    "the VPN or for the own Wi-Fi. Its configuration is "
                    "imported, the old tunnel is stopped and disabled (its "
                    "file stays).",
                },
                "remove": {
                    "help": "Disconnect and delete the VPN configuration of "
                    "this computer. Run it before you delete this device."
                },
            }
        )
        await self.set_get_config(
            {
                "config": {
                    "help": "The WireGuard configuration as this computer "
                    "uses it (private key hidden).",
                },
            }
        )
        await self.set_icon(ICON)
        self.create_async_task(self.start())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        # the tunnel keeps running: Undefine also happens on every restart
        # of fhempy, set remove stops it for good
        await super().Undefine(hash)
        if self.session is not None:
            await self.session.close()
            self.session = None

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.detail_html() + str(detail or "")

    def set_attr_traffic(self, hash):
        self.reapply()

    def set_attr_remote_networks(self, hash):
        self.reapply()

    def set_attr_share_network(self, hash):
        self.reapply()

    def set_attr_devices(self, hash):
        self.reapply()

    def set_attr_services(self, hash):
        self.test_results = {}
        if self._started and self.config:
            self.create_async_task(self.update_catalog(force_apply=True))

    def set_attr_hotspot_traffic(self, hash):
        self.reapply()

    def set_attr_hotspot_delay(self, hash):
        if self._started and self.config.get("hotspot"):
            self.create_async_task(self.apply_hotspot_delay())

    def set_attr_hotspot_power(self, hash):
        if self._started and self.config.get("hotspot"):
            self.create_async_task(self.apply_hotspot_power())

    def hotspot_power(self):
        level = str(self._attr_hotspot_power or "high")
        return level if level in POWER_LEVELS else "high"

    async def apply_hotspot_power(self, level=None):
        """the error text or "" """
        connection = self.hotspot_connection()
        if connection is None or self.helper_problem:
            return ""
        code, out = await self.run_helper(
            "client-hotspot-power", level or self.hotspot_power(), connection, limit=120
        )
        self.hotspot_power_note = last_line(out) if out.strip() else ""
        if code != 0:
            self.logger.warning(f"hotspot power: {self.hotspot_power_note}")
        return self.hotspot_power_note if code != 0 else ""

    def hotspot_delay_minutes(self):
        try:
            minutes = int(float(str(self._attr_hotspot_delay or "0").strip()))
        except ValueError:
            return 0
        return max(0, min(minutes, HOTSPOT_DELAY_MAX))

    def hotspot_connection(self):
        """NetworkManager connection of the hotspot, None: not possible
        (e.g. hostapd)"""
        hotspot = self.config.get("hotspot") or {}
        if hotspot.get("own"):
            return helper.HOTSPOT_CONNECTION
        if hotspot.get("adopted") and hotspot.get("kind") == "networkmanager":
            return hotspot["adopted"]
        return None

    async def apply_hotspot_delay(self):
        """the error text or "" """
        connection = self.hotspot_connection()
        if connection is None or self.helper_problem:
            self.hotspot_delay_error = ""
            return ""
        seconds = str(self.hotspot_delay_minutes() * 60)
        code, out = await self.run_helper(
            "client-hotspot-delay", seconds, connection, limit=60
        )
        self.hotspot_delay_error = "" if code == 0 else last_line(out)
        if self.hotspot_delay_error:
            self.logger.warning(f"hotspot delay: {self.hotspot_delay_error}")
        return self.hotspot_delay_error

    def set_attr_custom_domains(self, hash):
        self.test_results = {}
        self.reapply()

    def reapply(self):
        if self._started and self.config:
            self.create_async_task(self.apply_and_check())

    # --- state file ---

    def state_file(self):
        return os.path.join(data_directory(), self.hash["NAME"] + ".json")

    async def load_config(self):
        self.config = await utils.run_blocking(
            functools.partial(server.read_json, self.state_file())
        )

    async def save_config(self):
        await utils.run_blocking(
            functools.partial(server.write_private_json, self.state_file(), self.config)
        )

    @property
    def interface(self):
        return self.config.get("interface") or interface_name(self.hash["NAME"])

    @property
    def external(self):
        """name of a tunnel in /etc/wireguard which is used as it is"""
        return self.config.get("external", "")

    def own_tunnel_error(self):
        if self.external:
            return (
                f"{self.external} is used as it is: set manage first, then "
                "fhempy can change what goes through the VPN"
            )
        return None

    # --- networks ---

    def remote_networks(self):
        if not self.config:
            return []
        try:
            return conf.remote_networks(self.config, self._attr_remote_networks)
        except ValueError:
            return conf.remote_networks(self.config)

    def full_tunnel(self):
        return self._attr_traffic == "all"

    def services_mode(self):
        return self._attr_traffic == "services"

    def remote_mode(self):
        """only the networks of the other side go through the VPN"""
        return not (self.full_tunnel() or self.services_mode() or self.devices_mode())

    @staticmethod
    def note_key(text):
        return hashlib.sha256(text.encode()).hexdigest()[:12]

    def note_html(self, text):
        """a note which can be hidden (until its text changes)"""
        key = self.note_key(text)
        if key in self.config.get("dismissed", []):
            return ""
        command = html.escape(json.dumps(f"set {self.hash['NAME']} dismiss {key}"))
        return (
            f"<div class='wgcNote'><button type='button' class='wgcClose' "
            f"title='Hide' onclick='return wgcCmd({command})'>&times;</button>"
            f"{text}</div>"
        )

    async def set_dismiss(self, hash, params):
        key = str(params.get("note") or "")
        if not re.fullmatch(r"[0-9a-f]{12}", key):
            return "dismiss: unknown note"
        if not self.config:
            return ""
        # only the latest ones, a changed note shows up again
        self.config["dismissed"] = [*self.config.get("dismissed", []), key][-20:]
        await self.save_config()
        return ""

    def devices_mode(self):
        return self._attr_traffic == "devices"

    def device_addresses(self):
        """the addresses of attr devices, invalid ones left out"""
        result = []
        for part in str(self._attr_devices or "").replace(";", ",").split(","):
            try:
                address = str(ipaddress.IPv4Address(part.strip()))
            except ValueError:
                continue
            if address not in result:
                result.append(address)
        return result

    def selected_services(self):
        return services.parse_ids(self._attr_services)

    def custom_domains(self):
        return services.parse_domains(self._attr_custom_domains)

    def allowed_ips(self):
        """what goes through the tunnel: the remote networks without those
        which collide with the local network, or everything (services: the
        tunnel takes everything, the routing chooses)"""
        if self.external:
            return list(self.config["peer"]["allowed_ips"])
        if self.full_tunnel():
            nets = ["0.0.0.0/0"]
            if any(":" in a for a in self.config["addresses"]):
                nets.append("::/0")
            return nets
        if self.services_mode() or self.devices_mode() or self.hotspot_all():
            return ["0.0.0.0/0"]
        return self.split_networks()

    def hotspot_all(self):
        return bool(self.config.get("hotspot")) and self._attr_hotspot_traffic != "same"

    def split_networks(self):
        """the remote networks without those which collide here"""
        bad = {net for net, _ in self.conflicts}
        nets = [n for n in self.remote_networks() if n not in bad]
        # the VPN address of the server is always reachable
        for address in self.config["addresses"]:
            iface = ipaddress.ip_interface(address)
            if iface.network.prefixlen < iface.max_prefixlen:
                net = str(iface.network)
                if net not in nets and not any(
                    ipaddress.ip_network(net).overlaps(ipaddress.ip_network(o))
                    for o in self.local
                ):
                    nets.append(net)
        return nets

    async def detect_networks(self):
        self.local = await utils.run_blocking(
            functools.partial(local_networks, self.interface)
        )
        self.conflicts = conf.overlaps(self.remote_networks(), self.local)

    def problems(self):
        result = [
            f"remote network {net} is the same as the local network {local}: "
            "it can't be reached through the VPN, change the network of one "
            "of the two sites in its router"
            for net, local in self.conflicts
        ]
        if self.services_mode() and not (
            self.selected_services() or self.custom_domains()
        ):
            result.append("no service selected: choose them on the device page")
        elif self.config and not self.full_tunnel() and not self.allowed_ips():
            result.append(
                "no remote network to route, set attr remote_networks "
                "(e.g. 192.168.2.0/24)"
            )
        return result

    # --- helper ---

    def helper_config(self):
        peer = self.config["peer"]
        return {
            "interface": self.interface,
            "private_key": self.config["private_key"],
            "addresses": self.config["addresses"],
            # DNS of the other side only when everything goes through the
            # VPN, otherwise this computer would lose its name resolution
            # when the tunnel is down
            "dns": self.config["dns"] if self.full_tunnel() else [],
            "mtu": self.config.get("mtu"),
            "share_network": self._attr_share_network == "on",
            "remote_networks": [
                n for n in self.split_networks() if not conf.is_default_route(n)
            ]
            if not self.full_tunnel()
            else [],
            "services": self.services_config(),
            "devices": {"addresses": self.device_addresses()}
            if self.devices_mode()
            else None,
            "hotspot": {
                "interface": self.config["hotspot"]["interface"],
                "all": self.hotspot_all(),
            }
            if self.config.get("hotspot")
            else None,
            "peer": {
                "public_key": peer["public_key"],
                "preshared_key": peer.get("preshared_key"),
                "host": peer["host"],
                "port": peer["port"],
                "allowed_ips": self.allowed_ips(),
                "keepalive": peer.get("keepalive") or conf.DEFAULT_KEEPALIVE,
            },
        }

    def services_config(self):
        if not self.services_mode():
            return None
        ids = self.selected_services()
        domains = self.catalog.domains(ids, self.custom_domains())
        networks = self.catalog.networks(ids)
        if not domains and not networks:
            return None
        return {"domains": domains, "networks": networks}

    async def update_catalog(self, force_apply=False):
        """fresh domain lists of the selected services (weekly)"""
        if self.session is None:
            import aiohttp

            self.session = aiohttp.ClientSession()
        changed = await self.catalog.update(self.session, self.selected_services())
        if changed:
            await utils.run_blocking(functools.partial(self.catalog.save))
        if (changed or force_apply) and self.services_mode():
            await self.apply_and_check()

    async def catalog_loop(self):
        while True:
            if self.config and self.services_mode():
                await self.update_catalog()
            await asyncio.sleep(CATALOG_INTERVAL)

    async def apply(self):
        """writes the configuration and starts the tunnel if wanted, the
        error text or None"""
        if not self.config or self.helper_problem:
            return None
        if not self.config.get("wanted", True):
            return None
        if self.external:
            async with self._lock:
                code, out = await self.run_helper("client-start-other", self.external)
            if code != 0:
                await self.set_readings(
                    "error: " + last_line(out), lastError=out[-500:]
                )
                return last_line(out) or "starting the VPN failed"
            return None
        if self.services_mode() and not self.services_config():
            return "no service selected: choose them on the device page"
        if not self.allowed_ips():
            return "no remote network to route, set attr remote_networks"
        async with self._lock:
            code, out = await self.run_helper(
                "client-apply", stdin=json.dumps(self.helper_config())
            )
        self.notes = [
            line.strip() for line in out.splitlines() if code == 0 and "ignored" in line
        ]
        if code != 0:
            await self.set_readings("error: " + last_line(out), lastError=out[-500:])
            return last_line(out) or "starting the VPN failed"
        self.started_at = time.time()
        return None

    async def apply_and_check(self):
        await self.detect_networks()
        await self.update_info()
        await self.apply()
        self.reconnect_now()

    # --- readings ---

    async def update_info(self):
        if not self.config:
            return
        peer = self.config["peer"]
        host = peer["host"]
        if ":" in host:
            host = f"[{host}]"
        await self.set_readings(
            server=f"{host}:{peer['port']}",
            vpn_address=", ".join(self.config["addresses"]),
            remote_networks=", ".join(self.remote_networks()) or "-",
            routed=", ".join(self.allowed_ips()) or "-",
            interface=self.interface,
            problem="; ".join(self.problems()) or "none",
        )

    # --- main loop ---

    async def start(self):
        await self.load_config()
        await utils.run_blocking(functools.partial(self.catalog.load))
        self.create_async_task(self.catalog_loop())
        await self.detect_networks()
        self._started = True
        if not self.config:
            await self.set_readings(NOT_CONFIGURED)
        else:
            await self.update_info()
        if not await self.check_helper():
            await self.try_sudo_setup()
        while not await self.check_helper():
            await asyncio.sleep(SETUP_INTERVAL)
        if not self.config:
            # the state of the setup is gone now
            await self.set_readings(NOT_CONFIGURED)
        await self.find_tunnels()
        adopted = await self.adopt_found()
        await self.check_wifi()
        if self.config.get("wanted", True) and not adopted:
            await self.apply()
        self.poll(
            self.update_status,
            lambda: max(5, int(self._attr_interval or 30)),
            message="VPN connection down, retrying in the background",
        )

    async def update_status(self):
        if self.helper_problem or not self.config:
            return
        if not self.config.get("wanted", True):
            await self.set_readings("disconnected")
            return
        try:
            await self.check_tunnel()
        except TunnelDown:
            if self.down_since is None:
                self.down_since = time.time()
            await self.notify_down()
            raise
        if self.down_since is not None or self.notified:
            self.down_since = None
            await self.notify_up()

    async def check_tunnel(self):
        code, out = await self.run_helper("client-status", self.interface, limit=30)
        now = time.time()
        if code != 0:
            await self.set_readings("not running, restarting")
            await self.restart()
            raise TunnelDown(f"VPN interface not running: {last_line(out)}")
        self.status = parse_status(out)
        handshake = self.status.get("handshake", 0)
        traffic = {
            "received_mb": server.megabytes(self.status.get("rx", 0)),
            "sent_mb": server.megabytes(self.status.get("tx", 0)),
            "last_handshake": server.format_time(handshake),
        }
        if handshake and now - handshake < STALE_SECONDS:
            await self.set_readings("connected", **traffic)
            await self.notify_up()
            return
        if now - self.started_at < CONNECT_GRACE:
            await self.set_readings("connecting", **traffic)
            if self.down_since is None:
                return
            raise TunnelDown("waiting for the first handshake")
        await self.set_readings("no connection, retrying", **traffic)
        server_name = self.config["peer"]["host"]
        await self.restart()
        raise TunnelDown(f"no answer from the VPN server {server_name}")

    async def restart(self):
        """restart of the tunnel: the server name is resolved again (new IP
        of a DynDNS name), the handshake starts again"""
        if self.external:
            command = ("client-restart-other", self.external)
        else:
            command = ("client-connect", self.interface)
        async with self._lock:
            code, out = await self.run_helper(*command)
        if code != 0:
            self.logger.debug(f"VPN restart failed: {last_line(out)}")
        self.started_at = time.time()

    async def notify_down(self):
        if (
            self.notified
            or not self._attr_notifications
            or time.time() - self.down_since < NOTIFY_AFTER
        ):
            return
        self.notified = True
        name = self.hash["NAME"]
        server_name = self.config["peer"]["host"]
        await notify.publish(
            self.hash,
            "down",
            {"DE": f"VPN {name} getrennt", "EN": f"VPN {name} disconnected"},
            message={
                "DE": f"Keine Verbindung zum VPN-Server {server_name}, "
                "fhempy versucht es weiter.",
                "EN": f"No connection to the VPN server {server_name}, "
                "fhempy keeps trying.",
            },
            level="warning",
            actions=[
                notify.action(
                    {"DE": "Neu verbinden", "EN": "Reconnect"},
                    f"set {name} reconnect",
                )
            ],
        )

    async def notify_up(self):
        self.notified = False
        await notify.resolved(self.hash, "down")

    # --- set / get ---

    async def set_import(self, hash, params):
        try:
            parsed = conf.parse(params.get("config"))
        except conf.ConfError as err:
            return str(err)
        return await self.use_config(parsed)

    async def set_read_qr(self, hash, params):
        """the configuration of the WireGuard QR code in a photo, for the
        device page (the browser can't read it or found nothing)"""
        text, error = await read_wireguard_qr(params.get("image"), self.logger)
        if error:
            return f"ERROR: {error}"
        try:
            conf.parse(text)
        except conf.ConfError as err:
            return f"ERROR: {err}"
        return "CONF:" + text

    async def use_config(self, parsed, adopted=None):
        """the new configuration, the error text or "" """
        # a taken over tunnel keeps its name (no second tunnel)
        current = adopted or str(self.config.get("interface") or "")
        parsed["interface"] = current or interface_name(self.hash["NAME"])
        parsed["wanted"] = True
        parsed["imported"] = int(time.time())
        if adopted:
            parsed["adopted"] = adopted
        self.config = parsed
        await self.save_config()
        await self.detect_networks()
        await self.update_info()
        if self.helper_problem:
            await self.set_readings(
                "setup needed: run the command shown on the device page"
            )
            return ""
        await self.set_readings("connecting")
        error = await self.apply()
        self.down_since = None
        self.reconnect_now()
        return f"VPN could not be started: {error}" if error else ""

    # --- tunnels set up by hand (e.g. wg0) ---

    # --- own Wi-Fi (hotspot) ---

    async def check_wifi(self):
        if self.helper_problem:
            return
        code, out = await self.run_helper("client-wifi", limit=30)
        try:
            self.wifi = json.loads(out) if code == 0 else {}
        except ValueError:
            self.wifi = {}

    async def set_hotspot(self, hash, params):
        error = self.check_ready() or self.own_tunnel_error()
        if error:
            return error
        await self.check_wifi()
        if not self.wifi.get("interface"):
            return "This computer has no Wi-Fi"
        if not self.wifi.get("free") and not self.config.get("hotspot"):
            return (
                "The Wi-Fi of this computer is its own connection to the "
                "network, it can't be a hotspot at the same time"
            )
        ssid = str(params.get("ssid") or "fhempy-VPN")
        password = str(params.get("password") or wifi_password())
        hotspot = {
            "interface": self.wifi["interface"],
            "ssid": ssid,
            "password": password,
        }
        async with self._lock:
            code, out = await self.run_helper(
                "client-hotspot-up", stdin=json.dumps(hotspot), limit=60
            )
        if code != 0:
            return "Hotspot failed: " + last_line(out)
        self.config["hotspot"] = {**hotspot, "own": True}
        await self.save_config()
        await self.apply_hotspot_delay()
        if self.hotspot_power() != "high":
            await self.apply_hotspot_power()
        await self.apply_and_check()
        return ""

    async def set_hotspot_adopt(self, hash, params):
        error = self.check_ready() or self.own_tunnel_error()
        if error:
            return error
        await self.check_wifi()
        name = str(params.get("name") or "")
        found = next(
            (h for h in self.wifi.get("hotspots", []) if h.get("name") == name),
            None,
        )
        if found is None:
            return f"No hotspot {name} found"
        self.config["hotspot"] = {
            "interface": found.get("interface") or self.wifi.get("interface"),
            "ssid": found.get("ssid", ""),
            "adopted": name,
            "kind": found.get("kind", ""),
        }
        await self.save_config()
        if self.hotspot_delay_minutes():
            await self.apply_hotspot_delay()
        if self.hotspot_power() != "high":
            await self.apply_hotspot_power()
        await self.apply_and_check()
        return ""

    async def set_hotspot_off(self, hash, params):
        hotspot = self.config.get("hotspot")
        if not hotspot:
            return "No hotspot"
        if hotspot.get("own") and not self.helper_problem:
            await self.run_helper("client-hotspot-down")
        elif self.hotspot_connection():
            # the adopted hotspot as before: starts with the computer, power
            # as the chip decides
            if self.hotspot_delay_minutes():
                await self.run_helper(
                    "client-hotspot-delay", "0", self.hotspot_connection()
                )
            if self.hotspot_power() != "high":
                await self.apply_hotspot_power("high")
        del self.config["hotspot"]
        await self.save_config()
        await self.apply_and_check()
        await self.check_wifi()
        return ""

    async def find_tunnels(self):
        """client tunnels in /etc/wireguard which fhempy didn't set up"""
        if self.helper_problem:
            return
        code, out = await self.run_helper("client-list", limit=30)
        try:
            found = json.loads(out) if code == 0 else []
        except ValueError:
            found = []
        own = self.config.get("interface") if self.config.get("adopted") else None
        self.found = [
            t
            for t in found
            if isinstance(t, dict) and t.get("name") and t["name"] != own
        ]
        if not self.config and self.found:
            names = ", ".join(t["name"] for t in self.found)
            await self.set_readings(
                f"found {names}: use it on the device page (set adopt)"
            )

    async def adopt_found(self):
        """the running connection of this computer is simply used further"""
        if self.config or self.managing:
            return False
        # a stopped one is not started by itself, several: the user chooses
        running = [t for t in self.found if t.get("running")]
        if len(running) != 1:
            return False
        error = await self.use_existing(running[0]["name"])
        if error:
            self.logger.warning(error)
        return True

    async def set_adopt(self, hash, params):
        """uses a tunnel set up by hand as it is: it keeps running"""
        if self.helper_problem:
            return "Please run the setup shown on the device page first"
        if self.config:
            return "This device has a VPN already, set remove first"
        return await self.use_existing(str(params.get("name") or ""))

    async def export_tunnel(self, name):
        """(configuration, error text) of a tunnel in /etc/wireguard"""
        code, out = await self.run_helper("client-export", name, limit=30)
        if code != 0:
            return None, f"{name} can't be used: {last_line(out)}"
        try:
            return conf.parse(out), ""
        except conf.ConfError as err:
            return None, f"{name} can't be used: {err}"

    async def use_existing(self, name):
        parsed, error = await self.export_tunnel(name)
        if error:
            return error
        parsed["interface"] = name
        parsed["external"] = name
        parsed["wanted"] = True
        parsed["imported"] = int(time.time())
        self.config = parsed
        await self.save_config()
        self.found = [t for t in self.found if t["name"] != name]
        await self.detect_networks()
        await self.update_info()
        await self.set_readings("connecting")
        # starts it only if it isn't running
        error = await self.apply()
        self.started_at = time.time()
        self.down_since = None
        self.reconnect_now()
        return f"{name} could not be started: {error}" if error else ""

    async def take_over_device_rules(self, parsed):
        """its own rules for devices (e.g. via_home of the module wireguard)
        become traffic devices"""
        rules = parsed.get("device_rules")
        if not rules:
            return
        addresses = "" if rules.get("all") else ",".join(rules.get("addresses", []))
        await self.set_traffic("devices", addresses)

    async def set_traffic(self, traffic, devices):
        """attr traffic and devices, also right away for the next apply"""
        name = self.hash["NAME"]
        for attr, value in (("traffic", traffic), ("devices", devices)):
            if value:
                await fhem.CommandAttr(self.hash, f"{name} {attr} {value}")
            else:
                await fhem.CommandDeleteAttr(self.hash, f"{name} {attr}")
        self._attr_traffic = traffic or "remote"
        self._attr_devices = devices or ""

    async def set_manage(self, hash, params):
        """fhempy takes the tunnel used as it is over completely: its
        configuration is imported, the old tunnel is stopped (its file
        stays)"""
        name = self.external
        if not name:
            return "Nothing to do: fhempy manages this VPN already"
        if self.helper_problem:
            return "Please run the setup shown on the device page first"
        parsed, error = await self.export_tunnel(name)
        if error:
            self.manage_error = error
            return error
        old = self.config
        old_attrs = (self._attr_traffic, self._attr_devices)
        # while the config is empty, nothing else may adopt the tunnel again
        self.managing = True
        try:
            self.config = {}
            await self.take_over_device_rules(parsed)
            # both would add the same routes
            await self.run_helper("client-stop-other", name)
            error = await self.use_config(parsed, adopted=name)
        finally:
            self.managing = False
        if error:
            # its own file again (if fhempy wrote it already) and running
            await self.run_helper("client-restore", name)
            await self.set_traffic(*old_attrs)
            self.config = old
            await self.save_config()
            await self.update_info()
            self.reconnect_now()
            self.manage_error = f"{error} ({name} runs again as before)"
            self.logger.warning(f"set manage: {self.manage_error}")
            return self.manage_error
        self.manage_error = ""
        return ""

    # --- what goes through the VPN ---

    async def set_route(self, hash, params):
        if self.own_tunnel_error():
            return self.own_tunnel_error()
        what = str(params.get("what") or "")
        if what not in TRAFFIC_OPTIONS:
            return "route: " + ", ".join(TRAFFIC_OPTIONS)
        await fhem.CommandAttr(self.hash, f"{self.hash['NAME']} traffic {what}")
        return ""

    async def set_services(self, hash, params):
        if self.own_tunnel_error():
            return self.own_tunnel_error()
        value = str(params.get("ids") or "")
        ids = services.parse_ids(value)
        unknown = [
            v
            for v in value.replace(";", ",").split(",")
            if v.strip()
            and v.strip().lower() not in services.SERVICES
            and v.strip().lower() != "none"
        ]
        if unknown:
            return f"Unknown service {', '.join(unknown)}, known: " + ", ".join(
                services.SERVICES
            )
        name = self.hash["NAME"]
        if ids:
            await fhem.CommandAttr(self.hash, f"{name} services {','.join(ids)}")
        else:
            await fhem.CommandDeleteAttr(self.hash, f"{name} services")
        return ""

    async def set_test(self, hash, params):
        """looks up a domain of each service at dnsmasq of this computer and
        asks the helper if its address goes through the tunnel"""
        if not self.services_mode():
            return "Only for: set NAME route services"
        error = self.check_ready()
        if error:
            return error
        results = {}
        for sid in self.selected_services():
            results[sid] = await self.test_service(services.TEST_DOMAIN[sid])
        for domain in self.custom_domains():
            results[domain] = await self.test_service(domain)
        self.test_results = results
        failed = [k for k, ok in results.items() if not ok]
        if not results:
            return "No service selected"
        return (
            "All services go through the VPN"
            if not failed
            else ("Not through the VPN: " + ", ".join(failed))
        )

    async def test_service(self, domain):
        try:
            addresses = await services.resolve(domain)
        except (OSError, IndexError, ValueError):
            return False
        for address in addresses[:3]:
            code, out = await self.run_helper(
                "client-check", self.interface, address, limit=20
            )
            try:
                result = json.loads(out) if code == 0 else {}
            except ValueError:
                result = {}
            if result.get("in_set") and result.get("routed"):
                return True
        return False

    def check_ready(self):
        if not self.config:
            return "Import a configuration first (device page)"
        if self.helper_problem:
            return "Please run the setup shown on the device page first"
        return None

    async def set_connect(self, hash, params):
        error = self.check_ready()
        if error:
            return error
        self.config["wanted"] = True
        await self.save_config()
        await self.set_readings("connecting")
        error = await self.apply()
        self.down_since = None
        self.reconnect_now()
        return f"VPN could not be started: {error}" if error else ""

    async def set_reconnect(self, hash, params):
        error = self.check_ready()
        if error:
            return error
        if not self.config.get("wanted", True):
            return await self.set_connect(hash, params)
        await self.set_readings("connecting")
        await self.restart()
        self.reconnect_now()
        return ""

    async def set_disconnect(self, hash, params):
        error = self.check_ready()
        if error:
            return error
        self.config["wanted"] = False
        await self.save_config()
        if self.external:
            command = ("client-stop-other", self.external)
        else:
            command = ("client-disconnect", self.interface)
        async with self._lock:
            code, out = await self.run_helper(*command)
        if code != 0:
            return "Disconnect failed: " + last_line(out)
        self.down_since = None
        await self.notify_up()
        await self.set_readings("disconnected")
        return ""

    async def set_remove(self, hash, params):
        # a tunnel used as it is stays as it is, fhempy only forgets it
        if not self.helper_problem and self.config and not self.external:
            async with self._lock:
                code, out = await self.run_helper("client-remove", self.interface)
            if code != 0:
                return "Remove failed: " + last_line(out)
        self.config = {}
        await utils.run_blocking(functools.partial(remove_file, self.state_file()))
        await self.notify_up()
        await self.set_readings(NOT_CONFIGURED, problem="none")
        await self.find_tunnels()
        return ""

    async def get_config(self, hash, params):
        if not self.config:
            return "No configuration imported yet"
        if self.external:
            return (
                f"Used as it is: /etc/wireguard/{self.external}.conf "
                "(set manage lets fhempy manage it)"
            )
        text = helper.client_render(helper.client_check_config(self.helper_config()))
        return text.replace(self.config["private_key"], "(hidden)")

    # --- automatic setup via SSH ---

    async def set_setup(self, hash, params):
        if not params.get("user") or not params.get("password"):
            return "Usage: set NAME setup user=pi password=..."
        if self.setup_task and not self.setup_task.done():
            return "The setup is already running"
        self.setup_task = self.create_async_task(
            self.setup_via_ssh(str(params["user"]), str(params["password"]))
        )
        return ""

    def log_line(self, line):
        self.setup_lines.append(str(line)[:200])
        del self.setup_lines[:-LOG_LINES]

    async def setup_via_ssh(self, user, password):
        self.setup_lines = []
        await self.report_setup("connecting to this computer via SSH")
        try:
            await self.install_requirements()
            await remote.install_helper(
                "127.0.0.1",
                user,
                password,
                self.helper_source(),
                self.user,
                self.log_line,
            )
        except remote.RemoteError as err:
            await self.report_setup(f"failed: {err}")
            return
        await self.report_setup("done")
        if not await self.check_helper():
            return
        await self.find_tunnels()
        if self.config.get("wanted", True):
            await self.apply()
            self.reconnect_now()

    # --- FHEMWEB ---

    def detail_html(self):
        if not self._started:
            return ""
        parts = [STYLE]
        if self.helper_problem and self.helper_problem != "not checked yet":
            parts.append(self.setup_html())
        if not self.config and self.found:
            parts.append(self.found_html())
        if self.config:
            parts.append(self.status_html())
            parts.append(
                "<details class='wgcCard'><summary>Import another "
                "configuration</summary>" + self.import_form() + "</details>"
            )
        else:
            parts.append(
                "<div class='wgcCard'><h4>Connect to a VPN server</h4><p>Get "
                "the WireGuard configuration of the other side: FRITZ!Box "
                "(Internet &gt; Permit Access &gt; VPN (WireGuard) &gt; Add "
                "connection, <i>connect networks</i> or <i>single device</i>), "
                "OpenWrt, your VPN provider or the fhempy module wireguard "
                "(device page of the site). Then paste it, choose the .conf "
                "file or a photo of its QR code.</p>" + self.import_form() + "</div>"
            )
        return "".join(parts)

    def found_html(self):
        rows = []
        for tunnel in self.found:
            running = "running" if tunnel.get("running") else "stopped"
            rows.append(
                f"<tr><td><b>{html.escape(str(tunnel['name']))}</b></td><td>"
                f"{html.escape(str(tunnel.get('endpoint', '')))}</td><td>"
                f"{running}</td><td>"
                + self.command_button(f"adopt {tunnel['name']}", "Use it")
                + "</td></tr>"
            )
        return (
            "<div class='wgcCard'><h4>VPN connections on this computer</h4>"
            "<p>These WireGuard connections are already set up on this "
            "computer. Choose the one to use: it keeps running as it is, "
            "fhempy watches and reconnects it from now on.</p><table class='wgcTable'><tr><th>Name"
            "</th><th>VPN server</th><th>Status</th><th></th></tr>"
            + "".join(rows)
            + "</table></div>"
        )

    def import_form(self):
        name = html.escape(json.dumps(self.hash["NAME"]).replace("<", JSON_LT))
        return (
            "<form class='wgcImport' data-dev='"
            + html.escape(self.hash["NAME"])
            + "' onsubmit='return wgcImport(this,"
            + name
            + ")'>"
            "<textarea name='conf' rows='8' placeholder='[Interface]&#10;"
            "PrivateKey = ...&#10;Address = ...&#10;&#10;[Peer]&#10;"
            "PublicKey = ...&#10;Endpoint = ...&#10;AllowedIPs = ...'></textarea>"
            "<div class='wgcRow'><label>.conf file <input type='file' "
            "accept='.conf,text/plain' onchange='wgcFile(this)'></label>"
            "<label>QR code (photo) <input type='file' accept='image/*' "
            "capture='environment' onchange='wgcQr(this," + name + ")'></label>"
            "</div><small>Tip: a screenshot of the QR code can also be pasted "
            "into the text box.</small><br>"
            "<small class='wgcMsg'></small>"
            "<button type='submit'>Connect</button></form>" + IMPORT_SCRIPT
        )

    def status_html(self):
        state = html.escape(self.state)
        inform = html.escape(self.hash["NAME"])
        peer = self.config["peer"]
        rows = [
            ("Status", f"<span informId='{inform}-state'>{state}</span>"),
            ("VPN server", html.escape(f"{peer['host']}:{peer['port']}")),
            ("VPN address", html.escape(", ".join(self.config["addresses"]))),
            ("Through the VPN", html.escape(self.routed_text())),
            (
                "Last handshake",
                f"<span informId='{inform}-last_handshake'>"
                f"{html.escape(server.format_time(self.status.get('handshake', 0)))}"
                "</span>",
            ),
        ]
        table = "".join(
            f"<tr><th>{label}</th><td>{value}</td></tr>" for label, value in rows
        )
        notes = [
            f"<div class='wgcWarn'>{html.escape(p)}</div>" for p in self.problems()
        ]
        # after manage the user handed it over on purpose, routes and rules
        # for devices were taken over
        if (
            self.config.get("ignored")
            and not self.external
            and not self.config.get("adopted")
        ):
            notes.append(
                self.note_html(
                    "Not taken over from the configuration: "
                    f"{html.escape(', '.join(sorted(set(self.config['ignored']))))} "
                    "(commands and routing tables, fhempy sets up the routing "
                    "itself)."
                )
            )
        if self.external:
            notes.append(self.external_html())
        elif conf.wants_all_traffic(self.config) and self.remote_mode():
            notes.append(
                self.note_html(
                    "The configuration would send all "
                    "traffic through the VPN. Only the remote network goes "
                    "through it, the internet of this computer stays direct. "
                    f"<code>attr {inform} traffic all</code> changes it."
                )
            )
        notes += [self.note_html(html.escape(n)) for n in self.notes]
        card = (
            "<div class='wgcCard'><h4>VPN connection</h4>"
            f"<table class='wgcTable'>{table}</table>{''.join(notes)}"
        )
        if self.external:
            return card + f"{self.buttons_html()}</div>"
        return (
            card
            + f"{self.share_html()}{self.buttons_html()}</div>"
            + self.traffic_html()
            + self.hotspot_html()
        )

    def external_html(self):
        name = html.escape(self.external)
        warning = ""
        if self.config.get("device_rules"):
            warning = (
                "<br>It also sends the internet of devices of this network "
                "through the VPN: fhempy keeps this (<i>Devices of this "
                "network</i>). "
            )
        error = ""
        if self.manage_error:
            error = (
                "<div class='wgcWarn'>Managing it did not work: "
                f"{html.escape(self.manage_error)}</div>"
            )
        return error + (
            f"<div class='wgcNote'>The connection <b>{name}</b> of this "
            "computer is used as it is (/etc/wireguard/"
            f"{name}.conf): fhempy watches it and reconnects it, nothing of "
            "it is changed. To choose what goes through the VPN (e.g. only "
            "some services) or for an own Wi-Fi, fhempy has to manage it. "
            + warning
            + self.command_button("manage", "Let fhempy manage it")
            + "</div>"
        )

    def hotspot_html(self):
        """own Wi-Fi whose devices go through the VPN"""
        name = self.hash["NAME"]
        hotspot = self.config.get("hotspot")
        if hotspot:
            qr = ""
            password = ""
            if hotspot.get("password"):
                password = f"<br>Password: <b>{html.escape(hotspot['password'])}</b>"
                qr = server.qr_image(wifi_qr_text(hotspot["ssid"], hotspot["password"]))
            how = (
                "Everything of its devices goes through the VPN."
                if self.hotspot_all()
                else "Its devices use the VPN like set above."
            )
            off = self.js_set(f"set {name} hotspot_off")
            return (
                "<div class='wgcCard'><h4>Wi-Fi for the VPN</h4><table><tr><td>"
                f"{qr}</td><td style='vertical-align:top;padding-left:12px'>"
                f"Wi-Fi name: <b>{html.escape(hotspot.get('ssid') or '?')}</b>"
                f"{password}<br><br>Connect the TV, tablet... to this Wi-Fi "
                f"(scan the code with the phone). {how}<br><br>"
                f"{self.hotspot_delay_html()}"
                f"<button type='button' onclick=\"{off}\">"
                "Switch the Wi-Fi off</button></td></tr></table></div>"
            )
        if not self.wifi.get("interface"):
            return ""
        found = "".join(
            f"<li><b>{html.escape(h.get('ssid') or h.get('name', ''))}</b> "
            "<button type='button' onclick=\""
            + self.js_set(f"set {name} hotspot_adopt {h.get('name', '')}")
            + '">Use it for the VPN</button></li>'
            for h in self.wifi.get("hotspots", [])
            if re.match(r"^[A-Za-z0-9_.-]{1,64}$", str(h.get("name", "")))
        )
        if found:
            found = (
                "<p>This computer already has a Wi-Fi hotspot. Its devices can "
                f"go through the VPN:</p><ul>{found}</ul>"
            )
        if not self.wifi.get("free"):
            return (
                "<div class='wgcCard'><h4>Wi-Fi for the VPN</h4>"
                f"{found}<p>The Wi-Fi of this computer is its own connection "
                "to the network, so it can't be a hotspot. Connect this "
                "computer with a network cable to use it.</p></div>"
            )
        return (
            "<div class='wgcCard'><h4>Wi-Fi for the VPN</h4>"
            f"{found}<p>This computer can open its own Wi-Fi: every device in "
            "it (e.g. a TV) goes through the VPN, nothing to set on the "
            "device.</p><form onsubmit=\"return wgcCmd('set ' + "
            + html.escape(json.dumps(name))
            + " + ' hotspot ssid=' + this.s.value.replace(/\\s/g, '_'))\">"
            "<label>Wi-Fi name <input name='s' value='fhempy-VPN' "
            "maxlength='32'></label> <button type='submit'>Create Wi-Fi"
            "</button></form><small>The password is created for you and shown "
            "here with a QR code.</small></div>"
        )

    def hotspot_delay_html(self):
        """when the Wi-Fi starts after the computer started"""
        if self.hotspot_connection() is None:
            return ""
        name = self.hash["NAME"]
        current = self.hotspot_delay_minutes()
        choices = sorted({0, 2, 5, 10, 30, current})
        options = "".join(
            f"<option value='{m}'{' selected' if m == current else ''}>"
            + ("right away" if m == 0 else f"{m} minutes later")
            + "</option>"
            for m in choices
        )
        command = html.escape(json.dumps(f"attr {name} hotspot_delay "))
        error = ""
        if self.hotspot_delay_error:
            error = (
                f"<div class='wgcWarn'>{html.escape(self.hotspot_delay_error)}</div>"
            )
        power = self.hotspot_power()
        power_options = "".join(
            f"<option value='{key}'{' selected' if key == power else ''}>"
            f"{label}</option>"
            for key, label in POWER_LEVELS.items()
        )
        power_command = html.escape(json.dumps(f"attr {name} hotspot_power "))
        if self.hotspot_power_note:
            error += (
                f"<div class='wgcNote'>{html.escape(self.hotspot_power_note)}</div>"
            )
        return (
            "<label>Start the Wi-Fi when the computer starts: <select "
            f'onchange="wgcCmd({command} + this.value)">{options}</select>'
            "</label><br><small>Later saves power while the computer "
            "starts.</small><br><label>Transmit power: <select "
            f'onchange="wgcCmd({power_command} + this.value)">{power_options}'
            "</select></label><br><small>Lower: less power, shorter range."
            f"</small>{error}<br><br>"
        )

    def js_set(self, command):
        """onclick: FHEM command, reload the page after"""
        cmd = json.dumps(command).replace("<", JSON_LT)
        return html.escape(f"wgcCmd({cmd})", quote=True)

    def traffic_html(self):
        """tiles: the network there, everything, devices, some services"""
        name = self.hash["NAME"]
        current = self._attr_traffic or "remote"
        tiles = [
            (
                "remote",
                "🏠",
                "Only the network there",
                "Reach the devices at the other place. Internet stays direct.",
            ),
            (
                "all",
                "🌍",
                "Everything",
                "All internet of this computer goes through the VPN.",
            ),
            (
                "devices",
                "📡",
                "Devices of this network",
                "e.g. a TV with the internet of the other place: all internet "
                "of the devices with this computer as router goes through the "
                "VPN, this computer itself stays direct.",
            ),
            (
                "services",
                "📺",
                "Only some services",
                "e.g. Austrian TV abroad: only these services through the VPN, "
                "the rest stays direct.",
            ),
        ]
        cells = "".join(
            f"<button type='button' class='wgcTile{' wgcOn' if key == current else ''}'"
            f' onclick="{self.js_set(f"set {name} route {key}")}">'
            f"<span class='wgcIcon'>{icon}</span><b>{title}</b><small>{text}</small>"
            "</button>"
            for key, icon, title, text in tiles
        )
        body = ""
        if current == "services":
            body = self.services_html()
        elif current == "devices":
            body = self.devices_html()
        return (
            "<div class='wgcCard'><h4>What should go through the VPN?</h4>"
            f"<div class='wgcTiles'>{cells}</div>{body}</div>" + CMD_SCRIPT
        )

    def devices_html(self):
        lan_ip = html.escape(server.network.local_ip() or "the IP of this computer")
        addresses = self.device_addresses()
        which = (
            "Only these devices: <b>" + html.escape(", ".join(addresses)) + "</b>"
            if addresses
            else "All devices which use this computer as router"
        )
        return (
            f"<p>{which} send their internet through the VPN "
            f"(<code>attr {html.escape(self.hash['NAME'])} devices</code> "
            "chooses single devices). Devices of this network stay reachable "
            "directly.</p><p><b>On the device</b> (e.g. TV, network "
            f"settings, manual): router / gateway <b>{lan_ip}</b>. Or for "
            "all devices in the DHCP settings of the router.</p>"
        )

    def services_html(self):
        name = self.hash["NAME"]
        selected = self.selected_services()
        tiles = []
        for sid in services.ordered(country()):
            info = services.SERVICES[sid]
            on = sid in selected
            new = [s for s in selected if s != sid] if on else selected + [sid]
            command = f"set {name} services {','.join(new) or 'none'}"
            mark = ""
            if sid in self.test_results:
                mark = " ✅" if self.test_results[sid] else " ❌"
            tiles.append(
                f"<button type='button' class='wgcSvc{' wgcOn' if on else ''}' "
                f"data-name='{html.escape(info['name'].lower())}' "
                f"onclick=\"{self.js_set(command)}\"><span class='wgcLogo' "
                f"style='background:{info['color']}'>"
                f"{html.escape(info['name'][0])}</span>"
                f"{html.escape(info['name'])}{mark}</button>"
            )
        presets = "".join(
            "<button type='button' class='wgcChip' onclick=\""
            + self.js_set(
                f"set {name} services "
                + ",".join(dict.fromkeys(selected + preset["services"]))
            )
            + f'">+ {html.escape(preset["name"]["EN"])}</button>'
            for preset in services.PRESETS.values()
        )
        custom = ", ".join(self.custom_domains())
        lan_ip = html.escape(
            server.network.local_ip() or "the address of this computer"
        )
        tests = "".join(
            f"<li>{html.escape(k)}: {'✅ through the VPN' if ok else '❌ not through the VPN'}</li>"
            for k, ok in self.test_results.items()
            if k not in services.SERVICES
        )
        return (
            f"<p><b>Quick choice:</b> {presets}</p>"
            "<input class='wgcSearch' type='search' placeholder='Search service' "
            "oninput='wgcFilter(this)'>"
            f"<div class='wgcSvcs'>{''.join(tiles)}</div>"
            "<details><summary>Own web addresses</summary><form "
            "onsubmit=\"return wgcCmd('attr ' + "
            + html.escape(json.dumps(name))
            + " + ' custom_domains ' + (this.d.value.replace(/\\s+/g, ',') || '-'))\">"
            f"<input name='d' value='{html.escape(custom)}' placeholder="
            "'example.com, other.org'> <button type='submit'>Save</button>"
            "</form></details>"
            "<div class='wgcNote'><b>Which devices:</b> every device which "
            "uses this computer as router. On the device (e.g. TV: network "
            "settings, manual), set <b>router / gateway</b> and <b>DNS</b> "
            f"to <b>{lan_ip}</b>. Everything else of that device stays "
            "direct.</div>"
            f"<button type='button' onclick=\"{self.js_set(f'set {name} test')}\">"
            f"Test now</button><ul>{tests}</ul>"
        )

    def routed_text(self):
        if self.external:
            return ", ".join(self.allowed_ips()) or "nothing"
        if self.full_tunnel():
            return "everything (attr traffic all)"
        if self.devices_mode():
            addresses = self.device_addresses()
            return "internet of " + (
                ", ".join(addresses)
                if addresses
                else "all devices with this computer as router"
            )
        if self.services_mode():
            names = [services.SERVICES[s]["name"] for s in self.selected_services()]
            names += self.custom_domains()
            return "services: " + (", ".join(names) or "none selected yet")
        return ", ".join(self.allowed_ips()) or "nothing"

    def share_html(self):
        if (
            self._attr_share_network != "on"
            or self.full_tunnel()
            or self.services_mode()
        ):
            return ""
        lan_ip = server.network.local_ip()
        nets = [n for n in self.allowed_ips() if ":" not in n]
        rows = "".join(
            f"<li>network <b>{html.escape(n)}</b>, gateway <b>"
            f"{html.escape(lan_ip or 'IP of this computer')}</b></li>"
            for n in nets
        )
        return (
            "<div class='wgcNote'><b>Site to site:</b> so that the devices "
            "here reach the other side, add a static route in the router "
            "of this site (FRITZ!Box: Home Network &gt; Network &gt; Network "
            f"Settings &gt; IPv4 Routes):<ul>{rows}</ul>The other side "
            "reaches the devices here through this computer by itself.</div>"
        )

    def command_button(self, cmd, label):
        """button which runs set <device> <cmd>, reloads the page after"""
        command = json.dumps(f"set {self.hash['NAME']} {cmd}").replace("<", JSON_LT)
        js = html.escape(
            f"FW_cmd(FW_root+'?cmd='+encodeURIComponent({command})+'&XHR=1',"
            "function(r){if(r)FW_okDialog(r);else location.reload();})"
        )
        return f"<button type='button' onclick=\"{js}\">{label}</button> "

    def buttons_html(self):
        button = self.command_button

        if self.config.get("wanted", True):
            return (
                "<div class='wgcRow'>"
                + button("reconnect", "Reconnect")
                + button("disconnect", "Disconnect")
                + "</div>"
            )
        return "<div class='wgcRow'>" + button("connect", "Connect") + "</div>"

    def setup_html(self):
        log = ""
        if self.setup_lines:
            log = (
                "<pre class='wgcLog'>"
                + html.escape("\n".join(self.setup_lines))
                + "</pre>"
            )
        return self.setup_box_html(log)


STYLE = """<style>
.wgcCard{border:1px solid #ccc;border-radius:8px;padding:12px 14px;margin:12px 0;
max-width:640px;box-sizing:border-box}
.wgcCard h4{margin:0 0 6px}
.wgcCard p{margin:0 0 10px;opacity:.85}
.wgcCard summary{cursor:pointer;font-weight:bold}
.wgcImport textarea{width:100%;box-sizing:border-box;font-family:monospace;margin:8px 0}
.wgcRow{display:flex;flex-wrap:wrap;gap:12px;margin:8px 0}
.wgcRow label{display:flex;flex-direction:column;gap:3px}
.wgcCard button{padding:7px 16px;cursor:pointer}
.wgcTable th{text-align:left;padding:3px 12px 3px 0;vertical-align:top}
.wgcTable td{padding:3px 0}
.wgcWarn{border:1px solid #c00;border-radius:6px;padding:6px 10px;margin:8px 0}
.wgcNote{border:1px solid #c80;border-radius:6px;padding:6px 10px;margin:8px 0}
.wgcNote .wgcClose{float:right;border:0;background:none;font-size:1.3em;line-height:1;padding:0 0 0 8px;cursor:pointer}
.wgcMsg{display:block;min-height:1em;opacity:.8}
.wgcTiles{display:flex;flex-wrap:wrap;gap:10px;margin:8px 0}
.wgcTile{flex:1 1 160px;display:flex;flex-direction:column;gap:4px;text-align:left;
border:2px solid #ccc;border-radius:10px;padding:10px;background:none;color:inherit}
.wgcTile small{opacity:.75}
.wgcIcon{font-size:24px}
.wgcOn{border-color:#2a7ae2!important;background:rgba(42,122,226,.12)!important}
.wgcSvcs{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}
.wgcSvc{display:flex;align-items:center;gap:8px;border:2px solid #ccc;border-radius:10px;
padding:6px 10px!important;background:none;color:inherit;min-width:140px}
.wgcLogo{display:inline-flex;width:28px;height:28px;border-radius:6px;color:#fff;
font-weight:bold;align-items:center;justify-content:center}
.wgcChip{border:1px solid #2a7ae2;border-radius:16px;background:none;color:inherit;
padding:4px 10px!important;margin:2px}
.wgcSearch{width:100%;box-sizing:border-box;padding:6px 8px;margin:6px 0}
.wgcLog{background:#1e1e1e;color:#d4d4d4;font:12px/1.4 monospace;padding:8px;
border-radius:6px;max-height:240px;overflow:auto;white-space:pre-wrap}
</style>"""
# paste, .conf file or QR code photo (BarcodeDetector of the browser), sent
# base64 encoded so that newlines and spaces survive the set command
CMD_SCRIPT = """<script>
function wgcCmd(cmd) {
  FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", function(r) {
    if (r) FW_okDialog("<pre>" + FW_htmlQuote(r) + "</pre>");
    else location.reload();
  });
  return false;
}
function wgcFilter(input) {
  var q = input.value.toLowerCase();
  document.querySelectorAll(".wgcSvc").forEach(function(e) {
    e.style.display = e.dataset.name.indexOf(q) >= 0 ? "" : "none";
  });
}
</script>"""
IMPORT_SCRIPT = """<script>
function wgcMsg(el, text) {
  var m = el.closest("form").querySelector(".wgcMsg");
  if (m) m.textContent = text;
}
function wgcFile(input) {
  var file = input.files && input.files[0];
  if (!file) return;
  file.text().then(function(t) {
    input.closest("form").elements.namedItem("conf").value = t;
    wgcMsg(input, file.name + " loaded");
  });
}
function wgcQrText(el, text) {
  if (!text || text.indexOf("[Interface]") < 0) {
    wgcMsg(el, "This QR code is not a WireGuard configuration.");
    return;
  }
  el.closest("form").elements.namedItem("conf").value = text;
  wgcMsg(el, "QR code read, press Connect.");
}
function wgcQrServer(el, dev, file) {
  // fhempy reads a smaller copy of the photo (works in every browser)
  wgcMsg(el, "Reading the QR code ...");
  createImageBitmap(file).then(function(img) {
    var scale = Math.min(1, 1600 / Math.max(img.width, img.height));
    var canvas = document.createElement("canvas");
    canvas.width = Math.round(img.width * scale);
    canvas.height = Math.round(img.height * scale);
    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    // without "=" padding: FHEM would read "x=" as a named argument
    var b64 = canvas.toDataURL("image/jpeg", 0.92).split(",")[1].replace(/=+$/, "");
    var body = new URLSearchParams();
    body.append("cmd", "set " + dev + " read_qr " + b64);
    body.append("XHR", "1");
    var csrf = document.body.getAttribute("fwcsrf");
    if (csrf) body.append("fwcsrf", csrf);
    return fetch(FW_root, {method: "POST", body: body}).then(function(r) { return r.text(); });
  }).then(function(answer) {
    answer = (answer || "").trim();
    if (answer.indexOf("CONF:") === 0) wgcQrText(el, answer.substring(5));
    else wgcMsg(el, answer.replace(/^ERROR: /, "") || "QR code not readable.");
  }).catch(function(e) { wgcMsg(el, "QR code not readable: " + e); });
}
function wgcQrImage(el, dev, file) {
  // the browser reads it itself where it can (Chrome on Android, Safari on
  // macOS), otherwise or if it finds nothing fhempy reads it
  if (!("BarcodeDetector" in window)) { wgcQrServer(el, dev, file); return; }
  createImageBitmap(file).then(function(img) {
    return new BarcodeDetector({formats: ["qr_code"]}).detect(img);
  }).then(function(codes) {
    var text = codes.length ? codes[0].rawValue : "";
    if (text.indexOf("[Interface]") >= 0) wgcQrText(el, text);
    else wgcQrServer(el, dev, file);
  }).catch(function() { wgcQrServer(el, dev, file); });
}
function wgcQr(input, dev) {
  var file = input.files && input.files[0];
  if (file) wgcQrImage(input, dev, file);
  input.value = "";
}
if (!window.wgcPasteHooked) {
window.wgcPasteHooked = true;
document.addEventListener("paste", function(ev) {
  // a pasted screenshot of the QR code
  var form = ev.target.closest && ev.target.closest("form.wgcImport");
  if (!form || !ev.clipboardData) return;
  var items = Array.prototype.slice.call(ev.clipboardData.items || []);
  var item = items.find(function(i) { return i.type.indexOf("image/") === 0; });
  if (!item) return;
  ev.preventDefault();
  wgcQrImage(form.elements.namedItem("conf"), form.dataset.dev, item.getAsFile());
});
}
function wgcImport(form, dev) {
  var text = form.elements.namedItem("conf").value.trim();
  if (!text) { wgcMsg(form, "Paste the configuration first."); return false; }
  // without "=" padding: FHEM would read "x=" as a named argument
  var b64 = btoa(String.fromCharCode.apply(null, new TextEncoder().encode(text)))
    .replace(/=+$/, "");
  wgcMsg(form, "Connecting ...");
  FW_cmd(FW_root + "?cmd=" + encodeURIComponent("set " + dev + " import " + b64)
    + "&XHR=1", function(r) {
      if (r) { wgcMsg(form, r); FW_okDialog("<pre>" + FW_htmlQuote(r) + "</pre>"); }
      else { location.reload(); }
    });
  return false;
}
</script>"""
