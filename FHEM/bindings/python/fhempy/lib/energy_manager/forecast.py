"""How much the solar system will produce: the radiation forecast of
Open-Meteo times a factor for each hour of the day, which is learned from the
own production. Size, tilt, direction and shadows are all in the factors,
nobody has to enter them. Pure functions, no FHEM access.
"""

import datetime

URL = "https://api.open-meteo.com/v1/forecast"
HOUR = 3600
SLOT = 900
# below this radiation (W/m²) a factor is only noise
MIN_RADIATION = 25
# days which count for the average, older ones fade out
MEMORY = 14
# a system produces roughly 80 % of its peak power per 1000 W/m²
PERFORMANCE = 0.8


def hour_of(ts):
    return datetime.datetime.fromtimestamp(ts).hour


def request_params(latitude, longitude, past_days=0):
    return {
        # two digits are about 1 km, exact enough
        "latitude": round(latitude, 2),
        "longitude": round(longitude, 2),
        "hourly": "shortwave_radiation",
        "timeformat": "unixtime",
        "forecast_days": 3,
        "past_days": past_days,
    }


def parse(data):
    """{hour start: W/m²}, a value of Open-Meteo is the average of the hour
    before its time"""
    hourly = data.get("hourly") or {}
    return {
        int(end) - HOUR: float(value)
        for end, value in zip(
            hourly.get("time") or [], hourly.get("shortwave_radiation") or []
        )
        if value is not None
    }


class Average:
    """average which forgets: the newest days count most"""

    def __init__(self, memory=MEMORY):
        self.memory = memory
        self.total = 0.0
        self.weight = 0.0

    def add(self, value, weight=1.0):
        keep = 1 - 1 / self.memory
        self.total = self.total * keep + value * weight
        self.weight = self.weight * keep + weight

    @property
    def value(self):
        return self.total / self.weight if self.weight > 0 else None

    def dump(self):
        return [round(self.total, 4), round(self.weight, 4)]

    @classmethod
    def load(cls, data, memory=MEMORY):
        result = cls(memory)
        if isinstance(data, list) and len(data) == 2:
            result.total, result.weight = float(data[0]), float(data[1])
        return result


class Hours:
    """an Average for each hour of the day"""

    def __init__(self, data=None):
        data = data if isinstance(data, list) and len(data) == 24 else [None] * 24
        self.hours = [Average.load(entry) for entry in data]

    def add(self, hour, value, weight=1.0):
        self.hours[hour].add(value, weight)

    def get(self, hour):
        return self.hours[hour].value

    def mean(self):
        values = [h.value for h in self.hours if h.value is not None]
        return sum(values) / len(values) if values else None

    def dump(self):
        return [h.dump() for h in self.hours]


class SolarModel:
    def __init__(self, data=None):
        data = data or {}
        # W per W/m² (weighted by the radiation), W without a forecast
        self.factors = Hours(data.get("factors"))
        self.profile = Hours(data.get("profile"))
        self.peak = float(data.get("peak") or 0)
        self.days = int(data.get("days") or 0)
        self.last_day = str(data.get("last_day") or "")

    def dump(self):
        return {
            "factors": self.factors.dump(),
            "profile": self.profile.dump(),
            "peak": round(self.peak),
            "days": self.days,
            "last_day": self.last_day,
        }

    def learn(self, start, watt, radiation=None):
        """average production of a complete hour"""
        hour = hour_of(start)
        watt = max(0.0, watt)
        self.profile.add(hour, watt)
        self.peak = max(self.peak * 0.9995, watt)
        if radiation is None or radiation < MIN_RADIATION:
            return
        # sunny hours tell more than cloudy ones
        self.factors.add(hour, watt / radiation, radiation / 1000)
        day = datetime.date.fromtimestamp(start).isoformat()
        if day > self.last_day:
            self.last_day = day
            self.days += 1

    @property
    def learned(self):
        return self.days > 0

    def factor(self, hour, kwp=0):
        value = self.factors.get(hour)
        if value is None:
            value = kwp * PERFORMANCE if kwp else self.factors.mean()
        return value

    def predict(self, start, radiation, kwp=0):
        """W in the hour from start, None if nothing is known"""
        hour = hour_of(start)
        if radiation is not None:
            factor = self.factor(hour, kwp)
            if factor is not None:
                watt = max(0.0, radiation * factor)
                limit = max(self.peak * 1.15, kwp * 1000)
                return min(watt, limit) if limit else watt
        return self.profile.get(hour)

    def slots(self, now, count, radiation, kwp=0):
        """W for the next quarter hours, None if there is no forecast at
        all. Between the middles of two hours the power changes evenly."""
        first = int(now // SLOT * SLOT)
        hours = {}

        def at_hour(start):
            if start not in hours:
                hours[start] = self.predict(start, radiation.get(start), kwp)
            return hours[start]

        result = []
        for index in range(count):
            middle = first + index * SLOT + SLOT / 2
            before = int((middle - HOUR / 2) // HOUR * HOUR)
            left, right = at_hour(before), at_hour(before + HOUR)
            if left is None and right is None:
                result.append(None)
                continue
            left = right if left is None else left
            right = left if right is None else right
            share = (middle - before - HOUR / 2) / HOUR
            result.append(left + (right - left) * share)
        if all(v is None for v in result):
            return None
        return [round(v or 0.0, 1) for v in result]

    def day_kwh(self, day, radiation, kwp=0):
        """expected production of a local day in kWh, None if unknown"""
        start = datetime.datetime.combine(day, datetime.time())
        end = start + datetime.timedelta(days=1)
        ts, total, known = start.timestamp(), 0.0, False
        while ts < end.timestamp():
            if radiation and radiation.get(int(ts)) is not None:
                value = self.predict(ts, radiation[int(ts)], kwp)
                if value is not None:
                    total += value / 1000
                    known = True
            ts += HOUR
        return round(total, 1) if known else None


class HourMean:
    """time weighted average of a value within the current hour"""

    def __init__(self):
        self.hour = None
        self.sum = 0.0
        self.seconds = 0.0

    def add(self, now, seconds, value):
        """(hour start, average) when an hour is complete, otherwise None"""
        hour = int(now // HOUR * HOUR)
        done = None
        if self.hour is not None and hour != self.hour:
            if self.seconds >= HOUR * 0.6:
                done = (self.hour, self.sum / self.seconds)
            self.sum = self.seconds = 0.0
        self.hour = hour
        if value is not None and seconds > 0:
            self.sum += value * seconds
            self.seconds += seconds
        return done
