"""Guest Wi-Fi: an own network on every radio, isolated from the home
network and from each other, only the internet. Optionally switched on and
off by time (cron of the router, System > Scheduled Tasks in LuCI)."""

import html
import ipaddress
import re
import shlex

from ..wireguard.wireguard import qr_image
from . import ui, uci, vpn
from .basics import wifi_networks
from .router import RouterError

GUEST = "fhguest"
GUEST_NETWORKS = ["10.45.0.0/24", "10.46.0.0/24", "172.31.45.0/24"]
CRON_MARK = "# fhempy guest wifi"
TITLE = "Guest Wi-Fi"
SCHEDULE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)-([01]?\d|2[0-3]):([0-5]\d)$")


def guest_ifaces(state):
    return {
        name: section
        for name, section in state.get("wireless", {}).items()
        if section.get(".type") == "wifi-iface" and name.startswith(GUEST + "_")
    }


def guest_create_batch(state, ssid, key, network, zones):
    net = ipaddress.IPv4Network(network)
    batch = uci.Batch()
    for radio in vpn.radios(state):
        batch.section(
            "wireless",
            f"{GUEST}_{radio}",
            "wifi-iface",
            device=radio,
            mode="ap",
            ssid=ssid,
            encryption="psk2",
            key=key,
            network=GUEST,
            isolate=True,
        )
    batch.section(
        "network",
        GUEST,
        "interface",
        proto="static",
        ipaddr=str(net.network_address + 1),
        netmask=str(net.netmask),
    )
    batch.section(
        "dhcp", GUEST, "dhcp", interface=GUEST, start=100, limit=150, leasetime="2h"
    )
    batch.section(
        "firewall",
        GUEST,
        "zone",
        name=GUEST,
        network=[GUEST],
        input="REJECT",
        output="ACCEPT",
        forward="REJECT",
    )
    for name, proto, port in (("dhcp", "udp", "67-68"), ("dns", "tcp udp", 53)):
        batch.section(
            "firewall",
            f"{GUEST}_{name}",
            "rule",
            name=f"fhempy guest Wi-Fi {name.upper()}",
            src=GUEST,
            proto=proto,
            dest_port=port,
            target="ACCEPT",
        )
    batch.section(
        "firewall",
        f"{GUEST}_wan",
        "forwarding",
        src=GUEST,
        dest=zones.get("wan") or "wan",
    )
    return batch


def guest_switch_batch(state, on):
    batch = uci.Batch()
    for name in guest_ifaces(state):
        batch.option("wireless", name, "disabled", not on)
    return batch


def guest_remove_batch(state):
    batch = uci.Batch()
    for config in vpn.CONFIGS:
        batch.delete_prefix(state, config, GUEST)
    return batch


def parse_schedule(value):
    """(start, end) as (h, m) tuples, None for no schedule, ValueError"""
    text = str(value or "").strip().lower()
    if text in ("", "none", "off"):
        return None
    match = SCHEDULE.match(text)
    if not match:
        raise ValueError("Schedule: e.g. 08:00-22:00 (or none)")
    h1, m1, h2, m2 = (int(g) for g in match.groups())
    if (h1, m1) == (h2, m2):
        raise ValueError("Start and end of the schedule are the same")
    return (h1, m1), (h2, m2)


def switch_command(ifaces, on):
    parts = [f"uci set wireless.{name}.disabled={0 if on else 1}" for name in ifaces]
    return "; ".join(parts + ["uci commit wireless", "wifi reload"])


def cron_lines(ifaces, schedule):
    (h1, m1), (h2, m2) = schedule
    return [
        f"{m1} {h1} * * * {switch_command(ifaces, True)} {CRON_MARK}",
        f"{m2} {h2} * * * {switch_command(ifaces, False)} {CRON_MARK}",
    ]


def cron_command(lines, mark=CRON_MARK):
    """replaces fhempy's lines with this mark in the crontab of root"""
    text = "".join(line + "\n" for line in lines)
    return (
        "f=/etc/crontabs/root; mkdir -p /etc/crontabs; touch $f; "
        f"{{ grep -vF {shlex.quote(mark)} $f; printf %s {shlex.quote(text)}; }} "
        "> $f.fhempy && mv $f.fhempy $f && /etc/init.d/cron enable && "
        "/etc/init.d/cron restart"
    )


def schedule_of(cron):
    """the schedule in the crontab, e.g. 08:00-22:00"""
    times = []
    for line in cron.splitlines():
        if CRON_MARK in line:
            fields = line.split()
            if len(fields) > 2 and fields[0].isdigit() and fields[1].isdigit():
                times.append(f"{int(fields[1]):02d}:{int(fields[0]):02d}")
    return "-".join(times[:2]) if len(times) >= 2 else None


def guest_state(info):
    """reading guest_wifi: none, on or off"""
    if not info:
        return "none"
    return "on" if info["on"] else "off"


class GuestMixin:
    SETS = {
        "guest_wifi_on": {
            "argsh": ["ssid", "password", "schedule"],
            "help": "Guest Wi-Fi: only internet, no access to the home network "
            "and the other guests, e.g. <code>guest_wifi_on ssid=Guests</code>. "
            "Password generated if not given. schedule=08:00-22:00 switches "
            "it on and off by time.",
        },
        "guest_wifi_off": {"help": "Switch the guest Wi-Fi off (it stays set up)."},
        "guest_wifi_schedule": {
            "argsh": ["schedule"],
            "help": "On and off by time, e.g. schedule=08:00-22:00, "
            "schedule=none: no schedule.",
        },
        "guest_wifi_remove": {"help": "Delete the guest Wi-Fi."},
    }
    HTML = ["guest_html"]
    AFTER_UPDATE = ["guest_readings"]

    def guest_info(self):
        ifaces = guest_ifaces(self.uci)
        if not ifaces:
            return None
        first = next(iter(ifaces.values()))
        net = self.uci.get("network", {}).get(GUEST, {})
        network = None
        try:
            network = ipaddress.IPv4Network(
                f"{net.get('ipaddr')}/{net.get('netmask')}", strict=False
            )
        except ValueError:
            pass
        return {
            "ssid": first.get("ssid", ""),
            "password": first.get("key", ""),
            "on": any(s.get("disabled") != "1" for s in ifaces.values()),
            "ifaces": list(ifaces),
            "network": network,
            "schedule": schedule_of(self.sections.get("cron", "")),
        }

    def guest_clients(self, info):
        if not info or not info["network"]:
            return []
        result = []
        for client in self.clients.values():
            try:
                if (
                    client.get("online")
                    and ipaddress.IPv4Address(client.get("ip") or "0.0.0.0")
                    in info["network"]
                ):
                    result.append(client)
            except ValueError:
                continue
        return result

    async def guest_readings(self):
        info = self.guest_info()
        await self.set_readings(
            guest_wifi=guest_state(info),
            guest_clients=len(self.guest_clients(info)),
        )

    async def set_guest_wifi_on(self, hash, params):
        from .openwrt import wifi_password

        await self.ensure_state()
        try:
            schedule = parse_schedule(params.get("schedule"))
        except ValueError as err:
            return str(err)
        if not vpn.radios(self.uci):
            return "The router has no Wi-Fi"
        try:
            if not guest_ifaces(self.uci):
                ssid = str(params.get("ssid") or "Guests")
                key = str(params.get("password") or wifi_password())
                if not 1 <= len(ssid.encode()) <= 32:
                    return "The Wi-Fi name needs 1 to 32 characters"
                if not 8 <= len(key) <= 63:
                    return "The Wi-Fi password needs 8 to 63 characters"
                used = [i.network for _, i in self.addresses]
                net = vpn.choose_network(GUEST_NETWORKS, used)
                await self.apply(
                    guest_create_batch(self.uci, ssid, key, str(net), self.zones())
                )
            else:
                await self.apply(guest_switch_batch(self.uci, True))
            await self.refresh()
            if params.get("schedule"):
                await self.write_guest_schedule(schedule)
        except RouterError as err:
            return f"Failed: {err}"
        await self.guest_readings()
        return None

    async def set_guest_wifi_off(self, hash, params):
        await self.ensure_state()
        if not guest_ifaces(self.uci):
            return "There is no guest Wi-Fi"
        try:
            await self.apply(guest_switch_batch(self.uci, False))
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        await self.guest_readings()
        return None

    async def set_guest_wifi_schedule(self, hash, params):
        await self.ensure_state()
        if not guest_ifaces(self.uci):
            return "Switch the guest Wi-Fi on first: set guest_wifi_on"
        try:
            schedule = parse_schedule(params.get("schedule"))
            await self.write_guest_schedule(schedule)
        except ValueError as err:
            return str(err)
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    async def write_guest_schedule(self, schedule):
        lines = cron_lines(list(guest_ifaces(self.uci)), schedule) if schedule else []
        await self.router.check(cron_command(lines))

    async def set_guest_wifi_remove(self, hash, params):
        await self.ensure_state()
        try:
            await self.router.check(cron_command([]))
            await self.apply(guest_remove_batch(self.uci))
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        await self.guest_readings()
        return None

    def guest_html(self):
        from .openwrt import wifi_qr_text

        name = self.js_name()
        info = self.guest_info()
        existing = [w for w in wifi_networks(self.uci) if w["guest"] and not w["own"]]
        if not info and existing:
            # a guest Wi-Fi set up in LuCI: shown, changed there
            return ui.card(
                "guest",
                TITLE,
                f"{sum(1 for w in existing if w['on'])} of {len(existing)} on · "
                "set up in LuCI, change it there",
                body="<div class='owList'>" + self.wifi_rows(existing) + "</div>",
            )
        if not info:
            form = ui.form(
                name,
                "guest_wifi_on",
                ui.field("Wi-Fi name", ui.text_input("ssid", "Guests"))
                + ui.field(
                    "Password",
                    "<input name='password' minlength='8' maxlength='63' "
                    "placeholder='empty: generated'>",
                )
                + ui.field(
                    "Only at these times",
                    ui.text_input("schedule", placeholder="08:00-22:00"),
                    "optional",
                ),
                "Switch on",
            )
            return ui.card(
                "guest",
                TITLE,
                "Internet for guests, without access to your devices and to the "
                "other guests.",
                body=ui.add("Set up", form),
            )
        guests = self.guest_clients(info)
        schedule = html.escape(info["schedule"] or "")
        text = wifi_qr_text(info["ssid"], info["password"])
        body = (
            "<div class='owList'>"
            + ui.row(
                "on" if info["on"] else "off",
                html.escape(info["ssid"]),
                "Password " + ui.secret(info["password"]),
                ui.reveal("guest-qr", "QR code")
                + ui.menu(
                    [
                        ui.item(
                            "Delete",
                            f'owCmd({name},"guest_wifi_remove",true)',
                            danger=True,
                        )
                    ]
                ),
                extra=ui.hidden(
                    "guest-qr",
                    f"<div class='owQr'>{qr_image(text)}<small>Print it for your "
                    "guests: the phone camera joins the Wi-Fi with it.</small></div>",
                ),
            )
            + "</div><div class='owGrid' style='margin-top:12px'>"
            + ui.field(
                "Only at these times",
                f"<input value='{schedule}' placeholder='empty: always' "
                f'onchange=\'owCmd({name},"guest_wifi_schedule schedule="+'
                '(this.value||"none"))\'>',
                "e.g. 08:00-22:00",
            )
            + "</div>"
        )
        return ui.card(
            "guest",
            TITLE,
            f"{'on' if info['on'] else 'off'} · {len(guests)} guests online",
            side=ui.switch(
                info["on"],
                f'owSwitch(this,{name},"guest_wifi_on","guest_wifi_off")',
                "Guest Wi-Fi on/off",
            ),
            body=body,
        )
