"""Bose SoundTouch speakers without the Bose cloud.

Every speaker is one FHEM device. fhempy answers the cloud requests of the
speakers itself (cloud.py) and switches the speakers over to it on its own
through their diagnostic console (no USB stick, no app). Afterwards presets,
TuneIn, own radio streams, multiroom and the buttons work again.

The set commands, readings and attributes are the same as those of the FHEM
module BOSEST, so notifies, DOIFs and dashboards keep working.
"""

import asyncio
import html
import json
import re
import secrets
import socket
import time
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import aiohttp

from .. import fhem, generic, utils
from ..core import tts
from . import api, cloud, discovery, other_cloud, progress

USAGE = (
    "Usage: define <name> fhempy bose_soundtouch <deviceID|IP>\n"
    "Autodiscovery finds the speakers and creates them."
)

# FHEM state like BOSEST
PLAY_STATES = {
    "PLAY_STATE": "playing",
    "PAUSE_STATE": "paused",
    "STOP_STATE": "stopped",
    "BUFFERING_STATE": "buffering",
    "INVALID_PLAY_STATUS": "invalid",
}
STANDBY_SOURCES = ("STANDBY", "INVALID_SOURCE")
LOCAL_SOURCES = ("AUX", "BLUETOOTH", "PRODUCT", "AIRPLAY", "HDMI_1")

# set source <value>: (speaker source, shown when the speaker has it)
SOURCE_COMMANDS = {
    "bluetooth": "BLUETOOTH",
    "bt-discover": "BLUETOOTH",
    "aux": "AUX",
    "airplay": "AIRPLAY",
    "tv": "PRODUCT",
    "hdmi1": "PRODUCT",
    "hdmi": "HDMI_1",
}
# inputs of soundbars are accounts of the source PRODUCT
PRODUCT_ACCOUNTS = {"tv": "TV", "hdmi1": "HDMI_1"}

PRESETS = 6
CHANNELS = 20
RECENTS = 15
SAVE_CHANNELS = [f"{n:02d}" for n in range(PRESETS + 1, CHANNELS + 1)]
DOUBLE_TAP = 1.0  # seconds between two presses of the same preset button
HTTP_PREFIXES = ("http://", "https://")
ON_OFF = "on,off"
TONE_MAX = 4  # bass and treble of soundbars: -4 to 4 in steps of 25
TONE_STEP = 25
BALANCE_MAX = 7
NO_SAVED_STATE = "No saved state, store it with set saveState first"
TIMER_COMMANDS = (
    "on-for-timer",
    "off-for-timer",
    "on-till",
    "off-till",
    "on-till-overnight",
    "off-till-overnight",
    "intervals",
)


def _on_off(value):
    if value not in ("on", "off"):
        raise ValueError("choose on or off")
    return value


def _preset(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError("expected 1 to 6") from None
    if not 1 <= number <= PRESETS:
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


def _limited(value, limit):
    """number between -limit and limit"""
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        number = limit + 1
    if abs(number) > limit:
        raise ValueError(f"expected -{limit} to {limit}")
    return number


def _wait(params):
    """optional delay in seconds of restoreState and restoreVolAndOff"""
    try:
        return max(0.0, float(params.get("seconds") or 0))
    except ValueError:
        return 0.0


def play_info(state, playing):
    """reading playinfo1 of BOSEST: what is playing in one HTML text"""
    if state not in ("playing", "buffering"):
        return state
    item = playing.get("item") or {}
    track, artist = playing["track"], playing["artist"]
    source = item.get("source", "")
    if source == "PRODUCT":
        return f"playing {item.get('account', '')}"
    if source == "BLUETOOTH":
        return f"playing <i>{track}</i><br>via <i>{playing['station']}</i>"
    if source == "TUNEIN":
        # track is the station, artist "artist - title"
        parts = artist.split(" - ")
        if len(parts) != 2:
            return f"playing <i>{track}</i>"
        return f"playing on <i>{track}</i>: <i>{parts[1]}</i><br>by <i>{parts[0]}</i>"
    title = track or playing["station"] or item.get("name", "")
    text = f"playing <i>{title}</i>"
    return f"{text}<br>by <i>{artist}</i>" if artist else text


def play_info_short(info):
    """reading playinfo2 of BOSEST: playinfo1 in one line for FHEMWEB"""
    info = re.sub(r"playing( on)? ", "", info, count=1)
    info = re.sub(r"\(\d{4}\)", "", info, count=1).replace("<br>", " ", 1)
    return re.sub(r"\s", "&nbsp;", info)


def _port(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError("expected a port 1024 to 65535") from None
    if not 1024 <= number <= 65535:
        raise ValueError("expected a port 1024 to 65535")
    return number


def _zero_one(value):
    if str(value) not in ("0", "1"):
        raise ValueError("choose 0 or 1")
    return str(value)


def volume_value(value, current):
    """BOSEST volume: 0..100 or relative +x / -x"""
    text = str(value).strip()
    try:
        number = int(float(text))
    except ValueError:
        raise ValueError(f"invalid volume {value!r}, expected 0 to 100, +x or -x") from None
    if text[:1] in ("+", "-"):
        number = int(current) + number
    return max(0, min(100, number))


def channel_numbers(spec):
    """attribute speakChannel: '1-6', '1,3,7-9' or BOSEST style '123456'"""
    numbers = set()
    for part in re.split(r"[,\s]+", str(spec or "").strip()):
        if not part:
            continue
        match = re.fullmatch(r"(\d+)-(\d+)", part)
        if match:
            numbers.update(range(int(match.group(1)), int(match.group(2)) + 1))
        elif part.isdigit() and len(part) > 2:
            numbers.update(int(digit) for digit in part)
        elif part.isdigit():
            numbers.add(int(part))
    return numbers


def parse_channel(value):
    """attribute channel_NN: itemName|type|location|source|sourceAccount"""
    fields = (str(value or "").split("|") + [""] * 5)[:5]
    if not fields[2] and not fields[3]:
        return None
    return {
        "name": fields[0],
        "type": fields[1],
        "location": fields[2],
        "source": fields[3],
        "account": fields[4],
    }


def channel_value(item):
    return "|".join(
        (item.get(key) or "").replace("|", "/")
        for key in ("name", "type", "location", "source", "account")
    )


def split_speak_args(words):
    """speak "text" [volume|+x|-x] [language]: FHEM's parseParams already
    joined the quoted text into one word. Unquoted text is all text."""
    if not words:
        return "", None, None
    if len(words) == 1 or " " not in words[0]:
        rest = words[1:]
        looks_like_options = rest and len(rest) <= 2 and all(
            re.fullmatch(r"[+-]?\d+|[a-z]{2}(-[A-Za-z]{2})?", w) for w in rest
        )
        if not looks_like_options or len(words) > 3:
            return " ".join(words).strip('"'), None, None
    text, rest = words[0].strip('"'), words[1:]
    volume = lang = None
    for word in rest:
        if re.fullmatch(r"[+-]?\d+", word) and volume is None:
            volume = word
        else:
            lang = word
    return text, volume, lang


def parse_time_of_day(value):
    match = re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", str(value).strip())
    if not match:
        raise ValueError(f"invalid time {value!r}, expected HH:MM or HH:MM:SS")
    hour, minute, second = (int(match.group(i) or 0) for i in (1, 2, 3))
    if hour > 23 or minute > 59 or second > 59:
        raise ValueError(f"invalid time {value!r}")
    return hour, minute, second


def seconds_until(value, overnight=False, now=None):
    now = now or datetime.now()
    hour, minute, second = parse_time_of_day(value)
    target = now.replace(hour=hour, minute=minute, second=second, microsecond=0)
    if target <= now:
        if not overnight:
            return None
        target += timedelta(days=1)
    return (target - now).total_seconds()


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


# seconds between mDNS searches for a speaker whose address doesn't answer
SEARCH_EVERY = 600
# after the restart: how often and every how many seconds the presets are read
PRESET_CHECKS = 6
PRESET_WAIT = 4
# longest notify sound (the speaker reports when it ends)
NOTIFY_SECONDS = 120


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
        self.presets = {}
        self.recents = []
        self.sources = []
        self.media_servers = []
        self.supported_urls = set()
        self.capabilities = {}
        self.bass_range = None
        # only soundbars and stereo pairs have these
        self.tone = None
        self.dialog = None
        self.balance = None
        self._saved_state = None
        self._mute_words = None
        self._saved_channels = set()
        self.zone = {"master": "", "members": []}
        self._setup_task = None
        self._setup_attempted = False
        # steps of the switch over for the browser
        self.progress = progress.Progress()
        self._presets_before = set()
        self._going_back = False
        self._errors = None
        self._restart_until = 0.0
        # mDNS search only now and then: it costs every device in the network
        self._last_search = None
        self._timer_task = None
        self._speech_task = None
        self._speech_done = None
        self._speech_location = ""
        self._speech_seen = False
        # last station before a speech, and the speech the speaker would
        # play again when it's switched on
        self._last_item = None
        self._stale_clip = ""
        self._clip = ""
        self._switch_source = None
        self._tap = ("", 0.0)
        self._last_zone_change = 0.0
        self._spoken_channel = ""
        self._zone_member_count = 0
        self._dlna_added = set()
        self._track_account = ""
        self._auto_zone_location = ""
        self.other_cloud = None
        # read before: while FHEM waits for FW_detailFn it answers no
        # command of another device (e.g. global), the page would time out
        self.german = False
        # what the user still has to do after taking over from another cloud
        self._cloud_note = None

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

        attr_config = {
            "local_cloud": {
                "default": "on",
                "options": ON_OFF,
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
            "ttsLanguage": {
                "default": "",
                "help": "Language of speak, e.g. de, en, fr. Empty: attr global language.",
            },
            "tts_device": {
                "default": "",
                "help": (
                    "Text to speech device for speak (e.g. a piper device). Empty: "
                    "the first one."
                ),
            },
            "ttsVolume": {
                "default": "",
                "help": (
                    "Volume of speak: 0 to 100 or +x/-x relative to the current "
                    "volume. Empty: current volume."
                ),
            },
            "ttsSpeakOnError": {
                "default": "1",
                "options": "0,1",
                "format": _zero_one,
                "help": "1 (default): a failed speak is written to the log as warning.",
            },
            "ttsDirectory": {
                "default": "",
                "help": "Not needed with fhempy (speech is served by fhempy itself), "
                "kept for BOSEST compatibility.",
            },
            "speakChannel": {
                "default": "",
                "help": (
                    "Speaks the name of a channel when it is selected, e.g. 1-6 or "
                    "1,3,7-9 (BOSEST style 123456 works too)."
                ),
            },
            "autoZone": {
                "default": "off",
                "options": ON_OFF,
                "format": _on_off,
                "help": (
                    "on: the speaker joins another speaker automatically when both "
                    "play the same."
                ),
            },
            "originHandler": {
                "default": "",
                "help": (
                    "Perl code run by set origin, $DEVICE and $ORIGIN are replaced "
                    "by the device name and the value, e.g. "
                    "<code>myRadio('$DEVICE','$ORIGIN')</code>"
                ),
            },
            "autoAddDLNAServers": {
                "default": "0",
                "options": "0,1",
                "format": _zero_one,
                "help": (
                    "1: all DLNA servers in the network are added to the music "
                    "library of the speaker. 0 (default): only a DLNA server on the "
                    "fhempy computer."
                ),
            },
        }
        for number in SAVE_CHANNELS:
            attr_config[f"channel_{number}"] = {
                "default": "",
                "function": "update_saved_channels",
                "help": (
                    "Channel 7 to 20: itemName|type|location|source|sourceAccount, "
                    "best stored with set saveChannel."
                ),
            }
        await self.set_attr_config(attr_config)
        await self.set_icon("audio_volume_high")
        self._errors = utils.ErrorLogger(
            self.logger, hash, state="offline", connection=True
        )
        await self.update_set_config()
        await fhem.readingsSingleUpdateIfChanged(hash, "state", "connecting", 1)
        self.session = aiohttp.ClientSession()
        self.create_async_task(self.run())
        for other in bose_soundtouch.speakers.values():
            if other is not self and hasattr(other, "hash"):
                utils.create_background_task(other.update_set_config())
                if other.progress.left:
                    utils.create_background_task(other.update_origin())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await super().Undefine(hash)
        self._cancel_timer()
        if bose_soundtouch.speakers.get(hash["NAME"]) is self:
            del bose_soundtouch.speakers[hash["NAME"]]
        if self.cloud is not None:
            self.cloud.remove_listener(self.cloud_event)
            await self.cloud.release()
            self.cloud = None
        if self.session is not None:
            await self.session.close()
            self.session = None

    # FHEM FUNCTION
    async def Set(self, hash, args, argsh):
        if len(args) > 2 and args[2] == "?" or len(args) < 2 or args[1] == "?":
            return await super().Set(hash, args, argsh)
        command = args[1]
        if command not in TIMER_COMMANDS:
            # like FHEM's SetExtensions: every set ends a running timer
            self._cancel_timer()
        if command in ("speak", "speakOff"):
            return self.speak_command(command, args[2:])
        if command in TIMER_COMMANDS:
            return await self.timer_command(command, args[2:])
        return await super().Set(hash, args, argsh)

    # FHEM FUNCTION
    async def Get(self, hash, args, argsh):
        # used by FHEMWEB, not listed: it's nothing for the user
        if len(args) > 1 and args[1] == "setup_status":
            return json.dumps(self.progress.status())
        return await super().Get(hash, args, argsh)

    def set_attr_local_cloud(self, hash):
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

    def _source_options(self):
        have = {s["source"] for s in self.sources}
        if not have:
            return "bluetooth,bt-discover,aux"
        return ",".join(cmd for cmd, source in SOURCE_COMMANDS.items() if source in have)

    def _tone_config(self):
        """bass, treble, dialog and balance, what the speaker has"""
        config = {}
        tone = {"options": f"slider,-{TONE_MAX},1,{TONE_MAX}"}
        if self.bass_range is not None:
            config["bass"] = {
                "args": ["bass"],
                "options": "slider,1,1,10",
                "help": "Bass 1 to 10.",
            }
        elif self.tone is not None:
            config["bass"] = {"args": ["bass"], **tone, "help": "Bass -4 to 4."}
        if self.tone is not None:
            config["treble"] = {"args": ["treble"], **tone, "help": "Treble -4 to 4."}
        if self.dialog is not None:
            config["dialog"] = {
                "args": ["value"],
                "options": "on,off,toggle",
                "help": "Dialog mode of the soundbar: speech is clearer.",
            }
        if self.balance is not None:
            config["balance"] = {
                "args": ["balance"],
                "options": f"slider,-{BALANCE_MAX},1,{BALANCE_MAX}",
                "help": "Left/right balance -7 to 7.",
            }
        return config

    def _others(self):
        return sorted(n for n in bose_soundtouch.speakers if n != self.hash["NAME"])

    async def update_set_config(self):
        others = self._others()
        zone_options = {"options": "multiple," + ",".join(others)} if others else {}
        dlna = sorted({s["name"].replace(" ", "_") for s in self.media_servers})
        connected = self._connected_dlna()
        set_config = {
            "on": {"help": "Switch the speaker on (last source)."},
            "off": {"help": "Switch the speaker to standby."},
            "power": {"help": "Like the power button: on or standby."},
            "play": {},
            "pause": {},
            "playPause": {"help": "Toggle play and pause."},
            "stop": {},
            "nextTrack": {},
            "prevTrack": {},
            "mute": {
                "args": ["value"],
                "params": {"value": {"default": "toggle"}},
                "options": "on,off,toggle",
            },
            "volume": {
                "args": ["volume"],
                "options": "slider,0,1,100",
                "help": "Volume 0 to 100, or relative: +5, -5.",
            },
            "channel": {
                "args": ["channel"],
                "options": ",".join(str(n) for n in range(1, CHANNELS + 1)),
                "help": (
                    "Channel 1 to 6 are the presets of the speaker, 7 to 20 are "
                    "stored in fhempy (set saveChannel)."
                ),
            },
            "saveChannel": {
                "args": ["channel"],
                "options": ",".join(SAVE_CHANNELS),
                "help": "Store what is playing now as channel 07 to 20.",
            },
            "recent": {
                "args": ["number"],
                "options": ",".join(str(n) for n in range(1, len(self.recents[:RECENTS]) + 1))
                or "1",
                "help": "Play an entry of the recently played list (reading recent_NN).",
            },
            "source": {
                "args": ["source"],
                "options": self._source_options(),
                "help": "bluetooth, bt-discover (pairing mode), aux, airplay.",
            },
            "shuffle": {
                "args": ["value"],
                "params": {"value": {"format": _on_off}},
                "options": ON_OFF,
            },
            "repeat": {"args": ["value"], "options": "all,one,off"},
            "playTrack": {
                "args": ["name"],
                "text": True,
                "help": "Search a track on the DLNA servers of the speaker and play it.",
            },
            "speak": {
                "args": ["text"],
                "text": True,
                "help": (
                    '<b>speak "text" [volume|+x|-x] [language]</b><br>Speaks the text, '
                    "afterwards the speaker plays what it played before."
                ),
            },
            "speakOff": {
                "args": ["text"],
                "text": True,
                "help": 'Like speak, the speaker switches off afterwards.',
            },
            "playEverywhere": {"help": "Multiroom: all speakers play what this one plays."},
            "stopPlayEverywhere": {"help": "Multiroom: end the group."},
            "createZone": {
                "args": ["deviceIDs"],
                **zone_options,
                "help": "Multiroom group with these speakers (deviceIDs or FHEM names).",
            },
            "addToZone": {"args": ["deviceIDs"], **zone_options},
            "removeFromZone": {"args": ["deviceIDs"], **zone_options},
            "addDLNAServer": {
                "args": ["name"],
                **({"options": ",".join(dlna)} if dlna else {}),
                "help": "Add a DLNA server of the network to the music library.",
            },
            "removeDLNAServer": {
                "args": ["name"],
                **({"options": ",".join(connected)} if connected else {}),
            },
            "playNotification": {"help": "Plays a short tone."},
            "origin": {
                "args": ["origin"],
                "text": True,
                "help": (
                    "tv, bluetooth or aux: switch to this source. Anything else runs "
                    "the attribute originHandler with this value."
                ),
            },
            "saveState": {
                "help": "Remember volume, sound settings and what is playing."
            },
            "restoreState": {
                "args": ["seconds"],
                "params": {"seconds": {"optional": True, "default": "0"}},
                "help": "Play what saveState remembered, optional after x seconds.",
            },
            "restoreVolAndOff": {
                "args": ["seconds"],
                "params": {"seconds": {"optional": True, "default": "0"}},
                "help": (
                    "Restore the volume saveState remembered and switch off, optional "
                    "after x seconds."
                ),
            },
            "reboot": {"help": "Restart the speaker."},
            "toggle": {},
            "on-for-timer": {"args": ["seconds"]},
            "off-for-timer": {"args": ["seconds"]},
            "on-till": {"args": ["time"]},
            "off-till": {"args": ["time"]},
            "on-till-overnight": {"args": ["time"]},
            "off-till-overnight": {"args": ["time"]},
            "intervals": {
                "args": ["intervals"],
                "text": True,
                "help": "on during the intervals, e.g. 07:00-08:00 18:00-19:30",
            },
            # fhempy extras
            "play_radio": {
                "args": ["station"],
                "text": True,
                "help": (
                    "<b>play_radio &lt;station&gt;</b><br>Plays an internet radio "
                    "station: a station name (searched on radio-browser.info, e.g. "
                    "<code>set &lt;name&gt; play_radio Radio Wien</code>), a stream "
                    "URL (optionally followed by the name to show) or a TuneIn id "
                    "like s24896."
                ),
            },
            "save_preset": {
                "args": ["number"],
                "params": {"number": {"format": _preset}},
                "options": "1,2,3,4,5,6",
                "help": "Store what is playing now as preset 1 to 6 (speaker buttons).",
            },
            "remove_preset": {
                "args": ["number"],
                "params": {"number": {"format": _preset}},
                "options": "1,2,3,4,5,6",
            },
            "notify": {
                "args": ["url", "volume"],
                "params": {"volume": {"optional": True, "format": _volume}},
                "help": (
                    "<b>notify &lt;url&gt; [volume]</b><br>Plays a short audio file (mp3), "
                    "e.g. a door bell, then what played before continues. Needs the "
                    "local cloud of fhempy on the speaker."
                ),
            },
            "local_cloud_setup": {
                "help": (
                    "Switch the speaker over to the local SoundTouch cloud of fhempy "
                    "again (happens automatically, the speaker restarts once)."
                )
            },
        }
        if self.progress.from_bosest:
            set_config["back_to_bosest"] = {
                "help": (
                    "Defines the device again for the old FHEM module BOSEST, with "
                    "the same name and attributes. The speaker gets the Bose "
                    "addresses back and restarts once."
                )
            }
        set_config.update(self._tone_config())
        if self.capabilities.get("clockDisplay"):
            set_config["clock"] = {"args": ["value"], "options": "enable,disable"}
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

    def _standby(self):
        return (self.now_playing or {}).get("source", "STANDBY") in STANDBY_SOURCES

    async def _power(self, on):
        if self._standby() == on:
            await self._client().key("POWER")

    async def set_on(self, hash, params):
        return await self._run_set(self._power(True))

    async def set_off(self, hash, params):
        return await self._run_set(self._power(False))

    async def set_power(self, hash, params):
        return await self._run_set(self._client().key("POWER"))

    async def set_toggle(self, hash, params):
        return await self._run_set(self._client().key("POWER"))

    async def set_play(self, hash, params):
        return await self._run_set(self._client().key("PLAY"))

    async def set_pause(self, hash, params):
        return await self._run_set(self._client().key("PAUSE"))

    async def set_playPause(self, hash, params):
        return await self._run_set(self._client().key("PLAY_PAUSE"))

    async def set_stop(self, hash, params):
        return await self._run_set(self._client().key("STOP"))

    async def set_nextTrack(self, hash, params):
        return await self._run_set(self._client().key("NEXT_TRACK"))

    async def set_prevTrack(self, hash, params):
        return await self._run_set(self._client().key("PREV_TRACK"))

    async def _current_volume(self):
        value = await fhem.ReadingsVal(self.hash["NAME"], "volume", "0")
        try:
            return int(float(value or 0))
        except ValueError:
            return 0

    async def set_volume(self, hash, params):
        try:
            volume = volume_value(params["volume"], await self._current_volume())
        except ValueError as exc:
            return str(exc)
        return await self._run_set(self._client().set_volume(volume))

    async def set_mute(self, hash, params):
        value = params["value"]
        if value not in ("on", "off", "toggle"):
            return "choose on, off or toggle"
        muted = await fhem.ReadingsVal(hash["NAME"], "mute", "off") in ("on", "true")
        if value == "toggle" or (value == "on") != muted:
            return await self._run_set(self._client().key("MUTE"))
        return ""

    async def _set_tone(self, bass=None, treble=None):
        old_bass, old_treble = self.tone
        await self._client().set_tone_controls(
            old_bass if bass is None else bass * TONE_STEP,
            old_treble if treble is None else treble * TONE_STEP,
        )

    async def set_treble(self, hash, params):
        if self.tone is None:
            return "This speaker has no treble setting"
        try:
            value = _limited(params["treble"], TONE_MAX)
        except ValueError as exc:
            return f"treble: {exc}"
        return await self._run_set(self._set_tone(treble=value))

    async def set_dialog(self, hash, params):
        if self.dialog is None:
            return "This speaker has no dialog mode"
        value = params["value"]
        if value not in ("on", "off", "toggle"):
            return "choose on, off or toggle"
        wanted = not self.dialog if value == "toggle" else value == "on"
        return await self._run_set(self._client().set_dialog(wanted))

    async def set_balance(self, hash, params):
        if self.balance is None:
            return "This speaker has no balance setting"
        try:
            value = _limited(params["balance"], BALANCE_MAX)
        except ValueError as exc:
            return f"balance: {exc}"
        return await self._run_set(self._client().set_balance(value))

    async def set_bass(self, hash, params):
        if self.bass_range is None and self.tone is not None:
            try:
                value = _limited(params["bass"], TONE_MAX)
            except ValueError as exc:
                return f"bass: {exc}"
            return await self._run_set(self._set_tone(bass=value))
        if self.bass_range is None:
            return "This speaker has no bass setting"
        try:
            value = int(float(params["bass"]))
        except ValueError:
            return "bass expects 1 to 10"
        low, high = self.bass_range
        return await self._run_set(self._client().set_bass(max(low, min(high, value - 10))))

    def channel_item(self, number):
        return parse_channel(getattr(self, f"_attr_channel_{number:02d}", ""))

    async def set_channel(self, hash, params):
        try:
            number = int(params["channel"])
        except ValueError:
            return "channel expects 1 to 20"
        if 1 <= number <= PRESETS:
            return await self._run_set(self._client().key(f"PRESET_{number}"))
        if not PRESETS < number <= CHANNELS:
            return "channel expects 1 to 20"
        item = self.channel_item(number)
        if item is None:
            return f"channel_{number:02d} is empty, store a channel with set saveChannel {number:02d}"
        return await self._run_set(self._client().select(item))

    def _playing_item(self):
        item = (self.now_playing or {}).get("item")
        if not item or not item.get("location") or item["source"] in STANDBY_SOURCES:
            return None
        item = dict(item)
        item["name"] = item.get("name") or self.now_playing.get("station") or "Channel"
        return item

    async def set_saveChannel(self, hash, params):
        try:
            number = int(params["channel"])
        except ValueError:
            number = 0
        if not PRESETS < number <= CHANNELS:
            return "saveChannel expects 07 to 20"
        item = self._playing_item()
        if item is None:
            return "No active channel."
        value = channel_value(item)
        await fhem.CommandAttr(hash, f"{hash['NAME']} channel_{number:02d} {value}")
        setattr(self, f"_attr_channel_{number:02d}", value)
        await self.update_saved_channels()
        return ""

    async def set_recent(self, hash, params):
        try:
            number = int(params["number"])
        except ValueError:
            return "recent expects a number"
        if not 1 <= number <= len(self.recents):
            return f"recent_{number:02d} is empty"
        return await self._run_set(self._client().select(self.recents[number - 1]))

    async def set_shuffle(self, hash, params):
        return await self._run_set(
            self._client().key("SHUFFLE_ON" if params["value"] == "on" else "SHUFFLE_OFF")
        )

    async def set_repeat(self, hash, params):
        keys = {"off": "REPEAT_OFF", "one": "REPEAT_ONE", "all": "REPEAT_ALL"}
        if params["value"] not in keys:
            return "choose all, one or off"
        if params["value"] == "one" and self.now_playing.get("source") == "SPOTIFY":
            return "repeat one is not supported by Spotify"
        return await self._run_set(self._client().key(keys[params["value"]]))

    # -- origin, saved state, reboot -----------------------------------------

    async def _set_origin(self, value):
        await fhem.readingsSingleUpdateIfChanged(self.hash, "origin", value, 1)

    async def set_origin(self, hash, params):
        origin = params["origin"]
        if origin.lower() in ("tv", "bluetooth", "aux"):
            return await self.set_source(hash, {"source": origin.lower()})
        if re.search(r"[\"'\\$@`]", origin):
            # it becomes part of the Perl code of originHandler
            return "origin must not contain quotes, backslashes, $ or @"
        await self._set_origin(origin)
        if not self._attr_originHandler:
            return "Set the attribute originHandler first"
        # after this command: the handler may use set commands of this device
        self.create_async_task(self._run_origin_handler(origin))
        return ""

    async def _run_origin_handler(self, origin):
        name = self.hash["NAME"]
        error = await fhem.sendCommandHash(
            self.hash,
            f"my $n = {fhem.perlString(name)};; "
            f"my $o = {fhem.perlString(origin)};; "
            "my $handler = AttrVal($n, 'originHandler', '');; "
            "$handler =~ s/\\$DEVICE/$n/g;; $handler =~ s/\\$ORIGIN/$o/g;; "
            "eval($handler);; return $@;;",
        )
        if error:
            self.logger.warning(f"{name}: originHandler failed: {error}")

    async def set_saveState(self, hash, params):
        try:
            self._saved_state = await self._save_state()
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def set_restoreState(self, hash, params):
        return self._restore_later(_wait(params), volume_and_off=False)

    async def set_restoreVolAndOff(self, hash, params):
        return self._restore_later(_wait(params), volume_and_off=True)

    def _restore_later(self, delay, volume_and_off):
        if self._saved_state is None:
            return NO_SAVED_STATE
        self.create_async_task(
            self._restore_saved(self._saved_state, delay, volume_and_off)
        )
        return ""

    async def _restore_saved(self, saved, delay, volume_and_off):
        await asyncio.sleep(delay)
        try:
            await self._restore_state(saved, volume_and_off)
            await self._set_origin(saved["origin"])
        except api.SoundTouchError as exc:
            self.logger.warning(
                f"{self.hash['NAME']}: restoring the state failed: {exc}"
            )

    async def set_playNotification(self, hash, params):
        return await self._run_set(self._client().play_notification())

    async def set_reboot(self, hash, params):
        try:
            async with api.Console(self._client().host) as console:
                await console.reboot()
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        self._restart_until = asyncio.get_running_loop().time() + 300
        await fhem.readingsSingleUpdate(self.hash, "state", "rebooting", 1)
        return ""

    # -- source -------------------------------------------------------------

    async def set_source(self, hash, params):
        wanted = params["source"]
        if wanted not in SOURCE_COMMANDS:
            return f"Unknown source {wanted}"
        await self._set_origin(wanted.upper())
        try:
            await self.switch_source(wanted)
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def switch_source(self, wanted):
        client = self._client()
        source = SOURCE_COMMANDS[wanted]
        connection = (self.now_playing or {}).get("connection_status", "")
        if wanted == "bt-discover":
            if connection == "DISCOVERABLE":
                return
            if "/enterBluetoothPairing" in self.supported_urls:
                await client.bluetooth_pairing()
                return
        elif (
            self.now_playing.get("source") == source
            and wanted not in PRODUCT_ACCOUNTS
            and connection != "DISCOVERABLE"
        ):
            return
        if source in ("AUX", "BLUETOOTH", "PRODUCT", "HDMI_1") and wanted != "bt-discover":
            account = PRODUCT_ACCOUNTS.get(wanted) or next(
                (s["account"] for s in self.sources if s["source"] == source), ""
            ) or (source if source == "AUX" else "")
            await client.select({"source": source, "account": account, "name": wanted})
            return
        # like the AUX button on the speaker: it steps through AUX, Bluetooth
        # (and pairing mode), the next now playing event decides on more steps
        self._switch_source = {"wanted": wanted, "steps": 4}
        await client.key("AUX_INPUT")

    async def _continue_source_switch(self, playing):
        switch = self._switch_source
        if switch is None:
            return
        wanted = switch["wanted"]
        reached = playing["source"] == SOURCE_COMMANDS[wanted] and (
            wanted != "bt-discover" or playing.get("connection_status") == "DISCOVERABLE"
        )
        if wanted == "bluetooth" and playing.get("connection_status") == "DISCOVERABLE":
            reached = False
        if reached or switch["steps"] <= 0:
            self._switch_source = None
            return
        switch["steps"] -= 1
        await self._client().key("AUX_INPUT")

    # -- radio, presets, notifications -----------------------------------------

    async def set_notify(self, hash, params):
        url = params["url"]
        if not url.startswith(HTTP_PREFIXES):
            return "notify needs a http(s) URL"
        volume = params.get("volume")
        volume = int(volume) if volume not in (None, "") else None
        self._speech_task = self.create_async_task(
            self._notify(url, volume)
        )
        return ""

    async def _notify(self, url, volume):
        try:
            await self._play_clip(url, "fhempy", volume, NOTIFY_SECONDS)
        except (api.SoundTouchError, aiohttp.ClientError) as exc:
            self.logger.warning(f"{self.hash['NAME']}: notify failed: {exc}")

    async def radio_item(self, station):
        station = station.strip()
        if cloud.TUNEIN_ID.match(station):
            return cloud.tunein_item(station)
        words = station.split()
        address = next((w for w in words if w.startswith(HTTP_PREFIXES)), None)
        if address:
            # FHEM moves an address with "=" behind the name of the station
            name = " ".join(w for w in words if w != address)[:60]
            name = name or urlsplit(address).hostname or "Radio"
            return cloud.stream_item(name, address)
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
        if not stream.startswith(HTTP_PREFIXES):
            raise api.SoundTouchError(f"no stream for {hit.get('name', station)!r}")
        return cloud.stream_item(
            (hit.get("name") or station).strip()[:60], stream, hit.get("favicon") or ""
        )

    async def _own_cloud(self):
        return await fhem.ReadingsVal(self.hash["NAME"], "cloud", "") == "fhempy"

    async def set_play_radio(self, hash, params):
        if not await self._own_cloud():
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
        item = self._playing_item()
        if item is None or item["source"] in LOCAL_SOURCES:
            return "Nothing which can be stored is playing (e.g. a radio station)."
        if not item.get("art"):
            item["art"] = self.now_playing.get("art", "")
        return await self._run_set(self._client().store_preset(params["number"], item))

    async def set_remove_preset(self, hash, params):
        return await self._run_set(self._client().remove_preset(params["number"]))

    async def set_clock(self, hash, params):
        if not self.capabilities.get("clockDisplay"):
            return "clock not supported."
        if params["value"] not in ("enable", "disable"):
            return "choose enable or disable"
        return await self._run_set(self._client().clock_display(params["value"] == "enable"))

    # -- DLNA ---------------------------------------------------------------

    def _connected_dlna(self):
        return sorted(
            {
                s["name"].replace(" ", "_")
                for s in self.sources
                if s["source"] == "STORED_MUSIC" and s["name"]
            }
        )

    async def set_addDLNAServer(self, hash, params):
        wanted = params["name"]
        try:
            client = self._client()
            self.media_servers = await client.media_servers()
            for server in self.media_servers:
                if server["name"].replace(" ", "_") == wanted:
                    await client.add_media_server(server["name"].replace(" ", "_"), server["id"])
                    return ""
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return f"DLNA server {wanted} not found"

    async def set_removeDLNAServer(self, hash, params):
        wanted = params["name"]
        for source in self.sources:
            name = source["name"].replace(" ", "_")
            if source["source"] == "STORED_MUSIC" and name == wanted:
                return await self._run_set(
                    self._client().remove_media_server(name, source["account"])
                )
        return f"DLNA server {wanted} is not connected"

    async def auto_add_dlna(self):
        """DLNA servers on the fhempy computer (or all with autoAddDLNAServers 1)
        become part of the music library, like BOSEST does it."""
        client = self._client()
        self.media_servers = await client.media_servers()
        own_ip = local_ip_for(self.host)
        connected = [s["account"] for s in self.sources if s["source"] == "STORED_MUSIC"]
        for server in self.media_servers:
            if any(account.startswith(server["id"]) for account in connected):
                continue
            if server["id"] in self._dlna_added:
                continue
            if server["ip"] != own_ip and self._attr_autoAddDLNAServers != "1":
                continue
            self._dlna_added.add(server["id"])
            name = server["name"].replace(" ", "_")
            try:
                await client.add_media_server(name, server["id"])
                self.logger.info(f"{self.hash['NAME']}: DLNA server {name} added")
            except api.SoundTouchError as exc:
                self.logger.warning(f"{self.hash['NAME']}: adding DLNA server {name} failed: {exc}")

    async def find_track(self, name):
        client = self._client()
        accounts = [
            s["account"]
            for s in self.sources
            if s["source"] == "STORED_MUSIC" and s["status"] == "READY" and s["account"]
        ]
        if self._track_account in accounts:
            accounts.remove(self._track_account)
            accounts.insert(0, self._track_account)
        for account in accounts:
            try:
                item = await client.search_track(account, name)
            except api.SoundTouchError:
                item = None
            if item is not None and item.get("location"):
                self._track_account = account
                return item
            await asyncio.sleep(0.1)  # the speaker answers errors when asked too fast
        return None

    async def set_playTrack(self, hash, params):
        try:
            item = await self.find_track(params["name"])
            if item is None:
                return f"Track {params['name']} not found on the DLNA servers of the speaker"
            await self._client().select(item)
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    # -- multiroom ------------------------------------------------------------

    def _speaker_by_id_or_name(self, key):
        key = key.strip()
        other = bose_soundtouch.speakers.get(key)
        if other is not None:
            return other
        for candidate in bose_soundtouch.speakers.values():
            if candidate.device_id and candidate.device_id == key.upper():
                return candidate
        return None

    def _zone_targets(self, names):
        targets = []
        for name in [n for n in re.split(r"[,\s]+", names or "") if n]:
            other = self._speaker_by_id_or_name(name)
            if other is None or other is self:
                raise api.SoundTouchError(f"{name} is no other SoundTouch speaker")
            if not other.device_id or not other.host or other.client is None:
                raise api.SoundTouchError(f"{name} is not connected")
            targets.append((other.device_id, other.host))
        if not targets:
            raise api.SoundTouchError("no speaker selected")
        return targets

    def _all_other_targets(self):
        return [
            (other.device_id, other.host)
            for other in bose_soundtouch.speakers.values()
            if other is not self and other.device_id and other.host and other.client
        ]

    async def create_zone(self, targets):
        await self._client().set_zone(self.device_id, targets, self.host)
        self._last_zone_change = time.monotonic()

    async def set_createZone(self, hash, params):
        try:
            await self.create_zone(self._zone_targets(params["deviceIDs"]))
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def set_addToZone(self, hash, params):
        try:
            targets = self._zone_targets(params["deviceIDs"])
            zone = await self._client().zone()
            if zone["master"] == self.device_id and zone["members"]:
                await self.client.add_zone_slave(self.device_id, targets)
            else:
                await self.create_zone(targets)
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def set_removeFromZone(self, hash, params):
        try:
            targets = self._zone_targets(params["deviceIDs"])
            await self._client().remove_zone_slave(self.device_id, targets)
        except api.SoundTouchError as exc:
            return f"SoundTouch: {exc}"
        return ""

    async def play_everywhere(self):
        targets = self._all_other_targets()
        if not targets:
            raise api.SoundTouchError("no other SoundTouch speaker is connected")
        await self.create_zone(targets)

    async def stop_play_everywhere(self):
        zone = await self._client().zone()
        master = zone["master"]
        self._last_zone_change = time.monotonic()
        if not master:
            return
        if master == self.device_id:
            others = [
                (m["device_id"], m["ip"])
                for m in zone["members"]
                if m["device_id"] != self.device_id
            ]
            if others:
                await self.client.remove_zone_slave(self.device_id, others)
            return
        # a member leaves the group of its master
        master_ip = next((m["ip"] for m in zone["members"] if m["device_id"] == master), "")
        for other in bose_soundtouch.speakers.values():
            if other.device_id == master and other.host:
                master_ip = other.host
        if not master_ip:
            raise api.SoundTouchError("master of the group not found")
        await api.SoundTouchClient(self.session, master_ip).remove_zone_slave(
            master, [(self.device_id, self.host)]
        )

    async def set_playEverywhere(self, hash, params):
        return await self._run_set(self.play_everywhere())

    async def set_stopPlayEverywhere(self, hash, params):
        return await self._run_set(self.stop_play_everywhere())

    async def check_double_tap(self, channel):
        """the same preset button twice within a second: play everywhere or
        end the group (like BOSEST)"""
        if not channel or channel == "0":
            return
        now = time.monotonic()
        last_channel, last_time = self._tap
        self._tap = (channel, now)
        if channel != last_channel or now - last_time >= DOUBLE_TAP:
            return
        self._tap = ("", 0.0)
        master = self.zone.get("master", "")
        if master == self.device_id:
            await self.stop_play_everywhere()
        elif not master and now - self._last_zone_change > 2:
            await self.play_everywhere()

    def _zone_partner(self, location):
        """another speaker which plays location and may lead a group"""
        for other in bose_soundtouch.speakers.values():
            if other is self or other.client is None or other._standby():
                continue
            if ((other.now_playing or {}).get("item") or {}).get("location") != location:
                continue
            master = other.zone.get("master", "")
            if not master or master == other.device_id:
                return other
        return None

    async def auto_zone(self, item):
        """attribute autoZone: join a speaker which plays the same"""
        if self._attr_autoZone != "on" or not item or not item.get("location"):
            return
        if self.zone.get("master") or item["location"] == self._auto_zone_location:
            return
        other = self._zone_partner(item["location"])
        if other is None:
            return
        self._auto_zone_location = item["location"]
        if other.zone.get("master"):
            await other.client.add_zone_slave(other.device_id, [(self.device_id, self.host)])
        else:
            await other.create_zone([(self.device_id, self.host)])

    # -- speak ------------------------------------------------------------------

    def speak_command(self, command, words):
        text, volume, lang = split_speak_args(words)
        if not text:
            return f"Usage: set {self.hash['NAME']} {command} \"text\" [volume|+x|-x] [language]"
        if self.client is None:
            return "Speaker is not connected"
        if self._speech_task is not None and not self._speech_task.done():
            self._speech_task.cancel()
        self._speech_task = self.create_async_task(
            self.speak(text, volume, lang, off_after=command == "speakOff")
        )
        return ""

    async def speak(self, text, volume=None, lang=None, off_after=False):
        try:
            await self._speak(text, volume, lang, off_after)
        except (api.SoundTouchError, aiohttp.ClientError, asyncio.TimeoutError) as exc:
            if self._attr_ttsSpeakOnError == "1":
                self.logger.warning(f"{self.hash['NAME']}: speak failed: {exc}")

    async def _speak(self, text, volume, lang, off_after):
        lang = await tts.default_language(lang or self._attr_ttsLanguage)
        current = await self._current_volume()
        wanted = volume if volume not in (None, "") else self._attr_ttsVolume
        try:
            volume = volume_value(wanted, current) if wanted not in (None, "") else current
        except ValueError as exc:
            raise api.SoundTouchError(str(exc)) from None
        await self.ensure_cloud()
        try:
            # the speakers play mp3 streams
            speech = await tts.synthesize(
                text,
                lang,
                hash=self.hash,
                provider=self._attr_tts_device,
                formats=(tts.MP3,),
            )
        except tts.TTSError as exc:
            raise api.SoundTouchError(str(exc)) from None
        url = self.cloud.base_url(local_ip_for(self.host)) + self.cloud.add_clip(
            speech.data
        )
        await self._play_clip(
            url, tts.shorten(text, 60), volume, speech.duration, off_after
        )

    async def _play_clip(self, url, title, volume, duration, off_after=False):
        """Plays url as stream of the local cloud and restores what played
        before. The notification API (/speaker) isn't used: the speaker checks
        its app key with a Bose server that is gone and plays nothing."""
        client = self._client()
        if not await self._own_cloud():
            raise api.SoundTouchError("this needs the local cloud of fhempy on the speaker")
        current = await self._current_volume()
        saved = await self._save_state()
        item = cloud.stream_item(title, url)
        self._speech_location = self._clip = item["location"]
        self._speech_seen = False
        self._speech_done = asyncio.Event()
        try:
            if volume is not None and volume != current:
                await client.set_volume(volume)
            await client.select(item)
            try:
                async with asyncio.timeout(duration + 15):
                    await self._speech_done.wait()
            except TimeoutError:
                pass
        finally:
            self._speech_done = None
            self._speech_location = ""
        await self._restore_state(saved, off_after)

    def _speech_progress(self, playing):
        if self._speech_done is None:
            return
        item = playing.get("item") or {}
        if item.get("location") == self._speech_location:
            if playing["play_status"] in ("PLAY_STATE", "BUFFERING_STATE"):
                self._speech_seen = True
            elif self._speech_seen:
                self._speech_done.set()
        elif self._speech_seen:
            self._speech_done.set()

    async def _skip_stale_clip(self, playing, item):
        """A speaker switched off after a speech continues with the speech when
        it's switched on again: play the station from before instead."""
        location = item.get("location", "")
        if playing["source"] in STANDBY_SOURCES:
            self._stale_clip, self._clip = self._clip or self._stale_clip, ""
            return
        if not location or location == self._clip:
            return
        if location != self._stale_clip:
            self._last_item, self._stale_clip = item, ""
            return
        self._stale_clip = ""
        last = self._last_item or next(
            (r for r in self.recents if r["location"] != location), None
        )
        if last is not None:
            await self._client().select(last)

    async def _save_state(self):
        client = self._client()
        bass = await client.bass() if self.bass_range is not None else None
        return {
            "volume": await self._current_volume(),
            "bass": bass,
            "tone": self.tone,
            "dialog": self.dialog,
            "balance": self.balance,
            "origin": await fhem.ReadingsVal(self.hash["NAME"], "origin", ""),
            "standby": self._standby(),
            "item": (self.now_playing or {}).get("item"),
            "play_status": (self.now_playing or {}).get("play_status", ""),
        }

    async def _restore_sound(self, client, saved):
        if None not in (saved["tone"], self.tone) and saved["tone"] != self.tone:
            await client.set_tone_controls(*saved["tone"])
        if None not in (saved["dialog"], self.dialog) and saved["dialog"] != self.dialog:
            await client.set_dialog(saved["dialog"])
        if (
            None not in (saved["balance"], self.balance)
            and saved["balance"] != self.balance
        ):
            await client.set_balance(saved["balance"])

    async def _restore_state(self, saved, off_after):
        client = self._client()
        await client.set_volume(saved["volume"])
        if saved["bass"] is not None:
            await client.set_bass(saved["bass"])
        await self._restore_sound(client, saved)
        if off_after or saved["standby"]:
            await self._power(False)
            return
        item = saved["item"]
        if item and item.get("source"):
            await client.select(item)
            if saved["play_status"] in ("STOP_STATE", "PAUSE_STATE"):
                await asyncio.sleep(0.8)
                await client.key("STOP" if saved["play_status"] == "STOP_STATE" else "PAUSE")

    def speak_channel(self, channel, name):
        """attribute speakChannel: say the name of the selected channel"""
        spec = self._attr_speakChannel
        if not spec or not channel:
            if channel:
                self._spoken_channel = ""
            return
        if int(channel) not in channel_numbers(spec):
            self._spoken_channel = ""
            return
        if not name or name == self._spoken_channel:
            return
        self._spoken_channel = name
        if self._speech_task is None or self._speech_task.done():
            self._speech_task = self.create_async_task(self.speak(name))

    # -- timers (like FHEM's SetExtensions) ----------------------------------------

    def _cancel_timer(self):
        if self._timer_task is not None and not self._timer_task.done():
            self._timer_task.cancel()
        self._timer_task = None

    async def _after(self, delay, on):
        await asyncio.sleep(delay)
        try:
            await self._power(on)
        except api.SoundTouchError as exc:
            self.logger.warning(f"{self.hash['NAME']}: timer failed: {exc}")

    async def _intervals(self, spans):
        for start, end in spans:
            now = datetime.now()
            begin = seconds_until(start, now=now)
            finish = seconds_until(end, now=now)
            if finish is None:
                continue
            if begin is not None:
                await asyncio.sleep(begin)
            await self._power(True)
            await asyncio.sleep(max(0.0, seconds_until(end) or 0.0))
            await self._power(False)

    async def timer_command(self, command, words):
        self._cancel_timer()
        if not words:
            return f"Usage: set {self.hash['NAME']} {command} <value>"
        on = command.startswith("on")
        try:
            if command == "intervals":
                spans = []
                for span in " ".join(words).split():
                    start, _, end = span.partition("-")
                    parse_time_of_day(start)
                    parse_time_of_day(end)
                    spans.append((start, end))
                self._timer_task = self.create_async_task(self._intervals(spans))
                return ""
            if command.endswith("for-timer"):
                delay = float(words[0])
                if delay <= 0:
                    return f"{command} expects seconds > 0"
            else:
                delay = seconds_until(words[0], overnight=command.endswith("overnight"))
                if delay is None:
                    return (
                        f"{command}: {words[0]} has already passed today, "
                        f"use {command}-overnight"
                    )
        except ValueError as exc:
            return f"{command}: {exc}"
        error = await self._run_set(self._power(on))
        if error:
            return error
        self._timer_task = self.create_async_task(self._after(delay, not on))
        return ""

    def set_local_cloud_setup(self, hash, params):
        self._setup_attempted = False
        if self.client is None:
            # not reachable: try it again right away, the rest follows
            self.progress.set("connect")
            self._restart_until = 0.0
            self._errors.retry_now()
            return ""
        self.start_cloud_setup(force=True)
        return ""

    def set_back_to_bosest(self, hash, params):
        if self._going_back:
            return ""
        self._going_back = True
        # not a task of the device: it goes on after the Undefine
        utils.create_background_task(self._back_to_bosest())
        return ""

    async def _back_to_bosest(self):
        name = self.hash["NAME"]
        self.progress.set("back")
        if self._setup_task is not None:
            self._setup_task.cancel()
        try:
            error = await self._define_bosest(name)
        except Exception as exc:
            self.logger.exception(f"{name}: back to BOSEST failed")
            error = str(exc) or exc.__class__.__name__
        if error:
            self._going_back = False
            self.progress.fail("back", str(error))

    async def _define_bosest(self, name):
        loaded = await fhem.sendCommandHash(self.hash, "LoadModule('BOSEST')")
        if loaded != "BOSEST":
            return "98_BOSEST.pm can't be loaded"
        try:
            if self.cloud_kind(await self._client().info()) == "fhempy":
                await self._switch_urls(api.BOSE_URLS, "switched back to Bose")
        except api.SoundTouchError as exc:
            # the device goes back anyway, the speaker may be broken
            self.logger.warning(f"{name}: the speaker keeps the cloud of fhempy: {exc}")
        error = await progress.restore_main(self.hash)
        if error:
            return error
        return await fhem.sendCommandHash(
            self.hash, progress.back_cmd(name, self.device_id)
        )

    async def update_origin(self):
        """was it a BOSEST device, and which speakers still are"""
        answer = await fhem.sendCommandHash(
            self.hash, progress.origin_cmd(self.device_id)
        )
        try:
            origin = json.loads(answer)
            left = list(origin["left"])
            bosest = origin["bosest"] == "yes"
        except (TypeError, ValueError, KeyError):
            return
        changed = bosest != self.progress.from_bosest
        self.progress.left = left
        self.progress.from_bosest = bosest
        if changed:
            await self.update_set_config()

    # -- connection ---------------------------------------------------------

    async def resolve_host(self):
        if self.host and not self.device_id:
            return self.host
        cached = self.host or await fhem.ReadingsVal(self.hash["NAME"], "IP", "")
        if cached and cached != "unknown":
            try:
                info = await api.SoundTouchClient(self.session, cached).info()
                if info["device_id"].upper() == self.device_id:
                    return cached
            except api.SoundTouchError:
                pass
        now = asyncio.get_running_loop().time()
        restarting = now < self._restart_until
        recently = self._last_search is not None and now - self._last_search < SEARCH_EVERY
        if cached and cached != "unknown" and (restarting or recently):
            # restarting after the switch over or searched a moment ago
            raise api.SoundTouchError(f"{cached} not reachable")
        self._last_search = now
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
            except (aiohttp.ClientError, OSError) as exc:
                self._errors.failed(f"SoundTouch {self.target}: {exc!r}", traceback=False)
            except Exception:
                self._errors.failed(f"SoundTouch {self.target} failed")
            self.client = None
            await fhem.readingsSingleUpdateIfChanged(self.hash, "presence", "offline", 1)
            if self.progress.phase == "connect" and self.device_id:
                await self.update_origin()
            delay = self._errors.next_delay(maximum=120)
            if asyncio.get_running_loop().time() < self._restart_until:
                delay = 5  # the speaker restarts after the switch, back soon
            await self._errors.wait(delay, maximum=delay)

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
        # like BOSEST: soundbars have bass and treble instead of bass
        self.tone = None if self.bass_range is not None else await client.tone_controls()
        self.dialog = await client.dialog()
        self.balance = await client.balance()
        self.supported_urls = await client.supported_urls()
        self.capabilities = await client.capabilities()
        await self.ensure_cloud()
        await self.update_info(info)
        await self.refresh_all()
        await fhem.readingsSingleUpdateIfChanged(self.hash, "presence", "online", 1)
        self._errors.success()
        await self.update_origin()
        self.start_cloud_setup()
        try:
            await self.auto_add_dlna()
        except api.SoundTouchError as exc:
            self.logger.debug(f"DLNA servers not available: {exc}")
        await self.update_set_config()
        async for event in client.events():
            try:
                await self.handle_event(event)
            except api.SoundTouchError as exc:
                self.logger.debug(f"{self.hash['NAME']}: event not handled: {exc}")
        raise api.SoundTouchError("websocket closed")

    async def refresh_all(self):
        client = self._client()
        self.sources = await client.sources()
        await self.update_sources()
        self.zone = await client.zone()
        await self.update_volume(await client.volume())
        await self.update_presets(await client.presets())
        await self.update_recents(await client.recents())
        await self.update_now_playing(await client.now_playing())
        await self.update_zone(self.zone)
        if self.bass_range is not None:
            await self.update_bass(await client.bass())
        await self.update_sound()
        await self.update_saved_channels()
        await self.update_clock()

    async def handle_event(self, root):
        if root.tag != "updates":
            return
        handlers = {
            "nowPlayingUpdated": self._on_now_playing,
            "volumeUpdated": self._on_volume,
            "nowSelectionUpdated": self._on_now_selection,
            "presetsUpdated": self._on_presets,
            "recentsUpdated": self._on_recents,
            "zoneUpdated": self._on_zone,
            "bassUpdated": self._on_bass,
            "audioproducttonecontrols": self._on_tone,
            "audiodspcontrols": self._on_dialog,
            "balanceUpdated": self._on_balance,
            "sourcesUpdated": self._on_sources,
            "infoUpdated": self._on_info,
            "nameUpdated": self._on_info,
            "clockTimeUpdated": self._on_clock_time,
            "clockDisplayUpdated": self._on_clock_display,
        }
        for update in root:
            handler = handlers.get(update.tag)
            if handler is not None:
                await handler(update)

    async def _on_now_playing(self, update):
        playing = update.find("nowPlaying")
        if playing is not None:
            await self.update_now_playing(api.parse_now_playing(playing))

    async def _on_volume(self, update):
        volume = update.find("volume")
        if volume is not None:
            await self.update_volume(api.parse_volume(volume))

    async def _on_now_selection(self, update):
        preset = update.find("preset")
        if preset is not None:
            await self.check_double_tap(preset.attrib.get("id", ""))

    async def _on_presets(self, update):
        presets = update.find("presets")
        if presets is None:
            await self.update_presets(await self._client().presets())
        else:
            await self.update_presets(api.parse_presets(presets))

    async def _on_recents(self, update):
        recents = update.find("recents")
        if recents is None:
            await self.update_recents(await self._client().recents())
        else:
            await self.update_recents(api.parse_recents(recents))

    async def _on_zone(self, update):
        self.zone = await self._client().zone()
        await self.update_zone(self.zone)

    async def _on_bass(self, update):
        if self.bass_range is not None:
            await self.update_bass(await self._client().bass())

    async def _on_tone(self, update):
        if self.tone is not None:
            self.tone = await self._client().tone_controls() or self.tone
            await self.update_sound()

    async def _on_dialog(self, update):
        if self.dialog is not None:
            self.dialog = bool(await self._client().dialog())
            await self.update_sound()

    async def _on_balance(self, update):
        if self.balance is not None:
            self.balance = await self._client().balance() or 0
            await self.update_sound()

    async def _on_sources(self, update):
        self.sources = await self._client().sources()
        await self.update_sources()
        await self.update_set_config()

    async def _on_info(self, update):
        self.info = await self._client().info()
        await self.update_info(self.info)

    async def _on_clock_time(self, update):
        clock = update.find(".//clockTime")
        if clock is None or clock.attrib.get("brightness") is None:
            return
        value = "off" if clock.attrib["brightness"] == "0" else "on"
        await fhem.readingsSingleUpdateIfChanged(self.hash, "clockDisplay", value, 1)

    async def _on_clock_display(self, update):
        await self.update_clock()

    # -- readings (names and values like BOSEST) -------------------------------

    async def update_info(self, info):
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "deviceName", info["name"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "model", info["type"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "deviceID", self.device_id)
            await fhem.readingsBulkUpdateIfChanged(self.hash, "softwareVersion", info["firmware"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "IP", self.host)
            await fhem.readingsBulkUpdateIfChanged(
                self.hash,
                "supportClockDisplay",
                "true" if self.capabilities.get("clockDisplay") else "false",
            )
            await fhem.readingsBulkUpdateIfChanged(self.hash, "account", info["account"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "cloud", self.cloud_kind(info))
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_clock(self):
        if not self.capabilities.get("clockDisplay"):
            return
        try:
            root = await self._client().get("/clockDisplay")
        except api.SoundTouchError:
            return
        config = root.find(".//clockConfig") if root is not None else None
        if config is not None and config.attrib.get("userEnable"):
            value = "on" if config.attrib["userEnable"] == "true" else "off"
            await fhem.readingsSingleUpdateIfChanged(self.hash, "clockDisplay", value, 1)

    async def _mute_word(self, muted):
        """BOSEST reports on/off since version 3.0 (2026), before it was
        true/false. A device keeps the words it already has, its rules use
        them (the reading is taken over from BOSEST)."""
        if self._mute_words is None:
            old = await fhem.ReadingsVal(self.hash["NAME"], "mute", "")
            self._mute_words = (
                ("true", "false") if old in ("true", "false") else ("on", "off")
            )
        return self._mute_words[0 if muted else 1]

    async def update_volume(self, volume):
        mute = await self._mute_word(volume["mute"])
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "volume", volume["volume"])
            await fhem.readingsBulkUpdateIfChanged(self.hash, "mute", mute)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_bass(self, bass):
        await fhem.readingsSingleUpdateIfChanged(self.hash, "bass", bass + 10, 1)

    async def update_sound(self):
        """bass, treble, dialog and balance of soundbars and stereo pairs"""
        values = {}
        if self.tone is not None:
            values["bass"], values["treble"] = (round(v / TONE_STEP) for v in self.tone)
        if self.dialog is not None:
            values["dialog"] = "on" if self.dialog else "off"
        if self.balance is not None:
            values["balance"] = self.balance
        if values:
            await self._update_readings(values)

    async def _update_readings(self, values):
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for reading, value in values.items():
                await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_saved_channels(self, hash=None):
        """readings channel_07 to channel_20: names of the stored channels"""
        values = {}
        for number in range(PRESETS + 1, CHANNELS + 1):
            item = self.channel_item(number)
            reading = f"channel_{number:02d}"
            if item is not None:
                self._saved_channels.add(reading)
                values[reading] = item["name"]
            elif reading in self._saved_channels:
                values[reading] = "-"
        if values:
            await self._update_readings(values)

    async def update_presets(self, presets):
        self.presets = presets
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for number in range(1, PRESETS + 1):
                item = presets.get(str(number))
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, f"channel_{number:02d}", item["name"] if item else "-"
                )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_recents(self, recents):
        self.recents = recents[:RECENTS]
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for number in range(1, RECENTS + 1):
                item = self.recents[number - 1] if number <= len(self.recents) else None
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, f"recent_{number:02d}", item["name"] if item else "-"
                )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_sources(self):
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "connectedDLNAServers", ",".join(self._connected_dlna()), 1
        )

    def current_channel(self, item):
        """number of the preset or channel_NN attribute which plays"""
        if not item or not item.get("location"):
            return ""
        key = (item.get("source"), item.get("location"))
        for number, preset in self.presets.items():
            if (preset.get("source"), preset.get("location")) == key:
                return str(number)
        for number in range(PRESETS + 1, CHANNELS + 1):
            channel = self.channel_item(number)
            if channel and (channel["source"], channel["location"]) == key:
                return str(number)
        return ""

    async def update_now_playing(self, playing):
        self.now_playing = playing
        if playing["source"] in STANDBY_SOURCES:
            state = "online"
        else:
            state = PLAY_STATES.get(playing["play_status"], "playing")
        item = playing.get("item") or {}
        channel = self.current_channel(item)
        info = play_info(state, playing)
        values = {
            "stationName": playing["station"],
            "track": playing["track"],
            "source": playing["source"],
            "album": playing["album"],
            "artist": playing["artist"],
            "playStatus": playing["play_status"],
            "stationLocation": playing["station_location"],
            "trackID": playing["track_id"],
            "artistID": playing["artist_id"],
            "rating": playing["rating"],
            "description": playing["description"],
            "shuffle": playing["shuffle"],
            "repeat": playing["repeat"],
            "time": playing["time"],
            "timeTotal": playing["time_total"],
            "art": playing["art"],
            "artStatus": playing["art_status"],
            "contentItemItemName": item.get("name", ""),
            "contentItemLocation": item.get("location", ""),
            "contentItemSourceAccount": item.get("account", ""),
            "contentItemSource": item.get("source", ""),
            "contentItemIsPresetable": item.get("presetable", ""),
            "contentItemType": item.get("type", ""),
            "connectionStatusInfo": playing["connection_status"],
            "channel": channel,
            "state": state,
            "playinfo1": info,
            "playinfo2": play_info_short(info),
        }
        await self._update_readings(values)
        self._speech_progress(playing)
        await self._skip_stale_clip(playing, item)
        if self._switch_source is not None:
            await self._continue_source_switch(playing)
        elif self._speech_done is None:
            self.speak_channel(channel, item.get("name", ""))
        if item:
            await self.auto_zone(item)

    async def update_zone(self, zone):
        master = zone["master"]
        members = [m["device_id"] for m in zone["members"] if m["device_id"] != master]
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "zoneMaster", master)
            for number, device_id in enumerate(members, start=1):
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, f"zoneMember_{number}", device_id
                )
            for number in range(len(members) + 1, self._zone_member_count + 1):
                await fhem.readingsBulkUpdateIfChanged(self.hash, f"zoneMember_{number}", "")
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
        self._zone_member_count = len(members)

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
            self.progress.fail("port", str(self._attr_cloud_port))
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
        if self._going_back:
            return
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
            self.progress.started = False
            self.progress.set("off")
            return

        if marge == urls["margeServerUrl"] and not force:
            await self._setup_done(client, info)
            return
        if self.cloud_kind(info) == "other":
            # e.g. AfterTouch: only on request, both would fight
            found = await other_cloud.identify(self.session, marge, self.host)
            if other_cloud.blocks(found) and not await self._take_over(
                found, force, urls["margeServerUrl"]
            ):
                return
        await self._set_other_cloud(None)
        if self._setup_attempted and not force:
            # switched once in this run and it didn't stick: no restart loop
            await self._setup_state(
                "failed: the speaker did not keep the new addresses, "
                "try set local_cloud_setup"
            )
            self.progress.fail("not_kept")
            return

        self._setup_attempted = True
        self.progress.start()
        self._presets_before = set()
        try:
            await self._setup_state("saving presets")
            account = info["account"]
            if not api.ACCOUNT_ID.match(account or ""):
                account = await self._pair_account(client)
                info = await client.info()
            await self._remember(client, info, account)
            await self._setup_state("switching over")
            await self._switch_urls(urls, "speaker restarts")
            self.progress.set("restart")
        except api.SoundTouchError as exc:
            self.logger.warning(f"Switching {self.hash['NAME']} to the local cloud failed: {exc}")
            await self._setup_state(f"failed: {exc}")
            self.progress.fail("error", str(exc))

    async def _setup_done(self, client, info):
        await self._set_other_cloud(None)
        if self.progress.phase in ("restart", "check"):
            self.progress.set("check")
            await self._setup_state("checking presets")
            await self._check_presets(client)
        await self._remember(client, info)
        note = self._cloud_note
        await self._setup_state(f"done, but: {note}" if note else "done")
        await self.update_origin()
        if self.progress.phase != "done":
            self.progress.set("done")
        self.progress.note = note or ""

    async def _check_presets(self, client):
        """The speaker reads its presets from fhempy after the restart, that
        takes a few seconds"""
        missing = self._presets_before
        for attempt in range(PRESET_CHECKS):
            if attempt:
                await asyncio.sleep(PRESET_WAIT)
            missing = self._presets_before - set(await client.presets())
            if not missing:
                break
        self.progress.presets = {
            "saved": len(self._presets_before),
            "missing": len(missing),
        }

    async def _take_over(self, found, force, own_url):
        """True if the speaker may be switched over from the other cloud"""
        if force:
            self.progress.start()
            await self._setup_state(f"undoing the changes of {other_cloud.summary(found)}")
            self._cloud_note = await other_cloud.undo(
                self.session, found, self.device_id, self.host, own_url
            )
            if self._cloud_note:
                self.logger.warning(f"{self.hash['NAME']}: {self._cloud_note}")
            return True
        await self._set_other_cloud(found)
        if self._setup_attempted:
            # switched over, but after the restart it uses the other cloud again
            await self._setup_state(
                f"failed: the speaker uses {other_cloud.summary(found)} again, "
                "probably its file OverrideSdkPrivateCfg.xml on the speaker: plug in "
                "the USB stick with remote_services, restart the speaker, then "
                "set local_cloud_setup (fhempy removes the file)"
            )
            self.progress.fail("other_cloud", other_cloud.summary(found))
            return False
        await self._setup_state(
            f"waiting: {other_cloud.summary(found)} is still active, "
            "take over on the device page or with set local_cloud_setup"
        )
        self.progress.set("waiting", detail=other_cloud.summary(found))
        return False

    async def _set_other_cloud(self, found):
        if found:
            language = await fhem.AttrVal("global", "language", "EN")
            self.german = str(language).upper() == "DE"
        self.other_cloud = found
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "other_cloud", other_cloud.summary(found) if found else "none", 1
        )

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        page = await super().FW_detailFn(hash, args, argsh)
        box = self.setup_html(hash["NAME"])
        if self.other_cloud:
            box += other_cloud.detail_html(self.other_cloud, hash["NAME"], self.german)
        return box + (page or "")

    def setup_html(self, name):
        """steps of the switch over, empty as long as there is nothing to tell"""
        values = html.escape(json.dumps([name, self.progress.status()]), quote=True)
        return (
            f"<div id='fhempyBoseSetup' data-setup='{values}'></div><script>"
            "jQuery.getScript(FW_root+'/fhempy/bose_soundtouch.js',function(){"
            "fhempyBoseSetup.page('#fhempyBoseSetup')})</script>"
        )

    async def _remember(self, client, info, account=None):
        account = account or info["account"]
        if not api.ACCOUNT_ID.match(account or ""):
            return
        presets = await client.presets()
        self._presets_before = self._presets_before or set(presets)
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
