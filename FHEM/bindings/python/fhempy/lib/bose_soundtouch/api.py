"""Local API of Bose SoundTouch speakers.

HTTP on port 8090 (XML), events by websocket on port 8080 (protocol "gabbo")
and the diagnostic console on TCP port 17000, which can change the cloud
addresses the speaker uses (no USB stick or root shell needed).
"""

import asyncio
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit, urlunsplit
from xml.sax.saxutils import escape, quoteattr

import aiohttp

HTTP_PORT = 8090
WS_PORT = 8080
CONSOLE_PORT = 17000

KEYS = (
    "PLAY",
    "PAUSE",
    "PLAY_PAUSE",
    "STOP",
    "PREV_TRACK",
    "NEXT_TRACK",
    "THUMBS_UP",
    "THUMBS_DOWN",
    "MUTE",
    "VOLUME_UP",
    "VOLUME_DOWN",
    "POWER",
    "SHUFFLE_ON",
    "SHUFFLE_OFF",
    "REPEAT_OFF",
    "REPEAT_ONE",
    "REPEAT_ALL",
    "PRESET_1",
    "PRESET_2",
    "PRESET_3",
    "PRESET_4",
    "PRESET_5",
    "PRESET_6",
    "AUX_INPUT",
)

# the cloud addresses of a speaker which was never changed
BOSE_URLS = {
    "margeServerUrl": "https://streaming.bose.com",
    "statsServerUrl": "https://events.api.bosecm.com",
    "swUpdateUrl": "https://worldwide.bose.com/updates/soundtouch",
    "bmxRegistryUrl": "https://content.api.bose.io/bmx/registry/v1/services",
}

# app key of the SoundTouch notification API, the same as FHEM's BOSEST uses
APP_KEY = "Ml7YGAI9JWjFhU7D348e86JPXtisddBa"

DIALOG_MODE = "AUDIO_MODE_DIALOG"

DEVICE_ID = re.compile(r"^[0-9A-Fa-f]{12}$")
ACCOUNT_ID = re.compile(r"^\d{1,20}$")


class SoundTouchError(Exception):
    pass


def text(element, path, default=""):
    if element is None:
        return default
    found = element.find(path)
    if found is None or found.text is None:
        return default
    return found.text.strip()


def content_item_xml(item):
    """ContentItem XML of a dict with source, type, location, account, name, art"""
    attrs = [f"source={quoteattr(item.get('source', ''))}"]
    if item.get("type"):
        attrs.append(f"type={quoteattr(item['type'])}")
    attrs.extend(
        [
            f"location={quoteattr(item.get('location', ''))}",
            f"sourceAccount={quoteattr(item.get('account', ''))}",
            'isPresetable="true"',
        ]
    )
    inner = f"<itemName>{escape(item.get('name', ''))}</itemName>"
    if item.get("art"):
        inner += f"<containerArt>{escape(item['art'])}</containerArt>"
    return f"<ContentItem {' '.join(attrs)}>{inner}</ContentItem>"


def parse_content_item(element):
    """dict of a ContentItem element (None if there is none)"""
    if element is None:
        return None
    return {
        "source": element.attrib.get("source", ""),
        "type": element.attrib.get("type", ""),
        "location": element.attrib.get("location", ""),
        "account": element.attrib.get("sourceAccount", ""),
        "name": text(element, "itemName"),
        "art": text(element, "containerArt"),
        "presetable": element.attrib.get("isPresetable", ""),
    }


def parse_info(root):
    info = {
        "device_id": root.attrib.get("deviceID", ""),
        "name": text(root, "name"),
        "type": text(root, "type"),
        "account": text(root, "margeAccountUUID"),
        "marge_url": text(root, "margeURL"),
        "module_type": text(root, "moduleType"),
        "firmware": "",
        "serial": "",
        "product_serial": "",
        "ip": "",
        "mac": "",
    }
    components = root.find("components")
    for component in components if components is not None else []:
        category = text(component, "componentCategory")
        if category == "SCM":
            info["firmware"] = text(component, "softwareVersion").split(" ")[0]
            info["serial"] = text(component, "serialNumber")
        elif category == "PackagedProduct":
            info["product_serial"] = text(component, "serialNumber")
    for network in root.findall("networkInfo"):
        if network.attrib.get("type") == "SCM" or not info["ip"]:
            info["ip"] = text(network, "ipAddress")
            info["mac"] = text(network, "macAddress")
    return info


def parse_now_playing(root):
    art = root.find("art")
    play_time = root.find("time")
    connection = root.find("connectionStatusInfo")
    return {
        "source": root.attrib.get("source", ""),
        "account": root.attrib.get("sourceAccount", ""),
        "item": parse_content_item(root.find("ContentItem")),
        "track": text(root, "track"),
        "artist": text(root, "artist"),
        "album": text(root, "album"),
        "station": text(root, "stationName"),
        "art": (art.text or "").strip() if art is not None else "",
        "play_status": text(root, "playStatus"),
        "shuffle": text(root, "shuffleSetting"),
        "repeat": text(root, "repeatSetting"),
        "stream_type": text(root, "streamType"),
        "station_location": text(root, "stationLocation"),
        "track_id": text(root, "trackID"),
        "artist_id": text(root, "artistID"),
        "rating": text(root, "rating"),
        "description": text(root, "description"),
        "time": (play_time.text or "").strip() if play_time is not None else "",
        "time_total": play_time.attrib.get("total", "") if play_time is not None else "",
        "art_status": art.attrib.get("artImageStatus", "") if art is not None else "",
        "connection_status": connection.attrib.get("status", "")
        if connection is not None
        else "",
    }


def parse_volume(root):
    return {
        "volume": int(text(root, "actualvolume", "0") or 0),
        "target": int(text(root, "targetvolume", "0") or 0),
        "mute": text(root, "muteenabled") == "true",
    }


def parse_presets(root):
    presets = {}
    for preset in root.findall("preset"):
        item = parse_content_item(preset.find("ContentItem"))
        if item is None:
            continue
        item["created"] = preset.attrib.get("createdOn", "")
        item["updated"] = preset.attrib.get("updatedOn", "")
        presets[preset.attrib.get("id", "")] = item
    return presets


def parse_recents(root):
    recents = []
    for recent in root.findall("recent"):
        item = parse_content_item(recent.find("contentItem"))
        if item is None:
            item = parse_content_item(recent.find("ContentItem"))
        if item is None:
            continue
        item["time"] = recent.attrib.get("utcTime", "")
        recents.append(item)
    return recents


def parse_sources(root):
    sources = []
    for source in root.findall("sourceItem"):
        sources.append(
            {
                "source": source.attrib.get("source", ""),
                "account": source.attrib.get("sourceAccount", ""),
                "status": source.attrib.get("status", ""),
                "local": source.attrib.get("isLocal", "") == "true",
                "name": (source.text or "").strip(),
            }
        )
    return sources


def parse_zone(root):
    members = []
    for member in root.findall("member"):
        members.append(
            {"device_id": (member.text or "").strip(), "ip": member.attrib.get("ipaddress", "")}
        )
    return {"master": root.attrib.get("master", ""), "members": members}


def _attr_or_child(element, name):
    value = element.attrib.get(name)
    if value is None:
        value = text(element, name)
    return value.strip()


def parse_media_servers(root):
    """DLNA servers the speaker sees: list of dicts id, name, ip"""
    servers = []
    for server in root.iter("media_server") if root is not None else []:
        servers.append(
            {
                "id": _attr_or_child(server, "id"),
                "name": _attr_or_child(server, "friendly_name"),
                "ip": _attr_or_child(server, "ip"),
            }
        )
    return [s for s in servers if s["id"]]


def zone_xml(master_id, members, sender_ip=""):
    """members: list of (device_id, ip)"""
    attrs = f"master={quoteattr(master_id)}"
    if sender_ip:
        attrs += f" senderIPAddress={quoteattr(sender_ip)}"
    body = "".join(
        f"<member ipaddress={quoteattr(ip)}>{escape(device_id)}</member>"
        for device_id, ip in members
    )
    return f"<zone {attrs}>{body}</zone>"


class SoundTouchClient:
    def __init__(self, session, host):
        self.session = session
        self.host = host

    @property
    def base(self):
        # the local API of the speakers has no TLS
        return urlunsplit(("http", f"{self.host}:{HTTP_PORT}", "", "", ""))

    async def request(self, method, path, body=None, seconds=10):
        try:
            async with self.session.request(
                method,
                self.base + path,
                data=body.encode("utf-8") if body is not None else None,
                headers={"Content-Type": "application/xml"} if body else None,
                timeout=aiohttp.ClientTimeout(total=seconds),
            ) as resp:
                data = await resp.read()
                if resp.status >= 400:
                    raise SoundTouchError(
                        f"{path} answered HTTP {resp.status}: {data[:200]!r}"
                    )
        except (aiohttp.ClientError, OSError) as exc:
            raise SoundTouchError(f"{self.host} not reachable: {exc!r}") from exc
        if not data.strip():
            return None
        try:
            root = ET.fromstring(data)
        except ET.ParseError as exc:
            raise SoundTouchError(f"{path}: invalid XML") from exc
        if root.tag == "errors":
            raise SoundTouchError(
                f"{path}: " + ", ".join((e.text or "").strip() for e in root)
            )
        return root

    async def get(self, path):
        return await self.request("GET", path)

    async def post(self, path, body):
        return await self.request("POST", path, body)

    async def info(self):
        return parse_info(await self.get("/info"))

    async def now_playing(self):
        return parse_now_playing(await self.get("/now_playing"))

    async def volume(self):
        return parse_volume(await self.get("/volume"))

    async def presets(self):
        return parse_presets(await self.get("/presets"))

    async def recents(self):
        return parse_recents(await self.get("/recents"))

    async def sources(self):
        return parse_sources(await self.get("/sources"))

    async def zone(self):
        return parse_zone(await self.get("/getZone"))

    async def supported_urls(self):
        try:
            root = await self.get("/supportedURLs")
        except SoundTouchError:
            return set()
        return {url.attrib.get("location", "") for url in root.findall("URL")}

    async def bass_capabilities(self):
        try:
            root = await self.get("/bassCapabilities")
        except SoundTouchError:
            return None
        if text(root, "bassAvailable") != "true":
            return None
        return int(text(root, "bassMin", "-9")), int(text(root, "bassMax", "0"))

    async def bass(self):
        return int(text(await self.get("/bass"), "actualbass", "0") or 0)

    async def set_bass(self, value):
        await self.post("/bass", f"<bass>{int(value)}</bass>")

    async def _optional(self, path):
        """answer of path, None if the speaker doesn't have it"""
        try:
            return await self.get(path)
        except SoundTouchError:
            return None

    async def tone_controls(self):
        """(bass, treble) -100 to 100 of soundbars, None on other speakers"""
        root = await self._optional("/audioproducttonecontrols")
        if root is None or root.find("bass") is None or root.find("treble") is None:
            return None
        return tuple(
            int(root.find(name).attrib.get("value") or 0) for name in ("bass", "treble")
        )

    async def set_tone_controls(self, bass, treble):
        await self.post(
            "/audioproducttonecontrols",
            f'<audioproducttonecontrols><bass value="{int(bass)}"/>'
            f'<treble value="{int(treble)}"/></audioproducttonecontrols>',
        )

    async def dialog(self):
        """dialog mode (clearer speech) of soundbars, None on other speakers"""
        root = await self._optional("/audiodspcontrols")
        if root is None:
            return None
        return root.attrib.get("audiomode") == DIALOG_MODE

    async def set_dialog(self, on):
        mode = DIALOG_MODE if on else "AUDIO_MODE_NORMAL"
        await self.post("/audiodspcontrols", f'<audiodspcontrols audiomode="{mode}"/>')

    async def balance(self):
        """left/right balance of stereo pairs, None on other speakers"""
        root = await self._optional("/balance")
        if text(root, "balanceAvailable") != "true":
            return None
        return int(text(root, "actualBalance", "0") or 0)

    async def set_balance(self, value):
        await self.post(
            "/balance",
            f"<balance><targetBalance>{int(value)}</targetBalance></balance>",
        )

    async def play_notification(self):
        """short tone"""
        await self.get("/playNotification")

    async def capabilities(self):
        """features of the speaker, e.g. {"clockDisplay": True}"""
        try:
            root = await self.get("/capabilities")
        except SoundTouchError:
            return {}
        result = {}
        for child in root if root is not None else []:
            value = (child.text or "").strip().lower()
            if value in ("true", "false"):
                result[child.tag] = value == "true"
        return result

    async def clock_display(self, enable):
        value = "true" if enable else "false"
        await self.post(
            "/clockDisplay",
            f'<clockDisplay><clockConfig userEnable="{value}"/></clockDisplay>',
        )

    async def media_servers(self):
        try:
            return parse_media_servers(await self.get("/listMediaServers"))
        except SoundTouchError:
            return []

    @staticmethod
    def _credentials(name, user):
        return (
            f'<credentials source="STORED_MUSIC" displayName={quoteattr(name)}>'
            f"<user>{escape(user)}</user><pass/></credentials>"
        )

    async def add_media_server(self, name, server_id):
        await self.post("/setMusicServiceAccount", self._credentials(name, server_id + "/0"))

    async def remove_media_server(self, name, account):
        await self.post("/removeMusicServiceAccount", self._credentials(name, account))

    async def search_track(self, account, name):
        """first track called name on a DLNA server (STORED_MUSIC account)"""
        root = await self.post(
            "/search",
            f'<search source="STORED_MUSIC" sourceAccount={quoteattr(account)}>'
            "<startItem>1</startItem><numItems>1</numItems>"
            f'<searchTerm filter="track">{escape(name)}</searchTerm></search>',
        )
        if root is None:
            return None
        found = root.find(".//item/ContentItem")
        return parse_content_item(found)

    async def bluetooth_pairing(self):
        await self.get("/enterBluetoothPairing")

    async def key(self, key):
        if key not in KEYS:
            raise SoundTouchError(f"unknown key {key}")
        for state in ("press", "release"):
            await self.post(
                "/key", f'<key state="{state}" sender="Gabbo">{key}</key>'
            )

    async def set_volume(self, volume):
        await self.post("/volume", f"<volume>{int(volume)}</volume>")

    async def select(self, item):
        await self.post("/select", content_item_xml(item))

    async def store_preset(self, number, item):
        await self.post(
            "/storePreset", f'<preset id="{int(number)}">{content_item_xml(item)}</preset>'
        )

    async def remove_preset(self, number):
        await self.post("/removePreset", f'<preset id="{int(number)}"/>')

    async def set_zone(self, master_id, members, sender_ip=""):
        await self.post("/setZone", zone_xml(master_id, members, sender_ip))

    async def add_zone_slave(self, master_id, members):
        await self.post("/addZoneSlave", zone_xml(master_id, members))

    async def remove_zone_slave(self, master_id, members):
        await self.post("/removeZoneSlave", zone_xml(master_id, members))

    async def set_marge_account(self, account):
        await self.post(
            "/setMargeAccount",
            "<PairDeviceWithAccount>"
            f"<accountId>{escape(account)}</accountId>"
            "<userAuthToken>fhempy</userAuthToken>"
            "</PairDeviceWithAccount>",
        )

    async def play_url(self, url, volume=None, message="fhempy"):
        """Short audio (notification) on top of the music, ST 10/20/30 III"""
        body = (
            f"<play_info><app_key>{APP_KEY}</app_key>"
            f"<url>{escape(url)}</url><service>fhempy</service>"
            f"<reason>{escape(message)}</reason><message>{escape(message)}</message>"
        )
        if volume is not None:
            body += f"<volume>{int(volume)}</volume>"
        body += "</play_info>"
        # the speaker may answer only after it fetched the audio
        await self.request("POST", "/speaker", body, seconds=30)

    async def events(self):
        """Yields the XML root of every websocket message until it closes."""
        async with self.session.ws_connect(
            urlunsplit(("ws", f"{self.host}:{WS_PORT}", "/", "", "")),
            protocols=("gabbo",),
            heartbeat=30,
            timeout=aiohttp.ClientWSTimeout(ws_close=10),
        ) as ws:
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    if msg.type in (aiohttp.WSMsgType.ERROR, aiohttp.WSMsgType.CLOSED):
                        break
                    continue
                try:
                    yield ET.fromstring(msg.data)
                except ET.ParseError:
                    continue


# ---------------------------------------------------------------------------
# diagnostic console on port 17000


def validate_url(url):
    """Only clean http(s) URLs go into console commands."""
    if not url or any(ch.isspace() for ch in url):
        raise SoundTouchError(f"invalid URL {url!r}")
    if any(ch in url for ch in "\"'`;\\|&$<>(){}"):
        raise SoundTouchError(f"invalid characters in {url!r}")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise SoundTouchError(f"invalid URL {url!r}")
    if parts.query or parts.fragment or parts.username:
        raise SoundTouchError(f"invalid URL {url!r}")
    return url


def parse_getpdo(response):
    """Values of `getpdo CurrentSystemConfiguration`: key { text: "..." }"""
    values = {}
    key = ""
    for raw in response.splitlines():
        line = raw.strip()
        while line.startswith("->"):
            line = line[2:].strip()
        if line.endswith("{"):
            head = line[:-1].strip()
            if re.fullmatch(r"[A-Za-z_]\w*", head):
                key = head
            continue
        if line == "}":
            key = ""
            continue
        if key and line.startswith("text:"):
            values[key] = line[5:].strip().strip('"')
    return values


def _response_lines(response):
    lines = []
    for raw in response.splitlines():
        line = raw.strip()
        while line.startswith("->"):
            line = line[2:].strip()
        if line:
            lines.append(line)
    return lines


def _not_found(response):
    low = response.lower()
    return (
        "command not found" in low
        or "unknown command" in low
        or "not implemented" in low
    )


class Console:
    """Diagnostic console of the speaker (TCP 17000, plain text lines)."""

    def __init__(self, host, port=None, idle=0.6, timeout=8):
        self.host = host
        self.port = port or CONSOLE_PORT
        self.idle = idle
        self.timeout = timeout
        self.reader = None
        self.writer = None

    async def __aenter__(self):
        try:
            self.reader, self.writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port), 5
            )
        except OSError as exc:
            raise SoundTouchError(
                f"console port {self.port} of {self.host} not reachable"
            ) from exc
        await self._read()
        return self

    async def __aexit__(self, *exc):
        if self.writer is not None:
            self.writer.close()
            try:
                await self.writer.wait_closed()
            except OSError:
                pass

    async def _read(self):
        data = b""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.timeout
        while loop.time() < deadline:
            wait = self.idle if data else min(2.0, deadline - loop.time())
            try:
                chunk = await asyncio.wait_for(self.reader.read(4096), wait)
            except asyncio.TimeoutError:
                break
            if not chunk:
                break
            data += chunk
        return data.decode("utf-8", errors="replace")

    async def command(self, cmd):
        if "\r" in cmd or "\n" in cmd:
            raise SoundTouchError("line breaks are not allowed")
        self.writer.write(cmd.encode("utf-8") + b"\r\n")
        await self.writer.drain()
        response = await self._read()
        if _not_found(response):
            raise SoundTouchError(f"speaker does not know {cmd.split(' ')[0]!r}")
        return response

    async def read_urls(self):
        return parse_getpdo(await self.command("getpdo CurrentSystemConfiguration"))

    async def set_urls(self, urls):
        """urls: dict like BOSE_URLS. Writes the runtime values, persists them
        with envswitch and verifies them."""
        for value in urls.values():
            validate_url(value)
        for key in ("bmxRegistryUrl", "statsServerUrl", "margeServerUrl", "swUpdateUrl"):
            response = await self.command(f"sys configuration {key} {urls[key]}")
            if not any(line.upper() == "OK" for line in _response_lines(response)):
                raise SoundTouchError(
                    f"speaker did not confirm {key}: {response.strip()[:120]!r}"
                )
        expected = (
            f"Setting Bose Server URLs to {urls['margeServerUrl']} and "
            f"{urls['swUpdateUrl']}"
        )
        response = await self.command(
            f"envswitch boseurls set {urls['margeServerUrl']} {urls['swUpdateUrl']}"
        )
        if not any(line.startswith(expected) for line in _response_lines(response)):
            raise SoundTouchError(
                f"speaker did not confirm envswitch: {response.strip()[:160]!r}"
            )
        current = await self.read_urls()
        for key, value in urls.items():
            if current.get(key) != value:
                raise SoundTouchError(
                    f"{key} is {current.get(key)!r} after the change, not {value!r}"
                )

    async def set_account(self, account):
        if not ACCOUNT_ID.match(account):
            raise SoundTouchError(f"invalid account {account!r}")
        await self.command(f"envswitch accountid set {account}")

    async def reboot(self):
        self.writer.write(b"sys reboot\r\n")
        await self.writer.drain()
