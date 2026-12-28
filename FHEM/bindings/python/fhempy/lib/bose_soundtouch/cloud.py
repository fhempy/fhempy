"""Local replacement of the Bose SoundTouch cloud.

Bose switched off the servers of SoundTouch in May 2026. A speaker asks four
servers: marge (account, presets, recents, sources), bmx (internet radio:
TuneIn, own stream URLs, radio-browser.info), software updates and statistics.
fhempy answers them itself. The endpoints and answers follow the community
projects soundcork (https://github.com/deborahgu/soundcork) and AfterTouch
(https://github.com/gesellix/Bose-SoundTouch), both MIT licensed.

Data of every account is kept in .fhempy/bose_soundtouch/<account>.json.
Presets and recents are stored per speaker, a speaker never gets the presets
of another speaker of the same account.
"""

import asyncio
import base64
import inspect
import collections
import json
import os
import re
import secrets
import time
from functools import partial
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import urlunsplit

import aiohttp
from aiohttp import web

from .. import utils

DEFAULT_PORT = 18090
MAX_CLIPS = 5
XML_TYPE = "application/vnd.bose.streaming-v1.2+xml"
DEFAULT_DATE = "2012-09-19T12:43:00.000+00:00"
RESOURCES = os.path.join(os.path.dirname(__file__), "resources")

# source providers known by the Bose servers, the id is the position (from 1)
PROVIDERS = [
    "PANDORA",
    "INTERNET_RADIO",
    "OFF",
    "LOCAL",
    "AIRPLAY",
    "CURRATED_RADIO",
    "STORED_MUSIC",
    "SLAVE_SOURCE",
    "AUX",
    "RECOMMENDED_INTERNET_RADIO",
    "LOCAL_INTERNET_RADIO",
    "GLOBAL_INTERNET_RADIO",
    "HELLO",
    "DEEZER",
    "SPOTIFY",
    "IHEART",
    "SIRIUSXM",
    "GOOGLE_PLAY_MUSIC",
    "QQMUSIC",
    "AMAZON",
    "LOCAL_MUSIC",
    "WBMX",
    "SOUNDCLOUD",
    "TIDAL",
    "TUNEIN",
    "QPLAY",
    "JUKE",
    "BBC",
    "DARFM",
    "7DIGITAL",
    "SAAVN",
    "RDIO",
    "PHONE_MUSIC",
    "ALEXA",
    "RADIOPLAYER",
    "RADIO.COM",
    "RADIO_COM",
    "SIRIUSXM_EVEREST",
    "RADIO_BROWSER",
]

# sources every account gets, they work without a login
DEFAULT_SOURCES = [
    ("AUX", "AUX", "AUX IN"),
    ("INTERNET_RADIO", "", "INTERNET RADIO"),
    ("LOCAL_INTERNET_RADIO", "", "LOCAL INTERNET RADIO"),
    ("TUNEIN", "", ""),
    ("RADIO_BROWSER", "", "RADIO BROWSER"),
]

TUNEIN_DESCRIBE = "https://opml.radiotime.com/describe.ashx?id={}"
TUNEIN_STREAM = "https://opml.radiotime.com/Tune.ashx?id={}&formats=mp3,aac,ogg"
TUNEIN_ID = re.compile(r"^[sptg]\d+$")
RADIO_BROWSER_BASE = "https://all.api.radio-browser.info/soundtouch"

ICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    '<path d="M4 9h3l5-4v14l-5-4H4z M15 9a4 4 0 0 1 0 6 M17.5 6.5a7.5 7.5 0 0 1 0 11"'
    ' fill="none" stroke="#000" stroke-width="2"/></svg>'
)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def iso_from(value, default=DEFAULT_DATE):
    """ISO date of a unix timestamp (as string) or an ISO date"""
    if not value:
        return default
    try:
        return datetime.fromtimestamp(int(value), timezone.utc).isoformat(
            timespec="milliseconds"
        )
    except (TypeError, ValueError, OverflowError, OSError):
        return value if "T" in str(value) else default


def xml_text(element, path):
    found = element.find(path) if element is not None else None
    if found is None or found.text is None:
        return ""
    return found.text.strip()


def to_xml(element):
    body = ET.tostring(element, encoding="unicode")
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>{body}'


def sub(parent, tag, value=None, **attrs):
    element = ET.SubElement(parent, tag, attrs)
    if value is not None:
        element.text = str(value)
    return element


def _read_resource(name):
    with open(os.path.join(RESOURCES, name), encoding="utf-8") as f:
        return f.read()


def station_data(name, stream_url, image_url=""):
    """data parameter of an own stream (LOCAL_INTERNET_RADIO)"""
    raw = json.dumps(
        {"name": name, "streamUrl": stream_url, "imageUrl": image_url},
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def stream_item(name, stream_url, image_url=""):
    """ContentItem which plays a stream URL through the local cloud. The
    location is relative, the speaker adds the address of the local cloud."""
    return {
        "source": "LOCAL_INTERNET_RADIO",
        "type": "stationurl",
        "location": "/station?data=" + station_data(name, stream_url, image_url),
        "account": "",
        "name": name,
        "art": image_url,
    }


def tunein_item(station_id, name=""):
    return {
        "source": "TUNEIN",
        "type": "stationurl",
        "location": f"/v1/playback/station/{station_id}",
        "account": "",
        "name": name or station_id,
        "art": "",
    }


class Store:
    """Accounts with their sources, devices, presets and recents."""

    def __init__(self, directory, logger):
        self.directory = directory
        self.logger = logger
        self.accounts = {}
        # speakers share the file of their account and start at the same time
        self._save_lock = asyncio.Lock()

    def load(self):
        os.makedirs(self.directory, exist_ok=True)
        for filename in os.listdir(self.directory):
            if not filename.endswith(".json"):
                continue
            account = filename[:-5]
            if not account.isdigit():
                continue
            try:
                with open(os.path.join(self.directory, filename), encoding="utf-8") as f:
                    self.accounts[account] = json.load(f)
            except (OSError, ValueError):
                self.logger.exception(f"Failed to read SoundTouch account {account}")

    def _write(self, account, data):
        # the account comes from the request path: only digits reach the file name
        path = os.path.join(self.directory, f"{int(account)}.json")
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, path)

    async def save(self, account):
        async with self._save_lock:
            data = self.accounts[account]
            data["etag"] = int(time.time() * 1000)
            snapshot = json.loads(json.dumps(data))
            await utils.run_blocking(partial(self._write, account, snapshot))

    def account(self, account, create=False):
        if account not in self.accounts:
            if not create:
                return None
            data = {"sources": [], "devices": {}, "etag": int(time.time() * 1000)}
            for source, source_account, name in DEFAULT_SOURCES:
                self._add_source(data, source, source_account, name)
            self.accounts[account] = data
        return self.accounts[account]

    def find_device(self, device_id):
        for account, data in self.accounts.items():
            if device_id in data["devices"]:
                return account, data["devices"][device_id]
        return None, None

    @staticmethod
    def _add_source(data, source, source_account="", name="", secret=""):
        ids = [int(s["id"]) for s in data["sources"] if str(s["id"]).isdigit()]
        entry = {
            "id": str(max(ids, default=100000) + 1),
            "source": source,
            "account": source_account,
            "name": name,
            "secret": secret,
            "secret_type": "token",
            "created": now_iso(),
        }
        data["sources"].append(entry)
        return entry

    def source_for(self, data, source, source_account="", name=""):
        """configured source of a content item, added if it is missing"""
        if source not in PROVIDERS:
            return None
        for entry in data["sources"]:
            if entry["source"] == source and entry["account"] == (source_account or ""):
                return entry
        return self._add_source(data, source, source_account or "", name)

    def source_by_id(self, data, source_id):
        for entry in data["sources"]:
            if entry["id"] == source_id:
                return entry
        return None

    def add_device(self, account, info, presets, recents, sources):
        """Snapshot of a speaker before it uses the local cloud. Existing
        presets/recents of the speaker in the store are kept."""
        data = self.account(account, create=True)
        old_account, old = self.find_device(info["device_id"])
        if old is not None and old_account != account:
            del self.accounts[old_account]["devices"][info["device_id"]]
        device = data["devices"].get(info["device_id"]) or old or {}
        device.update(
            {
                "name": info.get("name", ""),
                "type": info.get("type", ""),
                "serial": info.get("serial", ""),
                "product_serial": info.get("product_serial", ""),
                "firmware": info.get("firmware", ""),
                "ip": info.get("ip", ""),
            }
        )
        device.setdefault("created", now_iso())
        device["updated"] = now_iso()
        # the speaker knows its presets best, but an empty list never
        # replaces stored presets (a speaker can lose them on a restart)
        if presets or "presets" not in device:
            device["presets"] = presets
        if recents or "recents" not in device:
            device["recents"] = recents[:20]
        data["devices"][info["device_id"]] = device
        for source in sources:
            if source["source"] in ("SLAVE_SOURCE", "OFF", "QPLAY", "UPDATE"):
                continue
            self.source_for(data, source["source"], source["account"], source["name"])
        for item in list(device["presets"].values()) + device["recents"]:
            self.source_for(data, item["source"], item.get("account", ""))
        return data


class LocalCloud:
    """The local cloud server, one per port, shared by all speakers."""

    _instances = {}

    @classmethod
    async def get(cls, port, logger, directory=None):
        instance = cls._instances.get(port)
        if instance is None:
            instance = cls(port, logger, directory)
            cls._instances[port] = instance
        instance.users += 1
        try:
            await instance.start()
        except Exception:
            instance.users -= 1
            if instance.users <= 0:
                cls._instances.pop(port, None)
            raise
        return instance

    async def release(self):
        self.users -= 1
        if self.users <= 0:
            self._instances.pop(self.port, None)
            await self.stop()

    def __init__(self, port, logger, directory=None):
        self.port = port
        self.logger = logger
        self.users = 0
        self.store = Store(
            directory or os.path.join(os.getcwd(), ".fhempy", "bose_soundtouch"),
            logger,
        )
        self.runner = None
        self.session = None
        self._start_lock = asyncio.Lock()
        self.listeners = []
        self.clips = collections.OrderedDict()
        self.routes = [
            ("GET", r"/marge/streaming/sourceproviders", self.source_providers),
            ("POST", r"/marge/streaming/support/power_on", self.power_on),
            ("POST", r"/marge/streaming/support/customersupport", self.empty),
            ("GET", r"/marge/streaming/resources/api_versions\.xml", self.api_versions),
            ("POST", r"/marge/streaming/account/login", self.login),
            ("GET", r"/marge/streaming/account/(\d+)/full", self.full),
            ("GET", r"/marge/streaming/account/(\d+)/devices", self.devices),
            ("POST", r"/marge/streaming/account/(\d+)/device/?", self.add_device),
            ("PUT", r"/marge/streaming/account/(\d+)/device/(\w{12})", self.rename_device),
            ("DELETE", r"/marge/streaming/account/(\d+)/device/(\w{12})", self.remove_device),
            ("GET", r"/marge/streaming/account/(\d+)/device/(\w{12})/presets", self.presets),
            ("GET", r"/marge/streaming/account/(\d+)/presets/all", self.presets),
            ("PUT", r"/marge/streaming/account/(\d+)/device/(\w{12})/preset/(\d+)", self.put_preset),
            ("DELETE", r"/marge/streaming/account/(\d+)/device/(\w{12})/preset/(\d+)", self.delete_preset),
            ("GET", r"/marge/streaming/account/(\d+)/device/(\w{12})/recents", self.recents),
            ("POST", r"/marge/streaming/account/(\d+)/device/(\w{12})/recent", self.add_recent),
            ("GET", r"/marge/streaming/account/(\d+)/sources", self.sources),
            ("POST", r"/marge/streaming/account/(\d+)/source", self.add_source),
            ("DELETE", r"/marge/streaming/account/(\d+)/source/(\d+)", self.remove_source),
            ("GET", r"/marge/streaming/account/(\d+)/provider_settings", self.provider_settings),
            ("POST", r"/marge/streaming/music/musicprovider/\d+/(?:trial/)?is_eligible", self.not_eligible),
            ("GET", r"/marge/streaming/software/update/account/(\d+)", self.software_update),
            ("GET", r"/marge/streaming/device/(\w{12})/streaming_token", self.streaming_token),
            ("GET", r"/bmx/registry/v1/services", self.bmx_services),
            ("GET", r"/bmx/tunein/v1/playback/station/([sptg]\d+)", self.tunein_station),
            ("POST", r"/bmx/tunein/v1/report", self.empty),
            ("GET", r"/bmx/tunein/v1/now-playing/station/.*", self.empty),
            ("GET", r"/core02/svc-bmx-adapter-orion/prod/orion/station", self.orion_station),
            ("GET", r"/media/[\w.-]+", self.media),
            ("GET", r"/updates/soundtouch", self.swupdate),
            ("POST", r"/v1/(?:scmudc|stapp)/\w+", self.empty),
            ("POST", r"/?", self.empty),
            ("GET", r"/fhempy-soundtouch", self.hello),
            ("GET", r"/tts/([0-9a-f]{32})\.mp3", self.tts_clip),
        ]
        self.routes = [(m, re.compile(p + "$"), h) for m, p, h in self.routes]

    # -- server ------------------------------------------------------------

    async def start(self):
        async with self._start_lock:
            if self.runner is not None:
                return
            await utils.run_blocking(partial(self.store.load))
            self.session = aiohttp.ClientSession()
            app = web.Application()
            app.router.add_route("*", "/{tail:.*}", self.dispatch)
            runner = web.AppRunner(app, access_log=None)
            await runner.setup()
            try:
                await web.TCPSite(runner, host="0.0.0.0", port=self.port).start()
            except OSError:
                await runner.cleanup()
                await self.session.close()
                self.session = None
                raise
            self.runner = runner
            self.logger.info(f"Local SoundTouch cloud listens on port {self.port}")

    async def stop(self):
        if self.runner is not None:
            await self.runner.cleanup()
            self.runner = None
        if self.session is not None:
            await self.session.close()
            self.session = None

    def base_url(self, ip):
        # the speakers only talk plain HTTP to their cloud servers
        return urlunsplit(("http", f"{ip}:{self.port}", "", "", ""))

    def urls(self, ip):
        base = self.base_url(ip)
        return {
            "margeServerUrl": base + "/marge",
            "statsServerUrl": base,
            "swUpdateUrl": base + "/updates/soundtouch",
            "bmxRegistryUrl": base + "/bmx/registry/v1/services",
        }

    def add_clip(self, data):
        """keeps a spoken text (mp3) for the speakers, returns its path"""
        clip_id = secrets.token_hex(16)
        self.clips[clip_id] = data
        while len(self.clips) > MAX_CLIPS:
            self.clips.popitem(last=False)
        return f"/tts/{clip_id}.mp3"

    def tts_clip(self, request, clip_id):
        data = self.clips.get(clip_id)
        if data is None:
            raise web.HTTPNotFound()
        return web.Response(body=data, content_type="audio/mpeg")

    def add_listener(self, callback):
        self.listeners.append(callback)

    def remove_listener(self, callback):
        if callback in self.listeners:
            self.listeners.remove(callback)

    def _notify(self, device_id, what):
        for callback in self.listeners:
            try:
                callback(device_id, what)
            except Exception:
                self.logger.exception("SoundTouch cloud listener failed")

    async def dispatch(self, request):
        path = "/" + request.match_info.get("tail", "")
        for method, pattern, handler in self.routes:
            if method != request.method:
                continue
            match = pattern.match(path)
            if match:
                try:
                    response = handler(request, *match.groups())
                    if inspect.isawaitable(response):
                        response = await response
                    return response
                except web.HTTPException:
                    raise
                except (ET.ParseError, ValueError, KeyError) as exc:
                    self.logger.warning(
                        f"SoundTouch cloud: bad request for {handler.__name__}: "
                        f"{type(exc).__name__}"
                    )
                    return self.status_error("Bad request", 4000)
        self.logger.debug("SoundTouch cloud: request without handler")
        raise web.HTTPNotFound()

    # -- helpers -------------------------------------------------------------

    def xml(self, element, account=None, status=200, headers=None):
        hdrs = {"Content-Type": XML_TYPE}
        if account is not None:
            data = self.store.account(account)
            if data:
                hdrs["ETag"] = str(data.get("etag", 0))
        hdrs.update(headers or {})
        return web.Response(text=to_xml(element), status=status, headers=hdrs)

    def status_error(self, message, code, status=400):
        element = ET.Element("status")
        sub(element, "message", message)
        sub(element, "status-code", code)
        return self.xml(element, status=status)

    def need_account(self, account):
        data = self.store.account(account)
        if data is None:
            raise web.HTTPNotFound(text="unknown account")
        return data

    def need_device(self, account, device_id):
        data = self.need_account(account)
        device = data["devices"].get(device_id.upper()) or data["devices"].get(device_id)
        if device is None:
            raise web.HTTPNotFound(text="unknown device")
        return data, device

    def source_xml(self, entry):
        element = ET.Element("source", id=entry["id"], type="Audio")
        sub(element, "createdOn", entry.get("created") or DEFAULT_DATE)
        sub(element, "credential", entry.get("secret", ""), type=entry.get("secret_type", "token"))
        sub(element, "name", entry.get("account", ""))
        sub(element, "sourceproviderid", PROVIDERS.index(entry["source"]) + 1)
        sub(element, "sourcename", entry.get("name", ""))
        sub(element, "sourceSettings")
        sub(element, "updatedOn", entry.get("created") or DEFAULT_DATE)
        sub(element, "username", entry.get("account", ""))
        return element

    def item_source_xml(self, data, item):
        entry = self.store.source_for(data, item["source"], item.get("account", ""))
        if entry is None:
            entry = self.store.source_for(data, "INTERNET_RADIO")
        return self.source_xml(entry)

    def preset_xml(self, data, number, item):
        element = ET.Element("preset", buttonNumber=str(number))
        sub(element, "containerArt", item.get("art", ""))
        sub(element, "contentItemType", item.get("type", ""))
        sub(element, "createdOn", iso_from(item.get("created")))
        sub(element, "location", item.get("location", ""))
        sub(element, "name", item.get("name", ""))
        sub(element, "username", item.get("name", ""))
        element.append(self.item_source_xml(data, item))
        sub(element, "updatedOn", iso_from(item.get("updated") or item.get("created")))
        return element

    def presets_xml(self, data, device):
        element = ET.Element("presets")
        for number in sorted(device.get("presets", {}), key=lambda n: int(n)):
            element.append(self.preset_xml(data, number, device["presets"][number]))
        return element

    def recent_xml(self, data, index, item):
        element = ET.Element("recent", id=str(item.get("id") or index + 1))
        played = iso_from(item.get("time"), now_iso())
        sub(element, "contentItemType", item.get("type", ""))
        sub(element, "createdOn", iso_from(item.get("created"), played))
        sub(element, "lastplayedat", played)
        sub(element, "location", item.get("location", ""))
        sub(element, "name", item.get("name", ""))
        element.append(self.item_source_xml(data, item))
        sub(element, "updatedOn", played)
        return element

    def recents_xml(self, data, device):
        element = ET.Element("recents")
        for index, item in enumerate(device.get("recents", [])):
            element.append(self.recent_xml(data, index, item))
        return element

    def device_xml(self, data, device_id, device):
        element = ET.Element("device", deviceid=device_id)
        product = sub(element, "attachedProduct", product_code=device.get("type", ""))
        sub(product, "components")
        sub(product, "productlabel", device.get("type", ""))
        sub(product, "serialnumber", device.get("product_serial", ""))
        sub(element, "createdOn", device.get("created") or DEFAULT_DATE)
        sub(element, "firmwareVersion", device.get("firmware", ""))
        sub(element, "ipaddress", device.get("ip", ""))
        sub(element, "name", device.get("name", ""))
        element.append(self.presets_xml(data, device))
        element.append(self.recents_xml(data, device))
        sub(element, "serialnumber", device.get("serial", ""))
        sub(element, "updatedOn", device.get("updated") or DEFAULT_DATE)
        return element

    def devices_xml(self, data):
        element = ET.Element("devices")
        for device_id, device in data["devices"].items():
            element.append(self.device_xml(data, device_id, device))
        return element

    def provider_settings_xml(self, account):
        element = ET.Element("providerSettings")
        setting = sub(element, "providerSetting")
        sub(setting, "boseId", account)
        sub(setting, "keyName", "ELIGIBLE_FOR_TRIAL")
        sub(setting, "value", "false")
        sub(setting, "providerId", "14")
        return element

    # -- marge -------------------------------------------------------------

    def hello(self, request):
        return web.json_response({"fhempy": "bose_soundtouch"})

    def empty(self, request, *args):
        return web.Response(status=200)

    def api_versions(self, request):
        element = ET.Element("marge", version="221", project="origin/master")
        apis = sub(element, "apis")
        for kind in ("streaming", "customer", "support"):
            api = sub(apis, "api", type=kind)
            sub(api, "xml", f"application/vnd.bose.{kind}-v1.0+xml")
            sub(api, "json", f"application/vnd.bose.{kind}-v1.0+json")
        sub(element, "dependencies")
        return web.Response(text=to_xml(element), content_type="application/xml")

    def source_providers(self, request):
        element = ET.Element("sourceProviders")
        for number, name in enumerate(PROVIDERS, start=1):
            provider = sub(element, "sourceprovider", id=str(number))
            sub(provider, "createdOn", DEFAULT_DATE)
            sub(provider, "name", name)
            sub(provider, "updatedOn", DEFAULT_DATE)
        return self.xml(element, headers={"ETag": str(int(time.time() * 1000))})

    async def power_on(self, request):
        root = ET.fromstring(await request.read())
        device = root.find("device")
        device_id = device.attrib.get("id", "") if device is not None else ""
        ip = xml_text(root, "diagnostic-data/device-landscape/ip-address")
        account, entry = self.store.find_device(device_id)
        if entry is None:
            return self.status_error("Device does not exist", 4012)
        if ip and entry.get("ip") != ip:
            entry["ip"] = ip
            await self.store.save(account)
        self._notify(device_id, "power_on")
        return web.Response(status=200)

    async def login(self, request):
        root = ET.fromstring(await request.read())
        username = xml_text(root, "username")
        account = None
        if username.isdigit() and self.store.account(username):
            account = username
        elif len(self.store.accounts) == 1:
            account = next(iter(self.store.accounts))
        if account is None:
            return self.status_error("Account Login failure.", 4024)
        element = ET.Element("account", id=account)
        sub(element, "accountStatus", "OK")
        sub(element, "mode", "global")
        sub(element, "preferredLanguage", "en")
        return self.xml(
            element, account, headers={"Credentials": secrets.token_hex(12)}
        )

    def full(self, request, account):
        data = self.need_account(account)
        element = ET.Element("account", id=account)
        sub(element, "accountStatus", "OK")
        element.append(self.devices_xml(data))
        sub(element, "mode", "global")
        sub(element, "preferredLanguage", "en")
        element.append(self.provider_settings_xml(account))
        sources = sub(element, "sources")
        for entry in data["sources"]:
            sources.append(self.source_xml(entry))
        return self.xml(element, account, headers={"method_name": "getFullAccount"})

    def devices(self, request, account):
        data = self.need_account(account)
        return self.xml(self.devices_xml(data), account, headers={"method_name": "getDevices"})

    async def add_device(self, request, account):
        root = ET.fromstring(await request.read())
        device_id = root.attrib.get("deviceid", "").upper()
        name = xml_text(root, "name")
        if not device_id or not name:
            return self.status_error("device requires id and name", 4000)
        old_account, entry = self.store.find_device(device_id)
        if entry is not None and old_account != account:
            del self.store.accounts[old_account]["devices"][device_id]
            await self.store.save(old_account)
        data = self.store.account(account, create=True)
        entry = entry or {"presets": {}, "recents": [], "created": now_iso()}
        entry["name"] = name
        entry["updated"] = now_iso()
        data["devices"][device_id] = entry
        await self.store.save(account)
        element = ET.Element("device", deviceid=device_id)
        sub(element, "createdOn", entry["created"])
        sub(element, "ipaddress", entry.get("ip", ""))
        sub(element, "name", name)
        sub(element, "updatedOn", entry["updated"])
        return self.xml(element, account, status=201, headers={"method_name": "addDevice"})

    async def rename_device(self, request, account, device_id):
        _, device = self.need_device(account, device_id)
        name = xml_text(ET.fromstring(await request.read()), "name")
        if name:
            device["name"] = name
            device["updated"] = now_iso()
            await self.store.save(account)
        element = ET.Element("device", deviceid=device_id)
        sub(element, "createdOn", device.get("created") or DEFAULT_DATE)
        sub(element, "ipaddress", device.get("ip", ""))
        sub(element, "name", device.get("name", ""))
        sub(element, "updatedOn", device.get("updated") or DEFAULT_DATE)
        return self.xml(element, account, headers={"method_name": "putDevice"})

    def remove_device(self, request, account, device_id):
        # keep presets and recents: the speaker might come back (factory reset)
        self.need_device(account, device_id)
        return web.Response(status=200, headers={"method_name": "removeDevice"})

    def presets(self, request, account, device_id=None):
        data = self.need_account(account)
        if device_id is None:
            device = next(iter(data["devices"].values()), {"presets": {}})
        else:
            data, device = self.need_device(account, device_id)
        return self.xml(self.presets_xml(data, device), account)

    async def put_preset(self, request, account, device_id, number):
        data, device = self.need_device(account, device_id)
        root = ET.fromstring(await request.read())
        entry = self.store.source_by_id(data, xml_text(root, "sourceid"))
        if entry is None:
            return self.status_error("Invalid source", 4000)
        stamp = str(int(time.time()))
        item = {
            "source": entry["source"],
            "account": entry["account"],
            "type": xml_text(root, "contentItemType"),
            "location": xml_text(root, "location"),
            "name": xml_text(root, "name") or xml_text(root, "username"),
            "art": xml_text(root, "containerArt"),
            "created": stamp,
            "updated": stamp,
        }
        device.setdefault("presets", {})[str(int(number))] = item
        await self.store.save(account)
        self._notify(device_id, "presets")
        return self.xml(self.preset_xml(data, int(number), item), account)

    async def delete_preset(self, request, account, device_id, number):
        _, device = self.need_device(account, device_id)
        if device.get("presets", {}).pop(str(int(number)), None) is None:
            raise web.HTTPNotFound(text="preset not found")
        await self.store.save(account)
        self._notify(device_id, "presets")
        return web.Response(status=200)

    def recents(self, request, account, device_id):
        data, device = self.need_device(account, device_id)
        return self.xml(self.recents_xml(data, device), account)

    async def add_recent(self, request, account, device_id):
        data, device = self.need_device(account, device_id)
        root = ET.fromstring(await request.read())
        entry = self.store.source_by_id(data, xml_text(root, "sourceid"))
        if entry is None:
            return self.status_error("Invalid source", 4000)
        played = xml_text(root, "lastplayedat")
        try:
            stamp = int(datetime.fromisoformat(played).timestamp()) if played else 0
        except ValueError:
            stamp = 0
        stamp = str(stamp or int(time.time()))
        location = xml_text(root, "location")
        recents = device.setdefault("recents", [])
        item = next(
            (
                r
                for r in recents
                if r["source"] == entry["source"]
                and r.get("account", "") == entry["account"]
                and r.get("location") == location
            ),
            None,
        )
        if item is not None:
            recents.remove(item)
            item["time"] = stamp
        else:
            ids = [int(r["id"]) for r in recents if str(r.get("id", "")).isdigit()]
            item = {
                "id": str(max(ids, default=0) + 1),
                "source": entry["source"],
                "account": entry["account"],
                "type": xml_text(root, "contentItemType"),
                "location": location,
                "name": xml_text(root, "name"),
                "time": stamp,
                "created": now_iso(),
            }
        recents.insert(0, item)
        del recents[20:]
        await self.store.save(account)
        return self.xml(self.recent_xml(data, 0, item), account)

    def sources(self, request, account):
        data = self.need_account(account)
        element = ET.Element("sources")
        for entry in data["sources"]:
            element.append(self.source_xml(entry))
        return self.xml(element, account)

    async def add_source(self, request, account):
        data = self.need_account(account)
        root = ET.fromstring(await request.read())
        provider = int(xml_text(root, "sourceproviderid") or 0)
        if not 1 <= provider <= len(PROVIDERS):
            return self.status_error("Invalid source provider", 4000)
        source = PROVIDERS[provider - 1]
        username = xml_text(root, "username")
        entry = self.store.source_for(data, source, username, xml_text(root, "sourcename"))
        entry["secret"] = xml_text(root, "credential")
        await self.store.save(account)
        return self.xml(
            self.source_xml(entry), account, status=201, headers={"method_name": "addSource"}
        )

    async def remove_source(self, request, account, source_id):
        data = self.need_account(account)
        data["sources"] = [s for s in data["sources"] if s["id"] != source_id]
        await self.store.save(account)
        return web.Response(status=200, headers={"method_name": "removeSource"})

    def provider_settings(self, request, account):
        return self.xml(self.provider_settings_xml(account), account)

    def not_eligible(self, request):
        element = ET.Element("providerSettings")
        sub(element, "isEligible", "false")
        return self.xml(element)

    def software_update(self, request, account):
        element = ET.Element("software_update")
        sub(element, "softwareUpdateLocation")
        return self.xml(element, headers={"ETag": "1663726921993"})

    def streaming_token(self, request, device_id):
        return web.Response(
            status=200,
            headers={
                "Authorization": base64.b64encode(secrets.token_bytes(12)).decode(),
                "ETag": str(int(time.time() * 1000)),
            },
        )

    async def swupdate(self, request):
        text = await utils.run_blocking(partial(_read_resource, "swupdate.xml"))
        return web.Response(text=text, content_type="application/xml")

    def media(self, request):
        return web.Response(text=ICON, content_type="image/svg+xml")

    # -- bmx (internet radio) -------------------------------------------------

    def registry(self, request):
        base = urlunsplit(("http", request.host, "", "", ""))
        media = base + "/media"

        def service(name, value, title, description, url, links, stream_types):
            return {
                "_links": links,
                "askAdapter": False,
                "assets": {
                    "color": "#000000",
                    "description": description,
                    "icons": {
                        "defaultAlbumArt": f"{media}/{name.lower()}.svg",
                        "largeSvg": f"{media}/{name.lower()}.svg",
                        "monochromePng": f"{media}/{name.lower()}.png",
                        "monochromeSvg": f"{media}/{name.lower()}.svg",
                        "smallSvg": f"{media}/{name.lower()}.svg",
                    },
                    "name": title,
                },
                "authenticationModel": {
                    "anonymousAccount": {"autoCreate": True, "enabled": True}
                },
                "baseUrl": url,
                "id": {"name": name, "value": value},
                "streamTypes": stream_types,
            }

        return {
            "_links": {"bmx_services_availability": {"href": "../servicesAvailability"}},
            "askAgainAfter": 1230482,
            "bmx_services": [
                service(
                    "TUNEIN",
                    25,
                    "TuneIn",
                    "Internet radio stations by TuneIn",
                    base + "/bmx/tunein",
                    {
                        "bmx_navigate": {"href": "/v1/navigate"},
                        "bmx_token": {"href": "/v1/token"},
                        "self": {"href": "/"},
                    },
                    ["liveRadio", "onDemand"],
                ),
                service(
                    "LOCAL_INTERNET_RADIO",
                    11,
                    "Custom Stations",
                    "Own radio streams, played by fhempy",
                    base + "/core02/svc-bmx-adapter-orion/prod/orion",
                    {"bmx_token": {"href": "/token"}, "self": {"href": "/"}},
                    ["liveRadio"],
                ),
                service(
                    "RADIO_BROWSER",
                    39,
                    "Radio Browser",
                    "Community radio station directory radio-browser.info",
                    RADIO_BROWSER_BASE,
                    {"bmx_token": {"href": "/token"}, "self": {"href": "/"}},
                    ["liveRadio"],
                ),
            ],
        }

    def bmx_services(self, request):
        return web.json_response(self.registry(request))

    @staticmethod
    def playback(name, image, stream_urls, links=None, realtime=True):
        streams = [
            {
                "_links": (links or {}).get("bmx_reporting")
                and {"bmx_reporting": links["bmx_reporting"]}
                or None,
                "bufferingTimeout": 20,
                "connectingTimeout": 10,
                "hasPlaylist": True,
                "isRealtime": realtime,
                "maxTimeout": 60,
                "streamUrl": url,
            }
            for url in stream_urls
        ]
        for stream in streams:
            if stream["_links"] is None:
                del stream["_links"]
        result = {
            "audio": {
                "hasPlaylist": True,
                "isRealtime": realtime,
                "maxTimeout": 60,
                "streamUrl": stream_urls[0],
                "streams": streams,
            },
            "imageUrl": image,
            "name": name,
            "streamType": "liveRadio" if realtime else "onDemand",
        }
        if links:
            result["_links"] = links
        return result

    async def _fetch(self, url):
        async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            resp.raise_for_status()
            return await resp.text()

    async def tunein_station(self, request, station_id):
        try:
            describe = ET.fromstring(await self._fetch(TUNEIN_DESCRIBE.format(station_id)))
            station = describe.find("body/outline/station")
            name = xml_text(station, "name")
            logo = xml_text(station, "logo")
        except (aiohttp.ClientError, asyncio.TimeoutError, ET.ParseError) as exc:
            self.logger.debug(f"TuneIn describe failed: {type(exc).__name__}")
            name, logo = station_id, ""
        try:
            urls = [
                line.strip()
                for line in (await self._fetch(TUNEIN_STREAM.format(station_id))).splitlines()
                if line.strip().startswith("http")
            ]
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            self.logger.warning(f"TuneIn station not available: {type(exc).__name__}")
            raise web.HTTPBadGateway() from exc
        if not urls:
            raise web.HTTPNotFound(text="station has no stream")
        report = f"/v1/report?stream_id=e1&guide_id={station_id}&listen_id=1&stream_type=liveRadio"
        links = {
            "bmx_favorite": {"href": f"/v1/favorite/{station_id}"},
            "bmx_nowplaying": {
                "href": f"/v1/now-playing/station/{station_id}",
                "useInternalClient": "ALWAYS",
            },
            "bmx_reporting": {"href": report},
        }
        result = self.playback(name, logo, urls, links)
        result["isFavorite"] = False
        return web.json_response(result)

    def orion_station(self, request):
        data = request.query.get("data", "")
        try:
            padded = data + "=" * (-len(data) % 4)
            station = json.loads(base64.urlsafe_b64decode(padded))
            stream = station["streamUrl"]
        except (ValueError, KeyError, TypeError) as exc:
            raise web.HTTPBadRequest(text="invalid station") from exc
        if not str(stream).startswith(("http://", "https://")):
            raise web.HTTPBadRequest(text="invalid stream URL")
        return web.json_response(
            self.playback(station.get("name", ""), station.get("imageUrl", ""), [stream])
        )
