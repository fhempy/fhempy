"""WireGuard on OpenWrt: the VPN server of fhempy (interface fhvpn), VPN
connections of the router to servers elsewhere (tunnels, interfaces
fhwg<n>) and the own Wi-Fi (fhhs). Everything is built as UCI sections
(network, firewall, dhcp, wireless) with these prefixes, OpenWrt does the
rest itself (netifd, firewall4, dnsmasq, hostapd)."""

import ipaddress

from ..wireguard import keys
from .uci import Batch, as_list

SERVER = "fhempyvpn"
HOTSPOT = "fhhs"
MAX_TUNNELS = 9
TUNNEL_NAME = r"^[a-z0-9]{1,8}$"
DEFAULT_PORT = 51820
KEEPALIVE = 25
# connections of the server: the devices send a handshake at least every
# 2 minutes (PersistentKeepalive), without one for longer they're gone
CONNECTED_SECONDS = 180
PRIVATE_NETS = [
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",
    "169.254.0.0/16",
]
VPN_NETWORKS = [f"10.{a}.{b}.0/24" for a in (99, 123, 209) for b in (7, 42, 77)]
HOTSPOT_NETWORKS = ["10.43.0.0/24", "10.44.0.0/24", "172.31.43.0/24"]
ACCESS_ALL = "all"
ACCESS_FHEM = "fhem"
ACCESS_INTERNET = "internet"
ACCESS_OPTIONS = (ACCESS_ALL, ACCESS_FHEM, ACCESS_INTERNET)
ACCESS_NAMES = {
    ACCESS_ALL: "everything at home",
    ACCESS_FHEM: "internet + FHEM only",
    ACCESS_INTERNET: "internet only",
}
# what goes through a tunnel of the router
TRAFFIC_REMOTE = "remote"
TRAFFIC_ALL = "all"
TRAFFIC_OPTIONS = (TRAFFIC_REMOTE, TRAFFIC_ALL)
CONFIGS = ("network", "firewall", "dhcp", "wireless")
APPLY_COMMAND = "uci batch && uci commit && reload_config"
REVERT_COMMAND = "for c in network firewall dhcp wireless; do uci revert $c; done"
# OpenWrt's packages for WireGuard (opkg until 24.10, apk from 25.x)
WG_PACKAGES = "kmod-wireguard wireguard-tools"
INSTALL_WG_SCRIPT = f"""set -e
if command -v apk >/dev/null; then
  apk update; apk add {WG_PACKAGES}; apk add luci-proto-wireguard || true
else
  opkg update; opkg install {WG_PACKAGES}; opkg install luci-proto-wireguard || true
fi
# netifd learns the new protocol only on a restart
/etc/init.d/network restart
"""
HAS_WG_COMMAND = "[ -e /lib/netifd/proto/wireguard.sh ] && command -v wg >/dev/null"
# domains through a tunnel: dnsmasq puts their addresses into a firewall set
HAS_NFTSET_COMMAND = "dnsmasq --version 2>/dev/null | grep -q ' nftset'"
# swaps dnsmasq for dnsmasq-full, the router itself uses a public DNS
# server meanwhile, its DHCP/DNS settings stay
INSTALL_DNSMASQ_FULL_SCRIPT = """set -e
cp /etc/config/dhcp /tmp/fhempy-dhcp.config
cp -P /tmp/resolv.conf /tmp/fhempy-resolv.conf 2>/dev/null || true
restore() {
  rm -f /tmp/resolv.conf; mv /tmp/fhempy-resolv.conf /tmp/resolv.conf 2>/dev/null || true
  cmp -s /tmp/fhempy-dhcp.config /etc/config/dhcp || cp /tmp/fhempy-dhcp.config /etc/config/dhcp
  /etc/init.d/dnsmasq restart || true
}
trap restore EXIT
if command -v apk >/dev/null; then
  apk update
  rm -f /tmp/resolv.conf; echo 'nameserver 1.1.1.1' > /tmp/resolv.conf
  apk del dnsmasq; apk add dnsmasq-full
else
  opkg update
  rm -f /tmp/resolv.conf; echo 'nameserver 1.1.1.1' > /tmp/resolv.conf
  opkg remove dnsmasq; opkg install dnsmasq-full
fi
"""


def choose_network(candidates, used):
    for candidate in candidates:
        net = ipaddress.IPv4Network(candidate)
        if not any(net.overlaps(u) for u in used):
            return net
    return ipaddress.IPv4Network(candidates[0])


def zone_of(state, network):
    """name of the firewall zone which contains this network interface"""
    for section in state.get("firewall", {}).values():
        if section.get(".type") == "zone" and network in as_list(
            section.get("network")
        ):
            return section.get("name")
    return None


def has_forwarding(state, src, dest):
    return any(
        s.get(".type") == "forwarding" and s.get("src") == src and s.get("dest") == dest
        for s in state.get("firewall", {}).values()
    )


def wireguard_interfaces(state):
    """{interface: section} of every WireGuard interface of the router"""
    return {
        name: section
        for name, section in state.get("network", {}).items()
        if section.get(".type") == "interface" and section.get("proto") == "wireguard"
    }


def peers_of(state, interface):
    return {
        name: section
        for name, section in state.get("network", {}).items()
        if section.get(".type") == f"wireguard_{interface}"
    }


# counters of all WireGuard interfaces (live speed on the device page)
DUMP_COMMAND = "wg show all dump"


def parse_dump(text):
    """{interface: {"listen_port", "public_key", "peers": {key: peer}}} of
    wg show all dump"""
    result = {}
    for line in text.splitlines():
        fields = line.split("\t")
        if len(fields) == 5:
            result[fields[0]] = {
                "public_key": fields[2],
                "listen_port": fields[3],
                "peers": {},
            }
        elif len(fields) >= 9:
            iface = result.setdefault(fields[0], {"peers": {}})
            try:
                iface["peers"][fields[1]] = {
                    "endpoint": "" if fields[3] == "(none)" else fields[3],
                    "allowed_ips": fields[4],
                    "handshake": int(fields[5]),
                    "rx": int(fields[6]),
                    "tx": int(fields[7]),
                }
            except ValueError:
                continue
    return result


# --- VPN server ---
# UCI is the only place of the settings: everything fhempy adds is a normal
# section which LuCI shows and which can be changed there. fhempy only adds
# or deletes its own sections when you run one of its commands and never
# rewrites the rest.


def server_create_batch(state, iface, private_key, port, network, zones):
    """a new VPN server (interface, firewall zone, port rule). An existing
    interface (also one set up in LuCI) is only switched on."""
    batch = Batch()
    if iface in state.get("network", {}):
        batch.delete("network", iface, "disabled")
        return batch
    net = ipaddress.IPv4Network(network)
    batch.section(
        "network",
        iface,
        "interface",
        proto="wireguard",
        private_key=private_key,
        listen_port=port,
        addresses=[f"{net.network_address + 1}/{net.prefixlen}"],
    )
    if not zone_of(state, iface):
        batch.section(
            "firewall",
            iface,
            "zone",
            name=iface,
            network=[iface],
            input="ACCEPT",
            output="ACCEPT",
            forward="REJECT",
            mtu_fix=True,
        )
        for dest in (zones.get("lan"), zones.get("wan")):
            if dest:
                batch.section(
                    "firewall", f"{iface}_to_{dest}", "forwarding", src=iface, dest=dest
                )
        if zones.get("lan"):
            # devices at home reach sites and devices in the VPN
            batch.section(
                "firewall",
                f"{iface}_from_{zones['lan']}",
                "forwarding",
                src=zones["lan"],
                dest=iface,
            )
    batch.section(
        "firewall",
        f"{iface}_port",
        "rule",
        name="fhempy VPN server",
        src=zones.get("wan") or "wan",
        proto="udp",
        dest_port=port,
        target="ACCEPT",
    )
    return batch


# vendor firmware (e.g. GL.iNet) runs its WireGuard server as interface with
# proto wgserver and keeps it in its own config wireguard_server
VENDOR_PROTO = "wgserver"
VENDOR_CONFIG = "wireguard_server"


def vendor_server_interfaces(state):
    return [
        name
        for name, section in state.get("network", {}).items()
        if section.get(".type") == "interface" and section.get("proto") == VENDOR_PROTO
    ]


def vendor_network(server):
    try:
        return ipaddress.ip_interface(server.get("address_v4") or "")
    except ValueError:
        return None


def vendor_public_key(server):
    public = server.get("public_key") or ""
    if not public and server.get("private_key"):
        try:
            public = keys.public_key(server["private_key"])
        except (ValueError, TypeError):
            public = ""
    return public


def vendor_peer_active(peer):
    return (
        peer.get(".type") == "peers"
        and peer.get("deprecated") != "1"
        and peer.get("enabled") != "0"
        and bool(peer.get("public_key"))
    )


def vendor_peer(name, peer):
    ips = [ip.strip() for ip in as_list(peer.get("client_ip")) for ip in ip.split(",")]
    ips = [ip for ip in ips if ip]
    psk = peer.get("presharedkey") if peer.get("presharedkey_enable") == "1" else None
    return {
        "section": name,
        "public_key": peer["public_key"],
        "private_key": peer.get("private_key"),
        "preshared_key": psk,
        "ip": ips[0].split("/")[0] if ips else "",
        "networks": [],
        "disabled": False,
        "access": ACCESS_ALL,
    }


def vendor_server_info(state, iface):
    """a WireGuard server of the router's own firmware: shown and watched,
    changed in the router's web interface"""
    section = state.get("network", {}).get(iface) or {}
    config = state.get(VENDOR_CONFIG, {})
    servers = {n: s for n, s in config.items() if s.get(".type") == "servers"}
    server = servers.get(section.get("config")) or next(iter(servers.values()), {})
    network = vendor_network(server)
    public = vendor_public_key(server)
    peers = {}
    for name, peer in config.items():
        if vendor_peer_active(peer):
            peers[peer_name(name, {"description": peer.get("name")})] = vendor_peer(
                name, peer
            )
    return {
        "interface": iface,
        "port": server.get("port") or "",
        "network": str(network.network) if network else None,
        "address": str(network.ip) if network else None,
        "public_key": public,
        "disabled": section.get("disabled") == "1" or server.get("enable") == "0",
        "peers": peers,
        "vendor": True,
    }


def server_info(state, iface):
    """the VPN server as UCI has it: port, network, keys and devices"""
    section = state.get("network", {}).get(iface)
    if section and section.get("proto") == VENDOR_PROTO:
        return vendor_server_info(state, iface)
    if not section or section.get("proto") != "wireguard":
        return None
    network = None
    for address in as_list(section.get("addresses")):
        try:
            interface = ipaddress.ip_interface(address)
        except ValueError:
            continue
        if interface.version == 4:
            network = interface
            break
    private = section.get("private_key") or ""
    try:
        public = keys.public_key(private) if private else ""
    except (ValueError, TypeError):
        public = ""
    peers = {}
    for name, peer in peers_of(state, iface).items():
        ips = as_list(peer.get("allowed_ips"))
        own_ip = next((ip for ip in ips if ip.endswith("/32")), ips[0] if ips else "")
        peers[peer_name(name, peer)] = {
            "section": name,
            "public_key": peer.get("public_key", ""),
            "private_key": peer.get("private_key"),
            "preshared_key": peer.get("preshared_key"),
            "ip": own_ip.split("/")[0],
            "networks": [ip for ip in ips if ip != own_ip],
            "disabled": peer.get("disabled") == "1",
            "access": access_of(state, iface, peer_name(name, peer)),
        }
    return {
        "interface": iface,
        "port": section.get("listen_port") or "",
        "network": str(network.network) if network else None,
        "address": str(network.ip) if network else None,
        "public_key": public,
        "disabled": section.get("disabled") == "1",
        "peers": peers,
    }


def peer_name(section_name, peer):
    from .clients import safe_name

    return safe_name(peer.get("description")) or section_name


def peer_section(iface, name):
    return f"{iface}_p_{name}"


def rules_prefix(iface, name):
    return f"fh_{iface}_{name}"


def peer_add_batch(state, iface, name, client, fhem):
    batch = Batch()
    batch.section(
        "network",
        peer_section(iface, name),
        f"wireguard_{iface}",
        description=name,
        public_key=client["public_key"],
        # LuCI shows the configuration and QR code of the device with it
        private_key=client["private_key"],
        preshared_key=client["preshared_key"],
        allowed_ips=[f"{client['ip']}/32"] + client.get("networks", []),
        route_allowed_ips=True,
    )
    access_rules(batch, state, iface, name, client["ip"], client.get("access"), fhem)
    return batch


def peer_remove_batch(state, iface, name, section):
    batch = Batch()
    batch.delete("network", section)
    batch.delete_prefix(state, "firewall", rules_prefix(iface, name))
    return batch


def access_batch(state, iface, name, ip, access, fhem):
    batch = Batch()
    batch.delete_prefix(state, "firewall", rules_prefix(iface, name))
    access_rules(batch, state, iface, name, ip, access, fhem)
    return batch


def access_of(state, iface, name):
    prefix = rules_prefix(iface, name)
    rules = state.get("firewall", {})
    if f"{prefix}_home" not in rules:
        return ACCESS_ALL
    return ACCESS_FHEM if f"{prefix}_fhem" in rules else ACCESS_INTERNET


def access_rules(batch, state, iface, name, ip, access, fhem):
    """firewall rules (shown in LuCI as traffic rules) for a device which
    may not reach everything at home"""
    access = access or ACCESS_ALL
    if access == ACCESS_ALL:
        return
    zone = zone_of(state, iface) or iface
    prefix = rules_prefix(iface, name)
    batch.section(
        "firewall",
        f"{prefix}_dns",
        "rule",
        name=f"fhempy VPN {name} DNS",
        src=zone,
        src_ip=ip,
        proto="tcp udp",
        dest_port=53,
        target="ACCEPT",
    )
    batch.section(
        "firewall",
        f"{prefix}_router",
        "rule",
        name=f"fhempy VPN {name} not the router",
        src=zone,
        src_ip=ip,
        proto="all",
        target="REJECT",
    )
    if access == ACCESS_FHEM and fhem.get("ip"):
        batch.section(
            "firewall",
            f"{prefix}_fhem",
            "rule",
            name=f"fhempy VPN {name} FHEM",
            src=zone,
            src_ip=ip,
            dest="*",
            dest_ip=fhem["ip"],
            proto="tcp",
            dest_port=" ".join(str(p) for p in fhem.get("ports") or [8083]),
            target="ACCEPT",
        )
    batch.section(
        "firewall",
        f"{prefix}_home",
        "rule",
        name=f"fhempy VPN {name} nothing at home",
        src=zone,
        src_ip=ip,
        dest="*",
        dest_ip=PRIVATE_NETS,
        proto="all",
        target="REJECT",
    )


def full_tunnel(client, client_traffic):
    if client.get("networks"):
        return False
    return client_traffic == "all" or (client.get("access") or ACCESS_ALL) != ACCESS_ALL


def client_conf(server, name, endpoint, lan_networks, dns, client_traffic):
    """WireGuard configuration of a device (QR code), None without its
    private key (a device set up elsewhere)"""
    client = server["peers"][name]
    if not client.get("private_key"):
        return None
    net = ipaddress.IPv4Network(server["network"])
    host = endpoint or "YOUR-PUBLIC-ADDRESS"
    if ":" in host:
        host = f"[{host}]"
    lines = [
        "[Interface]",
        f"PrivateKey = {client['private_key']}",
        f"Address = {client['ip']}/32",
    ]
    if full_tunnel(client, client_traffic):
        allowed = "0.0.0.0/0, ::/0"
        if dns:
            lines.append(f"DNS = {dns}")
    else:
        nets = [str(net)] + list(lan_networks)
        nets += [
            n
            for other, c in server["peers"].items()
            if other != name
            for n in c.get("networks", [])
        ]
        allowed = ", ".join(nets)
    if client.get("networks"):
        lines += site_lines(net, lan_networks)
    lines += ["", "[Peer]", f"PublicKey = {server['public_key']}"]
    if client.get("preshared_key"):
        lines.append(f"PresharedKey = {client['preshared_key']}")
    lines += [
        f"Endpoint = {host}:{server['port']}",
        f"AllowedIPs = {allowed}",
        f"PersistentKeepalive = {KEEPALIVE}",
    ]
    return "\n".join(lines) + "\n"


def site_lines(vpn_net, lan_networks):
    """the Linux computer of another site forwards into its network and
    hides the devices of home behind its own address there"""
    out = "$(ip -4 route show default | awk '{print $5; exit}')"
    lines = []
    for action, word in (("A", "PostUp"), ("D", "PostDown")):
        if action == "A":
            lines.append(f"{word} = sysctl -q -w net.ipv4.ip_forward=1")
        lines += [
            f"{word} = iptables -{action} FORWARD -i %i -j ACCEPT",
            f"{word} = iptables -{action} FORWARD -o %i -j ACCEPT",
        ]
        lines += [
            f"{word} = iptables -t nat -{action} POSTROUTING -s {src} -o {out} "
            "-j MASQUERADE"
            for src in [str(vpn_net)] + list(lan_networks)
        ]
    return lines


def next_client_ip(server):
    net = ipaddress.IPv4Network(server["network"])
    used = {c["ip"] for c in server["peers"].values()} | {server.get("address")}
    for host in net.hosts():
        if str(host) not in used:
            return str(host)
    return None


# --- tunnels: the router connects to a VPN server elsewhere ---


def tunnel_table(index):
    return 51900 + index


def tunnel_priority(index):
    return 5000 + index * 10


def tunnel_mark(index):
    return f"0x{(0xF0 + index) << 16:x}/0xff0000"


def policy_prefix(iface):
    return f"fh_{iface}"


def tunnel_uses_table(tunnel, hotspot):
    return bool(
        tunnel.get("devices")
        or tunnel.get("services")
        or tunnel.get("domains")
        or (hotspot and hotspot.get("via") == tunnel["interface"])
    )


def tunnel_create_batch(state, iface, name, conf, zones):
    """a new VPN connection of the router from an imported configuration:
    interface, peer and firewall zone, like LuCI creates them"""
    peer = conf["peer"]
    lan = zones.get("lan") or "lan"
    batch = Batch()
    batch.section(
        "network",
        iface,
        "interface",
        proto="wireguard",
        private_key=conf["private_key"],
        addresses=conf["addresses"],
        mtu=conf.get("mtu"),
    )
    batch.section(
        "network",
        f"{iface}_server",
        f"wireguard_{iface}",
        description=name,
        public_key=peer["public_key"],
        preshared_key=peer.get("preshared_key"),
        endpoint_host=peer["host"],
        endpoint_port=peer["port"],
        allowed_ips=peer["allowed_ips"],
        # fhempy adds the routes as static routes (traffic remote / all)
        route_allowed_ips=False,
        persistent_keepalive=peer.get("keepalive") or KEEPALIVE,
    )
    if not zone_of(state, iface):
        batch.section(
            "firewall",
            iface,
            "zone",
            name=iface,
            network=[iface],
            input="REJECT",
            output="ACCEPT",
            forward="REJECT",
            masq=True,
            mtu_fix=True,
        )
        batch.section("firewall", f"{iface}_lan", "forwarding", src=lan, dest=iface)
    return batch


def tunnel_remove_batch(state, tunnel):
    iface = tunnel["interface"]
    batch = Batch()
    for config in ("network", "firewall", "dhcp"):
        batch.delete_prefix(state, config, policy_prefix(iface))
    if tunnel.get("own"):
        if iface in state.get("network", {}):
            batch.delete("network", iface)
        for name in peers_of(state, iface):
            batch.delete("network", name)
        for name, section in state.get("firewall", {}).items():
            if (section.get(".type") == "zone" and section.get("name") == iface) or (
                section.get(".type") == "forwarding"
                and iface in (section.get("src"), section.get("dest"))
            ):
                batch.delete("firewall", name)
    return batch


def tunnel_policy_batch(state, tunnel, zones, hotspot, networks_of_services):
    """what goes through the tunnel: fhempy's own routes, rules and sets
    (prefix fh_<interface>, shown in LuCI as static routes, IP rules,
    traffic rules and IP sets). They are written again on every change of a
    setting of the tunnel in fhempy."""
    iface = tunnel["interface"]
    prefix = policy_prefix(iface)
    batch = Batch()
    for config in ("network", "firewall", "dhcp"):
        batch.delete_prefix(state, config, prefix)
    lan = zones.get("lan") or "lan"
    zone = zone_of(state, iface)
    if tunnel.get("own"):
        for number, net in enumerate(tunnel.get("remote_networks") or [], 1):
            batch.section(
                "network", f"{prefix}_net{number}", "route", interface=iface, target=net
            )
        if tunnel.get("traffic") == TRAFFIC_ALL:
            # two halves are more specific than the default route of the
            # internet connection, the VPN server itself stays reachable
            # (netifd adds a host route to the endpoint)
            for number, half in enumerate(("0.0.0.0/1", "128.0.0.0/1"), 1):
                batch.section(
                    "network",
                    f"{prefix}_all{number}",
                    "route",
                    interface=iface,
                    target=half,
                )
    if zone and tunnel.get("share_network"):
        batch.section("firewall", f"{prefix}_in", "forwarding", src=zone, dest=lan)
    if tunnel_uses_table(tunnel, hotspot):
        if zone and not has_forwarding(state, lan, zone):
            batch.section("firewall", f"{prefix}_lan", "forwarding", src=lan, dest=zone)
        policy_sections(batch, tunnel, prefix, lan, hotspot, networks_of_services)
    dns_sections(batch, tunnel, prefix, lan)
    return batch


def dns_sections(batch, tunnel, prefix, lan):
    """all DNS lookups through the tunnel: the router asks only the DNS
    servers of the VPN (dnsmasq, see dnsmasq_servers_batch), routes to them
    go through the tunnel, and devices which ask another DNS server
    directly (port 53) are sent to the router"""
    servers = tunnel.get("dns_servers") or []
    if not tunnel.get("dns") or not servers:
        return
    iface = tunnel["interface"]
    for number, ip in enumerate(servers, 1):
        batch.section(
            "network", f"{prefix}_dns{number}", "route", interface=iface, target=ip
        )
    batch.section(
        "firewall",
        f"{prefix}_dns",
        "redirect",
        name=f"fhempy DNS through VPN {tunnel.get('name') or iface}",
        src=lan,
        proto=["tcp", "udp"],
        src_dport="53",
        dest_port="53",
        target="DNAT",
        family="ipv4",
    )


def dnsmasq_section(state):
    """(name, section) of the first dnsmasq instance"""
    for name, section in state.get("dhcp", {}).items():
        if section.get(".type") == "dnsmasq":
            return name, section
    return None, {}


def dnsmasq_saved(state):
    """what fhempy changes at dnsmasq for DNS through a tunnel, to restore
    it afterwards"""
    _, section = dnsmasq_section(state)
    return {
        "noresolv": section.get("noresolv"),
        "server": as_list(section.get("server")),
    }


def dnsmasq_servers_batch(state, servers):
    name, _ = dnsmasq_section(state)
    batch = Batch()
    if name is None:
        return batch
    batch.option("dhcp", name, "noresolv", True)
    batch.option("dhcp", name, "server", list(servers))
    return batch


def dnsmasq_restore_batch(state, saved):
    name, section = dnsmasq_section(state)
    batch = Batch()
    if name is None:
        return batch
    if saved.get("noresolv") is None:
        if "noresolv" in section:
            batch.delete("dhcp", name, "noresolv")
    else:
        batch.option("dhcp", name, "noresolv", saved["noresolv"])
    if saved.get("server"):
        batch.option("dhcp", name, "server", saved["server"])
    elif "server" in section:
        batch.delete("dhcp", name, "server")
    return batch


def policy_sections(batch, tunnel, prefix, lan, hotspot, networks_of_services):
    """only some devices / services / the own Wi-Fi through the tunnel: a
    routing table with the tunnel as default route and rules which choose
    it, local destinations stay in the main table"""
    index = tunnel["index"]
    table = tunnel_table(index)
    priority = tunnel_priority(index)
    iface = tunnel["interface"]
    batch.section(
        "network",
        f"{prefix}_default",
        "route",
        interface=iface,
        target="0.0.0.0/0",
        table=table,
    )
    batch.section(
        "network",
        f"{prefix}_local",
        "rule",
        lookup="main",
        suppress_prefixlength=0,
        priority=priority,
    )
    for number, ip in enumerate(tunnel.get("devices") or [], 1):
        batch.section(
            "network",
            f"{prefix}_dev{number}",
            "rule",
            src=f"{ip}/32",
            lookup=table,
            priority=priority + 1,
        )
    if hotspot and hotspot.get("via") == iface:
        batch.section(
            "network",
            f"{prefix}_wifi",
            "rule",
            **{"in": HOTSPOT},
            lookup=table,
            priority=priority + 1,
        )
    domains = list(tunnel.get("domains") or [])
    if domains or networks_of_services:
        batch.section(
            "firewall",
            f"{prefix}_set",
            "ipset",
            name=prefix,
            family="ipv4",
            match=["dest_ip"],
            entry=list(networks_of_services) or None,
        )
        if domains:
            batch.section(
                "dhcp",
                f"{prefix}_set",
                "ipset",
                name=[prefix],
                domain=domains,
                table="fw4",
                table_family="inet",
            )
        batch.section(
            "firewall",
            f"{prefix}_mark",
            "rule",
            name=f"fhempy VPN {tunnel.get('name') or iface} services",
            src=lan,
            ipset=prefix,
            family="ipv4",
            proto="all",
            target="MARK",
            set_mark=tunnel_mark(index),
        )
        batch.section(
            "network",
            f"{prefix}_mark",
            "rule",
            mark=tunnel_mark(index),
            lookup=table,
            priority=priority + 1,
        )


# --- own Wi-Fi ---


def hotspot_create_batch(state, ssid, password, radio, network):
    """a new Wi-Fi with its own network, created once: name, password and
    everything else can be changed in LuCI afterwards"""
    net = ipaddress.IPv4Network(network)
    batch = Batch()
    batch.section(
        "wireless",
        HOTSPOT,
        "wifi-iface",
        device=radio,
        mode="ap",
        ssid=ssid,
        encryption="psk2",
        key=password,
        network=HOTSPOT,
        isolate=True,
    )
    batch.section(
        "network",
        HOTSPOT,
        "interface",
        proto="static",
        ipaddr=str(net.network_address + 1),
        netmask=str(net.netmask),
    )
    batch.section(
        "dhcp",
        HOTSPOT,
        "dhcp",
        interface=HOTSPOT,
        start=100,
        limit=150,
        leasetime="12h",
    )
    batch.section(
        "firewall",
        HOTSPOT,
        "zone",
        name=HOTSPOT,
        network=[HOTSPOT],
        input="REJECT",
        output="ACCEPT",
        forward="REJECT",
    )
    for name, proto, port in (("dhcp", "udp", "67-68"), ("dns", "tcp udp", 53)):
        batch.section(
            "firewall",
            f"{HOTSPOT}_{name}",
            "rule",
            name=f"fhempy Wi-Fi {name.upper()}",
            src=HOTSPOT,
            proto=proto,
            dest_port=port,
            target="ACCEPT",
        )
    return batch


def hotspot_route_batch(state, dest):
    """where the own Wi-Fi goes: a tunnel zone (nothing if it is down) or
    the internet of the router"""
    batch = Batch()
    if f"{HOTSPOT}_out" in state.get("firewall", {}):
        batch.delete("firewall", f"{HOTSPOT}_out")
    if dest:
        batch.section(
            "firewall", f"{HOTSPOT}_out", "forwarding", src=HOTSPOT, dest=dest
        )
    return batch


def hotspot_remove_batch(state):
    batch = Batch()
    for config in CONFIGS:
        batch.delete_prefix(state, config, HOTSPOT)
    return batch


def hotspot_info(state):
    section = state.get("wireless", {}).get(HOTSPOT)
    if not section:
        return None
    return {
        "ssid": section.get("ssid", ""),
        "password": section.get("key", ""),
        "radio": section.get("device", ""),
        "disabled": section.get("disabled") == "1",
    }


def radios(state):
    """{radio: band} of the Wi-Fi chips of the router"""
    return {
        name: section.get("band") or section.get("hwmode") or ""
        for name, section in state.get("wireless", {}).items()
        if section.get(".type") == "wifi-device"
    }


def ddns_hostname(state):
    """the DynDNS name the router itself keeps up to date (ddns-scripts)"""
    for section in state.get("ddns", {}).values():
        if section.get(".type") == "service" and section.get("enabled") == "1":
            name = section.get("lookup_host") or section.get("domain")
            if name and "@" not in name:
                return name
    return None
