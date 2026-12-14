#!/usr/bin/python3 -I
"""Root helper of the fhempy module wireguard.

fhempy runs as user fhem. A WireGuard interface, IP forwarding and NAT need
root. fhem may only run this helper with sudo, it knows a few fixed
commands. The WireGuard configuration is written by the helper itself from
checked values (keys, port, addresses), fhempy never passes config text or
commands, so the PostUp lines can't be used to run something else as root.

Install it once as root, the device page of wireguard shows the command:
    sudo python3 .../wireguard/helper.py install fhem
This installs wireguard-tools (and iptables if missing), copies the helper to
/usr/local/sbin (owned by root, fhem can't change it) and allows fhem to run
it with sudo without password.

The module wireguard_client uses the same helper (commands client-*) for
its tunnels to VPN servers elsewhere, interfaces wgc<name>.

Only the Python standard library is used, it runs with the system Python.
"""

import base64
import binascii
import ipaddress
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import zlib

HELPER_VERSION = 11
# networks an "internet only" peer may not reach (home network, other
# peers and sites, the router admin pages)
PRIVATE_NETWORKS = (
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",
    "169.254.0.0/16",
)
# TCP ports of this computer an "internet only" peer may still open (FHEM
# web and dashboard), one iptables multiport rule takes at most 15
MAX_PEER_PORTS = 15
INSTALL_PATH = "/usr/local/sbin/fhempy-wireguard"
SUDOERS_PATH = "/etc/sudoers.d/fhempy-wireguard"
INTERFACE = "wgfhempy"
CONFIG_DIR = "/etc/wireguard"
CONFIG_PATH = CONFIG_DIR + "/" + INTERFACE + ".conf"
SYSCTL_PATH = "/etc/sysctl.d/90-fhempy-wireguard.conf"
UNIT = "wg-quick@" + INTERFACE
PACKAGES = {"wg": "wireguard-tools", "iptables": "iptables"}
MAX_PEERS = 250

USER = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
IFNAME = re.compile(r"^[A-Za-z0-9_.-]{1,15}$")
# module wireguard_client: one interface per VPN server elsewhere
IPV4_ADDRESS = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
CLIENT_INTERFACE = re.compile(r"^wgc[a-z0-9]{1,12}$")
HOSTNAME = re.compile(
    r"^(?=.{1,253}$)[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$"
)
MAX_ADDRESSES = 4
MAX_DNS = 4
MAX_NETWORKS = 64
# "only some services through the VPN": domains of the services (dnsmasq
# puts their addresses into an nftables set), address ranges of services
MAX_DOMAINS = 5000
MAX_SERVICE_NETWORKS = 512
MAX_DEVICES = 64
DNSMASQ_DIR = "/etc/dnsmasq.d"
# hotspot of NetworkManager (ipv4.method shared): its own dnsmasq
NM_DNSMASQ_DIR = "/etc/NetworkManager/dnsmasq-shared.d"
# transmit power of the hotspot: set by a NetworkManager dispatcher script
# each time the hotspot starts (NetworkManager itself can't set it)
NM_DISPATCHER_DIR = "/etc/NetworkManager/dispatcher.d"
TXPOWER_SCRIPT = "90-fhempy-hotspot-power"
TXPOWER_LEVELS = {
    "high": ["auto"],  # the chip's own maximum (driver default)
    "medium": ["fixed", "1500"],
    "low": ["fixed", "1000"],
    "minimum": ["fixed", "500"],
}
HOTSPOT_CONNECTION = "fhempy-hotspot"
# delayed start of the hotspot after boot (it needs a lot of power)
HOTSPOT_UNIT_DIR = "/etc/systemd/system"
HOTSPOT_UNIT = "fhempy-hotspot"
NM_CONNECTION = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}$")
TIMER = HOTSPOT_UNIT + ".timer"
MAX_HOTSPOT_DELAY = 24 * 3600
HOTSPOT_ADDRESS = "10.43.0.1/24"
SSID = re.compile(r"^[^\x00-\x1f\x7f]{1,32}$")
WIFI_PASSWORD = re.compile(r"^[\x20-\x7e]{8,63}$")
ENV = {
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
    "LANG": "C.UTF-8",
    "LC_ALL": "C.UTF-8",
    "DEBIAN_FRONTEND": "noninteractive",
}


class Invalid(Exception):
    pass


def run(args, **kwargs):
    # stdin may hold the sudo password line (NOPASSWD): never pass it on
    kwargs.setdefault("stdin", subprocess.DEVNULL)
    try:
        return subprocess.run(args, env=ENV, check=False, **kwargs)
    except OSError as err:
        # program missing (e.g. wg before the install)
        return subprocess.CompletedProcess(args, 127, str(err).encode(), b"")


def output(args):
    result = run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return result.returncode, result.stdout.decode("utf-8", "replace")


def has_systemd():
    return shutil.which("systemctl") is not None and os.path.isdir(
        "/run/systemd/system"
    )


def check_key(value):
    """a WireGuard key: 32 bytes base64"""
    value = str(value or "")
    try:
        raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise Invalid("invalid key") from None
    if len(raw) != 32 or base64.b64encode(raw).decode() != value:
        raise Invalid("invalid key")
    return value


def check_peer_networks(values, vpn, used):
    """home networks of other sites behind a peer (site to site)"""
    if values is None:
        return []
    if not isinstance(values, list) or len(values) > 8:
        raise Invalid("invalid peer networks")
    networks = []
    for value in values:
        try:
            net = ipaddress.IPv4Network(str(value))
        except ValueError:
            raise Invalid("invalid peer network") from None
        if not net.is_private or net.prefixlen < 8 or net.overlaps(vpn):
            raise Invalid(f"invalid peer network {net}")
        if any(net.overlaps(other) for other in used):
            raise Invalid(f"peer network {net} overlaps another network")
        used.append(net)
        networks.append(str(net))
    return networks


def check_ports(values):
    """TCP ports of this computer an isolated peer may open (FHEM)"""
    if not isinstance(values, list) or len(values) > MAX_PEER_PORTS:
        raise Invalid("invalid peer ports")
    ports = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, int):
            raise Invalid("invalid peer ports")
        if not 1 <= value <= 65535:
            raise Invalid("invalid peer ports")
        if value not in ports:
            ports.append(value)
    return ports


def check_config(data):
    """the checked values of the configuration fhempy sends"""
    if not isinstance(data, dict):
        raise Invalid("configuration must be an object")
    port = data.get("port")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise Invalid("invalid port")
    try:
        address = ipaddress.IPv4Interface(str(data.get("address")))
    except ValueError:
        raise Invalid("invalid address") from None
    network = address.network
    if not network.is_private or not 16 <= network.prefixlen <= 29:
        raise Invalid("address must be in a private network /16 to /29")
    if address.ip in (network.network_address, network.broadcast_address):
        raise Invalid("invalid address")
    peers = data.get("peers") or []
    if not isinstance(peers, list) or len(peers) > MAX_PEERS:
        raise Invalid("invalid peers")
    checked, ips, keys, used = [], {address.ip}, set(), [network]
    for peer in peers:
        if not isinstance(peer, dict):
            raise Invalid("invalid peer")
        try:
            ip = ipaddress.IPv4Address(str(peer.get("ip")))
        except ValueError:
            raise Invalid("invalid peer address") from None
        if (
            ip not in network
            or ip in ips
            or ip in (network.network_address, network.broadcast_address)
        ):
            raise Invalid(f"invalid peer address {ip}")
        networks = check_peer_networks(peer.get("networks"), network, used)
        public = check_key(peer.get("public_key"))
        if public in keys:
            raise Invalid("duplicate peer key")
        isolated = peer.get("isolated", False)
        if not isinstance(isolated, bool):
            raise Invalid("invalid peer isolated")
        ports = check_ports(peer.get("ports", []))
        ips.add(ip)
        keys.add(public)
        checked.append(
            {
                "public_key": public,
                "preshared_key": check_key(peer.get("preshared_key")),
                "ip": str(ip),
                "networks": networks,
                "isolated": isolated,
                "ports": ports if isolated else [],
            }
        )
    return {
        "private_key": check_key(data.get("private_key")),
        "port": port,
        "address": str(address),
        "network": str(network),
        "peers": checked,
    }


def default_route():
    """network interface (NAT goes out there) and router of the default
    route, the router is None if unknown"""
    code, out = output(["ip", "-4", "route", "show", "default"])
    if code == 0:
        for line in out.splitlines():
            words = line.split()
            if "dev" in words[:-1]:
                name = words[words.index("dev") + 1]
                if IFNAME.match(name) and name != INTERFACE:
                    return name, router_address(words)
    raise Invalid("no default route, is this computer connected to the router?")


def router_address(words):
    if "via" not in words[:-1]:
        return None
    try:
        ip = ipaddress.IPv4Address(words[words.index("via") + 1])
    except ValueError:
        return None
    return str(ip) if ip.is_private else None


def nat_rules(action, networks, out):
    """iptables commands of PostUp (-I) / PostDown (-D): forwarding between
    VPN and home network, NAT so that the home network needs no route to the
    VPN, MSS clamping against hanging connections (smaller MTU of the VPN)"""
    rules = [
        f"iptables -{action} FORWARD -i %i -j ACCEPT",
        f"iptables -{action} FORWARD -o %i -j ACCEPT",
    ]
    rules += [
        f"iptables -t nat -{action} POSTROUTING -s {net} -o {out} -j MASQUERADE"
        for net in networks
    ]
    rules.append(
        f"iptables -t mangle -{action} FORWARD -p tcp --tcp-flags SYN,RST SYN "
        "-j TCPMSS --clamp-mss-to-pmtu"
    )
    return rules


def isolation_rules(action, peer, router):
    """iptables commands for an "internet only" peer: it may go to the
    internet, but not to private networks (home, other peers, sites) and not
    to this computer, only DNS of the router and the TCP ports in "ports"
    (FHEM and the dashboard on this computer). Nobody may open connections
    to it. -I puts later rules first: the exceptions before the drops."""
    sources = [f"{peer['ip']}/32"] + peer["networks"]
    rules = []
    for src in sources:
        rules += [
            f"iptables -{action} FORWARD -i %i -s {src} -d {net} -j DROP"
            for net in PRIVATE_NETWORKS
        ]
        rules += [
            f"iptables -{action} INPUT -i %i -s {src} -j DROP",
            f"iptables -{action} FORWARD -o %i -d {src} -m conntrack "
            "--ctstate NEW -j DROP",
        ]
        if peer.get("ports"):
            ports = ",".join(str(p) for p in peer["ports"])
            rules.append(
                f"iptables -{action} INPUT -i %i -s {src} -p tcp -m multiport "
                f"--dports {ports} -j ACCEPT"
            )
        if router:
            rules += [
                f"iptables -{action} FORWARD -i %i -s {src} -d {router} "
                f"-p {proto} --dport 53 -j ACCEPT"
                for proto in ("udp", "tcp")
            ]
    return rules


def render(config, out, router=None):
    """wg-quick configuration, only from checked values"""
    lines = [
        "# written by fhempy (module wireguard), changes are overwritten",
        "[Interface]",
        f"Address = {config['address']}",
        f"ListenPort = {config['port']}",
        f"PrivateKey = {config['private_key']}",
        "PostUp = sysctl -q -w net.ipv4.ip_forward=1",
    ]
    networks = [config["network"]]
    for peer in config["peers"]:
        networks += peer["networks"]
    lines += ["PostUp = " + r for r in nat_rules("I", networks, out)]
    lines += ["PostDown = " + r for r in nat_rules("D", networks, out)]
    for peer in config["peers"]:
        if peer.get("isolated"):
            lines += ["PostUp = " + r for r in isolation_rules("I", peer, router)]
            lines += ["PostDown = " + r for r in isolation_rules("D", peer, router)]
    for peer in config["peers"]:
        lines += [
            "",
            "[Peer]",
            f"PublicKey = {peer['public_key']}",
            f"PresharedKey = {peer['preshared_key']}",
            "AllowedIPs = " + ", ".join([f"{peer['ip']}/32"] + peer["networks"]),
        ]
    return "\n".join(lines) + "\n"


def interface_section(text):
    return text.split("[Peer]", 1)[0]


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def write_private(path, text):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".fhempy")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def interface_up():
    return output(["wg", "show", INTERFACE])[0] == 0


def sync_peers():
    """new peers without restart: open connections stay"""
    code, stripped = output(["wg-quick", "strip", INTERFACE])
    if code != 0:
        return code
    fd, tmp = tempfile.mkstemp(prefix="fhempy-wg")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(stripped)
        return run(["wg", "syncconf", INTERFACE, tmp]).returncode
    finally:
        os.remove(tmp)


def start(restart):
    if has_systemd():
        run(["systemctl", "enable", "--quiet", UNIT])
        action = "restart" if restart else "start"
        return run(["systemctl", action, UNIT]).returncode
    if restart:
        run(["wg-quick", "down", INTERFACE], stderr=subprocess.DEVNULL)
    return run(["wg-quick", "up", INTERFACE]).returncode


def cmd_apply(stdin):
    """writes the configuration and starts or updates the interface"""
    try:
        config = check_config(json.loads(stdin.read() or "null"))
        out, router = default_route()
    except (Invalid, ValueError) as exc:
        sys.exit(f"invalid configuration: {exc}")
    for tool in PACKAGES:
        if shutil.which(tool, path=ENV["PATH"]) is None:
            sys.exit(f"{tool} is missing, run the install command again")
    old = read(CONFIG_PATH)
    new = render(config, out, router)
    write_private(CONFIG_PATH, new)
    if interface_up():
        if interface_section(old) != interface_section(new):
            return start(restart=True)
        if old != new:
            return sync_peers()
        return 0
    return start(restart=False)


def cmd_status():
    """wg show dump of the interface, exit code 3 if it isn't running"""
    code, out = output(["wg", "show", INTERFACE, "dump"])
    if code != 0:
        print("not running")
        return 3
    print(out, end="")
    return 0


def cmd_stop():
    if has_systemd():
        run(["systemctl", "disable", "--quiet", UNIT])
        run(["systemctl", "stop", UNIT])
    if interface_up():
        run(["wg-quick", "down", INTERFACE])
    return 0


# --- tunnels of the module wireguard_client (this computer is the client
# of a VPN server elsewhere): own interfaces wgc<name>, wgfhempy is never
# touched. PostUp/PreUp of imported configurations never get here, the only
# PostUp lines are the fixed ones of client_share_rules.


def client_list(values, maximum, what):
    if values is None:
        return []
    if not isinstance(values, list) or len(values) > maximum:
        raise Invalid(f"invalid {what}")
    return values


CLIENT_MARKER = "# written by fhempy (module wireguard_client)"
# a taken over tunnel keeps its name, its own file is kept here
BACKUP_SUFFIX = ".conf.before-fhempy"


def client_check_interface(name):
    """fhempy's own tunnel (wgc...) or a tunnel to a server which fhempy
    took over under its own name (e.g. wgfhempy of a site)"""
    name = str(name or "")
    if CLIENT_INTERFACE.match(name):
        return name
    try:
        name, path = other_tunnel(name)
    except Invalid:
        raise Invalid(f"invalid interface {name}") from None
    if not tunnel_endpoint(read(path)):
        raise Invalid(f"invalid interface {name}")
    return name


def client_backup_path(interface):
    return os.path.join(CONFIG_DIR, interface + BACKUP_SUFFIX)


def client_keep_original(interface, path):
    """the file of a taken over tunnel, before fhempy writes it first"""
    if CLIENT_INTERFACE.match(interface):
        return
    backup = client_backup_path(interface)
    text = read(path)
    if text and not text.startswith(CLIENT_MARKER) and not os.path.exists(backup):
        write_private(backup, text)


def client_restore_original(interface):
    """the tunnel's own file again (taken over tunnels), True if restored"""
    backup = client_backup_path(interface)
    if CLIENT_INTERFACE.match(interface) or not os.path.isfile(backup):
        return False
    os.replace(backup, os.path.join(CONFIG_DIR, interface + ".conf"))
    return True


def client_config_path(interface):
    return os.path.join(CONFIG_DIR, client_check_interface(interface) + ".conf")


def client_unit(interface):
    return "wg-quick@" + client_check_interface(interface)


def client_check_networks(values, what="networks"):
    networks = []
    for value in client_list(values, MAX_NETWORKS, what):
        try:
            net = ipaddress.ip_network(str(value), strict=False)
        except ValueError:
            raise Invalid(f"invalid network {value}") from None
        if str(net) not in networks:
            networks.append(str(net))
    return networks


def client_check_int(value, low, high, what, optional=False):
    if optional and value in (None, ""):
        return None
    if not isinstance(value, int) or isinstance(value, bool):
        raise Invalid(f"invalid {what}")
    if not low <= value <= high:
        raise Invalid(f"invalid {what}")
    return value


def client_check_endpoint_host(value):
    value = str(value or "")
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        pass
    if not HOSTNAME.match(value):
        raise Invalid("invalid endpoint")
    return value


def client_check_config(data):
    """the checked values of the configuration fhempy sends"""
    if not isinstance(data, dict):
        raise Invalid("configuration must be an object")
    addresses = []
    for value in client_list(data.get("addresses"), MAX_ADDRESSES, "addresses"):
        try:
            addresses.append(str(ipaddress.ip_interface(str(value))))
        except ValueError:
            raise Invalid(f"invalid address {value}") from None
    if not addresses:
        raise Invalid("an address is needed")
    dns = []
    for value in client_list(data.get("dns"), MAX_DNS, "dns"):
        try:
            dns.append(str(ipaddress.ip_address(str(value))))
        except ValueError:
            raise Invalid(f"invalid DNS server {value}") from None
    peer = data.get("peer")
    if not isinstance(peer, dict):
        raise Invalid("invalid peer")
    allowed = client_check_networks(peer.get("allowed_ips"), "allowed IPs")
    if not allowed:
        raise Invalid("no allowed IPs")
    share = data.get("share_network", False)
    if not isinstance(share, bool):
        raise Invalid("invalid share_network")
    services = client_check_services(data.get("services"))
    hotspot = client_check_hotspot(data.get("hotspot"))
    devices = client_check_devices(data.get("devices"))
    if (services or devices or (hotspot and hotspot["all"])) and allowed != [
        "0.0.0.0/0"
    ]:
        raise Invalid("services, devices and hotspot need AllowedIPs 0.0.0.0/0")
    return {
        "services": services,
        "hotspot": hotspot,
        "devices": devices,
        "interface": client_check_interface(data.get("interface")),
        "private_key": check_key(data.get("private_key")),
        "addresses": addresses,
        "dns": dns,
        "mtu": client_check_int(data.get("mtu"), 576, 9000, "MTU", optional=True),
        "share_network": share,
        "remote_networks": client_check_networks(data.get("remote_networks")),
        "peer": {
            "public_key": check_key(peer.get("public_key")),
            "preshared_key": (
                check_key(peer.get("preshared_key"))
                if peer.get("preshared_key")
                else None
            ),
            "host": client_check_endpoint_host(peer.get("host")),
            "port": client_check_int(peer.get("port"), 1, 65535, "endpoint port"),
            "allowed_ips": allowed,
            "keepalive": client_check_int(
                peer.get("keepalive"), 0, 65535, "keepalive", optional=True
            ),
        },
    }


def client_default_interface():
    """network interface of the default route (the local network)"""
    code, out = output(["ip", "-4", "route", "show", "default"])
    if code == 0:
        for line in out.splitlines():
            words = line.split()
            if "dev" in words[:-1]:
                name = words[words.index("dev") + 1]
                if IFNAME.match(name) and not CLIENT_INTERFACE.match(name):
                    return name
    return None


def client_check_domain(value):
    value = str(value).lower().rstrip(".")
    if not HOSTNAME.match(value) or "." not in value:
        raise Invalid(f"invalid domain {value[:80]}")
    return value


def client_check_service_network(value):
    try:
        net = ipaddress.IPv4Network(str(value), strict=False)
    except ValueError:
        raise Invalid(f"invalid network {value}") from None
    if net.prefixlen < 8 or net.is_private:
        raise Invalid(f"invalid service network {net}")
    return str(net)


def client_check_services(data):
    """domains and address ranges which go through the VPN, None: no
    selection (remote networks or everything)"""
    if data is None:
        return None
    if not isinstance(data, dict):
        raise Invalid("invalid services")
    domains = list(
        dict.fromkeys(
            client_check_domain(value)
            for value in client_list(data.get("domains"), MAX_DOMAINS, "domains")
        )
    )
    networks = list(
        dict.fromkeys(
            client_check_service_network(value)
            for value in client_list(
                data.get("networks"), MAX_SERVICE_NETWORKS, "networks"
            )
        )
    )
    if not domains and not networks:
        raise Invalid("no services selected")
    return {"domains": domains, "networks": networks}


def client_check_hotspot(data):
    """Wi-Fi interface of the hotspot, all: its devices send everything
    through the VPN"""
    if data is None:
        return None
    if not isinstance(data, dict):
        raise Invalid("invalid hotspot")
    name = str(data.get("interface") or "")
    if not IFNAME.match(name) or CLIENT_INTERFACE.match(name) or name == INTERFACE:
        raise Invalid(f"invalid hotspot interface {name}")
    everything = data.get("all", False)
    if not isinstance(everything, bool):
        raise Invalid("invalid hotspot all")
    return {"interface": name, "all": everything}


def client_check_devices(data):
    """devices of this network whose internet goes through the VPN (they
    use this computer as router), no addresses: all of them"""
    if data is None:
        return None
    if not isinstance(data, dict):
        raise Invalid("invalid devices")
    addresses = list(
        dict.fromkeys(
            client_check_address(value)
            for value in client_list(data.get("addresses"), MAX_DEVICES, "devices")
        )
    )
    return {"addresses": addresses}


def client_policy(config):
    """only marked packets go through the tunnel (services, devices,
    hotspot)"""
    hotspot = config.get("hotspot")
    return bool(
        config.get("services") or config.get("devices") or (hotspot and hotspot["all"])
    )


def client_table(interface):
    """routing table and firewall mark of a tunnel, 51900-51989"""
    return 51900 + zlib.crc32(interface.encode()) % 90


def client_rule_priority(interface):
    """priority of the fwmark rule: before the main table (32766), else its
    default route sends the marked packets out directly"""
    return 5000 + client_table(interface) - 51900


def client_nft_name(interface):
    return "fhempy_" + client_check_interface(interface)


def client_nft(config):
    """nftables: packets of other devices (this computer as their
    gateway) to the addresses of the services get the mark of the tunnel.
    dnsmasq fills the set svc4 when a device looks up a service."""
    interface = config["interface"]
    mark = hex(client_table(interface))
    nets = (config.get("services") or {}).get("networks") or []
    elements = f" elements = {{ {', '.join(nets)} }};" if nets else ""
    match = f'iifname != "{interface}" fib daddr type != local'
    rules = [
        f"    {match} ip daddr @svc4 meta mark set {mark}",
        f"    {match} ip daddr @net4 meta mark set {mark}",
    ]
    private = ", ".join(PRIVATE_NETWORKS)
    devices = config.get("devices")
    if devices is not None:
        # everything of the devices which use this computer as router
        # except local networks (prerouting: not this computer itself)
        source = ""
        if devices["addresses"]:
            source = f"ip saddr {{ {', '.join(devices['addresses'])} }} "
        rules.append(
            f"    {match} {source}ip daddr != {{ {private} }} meta mark set {mark}"
        )
    hotspot = config.get("hotspot")
    if hotspot and hotspot["all"]:
        # everything of the hotspot devices except local networks
        rules.append(
            f'    iifname "{hotspot["interface"]}" fib daddr type != local '
            f"ip daddr != {{ {private} }} meta mark set {mark}"
        )
    return "\n".join(
        [
            f"table inet {client_nft_name(interface)} {{",
            "  set svc4 { type ipv4_addr; flags timeout; timeout 1d; }",
            f"  set net4 {{ type ipv4_addr; flags interval;{elements} }}",
            "  chain prerouting {",
            "    type filter hook prerouting priority mangle; policy accept;",
            *rules,
            "  }",
            "}",
            "",
        ]
    )


def client_dnsmasq(config):
    """dnsmasq: addresses of the service domains into the set"""
    target = f"4#inet#{client_nft_name(config['interface'])}#svc4"
    domains = config["services"]["domains"]
    lines = ["# written by fhempy (module wireguard_client), changes are overwritten"]
    for i in range(0, len(domains), 40):
        lines.append(f"nftset=/{'/'.join(domains[i : i + 40])}/{target}")
    return "\n".join(lines) + "\n"


def client_nft_path(interface):
    return os.path.join(CONFIG_DIR, client_check_interface(interface) + ".nft")


def client_dnsmasq_path(interface, directory=DNSMASQ_DIR):
    return os.path.join(
        directory, "fhempy-" + client_check_interface(interface) + ".conf"
    )


def client_policy_rules(action, config, lan):
    """only the marked packets go through the tunnel (Table = off: wg-quick
    adds no routes), the remote networks too. Other traffic of the devices
    goes out to the router again: NAT, so the answers come back here, and no
    ICMP redirects (they would tell the devices to bypass this computer)."""
    interface = config["interface"]
    table = client_table(interface)
    priority = client_rule_priority(interface)
    if action == "I":
        rules = [
            "sysctl -q -w net.ipv4.conf.all.send_redirects=0",
            # answers from the internet come in on the VPN (loose check)
            "sysctl -q -w net.ipv4.conf.all.rp_filter=2 net.ipv4.conf.%i.rp_filter=2",
            f"nft -f {client_nft_path(interface)}",
            # the rule of helper versions before 10 (after the main table)
            f"ip rule del fwmark {table} table {table} priority {table} "
            "2>/dev/null || true",
            f"ip rule add fwmark {table} table {table} priority {priority}",
            f"ip route add default dev %i table {table}",
        ]
        rules += [
            f"ip route add {net} dev %i"
            for net in config["remote_networks"]
            if ipaddress.ip_network(net).prefixlen > 0
        ]
    else:
        rules = [
            f"ip rule del fwmark {table} table {table} priority {priority}",
            f"nft delete table inet {client_nft_name(interface)}",
        ]
    if lan:
        rules.append(
            f"iptables -t nat -{action} POSTROUTING -o {lan} -m addrtype ! "
            "--src-type LOCAL -j MASQUERADE"
        )
    return rules


def client_share_rules(action, config, lan):
    """devices of the local network reach the remote networks through this
    computer (it is their route), and the other side reaches the local
    network. NAT both ways: the other side needs no route to the local
    network, the local devices none back to the remote networks."""
    if config["share_network"]:
        incoming = f"iptables -{action} FORWARD -i %i -j ACCEPT"
    else:
        # only answers: the other side doesn't reach the network here
        incoming = (
            f"iptables -{action} FORWARD -i %i -m conntrack --ctstate "
            "RELATED,ESTABLISHED -j ACCEPT"
        )
    rules = [
        incoming,
        f"iptables -{action} FORWARD -o %i -j ACCEPT",
        f"iptables -t nat -{action} POSTROUTING -o %i -j MASQUERADE",
    ]
    if lan and config["share_network"]:
        rules += [
            f"iptables -t nat -{action} POSTROUTING -s {net} -o {lan} -j MASQUERADE"
            for net in config["remote_networks"]
            if ipaddress.ip_network(net).version == 4
            and ipaddress.ip_network(net).prefixlen > 0
        ]
    rules.append(
        f"iptables -t mangle -{action} FORWARD -p tcp --tcp-flags SYN,RST SYN "
        "-j TCPMSS --clamp-mss-to-pmtu"
    )
    return rules


def client_endpoint(peer):
    host = peer["host"]
    if ":" in host:
        host = f"[{host}]"
    return f"{host}:{peer['port']}"


def client_render(config, lan=None, resolvconf=True):
    """wg-quick configuration, only from checked values"""
    peer = config["peer"]
    lines = [
        CLIENT_MARKER + ", changes are overwritten",
        "[Interface]",
        f"PrivateKey = {config['private_key']}",
        "Address = " + ", ".join(config["addresses"]),
    ]
    if config["dns"] and resolvconf:
        lines.append("DNS = " + ", ".join(config["dns"]))
    if config["mtu"]:
        lines.append(f"MTU = {config['mtu']}")
    if client_policy(config):
        lines.append("Table = off")
    if config["share_network"] or client_policy(config):
        lines.append("PostUp = sysctl -q -w net.ipv4.ip_forward=1")
        lines += ["PostUp = " + r for r in client_share_rules("I", config, lan)]
        lines += ["PostDown = " + r for r in client_share_rules("D", config, lan)]
    if client_policy(config):
        lines += ["PostUp = " + r for r in client_policy_rules("I", config, lan)]
        lines += ["PostDown = " + r for r in client_policy_rules("D", config, lan)]
    lines += [
        "",
        "[Peer]",
        f"PublicKey = {peer['public_key']}",
    ]
    if peer["preshared_key"]:
        lines.append(f"PresharedKey = {peer['preshared_key']}")
    lines += [
        f"Endpoint = {client_endpoint(peer)}",
        "AllowedIPs = " + ", ".join(peer["allowed_ips"]),
    ]
    if peer["keepalive"]:
        lines.append(f"PersistentKeepalive = {peer['keepalive']}")
    return "\n".join(lines) + "\n"


def client_interface_up(interface):
    return output(["wg", "show", interface])[0] == 0


def client_start(interface, restart):
    if has_systemd():
        run(["systemctl", "enable", "--quiet", client_unit(interface)])
        action = "restart" if restart else "start"
        return run(["systemctl", action, client_unit(interface)]).returncode
    if restart and client_interface_up(interface):
        run(["wg-quick", "down", interface], stderr=subprocess.DEVNULL)
    return run(["wg-quick", "up", interface]).returncode


def client_stop(interface):
    if has_systemd():
        run(["systemctl", "disable", "--quiet", client_unit(interface)])
        run(["systemctl", "stop", client_unit(interface)])
    if client_interface_up(interface):
        run(["wg-quick", "down", interface])
    return 0


def client_cmd_apply(stdin):
    """writes the configuration and (re)starts the tunnel"""
    try:
        config = client_check_config(json.loads(stdin.read() or "null"))
    except (Invalid, ValueError) as exc:
        sys.exit(f"invalid configuration: {exc}")
    missing = [t for t in PACKAGES if shutil.which(t, path=ENV["PATH"]) is None]
    if missing:
        sys.exit(f"{', '.join(missing)} missing, run the install command again")
    resolvconf = shutil.which("resolvconf", path=ENV["PATH"]) is not None
    if config["dns"] and not resolvconf:
        print("DNS of the tunnel ignored: resolvconf is not installed")
    interface = config["interface"]
    if config["services"]:
        client_install_dnsmasq()
    elif client_policy(config):
        client_install_packages({"nft": "nftables"})
    if config["hotspot"] and not os.path.isdir(
        f"/sys/class/net/{config['hotspot']['interface']}"
    ):
        sys.exit(f"Wi-Fi {config['hotspot']['interface']} not found")
    path = client_config_path(interface)
    client_keep_original(interface, path)
    old = read(path) + read(client_nft_path(interface))
    new = client_render(config, client_default_interface(), resolvconf)
    if client_policy(config):
        write_private(client_nft_path(interface), client_nft(config))
    write_private(path, new)
    changed = old != new + read(client_nft_path(interface))
    dns_changed = client_write_dnsmasq(config)
    code = 0
    if changed or not client_interface_up(interface):
        code = client_start(interface, restart=client_interface_up(interface))
    if dns_changed or (changed and config["services"]):
        # new conf-file, and an empty set after the restart: fresh lookups
        client_restart_dnsmasq()
        if config["hotspot"] and client_write_dnsmasq(config, NM_DNSMASQ_DIR):
            # the dnsmasq of the NetworkManager hotspot reads it on restart
            client_restart_hotspot()
    elif config["hotspot"] and client_write_dnsmasq(config, NM_DNSMASQ_DIR):
        client_restart_hotspot()
    return code


def client_nmcli(*args):
    return output(["nmcli", "-t", *args])


def client_restart_hotspot():
    """the NetworkManager hotspot again (its dnsmasq reads the new file)"""
    code, out = client_nmcli("-f", "NAME,TYPE,DEVICE", "connection", "show", "--active")
    for line in out.splitlines():
        fields = line.split(":")
        if len(fields) >= 3 and fields[0] and client_nm_mode(fields[0]) == "ap":
            run(["nmcli", "connection", "up", fields[0]], stdout=subprocess.DEVNULL)


def client_nm_mode(connection):
    code, out = client_nmcli(
        "-g", "802-11-wireless.mode", "connection", "show", connection
    )
    return out.strip() if code == 0 else ""


def wifi_interfaces():
    try:
        names = sorted(os.listdir("/sys/class/net"))
    except OSError:
        return []
    return [n for n in names if os.path.isdir(f"/sys/class/net/{n}/wireless")]


def client_cmd_wifi():
    """Wi-Fi of this computer: free for a hotspot (not the connection of
    this computer), hotspots set up before (NetworkManager, hostapd)"""
    result = {"interface": None, "free": False, "reason": "", "hotspots": []}
    wifi = wifi_interfaces()
    if not wifi:
        result["reason"] = "no Wi-Fi"
        print(json.dumps(result))
        return 0
    name = result["interface"] = wifi[0]
    result["nm"] = shutil.which("nmcli", path=ENV["PATH"]) is not None
    code, route = output(["ip", "-4", "route", "show", "default"])
    if f"dev {name} " in route + " ":
        result["reason"] = "Wi-Fi is the connection of this computer"
    if result["nm"]:
        code, out = client_nmcli("-f", "NAME,TYPE", "connection", "show")
        for line in out.splitlines():
            conn, _, kind = line.rpartition(":")
            if kind != "802-11-wireless" or not conn:
                continue
            mode = client_nm_mode(conn)
            if mode == "ap":
                code, ssid = client_nmcli(
                    "-g", "802-11-wireless.ssid", "connection", "show", conn
                )
                result["hotspots"].append(
                    {
                        "kind": "networkmanager",
                        "name": conn[:64],
                        "ssid": ssid.strip()[:32],
                    }
                )
        code, out = client_nmcli("-f", "DEVICE,STATE,CONNECTION", "device")
        for line in out.splitlines():
            fields = line.split(":")
            if fields[0] == name and fields[1] == "connected" and fields[2]:
                if client_nm_mode(fields[2]) != "ap":
                    result["reason"] = "Wi-Fi is the connection of this computer"
    text = read("/etc/hostapd/hostapd.conf")
    if text:
        values = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
        result["hotspots"].append(
            {
                "kind": "hostapd",
                "name": "hostapd",
                "ssid": values.get("ssid", "")[:32],
                "interface": values.get("interface", name)[:15],
            }
        )
    result["free"] = not result["reason"]
    print(json.dumps(result))
    return 0


def client_cmd_hotspot_up(stdin):
    """own hotspot with NetworkManager: shared IPv4 (DHCP, DNS, NAT)"""
    try:
        data = json.loads(stdin.read() or "null")
        if not isinstance(data, dict):
            raise Invalid("invalid hotspot")
        name = str(data.get("interface") or "")
        ssid = str(data.get("ssid") or "")
        password = str(data.get("password") or "")
        if name not in wifi_interfaces():
            raise Invalid(f"Wi-Fi {name} not found")
        if not SSID.match(ssid):
            raise Invalid("Wi-Fi name: 1 to 32 characters")
        if not WIFI_PASSWORD.match(password):
            raise Invalid("Wi-Fi password: 8 to 63 characters")
    except (Invalid, ValueError) as exc:
        sys.exit(str(exc))
    if shutil.which("nmcli", path=ENV["PATH"]) is None:
        sys.exit("NetworkManager is needed for the hotspot (Raspberry Pi OS Bookworm)")
    run(
        ["nmcli", "connection", "delete", HOTSPOT_CONNECTION],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    code, out = output(
        [
            "nmcli",
            "connection",
            "add",
            "type",
            "wifi",
            "ifname",
            name,
            "con-name",
            HOTSPOT_CONNECTION,
            "autoconnect",
            "yes",
            "ssid",
            ssid,
            "802-11-wireless.mode",
            "ap",
            "802-11-wireless.band",
            "bg",
            "ipv4.method",
            "shared",
            "ipv4.addresses",
            HOTSPOT_ADDRESS,
            "ipv6.method",
            "disabled",
            "wifi-sec.key-mgmt",
            "wpa-psk",
            "wifi-sec.psk",
            password,
        ]
    )
    if code != 0:
        sys.exit("creating the hotspot failed: " + out.strip()[-200:])
    code, out = output(["nmcli", "connection", "up", HOTSPOT_CONNECTION])
    if code != 0:
        sys.exit("starting the hotspot failed: " + out.strip()[-200:])
    return 0


def client_cmd_hotspot_down():
    hotspot_delay_off()
    path = os.path.join(NM_DISPATCHER_DIR, TXPOWER_SCRIPT)
    if os.path.exists(path):
        os.remove(path)
    run(
        ["nmcli", "connection", "delete", HOTSPOT_CONNECTION],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return 0


def hotspot_unit_paths():
    return (
        os.path.join(HOTSPOT_UNIT_DIR, HOTSPOT_UNIT + ".service"),
        os.path.join(HOTSPOT_UNIT_DIR, TIMER),
    )


def hotspot_delay_off():
    """the timer of the delayed start away"""
    service, timer = hotspot_unit_paths()
    if not os.path.exists(timer):
        return
    if has_systemd():
        run(
            ["systemctl", "disable", "--now", "--quiet", TIMER],
            stderr=subprocess.DEVNULL,
        )
    for path in (service, timer):
        if os.path.exists(path):
            os.remove(path)
    if has_systemd():
        run(["systemctl", "daemon-reload"])


def hotspot_connection(name):
    """the name of a NetworkManager hotspot as NetworkManager lists it (not
    the text of the command line)"""
    name = str(name or "")
    if NM_CONNECTION.match(name):
        code, out = client_nmcli("-f", "NAME,TYPE", "connection", "show")
        for line in out.splitlines():
            conn, _, kind = line.rpartition(":")
            if (
                conn == name
                and kind == "802-11-wireless"
                and NM_CONNECTION.match(conn)
                and client_nm_mode(conn) == "ap"
            ):
                return conn
    raise Invalid(f"no hotspot {name}")


def hotspot_device(connection):
    """the Wi-Fi interface of an active connection, None if not active"""
    code, out = client_nmcli("-g", "GENERAL.DEVICES", "connection", "show", connection)
    for name in wifi_interfaces():
        if code == 0 and name in out.split():
            return name
    return None


def client_cmd_hotspot_power(level, connection=HOTSPOT_CONNECTION):
    """transmit power of the hotspot (iw), now and each time it starts"""
    if level not in TXPOWER_LEVELS:
        raise Invalid("power: " + ", ".join(TXPOWER_LEVELS))
    power = TXPOWER_LEVELS[level]
    connection = hotspot_connection(connection)
    iw = shutil.which("iw", path=ENV["PATH"])
    if iw is None:
        client_install_packages({"iw": "iw"})
        iw = shutil.which("iw", path=ENV["PATH"]) or "/usr/sbin/iw"
    path = os.path.join(NM_DISPATCHER_DIR, TXPOWER_SCRIPT)
    if level == "high":
        if os.path.exists(path):
            os.remove(path)
    else:
        text = (
            "#!/bin/sh\n# written by fhempy (module wireguard_client)\n"
            '[ "$2" = "up" ] || exit 0\n'
            f'[ "$CONNECTION_ID" = "{connection}" ] || exit 0\n'
            f'exec {iw} dev "$1" set txpower {" ".join(power)}\n'
        )
        os.makedirs(NM_DISPATCHER_DIR, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=NM_DISPATCHER_DIR, prefix=".fhempy")
        with os.fdopen(fd, "w") as f:
            f.write(text)
        # NetworkManager runs only scripts of root, executable for it
        os.chmod(tmp, 0o700)
        os.replace(tmp, path)
    device = hotspot_device(connection)
    if device:
        code, out = output([iw, "dev", device, "set", "txpower", *power])
        if code != 0:
            print("the Wi-Fi chip doesn't accept this: " + out.strip()[-200:])
    return 0


def client_cmd_hotspot_delay(seconds, connection=HOTSPOT_CONNECTION):
    """0: the hotspot starts with the computer (NetworkManager), else a
    systemd timer starts it this many seconds after the boot"""
    if not str(seconds).isdigit():
        raise Invalid("invalid delay")
    seconds = client_check_int(int(seconds), 0, MAX_HOTSPOT_DELAY, "delay")
    connection = hotspot_connection(connection)
    if seconds and not has_systemd():
        sys.exit("a delayed start needs systemd")
    autoconnect = "no" if seconds else "yes"
    code, out = output(
        ["nmcli", "connection", "modify", connection, "autoconnect", autoconnect]
    )
    if code != 0:
        sys.exit("changing the hotspot failed: " + out.strip()[-200:])
    hotspot_delay_off()
    if not seconds:
        return 0
    nmcli = shutil.which("nmcli", path=ENV["PATH"]) or "/usr/bin/nmcli"
    service, timer = hotspot_unit_paths()
    # systemd reads them as root
    write_private(
        service,
        "# written by fhempy (module wireguard_client)\n"
        "[Unit]\nDescription=Wi-Fi hotspot of fhempy (delayed start)\n"
        "After=NetworkManager.service\nWants=NetworkManager.service\n\n"
        f"[Service]\nType=oneshot\nExecStart={nmcli} connection up {connection}\n",
    )
    write_private(
        timer,
        "# written by fhempy (module wireguard_client)\n"
        "[Unit]\nDescription=Delayed start of the Wi-Fi hotspot of fhempy\n\n"
        f"[Timer]\nOnBootSec={seconds}s\n\n[Install]\nWantedBy=timers.target\n",
    )
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "enable", "--quiet", TIMER])
    return 0


def client_install_packages(tools):
    """tool -> package, installed with apt-get if missing"""
    missing = [p for t, p in tools.items() if shutil.which(t, path=ENV["PATH"]) is None]
    if not missing:
        return
    if shutil.which("apt-get", path=ENV["PATH"]) is None:
        sys.exit("please install " + " ".join(missing))
    run(["apt-get", "-q", "update"], stdout=subprocess.DEVNULL)
    result = run(
        ["apt-get", "-y", "-q", "install"] + missing, stdout=subprocess.DEVNULL
    )
    if result.returncode != 0:
        sys.exit("apt-get install " + " ".join(missing) + " failed")


def client_install_dnsmasq():
    """dnsmasq answers the DNS questions of the devices and puts the
    addresses of the services into the set (needs nftset support)"""
    client_install_packages({"dnsmasq": "dnsmasq", "nft": "nftables"})
    code, out = output(["dnsmasq", "--version"])
    if code != 0 or "nftset" not in out or "no-nftset" in out:
        sys.exit("dnsmasq without nftset support (needs 2.87 or newer)")


def client_write_dnsmasq(config, directory=DNSMASQ_DIR):
    """True if the dnsmasq configuration changed"""
    path = client_dnsmasq_path(config["interface"], directory)
    old = read(path)
    if not config["services"]:
        if old:
            os.remove(path)
            return True
        return False
    new = client_dnsmasq(config)
    if new == old:
        return False
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".fhempy")
    # mkstemp: only root reads it, dnsmasq reads its files as root
    with os.fdopen(fd, "w") as f:
        f.write(new)
    os.replace(tmp, path)
    return True


def client_restart_dnsmasq():
    if has_systemd():
        run(["systemctl", "enable", "--quiet", "dnsmasq"])
        if run(["systemctl", "restart", "dnsmasq"]).returncode != 0:
            print("dnsmasq did not start: is port 53 used by another program?")


def client_check_address(address):
    """an IPv4 address from the command line, only digits and dots"""
    address = str(address or "")
    if not IPV4_ADDRESS.match(address):
        raise Invalid(f"invalid address {address}")
    try:
        return str(ipaddress.IPv4Address(address))
    except ValueError:
        raise Invalid(f"invalid address {address}") from None


def client_cmd_check(interface, address):
    """does a service address go through the tunnel: in the set and routed
    into the tunnel with the mark"""
    interface = client_check_interface(interface)
    ip = client_check_address(address)
    name = client_nft_name(interface)
    in_set = any(
        output(["nft", "get", "element", "inet", name, s, "{ " + ip + " }"])[0] == 0
        for s in ("svc4", "net4")
    )
    table = client_table(interface)
    code, route = output(["ip", "-4", "route", "get", ip, "mark", str(table)])
    routed = code == 0 and f"dev {interface}" in route
    print(json.dumps({"in_set": in_set, "routed": routed}))
    return 0


def client_cmd_status(interface):
    """wg show dump of the interface, exit code 3 if it isn't running"""
    code, out = output(["wg", "show", any_tunnel(interface), "dump"])
    if code != 0:
        print("not running")
        return 3
    print(out, end="")
    return 0


def client_cmd_connect(interface):
    """(re)starts the tunnel, it resolves the endpoint name again"""
    if not os.path.exists(client_config_path(interface)):
        sys.exit("no configuration, import one first")
    return client_start(interface, restart=True)


def client_cmd_disconnect(interface):
    """stops the tunnel, also after a reboot"""
    client_check_interface(interface)
    return client_stop(interface)


def client_files(interface):
    """files of fhempy for a tunnel besides its configuration"""
    return [
        client_nft_path(interface),
        client_dnsmasq_path(interface),
        client_dnsmasq_path(interface, NM_DNSMASQ_DIR),
    ]


def client_remove_files(interface, paths):
    dns = os.path.exists(client_dnsmasq_path(interface))
    for path in paths:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
    if dns:
        client_restart_dnsmasq()


def client_cmd_restore(interface):
    """a taken over tunnel runs with its own file again (take over failed)"""
    client_check_interface(interface)
    if client_restore_original(interface):
        client_remove_files(interface, client_files(interface))
    return client_start(interface, restart=True)


def client_cmd_remove(interface):
    """fhempy's tunnel is deleted, a taken over one runs with its own file
    again as before the take over"""
    client_stop(interface)
    paths = client_files(interface)
    restored = client_restore_original(interface)
    if not restored and CLIENT_INTERFACE.match(interface):
        paths.append(client_config_path(interface))
    client_remove_files(interface, paths)
    return client_start(interface, restart=False) if restored else 0


# --- tunnels set up by hand (e.g. wg0): offered to wireguard_client to take
# over, then stopped so that two tunnels don't fight over the same routes


def other_tunnel(name):
    """a tunnel set up by hand (or by the add_site of the wireguard module
    on another computer): not the server here, not one of fhempy's
    wireguard_client"""
    name = str(name or "")
    if not IFNAME.match(name) or CLIENT_INTERFACE.match(name) or name.startswith("."):
        raise Invalid(f"invalid tunnel {name}")
    path = os.path.join(CONFIG_DIR, name + ".conf")
    if os.path.islink(path) or not os.path.isfile(path):
        raise Invalid(f"no tunnel {name}")
    # wgfhempy: a server of the wireguard module here has no Endpoint, a
    # site set up by add_site connects to the server
    if name == INTERFACE and not tunnel_endpoint(read(path)):
        raise Invalid(f"{name} is the VPN server of this computer")
    return name, path


def any_tunnel(name):
    """a tunnel of wireguard_client or one which it uses as it is"""
    try:
        return client_check_interface(name)
    except Invalid:
        return other_tunnel(name)[0]


def tunnel_endpoint(text):
    """endpoint of the first peer, None for a server (peers without it)"""
    for line in text.splitlines():
        key, _, value = line.split("#", 1)[0].partition("=")
        if key.strip().lower() == "endpoint" and value.strip():
            return value.strip()
    return None


def client_cmd_list():
    """tunnels set up by hand which connect to a server: name, server,
    running. No keys."""
    found = []
    try:
        names = sorted(os.listdir(CONFIG_DIR))
    except OSError:
        names = []
    for file in names:
        if not file.endswith(".conf"):
            continue
        try:
            name, path = other_tunnel(file[: -len(".conf")])
        except Invalid:
            continue
        endpoint = tunnel_endpoint(read(path))
        if endpoint:
            found.append(
                {
                    "name": name,
                    "endpoint": endpoint[:260],
                    "running": output(["wg", "show", name])[0] == 0,
                }
            )
    print(json.dumps(found))
    return 0


def client_cmd_export(name):
    """the configuration of a tunnel set up by hand, for the take over"""
    name, path = other_tunnel(name)
    text = read(path)
    if not tunnel_endpoint(text):
        sys.exit(f"{name} is not a connection to a VPN server")
    print(text, end="")
    return 0


def client_cmd_stop_other(name):
    """stops a taken over tunnel, also after a reboot (its file stays)"""
    name, _ = other_tunnel(name)
    if has_systemd():
        run(["systemctl", "disable", "--quiet", "wg-quick@" + name])
        run(["systemctl", "stop", "wg-quick@" + name])
    if client_interface_up(name):
        run(["wg-quick", "down", name])
    return 0


def client_cmd_start_other(name, restart=False):
    """starts a tunnel used as it is (also after a reboot), restart: the
    server name is resolved again"""
    name, _ = other_tunnel(name)
    if has_systemd():
        run(["systemctl", "enable", "--quiet", "wg-quick@" + name])
        action = "restart" if restart else "start"
        return run(["systemctl", action, "wg-quick@" + name]).returncode
    if client_interface_up(name):
        if not restart:
            return 0
        run(["wg-quick", "down", name], stderr=subprocess.DEVNULL)
    return run(["wg-quick", "up", name]).returncode


def install_packages():
    missing = [
        package
        for tool, package in PACKAGES.items()
        if shutil.which(tool, path=ENV["PATH"]) is None
    ]
    if not missing:
        return
    if shutil.which("apt-get", path=ENV["PATH"]) is None:
        sys.exit("please install " + " ".join(missing) + " first")
    print("Installing " + " ".join(missing) + " ...")
    run(["apt-get", "-q", "update"], stdout=subprocess.DEVNULL)
    if run(["apt-get", "-y", "-q", "install"] + missing).returncode != 0:
        sys.exit("apt-get install " + " ".join(missing) + " failed")


def cmd_install(user):
    if not USER.match(user):
        sys.exit(f"invalid user name {user}")
    try:
        user = pwd.getpwnam(user).pw_name
    except KeyError:
        sys.exit(f"user {user} does not exist")
    install_packages()
    source = os.path.realpath(__file__)
    if source != INSTALL_PATH:
        tmp = INSTALL_PATH + ".new"
        shutil.copyfile(source, tmp)
        os.chown(tmp, 0, 0)
        os.chmod(tmp, 0o700)
        os.replace(tmp, INSTALL_PATH)
    line = f"{user} ALL=(root) NOPASSWD: {INSTALL_PATH}\n"
    fd, tmp = tempfile.mkstemp(dir="/etc/sudoers.d", prefix=".fhempy")
    with os.fdopen(fd, "w") as f:
        f.write(line)
    os.chmod(tmp, 0o440)
    if run(["visudo", "-cqf", tmp]).returncode != 0:
        os.remove(tmp)
        sys.exit("visudo rejected the sudoers line, nothing changed")
    os.replace(tmp, SUDOERS_PATH)
    # IP forwarding also after a reboot before the interface is up
    with open(SYSCTL_PATH, "w", encoding="utf-8") as f:
        f.write("# fhempy module wireguard\nnet.ipv4.ip_forward = 1\n")
    print(f"Installed {INSTALL_PATH}, {user} may run it with sudo.")
    return 0


def client_interfaces():
    try:
        names = os.listdir(CONFIG_DIR)
    except OSError:
        return []
    return [
        n[: -len(".conf")]
        for n in names
        if n.endswith(".conf")
        and (
            CLIENT_INTERFACE.match(n[: -len(".conf")])
            or read(os.path.join(CONFIG_DIR, n)).startswith(CLIENT_MARKER)
        )
    ]


def cmd_uninstall():
    cmd_stop()
    for interface in client_interfaces():
        client_cmd_remove(interface)
    for path in (CONFIG_PATH, SYSCTL_PATH, SUDOERS_PATH, INSTALL_PATH):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
    print("Removed the WireGuard server and tunnels of fhempy and the helper.")
    return 0


def main(argv):
    if not argv:
        sys.exit(
            "usage: version|apply|status|stop|install USER|uninstall|"
            "client-apply|client-status IF|client-connect IF|"
            "client-disconnect IF|client-remove IF|client-list|"
            "client-export NAME|client-stop-other NAME|client-start-other NAME|"
            "client-restart-other NAME|client-restore IF|"
            "client-check IF IP|client-wifi|client-hotspot-up|client-hotspot-down|"
            "client-hotspot-delay SECONDS [CONNECTION]|"
            "client-hotspot-power high|medium|low|minimum [CONNECTION]"
        )
    cmd, args = argv[0], argv[1:]
    if cmd == "version":
        print(HELPER_VERSION)
        return 0
    if os.geteuid() != 0:
        sys.exit("must run as root (sudo)")
    commands = {
        "apply": lambda: cmd_apply(sys.stdin),
        "status": cmd_status,
        "stop": cmd_stop,
        "uninstall": cmd_uninstall,
        "client-apply": lambda: client_cmd_apply(sys.stdin),
        "client-list": client_cmd_list,
        "client-wifi": client_cmd_wifi,
        "client-hotspot-up": lambda: client_cmd_hotspot_up(sys.stdin),
        "client-hotspot-down": client_cmd_hotspot_down,
    }
    per_interface = {
        "client-status": client_cmd_status,
        "client-connect": client_cmd_connect,
        "client-disconnect": client_cmd_disconnect,
        "client-remove": client_cmd_remove,
        "client-restore": client_cmd_restore,
        "client-export": client_cmd_export,
        "client-stop-other": client_cmd_stop_other,
        "client-start-other": client_cmd_start_other,
        "client-restart-other": lambda name: client_cmd_start_other(name, True),
    }
    try:
        if cmd == "client-check" and len(args) == 2:
            return client_cmd_check(*args)
        if cmd == "client-hotspot-delay" and len(args) in (1, 2):
            return client_cmd_hotspot_delay(*args)
        if cmd == "client-hotspot-power" and len(args) in (1, 2):
            return client_cmd_hotspot_power(*args)
        if cmd in commands and not args:
            return commands[cmd]()
        if cmd in per_interface and len(args) == 1:
            return per_interface[cmd](args[0])
    except Invalid as exc:
        sys.exit(str(exc))
    if cmd == "install" and len(args) == 1:
        return cmd_install(args[0])
    sys.exit(f"unknown command {' '.join(argv)}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
