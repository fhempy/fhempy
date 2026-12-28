"""Search in the whole story: "terrace door open" finds every time the door
was open, as far back as the story is kept.

Words are looked for in the name, alias and room of the device and in the name
of the reading, words like open/offen, on/an or motion/Bewegung in the value.
Pure functions, no FHEM access."""

from . import story

# what people type -> values of the readings
VALUE_WORDS = {
    word: frozenset(values)
    for words, values in (
        (("open", "opened", "offen", "geöffnet", "auf"), ("open", "opened", "tilted")),
        (("tilted", "gekippt"), ("tilted",)),
        (("closed", "geschlossen", "zu"), ("closed", "close")),
        (("on", "an", "ein"), ("on", "true")),
        (("off", "aus"), ("off", "false")),
        (("motion", "bewegung"), ("motion", "detected", "occupied")),
        (("locked", "verriegelt", "abgeschlossen"), ("locked",)),
        (("unlocked", "entriegelt", "aufgeschlossen"), ("unlocked",)),
        (("alarm",), ("alarm", "smoke", "leak", "wet")),
        (("home", "daheim", "zuhause"), ("home", "present")),
        (("away", "weg", "abwesend"), ("absent", "gone")),
    )
    for word in words
}
# events read per reading: enough for the newest entries, more if most of them
# may not have the value looked for
ROWS_PER_ENTRY = 4
VALUE_ROWS = 5000


def words_of(text):
    return str(text or "").casefold().split()


def series_text(infos, device, reading):
    info = infos.get(device, {})
    return " ".join(
        (
            device,
            info.get("alias") or "",
            info.get("room") or "",
            reading,
            story.reading_label(reading),
        )
    ).casefold()


def find_series(words, series, infos):
    """series: (device, reading) pairs -> pair -> words its value has to match.
    Words which aren't in the name of any device are looked for in the values"""
    result = {}
    for device, reading in series:
        text = series_text(infos, device, reading)
        names = set(text.replace(",", " ").split())
        rest = [
            word
            for word in words
            # "an" is part of many names, there it has to be a whole word
            if (word not in names if word in VALUE_WORDS else word not in text)
        ]
        if len(rest) < len(words):
            result[(device, reading)] = rest
    if result:
        return result
    return dict.fromkeys(series, words)


def entry_matches(entry, words):
    """True if the value of the entry, also the one which ended it, matches"""
    values = {str(entry.get(key) or "").casefold() for key in ("value", "end_value")}
    text = entry["text"].casefold()
    return all(
        values & VALUE_WORDS[word] if word in VALUE_WORDS else word in text
        for word in words
    )


def rows_needed(words, limit):
    return VALUE_ROWS if words else limit * ROWS_PER_ENTRY


def ungrouped(entries):
    """the entries of devices switched together one by one"""
    return [child for entry in entries for child in entry.get("children") or [entry]]


def find_entries(found, rows, limit, story_args):
    """found: (device, reading) -> words, rows: (device, reading) -> its newest
    story rows, sorted by ts, and whether there are older ones
    -> (newest entries sorted by ts, True if there are more)"""
    infos, absences, now = story_args
    every, complete_since = [], 0
    for series_rows, more in rows.values():
        every += series_rows
        if more and series_rows:
            # older entries of the other readings would hide that some of this
            # one are missing
            complete_since = max(complete_since, series_rows[0][0])
    entries = [
        entry
        for entry in ungrouped(story.build_entries(sorted(every), infos, absences, now))
        if entry["ts"] >= complete_since
        and entry_matches(entry, found[(entry["device"], entry["reading"])])
    ]
    entries.sort(key=lambda entry: entry["ts"])
    return entries[-limit:], len(entries) > limit or complete_since > 0
