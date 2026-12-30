"""Price of electricity per quarter of an hour: fixed (also with a cheaper
night), hourly prices of a FHEM device (tibber) or the day-ahead market.
Everything in €/kWh and epoch seconds. Pure functions, no FHEM access.
"""

import datetime
import math
import re

SLOT = 900
FIXED, DEVICE, MARKET = "fixed", "device", "market"
KINDS = (FIXED, DEVICE, MARKET)
DEFAULT_PRICE = 0.30
MARKET_URL = "https://api.energy-charts.info/price"
# bidding zones of the day-ahead market
ZONES = ("AT", "DE-LU", "CH", "BE", "CZ", "FR", "HU", "IT-North", "NL", "PL", "SI")
DAY_READING = re.compile(r"(today|tomorrow)_([01]\d|2[0-3])00")
CURRENT_READINGS = ("current_price_total",)
CLOCK = re.compile(r"([01]?\d|2[0-3]):([0-5]\d)")


def slot_start(ts):
    return int(ts // SLOT * SLOT)


def clock_minutes(text):
    """minutes of the day of "07:30", None if it is no time"""
    match = CLOCK.fullmatch(str(text or "").strip())
    return int(match[1]) * 60 + int(match[2]) if match else None


def next_clock(ts, minutes):
    """first moment after ts at this local time of the day"""
    now = datetime.datetime.fromtimestamp(ts)
    day = now.replace(hour=minutes // 60, minute=minutes % 60, second=0, microsecond=0)
    if day <= now:
        day += datetime.timedelta(days=1)
    return day.timestamp()


def minute_of_day(ts):
    local = datetime.datetime.fromtimestamp(ts)
    return local.hour * 60 + local.minute


def in_window(minute, start, end):
    """True inside of start..end, also over midnight (22:00-06:00)"""
    if start <= end:
        return start <= minute < end
    return minute >= start or minute < end


def euro(value):
    """€/kWh, prices like 28.5 are ct/kWh"""
    return value / 100 if abs(value) > 3 else value


def from_readings(readings, today):
    """{hour start: price} of readings today_1300 / tomorrow_1300.
    readings: {name: (value, "YYYY-MM-DD HH:MM:SS")}; today: date.

    The readings of a day are written only when a price changes, so shortly
    after midnight today_* are still the prices of yesterday and tomorrow_*
    the ones of today. The newest time of a group tells which day it is."""
    groups = {"today": {}, "tomorrow": {}}
    newest = {"today": "", "tomorrow": ""}
    for name, (value, written) in readings.items():
        match = DAY_READING.fullmatch(name)
        if match is None:
            continue
        try:
            groups[match[1]][int(match[2])] = euro(float(value))
        except (TypeError, ValueError):
            continue
        newest[match[1]] = max(newest[match[1]], str(written)[:10])
    result = {}
    for key, offset in (("tomorrow", 1), ("today", 0)):
        try:
            day = datetime.date.fromisoformat(newest[key])
        except ValueError:
            continue
        day += datetime.timedelta(days=offset)
        if day < today:
            continue
        for hour, price in groups[key].items():
            start = datetime.datetime.combine(day, datetime.time(hour))
            result[int(start.timestamp())] = price
    return result


def from_market(data, vat, surcharge):
    """{start: price} of the energy-charts answer: exchange price in €/MWh
    plus VAT (%) and everything else (ct/kWh, gross)"""
    result = {}
    for start, price in zip(data.get("unix_seconds") or [], data.get("price") or []):
        if price is not None:
            total = price / 1000 * (1 + vat / 100) + surcharge / 100
            result[int(start)] = round(total, 5)
    return result


class Prices:
    """config: {kind, price, feed_in, night_price, night_from, night_to, ...}"""

    def __init__(self, config=None):
        self.config = config or {}
        # {start: price}, sorted when set
        self.known = {}
        self.current = None

    @property
    def dynamic(self):
        return self.config.get("kind", FIXED) != FIXED

    @property
    def feed_in(self):
        return float(self.config.get("feed_in") or 0)

    @property
    def fixed(self):
        return float(self.config.get("price") or DEFAULT_PRICE)

    def set_known(self, known):
        self.known = dict(sorted(known.items()))

    def varies(self):
        """does it matter for the price when something runs?"""
        return self.dynamic or bool(self.night())

    def night(self):
        price = self.config.get("night_price")
        start = clock_minutes(self.config.get("night_from"))
        end = clock_minutes(self.config.get("night_to"))
        if not price or start is None or end is None or start == end:
            return None
        return float(price), start, end

    def _fixed_at(self, ts):
        night = self.night()
        if night and in_window(minute_of_day(ts), night[1], night[2]):
            return night[0]
        return self.fixed

    def lookup(self, ts):
        """price of the exchange or the device, None if it isn't known"""
        start = slot_start(ts)
        if start in self.known:
            return self.known[start]
        hour = start // 3600 * 3600
        return self.known.get(hour)

    def at(self, ts, now=None):
        if not self.dynamic:
            return self._fixed_at(ts)
        price = self.lookup(ts)
        if price is None and now is not None and slot_start(ts) == slot_start(now):
            price = self.current
        return price

    def average(self, now):
        """price for a comparison: average of the 24 h around now"""
        if not self.dynamic:
            values = [self._fixed_at(slot_start(now) + i * 3600) for i in range(24)]
        else:
            day = datetime.datetime.fromtimestamp(now).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            start = day.timestamp()
            values = [v for t, v in self.known.items() if start <= t < start + 86400]
        if not values:
            return self.current if self.current is not None else self.fixed
        return sum(values) / len(values)

    def slots(self, now, count):
        """(prices, known) of the next count quarter hours. Hours which
        aren't known yet (tomorrow, before the auction) get the average."""
        start = slot_start(now)
        prices, known = [], []
        average = None
        for index in range(count):
            price = self.at(start + index * SLOT, now)
            known.append(price is not None)
            if price is None:
                if average is None:
                    average = self.average(now)
                price = average
            prices.append(price)
        return prices, known

    def missing_from(self, now):
        """end of the known prices"""
        if not self.known:
            return now
        last = max(self.known)
        return last + 3600 if last % 3600 == 0 else last + SLOT


def number(value, default, low=-math.inf, high=math.inf):
    """number of a form (0,32 and 0.32), limited"""
    try:
        result = float(str(value).strip().replace(",", "."))
    except ValueError:
        return default
    if not math.isfinite(result):
        return default
    return min(max(result, low), high)
