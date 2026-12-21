"""Restart of the router, by hand or on a schedule (cron, like LuCI's
Scheduled Tasks), and the state of the internet connection: WAN up or
down, since when, and whether the internet answers (ping from the
router). Restarts planned in LuCI or the GL.iNet interface (reboot lines
in the crontab) are read and shown."""

import re

from . import ui
from .guest import cron_command
from .router import RouterError
from .rules import WEEKDAYS, parse_weekdays

CRON_MARK = "# fhempy reboot"
REBOOT = "(sleep 2; reboot) >/dev/null 2>&1 &"
TIME = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
# cron: 0 = Sunday
CRON_DAYS = {day: str((i + 1) % 7) for i, day in enumerate(WEEKDAYS)}
DAY_NAMES = {v: k for k, v in CRON_DAYS.items()}
STATUS = r"""echo '##fhempy internet'
for h in 1.1.1.1 8.8.8.8 9.9.9.9; do
  ping -c 1 -W 2 $h >/dev/null 2>&1 && { echo ok; break; }
done"""


def human_time(seconds):
    seconds = int(seconds or 0)
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {rest // 60}min"


def describe_cron(line):
    """'Sun 04:30' of a cron line, None if it is not a plain time"""
    fields = line.split()
    if len(fields) < 6 or not fields[0].isdigit() or not fields[1].isdigit():
        return None
    days = fields[4]
    when = f"{int(fields[1]):02d}:{int(fields[0]):02d}"
    if days == "*":
        return f"every day {when}"
    names = [DAY_NAMES.get(d, d) for d in days.split(",")]
    return f"{' '.join(names)} {when}"


def reboot_lines(cron):
    """(own schedule, [schedules set elsewhere]) of the crontab"""
    own, other = None, []
    for line in (cron or "").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "reboot" not in text:
            continue
        described = describe_cron(text) or text
        if CRON_MARK in text:
            own = described
        else:
            other.append(described)
    return own, other


class PowerMixin:
    SETS = {
        "reboot": {"help": "Restart the router now."},
        "reboot_schedule": {
            "argsh": ["time", "weekdays"],
            "help": "Restart the router regularly, e.g. <code>reboot_schedule "
            "time=04:30 weekdays=Sun</code> (every day without weekdays); "
            "time=off removes it.",
        },
    }
    HTML = ["power_html"]
    AFTER_UPDATE = ["power_readings"]

    def internet_ok(self):
        return (self.sections.get("internet") or "").strip() == "ok"

    async def power_readings(self):
        wan = self.wan or {}
        uptime = (self.sections.get("uptime") or "0").split()
        readings = {
            "internet": "ok" if self.internet_ok() else "down",
            "wan_state": "up" if wan.get("up", bool(self.wan_ip())) else "down",
            "router_uptime": human_time(float(uptime[0]) if uptime else 0),
        }
        if wan.get("uptime") is not None:
            readings["wan_uptime"] = human_time(wan["uptime"])
        own, _ = reboot_lines(self.sections.get("cron"))
        readings["reboot_schedule"] = own or "none"
        await self.set_readings(**readings)

    async def set_reboot(self, hash, params):
        try:
            await self.router.check(REBOOT)
        except RouterError as err:
            return f"Failed: {err}"
        self.router.drop()
        await self.set_readings(state="restarting")
        return None

    async def set_reboot_schedule(self, hash, params):
        value = str(params.get("time") or "").strip().lower()
        try:
            if value in ("", "off", "none"):
                lines = []
            else:
                match = TIME.match(value)
                if not match:
                    return "time: e.g. 04:30 (or off)"
                days = parse_weekdays(params.get("weekdays"))
                cron_days = ",".join(CRON_DAYS[d] for d in days) or "*"
                lines = [
                    f"{int(match.group(2))} {int(match.group(1))} * * {cron_days} "
                    # sleep: no restart loop when the clock jumps after a boot
                    f"sleep 70 && touch /etc/banner && reboot {CRON_MARK}"
                ]
            await self.router.check(cron_command(lines, CRON_MARK))
        except ValueError as err:
            return str(err)
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    def power_html(self):
        name = self.js_name()
        wan = self.wan or {}
        up = wan.get("up", bool(self.wan_ip()))
        if self.internet_ok():
            light = "on"
        else:
            light = "warn" if up else "off"
        rows = [
            ui.row(
                light,
                "Internet " + ("reachable" if self.internet_ok() else "not reachable"),
                ui.meta(
                    "WAN up" if up else "WAN down",
                    f"connected {human_time(wan['uptime'])}"
                    if up and wan.get("uptime") is not None
                    else "",
                    ui.esc(self.wan_ip() or ""),
                ),
            )
        ]
        own, other = reboot_lines(self.sections.get("cron"))
        uptime = (self.sections.get("uptime") or "0").split()
        if own:
            rows.append(
                ui.row(
                    "on",
                    "Restart " + ui.esc(own),
                    "planned by fhempy",
                    ui.menu(
                        [
                            ui.item(
                                "Remove",
                                f'owCmd({name},"reboot_schedule time=off")',
                                danger=True,
                            )
                        ]
                    ),
                )
            )
        for line in other:
            rows.append(
                ui.row(
                    "on",
                    "Restart " + ui.esc(line) + " " + ui.badge("router"),
                    "planned in LuCI or the router's interface",
                )
            )
        form = ui.form(
            name,
            "reboot_schedule",
            ui.field(
                "Time", ui.text_input("time", placeholder="04:30", extra=" required")
            )
            + ui.field(
                "Weekdays", ui.text_input("weekdays", placeholder="empty: every day")
            ),
            "Save",
        )
        return ui.card(
            "router",
            "Restart & connection",
            f"router running for {human_time(float(uptime[0]) if uptime else 0)}",
            side=ui.button("Restart", f'owCmd({name},"reboot",true)'),
            body="<div class='owList'>"
            + "".join(rows)
            + "</div>"
            + ui.add("Restart on a schedule", form),
        )
