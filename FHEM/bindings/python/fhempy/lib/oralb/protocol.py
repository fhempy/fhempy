"""Oral-B Bluetooth protocol: advertisements, GATT values and settings.

The brush sends its live values (state, mode, brushing time, pressure, pacer
sector) in the advertisement (manufacturer id 0x00DC, Procter & Gamble), no
connection is needed for them. Battery, the last brushing session and the
settings need a short GATT connection.

Formats as documented by the open source projects oralb-ble (Bluetooth-Devices),
ha-oralb-ble and oralb-ha (hardware validated captures of iO brushes). All
functions here are pure, without Bluetooth, so they can be tested.
"""

from datetime import datetime, timedelta, timezone

MANUFACTURER_ID = 0x00DC

# 128 bit base UUID, the tail spells "PGMS" and "Oral-B"
_BASE = "a0f0{}-5047-4d53-8208-4f72616c2d42"


def uuid(short):
    return _BASE.format(short.lower())


MODEL_ID = uuid("ff02")
DEVICE_STATE = uuid("ff04")
BATTERY = uuid("ff05")
MODE = uuid("ff07")
BRUSHING_TIME = uuid("ff08")
SECTOR = uuid("ff09")
SMILEY = uuid("ff0a")
PRESSURE = uuid("ff0b")
ACCESS_CONTROL = uuid("ff10")
CONTROL = uuid("ff21")
CLOCK = uuid("ff22")
TIMEZONE = uuid("ff23")
AVAILABLE_MODES = uuid("ff25")
PACER = uuid("ff26")
RING_COLOR = uuid("ff2b")
SESSION = uuid("ff29")
REFILL = uuid("ff2d")

# the app unlocks the protected characteristics of newer firmware with "MGS"
ACCESS_KEY = b"MGS"

# selector bytes the app writes to CONTROL before a setting, only used if a
# plain write of the setting doesn't stick (older firmware)
SELECTOR = {
    CLOCK: 0x26,
    AVAILABLE_MODES: 0x29,
    PACER: 0x2A,
    RING_COLOR: 0x2F,
}

# the brush clock counts seconds since 2000-01-01
CLOCK_EPOCH = datetime(2000, 1, 1, tzinfo=timezone.utc)

STATES = {
    0: "unknown",
    1: "initializing",
    2: "idle",
    3: "running",
    4: "charging",
    5: "setup",
    6: "flight_menu",
    7: "charging_forbidden",
    8: "selection_menu",
    9: "off",
    10: "post_brushing",
    113: "final_test",
    114: "pcb_test",
    115: "sleeping",
    116: "transport",
}
RUNNING = 3

# iO brushes (protocol 6 and newer)
MODES_IO = {
    0: "daily_clean",
    1: "sensitive",
    2: "gum_care",
    3: "whiten",
    4: "intense",
    5: "super_sensitive",
    6: "tongue_clean",
    7: "off",
    8: "settings",
    9: "off",
    11: "smart_adapt",
    12: "gentle_white",
}
# modes which can be put into the mode button list
BRUSHING_MODES_IO = {
    key: value for key, value in MODES_IO.items() if value not in ("off", "settings")
}
# Genius, Smart, Pro, Triumph series
MODES_LEGACY = {
    0: "off",
    1: "daily_clean",
    2: "sensitive",
    3: "massage",
    4: "whitening",
    5: "deep_clean",
    6: "tongue_clean",
    7: "turbo",
}
IO_PROTOCOL = 6

MODELS = {
    0: "Triumph D36",
    1: "Triumph D36",
    2: "Triumph D36",
    3: "Triumph D36",
    32: "Genius D701",
    33: "Genius D701",
    34: "Genius D701",
    39: "Smart/Pro D700",
    40: "Smart/Pro D700",
    41: "Smart/Pro D700",
    43: "iO Series 6",
    48: "iO",
    49: "iO",
    50: "iO",
    52: "iO Series 4",
    53: "iO Series 5",
    54: "iO",
    64: "Smart D21",
    65: "Smart D21",
    66: "Smart D21",
    67: "Smart D21",
    68: "Smart D21",
    69: "Smart D21",
    70: "Smart D21",
    80: "Pro D601",
    81: "Pro D601",
    82: "Pro D601",
    83: "Pro D601",
    84: "Pro D601",
    85: "Pro D601",
    86: "Pro D601",
    87: "Pro D601",
    112: "Genius X D706",
    113: "Genius X D706",
    114: "Genius X D706",
    117: "Genius X D706",
    118: "Genius X D706",
    119: "Genius X D706",
}

SMILEYS = {0: "off", 1: "standard"}
SECTOR_LAST = 7

# SmartRing colours as LED drive levels (not screen RGB), the same on all
# measured iO handles. The 4th byte of RING_COLOR is kept as read.
RING_COLORS = {
    "white": bytes.fromhex("44CF63"),
    "yellow": bytes.fromhex("80FF00"),
    "orange": bytes.fromhex("FC7000"),
    "blue": bytes.fromhex("0F5BCC"),
    "turquoise": bytes.fromhex("00FF3D"),
    "pink": bytes.fromhex("B2091A"),
}

REFILL_STATES = {0: "on", 1: "reset", 2: "snooze", 0xFE: "interval", 0xFF: "off"}
REFILL_ON = 0
REFILL_RESET = 1
REFILL_OFF = 0xFF

PRESSURE_STATES = {0: "low", 1: "normal", 2: "high"}


def model_name(model):
    return MODELS.get(model, f"Oral-B ({model})")


def modes_for(protocol):
    return MODES_IO if (protocol or 0) >= IO_PROTOCOL else MODES_LEGACY


def mode_name(protocol, value):
    return modes_for(protocol).get(value, f"mode_{value}")


def mode_value(name):
    for value, mode in BRUSHING_MODES_IO.items():
        if mode == name:
            return value
    raise ValueError(f"unknown mode {name}")


def state_name(value):
    return STATES.get(value, f"state_{value}")


def smiley_name(value):
    return SMILEYS.get(value, f"special_{value}")


def parse_advertisement(data):
    """Manufacturer data of 0x00DC (company id already removed), None if it
    isn't an Oral-B brush."""
    data = bytes(data)
    if len(data) < 9 or not 1 <= data[0] <= 15:
        return None
    protocol, model, firmware, state, status = data[0:5]
    progress = data[8]
    result = {
        "protocol": protocol,
        "model": model,
        "firmware": firmware,
        "state": state_name(state),
        "state_raw": state,
        "brushing_time": data[5] * 60 + data[6],
        "mode": mode_name(protocol, data[7]),
        "smiley": smiley_name((progress & 0x38) >> 3),
    }
    if state == RUNNING:
        result["pressure"] = "high" if status & 0x80 else "normal"
        sector = progress & 0x07
        result["sector"] = "last" if sector == SECTOR_LAST else sector
    else:
        result["pressure"] = "none"
        result["sector"] = "none"
    if len(data) > 10 and data[10] & 0x07:
        result["sectors"] = data[10] & 0x07
    return result


def parse_model(data):
    """MODEL_ID: model, protocol, firmware."""
    if len(data) < 3:
        return {}
    return {"model": data[0], "protocol": data[1], "firmware": data[2]}


def parse_battery(data, protocol):
    """BATTERY: percent, from protocol 6 also the brushing time left (s),
    from protocol 8 voltage (mV), current (mA) and temperature (°C)."""
    data = bytes(data)
    if not data or data[0] > 100:
        return {}
    result = {"battery": data[0]}
    if (protocol or 0) < IO_PROTOCOL:
        return result
    if len(data) >= 3:
        left = int.from_bytes(data[1:3], "little")
        if left != 0xFFFF and not (left == 0 and protocol == IO_PROTOCOL):
            result["battery_runtime"] = round(left / 60)
    if len(data) >= 5:
        millivolt = int.from_bytes(data[3:5], "little")
        if 0 < millivolt < 10000:
            result["battery_voltage"] = round(millivolt / 1000, 2)
    if len(data) >= 8:
        temperature = int.from_bytes(data[7:8], "little", signed=True)
        if -40 <= temperature <= 125:
            result["battery_temperature"] = temperature
    return result


def parse_modes(data):
    """AVAILABLE_MODES: mode ids in the order of the mode button, 0xFF fills."""
    modes = []
    for value in bytes(data):
        if value != 0xFF and value not in modes:
            modes.append(value)
    return modes


def build_modes(modes, current):
    """AVAILABLE_MODES with the length of the value read from the brush. Its
    entries which aren't brushing modes (off, settings) stay at the end."""
    values = list(modes)
    values += [mode for mode in parse_modes(current) if mode not in BRUSHING_MODES_IO]
    if current and len(values) > len(current):
        raise ValueError(f"too many modes, the brush has {len(current)} places")
    return bytes(values) + b"\xff" * (len(current) - len(values))


def parse_pacer(data):
    """PACER: seconds per sector, 0 and 0xFF are unused slots."""
    return [value for value in bytes(data) if 0 < value < 0xFF]


def build_pacer(sector_times, current):
    """PACER with the length of the value read, unused slots filled like the
    brush did."""
    current = bytes(current)
    if current and len(sector_times) > len(current):
        raise ValueError(f"the brush has only {len(current)} sectors")
    used = len(parse_pacer(current))
    fill = current[used] if used < len(current) else 0
    if fill not in (0, 0xFF):
        fill = 0
    length = max(len(current), len(sector_times))
    return bytes(sector_times) + bytes([fill]) * (length - len(sector_times))


def split_brushing_time(seconds, sectors):
    """Brushing time evenly over the sectors, the rest in the last ones."""
    if sectors < 1:
        raise ValueError("at least 1 sector")
    base, rest = divmod(seconds, sectors)
    times = [base] * sectors
    for index in range(rest):
        times[-1 - index] += 1
    if not all(0 < value < 0xFF for value in times):
        raise ValueError("1 to 254 seconds per sector")
    return times


def parse_ring_color(data):
    data = bytes(data)
    if len(data) < 3:
        return None
    for name, levels in RING_COLORS.items():
        if data[:3] == levels:
            return name
    return "#" + data[:3].hex().upper()


def build_ring_color(color, current):
    """color: name of RING_COLORS or #RRGGBB drive levels."""
    if color in RING_COLORS:
        levels = RING_COLORS[color]
    else:
        text = color.lstrip("#")
        if len(text) != 6:
            raise ValueError("expected a colour name or #RRGGBB")
        levels = bytes.fromhex(text)
    current = bytes(current)
    return levels + (current[3:] if len(current) > 3 else b"\x00")


def parse_refill(data):
    """REFILL: reminder state, days and brushing time (s) left of the head."""
    data = bytes(data)
    if len(data) < 5:
        return {}
    result = {
        "brush_head_reminder": REFILL_STATES.get(data[0], f"state_{data[0]}"),
    }
    days = int.from_bytes(data[1:3], "little")
    if days != 0xFFFF:
        result["brush_head_days_left"] = days
    seconds = int.from_bytes(data[3:5], "little")
    if seconds != 0xFFFF:
        result["brush_head_minutes_left"] = round(seconds / 60)
    return result


def build_refill(state, current):
    current = bytearray(current)
    if len(current) < 5:
        raise ValueError("brush head reminder not supported")
    current[0] = state
    return bytes(current)


def from_clock(seconds):
    return CLOCK_EPOCH + timedelta(seconds=seconds)


def parse_clock(data):
    if len(data) < 4:
        return None
    return from_clock(int.from_bytes(bytes(data[:4]), "little"))


def build_clock(now):
    """now: aware datetime, the brush counts UTC, the time zone is extra."""
    seconds = int((now - CLOCK_EPOCH).total_seconds())
    return seconds.to_bytes(4, "little")


def build_timezone(offset):
    """TIMEZONE: offset from UTC in 15 minute steps (signed byte)."""
    quarters = round(offset.total_seconds() / 900)
    return (quarters & 0xFF).to_bytes(1, "little")


def parse_session(data, protocol):
    """SESSION: the last brushing session, layout of protocol 7 to 9."""
    data = bytes(data)
    if not 7 <= (protocol or 0) <= 9 or len(data) < 20:
        return None
    if all(value == 0xFF for value in data) or all(value == 0x44 for value in data):
        return None
    if not any(data[0:4]) and not any(data[8:10]):
        # no session stored: neither a start nor a duration
        return None
    identity = int.from_bytes(data[4:6], "little")
    configuration = int.from_bytes(data[6:8], "little")
    session = {
        "start": from_clock(int.from_bytes(data[0:4], "little")),
        "id": identity & 0x1FFF,
        "target": configuration & 0x1FFF,
        "sectors": configuration >> 13,
        "duration": int.from_bytes(data[8:10], "little"),
        "high_pressure": round(int.from_bytes(data[10:12], "little") / 10),
        "low_pressure": round(int.from_bytes(data[12:14], "little") / 10),
        "high_pressure_events": data[16],
        "mode": mode_name(protocol, data[19]),
    }
    if len(data) > 20 and data[20] <= 100:
        session["battery"] = data[20]
    return session
