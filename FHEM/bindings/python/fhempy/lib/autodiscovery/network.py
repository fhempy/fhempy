"""The computers and devices in the local network: address, MAC and name."""

import ipaddress
import socket

import ifaddr

PROBE_PORT = 5353
# Linux NUD states with a known MAC: REACHABLE, STALE, DELAY, PROBE
KNOWN_MAC_STATES = 0x02 | 0x04 | 0x08 | 0x10
MAX_HOSTS = 1024


def local_networks():
    """IPv4 networks of this host, at most MAX_HOSTS addresses each."""
    networks = []
    for adapter in ifaddr.get_adapters():
        for address in adapter.ips:
            if not isinstance(address.ip, str):
                continue
            ip = ipaddress.ip_address(address.ip)
            if ip.is_loopback or ip.is_link_local:
                continue
            prefix = max(address.network_prefix, 22)
            network = ipaddress.ip_network(f"{ip}/{prefix}", strict=False)
            if network.num_addresses <= MAX_HOSTS:
                networks.append((network, str(ip)))
    return networks


def probe(networks):
    """One UDP packet to every address, the kernel resolves their MACs."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setblocking(False)
        for network, own_ip in networks:
            for host in network.hosts():
                if str(host) == own_ip:
                    continue
                try:
                    sock.sendto(b"fhempy", (str(host), PROBE_PORT))
                except OSError:
                    pass


def wake(ip):
    """The kernel resolves the MAC of one address"""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setblocking(False)
        try:
            sock.sendto(b"fhempy", (ip, PROBE_PORT))
        except OSError:
            pass


def hostname_of(ip):
    try:
        return socket.gethostbyaddr(ip)[0].split(".")[0]
    except OSError:
        return ""


def known_neighbours(neighbours):
    """mac -> {mac, ip} of all neighbours with a known MAC"""
    found = {}
    for (ip, _), (mac, state) in neighbours.items():
        if not mac or mac == "00:00:00:00:00:00":
            continue
        if not state & KNOWN_MAC_STATES:
            continue
        found[mac] = {"mac": mac, "ip": ip}
    return found
