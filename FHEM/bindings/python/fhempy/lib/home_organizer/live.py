"""What helps to recognise a device on the page: its current values (two
sensors are called temperature, the one with 8 °C is outside) and a way to
let it show itself (identify). Pure functions, home_organizer.py asks FHEM."""

import json

from .. import fhem
from ..dashboard import model as dashboard_model
from ..matter_bridge import devices as kinds

# devices per FHEM command, FHEM answers others in between
CHUNK_SIZE = 60
VALUE_LENGTH = 60
TEXT_LENGTH = 24
# parts of the state of a tile the page shows
KEYS = (
    "temperature",
    "current",
    "target",
    "humidity",
    "co2",
    "on",
    "level",
    "power",
    "closed",
    "tilted",
    "occupied",
    "position",
    "alarm",
    "locked",
    "percent",
    "playing",
    "title",
    "unreachable",
)
NO_TEXT = {"", "???", "initialized", "defined", "active", "opened", "connected"}

# how a device shows itself: it has a command for it, a lamp blinks, a switch
# is only switched when the user agreed (something is plugged in)
COMMAND, BLINK, ASK = "command", "blink", "ask"


def perl(names):
    """Perl code: {device: {reading: value}} right now"""
    wanted = ",".join(fhem.perlString(r) for r in dashboard_model.READINGS)
    devices = ",".join(fhem.perlString(n) for n in names)
    return (
        "my %w = map { $_ => 1 } (" + wanted + "); my %r;"
        " foreach my $d (" + devices + ") { next if (!$defs{$d});"
        " my $h = $defs{$d}{READINGS} // {};"
        " $r{$d} = { map { $_ => substr($h->{$_}{VAL} // '', 0,"
        f" {VALUE_LENGTH}) }} grep {{ $w{{$_}} }} keys %$h }} }}"
        " to_json(\\%r)"
    )


async def read(hash, names):
    """{device: {reading: value}}, without the devices FHEM didn't answer"""
    result = {}
    for start in range(0, len(names), CHUNK_SIZE):
        cmd = perl(names[start : start + CHUNK_SIZE])
        try:
            part = json.loads(await fhem.sendCommandHash(hash, cmd))
        except (TypeError, ValueError):
            continue
        if isinstance(part, dict):
            result.update(part)
    return result


def values(info):
    """the values of a device the page shows, text: its state in the words of
    the device if nothing else is known"""
    kind = dashboard_model.kind_of(info)
    state = dashboard_model.tile_state(kind, info) if kind else {}
    result = {k: state[k] for k in KEYS if state.get(k) is not None}
    if isinstance(result.get("title"), str):
        result["title"] = result["title"][:40]
    if not result.get("unreachable"):
        result.pop("unreachable", None)
    if not result:
        text = str(info["readings"].get("state") or "").strip()
        if text.lower() not in NO_TEXT and len(text) <= TEXT_LENGTH:
            result["text"] = text
    return result


def _own_command(info):
    """the command of the device itself: matter identify, zigbee2mqtt effect"""
    for entry in str(info.get("sets") or "").split():
        name, _, options = entry.partition(":")
        if name == "identify":
            return "identify"
        if name == "effect":
            for option in ("blink", "identify", "breathe"):
                if option in options.split(","):
                    return f"effect {option}"
    return ""


def identify_mode(info):
    """how the device can show itself, "": not at all. Never doors, gates and
    locks, and no dummies: there is no device, only the rules which use it."""
    if info.get("TYPE") == "dummy":
        return ""
    kind = dashboard_model.kind_of(info)
    if kind is None or kind == "lock":
        return ""
    if _own_command(info):
        return COMMAND
    text = f"{info.get('NAME')} {info.get('alias') or ''}".lower()
    if any(word in text for word in dashboard_model.DOOR_WORDS):
        return ""
    if not {"on", "off"} <= kinds.set_names(info.get("sets")):
        return ""
    if kind in dashboard_model.LIGHTS:
        return BLINK
    return ASK if kind in ("switch", "outlet") else ""


def identify_commands(info):
    """[(set command, seconds to wait after it)], the last one brings the
    device back into its state. [] if the state isn't known"""
    mode = identify_mode(info)
    if mode == COMMAND:
        return [(_own_command(info), 0)]
    if not mode:
        return []
    is_on = kinds.state("switch", info).get("on")
    if is_on is None:
        # something plugged in must not stay off
        return []
    there, back = ("off", "on") if is_on else ("on", "off")
    if mode == BLINK:
        return [(there, 1.2), (back, 1.2), (there, 1.2), (back, 0)]
    return [(there, 2), (back, 0)]
