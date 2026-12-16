"""Port forwards: a port of the internet connection leads to a device at
home (firewall redirect = LuCI Network > Firewall > Port Forwards). The
device gets a fixed address first, so the forward keeps working."""

import html
import re

from . import uci, vpn
from .basics import MODE_AP, network_mode
from .hosts import static_hosts
from .router import RouterError

FORWARD_PREFIX = "fh_fwd"
FORWARD_NAME = re.compile(r"^[A-Za-z0-9_]{1,20}$")
PORT = re.compile(r"^(\d{1,5})(?:-(\d{1,5}))?$")
PROTOS = {"tcp": "tcp", "udp": "udp", "both": "tcp udp", "tcp udp": "tcp udp"}


def forward_section(name):
    return f"{FORWARD_PREFIX}_{name}"


def parse_port(value, what):
    """(first, last) or ValueError"""
    match = PORT.match(str(value or "").strip())
    if not match:
        raise ValueError(f"{what}: a port (e.g. 8080) or a range (e.g. 5000-5010)")
    first = int(match.group(1))
    last = int(match.group(2) or first)
    if not 1 <= first <= last <= 65535:
        raise ValueError(f"{what}: 1 to 65535")
    return first, last


def port_text(first, last):
    return str(first) if first == last else f"{first}-{last}"


def forwards(state):
    """[{section, name, proto, port, ip, to_port, own, enabled}] of all
    port forwards (DNAT redirects)"""
    result = []
    for section_name, section in state.get("firewall", {}).items():
        if section.get(".type") != "redirect":
            continue
        if (section.get("target") or "DNAT") != "DNAT":
            continue
        result.append(
            {
                "section": section_name,
                "name": section.get("name") or section_name,
                "proto": " ".join(uci.as_list(section.get("proto"))) or "tcp udp",
                "port": str(section.get("src_dport") or ""),
                "ip": section.get("dest_ip") or "",
                "to_port": str(section.get("dest_port") or ""),
                "own": section_name.startswith(FORWARD_PREFIX + "_"),
                "enabled": section.get("enabled") != "0",
            }
        )
    return result


def overlaps(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def check_free(state, ports, proto, name):
    """ValueError if the port is taken already"""
    protos = set(proto.split())
    for forward in forwards(state):
        if forward["section"] == forward_section(name) or not forward["enabled"]:
            continue
        if not protos & set(forward["proto"].split()):
            continue
        try:
            other = parse_port(forward["port"], "port")
        except ValueError:
            continue
        if overlaps(ports, other):
            raise ValueError(
                f"Port {port_text(*ports)} is forwarded to {forward['ip']} "
                f"already ({forward['name']})"
            )
    if "udp" in protos:
        for iface, section in vpn.wireguard_interfaces(state).items():
            port = section.get("listen_port")
            if port and str(port).isdigit() and overlaps(ports, (int(port),) * 2):
                raise ValueError(f"Port {port} is used by the VPN ({iface})")


def forward_batch(name, label, proto, ports, ip, to_ports, zones):
    batch = uci.Batch()
    batch.section(
        "firewall",
        forward_section(name),
        "redirect",
        name=label,
        target="DNAT",
        src=zones["wan"],
        dest=zones["lan"],
        proto=proto.split(),
        src_dport=port_text(*ports),
        dest_ip=ip,
        dest_port=port_text(*to_ports),
    )
    return batch


class ForwardsMixin:
    SETS = {
        "port_forward": {
            "args": ["device"],
            "argsh": ["device", "port", "to_port", "proto", "name"],
            "help": "Make a device at home reachable from the internet, e.g. "
            "<code>port_forward camera port=8443 to_port=443</code>. "
            "proto=tcp|udp|both (default both), to_port: port on the device "
            "(default the same). The device gets a fixed address.",
        },
        "port_forward_remove": {
            "args": ["name"],
            "help": "Remove a port forward made by fhempy.",
        },
    }
    HTML = ["forwards_html"]
    AFTER_UPDATE = ["forwards_readings"]

    async def forwards_readings(self):
        await self.set_readings(
            port_forwards=sum(1 for f in forwards(self.uci) if f["enabled"])
        )

    async def set_port_forward(self, hash, params):
        await self.ensure_state()
        if network_mode(self.uci) == MODE_AP:
            return (
                "This router is an access point: port forwards belong on the "
                "main router"
            )
        mac, client = self.find_client(params.get("device"))
        if not mac:
            return f"Unknown device {params.get('device')}: MAC, IP or name of the list"
        try:
            ports = parse_port(params.get("port"), "port")
            to_ports = parse_port(params.get("to_port") or port_text(*ports), "to_port")
            if to_ports[1] - to_ports[0] != ports[1] - ports[0]:
                raise ValueError("port and to_port need ranges of the same size")
            proto = PROTOS.get(str(params.get("proto") or "both").lower())
            if not proto:
                raise ValueError("proto: tcp, udp or both")
            device = client.get("name") or mac.replace(":", "")
            name = str(params.get("name") or f"{device}_{ports[0]}")
            name = re.sub(r"[^A-Za-z0-9_]+", "_", name).strip("_")[:20]
            if not FORWARD_NAME.match(name):
                raise ValueError("name: letters, digits and _")
            check_free(self.uci, ports, proto, name)
        except ValueError as err:
            return str(err)
        host = static_hosts(self.uci).get(mac)
        if not host:
            # the forward must keep pointing to the device
            error = await self.set_static_ip(hash, {"device": mac})
            if error and not error.startswith("Saved"):
                return f"Fixed address: {error}"
            host = static_hosts(self.uci).get(mac)
            if not host:
                return "The device has no fixed address"
        label = f"fhempy {name}"
        try:
            await self.apply(
                forward_batch(
                    name, label, proto, ports, host["ip"], to_ports, self.zones()
                )
            )
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        await self.forwards_readings()
        wan = self.wan_ip()
        return f"Reachable from the internet at port {port_text(*ports)}" + (
            f" ({wan})" if wan else ""
        )

    async def set_port_forward_remove(self, hash, params):
        await self.ensure_state()
        name = str(params.get("name") or "")
        found = [
            f
            for f in forwards(self.uci)
            if f["section"] in (name, forward_section(name)) or f["name"] == name
        ]
        found.sort(key=lambda f: not f["own"])
        if not found:
            return f"Unknown port forward {name}"
        if not found[0]["own"]:
            return "This port forward was made in LuCI, remove it there"
        batch = uci.Batch()
        batch.delete("firewall", found[0]["section"])
        try:
            await self.apply(batch)
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        await self.forwards_readings()
        return None

    def forwards_html(self):
        if network_mode(self.uci) == MODE_AP:
            return ""
        name = self.js_name()
        by_ip = {c.get("ip"): c for c in self.clients.values() if c.get("ip")}
        rows = []
        for forward in forwards(self.uci):
            client = by_ip.get(forward["ip"]) or {}
            device = client.get("name") or forward["ip"]
            to_port = forward["to_port"] or forward["port"]
            if forward["own"]:
                short = forward["section"][len(FORWARD_PREFIX) + 1 :]
                action = (
                    f"<button type='button' onclick='owCmd({name},"
                    f'"port_forward_remove {short}",true)\'>Remove</button>'
                )
            else:
                action = "<small>LuCI</small>"
            rows.append(
                "<tr><td><b>{}</b><small>{}</small></td><td>{} {}</td>"
                "<td>{}:{}</td><td>{}</td></tr>".format(
                    html.escape(forward["name"]),
                    "" if forward["enabled"] else "off",
                    html.escape(forward["proto"].replace("tcp udp", "TCP+UDP")),
                    html.escape(forward["port"]),
                    html.escape(device),
                    html.escape(to_port),
                    action,
                )
            )
        options = "".join(
            f"<option value='{html.escape(c['mac'])}'>"
            f"{html.escape(c.get('name') or c['mac'])} ({html.escape(c['ip'])})"
            "</option>"
            for c in sorted(
                self.clients.values(), key=lambda c: (c.get("name") or "~").lower()
            )
            if c.get("ip")
        )
        table = (
            "<table class='owTable'><thead><tr><th>Name</th><th>Internet port"
            "</th><th>Leads to</th><th></th></tr></thead><tbody>"
            + "".join(rows)
            + "</tbody></table>"
            if rows
            else ""
        )
        return (
            "<div class='owCard'><h4>Port forwards</h4><p>Make a device at home "
            "reachable from the internet (e.g. a camera or a game console). "
            "Only forward what really needs it: the VPN is the safer way to "
            "reach your home.</p>"
            f"{table}<form onsubmit='return owForm(this,{name},\"port_forward\")'>"
            f"<label>Device<select name='device'>{options}</select></label>"
            "<label>Internet port<input name='port' required placeholder='8443'>"
            "</label><label>Port on the device (empty: the same)<input "
            "name='to_port' placeholder='443'></label><label>Protocol<select "
            "name='proto'><option value='both'>TCP and UDP</option><option "
            "value='tcp'>TCP</option><option value='udp'>UDP</option></select>"
            "</label><button type='submit'>Add</button></form></div>"
        )
