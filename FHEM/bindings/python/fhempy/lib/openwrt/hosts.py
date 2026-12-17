"""Fixed addresses: a device always gets the same IP from the router (static
lease, uci dhcp host = LuCI Network > DHCP and DNS > Static Leases)."""

import html
import ipaddress
import re

from . import clients as cl
from . import ui, uci
from .router import RouterError

HOST_PREFIX = "fh_host"


def host_section(mac):
    return f"{HOST_PREFIX}_{mac.replace(':', '')}"


def static_hosts(state):
    """{mac: {section, ip, name, own}} of all static leases"""
    result = {}
    for name, section in state.get("dhcp", {}).items():
        if section.get(".type") != "host":
            continue
        for mac in uci.as_list(section.get("mac")):
            for part in str(mac).split():
                mac_norm = cl.normal_mac(part)
                if mac_norm and section.get("ip"):
                    result[mac_norm] = {
                        "section": name,
                        "ip": str(section.get("ip")),
                        "name": section.get("name") or "",
                        "own": name == host_section(mac_norm),
                    }
    return result


def lan_network(state):
    lan = state.get("network", {}).get("lan", {})
    addresses = uci.as_list(lan.get("ipaddr"))
    if not addresses:
        return None
    address = addresses[0]
    try:
        if "/" in address:
            return ipaddress.IPv4Interface(address)
        return ipaddress.IPv4Interface(
            f"{address}/{lan.get('netmask') or '255.255.255.0'}"
        )
    except ValueError:
        return None


def host_name(text):
    """a name dnsmasq accepts (letters, digits, -)"""
    name = re.sub(r"[^A-Za-z0-9-]+", "-", str(text or "")).strip("-")
    return name[:63]


def check_ip(state, clients, mac, ip):
    """the address as text or ValueError"""
    lan = lan_network(state)
    if lan is None:
        raise ValueError("The router has no fixed address in its own network")
    try:
        address = ipaddress.IPv4Address(str(ip).strip())
    except ValueError:
        raise ValueError(f"Invalid address {ip}") from None
    net = lan.network
    if address not in net or address in (net.network_address, net.broadcast_address):
        raise ValueError(f"{address} is not in the home network {net}")
    if address == lan.ip:
        raise ValueError(f"{address} is the address of the router")
    for other, host in static_hosts(state).items():
        if other != mac and host["ip"] == str(address):
            raise ValueError(
                f"{address} is the fixed address of {host['name'] or other} already"
            )
    for other, client in clients.items():
        if other != mac and client.get("online") and client.get("ip") == str(address):
            raise ValueError(
                f"{address} is used by {client.get('name') or other} right now"
            )
    return str(address)


def host_batch(mac, ip, name):
    batch = uci.Batch()
    batch.section("dhcp", host_section(mac), "host", mac=mac, ip=ip, name=name)
    return batch


def host_remove_batch(mac):
    batch = uci.Batch()
    batch.delete("dhcp", host_section(mac))
    return batch


class HostsMixin:
    SETS = {
        "static_ip": {
            "args": ["device"],
            "argsh": ["device", "ip", "name"],
            "help": "The device always gets the same address, e.g. "
            "<code>static_ip phone-anna</code> keeps its current address, "
            "<code>static_ip aa:bb:cc:dd:ee:ff ip=192.168.1.50</code>. Device: "
            "MAC, IP or name of the device list.",
        },
        "static_ip_remove": {
            "args": ["device"],
            "help": "The device gets any free address again.",
        },
    }
    CLIENT_BUTTONS = ["static_ip_button"]

    async def set_static_ip(self, hash, params):
        await self.ensure_state()
        mac, client = self.find_client(params.get("device"))
        if not mac:
            return f"Unknown device {params.get('device')}: MAC, IP or name of the list"
        existing = static_hosts(self.uci).get(mac)
        if existing and not existing["own"]:
            return (
                f"The device has the fixed address {existing['ip']} already "
                "(set in LuCI, change it there)"
            )
        wanted = params.get("ip") or (existing or {}).get("ip") or client.get("ip")
        if not wanted:
            return "The device has no address right now, give one: ip=..."
        try:
            ip = check_ip(self.uci, self.clients, mac, wanted)
        except ValueError as err:
            return str(err)
        name = host_name(
            params.get("name") or (existing or {}).get("name") or client.get("name")
        ) or mac.replace(":", "")
        try:
            await self.apply(host_batch(mac, ip, name))
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        if client.get("ip") and client.get("ip") != ip:
            return (
                f"Saved: {name} gets {ip} when it connects again (e.g. Wi-Fi off "
                "and on)"
            )
        return None

    async def set_static_ip_remove(self, hash, params):
        await self.ensure_state()
        mac, _ = self.find_client(params.get("device"))
        existing = static_hosts(self.uci).get(mac) if mac else None
        if not existing:
            return f"{params.get('device')} has no fixed address"
        if not existing["own"]:
            return "This fixed address was set in LuCI, remove it there"
        try:
            await self.apply(host_remove_batch(mac))
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    def static_ip_button(self, client):
        name = self.js_name()
        mac = client["mac"]
        host = static_hosts(self.uci).get(mac)
        if host and not host["own"]:
            return {"badge": ui.badge("fixed IP (LuCI)")}
        if host:
            return {
                "badge": ui.badge("fixed IP", "accent"),
                "menu": [
                    ui.item(
                        f"Release IP ({html.escape(host['ip'])})",
                        f'owCmd({name},"static_ip_remove {mac}")',
                    )
                ],
            }
        if not client.get("ip"):
            return {}
        return {
            "menu": [
                ui.item(
                    "Fixed IP (always this address)",
                    f'owCmd({name},"static_ip {mac}")',
                )
            ]
        }
