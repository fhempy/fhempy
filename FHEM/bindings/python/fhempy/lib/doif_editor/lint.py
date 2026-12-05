"""Checks of the code editor while typing: brackets, devices, readings and
set commands of a DOIF definition, notify command or Perl code. Pure
functions, every problem has line and column (1-based) for the editor.

The real check (DOIF parses the definition, Perl compiles the code) is done
by FHEM with a temporary device, see doif_editor.get_check.
"""

import re

PAIRS = {"(": ")", "[": "]", "{": "}"}
CLOSERS = {v: k for k, v in PAIRS.items()}

# [device], [?device:reading], [$SELF:reading], [device:"regex"] ...
REF_RE = re.compile(
    r"\[(\??)(\$SELF|[A-Za-z0-9._]+)(?::(\"[^\"]*\"|&?[A-Za-z0-9._\-]+))?"
    r"(?::[a-z0-9,.]+)?\]"
)
TIME_RE = re.compile(r"^\d{1,2}(:\d{2}){0,2}$")
SET_RE = re.compile(r"(?<![\w$])set\s+([A-Za-z0-9._]+)\s+([A-Za-z0-9._\-]+)")
# readings FHEM has for every device
ALWAYS_READINGS = {"state", "STATE", "&STATE", "&TYPE", "&NAME", "&DEF", "&ROOM"}
# set commands FHEM knows for every device (setExtensions and the like)
COMMON_SETS = {
    "on-for-timer",
    "off-for-timer",
    "on-till",
    "off-till",
    "on-till-overnight",
    "off-till-overnight",
    "blink",
    "intervals",
    "toggle",
}

TEXTS = {
    "DE": {
        "unclosed": "„{c}“ wird nicht geschlossen",
        "unopened": "„{c}“ schließt nichts",
        "mismatch": "„{c}“ passt nicht zu „{o}“ in Zeile {l}",
        "quote": "Anführungszeichen wird nicht geschlossen",
        "device": "Gerät „{d}“ gibt es nicht",
        "reading": "„{d}“ hat kein Reading „{r}“",
        "set": "„{d}“ kennt den Befehl „{s}“ nicht",
    },
    "EN": {
        "unclosed": "“{c}” is not closed",
        "unopened": "“{c}” closes nothing",
        "mismatch": "“{c}” doesn't match “{o}” in line {l}",
        "quote": "quote is not closed",
        "device": "device “{d}” doesn't exist",
        "reading": "“{d}” has no reading “{r}”",
        "set": "“{d}” doesn't know the command “{s}”",
    },
}


def position(text, offset):
    """(line, column) of an offset, both from 1"""
    before = text[:offset]
    line = before.count("\n") + 1
    return line, offset - (before.rfind("\n") + 1) + 1


def problem(text, offset, length, level, key, lang, **values):
    line, col = position(text, offset)
    message = TEXTS.get(lang, TEXTS["EN"])[key].format(**values)
    return {
        "line": line,
        "col": col,
        "len": max(1, length),
        "level": level,
        "msg": message,
    }


def _skip_comment(text, i, mode):
    """end of a comment starting at i, i when there is none"""
    if mode == "doif" and text.startswith("##", i):
        end = text.find("\n", i)
        return len(text) if end < 0 else end
    if mode == "perl" and text[i] == "#" and (i == 0 or text[i - 1] in " \t\n;{"):
        end = text.find("\n", i)
        return len(text) if end < 0 else end
    return i


def brackets(text, mode="doif", lang="EN"):
    """unbalanced (), [], {} and open quotes, strings and comments are
    skipped"""
    problems = []
    stack = []
    i = 0
    while i < len(text):
        char = text[i]
        end = _skip_comment(text, i, mode)
        if end != i:
            i = end
            continue
        if char in "\"'" and not (char == "'" and mode == "doif"):
            close = _string_end(text, i)
            if close < 0:
                problems.append(problem(text, i, 1, "error", "quote", lang))
                break
            i = close + 1
            continue
        if char in PAIRS:
            stack.append((char, i))
        elif char in CLOSERS:
            if not stack:
                problems.append(problem(text, i, 1, "error", "unopened", lang, c=char))
            elif stack[-1][0] != CLOSERS[char]:
                opener, at = stack.pop()
                problems.append(
                    problem(
                        text,
                        i,
                        1,
                        "error",
                        "mismatch",
                        lang,
                        c=char,
                        o=opener,
                        l=position(text, at)[0],
                    )
                )
            else:
                stack.pop()
        i += 1
    for opener, at in stack:
        problems.append(problem(text, at, 1, "error", "unclosed", lang, c=opener))
    return problems


def _string_end(text, start):
    quote = text[start]
    i = start + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == quote:
            return i
        i += 1
    return -1


def references(text, devices, lang="EN", self_name=""):
    """[device:reading] and set device command which FHEM doesn't know
    (warnings: the device may be defined later). devices: {name: {readings:
    names, sets: names}}"""
    problems = []
    for match in REF_RE.finditer(text):
        device, reading = match.group(2), match.group(3)
        if TIME_RE.match(device) or device.startswith("$"):
            continue
        if device not in devices:
            problems.append(
                problem(
                    text,
                    match.start(2),
                    len(device),
                    "warning",
                    "device",
                    lang,
                    d=device,
                )
            )
            continue
        known = devices[device].get("readings")
        if (
            reading
            and not reading.startswith('"')
            and known
            and reading not in known
            and reading not in ALWAYS_READINGS
            and device != self_name
        ):
            problems.append(
                problem(
                    text,
                    match.start(3),
                    len(reading),
                    "warning",
                    "reading",
                    lang,
                    d=device,
                    r=reading,
                )
            )
    for match in SET_RE.finditer(text):
        device, command = match.group(1), match.group(2)
        if device.startswith("$") or device == self_name:
            continue
        if device not in devices:
            if not any(c in device for c in "*=,:"):
                problems.append(
                    problem(
                        text,
                        match.start(1),
                        len(device),
                        "warning",
                        "device",
                        lang,
                        d=device,
                    )
                )
            continue
        sets = devices[device].get("sets")
        if sets and command not in sets and command not in COMMON_SETS:
            problems.append(
                problem(
                    text,
                    match.start(2),
                    len(command),
                    "warning",
                    "set",
                    lang,
                    d=device,
                    s=command,
                )
            )
    return problems


def check(text, devices, mode="doif", lang="EN", self_name=""):
    """all problems of a text, errors first, then by position"""
    problems = brackets(text, mode, lang)
    if mode in ("doif", "fhem", "perl"):
        problems += references(text, devices, lang, self_name)
    return sorted(problems, key=lambda p: (p["level"] != "error", p["line"], p["col"]))


def fhem_error_line(text, message):
    """line of the definition an error of FHEM is about: the longest piece of
    the message which is also in the text"""
    best = (0, 1)
    for number, line in enumerate(text.split("\n")[:300], start=1):
        stripped = line.strip()[:120]
        if len(stripped) < 4:
            continue
        for size in range(len(stripped), 3, -1):
            if size <= best[0]:
                break
            found = any(
                stripped[i : i + size] in message
                for i in range(0, len(stripped) - size + 1)
            )
            if found:
                best = (size, number)
                break
    return best[1]
