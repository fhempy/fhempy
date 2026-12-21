"""Times for the normal Wi-Fi of the router (e.g. off at night). fhempy
switches the main Wi-Fi networks (not guest Wi-Fis) by cron, like the
guest Wi-Fi schedule. Schedules made elsewhere are read and shown: the
wifischedule package (LuCI → Services → Wifi Schedule) and Wi-Fi lines in
the crontab (LuCI Scheduled Tasks, GL.iNet)."""

from . import ui, vpn
from .basics import wifi_networks
from .guest import CRON_MARK as GUEST_MARK
from .guest import cron_command, parse_schedule, switch_command
from .power import CRON_DAYS, DAY_NAMES
from .router import RouterError
from .rules import parse_weekdays

CRON_MARK = "# fhempy wifi schedule"


def main_ifaces(state):
    """the normal Wi-Fi networks: access points that are not guest Wi-Fis
    and not made by fhempy"""
    return [
        w["section"]
        for w in wifi_networks(state)
        if w["mode"] == "ap" and not w["guest"] and not w["own"]
    ]


def cron_lines(ifaces, schedule, days):
    (h1, m1), (h2, m2) = schedule
    dow = ",".join(CRON_DAYS[d] for d in days) or "*"
    return [
        f"{m1} {h1} * * {dow} {switch_command(ifaces, True)} {CRON_MARK}",
        f"{m2} {h2} * * {dow} {switch_command(ifaces, False)} {CRON_MARK}",
    ]


def own_schedule(cron):
    """'Mon Tue 06:00-23:00' of fhempy's lines, None without"""
    times, dow = [], "*"
    for line in (cron or "").splitlines():
        if CRON_MARK in line:
            fields = line.split()
            if len(fields) > 4 and fields[0].isdigit() and fields[1].isdigit():
                times.append(f"{int(fields[1]):02d}:{int(fields[0]):02d}")
                dow = fields[4]
    if len(times) < 2:
        return None
    days = "" if dow == "*" else " ".join(DAY_NAMES.get(d, d) for d in dow.split(","))
    return f"{days} {times[0]}-{times[1]}".strip()


def other_schedules(state, cron):
    """[text] of Wi-Fi schedules made in LuCI / GL.iNet"""
    result = []
    config = state.get("wifi_schedule", {})
    active = any(
        s.get(".type") == "global" and s.get("enabled") == "1" for s in config.values()
    )
    for name, section in config.items():
        if section.get(".type") != "entry":
            continue
        on = active and section.get("enabled") == "1"
        days = " ".join(d[:3] for d in str(section.get("daysofweek") or "").split())
        text = (
            f"Wifi Schedule {name}: {days} on {section.get('starttime', '?')}-"
            f"{section.get('stoptime', '?')}"
        )
        result.append((text, on))
    for line in (cron or "").splitlines():
        text = line.strip()
        if (
            not text
            or text.startswith("#")
            or CRON_MARK in text
            or GUEST_MARK in text
            or not ("wifi" in text or "wireless" in text)
        ):
            continue
        result.append((text, True))
    return result


class WifiTimeMixin:
    SETS = {
        "wifi_schedule": {
            "argsh": ["on", "weekdays"],
            "help": "Times of the normal Wi-Fi: <code>wifi_schedule on=06:30-23:00"
            "</code> (off outside), weekdays=Mon,Tue,... for some days only; "
            "on=none removes it. Guest Wi-Fis are not touched.",
        },
    }
    HTML = ["wifitime_html"]
    AFTER_UPDATE = ["wifitime_readings"]

    async def wifitime_readings(self):
        if vpn.radios(self.uci):
            await self.set_readings(
                wifi_schedule=own_schedule(self.sections.get("cron")) or "none"
            )

    async def set_wifi_schedule(self, hash, params):
        await self.ensure_state()
        try:
            schedule = parse_schedule(params.get("on"))
            days = parse_weekdays(params.get("weekdays"))
            lines = []
            if schedule:
                ifaces = main_ifaces(self.uci)
                if not ifaces:
                    return "The router has no normal Wi-Fi"
                lines = cron_lines(ifaces, schedule, days)
            await self.router.check(cron_command(lines, CRON_MARK))
            if not schedule:
                # removed: the Wi-Fi is on again
                ifaces = [
                    i
                    for i in main_ifaces(self.uci)
                    if self.uci["wireless"][i].get("disabled") == "1"
                ]
                if ifaces:
                    await self.router.check(switch_command(ifaces, True))
        except ValueError as err:
            return str(err).replace("Schedule:", "on:")
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        await self.wifitime_readings()
        return None

    def wifitime_html(self):
        if not vpn.radios(self.uci):
            return ""
        name = self.js_name()
        cron = self.sections.get("cron")
        own = own_schedule(cron)
        rows = []
        if own:
            rows.append(
                ui.row(
                    "on",
                    "On " + ui.esc(own),
                    "off outside these times · set by fhempy",
                    ui.menu(
                        [
                            ui.item(
                                "Remove (Wi-Fi stays on)",
                                f'owCmd({name},"wifi_schedule on=none")',
                                danger=True,
                            )
                        ]
                    ),
                )
            )
        for text, on in other_schedules(self.uci, cron):
            rows.append(
                ui.row(
                    "on" if on else "off",
                    ui.esc(text) + " " + ui.badge("router"),
                    "set in LuCI or the router's interface",
                )
            )
        form = ui.form(
            name,
            "wifi_schedule",
            ui.field(
                "Wi-Fi on",
                ui.text_input("on", placeholder="06:30-23:00", extra=" required"),
            )
            + ui.field(
                "Weekdays", ui.text_input("weekdays", placeholder="empty: every day")
            ),
            "Save",
            note="Devices only in the Wi-Fi are offline outside these times. "
            "Guest Wi-Fis have their own schedule.",
        )
        return ui.card(
            "wifi",
            "Wi-Fi times",
            "On " + ui.esc(own) if own else "The normal Wi-Fi is always on.",
            body=("<div class='owList'>" + "".join(rows) + "</div>" if rows else "")
            + ui.add("Wi-Fi times", form),
        )
