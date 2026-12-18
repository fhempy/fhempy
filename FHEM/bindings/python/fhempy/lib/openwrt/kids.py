"""Parental control per device: pause the internet of a device at once, or
block it at times (e.g. at night). Both are normal traffic rules of the
router (fh_pause_<mac>, fh_times_<mac>), editable in LuCI. The parental
control of the GL.iNet interface (config parental_control) is read and
shown."""

import html

from . import ui, uci
from .router import RouterError
from .rules import parse_time, parse_weekdays, time_options

PAUSE = "fh_pause"
TIMES = "fh_times"


def mac_key(mac):
    return mac.replace(":", "")


def kid_rules(state):
    """{mac: {"pause": bool, "times": "Mon 22:00-06:00" or None}}"""
    result = {}
    for name, rule in state.get("firewall", {}).items():
        if rule.get(".type") != "rule":
            continue
        for prefix, key in ((PAUSE, "pause"), (TIMES, "times")):
            if not name.startswith(prefix + "_"):
                continue
            for mac in uci.as_list(rule.get("src_mac")):
                entry = result.setdefault(mac.lower(), {"pause": False, "times": None})
                if key == "pause":
                    entry["pause"] = rule.get("enabled") != "0"
                else:
                    days = rule.get("weekdays") or ""
                    span = (
                        f"{(rule.get('start_time') or '00:00')[:5]}-"
                        f"{(rule.get('stop_time') or '23:59')[:5]}"
                    )
                    entry["times"] = f"{days} {span}".strip()
                    entry["times_on"] = rule.get("enabled") != "0"
    return result


def vendor_groups(state):
    """groups of the GL.iNet parental control: [{name, macs, enabled}]"""
    config = state.get("parental_control", {})
    groups = []
    for name, section in config.items():
        macs = uci.as_list(section.get("macs") or section.get("mac"))
        if section.get(".type") in ("group", "rule") or macs:
            groups.append(
                {
                    "name": section.get("name") or name,
                    "macs": [m.lower() for m in macs],
                    "enabled": section.get("enable", section.get("enabled")) != "0",
                }
            )
    return groups


def block_rule(state, section, label, mac, lan, wan, **times):
    batch = uci.Batch()
    if section in state.get("firewall", {}):
        batch.delete("firewall", section)
    batch.section(
        "firewall",
        section,
        "rule",
        name=label,
        src=lan,
        dest=wan,
        src_mac=[mac],
        proto=["all"],
        target="REJECT",
        **times,
    )
    return batch


def kid_state(entry):
    """reading of a device: paused, times ... or free"""
    if entry["pause"]:
        return "paused"
    if entry.get("times"):
        return "times " + entry["times"]
    return "free"


class KidsMixin:
    SETS = {
        "internet_pause": {
            "args": ["device"],
            "help": "Pause the internet of a device (MAC, IP or name) until "
            "internet_resume.",
        },
        "internet_resume": {
            "args": ["device"],
            "help": "The device may use the internet again.",
        },
        "internet_times": {
            "args": ["device"],
            "argsh": ["device", "blocked", "weekdays"],
            "help": "No internet for a device at times, e.g. "
            "<code>internet_times tablet blocked=20:00-07:00 weekdays=Mon,Tue,Wed,"
            "Thu,Sun</code>; blocked=none removes it.",
        },
    }
    HTML = ["kids_html"]
    CLIENT_BUTTONS = ["kids_buttons"]
    AFTER_UPDATE = ["kids_readings"]

    async def kids_readings(self):
        readings = {}
        entries = kid_rules(self.uci)
        # devices whose limits were removed (also in LuCI) are free again
        for mac in getattr(self, "_kid_macs", set()) - set(entries):
            readings[f"internet_{mac_key(mac)}"] = "free"
        self._kid_macs = set(entries)
        for mac, entry in entries.items():
            client = self.clients.get(mac) or {}
            alias = mac_key(mac)
            readings[f"internet_{alias}"] = kid_state(entry)
            if client.get("name"):
                readings[f"internet_{alias}_name"] = client["name"]
        if readings:
            await self.set_readings(**readings)

    async def kids_apply(self, batch, mac=None):
        try:
            await self.apply(batch)
            ip = (self.clients.get(mac) or {}).get("ip") if mac else None
            if ip:
                # running connections are cut too (if conntrack is there)
                await self.router.run(
                    f"command -v conntrack >/dev/null && conntrack -D -s {ip} "
                    ">/dev/null 2>&1; true"
                )
        except (RouterError, uci.UciError) as err:
            return f"Failed: {err}"
        await self.refresh()
        await self.kids_readings()
        return None

    def kid_device(self, params):
        mac, client = self.find_client(params.get("device"))
        if not mac:
            raise ValueError(
                f"Unknown device {params.get('device')}: MAC, IP or name of the list"
            )
        return mac, client.get("name") or mac

    async def set_internet_pause(self, hash, params):
        await self.ensure_state()
        try:
            mac, label = self.kid_device(params)
        except ValueError as err:
            return str(err)
        zones = self.zones()
        batch = block_rule(
            self.uci,
            f"{PAUSE}_{mac_key(mac)}",
            f"fhempy internet pause {label}",
            mac,
            zones["lan"],
            zones["wan"],
        )
        return await self.kids_apply(batch, mac)

    async def set_internet_resume(self, hash, params):
        await self.ensure_state()
        try:
            mac, _ = self.kid_device(params)
        except ValueError as err:
            return str(err)
        section = f"{PAUSE}_{mac_key(mac)}"
        if section not in self.uci.get("firewall", {}):
            return None
        batch = uci.Batch()
        batch.delete("firewall", section)
        return await self.kids_apply(batch)

    async def set_internet_times(self, hash, params):
        await self.ensure_state()
        try:
            mac, label = self.kid_device(params)
            start, stop = parse_time(params.get("blocked"))
            days = parse_weekdays(params.get("weekdays"))
        except ValueError as err:
            return str(err).replace("time:", "blocked:")
        section = f"{TIMES}_{mac_key(mac)}"
        if start is None:
            if section not in self.uci.get("firewall", {}):
                return None
            batch = uci.Batch()
            batch.delete("firewall", section)
            return await self.kids_apply(batch)
        zones = self.zones()
        batch = block_rule(
            self.uci,
            section,
            f"fhempy internet times {label}",
            mac,
            zones["lan"],
            zones["wan"],
            **time_options(start, stop, days),
        )
        return await self.kids_apply(batch)

    def kids_buttons(self, client):
        name = self.js_name()
        mac = client["mac"]
        entry = kid_rules(self.uci).get(mac) or {}
        badges = []
        if entry.get("pause"):
            badges.append(ui.badge("internet paused", "bad"))
        if entry.get("times"):
            badges.append(ui.badge("times " + html.escape(entry["times"]), "accent"))
        if any(mac in g["macs"] and g["enabled"] for g in vendor_groups(self.uci)):
            badges.append(ui.badge("parental control (router)"))
        if entry.get("pause"):
            return {
                "badge": "".join(badges),
                "action": ui.button(
                    "Resume internet", f'owCmd({name},"internet_resume {mac}")'
                ),
            }
        return {
            "badge": "".join(badges),
            "menu": [
                ui.item("Pause internet", f'owCmd({name},"internet_pause {mac}")')
            ],
        }

    def kids_html(self):
        name = self.js_name()
        entries = kid_rules(self.uci)
        rows = []
        for mac, entry in entries.items():
            client = self.clients.get(mac) or {}
            label = html.escape(client.get("name") or mac)
            parts = []
            if entry["pause"]:
                parts.append("internet paused")
            if entry.get("times"):
                parts.append(
                    "no internet "
                    + html.escape(entry["times"])
                    + ("" if entry.get("times_on", True) else " (off in LuCI)")
                )
            items = []
            if entry["pause"]:
                items.append(
                    ui.item("Resume internet", f'owCmd({name},"internet_resume {mac}")')
                )
            if entry.get("times"):
                items.append(
                    ui.item(
                        "Remove times",
                        f'owCmd({name},"internet_times {mac} blocked=none")',
                        danger=True,
                    )
                )
            rows.append(
                ui.row(
                    "off" if entry["pause"] else "on",
                    label,
                    ui.meta(*parts),
                    ui.menu(items),
                )
            )
        for group in vendor_groups(self.uci):
            names = [
                (self.clients.get(m) or {}).get("name") or m for m in group["macs"]
            ]
            rows.append(
                ui.row(
                    "on" if group["enabled"] else "off",
                    html.escape(group["name"]) + " " + ui.badge("router"),
                    "parental control of the router's web interface · "
                    + html.escape(", ".join(names) or "no devices"),
                )
            )
        devices = [
            (c["mac"], f"{c.get('name') or c['mac']} ({c.get('ip') or '-'})")
            for c in sorted(
                self.clients.values(), key=lambda c: (c.get("name") or "~").lower()
            )
        ]
        form = ui.form(
            name,
            "internet_times",
            ui.field("Device", ui.select("device", devices))
            + ui.field(
                "No internet",
                ui.text_input("blocked", placeholder="20:00-07:00", extra=" required"),
            )
            + ui.field(
                "Weekdays", ui.text_input("weekdays", placeholder="empty: every day")
            ),
            "Save",
            note="Pause a device at once in its ⋯ menu in the device list.",
        )
        return ui.card(
            "guest",
            "Parental control",
            f"{len(rows)} devices with limits"
            if rows
            else "Pause the internet of a device or block it at times (e.g. at night).",
            body=("<div class='owList'>" + "".join(rows) + "</div>" if rows else "")
            + ui.add("Internet times", form),
            wide=True,
        )
