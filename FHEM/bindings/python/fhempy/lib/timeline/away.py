"""Summary for coming home: what was unusual while nobody was at home, e.g.
"14 days away: Terrace door open 1×, otherwise quiet".

Pure functions, no FHEM access."""

import datetime

from . import story

LANGUAGES = ("DE", "EN")
# different things named, the rest is only counted
MAX_ITEMS = 5

VALUES_DE = {
    "open": "offen",
    "opened": "geöffnet",
    "tilted": "gekippt",
    "motion": "Bewegung",
    "detected": "erkannt",
    "occupied": "Bewegung",
    "true": "ausgelöst",
    "on": "an",
    "unlocked": "entriegelt",
    "alarm": "Alarm",
    "smoke": "Rauch",
    "leak": "Wasser",
    "wet": "nass",
    "ring": "geklingelt",
    "ringing": "geklingelt",
}


def alerts(entries):
    """the unusual entries, devices switched together one by one"""
    single = [c for entry in entries for c in entry.get("children") or [entry]]
    return [entry for entry in single if entry["alert"]]


def item_text(entry, lang):
    if lang != "DE":
        return entry["text"]
    value = VALUES_DE.get(entry["value"].lower())
    reading = entry["reading"]
    if value is None:
        return entry["text"]
    if reading in story.NAMELESS_READINGS or reading.lower() == entry["value"].lower():
        return f"{entry['label']} {value}"
    return f"{entry['label']}: {story.reading_label(reading)} {value}"


def when(ts, lang):
    pattern = "%d.%m. %H:%M" if lang == "DE" else "%b %d, %H:%M"
    return datetime.datetime.fromtimestamp(ts).strftime(pattern)


def grouped(entries):
    """(device, reading, value) -> [first entry, how often], the most
    important (alarms, then doors, then motion) and first ones first"""
    groups = {}
    for entry in entries:
        key = (entry["device"], entry["reading"], entry["value"].lower())
        group = groups.setdefault(key, [entry, 0])
        group[1] += entry["count"]

    def order(group):
        entry = group[0]
        always = any(
            word in entry["reading"].lower() for word in story.ALWAYS_ALERT_READINGS
        )
        return (not always, entry["category"] != "security", entry["ts"])

    return sorted(groups.values(), key=order)


def duration(seconds, lang):
    hours = round(seconds / 3600)
    if hours < 48:
        unit = ("Stunde", "Stunden") if lang == "DE" else ("hour", "hours")
        return f"{hours} {unit[hours != 1]}"
    return f"{round(seconds / 86400)} {'Tage' if lang == 'DE' else 'days'}"


def summary(entries, start, end, lang):
    """(title, text) of an absence, entries: story entries of it with label"""
    german = lang == "DE"
    title = f"{duration(end - start, lang)} {'weg' if german else 'away'}: "
    found = grouped(alerts(entries))
    if not found:
        return (
            title + ("alles ruhig" if german else "everything quiet"),
            (
                "Keine Tür ging auf, keine Bewegung, kein Alarm."
                if german
                else "No door was opened, no motion, no alarm."
            ),
        )
    items = [
        f"{item_text(entry, lang)}, "
        + (when(entry["ts"], lang) if count == 1 else f"{count}×")
        for entry, count in found
    ]
    rest = len(items) - MAX_ITEMS
    text = " · ".join(items[:MAX_ITEMS])
    if rest > 0:
        text += f" · {rest} {'weitere' if german else 'more'}"
    text += ". " + ("Sonst ruhig." if german else "Otherwise quiet.")
    entry, count = found[0]
    title += f"{item_text(entry, lang)} {count}×"
    if len(found) > 1:
        title += f" {'und mehr' if german else 'and more'}"
    return title, text
