import asyncio
import html
import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlunsplit

import pytest
import pytest_asyncio
from tests.utils import mock_fhem

NAME = "teststrom"
USERNAME = "max.muster@example.com"
PASSWORD = "Geheim 123"
MP_HOUSE = "AT0090000000000000000000000012345"
MP_PUMP = "AT0090000000000000000000000054321"
# fixed "now": Wednesday 17 Dec 2026, 21:30 in Vienna
NOW = datetime(2026, 12, 17, 20, 30, tzinfo=timezone.utc)


def value_ids(pv):
    ids = [
        {"identifier": "1-0:1.8.0*H15", "type": "MeterReadingSequence",
         "measuringIntervalSeconds": 900},
        {"identifier": "1-0:1.8.1*H24", "type": "MeterReadingSequence",
         "measuringIntervalSeconds": 86400},
        {"identifier": "1-0:1.8.2*H24", "type": "MeterReadingSequence",
         "measuringIntervalSeconds": 86400},
    ]
    if pv:
        ids += [
            {"identifier": "1-0:2.8.0*H15", "type": "MeterReadingSequence",
             "measuringIntervalSeconds": 900},
            {"identifier": "1-0:2.8.1*H24", "type": "MeterReadingSequence",
             "measuringIntervalSeconds": 86400},
        ]
    return ids


def local_midnight_utc(day):
    from fhempy.lib.netzburgenland_smartmeter import api

    return api.local_midnight(day).astimezone(timezone.utc)


def begin_of_month(year, month):
    return local_midnight_utc(date(year, month, 1))


class FakePortal:
    def __init__(self):
        self.password = PASSWORD
        self.logins = 0
        self.tries = 0
        self.expire_next = False
        self.calls = []
        self.must_change = False
        self.no_monthly = False
        self.nothing = False
        self.down = False

    def app(self):
        from aiohttp import web

        app = web.Application()
        app.router.add_post("/api/account/login", self.login)
        app.router.add_get("/api/{type}/values/normal", self.values)
        app.router.add_get("/api/maxPower/{type}", self.max_power)
        return app

    async def login(self, request):
        from aiohttp import web

        self.tries += 1
        body = await request.json()
        assert body["usernameOrEMail"] == USERNAME
        if body["password"] != self.password:
            return web.json_response(
                {"success": False, "data": None, "message": json.dumps(
                    {"errorCode": "ErrCodeUserPasswordInvalid", "status": 401})},
                status=400,
            )
        if self.must_change:
            return web.json_response({"success": False, "mustChangePassword": True})
        self.logins += 1
        return web.json_response({
            "success": True,
            "data": {"linkedAccounts": [{
                "identifier": "ACC1",
                "token": f"Bearer token{self.logins}",
                "operModesAtMeterPts": [
                    {"meteringPointIdentifier": MP_HOUSE, "category": "Consumption",
                     "address": {"street": "Hauptstraße", "houseNumber": "1",
                                 "postalCode": "7000", "city": "Eisenstadt"},
                     "valueIdentifiers": value_ids(True)},
                    {"meteringPointIdentifier": MP_PUMP, "category": "Consumption",
                     "address": {}, "valueIdentifiers": value_ids(False)},
                ],
            }]},
        })

    def _check_auth(self, request):
        from aiohttp import web

        if self.expire_next:
            self.expire_next = False
            raise web.HTTPUnauthorized()
        assert request.headers["Authorization"] == f"Bearer token{self.logins}"

    async def values(self, request):
        from aiohttp import web

        self._check_auth(request)
        if self.down:
            return web.json_response({}, status=503)
        q = request.query
        self.calls.append((q["meteringPointIdentifier"], q["valueIdentifier"],
                           q["timeParameter"]))
        assert q["from"].endswith("Z") and q["to"].endswith("Z")
        start = datetime.fromisoformat(q["from"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(q["to"].replace("Z", "+00:00"))
        vid = q["valueIdentifier"]
        if self.nothing:
            return web.json_response([{"valueIdentifier": vid, "data": []}])
        feed = ":2.8." in vid
        data = []
        if q["timeParameter"] == "monthly":
            if self.no_monthly:
                return web.json_response({"message": "not supported"}, status=500)
            from fhempy.lib.netzburgenland_smartmeter import api

            local = start.astimezone(api.TZ)
            year, month = local.year, local.month
            value = {"1.8.1*H24": 250.0, "1.8.2*H24": 50.0, "2.8.1*H24": 100.0}
            while begin_of_month(year, month) < end and (year, month) <= (2026, 12):
                begin = api.local_midnight(datetime(year, month, 1)).astimezone(
                    timezone.utc
                )
                data.append({"startTimestamp": begin.isoformat().replace("+00:00", "Z"),
                             "value": value.get(vid[-9:], 1.0), "status": "W"})
                year, month = (year, month + 1) if month < 12 else (year + 1, 1)
        elif q["timeParameter"] == "daily":
            from fhempy.lib.netzburgenland_smartmeter import api

            day = start.astimezone(api.TZ).date()
            last = (NOW.astimezone(api.TZ) - timedelta(days=1)).date()
            while day <= last and local_midnight_utc(day) < end:
                begin = local_midnight_utc(day)
                if vid.endswith("1.8.1*H24"):
                    value, reading = 8.0, 40000 + day.toordinal() % 1000
                elif vid.endswith("1.8.2*H24"):
                    value, reading = 2.0, 1000.5
                elif vid.endswith("2.8.1*H24"):
                    value, reading = 5.0, 300.0
                else:
                    value, reading = 99.0, None
                data.append({"startTimestamp": begin.isoformat().replace("+00:00", "Z"),
                             "endTimestamp": (begin + timedelta(days=1)).isoformat(),
                             "value": value, "reading": reading, "status": "W"})
                day += timedelta(days=1)
        else:
            # 15 minute values up to 2 hours ago, 0.25 kWh each (1 kW)
            t = start
            reading = 50000.0 if not feed else 700.0
            while t + timedelta(minutes=15) <= min(end, NOW - timedelta(hours=2)):
                reading += 0.25 if not feed else 0.1
                data.append({"startTimestamp": t.isoformat().replace("+00:00", "Z"),
                             "endTimestamp": (t + timedelta(minutes=15)).isoformat(),
                             "value": 0.25 if not feed else 0.1,
                             "reading": round(reading, 3), "status": "W"})
                t += timedelta(minutes=15)
        return web.json_response([{"name": "Verbrauch", "valueIdentifier": vid,
                                   "data": data}])

    async def max_power(self, request):
        from aiohttp import web

        self._check_auth(request)
        return web.json_response({"value": 7.25, "startTimestamp": "2026-12-03T17:00:00Z",
                                  "endTimestamp": "2026-12-03T17:15:00Z", "status": "W"})


@pytest_asyncio.fixture
async def portal(mocker):
    from aiohttp.test_utils import TestServer

    from fhempy.lib.netzburgenland_smartmeter import api

    fake = FakePortal()
    server = TestServer(fake.app())
    await server.start_server()
    mocker.patch.object(api, "API_BASE", str(server.make_url("/")))
    yield fake
    await server.close()


DEVICES = []


@pytest_asyncio.fixture(autouse=True)
async def clean_attributes(tmp_path, monkeypatch):
    # the values are stored below the working directory
    monkeypatch.chdir(tmp_path)
    yield
    while DEVICES:
        await DEVICES.pop().Undefine(None)
    mock_fhem.attributes.pop(NAME, None)
    mock_fhem.attributes.pop("global", None)


async def define(mocker, attrs=None, lang="DE"):
    mock_fhem.mock_module(mocker)
    from fhempy.lib.netzburgenland_smartmeter import netzburgenland_smartmeter as mod

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW.astimezone(tz) if tz else NOW

    mocker.patch.object(mod, "datetime", FixedDatetime)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = dict(attrs or {})
    mock_fhem.attributes["global"] = {"language": lang}
    device = mod.netzburgenland_smartmeter(logging.getLogger(__name__))
    polls = []
    mocker.patch.object(device, "poll", lambda *a, **k: polls.append((a, k)) or object())
    mocker.patch.object(device, "cancel_async_task", lambda task: None)
    await device.Define({"NAME": NAME, "FHEMPYTYPE": "netzburgenland_smartmeter"},
                        [NAME, "fhempy", "netzburgenland_smartmeter", USERNAME,
                         *PASSWORD.split(" ")], {})
    DEVICES.append(device)
    return device, polls


@pytest.mark.asyncio
async def test_readings(mocker, portal):
    device, polls = await define(mocker)
    assert len(polls) == 1
    await device.update()
    r = mock_fhem.readings[NAME]
    assert r["metering_point"] == MP_HOUSE
    assert r["address"] == "Hauptstraße 1, 7000 Eisenstadt"
    assert MP_PUMP in r["metering_points"]
    # daily series 1.8.1 + 1.8.2 = 10 kWh per day
    assert r["energy_yesterday"] == "10"
    # today: 00:00 to 19:30 local (values lag 2 hours) = 78 quarter hours
    assert r["energy_today"] == "19.5"
    assert r["energy_month"] == "179.5"
    assert r["energy_last_month"] == "300"
    assert r["energy_year"] == "3519.5"
    assert r["power_last"] == "1"
    assert r["last_value"] == "2026-12-17 19:30"
    assert r["meter_reading"] == str(50000 + 0.25 * (6 * 96 + 78))
    assert r["power_max_month"] == "7.25"
    assert r["power_max_month_time"] == "2026-12-03 18:00"
    assert r["feedin_energy_yesterday"] == "5"
    assert r["feedin_energy_today"] == "7.8"
    assert r["state"] == "Verbrauch gestern 10 kWh, Einspeisung gestern 5 kWh"
    assert portal.logins == 1
    # no daily query of the 15 minute series when daily series exist
    assert (MP_HOUSE, "1-0:1.8.0*H15", "daily") not in portal.calls


@pytest.mark.asyncio
async def test_second_metering_point_from_attr(mocker, portal):
    device, _ = await define(mocker, attrs={"metering_point": MP_PUMP}, lang="EN")
    await device.update()
    r = mock_fhem.readings[NAME]
    assert r["metering_point"] == MP_PUMP
    assert "feedin_energy_today" not in r
    assert r["state"] == "consumption yesterday 10 kWh"
    assert {c[0] for c in portal.calls} == {MP_PUMP}


@pytest.mark.asyncio
async def test_relogin_when_token_expired(mocker, portal):
    device, _ = await define(mocker)
    await device.update()
    portal.expire_next = True
    await device.update()
    assert portal.logins == 2
    assert mock_fhem.readings[NAME]["energy_yesterday"] == "10"


@pytest.mark.asyncio
async def test_wrong_password_stops_polling(mocker, portal):
    portal.password = "other"
    device, polls = await define(mocker)
    await device.update()
    assert mock_fhem.readings[NAME]["state"] == "login failed: wrong username or password"
    # interval function returns 0: the poll loop ends, no account lock
    interval = polls[0][0][1]
    assert interval() == 0
    portal.password = PASSWORD
    device.set_update(device.hash, {})
    assert interval() == 3600
    await device.update()
    assert mock_fhem.readings[NAME]["energy_yesterday"] == "10"


@pytest.mark.asyncio
async def test_must_change_password(mocker, portal):
    portal.must_change = True
    device, _ = await define(mocker)
    await device.update()
    assert "new password" in mock_fhem.readings[NAME]["state"]


@pytest.mark.asyncio
async def test_portal_down_raises_for_retry(mocker):
    from fhempy.lib.netzburgenland_smartmeter import api

    # closed local port: connection refused
    mocker.patch.object(
        api, "API_BASE", urlunsplit(("http", "127.0.0.1:9", "/", "", ""))
    )
    device, _ = await define(mocker)
    with pytest.raises(api.NetzBurgenlandError):
        await device.update()


def test_metering_points_parsing():
    from fhempy.lib.netzburgenland_smartmeter import api

    points = api.metering_points([{
        "identifier": "A", "operModesAtMeterPts": [
            {"meteringPointIdentifier": MP_HOUSE, "valueIdentifiers": value_ids(True)},
            {"meteringPointIdentifier": MP_HOUSE, "valueIdentifiers": []},
        ]}])
    assert len(points) == 1
    flows = points[0]["flows"]
    assert flows["consumption"]["q15"] == "1-0:1.8.0*H15"
    assert flows["consumption"]["daily"] == ["1-0:1.8.1*H24", "1-0:1.8.2*H24"]
    assert flows["feedin"]["daily"] == ["1-0:2.8.1*H24"]


def test_login_error_messages():
    from fhempy.lib.netzburgenland_smartmeter import api

    assert isinstance(api.login_error(400, {"message": json.dumps(
        {"errorCode": "ErrCodeUserPasswordInvalid"})}), api.LoginError)
    err = api.login_error(503, "")
    assert not isinstance(err, api.LoginError) and "503" in str(err)


@pytest.mark.asyncio
async def test_chart_views_and_get(mocker, portal):
    device, _ = await define(mocker)
    # before the first update: hint instead of a chart
    assert "Noch keine Werte" in device.chart_html()
    await device.update()
    page = device.chart_html()
    for view in ("day", "week", "month", "year"):
        assert f'data-v="{view}"' in page
    assert page.count('data-view="day"') == 7
    assert 'data-label="Heute"' in page and 'data-label="Gestern"' in page
    # weeks and months of the last 12 months, 3 years
    assert page.count('data-view="month"') == 13
    assert 'data-label="Dezember 2026"' in page and 'data-label="Dezember 2025"' in page
    assert 'data-label="KW 51 · 14.12.–20.12."' in page
    assert page.count('data-view="year"') == 3
    assert 'data-label="2024"' in page
    assert 'type="button"' in page and "<script>" in page
    assert 'class="nbsm-tip"' in page
    assert "Verbrauch <b>19.50 kWh</b>" in page and "bis 19:30" in page
    assert "Verbrauch 19:15-19:30: 0.25 kWh (1 kW)" in page
    # year view: monthly values of the portal (250 + 50)
    assert "Verbrauch Jänner 2026: 300 kWh" in page
    assert "Verbrauch Dezember 2026: 300 kWh" in page
    assert "Einspeisung Februar 2025: 100 kWh" in page
    text = await device.get_quarter_hours(device.hash, {"date": ""})
    lines = text.splitlines()
    assert lines[0] == "time  consumption  feedin"
    assert lines[1] == "00:00  0.25  0.1"
    assert lines[-1] == "19:15  0.25  0.1"
    # an older day comes from the portal
    text = await ready(
        lambda: device.get_quarter_hours(device.hash, {"date": "2026-10-01"}),
        "Loading",
    )
    assert text.splitlines()[-1] == "23:45  0.25  0.1"
    portal.nothing = True
    text = await ready(
        lambda: device.get_quarter_hours(device.hash, {"date": "2020-01-01"}),
        "Loading",
    )
    assert "No quarter hour values" in text
    assert "Usage" in await device.get_quarter_hours(device.hash, {"date": "17.12."})


@pytest.mark.asyncio
async def test_year_view_without_monthly_values(mocker, portal):
    portal.no_monthly = True
    device, _ = await define(mocker)
    await device.update()
    assert mock_fhem.readings[NAME]["energy_yesterday"] == "10"
    page = device.chart_html()
    # months summed from the days of the last 12 months (31 days x 10 kWh)
    assert "Verbrauch Jänner 2026: 310 kWh" in page
    assert page.count('data-view="year"') == 2


def test_chart_axis_without_feedin():
    from fhempy.lib.netzburgenland_smartmeter import chart

    assert chart._nice_max(0) == 1.0
    assert chart._nice_max(3.2) == 4
    assert chart._nice_max(0.7) == 0.8
    svg = chart.day_svg({"consumption": {0: 0.5, 95: 1.0}}, "en")
    assert "4 kW" in svg and "Consumption 23:45-24:00" in svg


async def ready(ask, pending='{"pending": true}'):
    """asks again until the answer is there, like the page"""
    for _ in range(100):
        text = await ask()
        if not text.startswith(pending):
            return text
        await asyncio.sleep(0.05)
    raise AssertionError("no answer")


def stamp(*day):
    return int(local_midnight_utc(date(*day)).timestamp())


async def history(device, series, start, end, step):
    params = {"series": series, "from": start, "to": end, "step": step}
    return json.loads(await ready(lambda: device.get_history(device.hash, params)))


@pytest.mark.asyncio
async def test_history_of_the_last_days_needs_no_portal(mocker, portal):
    device, _ = await define(mocker)
    await device.update()
    portal.calls.clear()
    today = stamp(2026, 12, 17)
    answer = await history(device, "consumption", today, today + 86400, "quarter")
    # time of the measurement, not of the update
    assert answer["values"][0] == [today, today + 900, 0.25]
    assert len(answer["values"]) == 78
    assert answer["last"] == today + 78 * 900
    assert "error" not in answer
    week = await history(
        device, "feedin", stamp(2026, 12, 14), stamp(2026, 12, 21), "day"
    )
    # today is the sum of its quarter hours
    assert [v[2] for v in week["values"]] == [5.0, 5.0, 5.0, 7.8]
    year = await history(
        device, "consumption", stamp(2026, 1, 1), stamp(2027, 1, 1), "month"
    )
    assert len(year["values"]) == 12
    assert year["values"][1] == [stamp(2026, 2, 1), stamp(2026, 3, 1), 300.0]
    assert portal.calls == []


@pytest.mark.asyncio
async def test_history_loads_older_values_once(mocker, portal):
    device, _ = await define(mocker)
    await device.update()
    portal.calls.clear()
    # the day with 25 hours
    day, after = stamp(2026, 10, 25), stamp(2026, 10, 26)
    answer = await history(device, "consumption", day, after, "quarter")
    assert len(answer["values"]) == 100
    assert portal.calls == [(MP_HOUSE, "1-0:1.8.0*H15", "original")]
    # the whole week was loaded, also there after a restart
    await device.Undefine(device.hash)
    device, _ = await define(mocker, attrs={"metering_point": MP_HOUSE})
    before = stamp(2026, 10, 19)
    answer = await history(device, "consumption", before, before + 86400, "quarter")
    assert len(answer["values"]) == 96
    assert len(portal.calls) == 1
    old = await history(
        device, "consumption", stamp(2023, 1, 1), stamp(2024, 1, 1), "month"
    )
    assert [v[2] for v in old["values"]] == [300.0] * 12


@pytest.mark.asyncio
async def test_history_months_from_days(mocker, portal):
    portal.no_monthly = True
    device, _ = await define(mocker)
    await device.update()
    old = await history(
        device, "consumption", stamp(2023, 1, 1), stamp(2024, 1, 1), "month"
    )
    assert [v[2] for v in old["values"]][:2] == [310.0, 280.0]


@pytest.mark.asyncio
async def test_history_portal_down_keeps_stored_values(mocker, portal):
    device, _ = await define(mocker)
    await device.update()
    portal.down = True
    start = stamp(2026, 12, 10)
    answer = await history(
        device, "consumption", start, stamp(2026, 12, 12), "quarter"
    )
    assert "antwortet gerade nicht" in answer["error"]
    # only the 11th is part of the regular update
    assert len(answer["values"]) == 96
    # asked again as soon as the portal is back
    portal.down = False
    answer = await history(
        device, "consumption", start, stamp(2026, 12, 12), "quarter"
    )
    assert "error" not in answer and len(answer["values"]) == 192


@pytest.mark.asyncio
async def test_history_wrong_password_is_not_tried_again(mocker, portal):
    portal.password = "other"
    device, _ = await define(mocker, attrs={"metering_point": MP_HOUSE})
    day = stamp(2026, 10, 1)
    for _ in range(2):
        answer = await history(device, "consumption", day, day + 86400, "quarter")
        assert answer["error"] == "Anmeldung bei Netz Burgenland fehlgeschlagen"
    assert portal.tries == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "series, start, end, step",
    [
        ("gas", 0, 86400, "day"),
        ("feedin", 0, 86400, "hour"),
        ("feedin", 86400, 0, "day"),
        ("feedin", 0, 10**15, "day"),
        ("feedin", 1700000000, 1790000000, "quarter"),
    ],
)
async def test_history_wrong_question(mocker, portal, series, start, end, step):
    device, _ = await define(mocker)
    assert "error" in await history(device, series, start, end, step)


@pytest.mark.asyncio
async def test_chart_of_the_fresh_ui_and_delete(mocker, portal):
    device, _ = await define(mocker)
    await device.update()
    page = await device.FW_detailFn(device.hash, ["WEB", NAME, "", {}], {})
    config = json.loads(html.unescape(page.split('data-chart="')[1].split('"')[0]))
    assert config["device"] == NAME
    assert [s["id"] for s in config["series"]] == ["consumption", "feedin"]
    # the classic styles keep their chart
    assert 'class="nbsm"' in page
    path = Path(device.path_of(NAME))
    assert path.exists()
    await device.Undefine(device.hash)
    await device.Delete({"NAME": NAME})
    assert not path.exists()


@pytest.mark.asyncio
async def test_history_waits_for_the_first_update(mocker, portal):
    device, _ = await define(mocker)
    update = asyncio.create_task(device.update())
    await asyncio.sleep(0)
    day = stamp(2026, 12, 16)
    answer = await history(device, "consumption", day, day + 86400, "quarter")
    assert len(answer["values"]) == 96
    await update
