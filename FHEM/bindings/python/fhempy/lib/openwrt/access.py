"""Access to the router from the WAN side: LuCI and SSH for the home network
in front of the router (it is behind another router) or for single
addresses. One firewall rule (LuCI Network > Firewall > Traffic Rules),
editable there."""

import html
import ipaddress
import re

from . import ui, uci
from .router import RouterError

ACCESS_RULE = "fh_wan_access"
HOME = "home"
BOTH = "luci,ssh"
TYPE = ".type"
SERVICES = {
    BOTH: "LuCI and SSH",
    "luci": "LuCI only",
    "ssh": "SSH only",
}


def services_of(luci, ssh):
    """ "luci", "ssh" or both of the open ports"""
    if luci and not ssh:
        return "luci"
    if ssh and not luci:
        return "ssh"
    return BOTH


def port_of(listen):
    """port of an uhttpd listen address like 0.0.0.0:80 or [::]:443"""
    match = re.search(r":(\d{1,5})$", str(listen))
    return int(match.group(1)) if match else None


def luci_ports(state):
    """web interface ports (uhttpd), 80/443 if the router has no uhttpd
    settings (e.g. nginx on GL.iNet)"""
    ports = []
    for section in state.get("uhttpd", {}).values():
        if section.get(TYPE) != "uhttpd":
            continue
        for option in ("listen_http", "listen_https"):
            for listen in uci.as_list(section.get(option)):
                port = port_of(listen)
                if port and port not in ports:
                    ports.append(port)
    return ports or [80, 443]


def ssh_ports(state):
    ports = []
    for section in state.get("dropbear", {}).values():
        if section.get(TYPE) != "dropbear" or section.get("enable") == "0":
            continue
        port = int(section.get("Port") or 22)
        if port not in ports:
            ports.append(port)
    return ports or [22]


def access_info(state):
    """the rule as the router has it, None if there is none"""
    rule = state.get("firewall", {}).get(ACCESS_RULE)
    if not rule:
        return None
    ports = {int(p) for p in re.findall(r"\d+", str(rule.get("dest_port") or ""))}
    luci = bool(ports & set(luci_ports(state)))
    ssh = bool(ports & set(ssh_ports(state)))
    return {
        "sources": uci.as_list(rule.get("src_ip")),
        "services": services_of(luci, ssh),
        "ports": str(rule.get("dest_port") or ""),
        "enabled": rule.get("enabled") != "0",
    }


def parse_source(part, home):
    """one source: "home" or an address / network"""
    if part.lower() == HOME:
        if not home:
            raise ValueError(
                "home: the router is not behind another router, name the "
                "addresses instead"
            )
        return home
    try:
        net = ipaddress.IPv4Network(part, strict=False)
    except ValueError:
        raise ValueError(f"{part}: not an IPv4 address or network") from None
    if net.prefixlen < 8:
        raise ValueError(f"{part}: too big, at most /8")
    return str(net.network_address) if net.prefixlen == 32 else str(net)


def parse_sources(text, home):
    """[network or address]; home: the network in front of the router
    (None if the router has a public internet address)"""
    result = []
    for part in re.split(r"[\s,;]+", str(text or "")):
        value = parse_source(part, home) if part else None
        if value and value not in result:
            result.append(value)
    if not result:
        raise ValueError("sources: home and/or addresses, e.g. home,IP address")
    return result


def access_batch(state, sources, services, wan_zone):
    ports = []
    if "luci" in services:
        ports += luci_ports(state)
    if "ssh" in services:
        ports += ssh_ports(state)
    batch = uci.Batch()
    if ACCESS_RULE in state.get("firewall", {}):
        batch.delete("firewall", ACCESS_RULE)
    batch.section(
        "firewall",
        ACCESS_RULE,
        "rule",
        name="fhempy " + SERVICES[services] + " from WAN",
        src=wan_zone,
        proto="tcp",
        dest_port=" ".join(str(p) for p in ports),
        src_ip=sources,
        family="ipv4",
        target="ACCEPT",
    )
    if "ssh" in services:
        # dropbear limited to an interface (e.g. lan) doesn't answer on WAN
        for name, section in state.get("dropbear", {}).items():
            if section.get(TYPE) == "dropbear" and section.get("Interface"):
                batch.delete("dropbear", name, "Interface")
    return batch


class AccessMixin:
    SETS = {
        "wan_access": {
            "args": ["sources"],
            "argsh": ["sources", "services"],
            "help": "Open LuCI and SSH on the WAN side for sources: home (the "
            "network in front of the router when it is behind another router) "
            "and/or addresses or networks, e.g. home,203.0.113.7. "
            "services=luci,ssh (default), luci or ssh.",
        },
        "wan_access_off": {"help": "Close LuCI and SSH on the WAN side again."},
    }
    HTML = ["access_html"]

    def home_network(self):
        """the network in front of the router, if its internet address is a
        private one (behind another router), else None"""
        wan = self.wan_device()
        for dev, iface in self.addresses:
            # private (RFC 1918) address, not carrier grade NAT
            home = iface.ip.is_private and not iface.ip.is_loopback
            if dev == wan and home and iface.network.prefixlen < 32:
                return str(iface.network)
        return None

    async def set_wan_access(self, hash, params):
        await self.ensure_state()
        services = str(params.get("services") or BOTH).replace(" ", "").lower()
        if services == "ssh,luci":
            services = BOTH
        if services not in SERVICES:
            return "services: luci,ssh, luci or ssh"
        try:
            sources = parse_sources(params.get("sources"), self.home_network())
        except ValueError as err:
            return str(err)
        try:
            await self.apply(
                access_batch(self.uci, sources, services, self.zones()["wan"])
            )
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    async def set_wan_access_off(self, hash, params):
        await self.ensure_state()
        if ACCESS_RULE not in self.uci.get("firewall", {}):
            return None
        batch = uci.Batch()
        batch.delete("firewall", ACCESS_RULE)
        try:
            await self.apply(batch)
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    def access_html(self):
        name = self.js_name()
        info = access_info(self.uci)
        home = self.home_network()
        current = info["sources"] if info else []
        value = ", ".join(HOME if home and s == home else s for s in current) or (
            HOME if home else ""
        )
        form = ui.form(
            name,
            "wan_access",
            ui.field(
                "Who may",
                ui.text_input(
                    "sources",
                    value,
                    "home, 203.0.113.7",
                    " required",
                ),
                hint=(
                    f"home = the network in front of the router ({home}), "
                    "plus addresses or networks"
                    if home
                    else "addresses or networks, e.g. 203.0.113.7 or 198.51.100.0/24"
                ),
                wide=True,
            )
            + ui.field(
                "What",
                ui.select(
                    "services",
                    list(SERVICES.items()),
                    info["services"] if info else BOTH,
                ),
            ),
            "Save" if info else "Open",
            note="Only these addresses get through, the rest of the internet "
            "doesn't. The router's login stays as it is.",
        )
        if not info:
            return ui.card(
                "lock",
                "Access from the WAN side",
                "Reach LuCI and SSH also from the network in front of the router "
                "(when it is behind another router) or from single addresses.",
                body=ui.add("Open LuCI / SSH", form),
                wide=True,
            )
        shown = [
            f"home network ({html.escape(s)})" if s == home else html.escape(s)
            for s in info["sources"]
        ]
        return ui.card(
            "lock",
            "Access from the WAN side",
            ui.meta(
                html.escape(SERVICES.get(info["services"], info["services"])),
                "for " + ", ".join(shown),
                "ports " + html.escape(info["ports"]),
                "" if info["enabled"] else "switched off in LuCI",
            ),
            side=ui.menu(
                [
                    ui.item(
                        "Close",
                        f'owCmd({name},"wan_access_off",true)',
                        danger=True,
                    )
                ]
            ),
            body=ui.add("Change", form),
            wide=True,
        )
