"""Client for the consumption portal of Netz Burgenland
(https://smartmeter.netzburgenland.at, IDSpecto enVIEW).

POST api/account/login {usernameOrEMail, password, rememberMe}
    -> {success, data: {linkedAccounts: [{identifier, token: "Bearer ...",
        operModesAtMeterPts: [{meteringPointIdentifier, category, address,
        valueIdentifiers: [{identifier: "1-0:1.8.0*H15", type, ...}]}]}]}}
GET api/{type}/values/normal ?meteringPointIdentifier&valueIdentifier&from&to
    &name&timeParameter (original | daily | monthly | yearly)
    -> [{valueIdentifier, data: [{startTimestamp, endTimestamp, value,
        reading, status}]}]
GET api/maxPower/{type} ?meteringPointIdentifier&valueIdentifier&name&from&to
    -> {value (kW), startTimestamp, endTimestamp, status}
Header Authorization: token of the linked account (valid about 60 min).
"""

import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import aiohttp

API_BASE = "https://smartmeter.netzburgenland.at/enVIEW/enVIEW.Portal.Api/"
PORTAL_URL = "https://smartmeter.netzburgenland.at/enview/enView.Portal/"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
TZ = ZoneInfo("Europe/Vienna")
DEFAULT_TYPE = "MeterReadingSequence"

# OBIS codes: 1.8.x energy from the grid, 2.8.x energy into the grid
FLOWS = {"consumption": "1-0:1.8.", "feedin": "1-0:2.8."}


class NetzBurgenlandError(Exception):
    """Portal not reachable or unexpected answer."""


class LoginError(NetzBurgenlandError):
    """Username/password wrong or the portal wants a new password.
    Retrying doesn't help (and could lock the account)."""


def iso_utc(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(value):
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment


def number(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _inner_message(body):
    """the portal puts a JSON object as string into message"""
    message = body.get("message") if isinstance(body, dict) else None
    if not isinstance(message, str):
        return {}
    try:
        inner = json.loads(message)
    except ValueError:
        return {"message": message}
    return inner if isinstance(inner, dict) else {"message": message}


def login_error(status, body):
    """LoginError or NetzBurgenlandError from a failed login answer."""
    if isinstance(body, dict) and body.get("mustChangePassword"):
        return LoginError(
            "Netz Burgenland asks for a new password, change it in the portal "
            + PORTAL_URL
        )
    inner = _inner_message(body)
    wrong = (
        inner.get("errorCode") == "ErrCodeUserPasswordInvalid"
        or str(inner.get("status")) == "401"
    )
    if wrong or status in (401, 403):
        return LoginError("wrong username or password")
    if status >= 500:
        return NetzBurgenlandError(f"portal not available (HTTP {status})")
    return NetzBurgenlandError(
        f"login failed (HTTP {status}): {inner.get('message') or 'no details'}"
    )


def _flow_of(identifier):
    return next((f for f, obis in FLOWS.items() if identifier.startswith(obis)), None)


def _add_value_id(flows, value):
    """sorts one valueIdentifier into the 15 minute or daily series"""
    ident = str(value.get("identifier") or "")
    flow = _flow_of(ident)
    if flow is None:
        return
    interval = value.get("measuringIntervalSeconds")
    if ident.endswith("*H15") or interval == 900:
        kind = "q15"
    elif ident.endswith("*H24") or interval == 86400:
        kind = "daily"
    else:
        return
    entry = flows.setdefault(flow, {"q15": None, "daily": [], "type": None})
    if kind == "daily":
        entry["daily"].append(ident)
    elif entry["q15"] is None:
        entry["q15"] = ident
    entry["type"] = entry["type"] or value.get("type") or DEFAULT_TYPE


def metering_points(accounts):
    """[{id, account, address, category, flows: {flow: {q15, daily: [...],
    type}}}] of all linked accounts"""
    points = []
    seen = set()
    for account in accounts or []:
        for mode in account.get("operModesAtMeterPts") or []:
            mp_id = mode.get("meteringPointIdentifier")
            if not mp_id or mp_id in seen:
                continue
            seen.add(mp_id)
            flows = {}
            for value in mode.get("valueIdentifiers") or []:
                _add_value_id(flows, value)
            points.append(
                {
                    "id": mp_id,
                    "account": account.get("identifier"),
                    "address": format_address(mode.get("address")),
                    "category": mode.get("category") or "",
                    "flows": flows,
                }
            )
    return points


def format_address(address):
    if not isinstance(address, dict):
        return ""
    street = " ".join(
        str(address.get(k) or "").strip() for k in ("street", "houseNumber")
    ).strip()
    city = " ".join(
        str(address.get(k) or "").strip() for k in ("postalCode", "city")
    ).strip()
    return ", ".join(p for p in (street, city) if p)


def series_values(data):
    """[(start, value, reading)] of the first series of a values answer"""
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return []
    result = []
    for item in data[0].get("data") or []:
        start = parse_time(item.get("startTimestamp"))
        if start is None:
            continue
        result.append((start, number(item.get("value")), number(item.get("reading"))))
    return result


def local_midnight(day):
    return datetime(day.year, day.month, day.day, tzinfo=TZ)


class NetzBurgenlandApi:
    def __init__(self, username, password, session, logger=None):
        self.username = username.strip()
        self.password = password
        self.session = session
        self.logger = logger
        self.accounts = []

    @property
    def logged_in(self):
        return bool(self.accounts)

    async def login(self):
        try:
            async with self.session.post(
                API_BASE + "api/account/login",
                json={
                    "usernameOrEMail": self.username,
                    "password": self.password,
                    "rememberMe": False,
                },
                headers=self._headers(),
            ) as resp:
                status = resp.status
                body = await self._json(resp)
        except aiohttp.ClientError as exc:
            raise NetzBurgenlandError(f"portal not reachable: {exc!r}") from exc
        ok = (
            200 <= status < 300
            and isinstance(body, dict)
            and body.get("success") is not False
            and isinstance(body.get("data"), dict)
        )
        if not ok:
            self.accounts = []
            raise login_error(status, body)
        if body.get("mustChangePassword") or body["data"].get("mustChangePassword"):
            raise login_error(status, {"mustChangePassword": True})
        accounts = body["data"].get("linkedAccounts") or []
        if not accounts:
            raise LoginError("no metering points linked to this account")
        self.accounts = accounts
        return accounts

    def metering_points(self):
        return metering_points(self.accounts)

    def _token(self, account_id):
        account = next(
            (a for a in self.accounts if a.get("identifier") == account_id),
            self.accounts[0] if self.accounts else None,
        )
        token = (account or {}).get("token") or ""
        if token and not token.lower().startswith("bearer "):
            token = "Bearer " + token
        return token

    def _headers(self, token=None):
        headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
            "Referer": PORTAL_URL,
        }
        if token:
            headers["Authorization"] = token
        return headers

    @staticmethod
    async def _json(resp):
        text = await resp.text()
        if not text:
            return None
        try:
            return json.loads(text)
        except ValueError:
            return text

    async def get(self, path, params, account_id, retried=False):
        if not self.logged_in:
            await self.login()
        params = {k: v for k, v in params.items() if v is not None}
        try:
            async with self.session.get(
                API_BASE + path,
                params=params,
                headers=self._headers(self._token(account_id)),
            ) as resp:
                status = resp.status
                body = await self._json(resp)
        except aiohttp.ClientError as exc:
            raise NetzBurgenlandError(f"portal not reachable: {exc!r}") from exc
        if status in (401, 403):
            # token expired (about 60 min): login again once
            self.accounts = []
            if retried:
                raise NetzBurgenlandError(f"access denied (HTTP {status})")
            await self.login()
            return await self.get(path, params, account_id, True)
        if status >= 400:
            raise NetzBurgenlandError(f"HTTP {status} for {path}")
        return body

    async def values(self, point, value_id, value_type, start, end, time_parameter):
        data = await self.get(
            f"api/{value_type or DEFAULT_TYPE}/values/normal",
            {
                "meteringPointIdentifier": point["id"],
                "valueIdentifier": value_id,
                "from": iso_utc(start),
                "to": iso_utc(end),
                "name": "Verbrauch",
                "timeParameter": time_parameter,
            },
            point["account"],
        )
        return series_values(data)

    async def max_power(self, point, value_id, value_type, start, end):
        data = await self.get(
            f"api/maxPower/{value_type or DEFAULT_TYPE}",
            {
                "meteringPointIdentifier": point["id"],
                "valueIdentifier": value_id,
                "name": value_id,
                "from": iso_utc(start),
                "to": iso_utc(end),
            },
            point["account"],
        )
        if not isinstance(data, dict) or number(data.get("value")) is None:
            return None
        return number(data["value"]), parse_time(data.get("startTimestamp"))


def summarize(daily, quarter, now):
    """Energy values of one flow.

    daily: {local date: kWh} (sum of all daily series),
    quarter: [(start, kWh, reading)] of the 15 minute series since yesterday.
    """
    now = now.astimezone(TZ)
    today = now.date()
    yesterday = today - timedelta(days=1)
    month_start = today.replace(day=1)
    last_month_end = month_start - timedelta(days=1)
    last_month_start = last_month_end.replace(day=1)
    year_start = today.replace(month=1, day=1)

    by_day = {}
    for start, value, _ in quarter:
        if value is None:
            continue
        day = start.astimezone(TZ).date()
        by_day[day] = by_day.get(day, 0.0) + value
    # today is only in the 15 minute values, older days preferably daily
    days = dict(by_day)
    days.update({d: v for d, v in daily.items() if v is not None})

    def total(first, last):
        values = [v for d, v in days.items() if first <= d <= last]
        return round(sum(values), 3) if values else None

    result = {
        "today": round(by_day[today], 3) if today in by_day else None,
        "yesterday": round(days[yesterday], 3) if yesterday in days else None,
        "month": total(month_start, today),
        "last_month": total(last_month_start, last_month_end),
        "year": total(year_start, today),
        "last_time": None,
        "last_power": None,
        "reading": None,
    }
    measured = [q for q in quarter if q[1] is not None]
    if measured:
        start, value, _ = max(measured, key=lambda q: q[0])
        result["last_time"] = start + timedelta(minutes=15)
        result["last_power"] = round(value * 4, 3)
    with_reading = [q for q in quarter if q[2] is not None]
    if with_reading:
        result["reading"] = max(with_reading, key=lambda q: q[0])[2]
    return result
