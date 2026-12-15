"""Pausing a rule for a while: it is switched off and comes back on by itself.

A plain `disable` is easily forgotten (guests, holidays, the cleaner is
there). set automations pause <rule> 2h switches the rule off and on again
after two hours, the paused rules are listed on the page, as readings and in
the notification center. Pure functions, the timer lives in doif_editor.py.
"""

import datetime
import re

# a pause never lasts longer than this, a typo like 300d would otherwise
# switch a rule off for good
MAX_SECONDS = 30 * 86400
UNITS = {"m": 60, "min": 60, "h": 3600, "d": 86400}
DURATION_RE = re.compile(r"^(\d+(?:[.,]\d+)?)\s*(m|min|h|d)?$")
CLOCK_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
# offered by the page
CHOICES = ("1h", "2h", "4h", "8h", "1d")


def until(spec, now):
    """end of a pause as timestamp: "30m", "2h", "1d", "90" (minutes) or a
    clock time "18:00" (today, or tomorrow when it has passed already).
    Raises ValueError for anything else."""
    text = str(spec or "").strip().lower()
    clock = CLOCK_RE.match(text)
    if clock:
        hour, minute = int(clock.group(1)), int(clock.group(2))
        if hour > 23 or minute > 59:
            raise ValueError(f"invalid time {spec}")
        start = datetime.datetime.fromtimestamp(now)
        end = start.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if end <= start:
            end += datetime.timedelta(days=1)
        return end.timestamp()
    match = DURATION_RE.match(text)
    if not match:
        raise ValueError(
            f"invalid duration {spec}, e.g. 30m, 2h, 1d or a time like 18:00"
        )
    seconds = float(match.group(1).replace(",", ".")) * UNITS[match.group(2) or "m"]
    if seconds <= 0:
        raise ValueError("the duration must be longer than 0")
    if seconds > MAX_SECONDS:
        raise ValueError("a pause can last at most 30 days")
    return now + seconds


def end_text(ts, now, lang):
    """18:00 today, Mo 18:00 within a week, 24.12. 18:00 later"""
    end = datetime.datetime.fromtimestamp(ts)
    start = datetime.datetime.fromtimestamp(now)
    clock = end.strftime("%H:%M")
    if end.date() == start.date():
        return clock
    if end.date() == start.date() + datetime.timedelta(days=1):
        return ("morgen " if lang == "DE" else "tomorrow ") + clock
    if (end.date() - start.date()).days < 7:
        days = (
            ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
            if lang == "DE"
            else ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
        )
        return f"{days[end.weekday()]} {clock}"
    return end.strftime("%d.%m. ") + clock


def summary(paused, now, lang, aliases=None):
    """Licht Flur until 18:00, Rollo until tomorrow 06:00 (sorted by end)"""
    aliases = aliases or {}
    word = "bis" if lang == "DE" else "until"
    return ", ".join(
        f"{aliases.get(name) or name} {word} {end_text(ts, now, lang)}"
        for name, ts in sorted(paused.items(), key=lambda item: item[1])
    )


def notification(paused, now, aliases=None):
    """title and message of the notification by language"""
    count = len(paused)
    title = {
        "DE": "1 Regel pausiert" if count == 1 else f"{count} Regeln pausiert",
        "EN": "1 rule paused" if count == 1 else f"{count} rules paused",
    }
    message = {}
    for lang in ("DE", "EN"):
        word = "bis" if lang == "DE" else "until"
        message[lang] = "\n".join(
            f"- {aliases.get(name) if aliases and aliases.get(name) else name} "
            f"{word} {end_text(ts, now, lang)}"
            for name, ts in sorted(paused.items(), key=lambda item: item[1])
        )
    return title, message
