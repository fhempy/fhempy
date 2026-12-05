"""Bose SoundTouch speakers without the Bose cloud.

Every speaker is one FHEM device. fhempy answers the cloud requests of the
speakers itself (cloud.py) and switches the speakers over to it on its own
through their diagnostic console (no USB stick, no app). Afterwards presets,
TuneIn, own radio streams, multiroom and the buttons work again.
"""

import asyncio
import secrets
import re
import socket
from urllib.parse import urlsplit

import aiohttp

from .. import fhem, generic, utils
from . import api, cloud, discovery

USAGE = (
    "Usage: define <name> fhempy bose_soundtouch <deviceID|IP>\n"
    "Autodiscovery finds the speakers and creates them."
)

PLAY_STATES = {
    "PLAY_STATE": "playing",
    "PAUSE_STATE": "paused",
    "STOP_STATE": "stopped",
    "BUFFERING_STATE": "buffering",
    "INVALID_PLAY_STATUS": "stopped",
}

SOURCE_NAMES = {
    "AUX": "aux",
    "BLUETOOTH": "bluetooth",
    "PRODUCT": "tv",
    "HDMI_1": "hdmi",
}


def _on_off(value):
    if value not in ("on", "off"):
        raise ValueError("choose on or off")
    return value


def _preset(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError("expected 1 to 6") from None
    if not 1 <= number <= 6:
        raise ValueError("expected 1 to 6")
    return number


def _volume(value):
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        raise ValueError("expected 0 to 100") from None
    if not 0 <= number <= 100:
        raise ValueError("expected 0 to 100")
    return number


def _port(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError("expected a port 1024 to 65535") from None
    if not 1024 <= number <= 65535:
        raise ValueError("expected a port 1024 to 65535")
    return number


def local_ip_for(host):
    """own IP address in the network of the speaker"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect((host, api.HTTP_PORT))
        return sock.getsockname()[0]
    except OSError:
        return utils.get_local_ip()
    finally:
        sock.close()


class bose_soundtouch(generic.FhemModule):
    # all speakers of this fhempy (FHEM name -> instance), for multiroom
    speakers = {}

    def __init__(self, logger):
        super().__init__(logger)
        self.session = None
        self.client = None
        self.cloud = None
        self.target = ""
        self.device_id = ""
        self.host = ""
        self.info = {}
        self.now_playing = {}
        self.sources = []
        self.bass_range = None
        self.zone = {"master": "", "members": []}
        self._ws_task = None
        self._setup_task = None
        self._setup_attempted = False
        self._errors = None
        self._restart_until = 0.0

    @staticmethod
    def validate_define(args, argsh):
        if len(args) != 4 or argsh:
            return USAGE
        return None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        error = self.validate_define(args, argsh)
        if error:
            return error
        await super().Define(hash, args, argsh)
        self.target = args[3]
        if api.DEVICE_ID.match(self.target):
            self.device_id = self.target.upper()
        else:
            self.host = self.target
        bose_soundtouch.speakers[hash["NAME"]] = self

        await self.set_attr_config(
            {
                "local_cloud": {
                    "default": "on",
                    "options": "on,off",
                    "format": _on_off,
                    "help": (
                        "on (default): fhempy replaces the switched off Bose cloud, the "
                        "speaker is switched over automatically (it restarts once).<br>"
                        "off: the speaker gets the Bose addresses back."
                    ),
                },
                "cloud_port": {
                    "default": cloud.DEFAULT_PORT,
                    "format": _port,
                    "help": (
                        f"Port of the local SoundTouch cloud in fhempy, default "
                        f"{cloud.DEFAULT_PORT}. All speakers must use the same port."
                    ),
                },
            }
        )
        await self.set_icon("audio_volume_high")
        self._errors = utils.ErrorLogger(self.logger, hash, state="offline")
        await self.update_set_config()
        await fhem.readingsSingleUpdateIfChanged(hash, "state", "connecting", 1)
        self.session = aiohttp.ClientSession()
        self.create_async_task(self.run())
        for name, other in list(bose_soundtouch.speakers.items()):
            if other is not self and hasattr(other, "hash"):
                utils.create_background_task(other.update_set_config())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await super().Undefine(hash)
        if bose_soundtouch.speakers.get(hash["NAME"]) is self:
            del bose_soundtouch.speakers[hash["NAME"]]
        if self.cloud is not None:
            self.cloud.remove_listener(self.cloud_event)
            await self.cloud.release()
            self.cloud = None
        if self.session is not None:
            await self.session.close()
            self.session = None

    async def set_attr_local_cloud(self, hash):
        if self.client is not None and self.info:
            self._setup_attempted = False
            self.start_cloud_setup()

    async def set_attr_cloud_port(self, hash):
        if self.cloud is not None and self.cloud.port != self._attr_cloud_port:
            self.cloud.remove_listener(self.cloud_event)
            await self.cloud.release()
            self.cloud = None
            await self.ensure_cloud()
            self._setup_attempted = False
            self.start_cloud_setup()

    # -- set commands -----------------------------------------------------

    async def update_set_config(self):
        sources = sorted(
            {
                SOURCE_NAMES[s["source"]]
                for s in self.sources
                if s["source"] in SOURCE_NAMES and s["status"] == "READY"
            }
            | {"aux", "bluetooth"}
        )
        others = sorted(n for n in bose_soundtouch.speakers if n != self.hash["NAME"])
        set_config = {
            "on": {"help": "Switch the speaker on (last source)."},
            "off": {"help": "Switch the speaker to standby."},
            "play": {},
            "pause": {},
            "playpause": {"help": "Toggle play and pause."},
            "stop": {},
            "next": {},
            "previous": {},
            "volume": {
                "args": ["volume"],
                "params": {"volume": {"format": _volume}},
                "options": "slider,0,1,100",
                "help": "Volume 0 to 100.",
            },
            "volumeUp": {"help": "Volume +5."},
            "volumeDown": {"help": "Volume -5."},
            "mute": {
                "args": ["value"],
                "params": {"value": {"default": "toggle"}},
                "options": "on,off,toggle",
            },
            "preset": {
                "args": ["number"],
                "params": {"number": {"format": _preset}},
                "options": "1,2,3,4,5,6",
                "help": "Play preset 1 to 6 (like the buttons on the speaker).",
            },
            "source": {
                "args": ["source"],
                "options": ",".join(sources),
                "help": "Switch to AUX, Bluetooth (or TV/HDMI on soundbars).",
            },
            "play_radio": {
                "args": ["station"],
                "text": True,
                "help": (
                    "<b>play_radio &lt;station&gt;</b><br>Plays an internet radio "
                    "station: a station name (searched on radio-browser.info, e.g. "
                    "<code>set &lt;name&gt; play_radio Radio Wien</code>), a stream "
                    "URL or a TuneIn id like s24896."
                ),
            },
            "save_preset": {
                "args": ["number"],
                "params": {"number": {"format": _preset}},
                "options": "1,2,3,4,5,6",
                "help": "Store what is playing now as preset 1 to 6.",
            },
            "remove_preset": {
                "args": ["number"],
                "params": {"number": {"format": _preset}},
                "options": "1,2,3,4,5,6",
            },
            "shuffle": {"args": ["value"], "params": {"value": {"format": _on_off}}, "options": "on,off"},
            "repeat": {"args": ["value"], "options": "off,one,all"},
            "notify": {
                "args": ["url", "volume"],
                "params": {"volume": {"optional": True, "format": _volume}},
                "help": (
                    "<b>notify &lt;url&gt; [volume]</b><br>Plays a short audio file (mp3) "
                    "over the music, e.g. a door bell. Only SoundTouch 10, 20 and 30 "
                    "series III and newer firmware."
                ),
            },
            "local_cloud_setup": {
                "help": (
                    "Switch the speaker over to the local SoundTouch cloud of fhempy "
                    "again (happens automatically, the speaker restarts once)."
                )
            },
        }
        if others:
            set_config["zone_add"] = {
                "args": ["speakers"],
                "options": "multiple-strict," + ",".join(others),
                "help": "Multiroom: these speakers play the same as this one.",
            }
            set_config["zone_remove"] = {
                "args": ["speakers"],
                "options": "multiple-strict," + ",".join(others),
            }
        set_config["zone_off"] = {"help": "Multiroom: end the group of this speaker."}
        if self.bass_range is not None:
            low, high = self.bass_range
            set_config["bass"] = {
                "args": ["bass"],
                "params": {"bass": {"format": "int"}},
                "options": f"slider,{low},1,{high}",
            }
        await self.set_set_config(set_config)

    def _client(self):
        if self.client is None:
            raise api.SoundTouchError("speaker is not connected")
        return self.client

    async def _run_set(self, coro):
        try:
            await coro
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def set_on(self, hash, params):
        if self.now_playing.get("source") == "STANDBY":
            return await self._run_set(self._client().key("POWER"))
        return ""

    async def set_off(self, hash, params):
        if self.now_playing.get("source") != "STANDBY":
            return await self._run_set(self._client().key("POWER"))
        return ""

    async def set_play(self, hash, params):
        return await self._run_set(self._client().key("PLAY"))

    async def set_pause(self, hash, params):
        return await self._run_set(self._client().key("PAUSE"))

    async def set_playpause(self, hash, params):
        return await self._run_set(self._client().key("PLAY_PAUSE"))

    async def set_stop(self, hash, params):
        return await self._run_set(self._client().key("STOP"))

    async def set_next(self, hash, params):
        return await self._run_set(self._client().key("NEXT_TRACK"))

    async def set_previous(self, hash, params):
        return await self._run_set(self._client().key("PREV_TRACK"))

    async def set_volume(self, hash, params):
        return await self._run_set(self._client().set_volume(params["volume"]))

    async def _volume_step(self, step):
        current = int(await fhem.ReadingsVal(self.hash["NAME"], "volume", "0") or 0)
        await self._client().set_volume(max(0, min(100, current + step)))

    async def set_volumeUp(self, hash, params):
        return await self._run_set(self._volume_step(5))

    async def set_volumeDown(self, hash, params):
        return await self._run_set(self._volume_step(-5))

    async def set_mute(self, hash, params):
        value = params["value"]
        if value not in ("on", "off", "toggle"):
            return "choose on, off or toggle"
        muted = await fhem.ReadingsVal(hash["NAME"], "mute", "off") == "on"
        if value == "toggle" or (value == "on") != muted:
            return await self._run_set(self._client().key("MUTE"))
        return ""

    async def set_preset(self, hash, params):
        return await self._run_set(self._client().key(f"PRESET_{params['number']}"))

    async def set_source(self, hash, params):
        wanted = params["source"]
        for source, name in SOURCE_NAMES.items():
            if name == wanted:
                account = next(
                    (s["account"] for s in self.sources if s["source"] == source),
                    source if source == "AUX" else "",
                )
                item = {"source": source, "account": account, "name": wanted}
                return await self._run_set(self._client().select(item))
        return f"Unknown source {wanted}"

    async def set_shuffle(self, hash, params):
        return await self._run_set(
            self._client().key("SHUFFLE_ON" if params["value"] == "on" else "SHUFFLE_OFF")
        )

    async def set_repeat(self, hash, params):
        keys = {"off": "REPEAT_OFF", "one": "REPEAT_ONE", "all": "REPEAT_ALL"}
        if params["value"] not in keys:
            return "choose off, one or all"
        return await self._run_set(self._client().key(keys[params["value"]]))

    async def set_notify(self, hash, params):
        url = params["url"]
        if not url.startswith(("http://", "https://")):
            return "notify needs a http(s) URL"
        return await self._run_set(self._client().play_url(url, params.get("volume")))

    async def radio_item(self, station):
        station = station.strip()
        if cloud.TUNEIN_ID.match(station):
            return cloud.tunein_item(station)
        if station.startswith(("http://", "https://")):
            name = urlsplit(station).hostname or "Radio"
            return cloud.stream_item(name, station)
        url = "https://all.api.radio-browser.info/json/stations/search"
        query = {
            "name": station,
            "limit": "1",
            "order": "clickcount",
            "reverse": "true",
            "hidebroken": "true",
        }
        try:
            async with self.session.get(
                url,
                params=query,
                headers={"User-Agent": "fhempy-bose_soundtouch"},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                resp.raise_for_status()
                found = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as exc:
            raise api.SoundTouchError(f"radio search failed: {exc!r}") from exc
        if not found:
            raise api.SoundTouchError(f"no radio station found for {station!r}")
        hit = found[0]
        stream = hit.get("url_resolved") or hit.get("url") or ""
        if not stream.startswith(("http://", "https://")):
            raise api.SoundTouchError(f"no stream for {hit.get('name', station)!r}")
        return cloud.stream_item(
            (hit.get("name") or station).strip()[:60], stream, hit.get("favicon") or ""
        )

    async def set_play_radio(self, hash, params):
        if await fhem.ReadingsVal(hash["NAME"], "cloud", "") != "fhempy":
            return (
                "Internet radio needs the local cloud: the speaker is not switched "
                "over yet (reading cloud_setup)."
            )
        try:
            item = await self.radio_item(params["station"])
            await self._client().select(item)
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def set_save_preset(self, hash, params):
        item = (self.now_playing or {}).get("item")
        if not item or not item.get("location") or item["source"] in ("STANDBY", "AUX", "BLUETOOTH"):
            return "Nothing which can be stored is playing (e.g. a radio station)."
        item = dict(item)
        item["name"] = item.get("name") or self.now_playing.get("station") or "Preset"
        if not item.get("art"):
            item["art"] = self.now_playing.get("art", "")
        return await self._run_set(self._client().store_preset(params["number"], item))

    async def set_remove_preset(self, hash, params):
        return await self._run_set(self._client().remove_preset(params["number"]))

    async def set_bass(self, hash, params):
        return await self._run_set(self._client().set_bass(params["bass"]))

    def _zone_targets(self, names):
        targets = []
        for name in [n for n in re.split(r"[,\s]+", names or "") if n]:
            other = bose_soundtouch.speakers.get(name)
            if other is None or other is self:
                raise api.SoundTouchError(f"{name} is no other SoundTouch speaker")
            if not other.device_id or not other.host:
                raise api.SoundTouchError(f"{name} is not connected")
            targets.append((other.device_id, other.host))
        if not targets:
            raise api.SoundTouchError("no speaker selected")
        return targets

    async def set_zone_add(self, hash, params):
        try:
            targets = self._zone_targets(params["speakers"])
            client = self._client()
            zone = await client.zone()
            if zone["master"] == self.device_id and zone["members"]:
                await client.add_zone_slave(self.device_id, targets)
            else:
                members = [(self.device_id, self.host)] + targets
                await client.set_zone(self.device_id, members, self.host)
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def set_zone_remove(self, hash, params):
        try:
            targets = self._zone_targets(params["speakers"])
            await self._client().remove_zone_slave(self.device_id, targets)
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def set_zone_off(self, hash, params):
        try:
            zone = await self._client().zone()
            master = zone["master"]
            if not master:
                return ""
            if master == self.device_id:
                others = [
                    (m["device_id"], m["ip"])
                    for m in zone["members"]
                    if m["device_id"] != self.device_id
                ]
                if others:
                    await self.client.remove_zone_slave(self.device_id, others)
                return ""
            master_ip = next(
                (m["ip"] for m in zone["members"] if m["device_id"] == master), ""
            )
            for other in bose_soundtouch.speakers.values():
                if other.device_id == master and other.host:
                    master_ip = other.host
            if not master_ip:
                return "Master of the group not found"
            await api.SoundTouchClient(self.session, master_ip).remove_zone_slave(
                master, [(self.device_id, self.host)]
            )
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def set_local_cloud_setup(self, hash, params):
        if self.client is None:
            return "Speaker is not connected"
        self._setup_attempted = False
        self.start_cloud_setup(force=True)
        return ""

    # -- connection ---------------------------------------------------------

    async def resolve_host(self):
        if self.host and not self.device_id:
            return self.host
        cached = await fhem.ReadingsVal(self.hash["NAME"], "ip", "")
        if cached:
            try:
                info = await api.SoundTouchClient(self.session, cached).info()
                if info["device_id"].upper() == self.device_id:
                    return cached
            except api.SoundTouchError:
                pass
        found = await discovery.find_speakers(wait=4, session=self.session)
        if self.device_id in found:
            return found[self.device_id]["ip"]
        raise api.SoundTouchError(f"speaker {self.device_id} not found in the network")

    async def run(self):
        while True:
            try:
                await self.connect_and_listen()
            except asyncio.CancelledError:
                raise
            except api.SoundTouchError as exc:
                self._errors.failed(
                    f"SoundTouch {self.target}: {exc}", traceback=False, expected=True
                )
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
                self._errors.failed(f"SoundTouch {self.target}: {exc!r}", traceback=False)
            except Exception:
                self._errors.failed(f"SoundTouch {self.target} failed")
            self.client = None
            delay = self._errors.next_delay(maximum=120)
            if asyncio.get_running_loop().time() < self._restart_until:
                delay = 5  # the speaker restarts after the switch, back soon
            await asyncio.sleep(delay)

    async def connect_and_listen(self):
        host = await self.resolve_host()
        client = api.SoundTouchClient(self.session, host)
        info = await client.info()
        self.host = host
        if not self.device_id:
            self.device_id = info["device_id"].upper()
        self.info = info
        self.client = client
        self.bass_range = await client.bass_capabilities()
        await self.ensure_cloud()
        await self.update_info(info)
        await self.refresh_all()
        self._errors.success()
        self.start_cloud_setup()
        await self.update_set_config()
        async for event in client.events():
            await self.handle_event(event)
        raise api.SoundTouchError("websocket closed")

    async def refresh_all(self):
        client = self._client()
        self.sources = await client.sources()
        self.zone = await client.zone()
        await self.update_volume(await client.volume())
        await self.update_presets(await client.presets())
        await self.update_now_playing(await client.now_playing())
        await self.update_zone(self.zone)
        if self.bass_range is not None:
            await fhem.readingsSingleUpdateIfChanged(self.hash, "bass", await client.bass(), 1)

    async def handle_event(self, root):
        if root.tag != "updates":
            return
        client = self._client()
        for update in root:
            tag = update.tag
            if tag == "nowPlayingUpdated" and update.find("nowPlaying") is not None:
                await self.update_now_playing(api.parse_now_playing(update.find("nowPlaying")))
            elif tag == "volumeUpdated" and update.find("volume") is not None:
                await self.update_volume(api.parse_volume(update.find("volume")))
            elif tag == "presetsUpdated":
                presets = update.find("presets")
                parsed = api.parse_presets(presets) if presets is not None else await client.presets()
                await self.update_presets(parsed)
            elif tag == "zoneUpdated":
                self.zone = await client.zone()
                await self.update_zone(self.zone)
            elif tag == "bassUpdated" and self.bass_range is not None:
                await fhem.readingsSingleUpdateIfChanged(self.hash, "bass", await client.bass(), 1)
            elif tag == "sourcesUpdated":
                self.sources = await client.sources()
                await self.update_set_config()
            elif tag in ("infoUpdated", "nameUpdated"):
                self.info = await client.info()
                await self.update_info(self.info)

    # -- readings -------------------------------------------------------------

    async def update_info(self, info):
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "name", info["name"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "model", info["type"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "firmware", info["firmware"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "deviceID", self.device_id)
            await fhem.readingsBulkUpdateIfChanged(self.hash, "ip", self.host)
            await fhem.readingsBulkUpdateIfChanged(self.hash, "account", info["account"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "cloud", self.cloud_kind(info))
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_volume(self, volume):
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "volume", volume["volume"])
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "mute", "on" if volume["mute"] else "off"
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_presets(self, presets):
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for number in range(1, 7):
                item = presets.get(str(number))
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, f"preset{number}", item["name"] if item else "-"
                )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_now_playing(self, playing):
        self.now_playing = playing
        standby = playing["source"] in ("STANDBY", "INVALID_SOURCE")
        if standby:
            state = "standby"
        else:
            state = PLAY_STATES.get(playing["play_status"], "on")
            if playing["source"] in ("AUX", "BLUETOOTH", "PRODUCT") and not playing["play_status"]:
                state = "playing"
        item = playing.get("item") or {}
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "power", "off" if standby else "on")
            await fhem.readingsBulkUpdateIfChanged(self.hash, "source", playing["source"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "playStatus", state)
            await fhem.readingsBulkUpdateIfChanged(self.hash, "track", playing["track"] or "-")
            await fhem.readingsBulkUpdateIfChanged(self.hash, "artist", playing["artist"] or "-")
            await fhem.readingsBulkUpdateIfChanged(self.hash, "album", playing["album"] or "-")
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "station", playing["station"] or item.get("name") or "-"
            )
            await fhem.readingsBulkUpdateIfChanged(self.hash, "cover", playing["art"] or "-")
            await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    def _speaker_name(self, device_id):
        for name, other in bose_soundtouch.speakers.items():
            if other.device_id == device_id:
                return name
        return device_id

    async def update_zone(self, zone):
        master = zone["master"]
        if not master:
            role, members = "none", "-"
        else:
            role = "master" if master == self.device_id else "member"
            names = [
                self._speaker_name(m["device_id"])
                for m in zone["members"]
                if m["device_id"] != master
            ]
            members = ",".join([self._speaker_name(master)] + names)
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "zone", role)
            await fhem.readingsBulkUpdateIfChanged(self.hash, "zoneMembers", members)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    # -- local cloud --------------------------------------------------------

    def cloud_kind(self, info):
        marge = info.get("marge_url", "")
        if not marge:
            return "unknown"
        if urlsplit(marge).hostname == "streaming.bose.com":
            return "bose"
        if self.cloud is not None and self.is_own_url(marge):
            return "fhempy"
        return "other"

    def is_own_url(self, marge, exact=False):
        parts = urlsplit(marge)
        if parts.path.rstrip("/") != "/marge" or parts.port != self.cloud.port:
            return False
        if not exact:
            return True
        return marge == self.cloud.urls(local_ip_for(self.host))["margeServerUrl"]

    async def ensure_cloud(self):
        if self.cloud is not None:
            return
        try:
            self.cloud = await cloud.LocalCloud.get(self._attr_cloud_port, self.logger)
        except OSError as exc:
            await fhem.readingsSingleUpdateIfChanged(
                self.hash,
                "cloud_setup",
                f"port {self._attr_cloud_port} is in use, set attribute cloud_port",
                1,
            )
            raise api.SoundTouchError(
                f"local cloud can't listen on port {self._attr_cloud_port}: {exc}"
            ) from exc
        self.cloud.add_listener(self.cloud_event)

    def cloud_event(self, device_id, what):
        if device_id == self.device_id and what == "presets" and self.client is not None:
            utils.create_background_task(self._refresh_presets())

    async def _refresh_presets(self):
        try:
            await self.update_presets(await self._client().presets())
        except api.SoundTouchError:
            pass

    def start_cloud_setup(self, force=False):
        if self._setup_task is not None and not self._setup_task.done():
            return
        self._setup_task = self.create_async_task(self.cloud_setup(force))

    async def _setup_state(self, text):
        await fhem.readingsSingleUpdateIfChanged(self.hash, "cloud_setup", text, 1)

    async def cloud_setup(self, force=False):
        """Switches the speaker to the local cloud (or back to Bose)."""
        client = self._client()
        info = await client.info()
        await self.ensure_cloud()
        own_ip = local_ip_for(self.host)
        urls = self.cloud.urls(own_ip)
        enabled = self._attr_local_cloud == "on"
        marge = info["marge_url"]

        if not enabled:
            if self.cloud_kind(info) == "fhempy":
                self._setup_attempted = True
                await self._switch_urls(api.BOSE_URLS, "switched back to Bose")
            else:
                await self._setup_state("off")
            return

        if marge == urls["margeServerUrl"] and not force:
            await self._remember(client, info)
            await self._setup_state("done")
            return
        if self._setup_attempted and not force:
            # switched once in this run and it didn't stick: no restart loop
            await self._setup_state(
                "failed: the speaker did not keep the new addresses, "
                "try set local_cloud_setup"
            )
            return

        self._setup_attempted = True
        try:
            await self._setup_state("saving presets")
            account = info["account"]
            if not api.ACCOUNT_ID.match(account or ""):
                account = await self._pair_account(client)
                info = await client.info()
            await self._remember(client, info, account)
            await self._setup_state("switching over")
            await self._switch_urls(urls, "speaker restarts")
        except api.SoundTouchError as exc:
            self.logger.warning(f"Switching {self.hash['NAME']} to the local cloud failed: {exc}")
            await self._setup_state(f"failed: {exc}")

    async def _remember(self, client, info, account=None):
        account = account or info["account"]
        if not api.ACCOUNT_ID.match(account or ""):
            return
        presets = await client.presets()
        recents = await client.recents()
        info = dict(info, ip=self.host, device_id=self.device_id)
        self.cloud.store.add_device(account, info, presets, recents, self.sources)
        await self.cloud.store.save(account)

    async def _pair_account(self, client):
        """A speaker without account (e.g. after a factory reset) gets one."""
        existing = sorted(self.cloud.store.accounts)
        account = existing[0] if existing else str(1000000 + secrets.randbelow(9000000))
        if "/setMargeAccount" in await client.supported_urls():
            try:
                await client.set_marge_account(account)
                return account
            except api.SoundTouchError:
                pass
        async with api.Console(self.host) as console:
            await console.set_account(account)
        return account

    async def _switch_urls(self, urls, done_text):
        async with api.Console(self.host) as console:
            await console.set_urls(urls)
            await console.reboot()
        self._restart_until = asyncio.get_running_loop().time() + 300
        self.logger.info(f"{self.hash['NAME']}: cloud addresses changed, speaker restarts")
        await self._setup_state(done_text)
