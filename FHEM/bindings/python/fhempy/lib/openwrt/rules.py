"""Traffic rules of the firewall (LuCI Network > Firewall > Traffic Rules):
all rules of the router are read and shown (also those of LuCI, the
OpenWrt defaults and the GL.iNet interface), every rule can be switched on
and off, fhempy's own rules (fh_rule_<name>) can be added with a time
plan and removed. The order of the rules matters (the first rule that fits
a connection wins), so every rule can be moved, the same way as by drag and
drop in LuCI."""

import html
import json
import re

from . import clients as cl
from . import ui, uci
from .router import RouterError

RULE_PREFIX = "fh_rule"
RULE_NAME = re.compile(r"^[A-Za-z0-9_]{1,20}$")
TARGETS = ("ACCEPT", "REJECT", "DROP")
TCP_UDP = "tcp udp"
PROTOS = {
    "tcp": ["tcp"],
    "udp": ["udp"],
    "both": ["tcp", "udp"],
    TCP_UDP: ["tcp", "udp"],
    "icmp": ["icmp"],
    "any": ["all"],
    "all": ["all"],
}
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
TIME = re.compile(r"^(\d{1,2}):(\d{2})-(\d{1,2}):(\d{2})$")
PORTS = re.compile(r"^\d{1,5}(-\d{1,5})?([ ,]\d{1,5}(-\d{1,5})?)*$")


def rule_section(name):
    return f"{RULE_PREFIX}_{name}"


def zone_names(state):
    return [
        s.get("name")
        for s in state.get("firewall", {}).values()
        if s.get(".type") == "zone" and s.get("name")
    ]


def describe_time(rule):
    """e.g. Mon-Fri 08:00-22:00"""
    parts = []
    days = rule.get("weekdays")
    if days:
        parts.append(" ".join(uci.as_list(days)) if isinstance(days, list) else days)
    start, stop = rule.get("start_time"), rule.get("stop_time")
    if start or stop:
        parts.append(f"{(start or '00:00')[:5]}-{(stop or '23:59')[:5]}")
    return " ".join(parts)


def rules(state):
    """[{section, name, own, enabled, src, dest, proto, ports, from, to,
    target, time}] of all traffic rules, in the order of the router"""
    result = []
    for section_name, rule in state.get("firewall", {}).items():
        if rule.get(".type") != "rule":
            continue
        protos = uci.as_list(rule.get("proto"))
        sources = uci.as_list(rule.get("src_ip")) + uci.as_list(rule.get("src_mac"))
        result.append(
            {
                "section": section_name,
                "name": rule.get("name") or section_name,
                "own": section_name.startswith(RULE_PREFIX + "_"),
                "enabled": rule.get("enabled") != "0",
                "src": rule.get("src") or "",
                "dest": rule.get("dest") or "",
                "proto": " ".join(protos) or TCP_UDP,
                "ports": str(rule.get("dest_port") or ""),
                "from": ", ".join(sources),
                "src_ips": uci.as_list(rule.get("src_ip")),
                "src_macs": uci.as_list(rule.get("src_mac")),
                "to": uci.as_list(rule.get("dest_ip")),
                "target": rule.get("target") or "DROP",
                "time": describe_time(rule),
            }
        )
    return result


def find_rule(state, name):
    """the rule by fhempy name, section or rule name, own ones first"""
    found = [
        r
        for r in rules(state)
        if name in (r["section"], r["name"]) or r["section"] == rule_section(name)
    ]
    found.sort(key=lambda r: not r["own"])
    return found[0] if found else None


def target_position(order, section, where):
    """new place (0 based) of section in the list of rules order: where is
    up, down, top, bottom or the position 1..n, ValueError"""
    index = order.index(section)
    text = str(where or "").strip().lower()
    moves = {"up": index - 1, "down": index + 1, "top": 0, "bottom": len(order) - 1}
    if text in moves:
        position = moves[text]
    elif text.isdigit() and 1 <= int(text) <= len(order):
        position = int(text) - 1
    else:
        raise ValueError(f"position: up, down, top, bottom or 1-{len(order)}")
    return min(max(position, 0), len(order) - 1)


def reorder_index(state, section, position):
    """index for uci reorder (counted among all sections of the firewall,
    zones and forwardings too) which puts section at place position of the
    traffic rules, None if it is already there"""
    order = [r["section"] for r in rules(state)]
    if order.index(section) == position:
        return None
    others = [r for r in order if r != section]
    sections = [s for s in state.get("firewall", {}) if s != section]
    if position < len(others):
        # right before the rule which then follows it
        return sections.index(others[position])
    return sections.index(others[-1]) + 1


def parse_time(value):
    """(start, stop) as hh:mm:ss or (None, None), ValueError"""
    text = str(value or "").strip()
    if text.lower() in ("", "none", "always"):
        return None, None
    match = TIME.match(text)
    if not match:
        raise ValueError("time: e.g. 22:00-06:00 (or always)")
    h1, m1, h2, m2 = (int(g) for g in match.groups())
    if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59:
        raise ValueError("time: hours 0-23, minutes 0-59")
    return f"{h1:02d}:{m1:02d}:00", f"{h2:02d}:{m2:02d}:00"


def parse_weekdays(value):
    text = str(value or "").strip()
    if not text or text.lower() in ("all", "every", "none"):
        return []
    days = []
    for part in re.split(r"[\s,;]+", text):
        day = part[:3].capitalize()
        if day not in WEEKDAYS:
            raise ValueError("weekdays: e.g. Mon,Tue,Sat")
        if day not in days:
            days.append(day)
    return days


def time_options(start, stop, days):
    """fw4 time options; a time across midnight (22:00-06:00) works the same
    way as in LuCI (start > stop)"""
    return {
        "start_time": start,
        "stop_time": stop,
        "weekdays": " ".join(days) if days else None,
    }


def check_zones(names, zones):
    for zone in names:
        if zone and zone != "*" and zone not in zones:
            raise ValueError(f"Unknown zone {zone}, known: {', '.join(zones)}")


def parse_proto_port(params):
    """(["tcp", ...], "443") of proto= and port="""
    proto = PROTOS.get(str(params.get("proto") or "any").lower())
    if not proto:
        raise ValueError("proto: tcp, udp, both, icmp or any")
    port = str(params.get("port") or "").strip()
    if port and (not PORTS.match(port) or proto in (["all"], ["icmp"])):
        raise ValueError("port: e.g. 443 or 5000-5010 with proto tcp/udp/both")
    return proto, port


def parse_target(params):
    target = str(params.get("target") or "REJECT").upper()
    if target not in TARGETS:
        raise ValueError("target: ACCEPT, REJECT or DROP")
    return target


class RulesMixin:
    SETS = {
        "rule_add": {
            "args": ["name"],
            "argsh": [
                "name",
                "src",
                "dest",
                "proto",
                "port",
                "device",
                "src_ip",
                "dest_ip",
                "target",
                "time",
                "weekdays",
            ],
            "help": "New traffic rule, e.g. <code>rule_add nogames device=tv "
            "dest=wan proto=both port=3074 target=REJECT time=22:00-06:00 "
            "weekdays=Mon,Tue</code>. src/dest: firewall zones (dest empty: the "
            "router itself), device: MAC, IP or name of the device list, "
            "target ACCEPT, REJECT or DROP.",
        },
        "rule_on": {"args": ["name"], "help": "Switch a traffic rule on."},
        "rule_off": {"args": ["name"], "help": "Switch a traffic rule off."},
        "rule_move": {
            "args": ["name", "position"],
            "params": {"position": {"default": "up"}},
            "help": "Change the order of the traffic rules (the first rule that "
            "fits a connection wins): <code>rule_move nogames up</code>, "
            "position up, down, top, bottom or the place 1, 2, ...",
        },
        "rule_remove": {
            "args": ["name"],
            "help": "Remove a traffic rule made by fhempy.",
        },
    }
    HTML = ["rules_html"]
    AFTER_UPDATE = ["rules_readings"]

    async def rules_readings(self):
        await self.set_readings(
            traffic_rules=sum(1 for r in rules(self.uci) if r["enabled"])
        )

    def rule_mac(self, device):
        """MAC of device= (MAC, IP or name), None without"""
        if not device:
            return None
        mac, _ = self.find_client(device)
        if not mac:
            raise ValueError(f"Unknown device {device}: MAC, IP or name")
        return mac

    async def set_rule_add(self, hash, params):
        await self.ensure_state()
        name = re.sub(r"[^A-Za-z0-9_]+", "_", str(params.get("name") or "")).strip("_")
        zones = zone_names(self.uci)
        try:
            if not RULE_NAME.match(name):
                raise ValueError("name: letters, digits and _, at most 20")
            src = str(params.get("src") or self.zones()["lan"])
            dest = str(params.get("dest") or "")
            check_zones((src, dest), zones)
            proto, port = parse_proto_port(params)
            target = parse_target(params)
            mac = self.rule_mac(params.get("device"))
            start, stop = parse_time(params.get("time"))
            days = parse_weekdays(params.get("weekdays"))
        except ValueError as err:
            return str(err)
        options = {
            "name": f"fhempy {name}",
            "src": src,
            "dest": dest or None,
            "proto": proto,
            "dest_port": port.replace(",", " ") or None,
            "src_mac": [mac] if mac else None,
            "src_ip": params.get("src_ip") or None,
            "dest_ip": params.get("dest_ip") or None,
            "target": target,
            "family": "ipv4" if params.get("src_ip") or params.get("dest_ip") else None,
            **time_options(start, stop, days),
        }
        section = rule_section(name)
        firewall = self.uci.get("firewall", {})
        batch = uci.Batch()
        if section in firewall:
            # changed again: the rule keeps its place in the order
            batch.delete("firewall", section)
        batch.section("firewall", section, "rule", **options)
        if section in firewall:
            batch.reorder("firewall", section, list(firewall).index(section))
        return await self.apply_rules(batch)

    async def apply_rules(self, batch):
        try:
            await self.apply(batch)
        except (RouterError, uci.UciError) as err:
            return f"Failed: {err}"
        await self.refresh()
        await self.rules_readings()
        return None

    async def switch_rule(self, params, on):
        await self.ensure_state()
        rule = find_rule(self.uci, str(params.get("name") or ""))
        if not rule:
            return f"Unknown traffic rule {params.get('name')}"
        batch = uci.Batch()
        if on:
            if not rule["enabled"]:
                batch.delete("firewall", rule["section"], "enabled")
        else:
            batch.option("firewall", rule["section"], "enabled", False)
        return await self.apply_rules(batch)

    async def set_rule_on(self, hash, params):
        return await self.switch_rule(params, True)

    async def set_rule_off(self, hash, params):
        return await self.switch_rule(params, False)

    async def set_rule_move(self, hash, params):
        await self.ensure_state()
        rule = find_rule(self.uci, str(params.get("name") or ""))
        if not rule:
            return f"Unknown traffic rule {params.get('name')}"
        order = [r["section"] for r in rules(self.uci)]
        try:
            position = target_position(order, rule["section"], params.get("position"))
        except ValueError as err:
            return str(err)
        index = reorder_index(self.uci, rule["section"], position)
        if index is None:
            return None
        batch = uci.Batch()
        batch.reorder("firewall", rule["section"], index)
        return await self.apply_rules(batch)

    async def set_rule_remove(self, hash, params):
        await self.ensure_state()
        rule = find_rule(self.uci, str(params.get("name") or ""))
        if not rule:
            return f"Unknown traffic rule {params.get('name')}"
        if not rule["own"]:
            return (
                "This rule was not made by fhempy: switch it off or change it in LuCI"
            )
        batch = uci.Batch()
        batch.delete("firewall", rule["section"])
        return await self.apply_rules(batch)

    def rule_source(self, rule):
        """the devices of a rule: name of a known MAC, IPs as they are"""
        parts = []
        for mac in rule["src_macs"]:
            client = self.clients.get(cl.normal_mac(mac) or mac) or {}
            label = client.get("name") or mac
            parts.append(
                f"<span title='{html.escape(mac)}'>{html.escape(label)}</span>"
            )
        parts += [html.escape(ip) for ip in rule["src_ips"]]
        return "<br>".join(parts)

    def rule_moves(self, key, name, place, count):
        return [
            ui.item(label, f'owCmd({name},"rule_move "+{key}+" {where}")')
            for label, where, possible in (
                ("Move to top", "top", place > 1),
                ("Move up", "up", place > 1),
                ("Move down", "down", place < count),
                ("Move to bottom", "bottom", place < count),
            )
            if possible
        ]

    def rule_row(self, rule, name, place, count):
        """one line of the rules table, the same column for the same value"""
        key = js_text(rule["section"])
        what = rule["proto"].replace(TCP_UDP, "TCP+UDP").upper()
        what = "" if what == "ALL" else what
        kind = {"ACCEPT": "ok", "REJECT": "bad", "DROP": "bad"}.get(rule["target"], "")
        items = self.rule_moves(key, name, place, count)
        if rule["own"]:
            short = rule["section"][len(RULE_PREFIX) + 1 :]
            items.append(
                ui.item(
                    "Remove",
                    f'owCmd({name},"rule_remove {short}",true)',
                    danger=True,
                )
            )
        title = html.escape(rule["name"]) + (
            "" if rule["own"] else " " + ui.badge("router")
        )
        grip = (
            "<span class='owGrip' title='Drag to change the order' "
            f"onpointerdown='owRuleDrag(event,{name})'></span>"
            if count > 1
            else "<span></span>"
        )
        any_ = "<span class='owAny'>any</span>"

        def cell(label, value, cls=""):
            return (
                f"<span class='owCell{' ' + cls if cls else ''}' "
                f"data-label='{label}'>{value or any_}</span>"
            )

        zones = html.escape(f"{rule['src'] or 'router'} → {rule['dest'] or 'router'}")
        return (
            f"<div class='owRule{'' if rule['enabled'] else ' owRuleOff'}' "
            f"data-rule='{html.escape(rule['section'])}'>"
            + grip
            + f"<span class='owPlace'>{place}</span>"
            + f"<span class='owCell owRuleName'>{title}</span>"
            + cell("Zones", zones)
            + cell("Source", self.rule_source(rule))
            + cell("Destination", "<br>".join(html.escape(i) for i in rule["to"]))
            + cell("Protocol", html.escape(what))
            + cell("Port", html.escape(rule["ports"]))
            + cell("Time", html.escape(rule["time"]) or "always")
            + cell("Action", ui.badge(html.escape(rule["target"].lower()), kind))
            + "<span class='owRuleSide'>"
            + ui.switch(
                rule["enabled"],
                f'owSwitch(this,{name},"rule_on "+{key},"rule_off "+{key})',
                "Rule on/off",
            )
            + ui.menu(items)
            + "</span></div>"
        )

    def rules_table(self, all_rules, name):
        head = "".join(
            f"<span>{label}</span>"
            for label in (
                "",
                "#",
                "Rule",
                "Zones",
                "Source",
                "Destination",
                "Protocol",
                "Port",
                "Time",
                "Action",
                "",
            )
        )
        rows = "".join(
            self.rule_row(r, name, place, len(all_rules))
            for place, r in enumerate(all_rules, 1)
        )
        return (
            "<div class='owRules'><div class='owRuleHead'>" + head + "</div>"
            f"{rows}</div>"
        )

    def rules_html(self):
        name = self.js_name()
        all_rules = rules(self.uci)
        own = [r for r in all_rules if r["own"]]
        zones = zone_names(self.uci)
        zone_options = [(z, z) for z in zones]
        devices = [("", "all devices")] + [
            (c["mac"], f"{c.get('name') or c['mac']} ({c.get('ip') or '-'})")
            for c in sorted(
                self.clients.values(), key=lambda c: (c.get("name") or "~").lower()
            )
        ]
        form = ui.form(
            name,
            "rule_add",
            ui.field(
                "Name",
                ui.text_input(
                    "name",
                    placeholder="nogames",
                    extra=" required pattern='[A-Za-z0-9_]{1,20}'",
                ),
            )
            + ui.field("Device", ui.select("device", devices))
            + ui.field("From zone", ui.select("src", zone_options, self.zones()["lan"]))
            + ui.field(
                "To zone",
                ui.select("dest", zone_options + [("", "the router itself")], "wan"),
            )
            + ui.field(
                "Protocol",
                ui.select(
                    "proto",
                    [
                        ("any", "any"),
                        ("both", "TCP and UDP"),
                        ("tcp", "TCP"),
                        ("udp", "UDP"),
                        ("icmp", "ICMP"),
                    ],
                ),
            )
            + ui.field("Port", ui.text_input("port", placeholder="e.g. 443"))
            + ui.field(
                "Action",
                ui.select(
                    "target",
                    [
                        ("REJECT", "block"),
                        ("DROP", "drop silently"),
                        ("ACCEPT", "allow"),
                    ],
                ),
            )
            + ui.field(
                "Time",
                ui.text_input("time", placeholder="22:00-06:00, empty: always"),
            )
            + ui.field(
                "Weekdays",
                ui.text_input("weekdays", placeholder="Mon,Tue, empty: every day"),
            ),
            "Add",
            note="The rule is a normal traffic rule of the router: you find it in "
            "LuCI under Network > Firewall > Traffic Rules.",
        )
        active = sum(1 for r in all_rules if r["enabled"])
        return ui.card(
            "shield",
            "Traffic rules",
            f"{active} of {len(all_rules)} on · {len(own)} by fhempy",
            body=self.rules_table(all_rules, name)
            + "<p class='owHint'>The first rule that fits a connection "
            "wins: drag a rule by its handle or use its menu to change the "
            "order.</p>" + ui.add("Add rule", form),
            wide=True,
        )


def js_text(value):
    return html.escape(json.dumps(str(value)))
