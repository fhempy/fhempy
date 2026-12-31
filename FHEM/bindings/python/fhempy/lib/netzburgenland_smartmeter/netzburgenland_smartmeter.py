"""Smart meter values of Netz Burgenland (Austria) from the consumption
portal https://smartmeter.netzburgenland.at: energy today, yesterday,
month, last month, year, meter reading and the highest quarter hour power
of the month, for consumption and (with a PV system) feed-in.
"""

import asyncio
import functools
import json
import os
from datetime import date, datetime, timedelta

import aiohttp

from .. import fhem, generic, utils
from ..core.chart import STEPS, chart_box
from ..core.page_answers import PageAnswers
from . import api, chart, history
from .store import Store

DEFAULT_INTERVAL = 3600
MIN_INTERVAL = 900
# quarter hours of today and the days before for the chart
CHART_DAYS = 7
# years in the year view
YEARS = 3
# shown instead of the chart
ERRORS = {
    "login": {
        "de": "Anmeldung bei Netz Burgenland fehlgeschlagen",
        "en": "Login at Netz Burgenland failed",
    },
    "portal": {
        "de": "Das Portal von Netz Burgenland antwortet gerade nicht",
        "en": "The portal of Netz Burgenland doesn't answer at the moment",
    },
}
SERIES = [
    {
        "id": "consumption",
        "name": {"de": "Verbrauch", "en": "Consumption"},
        "unit": "kWh",
        "power": "kW",
        "color": "blue",
    },
    {
        "id": "feedin",
        "name": {"de": "Einspeisung", "en": "Feed-in"},
        "unit": "kWh",
        "power": "kW",
        "color": "orange",
        "down": True,
    },
]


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
        self._store = None
        self._answers = PageAnswers(self)
        # one login at a time: update and older values of the chart
        self._portal_lock = asyncio.Lock()
        self._portal_down = False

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
        self._store = Store(self.path_of(hash["NAME"]))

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
                },
                "history": {
                    "args": ["series", "from", "to", "step"],
                    "params": {
                        "series": {"options": "consumption,feedin"},
                        "from": {"format": "int"},
                        "to": {"format": "int"},
                        "step": {"options": ",".join(STEPS)},
                    },
                    "help": (
                        "Values (kWh) between two times (Unix seconds) as JSON, "
                        "for the chart. Older ones are loaded from the portal."
                    ),
                },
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
        if self._store is not None:
            await utils.run_blocking(functools.partial(self._store.close))

    # FHEM FUNCTION
    @classmethod
    async def Delete(cls, hash):
        def remove():
            try:
                os.remove(cls.path_of(hash["NAME"]))
            except FileNotFoundError:
                pass

        await utils.run_blocking(functools.partial(remove))

    @staticmethod
    def path_of(name):
        return os.path.join(
            os.getcwd(), ".fhempy", "netzburgenland_smartmeter", f"{name}.db"
        )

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
            async with self._portal_lock:
                await self._update()
        except api.LoginError as exc:
            await self._login_failed(exc)

    async def _login_failed(self, exc):
        self._login_error = str(exc)
        await fhem.readingsSingleUpdate(self.hash, "state", f"login failed: {exc}", 1)
        self.logger.error(
            f"Login failed: {exc}. Check username and password, "
            f"then: set {self.hash['NAME']} update"
        )

    async def _connect(self):
        client = self._get_client()
        if not client.logged_in or not self._points:
            await client.login()
            await self._update_points(client.metering_points())
        return client

    async def _update(self):
        client = await self._connect()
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
        await utils.run_blocking(
            functools.partial(self._save, point["id"], quarters, daily, monthly)
        )

    def _save(self, point_id, quarters, daily, monthly):
        for step, flows, starts in (
            ("quarter", quarters, self._quarter_starts),
            ("day", daily, self._day_starts),
            ("month", monthly, self._month_starts),
        ):
            for flow, values in flows.items():
                self._store.save(point_id, flow, step, starts(values))

    @staticmethod
    def _quarter_starts(values):
        return {int(s.timestamp()): v for s, v, _ in values if v is not None}

    @staticmethod
    def _day_starts(values):
        return {history.stamp(day): v for day, v in values.items()}

    @staticmethod
    def _month_starts(values):
        return {history.stamp(date(*month, 1)): v for month, v in values.items()}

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

    @staticmethod
    def _polled_from(step, today):
        """first day the regular update loads"""
        if step == "quarter":
            return today - timedelta(days=CHART_DAYS - 1)
        if step == "month":
            return date(today.year - YEARS + 1, 1, 1)
        # days of the last 12 months (week and month view, readings)
        return date(today.year - 1, today.month, 1)

    async def _load_flow(self, client, point, info, now):
        today = now.date()
        first = self._polled_from("day", today)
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
                api.local_midnight(self._polled_from("quarter", today)),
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
            api.local_midnight(self._polled_from("month", today)),
            api.local_midnight(today + timedelta(days=1)),
        )
        return result, quarter, daily, monthly

    # --- older values for the chart ---

    async def _point_id(self):
        point = self._selected_point() if self._points else None
        if point is not None:
            return point["id"]
        # not logged in yet, the stored values are there already
        wanted = str(self._attr_metering_point or "").strip()
        return wanted or await fhem.ReadingsVal(
            self.hash["NAME"], "metering_point", ""
        )

    def _missing(self, point_id, flow, step, start, end):
        """periods of the chart the portal has to be asked for"""
        now = datetime.now(api.TZ)
        result = []
        for first, after in history.periods(
            step, start, end, self._polled_from(step, now.date())
        ):
            begin = history.stamp(first)
            loaded = self._store.loaded(point_id, flow, step, begin)
            if history.is_settled(loaded, after, now.timestamp()):
                continue
            if step == "quarter" and history.is_complete(
                self._store.values(point_id, flow, step, begin, history.stamp(after)),
                first,
                after,
            ):
                continue
            result.append((first, after))
        return result

    async def _load_period(self, point_id, flow, step, first, after):
        client = await self._connect()
        point = next((p for p in self._points if p["id"] == point_id), None)
        info = point["flows"].get(flow) if point else None
        if info is None:
            return
        today = datetime.now(api.TZ).date()
        start = api.local_midnight(first)
        end = api.local_midnight(min(after, today + timedelta(days=1)))
        values = {}
        if step == "quarter" and info["q15"]:
            values = self._quarter_starts(
                await client.values(
                    point, info["q15"], info["type"], start, end, "original"
                )
            )
        elif step == "month":
            values = self._month_starts(
                await self._load_monthly(client, point, info, start, end)
            )
        store = functools.partial(self._store.save, point_id, flow)
        if step == "day" or (step == "month" and not values):
            # months the portal doesn't deliver are the sum of their days
            daily, _ = await self._load_daily(client, point, info, start, end)
            days = self._day_starts(daily)
            if step == "day":
                values = days
            else:
                await utils.run_blocking(functools.partial(store, "day", days))
        await utils.run_blocking(
            functools.partial(
                store,
                step,
                values,
                history.stamp(first),
                datetime.now(api.TZ).timestamp(),
            )
        )

    async def _load_missing(self, *wanted):
        """error text, "" if everything is there"""
        find = functools.partial(self._missing, *wanted)
        if not await utils.run_blocking(find):
            return ""
        if self._login_error is not None:
            return self._text("login")
        try:
            async with self._portal_lock:
                # another chart may have loaded it meanwhile
                for first, after in await utils.run_blocking(find):
                    await self._load_period(*wanted[:3], first, after)
        except api.LoginError as exc:
            await self._login_failed(exc)
            return self._text("login")
        except (api.NetzBurgenlandError, asyncio.TimeoutError) as exc:
            message = utils.describe_exception(exc)
            # once, not for every day somebody looks at
            log = self.logger.debug if self._portal_down else self.logger.warning
            log(f"Failed to load older values: {message}")
            self._portal_down = True
            return self._text("portal")
        self._portal_down = False
        return ""

    def _text(self, key):
        return ERRORS[key]["de" if self._lang == "de" else "en"]

    async def _first_update(self):
        """waits for the first update of a new device, there is nothing to
        show before"""
        point_id = await self._point_id()
        if point_id and await utils.run_blocking(
            functools.partial(self._store.last, point_id, "consumption", "quarter")
        ):
            return
        if self._portal_lock.locked():
            await self._portal_lock.acquire()
            self._portal_lock.release()

    async def _history(self, flow, step, start, end):
        await self._first_update()
        point_id = await self._point_id()
        if not point_id:
            return {"values": [], "last": None}
        error = await self._load_missing(point_id, flow, step, start, end)
        result = await utils.run_blocking(
            functools.partial(
                history.answer, self._store, point_id, flow, step, start, end
            )
        )
        if error:
            result["error"] = error
        return result

    async def get_history(self, hash, params):
        flow, step = params.get("series"), params.get("step")
        try:
            start, end = int(params["from"]), int(params["to"])
            # raises for years no date has
            history.day_of(start), history.day_of(end)
        except (KeyError, ValueError, OverflowError, OSError):
            start = end = 0
        if (
            flow not in api.FLOWS
            or step not in STEPS
            or not 0 < end - start <= history.MAX_VALUES * history.SECONDS[step]
        ):
            return json.dumps(
                {"error": "Use consumption or feedin, two times and " + "|".join(STEPS)}
            )

        async def build():
            return json.dumps(await self._history(flow, step, start, end))

        return await self._answers.get(f"history {flow} {step} {start} {end}", build)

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
        box = chart_box(self.hash["NAME"], SERIES, self.chart_html())
        return box + str(detail or "")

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

    async def _stored_day(self, day):
        """{flow: {slot: kWh}} of a day before the last week, None: not there
        yet, FHEM doesn't wait for the portal"""
        start, end = history.stamp(day), history.stamp(day + timedelta(days=1))
        quarters = {}
        for flow in api.FLOWS:
            answer = json.loads(
                await self.get_history(
                    self.hash,
                    {"series": flow, "from": start, "to": end, "step": "quarter"},
                )
            )
            if "pending" in answer:
                return None
            quarters[flow] = [
                (datetime.fromtimestamp(begin, api.TZ), value, None)
                for begin, _, value in answer.get("values", ())
            ]
        return chart.days_of(quarters).get(day, {})

    async def get_quarter_hours(self, hash, params):
        wanted = str(params.get("date") or "").strip()
        day = datetime.now(api.TZ).date()
        if wanted:
            try:
                day = datetime.strptime(wanted, "%Y-%m-%d").date()
            except ValueError:
                return "Usage: get <name> quarter_hours [YYYY-MM-DD]"
        values = chart.days_of(self._quarters).get(day)
        if not values:
            values = await self._stored_day(day)
        if values is None:
            return "Loading the values from the portal, ask again in a moment"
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
