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
import html
import ipaddress
import json
import os
import re
import shlex
import time

from .. import fhem, generic, utils
from ..core import notify
from ..wireguard import remote
from ..wireguard import wireguard as server
from . import conf, helper

ICON = "secur_locked"
# WireGuard renews the handshake every 2 minutes while packets flow (the
# keepalive makes sure they do): older means the tunnel is dead
STALE_SECONDS = 180
# after a (re)start: time for the first handshake
CONNECT_GRACE = 45
# warning in the notification center when the tunnel is down this long
NOTIFY_AFTER = 300
SETUP_INTERVAL = 10
LOG_LINES = 40
NOT_CONFIGURED = "waiting for configuration: paste or upload it on the device page"
TRAFFIC_OPTIONS = ("remote", "all")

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


class TunnelDown(ConnectionError):
    pass


class wireguard_client(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._lock = asyncio.Lock()
        self.config = {}
        self.local = []
        self.conflicts = []
        self.notes = []
        self.status = {}
        self.helper_problem = "not checked yet"
        self.user = current_user()
        self.started_at = 0
        self.down_since = None
        self.notified = False
        self.setup_task = None
        self.setup_state = ""
        self.setup_lines = []
        self._started = False
        self.state = "-"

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
                    "then has no internet (cloud modules!).",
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
                "connect": {"help": "Connect the VPN (also after a reboot)."},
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

    def allowed_ips(self):
        """what goes through the tunnel: the remote networks without those
        which collide with the local network, or everything"""
        if self.full_tunnel():
            nets = ["0.0.0.0/0"]
            if any(":" in a for a in self.config["addresses"]):
                nets.append("::/0")
            return nets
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
        if self.config and not self.full_tunnel() and not self.allowed_ips():
            result.append(
                "no remote network to route, set attr remote_networks "
                "(e.g. 192.168.2.0/24)"
            )
        return result

    # --- helper ---

    @staticmethod
    def helper_source():
        return os.path.abspath(helper.__file__)

    def setup_command(self):
        return (
            f"sudo python3 {shlex.quote(self.helper_source())} install "
            f"{shlex.quote(self.user)}"
        )

    def helper_command(self, *args):
        if is_root():
            return [tool("python3"), "-I", self.helper_source(), *args]
        return [tool("sudo"), "-n", helper.INSTALL_PATH, *args]

    async def run_helper(self, *args, stdin=None, limit=120):
        return await run_command(self.helper_command(*args), stdin, limit)

    async def check_helper(self):
        installed = await utils.run_blocking(
            functools.partial(os.path.exists, helper.INSTALL_PATH)
        )
        if not is_root() and not installed:
            problem = "helper not installed"
        elif not is_root() and tool("sudo") is None:
            problem = "sudo is not installed"
        else:
            code, out = await self.run_helper("version", limit=30)
            if code != 0:
                problem = "no sudo permission: " + last_line(out)
            elif not out.strip().isdigit():
                problem = "helper is outdated"
            else:
                problem = ""
        changed = problem != self.helper_problem
        self.helper_problem = problem
        if problem and changed:
            await self.set_readings(
                "setup needed: run the command shown on the device page",
                setup_problem=problem,
            )
        elif not problem and changed:
            await fhem.CommandDeleteReading(
                self.hash, f"{self.hash['NAME']} setup_problem"
            )
        return not problem

    async def try_sudo_setup(self):
        """fhempy may already use sudo: no question"""
        if self.helper_problem != "helper not installed" or tool("sudo") is None:
            return
        code, out = await run_command(
            [
                tool("sudo"),
                "-n",
                tool("python3"),
                "-I",
                self.helper_source(),
                "install",
                self.user,
            ],
            limit=remote.INSTALL_TIMEOUT,
        )
        if code == 0:
            self.setup_state = "done (sudo)"
        else:
            self.logger.debug(f"automatic setup with sudo -n: {last_line(out)}")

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
                n for n in self.allowed_ips() if not conf.is_default_route(n)
            ],
            "peer": {
                "public_key": peer["public_key"],
                "preshared_key": peer.get("preshared_key"),
                "host": peer["host"],
                "port": peer["port"],
                "allowed_ips": self.allowed_ips(),
                "keepalive": peer.get("keepalive") or conf.DEFAULT_KEEPALIVE,
            },
        }

    async def apply(self):
        """writes the configuration and starts the tunnel if wanted, the
        error text or None"""
        if not self.config or self.helper_problem:
            return None
        if not self.config.get("wanted", True):
            return None
        if not self.allowed_ips():
            return "no remote network to route, set attr remote_networks"
        async with self._lock:
            code, out = await self.run_helper(
                "apply", stdin=json.dumps(self.helper_config())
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

    async def set_readings(self, state=None, **readings):
        await fhem.readingsBeginUpdate(self.hash)
        if state is not None:
            self.state = state
            await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        for name, value in readings.items():
            await fhem.readingsBulkUpdateIfChanged(self.hash, name, value)
        await fhem.readingsEndUpdate(self.hash, 1)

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
        if self.config.get("wanted", True):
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
        code, out = await self.run_helper("status", self.interface, limit=30)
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
        async with self._lock:
            code, out = await self.run_helper("connect", self.interface)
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
        if self.notified:
            self.notified = False
            await notify.withdraw(self.hash, "down")

    # --- set / get ---

    async def set_import(self, hash, params):
        try:
            parsed = conf.parse(params.get("config"))
        except conf.ConfError as err:
            return str(err)
        parsed["interface"] = self.config.get("interface") or interface_name(
            self.hash["NAME"]
        )
        parsed["wanted"] = True
        parsed["imported"] = int(time.time())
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
        async with self._lock:
            code, out = await self.run_helper("disconnect", self.interface)
        if code != 0:
            return "Disconnect failed: " + last_line(out)
        self.down_since = None
        await self.notify_up()
        await self.set_readings("disconnected")
        return ""

    async def set_remove(self, hash, params):
        if not self.helper_problem and self.config:
            async with self._lock:
                code, out = await self.run_helper("remove", self.interface)
            if code != 0:
                return "Remove failed: " + last_line(out)
        self.config = {}
        try:
            await utils.run_blocking(functools.partial(os.remove, self.state_file()))
        except FileNotFoundError:
            pass
        await self.notify_up()
        await self.set_readings(NOT_CONFIGURED, problem="none")
        return ""

    async def get_config(self, hash, params):
        if not self.config:
            return "No configuration imported yet"
        text = helper.render(helper.check_config(self.helper_config()))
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
        if await self.check_helper() and self.config.get("wanted", True):
            await self.apply()
            self.reconnect_now()

    async def report_setup(self, text):
        self.setup_state = text
        await self.set_readings(setup=text)

    async def install_requirements(self):
        from ..pkg_installer import check_and_install_dependencies

        await check_and_install_dependencies("core/peer_installer")

    # --- FHEMWEB ---

    def detail_html(self):
        if not self._started:
            return ""
        parts = [STYLE]
        if self.helper_problem and self.helper_problem != "not checked yet":
            parts.append(self.setup_html())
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

    def import_form(self):
        name = html.escape(json.dumps(self.hash["NAME"]).replace("<", "\\u003c"))
        return (
            "<form class='wgcImport' onsubmit='return wgcImport(this," + name + ")'>"
            "<textarea name='conf' rows='8' placeholder='[Interface]&#10;"
            "PrivateKey = ...&#10;Address = ...&#10;&#10;[Peer]&#10;"
            "PublicKey = ...&#10;Endpoint = ...&#10;AllowedIPs = ...'></textarea>"
            "<div class='wgcRow'><label>.conf file <input type='file' "
            "accept='.conf,text/plain' onchange='wgcFile(this)'></label>"
            "<label>QR code (photo) <input type='file' accept='image/*' "
            "capture='environment' onchange='wgcQr(this)'></label></div>"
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
        if self.config.get("ignored"):
            notes.append(
                "<div class='wgcNote'>Not taken over from the configuration: "
                f"{html.escape(', '.join(sorted(set(self.config['ignored']))))} "
                "(commands and routing tables, fhempy sets up the routing "
                "itself).</div>"
            )
        if conf.wants_all_traffic(self.config) and not self.full_tunnel():
            notes.append(
                "<div class='wgcNote'>The configuration would send all "
                "traffic through the VPN. Only the remote network goes "
                "through it, the internet of this computer stays direct. "
                f"<code>attr {inform} traffic all</code> changes it.</div>"
            )
        notes += [f"<div class='wgcNote'>{html.escape(n)}</div>" for n in self.notes]
        return (
            "<div class='wgcCard'><h4>VPN connection</h4>"
            f"<table class='wgcTable'>{table}</table>{''.join(notes)}"
            f"{self.share_html()}{self.buttons_html()}</div>"
        )

    def routed_text(self):
        if self.full_tunnel():
            return "everything (attr traffic all)"
        return ", ".join(self.allowed_ips()) or "nothing"

    def share_html(self):
        if self._attr_share_network != "on" or self.full_tunnel():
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

    def buttons_html(self):
        name = json.dumps(self.hash["NAME"]).replace("<", "\\u003c")

        def button(cmd, label):
            js = html.escape(
                f"FW_cmd(FW_root+'?cmd='+encodeURIComponent('set '+{name}+"
                f"' {cmd}')+'&XHR=1',function(r){{if(r)FW_okDialog(r);}})"
            )
            return f"<button type='button' onclick=\"{js}\">{label}</button> "

        if self.config.get("wanted", True):
            return (
                "<div class='wgcRow'>"
                + button("reconnect", "Reconnect")
                + button("disconnect", "Disconnect")
                + "</div>"
            )
        return "<div class='wgcRow'>" + button("connect", "Connect") + "</div>"

    def setup_html(self):
        name = json.dumps(self.hash["NAME"]).replace("<", "\\u003c")
        form = (
            '<form onsubmit=\'var f=this;FW_cmd(FW_root+"?cmd="+'
            'encodeURIComponent("set "+' + html.escape(name) + '+" setup user="+'
            'f.user.value+" password="+f.pw.value)+"&XHR=1",'
            "function(r){if(r)FW_okDialog(r);});return false;'>"
            "User <input name='user' value='pi' size='8'> Password "
            "<input name='pw' type='password' size='12'> "
            "<input type='submit' value='Set up'></form>"
        )
        log = ""
        if self.setup_lines:
            log = (
                "<pre class='wgcLog'>"
                + html.escape("\n".join(self.setup_lines))
                + "</pre>"
            )
        return (
            "<div class='wgcWarn'><b>One-time setup needed</b> "
            f"({html.escape(self.helper_problem)})<br>A VPN connection needs "
            "root rights. Enter the user of this computer which may use sudo "
            "(e.g. pi), fhempy logs in via SSH and does everything. The "
            f"password is not stored.{form}"
            f"Setup: {html.escape(str(self.setup_state or '-'))}{log}<br>"
            "Or log in yourself (e.g. with ssh) and run once:<br>"
            "<code style='user-select:all'>"
            f"{html.escape(self.setup_command())}</code><br>Both install "
            "WireGuard and a small helper "
            f"({html.escape(helper.INSTALL_PATH)}), fhempy may only run this "
            "helper as root. fhempy continues by itself afterwards.</div>"
        )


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
.wgcMsg{display:block;min-height:1em;opacity:.8}
.wgcLog{background:#1e1e1e;color:#d4d4d4;font:12px/1.4 monospace;padding:8px;
border-radius:6px;max-height:240px;overflow:auto;white-space:pre-wrap}
</style>"""
# paste, .conf file or QR code photo (BarcodeDetector of the browser), sent
# base64 encoded so that newlines and spaces survive the set command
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
function wgcQr(input) {
  var file = input.files && input.files[0];
  if (!file) return;
  if (!("BarcodeDetector" in window)) {
    wgcMsg(input, "This browser can't read QR codes, please use the .conf "
      + "file or paste the text (or try Chrome on a phone).");
    return;
  }
  createImageBitmap(file).then(function(img) {
    return new BarcodeDetector({formats: ["qr_code"]}).detect(img);
  }).then(function(codes) {
    var text = codes.length ? codes[0].rawValue : "";
    if (text.indexOf("[Interface]") < 0) {
      wgcMsg(input, "No WireGuard QR code found in the photo.");
      return;
    }
    input.closest("form").elements.namedItem("conf").value = text;
    wgcMsg(input, "QR code read");
  }).catch(function(e) { wgcMsg(input, "QR code not readable: " + e); });
}
function wgcImport(form, dev) {
  var text = form.elements.namedItem("conf").value.trim();
  if (!text) { wgcMsg(form, "Paste the configuration first."); return false; }
  var b64 = btoa(String.fromCharCode.apply(null, new TextEncoder().encode(text)));
  wgcMsg(form, "Connecting ...");
  FW_cmd(FW_root + "?cmd=" + encodeURIComponent("set " + dev + " import " + b64)
    + "&XHR=1", function(r) {
      if (r) { wgcMsg(form, r); FW_okDialog("<pre>" + FW_htmlQuote(r) + "</pre>"); }
      else { location.reload(); }
    });
  return false;
}
</script>"""
