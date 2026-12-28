import logging
from datetime import datetime, timedelta, timezone

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

NAME = "testgeosphere"

STATION_META = {
    "parameters": [
        {"name": n, "unit": u}
        for n, u in [
            ("TL", "°C"),
            ("RF", "%"),
            ("TP", "°C"),
            ("P", "hPa"),
            ("PRED", "hPa"),
            ("FF", "m/s"),
            ("FFX", "m/s"),
            ("DD", "°"),
            ("RR", "mm"),
            ("SO", "s"),
            ("GLOW", "W/m²"),
            ("SCHNEE", "cm"),
        ]
    ],
    "stations": [
        {"id": 11035, "name": "WIEN/HOHE WARTE", "lat": 48.2486, "lon": 16.3564,
         "altitude": 198.0, "state": "Wien", "is_active": True},
        {"id": 11034, "name": "WIEN-INNERE STADT", "lat": 48.1983, "lon": 16.3669,
         "altitude": 177.0, "state": "Wien", "is_active": True},
        {"id": 11240, "name": "GRAZ-FLUGHAFEN", "lat": 46.9933, "lon": 15.4397,
         "altitude": 340.0, "state": "Steiermark", "is_active": True},
        {"id": 99999, "name": "CLOSED", "lat": 48.2085, "lon": 16.3721,
         "altitude": 170.0, "state": "Wien", "is_active": False},
    ],
}


def station_data():
    values = {"TL": 4.2, "RF": 81, "TP": 1.1, "P": 990.2, "PRED": 1015.3,
              "FF": 5.0, "FFX": 12.5, "DD": 300, "RR": 0.2, "SO": 300,
              "GLOW": 55, "SCHNEE": None}
    return {
        "timestamps": ["2026-12-10T19:50+00:00"],
        "features": [{"properties": {"station": "11034", "parameters": {
            k: {"name": k, "unit": "x", "data": [v]} for k, v in values.items()
        }}}],
    }


def iso(time):
    return time.isoformat(timespec="minutes")


def nowcast_data(now):
    start = now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)
    times = [start + timedelta(minutes=15 * i) for i in range(-1, 12)]
    rr = [0.0, 0.0, 0.0, 0.2, 0.4, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    pt = [255, 255, 255, 1, 1, 1, 255, 255, 255, 255, 255, 255, 255]
    return start, {
        "timestamps": [iso(t) for t in times],
        "features": [{"properties": {"parameters": {
            "rr": {"unit": "kg m-2", "data": rr},
            "pt": {"unit": "1", "data": pt},
        }}}],
    }


def forecast_data(now):
    start = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)
    times = [start + timedelta(hours=i) for i in range(72)]
    n = len(times)
    return {
        "timestamps": [iso(t) for t in times],
        "features": [{"properties": {"parameters": {
            "2t": {"data": [float(i % 24) for i in range(n)]},
            "2r": {"data": [80] * n},
            "tp": {"data": [0.5] * n},
            "sy": {"data": [3] * n},
            "tcc": {"data": [60] * n},
            "ssrd": {"data": [100] * n},
            "sund": {"data": [1800] * n},
            "10fg": {"data": [10] * n},
        }}}],
    }


def warnings_data(now):
    return {
        "type": "Feature",
        "properties": {
            "location": {"properties": {"gemeindenr": "90001", "name": "Wien", "urlname": "wien"}},
            "warnings": [
                {"properties": {
                    "warnid": 1, "chgid": 7, "verlaufid": 1, "warntypid": 1, "warnstufeid": 1,
                    "rawinfo": {"start": str(int(now.timestamp()) - 3600),
                                "end": str(int(now.timestamp()) + 7200)},
                    "text": "Windspitzen bis 70 km/h",
                    "auswirkungen": "Äste können brechen",
                    "empfehlungen": "Gegenstände sichern",
                }},
                {"properties": {
                    "warnid": 2, "chgid": 3, "verlaufid": 1, "warntypid": 4, "warnstufeid": 2,
                    "begin": (now + timedelta(hours=5)).astimezone().strftime("%d.%m.%Y %H:%M"),
                    "end": (now + timedelta(hours=9)).astimezone().strftime("%d.%m.%Y %H:%M"),
                    "text": "Glatteis",
                }},
            ],
        },
    }


@pytest.fixture(autouse=True)
def clean_attributes():
    yield
    mock_fhem.attributes.pop("global", None)
    mock_fhem.attributes.pop(NAME, None)


async def define_device(
    mocker, args=("Stephansplatz 1,", "Wien"), attrs=None, global_attrs=None
):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("geosphere")
    from fhempy.lib.geosphere.geosphere import geosphere

    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = dict(attrs or {})
    mock_fhem.attributes["global"] = {"language": "DE", **(global_attrs or {})}
    device = geosphere(logging.getLogger(__name__))
    mocker.patch.object(device, "poll", lambda *a, **k: None)
    await device.Define({"NAME": NAME, "FHEMPYTYPE": "geosphere"},
                        ["testgeosphere", "fhempy", "geosphere", *args], {})
    return device


def mock_api(mocker, device, now, warnings=None):
    from fhempy.lib.core import geocoding
    from fhempy.lib.geosphere import api

    calls = []

    async def resolve(session, query, lang="en", logger=None):
        calls.append(("geocode", query))
        return {"latitude": 48.2085, "longitude": 16.3721, "name": "Wien, Österreich",
                "country_code": "at"}

    async def get_json(url, params=None):
        calls.append((url, params))
        if url == api.STATION_META_URL:
            return STATION_META
        if url == api.STATION_URL:
            return station_data()
        if url == api.NOWCAST_URL:
            return nowcast_data(now)[1]
        if url == api.FORECAST_URL:
            return forecast_data(now)
        if url.endswith("getWarningsForCoords"):
            if isinstance(warnings, Exception):
                raise warnings
            return warnings if warnings is not None else warnings_data(now)
        raise AssertionError(url)

    async def head(url):
        calls.append(("head", url))
        return "Wed, 10 Dec 2026 19:00:00 CET"

    published = []

    async def publish(hash, key, title, message="", **fields):
        published.append((key, title, fields))

    withdrawn = []

    async def withdraw(hash, key):
        withdrawn.append(key)

    mocker.patch.object(geocoding, "resolve", resolve)
    mocker.patch.object(device, "_get_json", get_json)
    mocker.patch.object(device, "_head_modified", head)
    mocker.patch("fhempy.lib.core.notify.publish", publish)
    mocker.patch("fhempy.lib.core.notify.withdraw", withdraw)
    return calls, published, withdrawn


@pytest.mark.asyncio
async def test_station_values_nearest_station(mocker):
    device = await define_device(mocker)
    calls, _, _ = mock_api(mocker, device, datetime.now(timezone.utc))
    assert device._definition == "Stephansplatz 1, Wien"

    await device.update_station()

    r = mock_fhem.readings[NAME]
    assert ("geocode", "Stephansplatz 1, Wien") in calls
    assert r["location"] == "Wien, Österreich"
    # inactive station 99999 is closer but not used
    assert r["station_id"] == "11034"
    assert r["station_name"] == "WIEN-INNERE STADT"
    assert r["station_distance"] == "1.2"
    assert r["temperature"] == "4.2"
    assert r["humidity"] == "81"
    assert r["wind_speed"] == "18.0"
    assert r["wind_gust"] == "45.0"
    assert r["wind_direction_text"] == "NW"
    assert r["sunshine_10min"] == "5.0"
    assert r["pressure_sealevel"] == "1015.3"
    assert "snow_depth" not in r
    assert r["state"] == "4.2 °C"
    assert r["stations_nearby"].startswith("WIEN-INNERE STADT (1 km), WIEN/HOHE WARTE")
    station_call = [c for c in calls if c[0] == "https://dataset.api.hub.geosphere.at/v1/station/current/tawes-v1-10min"][0]
    assert station_call[1]["station_ids"] == "11034"
    assert "TL" in station_call[1]["parameters"]
    # dropdown with the stations nearby
    opts = device._conf_set["station"]["options"].split(",")
    assert opts[0] == "auto"
    assert opts[1] == "11034_Wien-Innere_Stadt_1km"

    # location and station list are loaded once
    await device.update_station()
    assert len([c for c in calls if c[0] == "geocode"]) == 1


@pytest.mark.asyncio
async def test_station_from_attr_and_set(mocker):
    device = await define_device(mocker, attrs={"station": "11035"})
    mock_api(mocker, device, datetime.now(timezone.utc))
    await device.update_station()
    assert mock_fhem.readings[NAME]["station_id"] == "11035"

    mock_fhem.command_attr.clear()
    await device.Set(device.hash, [NAME, "station", "11240_Graz-Flughafen_165km"], {})
    assert mock_fhem.command_attr == [f"{NAME} station 11240"]


@pytest.mark.asyncio
async def test_location_from_global(mocker):
    device = await define_device(
        mocker, args=(), global_attrs={"latitude": "47.07", "longitude": "15.44"}
    )
    assert await device._location_query() == "47.07,15.44"
    # polls started, no "location missing" state
    assert "state" not in mock_fhem.readings.get(NAME, {})


@pytest.mark.asyncio
async def test_no_location(mocker):
    await define_device(mocker, args=())
    assert mock_fhem.readings[NAME]["state"] == f"Standort fehlt: set {NAME} location <Adresse>"


@pytest.mark.asyncio
async def test_set_location_sets_attr(mocker):
    device = await define_device(mocker)
    mock_fhem.command_attr.clear()
    await device.Set(device.hash, [NAME, "location", "Hauptplatz", "1,", "Graz"], {})
    assert mock_fhem.command_attr == [f"{NAME} location Hauptplatz 1, Graz"]


@pytest.mark.asyncio
async def test_nowcast_rain_starts(mocker):
    now = datetime.now(timezone.utc)
    device = await define_device(mocker)
    mock_api(mocker, device, now)
    await device.update_nowcast()

    start, _ = nowcast_data(now)
    expected = max(0, round((start + timedelta(minutes=30) - now).total_seconds() / 60))
    r = mock_fhem.readings[NAME]
    assert r["rain_now"] == "no"
    assert r["rain_starts_in"] == str(expected)
    assert r["rain_ends_in"] == "-"
    assert r["rain_type"] == "Regen"
    assert r["rain_forecast"] == f"Regen in {expected} min (leicht)"
    assert r["rain_next_2h"] == "0.9"


def test_rain_outlook_raining_and_dry():
    from fhempy.lib.geosphere import api

    now = datetime(2026, 12, 10, 12, 5, tzinfo=timezone.utc)
    times = [datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=15 * i) for i in range(8)]
    out = api.rain_outlook(times, {"rr": [1, 2, 0, 0, 0, 0, 0, 0], "pt": [5] * 8}, now)
    assert out["raining"] and out["ends_in"] == 25 and out["starts_in"] is None
    assert out["intensity"] == 8.0
    assert api.rain_summary(out, "en") == "snow (heavy), ends in 25 min"
    dry = api.rain_outlook(times, {"rr": [0] * 8}, now)
    assert api.rain_summary(dry, "de") == "trocken in den nächsten 2 h"
    assert api.rain_summary(dry, "en") == "dry for the next 2 h"


@pytest.mark.asyncio
async def test_forecast(mocker):
    now = datetime.now(timezone.utc)
    device = await define_device(mocker)
    mock_api(mocker, device, now)
    await device.update_forecast()

    r = mock_fhem.readings[NAME]
    tomorrow = (now.astimezone() + timedelta(days=1)).date()
    assert r["fc_tomorrow_date"] == tomorrow.isoformat()
    assert r["fc_tomorrow_rain"] == "12.0"
    assert r["fc_tomorrow_sunshine"] == "12.0"
    assert r["fc_tomorrow_radiation"] == "2.40"
    assert r["fc_tomorrow_wind_gust"] == "36"
    assert r["fc_tomorrow_weather"] == "Wolkig"
    assert r["fc_tomorrow_temp_min"] == "0.0"
    assert r["fc_tomorrow_temp_max"] == "23.0"
    assert r["fc_h00_clouds"] == "60"
    assert r["fc_h00_radiation"] == "100"
    assert "fc_h11_time" in r and "fc_h12_time" not in r


@pytest.mark.asyncio
async def test_warnings_readings_and_notifications(mocker):
    now = datetime.now(timezone.utc)
    device = await define_device(mocker)
    calls, published, withdrawn = mock_api(mocker, device, now)
    mocker.patch.object(device, "_location", {"latitude": 48.2, "longitude": 16.37, "name": "Wien, Österreich"})
    others = mocker.patch("fhempy.lib.core.notify.withdraw_others", mocker.AsyncMock())

    await device.update_warnings()
    # warnings which ended while fhempy didn't run
    others.assert_awaited_once()
    _, prefix, keep = others.await_args.args
    assert prefix == "warning_" and sorted(keep) == ["warning_1", "warning_2"]
    r = mock_fhem.readings[NAME]
    assert r["municipality"] == "Wien"
    assert r["warning_count"] == "2"
    assert r["warning_level"] == "2"
    assert r["warning_color"] == "orange"
    # highest level first
    assert r["warning_1_type"] == "Glatteis"
    assert r["warning_2_type"] == "Sturm"
    assert r["warning_2_text"] == "Windspitzen bis 70 km/h"
    assert "Warnung Glatteis (orange)" in r["state"]
    keys = [p[0] for p in published]
    assert keys == ["warning_2", "warning_1"]
    assert published[0][2]["level"] == "warning"
    assert published[1][2]["level"] == "info"
    assert "Gegenstände sichern" in published[1][2]["details"]

    # same warning status: nothing loaded again
    n = len(calls)
    await device.update_warnings()
    assert [c[0] for c in calls[n:]] == ["head"]

    # warnings over: withdrawn, readings deleted
    device._warn_status = None
    mock_api(mocker, device, now, warnings={"type": "Feature", "properties": {
        "location": {"properties": {"name": "Wien"}}, "warnings": []}})
    deleted = []

    async def delete_reading(hash, deldef):
        deleted.append(deldef)

    mocker.patch("fhempy.lib.fhem.CommandDeleteReading", delete_reading)
    withdrawn_now = []

    async def withdraw(hash, key):
        withdrawn_now.append(key)

    mocker.patch("fhempy.lib.core.notify.withdraw", withdraw)
    await device.update_warnings()
    assert sorted(withdrawn_now) == ["warning_1", "warning_2"]
    assert mock_fhem.readings[NAME]["warning_level"] == "0"
    assert deleted == [f"{NAME} warning_1_.*", f"{NAME} warning_2_.*"]


@pytest.mark.asyncio
async def test_warnings_outside_austria_stop(mocker):
    from fhempy.lib.geosphere import api

    device = await define_device(mocker)
    mock_api(mocker, device, datetime.now(timezone.utc), warnings=api.OutsideAustria("x"))
    mocker.patch.object(device, "_location", {"latitude": 48.1, "longitude": 11.5, "name": "München"})
    await device.update_warnings()
    assert device._warnings_unavailable
    assert mock_fhem.readings[NAME]["warnings"] == "nur in Österreich"


def test_geocoding_helpers():
    from fhempy.lib.core import geocoding

    assert geocoding.parse_coordinates("48.21, 16.37") == (48.21, 16.37)
    assert geocoding.parse_coordinates("Wien") is None
    assert geocoding.parse_coordinates("100,10") is None
    assert round(geocoding.distance_km(48.2085, 16.3721, 47.0707, 15.4395)) == 145
