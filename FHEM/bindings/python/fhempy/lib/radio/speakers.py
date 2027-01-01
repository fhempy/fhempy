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


def _problem(readings, bose):
    if gone(readings):
        return "offline"
    if bose and readings.get("cloud", "fhempy") != "fhempy":
        return "setup"
    return ""


def _speaker(name, info, own):
    """the device as Speaker, None if it can't play a stream"""
    attrs = info.get("attrs") or {}
    if str(attrs.get("disable") or "") == "1":
        return None
    sets = kinds.set_names(info.get("sets"))
    play = own.get(name) or _play_command(info, sets)
    if not play:
        return None
    bose = info.get("FHEMPYTYPE") == "bose_soundtouch"
    readings = dict(info.get("readings") or {})
    room = directory.clean(str(attrs.get("room") or "").split(",")[0])
    return Speaker(
        name=name,
        label=directory.clean(attrs.get("alias") or name),
        room="" if room in ("fhempy", "hidden") else room,
        play=play,
        stop=_first(STOP_BOSE if bose else STOP, sets),
        volume=_first(VOLUME, sets),
        tells_address=info.get("FHEMPYTYPE") == "googlecast",
        readings=readings,
        problem=_problem(readings, bose),
    )


def find(infos, own=None):
    """{name: Speaker} of all devices of the catalog which can play a stream"""
    found = [_speaker(name, info, own or {}) for name, info in infos.items()]
    usable = [s for s in found if s is not None]
    usable.sort(key=lambda s: (s.label.casefold(), s.name))
    return {s.name: s for s in usable}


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
