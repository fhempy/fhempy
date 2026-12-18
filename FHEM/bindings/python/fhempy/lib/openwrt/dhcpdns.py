"""DHCP and DNS for the home network: the router gives the devices their
addresses (DHCP) and answers their name lookups (DNS), both by dnsmasq
(LuCI Network > DHCP and DNS / Interfaces > LAN > DHCP Server)."""

import html
import re

from . import ui, uci
from .basics import MODE_AP, dhcp_batch, network_mode
from .router import RouterError

DNSMASQ_START = "/etc/init.d/dnsmasq enable; /etc/init.d/dnsmasq restart"


def dnsmasq_section(state):
    """(name, section) of the first dnsmasq instance"""
    for name, section in state.get("dhcp", {}).items():
        if section.get(".type") == "dnsmasq":
            return name, section
    return None, {}


def dhcp_info(state):
    lan = state.get("dhcp", {}).get("lan")
    _, dnsmasq = dnsmasq_section(state)
    start = int((lan or {}).get("start") or 100)
    limit = int((lan or {}).get("limit") or 150)
    return {
        "dhcp": bool(lan) and lan.get("ignore") != "1",
        "start": start,
        "limit": limit,
        "leasetime": (lan or {}).get("leasetime") or "12h",
        "dns": dnsmasq.get("port", "53") != "0",
        "servers": uci.as_list(dnsmasq.get("server")),
    }


def dns_on_batch(batch, state):
    name, dnsmasq = dnsmasq_section(state)
    if name is None:
        batch.section("dhcp", "fh_dnsmasq", "dnsmasq", domainneeded=True)
        return
    if dnsmasq.get("port") == "0":
        batch.delete("dhcp", name, "port")


def dhcp_text(info, prefix):
    if not info["dhcp"]:
        return "off: the devices need another DHCP server"
    last = info["start"] + info["limit"] - 1
    return (
        "addresses "
        + html.escape(f"{prefix}{info['start']} to {prefix}{last}")
        + f" · lease {html.escape(info['leasetime'])}"
    )


def dns_text(info, lan):
    if not info["dns"]:
        return "off (port 0 in LuCI)"
    if info["servers"]:
        upstream = "upstream " + html.escape(", ".join(info["servers"]))
    else:
        upstream = "upstream from the internet provider"
    return ui.meta("the devices ask the router " + html.escape(lan), upstream)


class DhcpDnsMixin:
    SETS = {
        "lan_dhcp_dns": {
            "args": ["state"],
            "argsh": ["state", "start", "limit", "leasetime"],
            "params": {"state": {"options": "on,off"}},
            "help": "on: the router gives the devices of the home network their "
            "addresses (DHCP) and answers their name lookups (DNS). Optional "
            "start (100 = .100), limit (number of addresses), leasetime (12h). "
            "off: no DHCP (another device gives out the addresses), DNS stays "
            "for the router itself.",
        },
    }
    HTML = ["dhcp_dns_html"]

    def dnsmasq_running(self):
        return self.sections.get("dnsmasq", "").strip() == "running"

    async def set_lan_dhcp_dns(self, hash, params):
        await self.ensure_state()
        state = str(params.get("state") or "on").lower()
        if state not in ("on", "off"):
            return "state: on or off"
        if state == "on" and network_mode(self.uci) == MODE_AP:
            return (
                "This router is an access point behind a main router: the main "
                "router gives out the addresses, a second DHCP server would "
                "disturb the network. Switch the network to router mode first."
            )
        batch = uci.Batch()
        try:
            dhcp_batch(
                batch,
                self.uci,
                {
                    "dhcp": state,
                    "dhcp_start": params.get("start"),
                    "dhcp_limit": params.get("limit"),
                    "dhcp_leasetime": params.get("leasetime"),
                },
            )
        except ValueError as err:
            return str(err)
        if state == "on":
            dns_on_batch(batch, self.uci)
        try:
            await self.apply(batch)
            if state == "on" and not self.dnsmasq_running():
                await self.router.check(DNSMASQ_START)
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    def dhcp_dns_html(self):
        if network_mode(self.uci) == MODE_AP:
            return ""
        name = self.js_name()
        info = dhcp_info(self.uci)
        running = self.dnsmasq_running()
        on = info["dhcp"] and info["dns"]
        lan = self.lan_ip() or ""
        prefix = re.sub(r"\.\d+$", ".", lan) if lan else "."
        rows = [
            ui.row(
                "on" if info["dhcp"] and running else "off",
                "DHCP",
                dhcp_text(info, prefix),
            ),
            ui.row(
                "on" if info["dns"] and running else "off",
                "DNS",
                dns_text(info, lan),
            ),
        ]
        if (info["dhcp"] or info["dns"]) and not running:
            rows.append(
                "<p class='owHint'>dnsmasq is not running on the router: "
                "switch on to start it.</p>"
            )
        form = ui.form(
            name,
            "lan_dhcp_dns on",
            ui.field(
                "First address",
                ui.text_input(
                    "start", str(info["start"]), extra=" type='number' min=1 max=250"
                ),
                hint=f"{prefix}…",
            )
            + ui.field(
                "Number of addresses",
                ui.text_input(
                    "limit", str(info["limit"]), extra=" type='number' min=1 max=250"
                ),
            )
            + ui.field("Lease time", ui.text_input("leasetime", info["leasetime"])),
            "Save",
        )
        return ui.card(
            "globe",
            "DHCP and DNS",
            "The router gives the devices at home their addresses and "
            "answers their name lookups."
            if on and running
            else "Switch on so the router gives the devices at home their "
            "addresses and answers their name lookups.",
            side=ui.switch(
                on and running,
                f'owSwitch(this,{name},"lan_dhcp_dns on","lan_dhcp_dns off",true)',
                "DHCP and DNS on/off",
            ),
            body="<div class='owList'>"
            + "".join(rows)
            + "</div>"
            + ui.add("Address range", form),
        )
