"""Infrared codes: raw timings, Pronto hex and the common protocols NEC,
Samsung and Sony. Pure functions, no FHEM access.

Timings are like ESPHome's raw format: microseconds, positive = carrier on
(mark), negative = carrier off (space), e.g. [9000, -4500, 560, -560, ...].
"""

import re

DEFAULT_CARRIER = 38000
SONY_CARRIER = 40000
TOLERANCE = 0.3
MAX_TIMINGS = 1024
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,39}$")
PROTOCOLS = ("nec", "samsung", "sony", "pronto", "raw")

NEC_HEADER = (9000, -4500)
SAMSUNG_HEADER = (4500, -4500)
NEC_BIT_MARK = 560
NEC_ZERO_SPACE = 560
NEC_ONE_SPACE = 1690
SONY_HEADER = (2400, -600)
SONY_ONE = 1200
SONY_ZERO = 600
SONY_SPACE = 600
SONY_FRAME = 45000


class CodeError(ValueError):
    """an infrared code can't be read"""


def _int(text):
    text = str(text).strip().lower()
    try:
        return int(text, 16) if text.startswith("0x") else int(text)
    except ValueError as exc:
        raise CodeError(f"not a number: {text}") from exc


def parse_raw(text):
    """'9000,-4500,560 ...' or a list -> timings"""
    if isinstance(text, (list, tuple)):
        parts = list(text)
    else:
        parts = [p for p in re.split(r"[\s,;]+", str(text).strip().strip("[]")) if p]
    timings = []
    for part in parts:
        value = _int(part)
        if value == 0 or abs(value) > 1_000_000:
            raise CodeError(f"invalid timing {value}")
        timings.append(value)
    if len(timings) < 2:
        raise CodeError("at least two timings are needed")
    if len(timings) > MAX_TIMINGS:
        raise CodeError(f"more than {MAX_TIMINGS} timings")
    return normalize(timings)


def normalize(timings):
    """marks and spaces alternate, starting with a mark: neighbours of the same
    sign are joined, a leading space is dropped"""
    result = []
    for value in timings:
        value = int(value)
        if value == 0:
            continue
        if result and (result[-1] > 0) == (value > 0):
            result[-1] += value
        else:
            result.append(value)
    while result and result[0] < 0:
        result.pop(0)
    return result


def _bits(value, count):
    """LSB first"""
    return [(value >> i) & 1 for i in range(count)]


def _pulse_distance(header, bits):
    timings = list(header)
    for bit in bits:
        timings += [NEC_BIT_MARK, -(NEC_ONE_SPACE if bit else NEC_ZERO_SPACE)]
    return timings + [NEC_BIT_MARK]


def nec_encode(address, command):
    """NEC: 8 bit address (16 bit = extended NEC) and 8 bit command"""
    if not 0 <= command <= 0xFF or not 0 <= address <= 0xFFFF:
        raise CodeError("NEC: address 0-65535, command 0-255")
    if address > 0xFF:
        address_bits = _bits(address, 16)
    else:
        address_bits = _bits(address, 8) + _bits(address ^ 0xFF, 8)
    return _pulse_distance(
        NEC_HEADER, address_bits + _bits(command, 8) + _bits(command ^ 0xFF, 8)
    )


def samsung_encode(address, command):
    """Samsung TVs (Samsung32): 8 bit address twice, command and its inverse"""
    if not 0 <= command <= 0xFF or not 0 <= address <= 0xFF:
        raise CodeError("Samsung: address and command 0-255")
    return _pulse_distance(
        SAMSUNG_HEADER,
        _bits(address, 8)
        + _bits(address, 8)
        + _bits(command, 8)
        + _bits(command ^ 0xFF, 8),
    )


SONY_ADDRESS_BITS = {12: 5, 15: 8, 20: 13}


def sony_encode(address, command, bits=12):
    """Sony SIRC with 12, 15 or 20 bits: 7 bit command, 5/8/13 bit address.
    One frame of 45 ms, Sony devices want it 3 times (repeat)."""
    if bits not in SONY_ADDRESS_BITS:
        raise CodeError("Sony: 12, 15 or 20 bits")
    address_bits = SONY_ADDRESS_BITS[bits]
    if not 0 <= command <= 0x7F or not 0 <= address < (1 << address_bits):
        raise CodeError(f"Sony {bits}: command 0-127, address < {1 << address_bits}")
    timings = list(SONY_HEADER)
    for bit in _bits(command, 7) + _bits(address, address_bits):
        timings += [SONY_ONE if bit else SONY_ZERO, -SONY_SPACE]
    # the frame is 45 ms long, the gap is the last space
    timings[-1] = -(SONY_FRAME - sum(abs(t) for t in timings[:-1]))
    return timings


def pronto_decode(text):
    """Pronto hex (learned, 0000 ...) -> (carrier, timings)"""
    try:
        words = [int(w, 16) for w in str(text).split()]
    except ValueError as exc:
        raise CodeError("Pronto: hex words separated by spaces") from exc
    if len(words) < 6 or words[0] != 0 or words[1] == 0:
        raise CodeError("Pronto: only learned codes (starting with 0000)")
    pairs = words[2] + words[3]
    if len(words) < 4 + 2 * pairs or pairs == 0:
        raise CodeError("Pronto: too few words")
    carrier = round(1_000_000 / (words[1] * 0.241246))
    period = 1_000_000 / carrier
    timings = []
    for i, word in enumerate(words[4 : 4 + 2 * pairs]):
        value = max(1, round(word * period))
        timings.append(value if i % 2 == 0 else -value)
    return carrier, normalize(timings)


def _near(value, target):
    return abs(abs(value) - target) <= target * TOLERANCE


def _decode_pulse_distance(timings, header):
    if len(timings) < 67 or not (
        _near(timings[0], header[0])
        and timings[1] < 0
        and _near(timings[1], -header[1])
    ):
        return None
    value = 0
    for i in range(32):
        mark, space = timings[2 + 2 * i], timings[3 + 2 * i]
        if not _near(mark, NEC_BIT_MARK) or space > 0:
            return None
        if _near(space, NEC_ONE_SPACE):
            value |= 1 << i
        elif not _near(space, NEC_ZERO_SPACE):
            return None
    return value


def _decode_sony(timings):
    if len(timings) < 24 or not (
        _near(timings[0], SONY_HEADER[0]) and _near(timings[1], -SONY_HEADER[1])
    ):
        return None
    bits = []
    for i in range(2, len(timings), 2):
        mark = timings[i]
        if mark < 0:
            return None
        if _near(mark, SONY_ONE):
            bits.append(1)
        elif _near(mark, SONY_ZERO):
            bits.append(0)
        else:
            return None
        if i + 1 < len(timings) and timings[i + 1] < -3 * SONY_SPACE:
            break
    if len(bits) not in SONY_ADDRESS_BITS:
        return None
    command = sum(b << i for i, b in enumerate(bits[:7]))
    address = sum(b << i for i, b in enumerate(bits[7:]))
    return {
        "protocol": "sony",
        "address": address,
        "command": command,
        "bits": len(bits),
    }


def decode(timings):
    """{'protocol', 'address', 'command'[, 'bits']} or None if unknown"""
    timings = normalize(timings)
    value = _decode_pulse_distance(timings, NEC_HEADER)
    if value is not None:
        address = value & 0xFF
        inverse = (value >> 8) & 0xFF
        command = (value >> 16) & 0xFF
        if (value >> 24) & 0xFF != command ^ 0xFF:
            return None
        if inverse != address ^ 0xFF:
            address = value & 0xFFFF
        return {"protocol": "nec", "address": address, "command": command}
    value = _decode_pulse_distance(timings, SAMSUNG_HEADER)
    if value is not None:
        command = (value >> 16) & 0xFF
        if (value >> 24) & 0xFF != command ^ 0xFF:
            return None
        return {"protocol": "samsung", "address": value & 0xFF, "command": command}
    return _decode_sony(timings)


def text_of(code):
    """readable form of a code, e.g. 'nec 0x04 0x08' or 'raw 67'"""
    decoded = code.get("decoded")
    if decoded:
        text = (
            f"{decoded['protocol']} 0x{decoded['address']:02X} "
            f"0x{decoded['command']:02X}"
        )
        if decoded.get("bits") and decoded["bits"] != 12:
            text += f" {decoded['bits']}"
        return text
    return f"{code.get('kind', 'ir')} raw {len(code.get('timings', []))}"


def make_code(protocol, args, kind="ir", frequency=None):
    """code from a protocol and its arguments, e.g. ('nec', ['0x04', '0x08'])"""
    protocol = str(protocol).lower()
    carrier = DEFAULT_CARRIER
    if protocol == "nec":
        if len(args) != 2:
            raise CodeError("nec <address> <command>")
        timings = nec_encode(_int(args[0]), _int(args[1]))
    elif protocol == "samsung":
        if len(args) != 2:
            raise CodeError("samsung <address> <command>")
        timings = samsung_encode(_int(args[0]), _int(args[1]))
    elif protocol == "sony":
        if len(args) not in (2, 3):
            raise CodeError("sony <address> <command> [12|15|20]")
        bits = _int(args[2]) if len(args) == 3 else 12
        timings = sony_encode(_int(args[0]), _int(args[1]), bits)
        carrier = SONY_CARRIER
    elif protocol == "pronto":
        carrier, timings = pronto_decode(" ".join(args))
    elif protocol == "raw":
        timings = parse_raw(" ".join(args))
    else:
        raise CodeError(
            f"unknown protocol {protocol}, possible: {', '.join(PROTOCOLS)}"
        )
    code = {"kind": kind, "timings": timings, "carrier": carrier}
    if kind == "rf":
        code["carrier"] = frequency or 433_920_000
    decoded = decode(timings)
    if decoded:
        code["decoded"] = decoded
    if protocol == "sony":
        code["repeat"] = 3
    return code


def same(code, timings):
    """does a received signal match a stored code"""
    decoded = decode(timings)
    if code.get("decoded") and decoded:
        return all(
            code["decoded"].get(k) == decoded.get(k)
            for k in ("protocol", "address", "command")
        )
    stored = normalize(code.get("timings", []))
    timings = normalize(timings)
    # the receiver often misses or merges the last pulse
    length = min(len(stored), len(timings))
    if length < 8 or abs(len(stored) - len(timings)) > 2:
        return False
    return all(
        _near(timings[i], abs(stored[i])) and (timings[i] > 0) == (stored[i] > 0)
        for i in range(length - 1)
    )
