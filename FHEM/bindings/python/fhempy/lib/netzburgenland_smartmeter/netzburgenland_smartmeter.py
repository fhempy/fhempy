"""Smart meter values of Netz Burgenland (Austria) from the consumption
portal https://smartmeter.netzburgenland.at: energy today, yesterday,
month, last month, year, meter reading and the highest quarter hour power
of the month, for consumption and (with a PV system) feed-in.
"""

from datetime import date, datetime, timedelta

import aiohttp

from .. import fhem, generic
from . import api, chart

DEFAULT_INTERVAL = 3600
MIN_INTERVAL = 900
# quarter hours of today and the days before for the chart
CHART_DAYS = 7
# years in the year view
YEARS = 3


class netzburgenland_smartmeter(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._session = None
        self._client = None
        self._points = []
        self._poll_task = None
        self._login_error = None
        self._lang = "en"
        self._quarters = {}
        self._daily = {}
        self._monthly = {}

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self.hash = hash
        if len(args) < 5:
            return (
                "Usage: define strom fhempy netzburgenland_smartmeter USERNAME PASSWORD"
            )
        self._username = args[3]
        # passwords may contain spaces
        self._password = " ".join(args[4:])
        self._client = None
        self._points = []
        self._login_error = None

        await self.set_attr_config(
            {
                "interval": {
                    "default": DEFAULT_INTERVAL,
                    "format": "int",
                    "help": (
                        "Seconds between updates (default 3600, at least 900). "
                        "The portal shows the values of a day on the next day, "
                        "quarter hours usually a few hours later."
                    ),
                },
                "metering_point": {
                    "default": "",
                    "help": (
                        "Metering point (Zählpunkt) to show, empty: the first "
                        "one. Choose with set metering_point."
                    ),
                },
            }
        )
        await self._set_commands()
        await self.set_get_config(
            {
                "quarter_hours": {
                    "args": ["date"],
                    "params": {"date": {"default": "", "optional": True}},
                    "help": (
                        "Quarter hour values (kWh) of a day, YYYY-MM-DD, default today."
                    ),
                }
            }
        )
        await self.set_icon("measure_power_meter")
        global_lang = await fhem.AttrVal("global", "language", "EN")
        self._lang = "de" if str(global_lang).lower() == "de" else "en"
        self._start_poll()

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await super().Undefine(hash)
        self._poll_task = None
        if self._session is not None:
            session, self._session = self._session, None
            await session.close()

    async def _set_commands(self):
        await self.set_set_config(
            {
                "update": {"help": "Load the values now (also after a failed login)."},
                "metering_point": {
                    "args": ["metering_point"],
                    "options": ",".join(p["id"] for p in self._points),
                    "help": "Metering point (Zählpunkt) to show.",
                },
            }
        )

    # --- polling ---

    def _interval(self):
        if self._login_error is not None:
            # wrong password: no retries, they could lock the account
            return 0
        try:
            seconds = int(self._attr_interval)
        except (TypeError, ValueError):
            seconds = DEFAULT_INTERVAL
        return max(seconds, MIN_INTERVAL)

    def _start_poll(self):
        if self._poll_task is not None:
            self.cancel_async_task(self._poll_task)
        self._poll_task = self.poll(
            self.update,
            self._interval,
            key="update",
            message="Failed to load the smart meter values",
        )

    def _get_client(self):
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                trust_env=True, timeout=aiohttp.ClientTimeout(total=60)
            )
            self._client = None
        if self._client is None:
            self._client = api.NetzBurgenlandApi(
                self._username, self._password, self._session, self.logger
            )
        return self._client

    async def update(self):
        try:
            await self._update()
        except api.LoginError as exc:
            self._login_error = str(exc)
            await fhem.readingsSingleUpdate(
                self.hash, "state", f"login failed: {exc}", 1
            )
            self.logger.error(
                f"Login failed: {exc}. Check username and password, "
                f"then: set {self.hash['NAME']} update"
            )

    async def _update(self):
        client = self._get_client()
        if not client.logged_in or not self._points:
            await client.login()
            await self._update_points(client.metering_points())
        point = self._selected_point()
        if point is None:
            await fhem.readingsSingleUpdate(
                self.hash, "state", "no metering point with values", 1
            )
            return
        now = datetime.now(api.TZ)
        results = {}
        quarters, daily, monthly = {}, {}, {}
        for flow, info in point["flows"].items():
            result, quarters[flow], daily[flow], monthly[flow] = await self._load_flow(
                client, point, info, now
            )
            results[flow] = result
        self._quarters, self._daily, self._monthly = quarters, daily, monthly
        await self._write_readings(point, results)

    async def _update_points(self, points):
        changed = [p["id"] for p in points] != [p["id"] for p in self._points]
        self._points = points
        if changed:
            await self._set_commands()
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await self._bulk(
                "metering_points",
                ", ".join(
                    p["id"] + (f" ({p['address']})" if p["address"] else "")
                    for p in points
                )
                or "-",
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    def _selected_point(self):
        wanted = str(self._attr_metering_point or "").strip()
        usable = [p for p in self._points if p["flows"]]
        if wanted:
            point = next((p for p in self._points if p["id"] == wanted), None)
            if point is not None:
                return point
            self.logger.warning(
                f"Metering point {wanted} not found, using the first one"
            )
        return usable[0] if usable else None

    @staticmethod
    def _add_days(daily, values):
        for start, value, _ in values:
            if value is not None:
                day = start.astimezone(api.TZ).date()
                daily[day] = daily.get(day, 0.0) + value

    async def _load_daily(self, client, point, info, first, end):
        """{day: kWh} of all daily series, latest meter readings"""
        daily = {}
        latest_readings = []
        for value_id in info["daily"]:
            values = await client.values(
                point, value_id, info["type"], first, end, "daily"
            )
            self._add_days(daily, values)
            readings = [v for v in values if v[2] is not None]
            if readings:
                latest_readings.append(max(readings, key=lambda v: v[0])[2])
        if not daily and info["q15"]:
            # no daily series: days from the 15 minute series
            self._add_days(
                daily,
                await client.values(
                    point, info["q15"], info["type"], first, end, "daily"
                ),
            )
        return daily, latest_readings

    async def _load_monthly(self, client, point, info, first, end):
        """{(year, month): kWh} for the year view, {} if the portal
        doesn't deliver monthly values (the chart then sums the days)"""
        ids = info["daily"] or ([info["q15"]] if info["q15"] else [])
        monthly = {}
        try:
            for value_id in ids:
                for start, value, _ in await client.values(
                    point, value_id, info["type"], first, end, "monthly"
                ):
                    if value is not None:
                        local = start.astimezone(api.TZ)
                        key = (local.year, local.month)
                        monthly[key] = monthly.get(key, 0.0) + value
        except api.LoginError:
            raise
        except api.NetzBurgenlandError as exc:
            self.logger.debug(f"No monthly values: {exc}")
            return {}
        return monthly

    async def _load_flow(self, client, point, info, now):
        today = now.date()
        # days of the last 12 months (week and month view, readings)
        first = today.replace(day=1)
        for _ in range(12):
            first = (first - timedelta(days=1)).replace(day=1)
        daily, latest_readings = await self._load_daily(
            client,
            point,
            info,
            api.local_midnight(first),
            api.local_midnight(today + timedelta(days=1)),
        )
        quarter = []
        max_power = None
        if info["q15"]:
            quarter = await client.values(
                point,
                info["q15"],
                info["type"],
                api.local_midnight(today - timedelta(days=CHART_DAYS - 1)),
                now,
                "original",
            )
            max_power = await client.max_power(
                point,
                info["q15"],
                info["type"],
                api.local_midnight(today.replace(day=1)),
                now,
            )
        result = api.summarize(daily, quarter, now)
        if result["reading"] is None and latest_readings:
            result["reading"] = round(sum(latest_readings), 3)
        result["max_power"] = max_power
        monthly = await self._load_monthly(
            client,
            point,
            info,
            api.local_midnight(date(today.year - YEARS + 1, 1, 1)),
            api.local_midnight(today + timedelta(days=1)),
        )
        return result, quarter, daily, monthly

    async def _write_readings(self, point, results):
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await self._bulk("metering_point", point["id"])
            if point["address"]:
                await self._bulk("address", point["address"])
            for flow, result in results.items():
                prefix = "" if flow == "consumption" else "feedin_"
                for key in ("today", "yesterday", "month", "last_month", "year"):
                    await self._bulk(f"{prefix}energy_{key}", self._fmt(result[key]))
                await self._bulk(f"{prefix}meter_reading", self._fmt(result["reading"]))
                await self._bulk(f"{prefix}power_last", self._fmt(result["last_power"]))
                await self._bulk(
                    f"{prefix}last_value",
                    self._time(result["last_time"]),
                )
                max_power = result.get("max_power")
                await self._bulk(
                    f"{prefix}power_max_month",
                    self._fmt(max_power[0] if max_power else None),
                )
                await self._bulk(
                    f"{prefix}power_max_month_time",
                    self._time(max_power[1] if max_power else None),
                )
            await self._bulk("state", self._state_text(results))
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    def _state_text(self, results):
        consumption = results.get("consumption") or {}
        feedin = results.get("feedin") or {}
        de = self._lang == "de"
        parts = []
        if consumption.get("yesterday") is not None:
            label = "Verbrauch gestern" if de else "consumption yesterday"
            parts.append(f"{label} {self._fmt(consumption['yesterday'])} kWh")
        if feedin.get("yesterday") is not None:
            label = "Einspeisung gestern" if de else "feed-in yesterday"
            parts.append(f"{label} {self._fmt(feedin['yesterday'])} kWh")
        if not parts:
            return "keine Werte" if de else "no values yet"
        return ", ".join(parts)

    @staticmethod
    def _fmt(value):
        if value is None:
            return "-"
        return f"{value:.3f}".rstrip("0").rstrip(".")

    @staticmethod
    def _time(moment):
        if moment is None:
            return "-"
        return moment.astimezone(api.TZ).strftime("%Y-%m-%d %H:%M")

    async def _bulk(self, reading, value):
        await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)

    # --- detail page / get ---

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        if not hasattr(self, "hash"):
            return detail
        return self.chart_html() + str(detail or "")

    def chart_html(self):
        today = datetime.now(api.TZ).date()
        return chart.render(
            self.hash["NAME"],
            self._quarters,
            today,
            self._lang,
            daily=self._daily,
            monthly=self._monthly,
        )

    def get_quarter_hours(self, hash, params):
        wanted = str(params.get("date") or "").strip()
        day = datetime.now(api.TZ).date()
        if wanted:
            try:
                day = datetime.strptime(wanted, "%Y-%m-%d").date()
            except ValueError:
                return "Usage: get <name> quarter_hours [YYYY-MM-DD]"
        values = chart.days_of(self._quarters).get(day)
        if not values:
            return f"No quarter hour values for {day.isoformat()}"
        flows = [f for f in ("consumption", "feedin") if f in values]
        lines = ["time  " + "  ".join(flows)]
        for slot in sorted(set().union(*(values[f] for f in flows))):
            cells = [chart.fmt_value(values[f].get(slot)) for f in flows]
            lines.append(f"{chart.slot_time(slot)}  " + "  ".join(cells))
        return "\n".join(lines)

    # --- set / attr ---

    def set_update(self, hash, params):
        self._login_error = None
        if self._client is not None and not self._client.logged_in:
            self._client = None
        self._start_poll()
        return ""

    async def set_metering_point(self, hash, params):
        value = str(params.get("metering_point", "")).strip()
        if not value:
            await fhem.CommandDeleteAttr(hash, f"{hash['NAME']} metering_point")
        else:
            await fhem.CommandAttr(hash, f"{hash['NAME']} metering_point {value}")
        return ""

    def set_attr_metering_point(self, hash):
        if self._points:
            self._start_poll()

    def set_attr_interval(self, hash):
        if self._poll_task is not None:
            self._start_poll()
