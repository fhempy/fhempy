"""Which FHEM devices can play a stream, and with which set command.

Recognized by their module and set commands, never by their name. Any other
device can be added with the attribute own_speakers.
"""

import re
from dataclasses import dataclass, field

from ..matter_bridge import devices as kinds
from . import directory

# command to play, {url} and {name} are filled in
FHEMPY_PLAY = {
    "googlecast": "play {url}",
    "dlna_dmr": "play {url}",
    "bose_soundtouch": "play_radio {url} {name}",
}
TYPE_PLAY = {
    "SONOSPLAYER": "PlayURI {sonos}",
    "MPD": "playfile {url}",
    "DLNARenderer": "stream {url}",
}
# integrations of Home Assistant
HA_SET = "play_media"
STOP = ("stop", "Stop", "off", "pause", "Pause")
# paused radio on a Bose speaker leaves it switched on
STOP_BOSE = ("off", "stop")
VOLUME = ("volume", "Volume")
STATE_READINGS = ("playStatus", "transportState", "mediaPlayerState", "state")
GONE = ("offline", "disconnected", "absent", "unavailable", "unreachable")
SILENT = ("pause", "stop", "idle", "off", "online", "standby", "no_media", "inactive")


@dataclass
class Speaker:
    name: str
    label: str
    room: str
    play: str
    stop: str = ""
    volume: str = ""
    # googlecast tells the address it plays
    tells_address: bool = False
    readings: dict = field(default_factory=dict)
    # why it can't play: offline, setup
    problem: str = ""


def parse_own(text):
    """'Kitchen:play $URL, Bath:stream $URL' -> {name: command}"""
    result = {}
    for part in str(text or "").split(","):
        name, sep, command = part.strip().partition(":")
        if sep and name.strip() and command.strip():
            command = command.strip().replace("{", "").replace("}", "")
            if "$URL" not in command:
                command += " $URL"
            command = command.replace("$URL", "{url}").replace("$NAME", "{name}")
            result[name.strip()] = command
    return result


def _play_command(info, sets):
    module = info.get("FHEMPYTYPE") or ""
    command = FHEMPY_PLAY.get(module) or TYPE_PLAY.get(info.get("TYPE") or "")
    if command and command.split(" ")[0] in sets:
        return command
    if HA_SET in sets:
        return HA_SET + " {url}"
    return ""


def _first(names, sets):
    return next((name for name in names if name in sets), "")


def find(infos, own=None):
    """{name: Speaker} of all devices of the catalog which can play a stream"""
    own = own or {}
    found = {}
    for name, info in infos.items():
        attrs = info.get("attrs") or {}
        if str(attrs.get("disable") or "") == "1":
            continue
        sets = kinds.set_names(info.get("sets"))
        play = own.get(name) or _play_command(info, sets)
        if not play:
            continue
        bose = info.get("FHEMPYTYPE") == "bose_soundtouch"
        readings = dict(info.get("readings") or {})
        speaker = Speaker(
            name=name,
            label=directory.clean(attrs.get("alias") or name),
            room=directory.clean(str(attrs.get("room") or "").split(",")[0]),
            play=play,
            stop=_first(STOP_BOSE if bose else STOP, sets),
            volume=_first(VOLUME, sets),
            tells_address=info.get("FHEMPYTYPE") == "googlecast",
            readings=readings,
        )
        if speaker.room in ("fhempy", "hidden"):
            speaker.room = ""
        if gone(readings):
            speaker.problem = "offline"
        elif bose and readings.get("cloud", "fhempy") != "fhempy":
            speaker.problem = "setup"
        found[name] = speaker
    return dict(sorted(found.items(), key=lambda e: (e[1].label.casefold(), e[0])))


def gone(readings):
    words = (readings.get("state"), readings.get("presence"))
    return any(str(w or "").strip().lower() in GONE for w in words)


def playing(readings):
    """True/False, None if the speaker doesn't tell"""
    if gone(readings):
        return False
    for reading in STATE_READINGS:
        word = str(readings.get(reading) or "").strip().lower()
        if word.startswith(("play", "buffer", "transition")):
            return True
        if word.startswith(SILENT):
            return False
    return None


def volume(readings):
    for reading in VOLUME:
        try:
            return max(0, min(100, round(float(readings.get(reading)))))
        except (TypeError, ValueError):
            continue
    return None


def play_args(speaker, station):
    """arguments of set <speaker> to play the station"""
    url = station["url"]
    return speaker.play.format(
        url=url,
        # "a=b" would be a named argument of the set command
        name=" ".join(re.sub(r"[^\w .&+-]", " ", station["name"]).split()),
        # makes Sonos handle it as a radio station instead of a song
        sonos="x-rincon-mp3radio" + url[url.index(":") :],
    ).strip()
