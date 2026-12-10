"""GeoSphere Austria open data: stations (TAWES), INCA nowcast, NWP forecast
and official weather warnings. Only parsing and small helpers, no FHEM.

Data: GeoSphere Austria, CC BY 4.0 (https://data.hub.geosphere.at).
"""

from collections import Counter
from datetime import datetime, timedelta, timezone

from ..core.geocoding import distance_km

DATASET_URL = "https://dataset.api.hub.geosphere.at/v1"
STATION_RESOURCE = "tawes-v1-10min"
STATION_META_URL = f"{DATASET_URL}/station/current/{STATION_RESOURCE}/metadata"
STATION_URL = f"{DATASET_URL}/station/current/{STATION_RESOURCE}"
NOWCAST_URL = f"{DATASET_URL}/timeseries/forecast/nowcast-v1-15min-1km"
FORECAST_URL = f"{DATASET_URL}/timeseries/forecast/nwp-v2-1h-1km"
WARN_URL = "https://warnungen.zamg.at/wsapp/api"
USER_AGENT = "fhempy-geosphere (github.com/fhempy/fhempy)"

NOWCAST_PARAMETERS = ["rr", "pt"]
FORECAST_PARAMETERS = ["2t", "2r", "tp", "sy", "tcc", "ssrd", "sund", "10fg"]

# reading: candidates in the station data (first one the dataset has)
STATION_PARAMETERS = {
    "temperature": ["TL"],
    "humidity": ["RF", "RFAM"],
    "dewpoint": ["TP", "TPAM"],
    "pressure": ["P"],
    "pressure_sealevel": ["PRED"],
    "wind_speed": ["FF", "FFAM"],
    "wind_gust": ["FFX"],
    "wind_direction": ["DD"],
    "rain_10min": ["RR"],
    "sunshine_10min": ["SO"],
    "global_radiation": ["GLOW"],
    "snow_depth": ["SCHNEE"],
}
# m/s -> km/h
KMH_READINGS = {"wind_speed", "wind_gust"}

# nowcast pt (precipitation type), GRIB2 code table 4.201, 255 = none
PRECIPITATION_TYPES = {
    1: ("rain", "Regen"),
    3: ("freezing rain", "Eisregen"),
    5: ("snow", "Schnee"),
    7: ("sleet", "Schneeregen"),
}

# weather symbol sy (official German list, GeoSphere dataset-api-docs #30)
SYMBOLS = {
    1: ("Clear", "Wolkenlos"),
    2: ("Mostly clear", "Heiter"),
    3: ("Partly cloudy", "Wolkig"),
    4: ("Mostly cloudy", "Stark bewölkt"),
    5: ("Overcast", "Bedeckt"),
    6: ("Ground fog", "Bodennebel"),
    7: ("High fog", "Hochnebel"),
    8: ("Light rain", "Leichter Regen"),
    9: ("Moderate rain", "Mäßiger Regen"),
    10: ("Heavy rain", "Starker Regen"),
    11: ("Sleet", "Schneeregen"),
    12: ("Sleet", "Schneeregen"),
    13: ("Sleet", "Schneeregen"),
    14: ("Light snowfall", "Leichter Schneefall"),
    15: ("Moderate snowfall", "Mäßiger Schneefall"),
    16: ("Heavy snowfall", "Starker Schneefall"),
    17: ("Rain showers", "Regenschauer"),
    18: ("Rain showers", "Regenschauer"),
    19: ("Heavy rain showers", "Starker Regenschauer"),
    20: ("Sleet showers", "Schneeregenschauer"),
    21: ("Sleet showers", "Schneeregenschauer"),
    22: ("Sleet showers", "Schneeregenschauer"),
    23: ("Snow showers", "Schneeschauer"),
    24: ("Snow showers", "Schneeschauer"),
    25: ("Heavy snow showers", "Starker Schneeschauer"),
    26: ("Thunderstorm", "Gewitter"),
    27: ("Thunderstorm", "Gewitter"),
    28: ("Heavy thunderstorm", "Starkes Gewitter"),
    29: ("Thunderstorm with sleet", "Gewitter mit Schneeregen"),
    30: ("Heavy thunderstorm with sleet", "Starkes Gewitter mit Schneeregen"),
    31: ("Thunderstorm with snowfall", "Gewitter mit Schneefall"),
    32: ("Heavy thunderstorm with snowfall", "Starkes Gewitter mit Schneefall"),
}

WARNING_TYPES = {
    1: ("storm", "Sturm"),
    2: ("rain", "Regen"),
    3: ("snow", "Schnee"),
    4: ("black ice", "Glatteis"),
    5: ("thunderstorm", "Gewitter"),
    6: ("heat", "Hitze"),
    7: ("cold", "Kälte"),
}
WARNING_LEVELS = {
    0: ("none", "keine"),
    1: ("yellow", "gelb"),
    2: ("orange", "orange"),
    3: ("red", "rot"),
}

COMPASS = {
    "en": ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
    "de": ["N", "NO", "O", "SO", "S", "SW", "W", "NW"],
}
WEEKDAYS = {
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "de": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
}


class GeoSphereError(Exception):
    pass


class OutsideAustria(GeoSphereError):
    """the warnings exist only for Austrian municipalities"""


def text(table, key, lang, default="-"):
    entry = table.get(key)
    if entry is None:
        return default
    return entry[1] if lang == "de" else entry[0]


def _float(value):
    if value is None or value == "":
        return None
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def parse_time(value):
    """ISO timestamp of the API (2026-12-10T19:50+00:00) as aware datetime"""
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


# --- stations ---


def parse_stations(meta):
    """active stations of the metadata: [{id, name, lat, lon, altitude, state}]"""
    stations = []
    for entry in meta.get("stations") or []:
        if entry.get("is_active") is False:
            continue
        lat, lon = _float(entry.get("lat")), _float(entry.get("lon"))
        if lat is None or lon is None or entry.get("id") is None:
            continue
        stations.append(
            {
                "id": str(entry["id"]),
                "name": str(entry.get("name") or entry["id"]).strip(),
                "lat": lat,
                "lon": lon,
                "altitude": _float(entry.get("altitude")),
                "state": entry.get("state") or "",
            }
        )
    return stations


def station_parameters(meta):
    """reading -> parameter of the dataset"""
    available = {p.get("name") for p in meta.get("parameters") or []}
    result = {}
    for reading, candidates in STATION_PARAMETERS.items():
        for name in candidates:
            if name in available:
                result[reading] = name
                break
    return result


def nearest_stations(stations, lat, lon, count=10):
    ranked = [
        dict(station, distance=distance_km(lat, lon, station["lat"], station["lon"]))
        for station in stations
    ]
    ranked.sort(key=lambda station: station["distance"])
    return ranked[:count]


def station_option(station):
    """FHEMWEB dropdown value without spaces and commas: 11035_Wien-Hohe_Warte_3km"""
    name = station["name"].title()
    for char in " ,:/":
        name = name.replace(char, "_")
    while "__" in name:
        name = name.replace("__", "_")
    return f"{station['id']}_{name}_{station['distance']:.0f}km"


def option_station_id(option):
    """station id of a dropdown value (or of a plain id)"""
    return str(option).split("_", 1)[0].strip()


def parse_station_values(data, parameter_map):
    """(observation time, {reading: value}) of the current station data"""
    timestamps = data.get("timestamps") or []
    features = data.get("features") or []
    if not timestamps or not features:
        raise GeoSphereError("station sent no data")
    parameters = features[0].get("properties", {}).get("parameters", {})
    values = {}
    for reading, name in parameter_map.items():
        entry = parameters.get(name) or {}
        series = entry.get("data") or []
        value = _float(series[-1]) if series else None
        if value is None:
            continue
        if reading in KMH_READINGS:
            value = value * 3.6
        if reading == "sunshine_10min":
            # seconds of sunshine -> minutes
            value = value / 60
        values[reading] = value
    return parse_time(timestamps[-1]), values


def compass(degrees, lang):
    if degrees is None:
        return "-"
    names = COMPASS.get(lang, COMPASS["en"])
    return names[int((degrees % 360) / 45 + 0.5) % 8]


# --- timeseries (nowcast, forecast) ---


def parse_timeseries(data):
    """(timestamps, {parameter: [values]}) of a timeseries response"""
    timestamps = [parse_time(value) for value in data.get("timestamps") or []]
    features = data.get("features") or []
    if not timestamps or not features:
        raise GeoSphereError("no forecast data for this location")
    parameters = features[0].get("properties", {}).get("parameters", {})
    series = {}
    for name, entry in parameters.items():
        values = [_float(v) for v in (entry or {}).get("data") or []]
        values += [None] * (len(timestamps) - len(values))
        series[name] = values
    return timestamps, series


def rain_outlook(timestamps, series, now, threshold=0.05, step_minutes=15):
    """rain of the nowcast: is it raining, when does it start/end, how much.

    rr is the precipitation (mm) of each 15 minute step starting at the
    timestamp. threshold: mm per step which count as rain."""
    rr = series.get("rr") or []
    pt = series.get("pt") or []
    step = timedelta(minutes=step_minutes)
    steps = []
    for idx, time in enumerate(timestamps):
        # the step which is running now and everything after it
        if time + step <= now or idx >= len(rr):
            continue
        steps.append((time, rr[idx] or 0.0, pt[idx] if idx < len(pt) else None))
    if not steps:
        raise GeoSphereError("nowcast has no current data")

    def minutes(time):
        return max(0, round((time - now).total_seconds() / 60))

    def amount(hours):
        end = now + timedelta(hours=hours)
        return sum(value for time, value, _ in steps if time < end)

    raining_now = steps[0][1] >= threshold
    start = end = None
    rain_type = None
    peak = 0.0
    for time, value, ptype in steps:
        wet = value >= threshold
        if wet:
            peak = max(peak, value)
            if rain_type is None and ptype is not None and int(ptype) != 255:
                rain_type = int(ptype)
        if raining_now:
            if not wet and end is None:
                end = time
        elif wet and start is None:
            start = time
    return {
        "raining": raining_now,
        "starts_in": None if raining_now or start is None else minutes(start),
        "ends_in": None if not raining_now or end is None else minutes(end),
        "next_hour": amount(1),
        "next_2h": amount(2),
        "horizon": minutes(steps[-1][0] + step),
        "type": rain_type,
        # mm per hour of the strongest step
        "intensity": peak * 60 / step_minutes,
    }


def intensity_text(mm_per_hour, lang):
    if mm_per_hour < 2.5:
        return "leicht" if lang == "de" else "light"
    if mm_per_hour < 7.6:
        return "mäßig" if lang == "de" else "moderate"
    return "stark" if lang == "de" else "heavy"


def rain_summary(outlook, lang):
    """short text: "Regen in 20 min (leicht)" / "dry for the next 3 h" """
    kind = text(PRECIPITATION_TYPES, outlook["type"], lang, None)
    if kind is None:
        kind = "Niederschlag" if lang == "de" else "precipitation"
    strength = intensity_text(outlook["intensity"], lang)
    hours = max(1, round(outlook["horizon"] / 60))
    if outlook["raining"]:
        if outlook["ends_in"] is None:
            if lang == "de":
                return f"{kind} ({strength}), noch mindestens {hours} h"
            return f"{kind} ({strength}) for at least {hours} h"
        if lang == "de":
            return f"{kind} ({strength}), endet in {outlook['ends_in']} min"
        return f"{kind} ({strength}), ends in {outlook['ends_in']} min"
    if outlook["starts_in"] is not None:
        if lang == "de":
            return f"{kind} in {outlook['starts_in']} min ({strength})"
        return f"{kind} in {outlook['starts_in']} min ({strength})"
    if lang == "de":
        return f"trocken in den nächsten {hours} h"
    return f"dry for the next {hours} h"


def _day_symbol(symbols):
    """most frequent symbol of the daytime hours, the worse one on a tie"""
    symbols = [int(s) for s in symbols if s is not None]
    if not symbols:
        return None
    counts = Counter(symbols)
    return max(counts, key=lambda s: (counts[s], s))


def forecast_days(timestamps, series, now, days=3):
    """per local day: min/max temperature, precipitation, sunshine hours,
    global radiation (kWh/m², for PV), max gust, weather symbol"""
    today = now.astimezone().date()
    result = []
    for offset in range(days):
        day = today + timedelta(days=offset)
        idxs = [i for i, t in enumerate(timestamps) if t.astimezone().date() == day]
        if offset == 0:
            # rest of today
            idxs = [i for i in idxs if timestamps[i] >= now - timedelta(hours=1)]
        if not idxs:
            continue

        def values(name, idxs=idxs):
            data = series.get(name) or []
            return [data[i] for i in idxs if i < len(data) and data[i] is not None]

        temps = values("2t")
        daytime = [i for i in idxs if 7 <= timestamps[i].astimezone().hour <= 19]
        result.append(
            {
                "date": day,
                "hours": len(idxs),
                "temp_min": min(temps) if temps else None,
                "temp_max": max(temps) if temps else None,
                "rain": sum(values("tp")),
                "sunshine": sum(values("sund")) / 3600,
                "radiation": sum(values("ssrd")) / 1000,
                "gust": max(values("10fg"), default=None),
                "symbol": _day_symbol(values("sy", daytime or idxs)),
            }
        )
    return result


def forecast_hours(timestamps, series, now, count=12):
    """the next count hours (from the running hour on)"""
    result = []
    for idx, time in enumerate(timestamps):
        if time + timedelta(hours=1) <= now:
            continue
        entry = {"time": time}
        for name in FORECAST_PARAMETERS:
            data = series.get(name) or []
            entry[name] = data[idx] if idx < len(data) else None
        result.append(entry)
        if len(result) >= count:
            break
    return result


# --- warnings ---


def _warning_time(raw, local):
    if raw not in (None, ""):
        return datetime.fromtimestamp(int(raw), tz=timezone.utc)
    if local:
        # "27.03.2023 08:00" Austrian time
        from zoneinfo import ZoneInfo

        return datetime.strptime(local, "%d.%m.%Y %H:%M").replace(
            tzinfo=ZoneInfo("Europe/Vienna")
        )
    return None


def parse_warnings(data):
    """(municipality, [warnings sorted by level desc, start])"""
    if data.get("type") == "error":
        raise OutsideAustria(data.get("msg") or "no Austrian municipality")
    properties = data.get("properties") or {}
    location = (properties.get("location") or {}).get("properties") or {}
    warnings = []
    for item in properties.get("warnings") or []:
        props = item.get("properties") or {}
        raw = props.get("rawinfo") or {}
        try:
            warnings.append(
                {
                    "id": str(props.get("warnid", "")),
                    "revision": str(props.get("chgid", "")),
                    "type": int(props.get("warntypid")),
                    "level": int(props.get("warnstufeid")),
                    "start": _warning_time(raw.get("start"), props.get("begin")),
                    "end": _warning_time(raw.get("end"), props.get("end")),
                    "text": (props.get("text") or "").strip(),
                    "impacts": (props.get("auswirkungen") or "").strip(),
                    "recommendations": (props.get("empfehlungen") or "").strip(),
                }
            )
        except (TypeError, ValueError):
            continue
    warnings.sort(
        key=lambda w: (
            -w["level"],
            w["start"] or datetime.max.replace(tzinfo=timezone.utc),
        )
    )
    return location.get("name") or "", warnings


def local_time(value, lang, now=None):
    """"14:00" today, otherwise "Mi 14:00" """
    if value is None:
        return "-"
    local = value.astimezone()
    today = (now or datetime.now(timezone.utc)).astimezone().date()
    if local.date() == today:
        return local.strftime("%H:%M")
    day = WEEKDAYS.get(lang, WEEKDAYS["en"])[local.weekday()]
    return f"{day} {local.strftime('%H:%M')}"


def warning_title(warning, lang):
    level = text(WARNING_LEVELS, warning["level"], lang)
    kind = text(WARNING_TYPES, warning["type"], lang)
    if lang == "de":
        return f"Warnung {kind} ({level})"
    return f"{kind.capitalize()} warning ({level})"
