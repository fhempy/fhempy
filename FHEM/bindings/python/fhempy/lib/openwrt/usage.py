"""Data usage per device with nlbwmon (the traffic accounting of OpenWrt,
also in LuCI under Statistics). nlbwmon counts per MAC address; fhempy adds
up what came since the last poll into today and this month, so the values
are right whatever accounting period nlbwmon has (database_interval).
GL.iNet routers get nlbwmon from the same package feed."""

import json
import time

from . import ui
from .packages import install_script
from .router import RouterError

INSTALL = install_script("nlbwmon", optional=("luci-app-nlbwmon",))
MB = 1000 * 1000


def parse_nlbw(text):
    """("missing"|"stopped"|"ok", {mac: (rx, tx)}); rx = download of the
    device, tx = upload"""
    text = (text or "").strip()
    if text in ("missing", "stopped"):
        return text, {}
    try:
        data = json.loads(text)
    except ValueError:
        return ("stopped" if not text else "ok"), {}
    columns = data.get("columns") or []
    try:
        imac, irx, itx = (
            columns.index("mac"),
            columns.index("rx_bytes"),
            columns.index("tx_bytes"),
        )
    except ValueError:
        return "ok", {}
    result = {}
    for line in data.get("data") or []:
        mac = str(line[imac] or "").lower()
        if not mac or mac == "00:00:00:00:00:00":
            continue
        rx, tx = result.get(mac, (0, 0))
        result[mac] = (rx + int(line[irx] or 0), tx + int(line[itx] or 0))
    return "ok", result


def human(value):
    for unit, size in (("TB", MB * MB), ("GB", 1000 * MB), ("MB", MB)):
        if value >= size:
            return f"{value / size:.1f} {unit}"
    return f"{value / 1000:.0f} kB"


def add_usage(store, totals, now=None):
    """adds the bytes since the last call to store["day"/"month"];
    returns True when a new day started (save then)"""
    now = time.localtime(now)
    day, month = time.strftime("%Y-%m-%d", now), time.strftime("%Y-%m", now)
    new_day = store.get("date") != day
    if new_day:
        store["date"], store["day"] = day, {}
    if store.get("month_of") != month:
        store["month_of"], store["month"] = month, {}
    last = store.setdefault("last", {})
    for mac, (rx, tx) in totals.items():
        # a device new in nlbwmon's list: all its bytes are new
        old_rx, old_tx = last.get(mac, (0, 0))
        # a smaller counter: new period of nlbwmon (or a restart)
        d_rx = rx - old_rx if rx >= old_rx else rx
        d_tx = tx - old_tx if tx >= old_tx else tx
        for key in ("day", "month"):
            cur = store[key].get(mac, [0, 0])
            store[key][mac] = [cur[0] + d_rx, cur[1] + d_tx]
        last[mac] = [rx, tx]
    return new_day


class UsageMixin:
    SETS = {
        "usage_install": {
            "help": "Install nlbwmon on the router (data usage per device)."
        },
    }
    HTML = ["usage_html"]
    AFTER_UPDATE = ["usage_update"]

    def usage_state(self):
        return parse_nlbw(self.sections.get("nlbw"))

    async def usage_update(self):
        state, totals = self.usage_state()
        if state != "ok":
            return
        store = self.config.setdefault("usage", {})
        first = "last" not in store
        if first:
            # counting starts now: what nlbwmon has is history of its period
            store["last"] = {m: list(v) for m, v in totals.items()}
            store["since"] = time.strftime("%Y-%m-%d %H:%M")
        new_day = add_usage(store, totals)
        now = time.time()
        if first or new_day or now - getattr(self, "_usage_saved", 0) > 600:
            self._usage_saved = now
            await self.save_config()
        readings = {}
        for key in ("day", "month"):
            total = 0
            for mac, (rx, tx) in store.get(key, {}).items():
                total += rx + tx
                alias = mac.replace(":", "")
                readings[f"usage_{alias}_{key}_mb"] = round((rx + tx) / MB, 1)
            readings[f"usage_{key}_mb"] = round(total / MB, 1)
        await self.set_readings(**readings)

    async def set_usage_install(self, hash, params):
        try:
            await self.router.check(INSTALL, limit=600)
            await self.router.run(
                "/etc/init.d/nlbwmon enable; /etc/init.d/nlbwmon start"
            )
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    def usage_html(self):
        name = self.js_name()
        state, _ = self.usage_state()
        if state == "missing":
            return ui.card(
                "devices",
                "Data usage",
                "Needs nlbwmon on the router (traffic accounting, also shown in LuCI).",
                body=ui.button(
                    "Install nlbwmon", f'owCmd({name},"usage_install")', "primary"
                ),
                wide=True,
            )
        if state == "stopped":
            return ui.card(
                "devices",
                "Data usage",
                "nlbwmon is installed but does not answer.",
                body=ui.button(
                    "Start nlbwmon", f'owCmd({name},"usage_install")', "primary"
                ),
                wide=True,
            )
        store = self.config.get("usage") or {}
        day, month = store.get("day") or {}, store.get("month") or {}
        macs = sorted(month, key=lambda m: -sum(month[m]))
        rows = []
        for mac in macs:
            used = sum(month[mac])
            if not used:
                continue
            client = self.clients.get(mac) or {}
            d_rx, d_tx = day.get(mac, [0, 0])
            m_rx, m_tx = month[mac]
            rows.append(
                ui.row(
                    "on" if client.get("online") else "off",
                    ui.esc(client.get("name") or mac),
                    ui.meta(
                        f"today {human(d_rx + d_tx)}",
                        f"↓ {human(m_rx)} ↑ {human(m_tx)} this month",
                    ),
                    f"<b>{human(used)}</b>",
                )
            )
        total_day = sum(sum(v) for v in day.values())
        total_month = sum(sum(v) for v in month.values())
        shown = rows[:8]
        more = (
            f"<details class='owMore'><summary>Show {len(rows) - 8} more"
            "</summary>" + "".join(rows[8:]) + "</details>"
            if len(rows) > 8
            else ""
        )
        return ui.card(
            "devices",
            "Data usage",
            f"today {human(total_day)} · this month {human(total_month)}"
            + (
                f" (counted since {ui.esc(store['since'])})"
                if store.get("since")
                else ""
            ),
            body="<div class='owList'>"
            + ("".join(shown) or "<div class='owEmpty'>No traffic counted yet</div>")
            + more
            + "</div>",
            wide=True,
        )
