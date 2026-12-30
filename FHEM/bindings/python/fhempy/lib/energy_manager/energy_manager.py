"""Energy manager: runs devices when the sun shines or power is cheap.

It takes the values of any FHEM device (inverter, meter, battery, price),
looks ahead with a solar forecast and the prices, switches any FHEM device and
always tells why. The decisions are in engine.py, this module connects
them with FHEM: events in, set commands and readings out.
"""

import asyncio
import copy
import datetime
import functools
import json
import os
import re
import time
import uuid

import aiohttp

from .. import fhem, generic, utils
from ..core import catalog, geocoding, notify, page_answers
from ..dashboard import model as dashboard_model
from ..home_organizer.home_organizer import (
    decode,
    dumps,
    keep_reply,
    page_html,
    page_language,
    read_file,
    write_file,
)
from . import discover, engine, forecast, texts
from . import prices as price_tools
from .prices import SLOT

EVENT_DELAY = 1.0
# events of a meter come every second, one look every 10 s is enough
MIN_GAP = 10
MAX_GAP = 300
RELOAD_DELAY = 5
PLAN_INTERVAL = 300
READINGS_INTERVAL = 60
SAVE_INTERVAL = 900
RUN_HOURS = 2
PAUSE_HOURS = 24
DIARY_MAX = 60
DAYS_MAX = 400
IMPORT_DAYS = 14
# the first plan waits this long (s) for the forecast and the prices
FIRST_LOAD = 45
TIMEOUT = aiohttp.ClientTimeout(total=30)
UMLAUTS = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"}
)
MODES = (engine.AUTO, engine.ADVICE, engine.OFF)
OPTION_LIMITS = {
    "battery_first": (0, 100),
    "battery_kwh": (0, 1000),
    "reserve": (0, 5000),
    "max_grid": (0, 100000),
    "kwp": (0, 1000),
}
PRICE_LIMITS = {
    "price": (0, 5),
    "feed_in": (0, 5),
    "night_price": (0, 5),
    "vat": (0, 50),
    "surcharge": (0, 100),
}

SETS = {
    "mode": {
        "args": ["mode"],
        "options": ",".join(MODES),
        "help": "auto: switches the devices, advice: only tells what it would "
        "do, off: does nothing. Devices it switched on are switched off then.",
    },
    "run": {
        "args": ["device", "hours"],
        "params": {"hours": {"format": "float", "default": RUN_HOURS}},
        "help": f"Run a device now for some hours (default {RUN_HOURS}), sun or not.",
    },
    "pause": {
        "args": ["device", "hours"],
        "params": {"hours": {"format": "float", "default": PAUSE_HOURS}},
        "help": f"Keep a device off for some hours (default {PAUSE_HOURS}).",
    },
    "resume": {
        "args": ["device"],
        "help": "End run, pause and the break after switching by hand.",
    },
    "add": {
        "args": ["device", "mode", "hours", "until"],
        "params": {
            "mode": {"default": "sun"},
            "hours": {"default": ""},
            "until": {"default": ""},
        },
        "help": "Manage a FHEM device. sun: only with solar power, daily: "
        "some hours every day until a time, e.g. add PoolPump daily 4 20:00, "
        "hint: only tell the best time.",
    },
    "change": {
        "args": ["device", "option", "value"],
        "text": True,
        "help": "Change an option of a managed device, e.g. change PoolPump hours 5. "
        "All options are in the help.",
    },
    "remove": {"args": ["device"], "help": "Don't manage a device any more."},
    "rescan": {"help": "Read the FHEM devices and the forecast again."},
    "apply": {"args": ["data"], "help": "Changes of the page (used by the page)."},
}

GETS = {
    "status": {"args": [], "help": "Everything the page shows as JSON."},
    "best": {
        "args": ["hours", "power", "until"],
        "params": {
            "hours": {"format": "float"},
            "power": {"format": "float", "default": 1000},
            "until": {"default": ""},
        },
        "help": "Best time to start something: hours, power in W, latest end, "
        "e.g. get best 2 1200 20:00.",
    },
    "choices": {
        "args": [],
        "help": "Readings and devices which can be chosen, as JSON (used by the page).",
    },
    "page": {"args": [], "help": "The page (used by FHEMWEB)."},
    "reply": {"args": ["rid"], "help": "Result of a change (used by the page)."},
}


def make_id(name, used):
    """name of the readings: only letters, digits and _"""
    base = re.sub(r"\W+", "_", str(name).translate(UMLAUTS), flags=re.ASCII)
    base = base.strip("_") or "device"
    result, number = base, 2
    while result in used:
        result = f"{base}_{number}"
        number += 1
    return result


class energy_manager(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)
        self.config = {
            "mode": engine.AUTO,
            "confirmed": False,
            "sources": {},
            "price": {"kind": price_tools.FIXED, "price": 0, "feed_in": 0},
            "options": {},
            "location": None,
        }
        self.engine = engine.Engine()
        self.prices = price_tools.Prices(self.config["price"])
        self.solar = forecast.SolarModel()
        self.base = forecast.Hours()
        self.radiation = {}
        self.infos = {}
        self.sources = {}
        self.units = {}
        self.values = engine.Values()
        self.days = {}
        self.total = {"kwh": 0.0, "sun": 0.0, "cost": 0.0, "saved": 0.0}
        self.diary = []
        self.plans = {}
        self.language = "EN"
        self.place = None
        self._meter_time = 0.0
        self._kinds = {}
        self._power_readings = {}
        self._solar_hour = forecast.HourMean()
        self._base_hour = forecast.HourMean()
        self._replies = {}
        self._answers = page_answers.PageAnswers(self)
        self._listening = []
        # events while the devices are read again
        self._arrived = None
        self._started = 0.0
        self._loading = set()
        self._ready = False
        self._stopping = False
        self._lock = asyncio.Lock()
        self._handles = {}
        self._last = 0.0
        self._planned = 0.0
        self._replan = True
        self._published = 0.0
        self._saved = 0.0
        self._known_readings = set()
        self._told = {}

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        self._stopping = False
        await super().Define(hash, args, argsh)
        await self.set_set_config(SETS)
        await self.set_get_config(GETS)
        await self.set_attr_config(
            {
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language, default from attr global language.",
                }
            }
        )
        await self.set_icon("measure_photovoltaic_inst")
        self.create_async_task(self.start())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        for handle in self._handles.values():
            handle.cancel()
        self._handles.clear()
        if self._ready:
            await self.save()
        for name in self._listening:
            fhem.unregister_event_listener(name, self.handle_event)
            fhem.unregister_event_listener(name, self.handle_global)
        await super().Undefine(hash)

    @classmethod
    async def Delete(cls, hash):
        await notify.withdraw_all(hash)

        def remove():
            try:
                os.remove(cls.path_of(hash["NAME"]))
            except FileNotFoundError:
                pass

        await utils.run_blocking(functools.partial(remove))

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        return page_html(self.hash["NAME"], "fhempyEnergy", "energy_manager.js")

    def get_page(self, hash, params):
        return self.page()

    # --- storage ------------------------------------------------------------

    @staticmethod
    def path_of(name):
        return os.path.join(os.getcwd(), ".fhempy", "energy_manager", f"{name}.json")

    def load(self, data):
        for key, value in (data.get("config") or {}).items():
            if key in self.config and isinstance(value, type(self.config[key]) | dict):
                self.config[key] = value
        states = data.get("states") or {}
        self.engine.consumers = []
        for entry in data.get("devices") or []:
            settings = engine.Settings.load(entry)
            self.engine.consumers.append(
                engine.Consumer(settings, states.get(settings.id))
            )
        self.solar = forecast.SolarModel(data.get("solar"))
        self.base = forecast.Hours(data.get("base"))
        self.days = data.get("days") or {}
        self.total.update(data.get("total") or {})
        self.diary = data.get("diary") or []
        self.use_config()

    def dump(self):
        return {
            "config": self.config,
            "devices": [c.settings.dump() for c in self.engine.consumers],
            "states": {c.settings.id: c.dump() for c in self.engine.consumers},
            "solar": self.solar.dump(),
            "base": self.base.dump(),
            "days": self.days,
            "total": self.total,
            "diary": self.diary,
        }

    async def save(self):
        self._saved = time.time()
        text = json.dumps(self.dump(), ensure_ascii=False, indent=1)
        await utils.run_blocking(
            functools.partial(write_file, self.path_of(self.hash["NAME"]), text)
        )

    def use_config(self):
        options = self.config["options"]
        names = ("battery_first", "battery_kwh", "reserve", "max_grid")
        self.engine.options = engine.Options(
            **{n: options[n] for n in names if n in options}
        )
        old = self.prices
        self.prices = price_tools.Prices(self.config["price"])
        if old.config == self.prices.config:
            self.prices.known, self.prices.current = old.known, old.current
        self._replan = True

    # --- start, devices, events ---------------------------------------------

    async def start(self):
        data = await utils.run_blocking(
            functools.partial(read_file, self.path_of(self.hash["NAME"]), self.logger)
        )
        self.load(data)
        self._ready = True
        self._started = time.time()
        self._loading = {"forecast", "market"}
        await self.reload()
        self.poll(
            functools.partial(self.first_load, "forecast", self.update_forecast),
            10800,
            key="forecast",
            errors=self._errors,
            message="Failed to load the solar forecast",
        )
        self.poll(
            functools.partial(self.first_load, "market", self.update_market),
            1800,
            key="market",
            errors=self._errors,
            message="Failed to load the electricity prices",
        )

    async def first_load(self, key, func):
        """the first plan waits for the forecast and the prices: without them
        the car would start at full power for some minutes"""
        try:
            await func()
        finally:
            if key in self._loading:
                self._loading.discard(key)
                self._replan = True
                self.request_evaluation()

    def later(self, key, delay, func):
        """runs func in delay seconds, a second call replaces the first"""
        if self._stopping:
            return
        old = self._handles.pop(key, None)
        if old is not None:
            old.cancel()

        def run():
            self._handles.pop(key, None)
            self.create_async_task(func())

        self._handles[key] = asyncio.get_running_loop().call_later(delay, run)

    def set_attr_language(self, hash):
        if self._ready:
            self.later("reload", 0.5, self.reload)

    async def reload(self):
        """reads the devices and listens to the ones which are used"""
        self.language = await page_language(
            self.hash, getattr(self, "_attr_language", "")
        )
        infos = await catalog.devices(self.hash)
        if not infos:
            self.later("reload", 60, self.reload)
            return
        sources = discover.automatic(infos)
        for role, source in self.config["sources"].items():
            if source:
                sources[role] = source
            else:
                sources.pop(role, None)
        self.sources = sources
        price = self.config["price"]
        if (
            "price" in sources
            and not self.config["confirmed"]
            and not price.get("price")
        ):
            # e.g. Tibber: nothing to enter
            price["kind"] = price_tools.DEVICE
            self.use_config()
        self.units = {
            role: discover.Unit(source.get("unit")) for role, source in sources.items()
        }
        names = {s["device"] for s in sources.values()}
        for consumer in self.engine.consumers:
            names.update(self.devices_of(consumer.settings))
        # the values of the catalog can be minutes old: listen first, then read
        # these devices again
        self._arrived = {}
        await self.listen(sorted(names & set(infos)))
        catalog.get().invalidate(names & set(infos))
        infos = await catalog.devices(self.hash) or infos
        # the entries of the catalog belong to all modules
        self.infos = {
            n: {
                **infos[n],
                "readings": {
                    **(infos[n].get("readings") or {}),
                    **self._arrived.get(n, {}),
                },
            }
            for n in names
            if n in infos
        }
        self._arrived = None
        self._kinds, self._power_readings = {}, {}
        for consumer in self.engine.consumers:
            self.prepare(consumer)
        await self.update_device_prices()
        self._meter_time = time.time()
        self._replan = True
        await self.evaluate()

    @staticmethod
    def devices_of(settings):
        names = {settings.device} if settings.device else set()
        for text in (settings.only_if, settings.done_if):
            condition = discover.parse_condition(text)
            if condition:
                names.add(condition[0])
        return names

    def prepare(self, consumer):
        settings = consumer.settings
        info = self.infos.get(settings.device)
        if info is None:
            self._kinds[settings.id] = discover.consumer_kind(
                {"NAME": settings.name, "readings": {}}
            )
            return
        kind = discover.consumer_kind(info)
        self._kinds[settings.id] = kind
        reading = discover.power_reading(info)
        if reading:
            unit = discover.Unit("" if kind == "car" else "W")
            self._power_readings[settings.id] = (reading, unit)
        on = discover.is_on(info, settings)
        if on is None:
            # it doesn't tell its state: as the manager left it
            on = consumer.owned
        self.engine.switched(consumer, on, time.time())
        self.measure(consumer)

    async def listen(self, names):
        for name in self._listening:
            fhem.unregister_event_listener(name, self.handle_event)
            fhem.unregister_event_listener(name, self.handle_global)
        for name in names:
            fhem.register_event_listener(name, self.handle_event)
        fhem.register_event_listener("global", self.handle_global)
        self._listening = names + ["global"]
        await fhem.setEventDevices(self.hash, self._listening)

    def handle_global(self, device, reading, value):
        words = str(value).split(" ")
        if words[0] == "RENAMED" and len(words) > 2:
            self.rename(words[1], words[2])
        if words[0] in ("DEFINED", "DELETED", "RENAMED"):
            if len(words) > 1 and (words[1] in self.infos or words[0] != "DELETED"):
                self.later("reload", RELOAD_DELAY, self.reload)

    def rename(self, old, new):
        for source in self.config["sources"].values():
            if source and source.get("device") == old:
                source["device"] = new
        for consumer in self.engine.consumers:
            settings = consumer.settings
            if settings.device == old:
                settings.device = new
            for key in ("only_if", "done_if"):
                text = getattr(settings, key)
                if text.startswith(old + ":"):
                    setattr(settings, key, new + text[len(old) :])

    def handle_event(self, device, reading, value):
        if self._arrived is not None:
            self._arrived.setdefault(device, {})[reading] = value
        info = self.infos.get(device)
        if info is None:
            return
        info["readings"][reading] = value
        now = time.time()
        for role in ("grid", "export", "load"):
            source = self.sources.get(role)
            if source and (source["device"], source["reading"]) == (device, reading):
                self._meter_time = now
        price = self.sources.get("price")
        if price and price["device"] == device:
            if price_tools.DAY_READING.fullmatch(reading):
                self.later("prices", RELOAD_DELAY, self.update_device_prices)
        for consumer in self.engine.consumers:
            if consumer.settings.device == device:
                self.consumer_event(consumer, info, now)
        self.request_evaluation()

    def consumer_event(self, consumer, info, now):
        # the power first: switched() keeps the one from before
        on = discover.is_on(info, consumer.settings)
        result = self.engine.switched(consumer, on, now)
        self.measure(consumer)
        if result == "manual":
            self._replan = True
            self.note(consumer, now, on, "manual", consumer.hold)
        elif result == "own":
            self._replan = True

    def measure(self, consumer):
        entry = self._power_readings.get(consumer.settings.id)
        if entry is None:
            consumer.measured = None
            return
        reading, unit = entry
        info = self.infos.get(consumer.settings.device) or {}
        consumer.measured = unit.watt(info.get("readings", {}).get(reading), "kW")

    def request_evaluation(self, delay=EVENT_DELAY):
        if not self._ready or "event" in self._handles:
            return
        wait = max(delay, self._last + MIN_GAP - time.time())
        self.later("event", wait, self.evaluate)

    # --- values -------------------------------------------------------------

    def source_value(self, role):
        source = self.sources.get(role)
        if not source:
            return None
        info = self.infos.get(source["device"]) or {}
        value = (info.get("readings") or {}).get(source["reading"])
        if role in ("soc", "price"):
            return dashboard_model.kinds.number(value)
        watt = self.units[role].watt(value)
        if watt is None:
            return None
        return -watt if source.get("invert") else watt

    def read_values(self):
        grid, export = self.source_value("grid"), self.source_value("export")
        if export is not None:
            grid = (grid or 0) - abs(export)
        self.values = engine.Values(
            solar=self.source_value("solar"),
            grid=grid,
            load=self.source_value("load"),
            battery=self.source_value("battery"),
            soc=self.source_value("soc"),
            time=self._meter_time,
        ).complete()
        if self.values.solar is not None:
            # inverters need a few watts at night
            self.values.solar = max(0.0, self.values.solar)
        price = self.source_value("price")
        self.prices.current = None if price is None else price_tools.euro(price)

    async def update_device_prices(self):
        """prices of the hours from the readings today_* and tomorrow_*"""
        source = self.sources.get("price")
        if self.config["price"].get("kind") != price_tools.DEVICE or not source:
            return
        cmd = (
            "my %r; my $h = $defs{" + fhem.perlString(source["device"]) + "};"
            " my $rd = $h ? $h->{READINGS} : {};"
            " foreach my $n (grep { /^(today|tomorrow)_\\d{4}$/ } keys %{$rd // {}}) {"
            " $r{$n} = [$rd->{$n}{VAL}, $rd->{$n}{TIME}] } to_json(\\%r)"
        )
        try:
            data = json.loads(await fhem.sendCommandHash(self.hash, cmd))
            self.prices.set_known(
                price_tools.from_readings(
                    data, datetime.date.fromtimestamp(time.time())
                )
            )
        except (TypeError, ValueError):
            self.logger.debug("No prices of the hours")
        self._replan = True
        self.request_evaluation()

    async def get_json(self, url, params):
        async with aiohttp.ClientSession(trust_env=True, timeout=TIMEOUT) as session:
            async with session.get(url, params=params) as response:
                response.raise_for_status()
                return await response.json(content_type=None)

    async def update_market(self):
        config = self.config["price"]
        if config.get("kind") != price_tools.MARKET:
            return
        now = time.time()
        left = self.prices.missing_from(now) - now
        # tomorrow is published at about 13:00
        if left > 86400 or (left > 3600 and time.localtime(now).tm_hour < 13):
            return
        zone = config.get("zone")
        if zone not in price_tools.ZONES:
            zone = price_tools.ZONES[0]
        today = datetime.date.fromtimestamp(time.time())
        data = await self.get_json(
            price_tools.MARKET_URL,
            {
                "bzn": zone,
                "start": today.isoformat(),
                "end": (today + datetime.timedelta(days=1)).isoformat(),
            },
        )
        known = price_tools.from_market(
            data, config.get("vat", 20), config.get("surcharge", 0)
        )
        if known:
            self.prices.set_known(known)
            self._replan = True
            self.request_evaluation()

    async def location(self):
        """{latitude, longitude, name}: chosen on the page or of FHEM"""
        if self.config["location"]:
            return self.config["location"]
        result = await fhem.sendCommandHash(
            self.hash,
            "AttrVal('global','latitude','').','.AttrVal('global','longitude','')",
        )
        place = geocoding.parse_coordinates(result)
        if place is None:
            return None
        return {"latitude": place[0], "longitude": place[1], "name": "FHEM"}

    async def update_forecast(self):
        self.place = await self.location()
        if self.place is None or "solar" not in self.sources:
            return
        timeline = None if self.solar.learned else self.timeline_device()
        data = await self.get_json(
            forecast.URL,
            forecast.request_params(
                self.place["latitude"],
                self.place["longitude"],
                IMPORT_DAYS if timeline else 0,
            ),
        )
        self.radiation = forecast.parse(data)
        if timeline:
            await self.learn_from_timeline(timeline)
        # only today and tomorrow are needed from now on
        first = time.time() - 86400
        self.radiation = {t: v for t, v in self.radiation.items() if t >= first}
        self._replan = True
        self.request_evaluation()

    @staticmethod
    def timeline_device():
        from ..fhem_pythonbinding import loadedModuleInstances

        for instance in list(loadedModuleInstances.values()):
            if hasattr(instance, "hourly_values"):
                return instance
        return None

    async def learn_from_timeline(self, timeline):
        """the production of the last days: the forecast is good right from
        the start instead of after some days"""
        source = self.sources["solar"]
        now = time.time()
        end = int(now // 3600 * 3600)
        start = end - IMPORT_DAYS * 86400
        key = (source["device"], source["reading"])
        try:
            series = await timeline.hourly_values([key], start, end)
        except Exception:
            self.logger.exception("Failed to read the production of the timeline")
            return
        rows = (series or {}).get(key) or {"rows": []}
        if len(rows["rows"]) < 6:
            return
        factor = 1000 if self.units["solar"].unit == "kW" else 1
        watts = dashboard_model.hourly_watts(rows, start, end, now, factor)
        first = min(row[0] for row in rows["rows"])
        for hour, (watt, _) in sorted(watts.items()):
            if hour >= first:
                watt = -watt if source.get("invert") else watt
                self.solar.learn(hour, watt, self.radiation.get(hour))
        self.logger.info(f"Learned the solar system from {self.solar.days} days")

    # --- decide and switch --------------------------------------------------

    @property
    def active(self):
        return self.config["mode"] != engine.OFF

    async def evaluate(self):
        async with self._lock:
            if self._stopping:
                return
            now = time.time()
            self.read_values()
            self.account(now)
            self.check_conditions(now)
            self.engine.update_budget(self.values, now)
            slot = price_tools.slot_start(now)
            if self._loading and now - self._started < FIRST_LOAD:
                pass
            elif (
                self._replan
                or now - self._planned >= PLAN_INTERVAL
                or slot != price_tools.slot_start(self._planned)
            ):
                await self.plan(now)
            switched = False
            if self.active:
                price = self.prices.at(now, now)
                for action in self.engine.step(now, price, self.config["mode"]):
                    await self.perform(action, now)
                    switched = True
            await self.tell(now)
            if switched or now - self._published >= READINGS_INTERVAL:
                await self.publish(now)
            if switched or now - self._saved >= SAVE_INTERVAL:
                await self.save()
            self.later("timer", self.next_look(now), self.evaluate)

    def account(self, now):
        """energy, costs and what is learned since the last look"""
        seconds = min(now - self._last, MAX_GAP * 2) if self._last else 0
        self._last = now
        if seconds <= 0:
            return
        values = self.values
        price = self.prices.at(now, now)
        average = self.prices.average(now)
        price = average if price is None else price
        entry = self.days.setdefault(
            datetime.date.fromtimestamp(now).isoformat(),
            {"kwh": 0.0, "sun": 0.0, "cost": 0.0, "saved": 0.0},
        )
        while len(self.days) > DAYS_MAX:
            del self.days[min(self.days)]
        managed = 0.0
        for consumer, kwh, sun in self.engine.account(seconds, values):
            bought = kwh - sun
            feed_in = self.prices.feed_in
            managed += consumer.power
            added = {
                "kwh": kwh,
                "sun": sun,
                "cost": bought * price + sun * feed_in,
                # compared with power of the grid at the average price
                "saved": sun * (average - feed_in) + bought * (average - price),
            }
            for key, value in added.items():
                entry[key] = round(entry[key] + value, 5)
                self.total[key] = round(self.total[key] + value, 5)
        done = self._solar_hour.add(now, seconds, values.solar)
        if done:
            self.solar.learn(done[0], done[1], self.radiation.get(done[0]))
        base = None if values.load is None else max(0.0, values.load - managed)
        done = self._base_hour.add(now, seconds, base)
        if done:
            self.base.add(forecast.hour_of(done[0]), done[1])

    def check_conditions(self, now):
        for consumer in self.engine.consumers:
            s = consumer.settings
            consumer.allowed = (
                not s.only_if or discover.check_condition(s.only_if, self.infos) is True
            )
            consumer.reached = bool(
                s.done_if and discover.check_condition(s.done_if, self.infos)
            )
            if consumer.new_cycle(now):
                self._replan = True

    def solar_slots(self, now, count=engine.HORIZON):
        if "solar" not in self.sources:
            return None
        return self.solar.slots(
            now, count, self.radiation, self.config["options"].get("kwp") or 0
        )

    def base_slots(self, now, count=engine.HORIZON):
        """expected need of the house without the managed devices"""
        current = 300.0
        if self.values.load is not None:
            running = sum(
                c.power for c in self.engine.consumers if self.engine.controls(c)
            )
            current = max(0.0, self.values.load - running)
        fallback = self.base.mean() or current
        start = price_tools.slot_start(now)
        result = []
        for index in range(count):
            value = self.base.get(forecast.hour_of(start + index * SLOT))
            result.append(fallback if value is None else value)
        return result

    def surplus(self, now):
        return engine.surplus_forecast(
            self.solar_slots(now),
            self.base_slots(now),
            now,
            self.engine.options,
            self.values.soc,
            self.engine.budget,
        )

    async def plan(self, now):
        self._planned = now
        self._replan = False
        # the day change and the new prices of the device
        items = [engine.plan_input(c, now) for c in self.engine.consumers]
        prices, _ = self.prices.slots(now, engine.HORIZON)
        self.plans = await utils.run_blocking(
            functools.partial(
                engine.build_plans,
                items,
                self.surplus(now),
                prices,
                self.prices.feed_in,
                price_tools.slot_start(now),
            )
        )
        for consumer in self.engine.consumers:
            plan = self.plans.get(consumer.settings.id) or {}
            consumer.plan = plan.get("slots", [])

    async def perform(self, action, now):
        consumer = action.consumer
        settings = consumer.settings
        info = self.infos.get(settings.device)
        if info is None:
            return
        commands = []
        if action.level is not None and action.on is not False:
            commands.append(f"{settings.level_cmd} {action.level}")
        if action.on and settings.on_cmd:
            commands.append(settings.on_cmd)
        elif action.on is False:
            commands.append(settings.off_cmd or f"{settings.level_cmd} 0")
        silent = discover.is_on(info, settings) is None
        failed = False
        for command in commands:
            if not await self.send_set(f"{settings.device} {command}"):
                failed = True
        if action.on is None:
            return
        if consumer.tries <= 1:
            self.note(consumer, now, action.on, *consumer.reason)
        self._replan = True
        if silent and not failed:
            # it never tells its state
            self.engine.switched(consumer, action.on, now)

    async def send_set(self, definition):
        self.logger.info(f"set {definition}")
        error = await fhem.run_command(
            self.hash, f"CommandSet(undef, {fhem.perlString(definition)}) // ''"
        )
        if error:
            self.logger.error(f"set {definition} failed: {error}")
            await fhem.readingsSingleUpdate(
                self.hash, "last_error", f"set {definition}: {error}", 1
            )
            return False
        return True

    def next_look(self, now):
        """seconds until something is due without an event"""
        moments = [now + MAX_GAP, price_tools.slot_start(now) + SLOT + 1]
        for c in self.engine.consumers:
            if c.good_since:
                moments.append(c.good_since + engine.ON_DELAY)
            if c.bad_since:
                moments.append(c.bad_since + engine.OFF_DELAY)
            if c.hold:
                moments.append(c.hold["until"])
            if c.expected is not None:
                moments.append(c.sent + engine.CONFIRM_TIME)
            if c.changed:
                wait = c.settings.min_on if c.on else c.settings.min_off
                moments.append(c.changed + wait * 60)
        return max(MIN_GAP, min(m for m in moments if m > now) - now + 0.5)

    # --- texts --------------------------------------------------------------

    def explain(self, consumer, now, lang=None):
        """(state for the page, text)"""
        lang = lang or self.language
        code, info = consumer.reason
        settings = consumer.settings
        if settings.device and settings.device not in self.infos:
            return "problem", texts.reason("missing", {}, now, lang)
        if not self.active and settings.mode != engine.HINT:
            return "off", texts.reason("disabled", {}, now, lang)
        if consumer.unreachable:
            return "problem", texts.reason("unreachable", {}, now, lang)
        plan = self.plans.get(settings.id) or {}
        code, info = self.detail(consumer, code, info, plan, now)
        text = texts.reason(code, info, now, lang)
        if consumer.on:
            state = "running"
            if consumer.idle:
                text += texts.reason("idle", {}, now, lang)
        elif code in ("sun", "price", "started") or code.startswith("plan"):
            state = "waiting"
            if self.config["mode"] == engine.ADVICE:
                state = "advice"
                text = texts.reason("would", {}, now, lang) + text
        elif code in ("done", "reached"):
            state = "done"
        elif code in ("paused", "manual", "disabled"):
            state = "paused"
        elif code.startswith("hint"):
            state = "hint"
        else:
            state = "waiting"
        return state, text

    def detail(self, consumer, code, info, plan, now):
        """why the plan chose this time"""
        varies = self.prices.varies()
        if code in ("plan", "waiting"):
            if plan.get("sun", 0) >= 0.5:
                return code + "_sun", info
            if code == "plan" and plan.get("forced"):
                return "plan_forced", info
            if varies:
                return code + "_cheap", info
        if code == "no_sun":
            upcoming = [s for s, _ in consumer.plan if s > now]
            if upcoming:
                return "no_sun_next", {**info, "at": upcoming[0]}
        return code, info

    def note(self, consumer, now, on, code, info):
        """a line in the diary"""
        plan = self.plans.get(consumer.settings.id) or {}
        code, info = self.detail(consumer, code, dict(info or {}), plan, now)
        self.diary.append(
            {
                "t": round(now),
                "name": consumer.settings.name,
                "on": bool(on),
                "code": code,
                "info": {
                    k: round(v, 1) if isinstance(v, float) else v
                    for k, v in info.items()
                    if k in ("at", "until", "watt", "need", "ct")
                },
            }
        )
        self.diary = self.diary[-DIARY_MAX:]

    def state_text(self):
        lang = self.language
        if not self.active:
            return texts.pick(texts.STATES, "off", lang)
        if not self.sources and not self.engine.consumers:
            return texts.pick(texts.STATES, "setup", lang)
        grid = self.values.grid
        if grid is None:
            if "grid" in self.sources or "load" in self.sources:
                text = texts.pick(texts.STATES, "no_values", lang)
            else:
                price = self.prices.at(time.time(), time.time())
                price = self.prices.fixed if price is None else price
                text = texts.pick(texts.STATES, "price", lang).format(
                    ct=texts.decimal(price * 100, 1, lang)
                )
        elif abs(grid) < 50:
            text = texts.pick(texts.STATES, "balanced", lang)
        else:
            key = "surplus" if grid < 0 else "buying"
            text = texts.pick(texts.STATES, key, lang).format(
                watt=texts.watt(abs(grid), lang)
            )
        if self.config["mode"] == engine.ADVICE:
            text = f"{texts.pick(texts.STATES, 'advice', lang)}: {text}"
        names = [
            c.settings.name for c in self.engine.consumers if self.engine.controls(c)
        ]
        if names:
            text += texts.pick(texts.STATES, "running", lang).format(
                names=", ".join(names)
            )
        return text

    async def tell(self, now):
        """notifications: a device doesn't react, now is the best time"""
        for consumer in self.engine.consumers:
            s = consumer.settings
            key = "unreachable_" + s.id
            if consumer.unreachable:
                if not self._told.get(key):
                    self._told[key] = True
                    await notify.publish(
                        self.hash,
                        key,
                        texts.both("unreachable", name=s.name),
                        texts.both("unreachable_text", name=s.name),
                        level="warning",
                        revision=str(round(now)),
                    )
            else:
                self._told.pop(key, None)
                await notify.resolved(self.hash, key)
            if s.mode == engine.HINT:
                await self.tell_hint(consumer, now)

    async def tell_hint(self, consumer, now):
        s = consumer.settings
        key = "hint_" + s.id
        today = datetime.date.fromtimestamp(now).isoformat()
        plan = self.plans.get(s.id) or {}
        # without sun and with one price every time is as good as another
        useful = plan.get("sun", 0) >= 0.5 or self.prices.varies()
        if s.notify and s.enabled and useful and consumer.reason[0] == "hint_now":
            if self._told.get(key) != today:
                self._told[key] = today
                share = round(plan.get("sun", 0) * 100)
                message = (
                    texts.both("hint_text", share=share)
                    if share >= 50
                    else texts.both("hint_cheap")
                )
                await notify.publish(
                    self.hash,
                    key,
                    texts.both("hint", name=s.name),
                    message,
                    revision=today,
                )
        elif consumer.reason[0] != "hint_now":
            await notify.resolved(self.hash, key)

    # --- readings -----------------------------------------------------------

    def readings(self, now):
        values = self.values
        today = datetime.date.fromtimestamp(now)
        day = self.days.get(today.isoformat()) or {}
        kwp = self.config["options"].get("kwp") or 0

        def rounded(value):
            return None if value is None else round(value)

        result = {
            "mode": self.config["mode"],
            "solar_power": rounded(values.solar),
            "grid_power": rounded(values.grid),
            "load_power": rounded(values.load),
            "battery_power": rounded(values.battery),
            "battery_soc": rounded(values.soc),
            "surplus": None
            if self.engine.budget is None
            else rounded(self.engine.budget),
            "forecast_today": self.solar.day_kwh(today, self.radiation, kwp),
            "forecast_tomorrow": self.solar.day_kwh(
                today + datetime.timedelta(days=1), self.radiation, kwp
            ),
            "energy_today": round(day.get("kwh", 0), 2),
            "solar_energy_today": round(day.get("sun", 0), 2),
            "saved_today": round(day.get("saved", 0), 2),
            "saved_total": round(self.total["saved"], 2),
            "running": ",".join(
                c.settings.id for c in self.engine.consumers if self.engine.controls(c)
            )
            or "none",
        }
        price = self.prices.at(now, now)
        if price is not None:
            result["price"] = round(price, 4)
        for consumer in self.engine.consumers:
            key = consumer.settings.id
            state, text = self.explain(consumer, now)
            upcoming = [s for s, _ in consumer.plan if s > now]
            result[f"{key}_state"] = state
            result[f"{key}_reason"] = text
            result[f"{key}_next_start"] = (
                datetime.datetime.fromtimestamp(upcoming[0]).strftime("%Y-%m-%d %H:%M")
                if upcoming
                else "none"
            )
            if consumer.settings.mode != engine.HINT:
                result[f"{key}_hours_today"] = round(consumer.ran / 3600, 1)
                result[f"{key}_energy_today"] = round(consumer.energy, 2)
        result["state"] = self.state_text()
        return {k: v for k, v in result.items() if v is not None}

    async def publish(self, now):
        self._published = now
        readings = self.readings(now)
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for name, value in readings.items():
                await fhem.readingsBulkUpdateIfChanged(self.hash, name, value)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    # --- page ---------------------------------------------------------------

    def source_view(self):
        result = {}
        for role, source in self.sources.items():
            info = self.infos.get(source["device"])
            raw = (info or {}).get("readings", {}).get(source["reading"])
            result[role] = {
                **source,
                "alias": discover.alias(info) if info else source["device"],
                "raw": None if raw is None else str(raw)[:20],
                "value": self.source_value(role),
                "automatic": not self.config["sources"].get(role),
            }
        return result

    def consumer_view(self, consumer, now):
        settings = consumer.settings
        state, text = self.explain(consumer, now)
        plan = self.plans.get(settings.id) or {}
        return {
            **settings.dump(),
            "kind": self._kinds.get(settings.id, ""),
            "state": state,
            "text": text,
            "on": bool(consumer.on),
            "owned": consumer.owned,
            "watt": round(consumer.power),
            "measured": settings.id in self._power_readings,
            "nominal": round(consumer.nominal),
            "learned": round(consumer.learned),
            "ran": round(consumer.ran),
            "energy": round(consumer.energy, 2),
            "goal": round(consumer.goal_seconds())
            if settings.mode == engine.DAILY
            else 0,
            "hold": consumer.hold,
            "plan": consumer.plan,
            "sun": round(plan.get("sun", 0) * 100),
            "cost": round(plan.get("cost", 0), 2),
        }

    def savings(self, now):
        today = datetime.date.fromtimestamp(now)
        empty = {"kwh": 0, "sun": 0, "cost": 0, "saved": 0}
        days = []
        for back in range(29, -1, -1):
            day = (today - datetime.timedelta(days=back)).isoformat()
            entry = self.days.get(day) or empty
            days.append({"day": day, **{k: round(entry[k], 2) for k in empty}})
        month = {k: round(sum(d[k] for d in days), 2) for k in empty}
        return {
            "today": days[-1],
            "month": month,
            "total": {k: round(v, 2) for k, v in self.total.items()},
            "days": days,
        }

    def status(self):
        now = time.time()
        values = self.values
        prices, known = self.prices.slots(now, engine.HORIZON)
        solar = self.solar_slots(now)
        today = datetime.date.fromtimestamp(now)
        kwp = self.config["options"].get("kwp") or 0
        options = {
            "battery_first": self.engine.options.battery_first,
            "battery_kwh": self.engine.options.battery_kwh,
            "reserve": self.engine.options.reserve,
            "max_grid": self.engine.options.max_grid,
            "kwp": kwp,
        }
        return {
            "lang": self.language,
            "ready": self._last > 0,
            "time": round(now),
            "mode": self.config["mode"],
            "confirmed": self.config["confirmed"],
            "state": self.state_text(),
            "values": {
                "solar": values.solar,
                "grid": values.grid,
                "load": values.load,
                "battery": values.battery,
                "soc": values.soc,
                "price": self.prices.at(now, now),
            },
            "sources": self.source_view(),
            "off": [r for r, s in self.config["sources"].items() if not s],
            "price": {**self.config["price"], "varies": self.prices.varies()},
            "zones": price_tools.ZONES,
            "options": options,
            "place": (self.place or {}).get("name"),
            "forecast": {
                "today": self.solar.day_kwh(today, self.radiation, kwp),
                "tomorrow": self.solar.day_kwh(
                    today + datetime.timedelta(days=1), self.radiation, kwp
                ),
                "days": self.solar.days,
            },
            "devices": [self.consumer_view(c, now) for c in self.engine.consumers],
            "chart": {
                "start": price_tools.slot_start(now),
                "solar": solar,
                "price": [round(p * 100, 2) for p in prices],
                "known": sum(known) if all(known[: sum(known)]) else len(known),
            },
            "savings": self.savings(now),
            "diary": [
                {
                    "t": d["t"],
                    "name": d["name"],
                    "on": d["on"],
                    "text": texts.reason(d["code"], d["info"], d["t"], self.language),
                }
                for d in reversed(self.diary[-30:])
            ],
        }

    async def get_status(self, hash, params):
        return dumps(self.status())

    async def get_choices(self, hash, params):
        return await self._answers.get("choices", self.build_choices)

    async def build_choices(self):
        infos = await catalog.devices(self.hash)
        used = {c.settings.device for c in self.engine.consumers}
        return dumps(
            {
                "sources": {
                    role: discover.candidates(role, infos) for role in discover.ROLES
                },
                "devices": discover.consumers(infos, used),
            }
        )

    async def get_best(self, hash, params):
        now = time.time()
        hours = params["hours"]
        if not 0 < hours <= 24:
            return "hours has to be more than 0 and not more than 24"
        until = params["until"]
        if until and price_tools.clock_minutes(until) is None:
            return "until has to be a time like 07:00"
        settings = engine.Settings(
            id="best",
            name="best",
            mode=engine.HINT,
            hours=hours,
            power=max(1, params["power"]),
            until=until,
        )
        item = engine.plan_input(engine.Consumer(settings), now)
        prices, _ = self.prices.slots(now, engine.HORIZON)
        plan = engine.plan_one(
            item,
            self.surplus(now),
            prices,
            self.prices.feed_in,
            price_tools.slot_start(now),
        )
        if not plan["slots"]:
            return "No suitable time found"
        start, end = max(now, plan["slots"][0][0]), plan["slots"][0][1]
        return dumps(
            {
                "start": datetime.datetime.fromtimestamp(start).strftime(
                    "%Y-%m-%d %H:%M"
                ),
                "end": datetime.datetime.fromtimestamp(end).strftime("%Y-%m-%d %H:%M"),
                "sun": round(plan["sun"] * 100),
                "cost": round(plan["cost"], 2),
            }
        )

    # --- changes ------------------------------------------------------------

    def find(self, name):
        consumer = self.engine.get(str(name))
        if consumer is None:
            raise ValueError(f"{name} is not managed, see set add")
        return consumer

    async def set_mode(self, hash, params):
        return await self.change("mode", {"mode": params["mode"]})

    async def set_run(self, hash, params):
        data = {"id": params["device"], "hours": params["hours"]}
        return await self.change("run", data)

    async def set_pause(self, hash, params):
        data = {"id": params["device"], "hours": params["hours"]}
        return await self.change("pause", data)

    async def set_resume(self, hash, params):
        return await self.change("resume", {"id": params["device"]})

    async def set_add(self, hash, params):
        return await self.change("add", {"settings": params})

    async def set_change(self, hash, params):
        settings = {params["option"]: params.get("value", "")}
        if params["option"] not in engine.Settings.__dataclass_fields__:
            return "Unknown option, choose one of " + ", ".join(
                n for n in engine.Settings.__dataclass_fields__ if n != "id"
            )
        return await self.change("edit", {"id": params["device"], "settings": settings})

    async def set_remove(self, hash, params):
        return await self.change("remove", {"id": params["device"]})

    async def set_rescan(self, hash, params):
        catalog.get().invalidate()
        self.create_async_task(self.rescan())

    async def rescan(self):
        await self.reload()
        try:
            await self.update_forecast()
            await self.update_market()
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as exc:
            self.logger.warning(f"No forecast: {utils.describe_exception(exc)}")

    async def change(self, action, data):
        """one change, the text of the error or None"""
        handler = {
            "mode": self.change_mode,
            "run": self.change_run,
            "pause": self.change_pause,
            "resume": self.change_resume,
            "add": self.change_add,
            "edit": self.change_edit,
            "remove": self.change_remove,
            "order": self.change_order,
            "house": self.change_house,
            "confirm": self.change_confirm,
        }.get(action)
        if handler is None:
            return f"unknown action {action}"
        if not self._ready:
            return "The energy manager is still starting"
        try:
            await handler(data)
        except (ValueError, geocoding.GeocodingError, aiohttp.ClientError) as exc:
            return str(exc) or type(exc).__name__
        self._replan = True
        self._published = 0
        await self.save()
        await self.evaluate()
        return None

    async def switch_off(self, consumer):
        """what the manager switched on doesn't stay on without it"""
        if self.engine.controls(consumer):
            action = engine.Action(consumer, on=False)
            consumer.expected, consumer.sent = False, time.time()
            consumer.reason = ("disabled", {})
            await self.perform(action, time.time())

    async def change_mode(self, data):
        mode = str(data.get("mode"))
        if mode not in MODES:
            raise ValueError("mode has to be " + ", ".join(MODES))
        self.config["mode"] = mode
        if mode != engine.AUTO:
            for consumer in self.engine.consumers:
                await self.switch_off(consumer)

    @staticmethod
    def hours(data, default):
        return price_tools.number(data.get("hours"), default, 0.1, 24 * 14)

    async def change_run(self, data):
        consumer = self.find(data.get("id"))
        until = time.time() + self.hours(data, RUN_HOURS) * 3600
        consumer.hold = {"kind": "run", "until": until}

    async def change_pause(self, data):
        consumer = self.find(data.get("id"))
        until = time.time() + self.hours(data, PAUSE_HOURS) * 3600
        consumer.hold = {"kind": "pause", "until": until}

    async def change_resume(self, data):
        consumer = self.find(data.get("id"))
        consumer.hold = None
        consumer.expected = None
        consumer.unreachable = False
        if consumer.on:
            consumer.owned = True

    @staticmethod
    def check(settings):
        for key in ("only_if", "done_if"):
            text = getattr(settings, key)
            if text and discover.parse_condition(text) is None:
                raise ValueError(f"{text}: a condition looks like Car:soc>=80")
        if settings.mode != engine.SUN and not settings.hours and not settings.kwh:
            settings.hours = 2 if settings.mode == engine.HINT else 4
        if settings.mode == engine.HINT:
            return
        if not settings.device:
            raise ValueError("Please choose a device")
        if not settings.off_cmd and not settings.level_cmd:
            raise ValueError("Please enter the command to switch it off")

    async def change_add(self, data):
        given = {k: v for k, v in (data.get("settings") or {}).items() if v != ""}
        device = str(given.get("device") or "")
        infos = await catalog.devices(self.hash)
        info = infos.get(device)
        if device and info is None:
            raise ValueError(f"{device} does not exist")
        if device and self.engine.get(device):
            raise ValueError(f"{device} is already managed")
        values = {}
        if info is not None:
            commands = discover.switch_commands(info)
            if commands:
                values["on_cmd"], values["off_cmd"] = commands
            elif given.get("mode") != engine.HINT and not given.get("off_cmd"):
                raise ValueError(f"{device} has no commands on and off")
            values["name"] = discover.alias(info)
        values.update(given)
        values.setdefault("name", device or "?")
        used = {c.settings.id for c in self.engine.consumers}
        values["id"] = make_id(values["name"], used)
        settings = engine.Settings.load(values)
        self.check(settings)
        self.engine.consumers.append(engine.Consumer(settings))
        self.config["confirmed"] = True
        await self.reload()

    async def change_edit(self, data):
        consumer = self.find(data.get("id"))
        old = consumer.settings
        given = {
            k: v
            for k, v in (data.get("settings") or {}).items()
            if k not in ("id", "device")
        }
        settings = engine.Settings.load({**old.dump(), **given})
        self.check(settings)
        if not settings.enabled or settings.mode == engine.HINT:
            await self.switch_off(consumer)
        if settings.power != old.power:
            consumer.learned = 0
        consumer.settings = settings
        await self.reload()

    async def change_remove(self, data):
        consumer = self.find(data.get("id"))
        await self.switch_off(consumer)
        self.engine.consumers.remove(consumer)
        key = consumer.settings.id
        await notify.withdraw(self.hash, "unreachable_" + key)
        await notify.withdraw(self.hash, "hint_" + key)
        await fhem.CommandDeleteReading(
            self.hash,
            f"{self.hash['NAME']} {key}_(state|reason|next_start|hours_today|energy_today)",
        )
        await self.reload()

    async def change_order(self, data):
        order = [str(i) for i in data.get("ids") or []]
        self.engine.consumers.sort(
            key=lambda c: (
                order.index(c.settings.id) if c.settings.id in order else len(order)
            )
        )

    async def change_confirm(self, data):
        self.config["confirmed"] = True

    async def change_house(self, data):
        """values of the house, price, battery and place of the page"""
        config = copy.deepcopy(self.config)
        for role, source in (data.get("sources") or {}).items():
            if role in discover.ROLES:
                self.house_source(config, role, source)
        if isinstance(data.get("price"), dict):
            config["price"] = self.house_price(data["price"])
        for key, value in (data.get("options") or {}).items():
            if key in OPTION_LIMITS:
                default = 80 if key == "battery_first" else 0
                config["options"][key] = price_tools.number(
                    value, default, *OPTION_LIMITS[key]
                )
        place = data.get("place")
        if place is not None:
            place = str(place).strip()
            config["location"] = None
            if place:
                async with aiohttp.ClientSession(
                    trust_env=True, timeout=TIMEOUT
                ) as session:
                    config["location"] = await geocoding.resolve(
                        session, place, self.language.lower()
                    )
        config["confirmed"] = True
        self.config = config
        self.use_config()
        self.engine.budget = None
        await self.reload()
        self.create_async_task(self.refresh_outside())

    async def refresh_outside(self):
        for update in (self.update_forecast, self.update_market):
            try:
                await update()
            except Exception as exc:
                # the poll loop tries again and logs it
                self.logger.debug(f"{update.__name__}: {exc}")

    @staticmethod
    def house_source(config, role, source):
        """None: found automatically again, {}: there is none"""
        if source is None:
            config["sources"].pop(role, None)
        elif not source:
            config["sources"][role] = {}
        else:
            unit = str(source.get("unit") or "")
            config["sources"][role] = {
                "device": str(source.get("device") or ""),
                "reading": str(source.get("reading") or ""),
                "invert": bool(source.get("invert")),
                "unit": unit if unit in ("W", "kW") else "",
            }

    @staticmethod
    def house_price(data):
        kind = str(data.get("kind"))
        result = {"kind": kind if kind in price_tools.KINDS else price_tools.FIXED}
        for key, limits in PRICE_LIMITS.items():
            if str(data.get(key, "")) != "":
                value = price_tools.number(data[key], 0, -100, 10000)
                if key in ("price", "feed_in", "night_price"):
                    value = price_tools.euro(value)
                result[key] = min(max(value, limits[0]), limits[1])
        for key in ("night_from", "night_to"):
            if price_tools.clock_minutes(data.get(key)) is not None:
                result[key] = str(data[key]).strip()
        if data.get("zone") in price_tools.ZONES:
            result["zone"] = data["zone"]
        return result

    async def set_apply(self, hash, params):
        try:
            data = decode(params.get("data", ""))
            if not isinstance(data, dict):
                raise ValueError("invalid data")
        except ValueError as exc:
            return dumps({"error": str(exc)})
        rid = str(data.get("rid") or uuid.uuid4().hex)
        error = await self.change(str(data.get("action")), data)
        result = dumps({"error": error} if error else {"status": self.status()})
        # FHEM gets an empty answer when a set takes longer than 50 ms, the
        # page fetches the result with get reply <rid> then
        keep_reply(self._replies, rid, result)
        # empty: a result of a set would be written to the log of fhempy
        return ""

    async def get_reply(self, hash, params):
        rid = params.get("rid", "")
        if rid not in self._replies:
            return dumps({"pending": True})
        return self._replies.pop(rid)
