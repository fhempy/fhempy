import asyncio
import datetime
import math
import re

from tibber import Tibber
from tibber.exceptions import InvalidLoginError
from tibber.live_events import graphql_live_measurement

from .. import fhem, generic, utils


def price_total(home):
    """{ISO start in local time: consumption price} of all known prices"""
    time_zone = datetime.datetime.now().astimezone().tzinfo
    return {
        interval.start.astimezone(time_zone).isoformat(): (
            interval.consumption_price
        )
        for interval in home.prices
        if interval.consumption_price is not None
    }


def price_slots(prices):
    """[(start, end, price)] sorted by time, Tibber sends a price per quarter
    of an hour (or per hour)"""
    prices = sorted(
        (datetime.datetime.fromisoformat(start), price)
        for start, price in prices.items()
    )
    lengths = [b[0] - a[0] for a, b in zip(prices, prices[1:])]
    length = min(lengths, default=datetime.timedelta(hours=1))
    return [(start, start + length, price) for start, price in prices]


def hourly_slots(slots):
    """the same with the average price of each hour"""
    hours = {}
    for start, _, price in slots:
        hour = start.replace(minute=0, second=0, microsecond=0)
        hours.setdefault(hour, []).append(price)
    return [
        (hour, hour + datetime.timedelta(hours=1), round(sum(p) / len(p), 4))
        for hour, p in sorted(hours.items())
    ]


def best_window(slots, duration, now, until=None, highest=False):
    """(start, end, average price) of the cheapest (highest: most expensive)
    time of this duration which isn't over and has no gap, None if there is
    none. The current slot counts, like "start right now"."""
    slots = [
        s for s in slots if s[1] > now and (until is None or s[1] <= until)
    ]
    if not slots:
        return None
    count = max(1, math.ceil(duration / (slots[0][1] - slots[0][0])))
    windows = []
    for index in range(len(slots) - count + 1):
        window = slots[index : index + count]
        if window[-1][1] - window[0][0] != (window[0][1] - window[0][0]) * count:
            # prices are missing in between
            continue
        price = sum(s[2] for s in window) / count
        windows.append((window[0][0], window[-1][1], round(price, 4)))
    if not windows:
        return None
    # the first one if several have the same price
    return (max if highest else min)(windows, key=lambda w: w[2])


def _local(value):
    """a time as FHEM shows it, in the time zone of the system"""
    if isinstance(value, datetime.datetime):
        return value.astimezone().replace(tzinfo=None)
    return value


class tibber(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)
        self.tibber_connection = None
        self._home = None
        self._has_live_data = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self._errors.track_connection(hash)

        attr_config = {
            "interval": {
                "default": 3600,
                "format": "int",
                "help": "Change interval, default is 3600s.",
            }
        }
        await self.set_attr_config(attr_config)

        set_config = {
            "cheapest_window": {
                "args": ["hours", "until"],
                "argsh": ["hours", "until"],
                "params": {
                    "hours": {"format": "float", "optional": False},
                    "until": {"optional": True, "default": ""},
                },
                "help": "Look for the cheapest time for a duration in hours, "
                "optional until HH:MM, e.g. 3 07:00. The result is in the "
                "readings cheapest_window_start, _end and _price.",
            }
        }
        await self.set_set_config(set_config)

        if len(args) != 4:
            return "Usage: define mytibber fhempy tibber TOKEN"

        self.token = args[3]

        self.create_async_task(self.setup_connection())

    async def setup_connection(self):
        while True:
            try:
                home = await self._connect()
            except InvalidLoginError:
                self.logger.error(
                    "Tibber login failed: invalid token, please check the token "
                    "on https://developer.tibber.com and define the device again"
                )
                await fhem.readingsSingleUpdate(self.hash, "state", "invalid token", 1)
                return
            except Exception as ex:
                self._errors.failed(
                    "Failed to connect to Tibber, retrying in the background",
                    key="connect",
                )
                await fhem.readingsSingleUpdate(
                    self.hash, "state", f"connection failed: {ex}", 1
                )
                await self._errors.wait(60, key="connect")
                continue
            self._errors.success(key="connect")
            if home is not None:
                break
            self.logger.warning(
                "No home with an active Tibber subscription found for this "
                f"account, retry in {self._attr_interval}s"
            )
            await fhem.readingsSingleUpdate(
                self.hash, "state", "no home with active subscription", 1
            )
            await asyncio.sleep(self._attr_interval)

        await fhem.readingsSingleUpdate(self.hash, "state", "connected", 1)
        self._home = home
        await self.update_home_data(home)

    async def _connect(self):
        """Logs in and returns the first home with an active subscription or
        None if there is none."""
        if self.tibber_connection is not None:
            # previous failed attempt
            try:
                await self.tibber_connection.close_connection()
            except Exception:
                pass
        self.tibber_connection = Tibber(
            self.token,
            user_agent="fhempy",
            time_zone=datetime.datetime.now().astimezone().tzinfo,
        )
        await self.tibber_connection.update_info()
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "tibber_name", self.tibber_connection.name, 1
        )
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "tibber_userid", self.tibber_connection.user_id, 1
        )
        homes = self.tibber_connection.get_homes()
        if not homes:
            return None
        home = homes[0]
        await home.update_info()
        return home

    def _live_callback(self, measurement):
        # readings keep the names of the former GraphQL live stream
        # (rt_power, rt_currentL3, ...)
        data = graphql_live_measurement(
            measurement, datetime.datetime.now().astimezone().tzinfo
        )
        if data is not None:
            self.create_async_task(self.update_rt_data(data))

    def _live_error(self, exc):
        # pyTibber reconnects the live stream by itself
        self._errors.failed(
            "Tibber live data stream failed, reconnecting",
            key="realtime",
            exc=exc,
            expected=True,
        )

    @staticmethod
    def _hourly_prices(home):
        """
        Returns the prices of today and tomorrow as hourly averages.

        Tibber provides quarter-hourly prices, the readings are based on hourly prices.
        The returned dict maps the ISO timestamp of each hour to its average price.
        """
        hourly = {}
        for starts_at, price in price_total(home).items():
            hour = datetime.datetime.fromisoformat(starts_at).replace(
                minute=0, second=0, microsecond=0
            )
            hourly.setdefault(hour.isoformat(), []).append(price)
        return {
            starts_at: round(sum(prices) / len(prices), 4)
            for starts_at, prices in hourly.items()
        }

    async def update_rt_data(self, data):
        await fhem.readingsBeginUpdate(self.hash)
        try:
            # a message every few seconds with 24 values, most of them didn't
            # change: no event for them. The meter sends some values only in
            # some messages, they are None in the others.
            for name, value in data.items():
                if value is not None:
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash, "rt_" + name, value
                    )
            # additional total consumption / production reading
            if data.get("power") is not None and data.get("powerProduction") is not None:
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, "rt_powerNet", data["power"] - data["powerProduction"]
                )
            self._errors.success(key="realtime")
        except Exception:
            self._errors.failed("Failed to update realtime readings", key="realtime")
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_home_data(self, home):
        try:
            # empty without a Pulse/Watty or without the token scope
            # data-api-meters-read
            live_devices = await home.update_live_event_devices()
        except Exception:
            self._errors.failed(
                "Failed to query Tibber live devices", key="realtime"
            )
            live_devices = []
        self._has_live_data = bool(live_devices)
        if live_devices:
            await home.subscribe_live_measurements(
                self._live_callback, on_error=self._live_error, max_devices=1
            )

        self.create_async_task(self.update_current_price_data())

        while True:
            try:
                await home.fetch_consumption_data()
                await home.update_info()
            except Exception:
                self._errors.failed(
                    "Failed to update data from tibber, retrying in the background",
                    key="consumption",
                )
                await self._errors.wait(60, key="consumption")
                continue
            self._errors.success(key="consumption")

            await fhem.readingsBeginUpdate(self.hash)
            try:
                for i, (timestamp, value) in enumerate(
                    self._hourly_prices(home).items()
                ):
                    # Extracting date and time
                    date, time = timestamp.split('T')
                    time = time.split('+')[0]  # Removing timezone offset
                    hour = time.split(':')[0].lstrip('0')  # Removing leading zero from hour

                    # Determining whether it's today or tomorrow
                    day_key = 'today' if i < 24 else 'tomorrow'

                    # Creating the new key in the desired format
                    new_key = f'{day_key}_{hour.zfill(2)}00'

                    # Assigning the value to the new key in the new dictionary
                    await fhem.readingsBulkUpdateIfChanged(self.hash, new_key, value)

                await fhem.readingsBulkUpdateIfChanged(self.hash, "address", home.address1)
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, "has_active_subscription", home.has_active_subscription
                )
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, "has_production", home.has_production
                )
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash,
                    "has_real_time_consumption",
                    self._has_live_data,
                )
                await fhem.readingsBulkUpdateIfChanged(self.hash, "home_id", home.home_id)
                await fhem.readingsBulkUpdateIfChanged(self.hash, "month_cons", home.month_cons)
                await fhem.readingsBulkUpdateIfChanged(self.hash, "month_cost", home.month_cost)
                await fhem.readingsBulkUpdateIfChanged(self.hash, "home_name", home.name)
                await fhem.readingsBulkUpdateIfChanged(self.hash, "peak_hour", home.peak_hour)

                
            except Exception:
                self._errors.failed("Failed to update readings", key="consumption_readings")
            else:
                self._errors.success(key="consumption_readings")
            await fhem.readingsEndUpdate(self.hash, 1)
            
            await asyncio.sleep(self._attr_interval)

    async def update_current_price_data(self):
            """
            Updates the current price data from Tibber API and updates the readings in FHEM.

            This method retrieves the current price information from the Tibber API and updates the corresponding readings
            in FHEM. It continuously fetches the latest price data and updates the readings every new hour.

            Raises:
                Exception: If there is an error updating the data from Tibber API or updating the readings in FHEM.

            """
            home = self._home
            
            while True:
                try:
                    await home.update_info()
                except Exception:
                    self._errors.failed(
                        "Failed to update data from tibber, retrying in the background",
                        key="price",
                    )
                    await self._errors.wait(60, key="price")
                    continue
                self._errors.success(key="price")

                await fhem.readingsBeginUpdate(self.hash)
                try:
                    #  price information incl price rank
                    price, time, rank = home.current_price_data()
                    current_price_info = home.info["viewer"]["home"][
                        "currentSubscription"
                    ]["priceInfo"]["current"]

                    # price info
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash, "current_price_energy", current_price_info["energy"]
                    )
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash, "current_price_tax", current_price_info["tax"]
                    )
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash, "current_price_total", current_price_info["total"]
                    )
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash,
                        "current_price_startsat",
                        current_price_info["startsAt"],
                    )
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash, "current_price_level", current_price_info["level"]
                    )
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash, "current_price_rank", rank
                    )

                
                except Exception:
                    self._errors.failed("Failed to update readings", key="price_readings")
                else:
                    self._errors.success(key="price_readings")
                await fhem.readingsEndUpdate(self.hash, 1)

                try:
                    await self.update_best_times(home)
                    self._errors.success(key="periods_readings")
                except Exception:
                    self._errors.failed(
                        "Failed to update the cheapest times", key="periods_readings"
                    )
                
                #  update readings every quarter hour to fetch new current_* data
                now = datetime.datetime.now()
                remaining_seconds = 900 - ((now.minute % 15) * 60 + now.second)
                await asyncio.sleep(remaining_seconds + 5)

    async def Undefine(self, hash):
        await super().Undefine(hash)
        if self.tibber_connection:
            try:
                await self.tibber_connection.close_connection()
            except Exception:
                self.logger.exception("Failed to close Tibber connection")

    async def set_cheapest_window(self, hash, params):
        hours = params["hours"]
        until = str(params["until"] or "")
        if not 0 < hours <= 24:
            return "hours has to be more than 0 and not more than 24"
        slots = price_slots(price_total(self._home)) if self._home else []
        now = datetime.datetime.now().astimezone()
        # an "at" can't start in the past
        slots = [s for s in slots if s[0] >= now]
        limit = None
        if until:
            match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", until)
            if match is None:
                return "until has to be a time like 07:00"
            limit = now.replace(
                hour=int(match[1]), minute=int(match[2]), second=0, microsecond=0
            )
            if limit <= now:
                limit += datetime.timedelta(days=1)
        window = best_window(slots, datetime.timedelta(hours=hours), now, limit)
        if window is None:
            return f"No prices known for {hours:g} hours" + (
                f" until {until}" if until else ""
            )
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for name, value in zip(("start", "end", "price"), window):
                await fhem.readingsBulkUpdate(
                    self.hash, f"cheapest_window_{name}", _local(value)
                )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_best_times(self, home):
        """the cheapest and most expensive hours from now on"""
        now = datetime.datetime.now().astimezone()
        hours = hourly_slots(price_slots(price_total(home)))
        today = [s for s in hours if s[0].astimezone().date() == now.date()]
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for word, highest in (("cheapest", False), ("highest", True)):
                for name, slots, length, with_price in (
                    ("today", today, 1, True),
                    ("total", hours, 1, True),
                    ("3h_window", hours, 3, False),
                    ("2h_window", hours, 2, False),
                ):
                    window = best_window(
                        slots,
                        datetime.timedelta(hours=length),
                        now,
                        highest=highest,
                    )
                    if window is None:
                        # e.g. late in the evening, tomorrow isn't known yet
                        continue
                    reading = f"{word}_price_{name}"
                    if with_price:
                        await fhem.readingsBulkUpdateIfChanged(
                            self.hash, reading, window[2]
                        )
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash, f"{reading}_startsAt", _local(window[0])
                    )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
