"""Physics and the advice of the ventilation module. Pure functions, no FHEM
access.

Relative humidity alone can't tell whether airing helps: cold winter air at
90 % holds far less water than warm room air at 60 %. The advice compares the
absolute humidity (g of water per m³ of air) inside and outside.
"""

import datetime
import math

VENTILATE = "ventilate"
AIRING = "airing"
DONT_VENTILATE = "dont_ventilate"
KEEP_CLOSED = "keep_closed"
OK = "ok"
UNKNOWN = "unknown"
ADVICES = (VENTILATE, AIRING, DONT_VENTILATE, KEEP_CLOSED, OK, UNKNOWN)

# reasons
HUMIDITY = "humidity"
CO2 = "co2"
COOLING = "cooling"
HUMID_OUTSIDE = "humid_outside"
HOT_OUTSIDE = "hot_outside"

# hysteresis: an advice stays until the value is this much better again
HUMIDITY_HYSTERESIS = 3.0
CO2_HYSTERESIS = 150.0
TEMPERATURE_HYSTERESIS = 0.5
# cooling by airing only if outside is at least this much colder
COOLING_DIFFERENCE = 2.0

# window open longer than this (minutes) at outdoor temperatures up to (°C)
WINDOW_LIMITS = ((0.0, 5), (5.0, 10), (10.0, 15), (15.0, 20))
# without outdoor temperature: limit only in the heating season
HEATING_MONTHS = (1, 2, 3, 4, 10, 11, 12)
WINDOW_LIMIT_NO_OUTDOOR = 15


def saturation_pressure(temperature):
    """water vapour saturation pressure in hPa (Magnus formula)"""
    return 6.112 * math.exp(17.62 * temperature / (243.12 + temperature))


def absolute_humidity(temperature, humidity):
    """g water per m³ air from °C and % relative humidity"""
    if temperature is None or humidity is None:
        return None
    vapour = saturation_pressure(temperature) * humidity / 100.0
    return 216.7 * vapour / (273.15 + temperature)


def dew_point(temperature, humidity):
    """°C at which the air would condense (Magnus formula)"""
    if temperature is None or humidity is None or humidity <= 0:
        return None
    gamma = math.log(humidity / 100.0) + 17.62 * temperature / (243.12 + temperature)
    return 243.12 * gamma / (17.62 - gamma)


def relative_humidity(temperature, absolute):
    """% relative humidity of air with `absolute` g/m³ at `temperature`"""
    if temperature is None or absolute is None:
        return None
    vapour = absolute * (273.15 + temperature) / 216.7
    return 100.0 * vapour / saturation_pressure(temperature)


class Settings:
    def __init__(
        self,
        humidity_max=60.0,
        co2_max=1200.0,
        temperature_max=25.0,
        min_difference=1.0,
    ):
        self.humidity_max = humidity_max
        self.co2_max = co2_max
        self.temperature_max = temperature_max
        self.min_difference = min_difference


def _humidity_advice(indoor, outdoor, settings, previous):
    humidity = indoor.get("humidity")
    if humidity is None:
        return None
    limit = settings.humidity_max
    if previous in (
        (VENTILATE, HUMIDITY),
        (AIRING, HUMIDITY),
        (DONT_VENTILATE, HUMID_OUTSIDE),
    ):
        limit -= HUMIDITY_HYSTERESIS
    if humidity < limit:
        return None
    inside = absolute_humidity(indoor.get("temperature"), humidity)
    outside = absolute_humidity(outdoor.get("temperature"), outdoor.get("humidity"))
    if inside is None or outside is None:
        # without values outside: in most cases air from outside is drier
        return (VENTILATE, HUMIDITY)
    if outside <= inside - settings.min_difference:
        return (VENTILATE, HUMIDITY)
    return (DONT_VENTILATE, HUMID_OUTSIDE)


def _co2_advice(indoor, settings, previous):
    co2 = indoor.get("co2")
    if co2 is None:
        return None
    limit = settings.co2_max
    if previous and previous[1] == CO2:
        limit -= CO2_HYSTERESIS
    return (VENTILATE, CO2) if co2 >= limit else None


def _temperature_advice(indoor, outdoor, settings, previous):
    inside = indoor.get("temperature")
    outside = outdoor.get("temperature")
    if inside is None or outside is None:
        return None
    limit = settings.temperature_max
    if previous and previous[1] in (COOLING, HOT_OUTSIDE):
        limit -= TEMPERATURE_HYSTERESIS
    if inside < limit:
        return None
    if outside <= inside - COOLING_DIFFERENCE:
        # cooler air must not make the room damp
        absolute = absolute_humidity(outside, outdoor.get("humidity"))
        humidity = relative_humidity(inside, absolute)
        if humidity is None or humidity < settings.humidity_max:
            return (VENTILATE, COOLING)
        return None
    if outside >= inside:
        return (KEEP_CLOSED, HOT_OUTSIDE)
    return None


def room_advice(indoor, outdoor, settings, previous=None, window_open=False):
    """(advice, reason) of a room. indoor: temperature, humidity, co2;
    outdoor: temperature, humidity (each None if unknown); previous: the last
    (advice, reason) for the hysteresis; window_open: a window of the room is
    open, a ventilate advice becomes airing"""
    if all(indoor.get(k) is None for k in ("temperature", "humidity", "co2")):
        return (UNKNOWN, "")
    humid = _humidity_advice(indoor, outdoor, settings, previous)
    co2 = _co2_advice(indoor, settings, previous)
    result = None
    if humid and humid[0] == VENTILATE:
        result = humid
    elif co2:
        # stale air: a short airing is right even with humid air outside
        result = co2
    elif humid:
        result = humid
    else:
        result = _temperature_advice(indoor, outdoor, settings, previous) or (OK, "")
    if result[0] == VENTILATE and window_open:
        return (AIRING, result[1])
    return result


def window_limit(outdoor_temperature, setting="auto", now=None):
    """minutes a window may be open before the warning, None: no limit.
    setting: auto (by outdoor temperature) or a number of minutes (0: never)"""
    setting = str(setting or "auto").strip().lower()
    if setting != "auto":
        try:
            minutes = float(setting)
        except ValueError:
            minutes = 0
        return minutes if minutes > 0 else None
    if outdoor_temperature is None:
        month = (now or datetime.datetime.now()).month
        return WINDOW_LIMIT_NO_OUTDOOR if month in HEATING_MONTHS else None
    for upto, minutes in WINDOW_LIMITS:
        if outdoor_temperature <= upto:
            return minutes
    return None
