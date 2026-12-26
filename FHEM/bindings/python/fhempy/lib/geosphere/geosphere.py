"""Weather of GeoSphere Austria (formerly ZAMG) for one location: values of
the nearest weather station, rain in the next minutes (nowcast), forecast
with global radiation and the official weather warnings. Open data,
no account. Location: address, FHEM global latitude/longitude or LAT,LON.
"""

import asyncio
import time
from datetime import datetime, timezone

import aiohttp

from .. import fhem, generic, utils
from ..core import geocoding, notify
from . import api

STATION_INTERVAL = 600
NOWCAST_INTERVAL = 300
FORECAST_INTERVAL = 3600
WARNINGS_INTERVAL = 300
# warnings are loaded at least this often, even without a new warning status
WARNINGS_REFRESH = 3600
STATIONS_REFRESH = 86400
FORECAST_HOURS = 12
NEARBY_STATIONS = 10
DAY_NAMES = ("today", "tomorrow", "day2")


class geosphere(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._session = None
        self._location = None
        self._location_lock = asyncio.Lock()
        self._lang = "en"
        self._definition = ""
        self._meta = None
        self._meta_loaded = 0
        self._stations = []
        self._parameter_map = {}
        self._station = None
        self._nearby = []
        self._polls = {}
        self._warn_status = None
        self._warn_loaded = 0
        self._warnings_unavailable = False
        # None: not known after the start
        self._published = None
        self._state = {}

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self.hash = hash
        self._definition = " ".join(args[3:]).strip().strip('"').strip("'")
        self._location = None
        self._station = None
        self._state = {}
        self._warnings_unavailable = False

        attr_config = {
            "location": {
                "default": "",
                "help": (
                    "Address or place, e.g. Stephansplatz 1, Wien "
                    "(or LAT,LON). Empty: location of the definition or "
                    "attr global latitude/longitude."
                ),
            },
            "station": {
                "default": "",
                "help": (
                    "Weather station (id) for the current values. Empty: "
                    "the nearest one. Choose with set station."
                ),
            },
            "language": {
                "default": "",
                "options": "de,en",
                "help": "Language of texts, default: attr global language.",
            },
            "notifications": {
                "default": "on",
                "options": "on,off",
                "format": "bool",
                "help": "Weather warnings in the notification center (default on).",
            },
        }
        await self.set_attr_config(attr_config)
        await self._set_commands()
        await self.set_get_config(
            {
                "stations": {
                    "help": "Weather stations near the location with distance."
                }
            }
        )
        await self.set_icon("weather_sun")

        global_lang = await fhem.AttrVal("global", "language", "EN")
        self._global_lang = "de" if str(global_lang).lower() == "de" else "en"
        self._lang = self._attr_language or self._global_lang

        if not await self._location_query():
            await self._set_state_text(
                "Standort fehlt: set {} location <Adresse>"
                if self._lang == "de"
                else "location missing: set {} location <address>"
            )
            return
        self._start_polls()

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await super().Undefine(hash)
        self._polls = {}
        if self._session is not None:
            session, self._session = self._session, None
            await session.close()

    async def _set_commands(self):
        options = ",".join(["auto"] + [api.station_option(s) for s in self._nearby])
        await self.set_set_config(
            {
                "location": {
                    "args": ["address"],
                    "text": True,
                    "help": (
                        "Address of your home, e.g. Hauptstraße 1, 4020 Linz. "
                        "Everything else (station, forecast, warnings) follows."
                    ),
                },
                "station": {
                    "args": ["station"],
                    "options": options,
                    "help": "Weather station for the current values, auto = nearest.",
                },
                "update": {"help": "Load all data now."},
            }
        )

    # --- location and station ---

    async def _location_query(self):
        if self._attr_location:
            return self._attr_location
        if self._definition:
            return self._definition
        lat = await fhem.AttrVal("global", "latitude", "")
        lon = await fhem.AttrVal("global", "longitude", "")
        if lat and lon and geocoding.parse_coordinates(f"{lat},{lon}"):
            return f"{lat},{lon}"
        return ""

    async def _ensure_location(self):
        async with self._location_lock:
            if self._location is not None:
                return self._location
            query = await self._location_query()
            if not query:
                raise api.GeoSphereError("no location")
            location = await geocoding.resolve(
                self._get_session(), query, self._lang, self.logger
            )
            self._location = location
            await fhem.readingsBeginUpdate(self.hash)
            try:
                await self._bulk("location", location["name"])
                await self._bulk(
                    "location_coordinates",
                    f"{location['latitude']:.4f},{location['longitude']:.4f}",
                )
            finally:
                await fhem.readingsEndUpdate(self.hash, 1)
            return location

    async def _ensure_stations(self):
        if self._meta is not None and time.time() - self._meta_loaded < STATIONS_REFRESH:
            return
        meta = await self._get_json(api.STATION_META_URL)
        self._meta = meta
        self._meta_loaded = time.time()
        self._stations = api.parse_stations(meta)
        self._parameter_map = api.station_parameters(meta)
        self._station = None

    async def _ensure_station(self):
        location = await self._ensure_location()
        await self._ensure_stations()
        if self._station is not None:
            return self._station
        if not self._stations:
            raise api.GeoSphereError("no weather stations in the metadata")
        nearby = api.nearest_stations(
            self._stations,
            location["latitude"],
            location["longitude"],
            NEARBY_STATIONS,
        )
        station = self._wanted_station(location, nearby)
        station = station or nearby[0]
        self._station = station
        if [s["id"] for s in nearby] != [s["id"] for s in self._nearby]:
            self._nearby = nearby
            await self._set_commands()
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await self._bulk("station_id", station["id"])
            await self._bulk("station_name", station["name"])
            await self._bulk("station_distance", f"{station['distance']:.1f}")
            if station.get("altitude") is not None:
                await self._bulk("station_altitude", f"{station['altitude']:.0f}")
            await self._bulk(
                "stations_nearby",
                ", ".join(
                    f"{s['name']} ({s['distance']:.0f} km)" for s in nearby[:5]
                ),
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
        return station

    def _wanted_station(self, location, nearby):
        """station of attr station (with distance), None: the nearest"""
        if not self._attr_station:
            return None
        wanted = api.option_station_id(self._attr_station)
        station = next((s for s in nearby if s["id"] == wanted), None)
        if station is not None:
            return station
        station = next((s for s in self._stations if s["id"] == wanted), None)
        if station is None:
            self.logger.warning(f"Station {wanted} not found, using the nearest station")
            return None
        return api.nearest_stations(
            [station], location["latitude"], location["longitude"], 1
        )[0]

    # --- polling ---

    def _start_polls(self):
        for task in self._polls.values():
            self.cancel_async_task(task)
        self._polls = {
            "station": self.poll(
                self.update_station,
                STATION_INTERVAL,
                key="station",
                message="Failed to load station values",
            ),
            "nowcast": self.poll(
                self.update_nowcast,
                NOWCAST_INTERVAL,
                key="nowcast",
                message="Failed to load the rain nowcast",
            ),
            "forecast": self.poll(
                self.update_forecast,
                FORECAST_INTERVAL,
                key="forecast",
                message="Failed to load the forecast",
            ),
            "warnings": self.poll(
                self.update_warnings,
                lambda: 0 if self._warnings_unavailable else WARNINGS_INTERVAL,
                key="warnings",
                message="Failed to load the weather warnings",
            ),
        }

    def _get_session(self):
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                trust_env=True,
                timeout=aiohttp.ClientTimeout(total=30),
                headers={"User-Agent": api.USER_AGENT},
            )
        return self._session

    async def _get_json(self, url, params=None):
        async with self._get_session().get(url, params=params) as resp:
            if resp.status == 429:
                raise api.GeoSphereError(
                    "GeoSphere rate limit reached, retry in "
                    f"{resp.headers.get('ratelimit-reset', '?')} s"
                )
            if resp.status == 404 and url.startswith(api.WARN_URL):
                raise api.OutsideAustria("no Austrian municipality")
            if resp.status != 200:
                raise api.GeoSphereError(f"HTTP error {resp.status} from {url}")
            return await resp.json(content_type=None)

    async def _head_modified(self, url):
        async with self._get_session().head(url) as resp:
            if resp.status >= 400:
                raise api.GeoSphereError(f"HTTP error {resp.status} from {url}")
            return resp.headers.get("Last-Modified")

    def _latlon(self, location):
        return f"{location['latitude']},{location['longitude']}"

    async def update_station(self):
        station = await self._ensure_station()
        if not self._parameter_map:
            raise api.GeoSphereError("station dataset without known parameters")
        data = await self._get_json(
            api.STATION_URL,
            {
                "parameters": ",".join(self._parameter_map.values()),
                "station_ids": station["id"],
            },
        )
        observed, values = api.parse_station_values(data, self._parameter_map)
        self._state["temperature"] = values.get("temperature")
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for reading, value in values.items():
                digits = 0 if reading in ("wind_direction", "humidity") else 1
                await self._bulk(reading, self._fmt(value, digits))
            if "wind_direction" in values:
                await self._bulk(
                    "wind_direction_text",
                    api.compass(values["wind_direction"], self._lang),
                )
            await self._bulk("observed", api.local_time(observed, self._lang))
            await self._bulk_state()
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_nowcast(self):
        location = await self._ensure_location()
        data = await self._get_json(
            api.NOWCAST_URL,
            {
                "parameters": ",".join(api.NOWCAST_PARAMETERS),
                "lat_lon": self._latlon(location),
            },
        )
        timestamps, series = api.parse_timeseries(data)
        threshold = 0.05
        outlook = api.rain_outlook(
            timestamps, series, datetime.now(timezone.utc), threshold
        )
        summary = api.rain_summary(outlook, self._lang)
        self._state["rain"] = summary
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await self._bulk("rain_now", "yes" if outlook["raining"] else "no")
            await self._bulk(
                "rain_starts_in",
                "-" if outlook["starts_in"] is None else str(outlook["starts_in"]),
            )
            await self._bulk(
                "rain_ends_in",
                "-" if outlook["ends_in"] is None else str(outlook["ends_in"]),
            )
            await self._bulk("rain_next_hour", self._fmt(outlook["next_hour"], 1))
            await self._bulk("rain_next_2h", self._fmt(outlook["next_2h"], 1))
            await self._bulk(
                "rain_type",
                api.text(api.PRECIPITATION_TYPES, outlook["type"], self._lang),
            )
            await self._bulk("rain_forecast", summary)
            await self._bulk_state()
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_forecast(self):
        location = await self._ensure_location()
        data = await self._get_json(
            api.FORECAST_URL,
            {
                "parameters": ",".join(api.FORECAST_PARAMETERS),
                "lat_lon": self._latlon(location),
            },
        )
        timestamps, series = api.parse_timeseries(data)
        now = datetime.now(timezone.utc)
        days = api.forecast_days(timestamps, series, now, len(DAY_NAMES))
        hours = api.forecast_hours(timestamps, series, now, FORECAST_HOURS)
        await fhem.readingsBeginUpdate(self.hash)
        try:
            today = now.astimezone().date()
            for day in days:
                offset = (day["date"] - today).days
                prefix = f"fc_{DAY_NAMES[offset]}"
                await self._bulk(f"{prefix}_date", day["date"].isoformat())
                await self._bulk(f"{prefix}_temp_min", self._fmt(day["temp_min"], 1))
                await self._bulk(f"{prefix}_temp_max", self._fmt(day["temp_max"], 1))
                await self._bulk(f"{prefix}_rain", self._fmt(day["rain"], 1))
                await self._bulk(f"{prefix}_sunshine", self._fmt(day["sunshine"], 1))
                await self._bulk(f"{prefix}_radiation", self._fmt(day["radiation"], 2))
                await self._bulk(
                    f"{prefix}_wind_gust",
                    self._fmt(None if day["gust"] is None else day["gust"] * 3.6, 0),
                )
                await self._bulk(
                    f"{prefix}_weather",
                    api.text(api.SYMBOLS, day["symbol"], self._lang),
                )
            for idx, hour in enumerate(hours):
                prefix = f"fc_h{idx:02d}"
                await self._bulk(f"{prefix}_time", api.local_time(hour["time"], self._lang, now))
                await self._bulk(f"{prefix}_temp", self._fmt(hour["2t"], 1))
                await self._bulk(f"{prefix}_rain", self._fmt(hour["tp"], 1))
                await self._bulk(f"{prefix}_clouds", self._fmt(hour["tcc"], 0))
                await self._bulk(f"{prefix}_radiation", self._fmt(hour["ssrd"], 0))
                symbol = None if hour["sy"] is None else int(hour["sy"])
                await self._bulk(
                    f"{prefix}_weather", api.text(api.SYMBOLS, symbol, self._lang)
                )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_warnings(self):
        location = await self._ensure_location()
        status = await self._head_modified(f"{api.WARN_URL}/getWarnstatus")
        # only load the warnings when GeoSphere changed something
        if (
            status is not None
            and status == self._warn_status
            and time.time() - self._warn_loaded < WARNINGS_REFRESH
        ):
            return
        try:
            data = await self._get_json(
                f"{api.WARN_URL}/getWarningsForCoords",
                {
                    "lat": location["latitude"],
                    "lon": location["longitude"],
                    "lang": self._lang,
                },
            )
            municipality, warnings = api.parse_warnings(data)
        except api.OutsideAustria:
            self._warnings_unavailable = True
            await fhem.readingsSingleUpdateIfChanged(
                self.hash,
                "warnings",
                "nur in Österreich" if self._lang == "de" else "only in Austria",
                1,
            )
            return
        self._warn_status = status
        self._warn_loaded = time.time()
        await self._update_warning_readings(municipality, warnings)
        await self._update_notifications(warnings)

    async def _update_warning_readings(self, municipality, warnings):
        now = datetime.now(timezone.utc)
        level = max((w["level"] for w in warnings), default=0)
        self._state["warning"] = (
            api.warning_title(warnings[0], self._lang) if warnings else None
        )
        old = await fhem.ReadingsVal(self.hash["NAME"], "warning_count", "0")
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await self._bulk("municipality", municipality)
            await self._bulk("warning_count", str(len(warnings)))
            await self._bulk("warning_level", str(level))
            await self._bulk(
                "warning_color", api.text(api.WARNING_LEVELS, level, "en")
            )
            await self._bulk(
                "warnings",
                "; ".join(self._warning_line(w, now) for w in warnings)
                or ("keine" if self._lang == "de" else "none"),
            )
            for idx, warning in enumerate(warnings, start=1):
                prefix = f"warning_{idx}"
                await self._bulk(
                    f"{prefix}_type", api.text(api.WARNING_TYPES, warning["type"], self._lang)
                )
                await self._bulk(f"{prefix}_level", str(warning["level"]))
                await self._bulk(
                    f"{prefix}_start", api.local_time(warning["start"], self._lang, now)
                )
                await self._bulk(
                    f"{prefix}_end", api.local_time(warning["end"], self._lang, now)
                )
                await self._bulk(f"{prefix}_text", warning["text"] or "-")
            await self._bulk_state()
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
        # readings of warnings which are over
        try:
            old = int(old)
        except (TypeError, ValueError):
            old = 0
        for idx in range(len(warnings) + 1, old + 1):
            await fhem.CommandDeleteReading(
                self.hash, f"{self.hash['NAME']} warning_{idx}_.*"
            )

    def _warning_line(self, warning, now):
        start = api.local_time(warning["start"], self._lang, now)
        end = api.local_time(warning["end"], self._lang, now)
        return f"{api.warning_title(warning, self._lang)} {start}-{end}"

    async def _update_notifications(self, warnings):
        current = set()
        if self._published is None:
            # warnings which ended while fhempy didn't run
            keep = [f"warning_{w['id']}" for w in warnings]
            await notify.withdraw_others(
                self.hash, "warning_", keep if self._attr_notifications else []
            )
            self._published = set()
        if self._attr_notifications:
            now = datetime.now(timezone.utc)
            for warning in warnings:
                key = f"warning_{warning['id']}"
                current.add(key)
                period = (
                    f"{api.local_time(warning['start'], 'de', now)} - "
                    f"{api.local_time(warning['end'], 'de', now)}",
                    f"{api.local_time(warning['start'], 'en', now)} - "
                    f"{api.local_time(warning['end'], 'en', now)}",
                )
                details = "\n\n".join(
                    part
                    for part in (warning["impacts"], warning["recommendations"])
                    if part
                )
                place = (self._location or {}).get("name", "")
                await notify.publish(
                    self.hash,
                    key,
                    {
                        "DE": f"{api.warning_title(warning, 'de')}: {place}",
                        "EN": f"{api.warning_title(warning, 'en')}: {place}",
                    },
                    message={
                        "DE": f"{period[0]}. {warning['text']}".strip(),
                        "EN": f"{period[1]}. {warning['text']}".strip(),
                    },
                    level="warning" if warning["level"] >= 2 else "info",
                    details=details,
                    url="https://warnungen.geosphere.at",
                    revision=warning["revision"],
                )
        for key in self._published - current:
            await notify.withdraw(self.hash, key)
        self._published = current

    # --- state ---

    async def _bulk_state(self):
        parts = []
        temperature = self._state.get("temperature")
        if temperature is not None:
            parts.append(f"{temperature:.1f} °C")
        if self._state.get("rain"):
            parts.append(self._state["rain"])
        if self._state.get("warning"):
            parts.append(self._state["warning"])
        if parts:
            await self._bulk("state", ", ".join(parts))

    async def _set_state_text(self, template):
        await fhem.readingsSingleUpdate(
            self.hash, "state", template.format(self.hash["NAME"]), 1
        )

    @staticmethod
    def _fmt(value, digits):
        if value is None:
            return "-"
        if digits == 0:
            return str(round(value))
        return f"{value:.{digits}f}"

    async def _bulk(self, reading, value):
        await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)

    # --- set / get / attr ---

    async def set_location(self, hash, params):
        address = str(params.get("address", "")).strip()
        if not address:
            return "Usage: set <name> location <address>"
        await fhem.CommandAttr(hash, f"{hash['NAME']} location {address}")
        return ""

    async def set_station(self, hash, params):
        option = str(params.get("station", "")).strip()
        if option in ("", "auto"):
            await fhem.CommandDeleteAttr(hash, f"{hash['NAME']} station")
        else:
            await fhem.CommandAttr(
                hash, f"{hash['NAME']} station {api.option_station_id(option)}"
            )
        return ""

    async def set_update(self, hash, params):
        self._warn_status = None
        if await self._location_query():
            self._start_polls()
        return ""

    async def get_stations(self, hash, params):
        try:
            await self._ensure_station()
        except Exception as exc:
            return f"Weather stations not available: {utils.describe_exception(exc)}"
        lines = [
            f"{s['id']}  {s['name']}  {s['distance']:.1f} km"
            + (f"  {s['altitude']:.0f} m" if s.get("altitude") is not None else "")
            for s in self._nearby
        ]
        return "\n".join(lines)

    async def set_attr_location(self, hash):
        # new place: everything is looked up again
        self._location = None
        self._station = None
        self._nearby = []
        self._warnings_unavailable = False
        self._warn_status = None
        if await self._location_query():
            self._start_polls()

    def set_attr_station(self, hash):
        self._station = None
        if self._polls:
            self._polls["station"] = self._restart(
                "station", self.update_station, STATION_INTERVAL
            )

    def _restart(self, name, update, interval):
        task = self._polls.get(name)
        if task is not None:
            self.cancel_async_task(task)
        return self.poll(update, interval, key=name, message=f"Failed to load {name}")

    async def set_attr_language(self, hash):
        self._lang = self._attr_language or getattr(self, "_global_lang", "en")
        if self._polls:
            self._location = None
            self._warn_status = None
            self._start_polls()
