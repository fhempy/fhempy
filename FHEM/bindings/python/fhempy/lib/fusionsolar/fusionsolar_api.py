"""API client for FusionSolar Kiosk."""

import codecs
import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiohttp
from Cryptodome.Cipher import PKCS1_OAEP
from Cryptodome.Hash import SHA384
from Cryptodome.PublicKey import RSA

from .. import utils

# without timeout a request to an unreachable server can hang for minutes
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=60)
# energy balance values are 5 minute values, the newest can lag a bit
BALANCE_MAX_AGE = timedelta(minutes=20)


EMPTY_VALUES = ("", "-", "--", "null", "None")


def to_float(value, default=None):
    """Convert FusionSolar values like '1.2 kW', '--' or '' to float."""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    value = str(value).strip()
    for unit in (" kWh", " kW", " W", "%"):
        if value.endswith(unit):
            value = value[: -len(unit)].strip()
    if value in EMPTY_VALUES:
        return default
    try:
        return float(value)
    except ValueError:
        return default


# rptNrgKpi periods of station-detail -> reading prefix
ENERGY_PERIODS = {
    "dailyNrg": "day",
    "monthNrg": "month",
    "yearNrg": "year",
    "lifeNrg": "lifetime",
}
# rptNrgKpi values -> reading name, all kWh
ENERGY_KINDS = {
    "pvNrg": "pv",
    "useNrg": "consumption",
    "buyNrg": "grid_import",
    "onGridNrg": "grid_export",
    "selfUseNrg": "self_use",
    "chgNrg": "battery_charge",
    "disNrg": "battery_discharge",
}


def rounded(value):
    # FusionSolar sends sums like 5.6499999999999995
    value = to_float(value)
    return None if value is None else round(value, 3)


def text(value):
    if value is None:
        return None
    value = " ".join(str(value).split())
    return value or None


def latest_value(series_data, key):
    """Last valid value of an energy balance series (5 minute values).

    Returns None if there is no valid value or the newest value is older
    than BALANCE_MAX_AGE, e.g. after midnight or when the data is delayed.
    """
    series = series_data.get(key)
    times = series_data.get("xAxis") or []
    if not isinstance(series, list):
        return None
    for index in range(len(series) - 1, -1, -1):
        value = to_float(series[index])
        if value is None:
            continue
        if index < len(times) and not _is_recent(
            times[index], series_data.get("stationTimezone")
        ):
            return None
        return value
    return None


def _is_recent(timestamp, timezone_name):
    try:
        tz = ZoneInfo(timezone_name) if timezone_name else None
        point = datetime.strptime(timestamp, "%Y-%m-%d %H:%M").replace(tzinfo=tz)
    except (TypeError, ValueError, ZoneInfoNotFoundError):
        # unknown format, trust the value
        return True
    now = datetime.now(point.tzinfo) if point.tzinfo else datetime.now()
    return now - point <= BALANCE_MAX_AGE


class FusionSolarError(Exception):
    pass


class FusionSolarSessionExpired(FusionSolarError):
    """The session is no longer valid, a new login is needed."""


@dataclass
class SignalSet:
    signals: list

    def __repr__(self):
        return repr(self.signals)

    def get_ids(self):
        return [signal.id for signal in self.signals]

    def get_name_by_id(self, id):
        for signal in self.signals:
            if signal.id == int(id):
                return signal.name.lower().replace(" ", "_")


@dataclass
class Signal:
    id: int
    name: str
    unit: str

    def __repr__(self):
        return f"{self.name} ({self.unit})"


class FusionSolarRestApi:
    ENERGY_FLOW_PATH = (
        "/rest/pvms/web/station/v1/overview/energy-flow?"
        + "stationDn=%STATION%&_=%CURRENT_UTC_TIME%"
    )
    STATION_DETAIL_PATH = (
        "/rest/pvms/web/station/v1/overview/station-detail?"
        + "stationDn=%STATION%&_=%CURRENT_UTC_TIME%"
    )
    STATION_REAL_KPI = (
        "/rest/pvms/web/station/v1/overview/station-real-kpi?"
        + "stationDn=%STATION%&clientTime=%CURRENT_UTC_TIME%&"
        + "timeZone=1&_=%CURRENT_UTC_TIME%"
    )
    ENERGY_BALANCE = (
        "/rest/pvms/web/station/"
        + "v1/overview/energy-balance?stationDn=%STATION%&"
        + "timeDim=2&queryTime=%CURRENT_UTC_TIME%&timeZone=2&"
        + "timeZoneStr=Europe%2FBerlin&_=%CURRENT_UTC_TIME%"
    )
    DEVICE_STATISTICS_SIGNALS = (
        "/rest/pvms/web/device/v1/device-statistics-signal?"
        + "deviceDn=%INVERTER_STATION%"
    )
    DEVICE_SIGNALS = "/rest/pvms/web/device/v1/device-history-data"

    def __init__(self, logger, username, password, region="eu5"):
        self.logger = logger
        self._region = region
        self._username = username
        self._password = password
        self._stationdetail = None
        self._stationrealkpi = None
        self._energy_balance = None
        self._energyflowdata = None
        self._device_signals = None
        self._inverter_station = None
        self._inverter_output_power = 0
        self._from_grid = 0
        self._to_grid = 0
        self._electrical_load = 0
        self._battery_soc = 0
        self._battery_battery_power = 0
        self._battery_charge_capacity = 0
        self._battery_discharge_capacity = 0
        self._string_output_power = 0
        self._available_signals = None
        self._cookies = None
        self.captcha_required = False
        self.login_error = ""

    async def get_pubkey(self, session):
        # pubkey to get pubkey
        url = "https://" + self._region + ".fusionsolar.huawei.com/unisso/pubkey"
        async with session.get(url) as resp:
            self.logger.debug(f"response from {url}: {resp}")
            j = await resp.json()
            return j

    async def validate_user(self, session):
        url = (
            "https://"
            + self._region
            + ".fusionsolar.huawei.com"
            + "/unisso/"
            + self._validate_user_ver
            + "/validateUser.action"
        )

        body = {
            "multiRegionName": "",
            "organizationName": "",
            "username": self._username,
            "password": (
                self._password_encrypted
                if self._validate_user_ver == "v3"
                else self._password
            ),
        }

        headers = {
            "accept": "application/json, text/javascript, */*; q=0.01",
            "accept-language": "en-AT,en;q=0.9,de-AT;q=0.8,de;q=0.7,en-GB;q=0.6,en-US;q=0.5",
            "content-type": "application/json",
            "sec-ch-ua": '"Not?A_Brand";v="8", "Chromium";v="108", "Google Chrome";v="108"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Chrome OS"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "x-requested-with": "XMLHttpRequest",
            "User-Agent": "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
        }

        async with session.post(
            url,
            json=body,
            headers=headers,
            max_redirects=20,
            params={
                "service": "/unisess/v1/auth?service=%2Fnetecowebext%2Fhome%2Findex.html",
                "decision": 1,
                "actionErrors": 465,
                "timeStamp": self._timestamp,
                "nonce": codecs.encode(os.urandom(16), "hex").decode(),
            },
        ) as resp:
            self.logger.debug(f"response from {url}: {resp}")
            j = await resp.json()
            return j

    async def login_redirect(self, session, redurl):
        headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Accept-Language": "en-AT,en;q=0.9,de-AT;q=0.8,de;q=0.7,en-GB;q=0.6,en-US;q=0.5",
            "Connection": "keep-alive",
            "sec-ch-ua": '"Not?A_Brand";v="8", "Chromium";v="108", "Google Chrome";v="108"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Chrome OS"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "same-origin",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "User-Agent": "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
        }
        if redurl[0:4] == "http":
            self.api_base = redurl
            url = redurl
        else:
            self.api_base = None
            url = (
                "https://"
                + self._region
                + ".fusionsolar.huawei.com"
                + redurl
                + "&redirectionAddress=%2Funiportal%2Fpvmswebsite%2Fassets%2Fbuild%2Fcloud.html%23%2Fhome%2Flist"
            )
        async with session.get(url, max_redirects=20, headers=headers) as resp:
            if self.api_base is None:
                self.api_base = "https://" + resp.host
            return resp

    async def get_jsessionid(self, session):
        url = "https://" + self._region + ".fusionsolar.huawei.com/"
        async with session.get(url, max_redirects=20) as resp:
            return resp

    async def login(self):
        try:
            async with aiohttp.ClientSession(
                trust_env=True, timeout=REQUEST_TIMEOUT
            ) as session:
                self._cookies = session.cookie_jar
                resp = await self.get_jsessionid(session)

                fusion_pubkey_json = await self.get_pubkey(session)
                self._validate_user_ver = "v2"
                if fusion_pubkey_json["enableEncrypt"]:
                    self._validate_user_ver = "v3"
                    self.public_key = RSA.import_key(
                        fusion_pubkey_json["pubKey"].encode("UTF-8")
                    )
                    cipher = PKCS1_OAEP.new(self.public_key, SHA384)
                    hex_pwd = cipher.encrypt(self._password.encode("UTF-8"))
                    self._password_encrypted = (
                        codecs.encode(hex_pwd, "base64").decode().replace("\n", "")
                        + fusion_pubkey_json["version"]
                    )
                    self._timestamp = fusion_pubkey_json["timeStamp"]

                # validateUser.action to get bspsessionid
                json_resp = await self.validate_user(session)
                error = json_resp.get("errorMsg")
                if error and json_resp.get("errorCode") != "470":
                    # too many logins: FusionSolar asks for a verification
                    # code (captcha) and blocks logins for a while
                    self.captcha_required = "verification code" in error.lower()
                    # refused by FusionSolar (e.g. wrong password), no
                    # network problem
                    self.login_error = str(error)
                    self.logger.warning(f"Login failed: {error}")
                    return False
                if json_resp["errorCode"] == "470":
                    redurl = json_resp["respMultiRegionName"][1]
                else:
                    redurl = json_resp["redirectURL"]

                if redurl:
                    resp = await self.login_redirect(session, redurl)

                headers = {
                    "accept": "application/json",
                    "accept-language": "en-AT,en;q=0.9,de-AT;q=0.8,de;q=0.7,en-GB;q=0.6,en-US;q=0.5",
                    "sec-ch-ua": '"Not?A_Brand";v="8", "Chromium";v="108", "Google Chrome";v="108"',
                    "sec-ch-ua-mobile": "?0",
                    "sec-ch-ua-platform": '"Chrome OS"',
                    "sec-fetch-dest": "empty",
                    "sec-fetch-mode": "cors",
                    "sec-fetch-site": "same-origin",
                    "x-requested-with": "XMLHttpRequest",
                    "User-Agent": "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
                }

                if json_resp["errorCode"] == "470":
                    url = self.api_base + "/rest/dpcloud/auth/v1/keep-alive"
                    tokenid = "payload"
                else:
                    url = self.api_base + "/unisess/v1/auth/session"
                    tokenid = "csrfToken"
                async with session.get(url, headers=headers) as resp3:
                    self.logger.debug(f"response from {url}: {resp3}")
                    response = await resp3.json()
                    self._csrftoken = response[tokenid]

                headers = {
                    "accept": "application/json, text/javascript, */*; q=0.01",
                    "accept-language": "en-AT,en;q=0.9",
                    "content-type": "application/json",
                    "roarand": self._csrftoken,
                    "sec-ch-ua": '"Chromium";v="104", " Not A;Brand";v="99", "Google Chrome";v="104"',
                    "sec-ch-ua-mobile": "?0",
                    "sec-ch-ua-platform": '"Chrome OS"',
                    "sec-fetch-dest": "empty",
                    "sec-fetch-mode": "cors",
                    "sec-fetch-site": "same-origin",
                    "x-non-renewal-session": "true",
                    "x-requested-with": "XMLHttpRequest",
                    "x-timezone-offset": "120",
                    "Referer": "https://"
                    + self._region
                    + ".fusionsolar.huawei.com/pvmswebsite/assets/build/index.html",
                    "Referrer-Policy": "strict-origin-when-cross-origin",
                }
                body = {
                    "curPage": 1,
                    "pageSize": 10,
                    "gridConnectionTime": "",
                    "queryTime": round(time.time() * 1000),
                    "timeZone": 1,
                    "sortId": "createTime",
                    "sortDir": "DESC",
                    "locale": "en_US",
                }
                url = self.api_base + "/rest/pvms/web/station/v1/station/station-list"
                async with session.post(
                    url,
                    json=body,
                    headers=headers,
                ) as resp3:
                    self.logger.debug(f"response from {url}: {resp3}")
                    response = await resp3.json()
                    self._stationname = response["data"]["list"][0]["dn"]

            return True

        except Exception as ex:
            if utils.is_connection_error(ex):
                # e.g. maintenance, don't flood the log with tracebacks
                self.logger.warning(f"Login failed: {utils.describe_exception(ex)}")
            else:
                self.logger.exception("Login failed")
            return False

    async def _get_rest_data(self, path, params={}):
        current_utc_time = int(datetime.now(timezone.utc).timestamp() * 1000)
        path = path.replace("%STATION%", self._stationname).replace(
            "%CURRENT_UTC_TIME%", str(current_utc_time)
        )
        if self._inverter_station:
            path = path.replace("%INVERTER_STATION%", self._inverter_station)

        url = self.api_base + path
        headers = {
            "accept": (
                "text/html,application/xhtml+xml,application/xml;q=0.9,"
                "image/avif,image/webp,image/apng,*/*;"
                "q=0.8,application/signed-exchange;v=b3;q=0.9,"
                "application/json, text/javascript, */*; q=0.01"
            ),
            "accept-language": (
                "en-AT,en;q=0.9,de-AT;q=0.8,de;q=0.7,en-GB;q=0.6,en-US;q=0.5"
            ),
            "roarand": self._csrftoken,
            "cache-control": "max-age=0",
            "content-type": "application/json",
            "sec-ch-ua": (
                '" Not A;Brand";v="99", "Chromium";v="100", "Google Chrome";v="100"'
            ),
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Chrome OS"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "none",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "User-Agent": "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
        }
        resp = await self._get(url, headers, params=params)
        return resp

    async def send_idle(self):
        url = self.api_base + "/rest/plat/smapp/v1/idle"

        headers = {
            "accept": "application/json",
            "accept-language": (
                "en-AT,en;q=0.9,de-AT;q=0.8," "de;q=0.7,en-GB;q=0.6,en-US;q=0.5"
            ),
            "content-type": "application/json",
            "sec-ch-ua": (
                '".Not/A)Brand";v="99", "Google Chrome";v="103", "Chromium";v="103"'
            ),
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"ChromeOS"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "x-non-renewal-active": "true",
            "x-non-renewal-session": "false",
            "x-requested-with": "XMLHttpRequest",
        }
        await self._get(url, headers)

    async def _get(self, url, headers, params={}):
        # raises on errors, the module logs in again with a new session
        async with aiohttp.ClientSession(
            trust_env=True,
            headers=headers,
            cookie_jar=self._cookies,
            timeout=REQUEST_TIMEOUT,
        ) as session:
            async with session.get(url, params=params) as resp:
                status = resp.status
                body = await resp.read()

        if status in (401, 403):
            raise FusionSolarSessionExpired(f"Response from {url} was {status}")
        if status != 200:
            raise FusionSolarError(f"Response from {url} was {status}")
        try:
            response = json.loads(body)
        except ValueError:
            # FusionSolar answers with the login page if the session expired
            raise FusionSolarSessionExpired(
                f"Response from {url} was no JSON, session expired"
            ) from None
        if isinstance(response, dict):
            if response.get("success") is False:
                raise FusionSolarError(f"Request to {url} failed: {response}")
            if response.get("success") is True and "data" in response:
                return response["data"]
        return response

    async def update(self):
        await self.update_station_detail()
        await self.update_station_real_kpi()
        await self.update_energy_balance()
        await self.update_energy_flow()
        await self.update_device_signals()
        # await self.send_idle()

    async def update_energy_flow(self):
        self._inverter_output_power = "-"
        self._from_grid = 0
        self._to_grid = 0
        self._electrical_load = "-"
        self._string_output_power = "-"
        self._battery_soc = 0
        self._battery_battery_power = 0
        self._battery_charge_capacity = 0
        self._battery_discharge_capacity = 0
        self._energyflowdata = None
        load_found = False
        grid_found = False

        # https://region01eu5.fusionsolar.huawei.com/rest/pvms/web/station/v1/overview/energy-flow?stationDn=STATION&_
        result = await self._get_rest_data(FusionSolarRestApi.ENERGY_FLOW_PATH)
        self._energyflowdata = result
        flow = result.get("flow") if isinstance(result, dict) else None
        if isinstance(flow, dict):
            for node in flow.get("nodes", []):
                name = node.get("name")
                tips = node.get("deviceTips") or {}
                value = (node.get("description") or {}).get("value")
                if name == "neteco.pvms.devTypeLangKey.inverter":
                    self._inverter_output_power = to_float(tips.get("ACTIVE_POWER"), 0)
                    if node.get("devIds"):
                        self._inverter_station = node["devIds"][0]
                elif name == "neteco.pvms.KPI.kpiView.electricalLoad":
                    load = to_float(value)
                    if load is not None:
                        self._electrical_load = load
                        load_found = True
                elif name == "neteco.pvms.devTypeLangKey.energy_store":
                    if to_float(tips.get("SOC")) is not None:
                        self._battery_soc = to_float(tips.get("SOC"), 0)
                        self._battery_charge_capacity = to_float(
                            tips.get("CHARGE_CAPACITY"), 0
                        )
                        self._battery_battery_power = to_float(
                            tips.get("BATTERY_POWER"), 0
                        )
                        self._battery_discharge_capacity = to_float(
                            tips.get("DISCHARGE_CAPACITY"), 0
                        )
                elif name == "neteco.pvms.devTypeLangKey.string":
                    self._string_output_power = to_float(value, "-")
            for link in flow.get("links", []):
                description = link.get("description") or {}
                if description.get("label") != "neteco.pvms.energy.flow.buy.power":
                    continue
                power = to_float(description.get("value"))
                if power is None:
                    continue
                grid_found = True
                if link.get("fromNode") == "3":
                    # from grid is fromNode 3
                    self._from_grid = power
                else:
                    # to grid is fromNode 2
                    self._to_grid = power

        # FusionSolar stopped filling the load and grid values of the energy
        # flow (issue #1130), the energy balance still has them
        if not load_found or not grid_found:
            self._apply_energy_balance_power(load_found, grid_found)

    def _apply_energy_balance_power(self, load_found, grid_found):
        balance = self._energy_balance
        if not isinstance(balance, dict):
            return
        if not load_found:
            load = latest_value(balance, "usePower")
            if load is not None:
                self._electrical_load = load
        if not grid_found:
            # grid meter: positive = power from grid, negative = to grid
            meter = latest_value(balance, "meterActivePower")
            if meter is not None:
                self._from_grid = max(meter, 0)
                self._to_grid = max(-meter, 0)

    async def update_energy_balance(self):
        self._energy_balance = await self._get_rest_data(
            FusionSolarRestApi.ENERGY_BALANCE
        )

    async def update_available_device_signals(self):
        available_signals = await self._get_rest_data(
            FusionSolarRestApi.DEVICE_STATISTICS_SIGNALS
        )
        data = available_signals["signalList"]
        self._available_signals = SignalSet(
            signals=[
                Signal(row["id"], row["name"], row["unit"].get("unit", ""))
                for row in data
            ]
        )

    async def update_device_signals(self):
        if self._available_signals is None:
            await self.update_available_device_signals()

        self._device_signals = await self._get_rest_data(
            FusionSolarRestApi.DEVICE_SIGNALS,
            params={
                "deviceDn": self._inverter_station,
                "signalIds": self._available_signals.get_ids(),
                "date": int(datetime.now().timestamp() * 1000),
            },
        )

    async def update_station_detail(self):
        # https://region01eu5.fusionsolar.huawei.com/rest/pvms/web/station/v1/overview/station-detail?stationDn=STATION&_=
        self._stationdetail = await self._get_rest_data(
            FusionSolarRestApi.STATION_DETAIL_PATH
        )

    async def update_station_real_kpi(self):
        self._stationrealkpi = await self._get_rest_data(
            FusionSolarRestApi.STATION_REAL_KPI
        )

    @property
    def station(self):
        return self._stationdetail["dn"]

    @property
    def co2_saved(self):
        return self._stationdetail["co2"]

    @property
    def battery_soc(self):
        return self._battery_soc

    @property
    def battery_charge_capacity(self):
        return self._battery_charge_capacity

    @property
    def battery_power(self):
        return self._battery_battery_power

    @property
    def battery_discharge_capacity(self):
        return self._battery_discharge_capacity

    @property
    def total_lifetime_energy(self):
        return float(self._stationdetail["cumulativeEnergy"])

    @property
    def total_current_day_energy(self):
        return float(self._stationrealkpi["dailyEnergy"])

    @property
    def total_current_month_energy(self):
        return float(self._stationdetail["monthEnergy"])

    @property
    def total_current_year_energy(self):
        return float(self._stationdetail["yearEnergy"])

    @property
    def grid_connected_time(self):
        return self._stationdetail["gridConnectedTime"]

    @property
    def installed_capacity(self):
        return self._stationdetail["installedCapacity"]

    @property
    def daily_self_use_energy(self):
        return self._stationrealkpi["dailySelfUseEnergy"]

    @property
    def daily_use_energy(self):
        return self._stationrealkpi["dailyUseEnergy"]

    @property
    def daily_self_use_ratio(self):
        return self._energy_balance["selfUsePowerRatioByUse"]

    @property
    def daily_self_use_solar_ratio(self):
        return self._energy_balance["selfUsePowerRatioByProduct"]

    @property
    def inverter_output_power(self):
        return self._inverter_output_power

    @property
    def string_output_power(self):
        return self._string_output_power

    @property
    def electrical_load(self):
        return self._electrical_load

    @property
    def grid_power(self):
        if self._to_grid == 0 and self._from_grid == 0:
            return 0

        if self._to_grid > 0:
            return -(self._to_grid)

        return self._from_grid

    @property
    def to_grid_power(self):
        return self._to_grid

    @property
    def from_grid_power(self):
        return self._from_grid

    @property
    def device_signals(self):
        device_signals = {}
        for sigid in self._device_signals:
            sig_name = self._available_signals.get_name_by_id(sigid)
            sig_value_history = self._device_signals[sigid]["pmDataList"]
            last_val = "-"
            for row in sig_value_history:
                if "dnId" not in row:
                    continue
                last_val = row["counterValue"]
            device_signals[sig_name] = last_val
        return device_signals

    @property
    def extra_readings(self):
        """Energy totals, battery and status values, None values are left out."""
        readings = {}
        detail = self._stationdetail if isinstance(self._stationdetail, dict) else {}
        kpi = detail.get("rptNrgKpi") or {}
        for period, prefix in ENERGY_PERIODS.items():
            values = kpi.get(period) or {}
            for key, name in ENERGY_KINDS.items():
                readings[f"{prefix}_{name}_energy"] = rounded(values.get(key))

        readings["plant_status"] = detail.get("plantStatus")
        readings["daily_income"] = rounded(detail.get("dailyIncome"))
        readings["battery_capacity"] = rounded(detail.get("batteryCapacity"))

        balance = self._energy_balance if isinstance(self._energy_balance, dict) else {}
        # share of the consumption bought from the grid
        readings["daily_grid_use_ratio"] = rounded(balance.get("buyPowerRatio"))
        # share of the production fed into the grid
        readings["daily_feed_in_ratio"] = rounded(balance.get("onGridPowerRatio"))

        flow = self._energyflowdata if isinstance(self._energyflowdata, dict) else {}
        nodes = (flow.get("flow") or {}).get("nodes") or []
        for node in nodes:
            tips = node.get("deviceTips") or {}
            if node.get("name") == "neteco.pvms.devTypeLangKey.inverter":
                readings["inverter_status"] = text(tips.get("runningStatus"))
            elif node.get("name") == "neteco.pvms.devTypeLangKey.energy_store":
                readings["battery_mode"] = text(tips.get("CHARGE_MODE_VALUE"))

        return {name: value for name, value in readings.items() if value is not None}

    @property
    def data_string(self):
        return (
            f"Stationdetail Data:\n{self._stationdetail}\n\n"
            f"Energyflow Data:\n{self._energyflowdata}\n\n"
            f"Energybalance Data:\n{self._energy_balance}\n\n"
        )
