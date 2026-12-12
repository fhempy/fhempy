"""Reads a WireGuard configuration (.conf file or the text of a QR code) as
FRITZ!Box, OpenWrt, a VPN provider or the fhempy module wireguard give it
out, and works out which networks go through the tunnel."""

import base64
import binascii
import ipaddress
import re

# lines which would run commands as root or change the routing of the whole
# computer: never taken over, the helper writes its own fixed ones
IGNORED_KEYS = {
    "preup",
    "postup",
    "predown",
    "postdown",
    "table",
    "fwmark",
    "saveconfig",
    "listenport",
}
HOSTNAME = re.compile(
    r"^(?=.{1,253}$)[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$"
)
# sends everything: 0.0.0.0/0, ::/0 and the halves some apps write instead
DEFAULT_ROUTES = {
    "0.0.0.0/0",
    "::/0",
    "0.0.0.0/1",
    "128.0.0.0/1",
    "::/1",
    "8000::/1",
}
# routes a configuration sets up itself with Table = off (e.g. a site of
# the fhempy module wireguard): the networks behind the VPN server
POSTUP_ROUTE = re.compile(r"^ip\s+(?:-4\s+)?route\s+add\s+(\S+)\s+dev\s+%i$")
DEFAULT_KEEPALIVE = 25
MAX_TEXT = 8000


class ConfError(Exception):
    pass


def decode(text):
    """the configuration as text: plain or base64 (the device page sends
    it base64 so that newlines and spaces survive the set command)"""
    text = str(text or "").strip()
    if not text:
        raise ConfError("The configuration is empty")
    if "[" not in text:
        try:
            raw = base64.b64decode(text + "=" * (-len(text) % 4), validate=True)
            text = raw.decode("utf-8")
        except (binascii.Error, ValueError, UnicodeDecodeError):
            raise ConfError(
                "This is not a WireGuard configuration (it starts with [Interface])"
            ) from None
    if len(text) > MAX_TEXT:
        raise ConfError("The configuration is too long")
    return text


def check_key(value, what):
    try:
        raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raw = b""
    if len(raw) != 32:
        raise ConfError(f"{what} is not a valid WireGuard key")
    return base64.b64encode(raw).decode()


def split(value):
    return [v.strip() for v in value.split(",") if v.strip()]


def parse_endpoint(value):
    """('host', port) of host:port, [v6]:port"""
    value = value.strip()
    match = re.match(r"^\[([0-9A-Fa-f:.]+)\]:(\d+)$", value) or re.match(
        r"^([^:\[\]]+):(\d+)$", value
    )
    if not match:
        raise ConfError(f"Endpoint {value} is not host:port")
    host, port = match.group(1), int(match.group(2))
    if not 1 <= port <= 65535:
        raise ConfError(f"Invalid port in endpoint {value}")
    try:
        host = str(ipaddress.ip_address(host))
    except ValueError:
        if not HOSTNAME.match(host):
            raise ConfError(f"Invalid address in endpoint {value}") from None
    return host, port


def sections(text):
    """[(section name, [(key, value)])]"""
    result = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            result.append((line[1:-1].strip().lower(), []))
            continue
        if "=" not in line or not result:
            raise ConfError(f"Line {number} is not understood: {raw.strip()[:60]}")
        key, value = line.split("=", 1)
        result[-1][1].append((key.strip().lower(), value.strip()))
    return result


def parse(text):
    """the configuration as dict, ConfError with a readable reason"""
    text = decode(text)
    found = sections(text)
    interfaces = [s for s in found if s[0] == "interface"]
    peers = [s for s in found if s[0] == "peer"]
    if len(interfaces) != 1:
        raise ConfError("The configuration needs exactly one [Interface] section")
    if not peers:
        raise ConfError("The configuration has no [Peer] (the VPN server)")
    if len(peers) > 1:
        raise ConfError(
            "The configuration has several [Peer] sections, only one VPN "
            "server per device is possible: define one device per server"
        )
    config = {"addresses": [], "dns": [], "mtu": None, "ignored": [], "routes": []}
    for key, value in interfaces[0][1]:
        if key == "privatekey":
            config["private_key"] = check_key(value, "PrivateKey")
        elif key == "address":
            for part in split(value):
                try:
                    config["addresses"].append(str(ipaddress.ip_interface(part)))
                except ValueError:
                    raise ConfError(f"Invalid address {part}") from None
        elif key == "dns":
            for part in split(value):
                try:
                    config["dns"].append(str(ipaddress.ip_address(part)))
                except ValueError:
                    # search domains: the computer keeps its own
                    pass
        elif key == "mtu":
            try:
                mtu = int(value)
            except ValueError:
                mtu = 0
            if not 576 <= mtu <= 9000:
                raise ConfError(f"Invalid MTU {value}")
            config["mtu"] = mtu
        elif key in IGNORED_KEYS:
            config["ignored"].append(key)
            if key == "postup":
                read_postup(config, value)
    peer = {"preshared_key": None, "allowed_ips": [], "keepalive": None}
    for key, value in peers[0][1]:
        if key == "publickey":
            peer["public_key"] = check_key(value, "PublicKey")
        elif key == "presharedkey":
            peer["preshared_key"] = check_key(value, "PresharedKey")
        elif key == "endpoint":
            peer["host"], peer["port"] = parse_endpoint(value)
        elif key == "allowedips":
            for part in split(value):
                try:
                    net = str(ipaddress.ip_network(part, strict=False))
                except ValueError:
                    raise ConfError(f"Invalid network {part} in AllowedIPs") from None
                if net not in peer["allowed_ips"]:
                    peer["allowed_ips"].append(net)
        elif key == "persistentkeepalive":
            if value.lower() == "off":
                peer["keepalive"] = 0
                continue
            try:
                peer["keepalive"] = int(value)
            except ValueError:
                raise ConfError(f"Invalid PersistentKeepalive {value}") from None
    if "private_key" not in config:
        raise ConfError("PrivateKey is missing in [Interface]")
    if not config["addresses"]:
        raise ConfError("Address is missing in [Interface]")
    if "public_key" not in peer:
        raise ConfError("PublicKey of the server is missing in [Peer]")
    if "host" not in peer:
        raise ConfError(
            "Endpoint is missing in [Peer]: the address of the VPN server, "
            "e.g. myhome.example.com:51820"
        )
    if not peer["allowed_ips"]:
        raise ConfError("AllowedIPs is missing in [Peer]")
    if not peer["keepalive"]:
        # behind the router of this site: keeps the connection open and
        # gives a handshake every 2 minutes (connection check)
        peer["keepalive"] = DEFAULT_KEEPALIVE
    config["peer"] = peer
    return config


def read_postup(config, value):
    """remembers what a PostUp command does (it is never run): routes into
    the tunnel, and whether other devices are routed through it (ip rule)"""
    value = " ".join(value.split())
    match = POSTUP_ROUTE.match(value)
    if match:
        try:
            net = str(ipaddress.ip_network(match.group(1), strict=False))
        except ValueError:
            return
        if not is_default_route(net) and net not in config["routes"]:
            config["routes"].append(net)
    elif value.startswith("ip rule add") or value.startswith("ip -4 rule add"):
        # e.g. via_home of the module wireguard: "iif eth0" = all devices
        # which use this computer as router, "from <ip>" = single devices
        devices = config.setdefault("device_rules", {"all": False, "addresses": []})
        words = value.split()
        if "iif" in words:
            devices["all"] = True
        if "from" in words and words.index("from") + 1 < len(words):
            try:
                address = str(ipaddress.IPv4Address(words[words.index("from") + 1]))
            except ValueError:
                return
            if address not in devices["addresses"]:
                devices["addresses"].append(address)


def is_default_route(net):
    return str(net) in DEFAULT_ROUTES


def wants_all_traffic(config):
    return any(is_default_route(n) for n in config["peer"]["allowed_ips"])


def remote_networks(config, override=None):
    """the networks behind the VPN server. override: attribute
    remote_networks. Otherwise AllowedIPs without the default route, a
    configuration which only says "everything" gets the network of its own
    VPN address (FRITZ!Box: the home network of the box) or the routes its
    PostUp commands set up (Table = off)."""
    if override:
        return [str(ipaddress.ip_network(n, strict=False)) for n in split(override)]
    nets = [n for n in config["peer"]["allowed_ips"] if not is_default_route(n)]
    if nets:
        return nets
    if config.get("routes"):
        return list(config["routes"])
    result = []
    for address in config["addresses"]:
        iface = ipaddress.ip_interface(address)
        if iface.version == 4 and iface.network.prefixlen < 32:
            result.append(str(iface.network))
    return result


def overlaps(nets, local):
    """[(remote network, local network)] which collide"""
    result = []
    for net in nets:
        net = ipaddress.ip_network(net)
        for other in local:
            other = ipaddress.ip_network(other, strict=False)
            if net.version == other.version and net.overlaps(other):
                result.append((str(net), str(other)))
                break
    return result
