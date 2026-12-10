"""Address -> coordinates for modules which need a location
(e.g. weather), so users enter an address instead of coordinates.

    from ..core import geocoding

    async with aiohttp.ClientSession() as session:
        place = await geocoding.resolve(session, "Stephansplatz 1, Wien", "de")
        # {"latitude": 48.2085, "longitude": 16.3721, "name": "Wien, Österreich"}

Nominatim (OpenStreetMap) finds addresses, the Open-Meteo geocoding API
(fallback) only place names. "LAT,LON" is used as it is.
"""

import math
import re

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OPEN_METEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
# Nominatim usage policy: identifying user agent, max 1 request per second
# (fhempy resolves a location once and keeps it)
USER_AGENT = "fhempy (github.com/fhempy/fhempy)"
PLACE_KEYS = ["city", "town", "village", "municipality", "suburb", "county", "state"]
COORDINATES = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*[,;]\s*(-?\d+(?:\.\d+)?)\s*$")


class GeocodingError(Exception):
    pass


def parse_coordinates(text):
    """(lat, lon) for "48.2,16.37", otherwise None"""
    match = COORDINATES.match(str(text or ""))
    if not match:
        return None
    lat, lon = float(match.group(1)), float(match.group(2))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def distance_km(lat1, lon1, lat2, lon2):
    """great-circle distance (haversine)"""
    rlat1, rlat2 = math.radians(lat1), math.radians(lat2)
    dlat = rlat2 - rlat1
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon / 2) ** 2
    )
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(a)))


async def _get_json(session, url, params, headers=None):
    async with session.get(url, params=params, headers=headers) as resp:
        if resp.status != 200:
            raise GeocodingError(f"HTTP error {resp.status} from {url}")
        return await resp.json(content_type=None)


async def search_nominatim(session, query, lang="en"):
    data = await _get_json(
        session,
        NOMINATIM_URL,
        {
            "q": query,
            "format": "jsonv2",
            "limit": 1,
            "addressdetails": 1,
            "accept-language": lang,
        },
        headers={"User-Agent": USER_AGENT},
    )
    if not data:
        return None
    res = data[0]
    address = res.get("address", {})
    place = next((address[key] for key in PLACE_KEYS if key in address), None)
    name = ", ".join(part for part in [place, address.get("country")] if part)
    return {
        "latitude": float(res["lat"]),
        "longitude": float(res["lon"]),
        "name": name or res.get("display_name", query),
        "country_code": str(address.get("country_code", "")).lower(),
    }


async def search_open_meteo(session, query, lang="en"):
    data = await _get_json(
        session,
        OPEN_METEO_URL,
        {"name": query, "count": 1, "language": lang, "format": "json"},
    )
    results = data.get("results") or []
    if not results:
        return None
    res = results[0]
    name = ", ".join(part for part in [res.get("name"), res.get("country")] if part)
    return {
        "latitude": float(res["latitude"]),
        "longitude": float(res["longitude"]),
        "name": name,
        "country_code": str(res.get("country_code", "")).lower(),
    }


async def resolve(session, query, lang="en", logger=None):
    """{"latitude", "longitude", "name", "country_code"} for an address,
    a place name or "LAT,LON". Raises GeocodingError if nothing is found."""
    coordinates = parse_coordinates(query)
    if coordinates:
        return {
            "latitude": coordinates[0],
            "longitude": coordinates[1],
            "name": f"{coordinates[0]:.4f},{coordinates[1]:.4f}",
            "country_code": "",
        }
    location = None
    try:
        location = await search_nominatim(session, query, lang)
    except Exception as exc:
        if logger:
            logger.warning(f"Nominatim search failed ({exc}), using Open-Meteo")
    if location is None:
        location = await search_open_meteo(session, query, lang)
    if location is None:
        raise GeocodingError(f"Location '{query}' not found")
    return location
