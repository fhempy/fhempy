"""Dynamic DNS (ddns-scripts): every DDNS entry of the router is shown with
the address it registered, also those made in LuCI or the GL.iNet
interface (GL.iNet's own glddns entry). fhempy adds its own entries
(fh_ddns_<name>), switches any entry on or off and removes only its own.
The VPN server uses the name of an active entry as its address."""

import html
import re

from . import ui, uci
from .packages import install_script
from .router import RouterError
from .rules import js_text

PREFIX = "fh_ddns"
NAME = re.compile(r"^[a-z0-9]{1,12}$")
INSTALL = install_script(
    "ddns-scripts", optional=("ddns-scripts-services", "luci-app-ddns")
)
RESTART = "/etc/init.d/ddns enable; /etc/init.d/ddns restart"
STATUS = r"""echo '##fhempy ddnsrun'
[ -e /usr/lib/ddns/dynamic_dns_updater.sh ] || echo missing
for f in /var/run/ddns/*.ip; do
  [ -e "$f" ] && echo "$(basename "$f" .ip) $(cat "$f")"
done"""
# providers of ddns-scripts-services, the most used first
SERVICES = [
    "duckdns.org",
    "dynv6.com",
    "desec.io",
    "ipv64.net",
    "no-ip.com",
    "dyndns.org",
    "freedns.afraid.org",
    "strato.com",
    "ovh.com",
    "spdyn.de",
]


def entries(state):
    """[{section, label, own, enabled, service, domain, vendor}]"""
    result = []
    for section, opts in state.get("ddns", {}).items():
        if opts.get(".type") != "service":
            continue
        own = section.startswith(PREFIX + "_")
        result.append(
            {
                "section": section,
                "label": section[len(PREFIX) + 1 :] if own else section,
                "own": own,
                "enabled": opts.get("enabled") == "1",
                "service": opts.get("service_name") or opts.get("update_url") or "",
                "domain": opts.get("lookup_host") or opts.get("domain") or "",
                "vendor": "gl" in section.lower() and not own,
            }
        )
    result.sort(key=lambda e: (not e["own"], e["section"]))
    return result


def parse_run(text):
    """("missing" or "ok", {section: registered ip})"""
    lines = [x.strip() for x in (text or "").splitlines() if x.strip()]
    if "missing" in lines:
        return "missing", {}
    ips = {}
    for line in lines:
        words = line.split()
        if len(words) == 2:
            ips[words[0]] = words[1]
    return "ok", ips


def find(state, name):
    name = str(name or "").strip()
    for entry in entries(state):
        if name in (entry["section"], entry["label"]):
            return entry
    return None


class DdnsMixin:
    SETS = {
        "ddns_add": {
            "args": ["name"],
            "argsh": ["name", "service", "domain", "username", "password"],
            "params": {
                "name": {"optional": False},
                "service": {"default": "duckdns.org", "optional": True},
                "domain": {"default": "", "optional": True},
                "username": {"default": "", "optional": True},
                "password": {"default": "", "optional": True},
            },
            "help": "Keep a DynDNS name up to date, e.g. <code>ddns_add home "
            "service=duckdns.org domain=myhome.duckdns.org password=TOKEN</code>.",
        },
        "ddns_on": {"args": ["name"], "help": "Switch a DynDNS entry on."},
        "ddns_off": {"args": ["name"], "help": "Switch a DynDNS entry off."},
        "ddns_remove": {
            "args": ["name"],
            "help": "Remove a DynDNS entry made by fhempy.",
        },
        "ddns_install": {"help": "Install ddns-scripts on the router."},
    }
    HTML = ["ddns_html"]
    AFTER_UPDATE = ["ddns_readings"]

    def ddns_run(self):
        return parse_run(self.sections.get("ddnsrun"))

    async def ddns_readings(self):
        state, ips = self.ddns_run()
        readings = {}
        for entry in entries(self.uci):
            value = "off"
            if entry["enabled"]:
                value = ips.get(entry["section"]) or "waiting"
            readings[f"ddns_{entry['section']}"] = value
        if readings:
            await self.set_readings(**readings)

    async def ddns_apply(self, batch):
        try:
            await self.apply(batch)
            await self.router.check(RESTART, limit=60)
        except (RouterError, uci.UciError) as err:
            return f"Failed: {err}"
        await self.refresh()
        await self.ddns_readings()
        return None

    async def set_ddns_install(self, hash, params):
        try:
            await self.router.check(INSTALL, limit=600)
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    async def set_ddns_add(self, hash, params):
        await self.ensure_state()
        label = str(params.get("name") or "").lower()
        if not NAME.match(label):
            return "name: a-z and 0-9, up to 12 characters"
        domain = str(params.get("domain") or "").strip()
        service = str(params.get("service") or "").strip()
        if not domain or not service:
            return "service= and domain= are needed"
        if self.ddns_run()[0] == "missing":
            return "ddns-scripts are not installed: set ddns_install"
        username = str(params.get("username") or "")
        if not username and service == "duckdns.org":
            # duckdns needs no user, ddns-scripts wants one anyway
            username = "NA"
        section = f"{PREFIX}_{label}"
        batch = uci.Batch()
        if section in self.uci.get("ddns", {}):
            batch.delete("ddns", section)
        # behind another router the WAN address is private: ask the web
        source = (
            {"ip_source": "network", "ip_network": "wan"}
            if self.wan_is_public()
            else {"ip_source": "web", "ip_url": "https://api.ipify.org"}
        )
        batch.section(
            "ddns",
            section,
            "service",
            enabled=True,
            service_name=service,
            lookup_host=domain,
            domain=domain,
            username=username or None,
            password=str(params.get("password") or "") or None,
            interface="wan",
            use_ipv6=False,
            use_https=True,
            **source,
        )
        return await self.ddns_apply(batch)

    async def ddns_switch(self, params, on):
        await self.ensure_state()
        entry = find(self.uci, params.get("name"))
        if not entry:
            return f"Unknown DynDNS entry {params.get('name')}"
        batch = uci.Batch()
        batch.option("ddns", entry["section"], "enabled", on)
        return await self.ddns_apply(batch)

    async def set_ddns_on(self, hash, params):
        return await self.ddns_switch(params, True)

    async def set_ddns_off(self, hash, params):
        return await self.ddns_switch(params, False)

    async def set_ddns_remove(self, hash, params):
        await self.ensure_state()
        entry = find(self.uci, params.get("name"))
        if not entry:
            return f"Unknown DynDNS entry {params.get('name')}"
        if not entry["own"]:
            return "This entry was not made by fhempy: remove it in LuCI"
        batch = uci.Batch()
        batch.delete("ddns", entry["section"])
        return await self.ddns_apply(batch)

    def ddns_html(self):
        name = self.js_name()
        state, ips = self.ddns_run()
        if state == "missing" and not self.uci.get("ddns"):
            return ui.card(
                "globe",
                "Dynamic DNS",
                "A name for your internet address that stays the same.",
                body=ui.button(
                    "Install DDNS", f'owCmd({name},"ddns_install")', "primary"
                ),
            )
        rows = []
        for entry in entries(self.uci):
            key = js_text(entry["section"])
            ip = ips.get(entry["section"])
            status = (
                f"registered {html.escape(ip)}"
                if entry["enabled"] and ip
                else ("waiting for the first update" if entry["enabled"] else "off")
            )
            title = html.escape(entry["domain"] or entry["label"])
            if entry["vendor"]:
                title += " " + ui.badge("GL.iNet")
            elif not entry["own"]:
                title += " " + ui.badge("LuCI")
            items = []
            if entry["own"]:
                items.append(
                    ui.item(
                        "Remove",
                        f'owCmd({name},"ddns_remove {entry["section"]}",true)',
                        danger=True,
                    )
                )
            rows.append(
                ui.row(
                    "on" if entry["enabled"] and ip else "off",
                    title,
                    ui.meta(html.escape(entry["service"]), status),
                    ui.switch(
                        entry["enabled"],
                        f'owSwitch(this,{name},"ddns_on "+{key},"ddns_off "+{key})',
                    )
                    + ui.menu(items),
                )
            )
        form = ui.form(
            name,
            "ddns_add",
            ui.field(
                "Name", ui.text_input("name", placeholder="home", extra=" required")
            )
            + ui.field(
                "Provider",
                ui.select("service", [(s, s) for s in SERVICES], "duckdns.org"),
            )
            + ui.field(
                "Domain",
                ui.text_input(
                    "domain", placeholder="myhome.duckdns.org", extra=" required"
                ),
            )
            + ui.field(
                "User", ui.text_input("username", placeholder="(not for duckdns)")
            )
            + ui.field(
                "Password / token",
                ui.text_input("password", extra=" type=password autocomplete=off"),
            ),
            "Add",
            note="Other providers and options: LuCI → Services → Dynamic DNS.",
        )
        active = [e for e in entries(self.uci) if e["enabled"]]
        return ui.card(
            "globe",
            "Dynamic DNS",
            f"{len(active)} active · the VPN server uses this name"
            if active
            else "A name for your internet address that stays the same.",
            body=("<div class='owList'>" + "".join(rows) + "</div>" if rows else "")
            + ui.add("DynDNS name", form),
        )
