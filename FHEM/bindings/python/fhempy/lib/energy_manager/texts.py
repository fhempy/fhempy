"""What the energy manager does and why, in plain words (page, readings and
notifications)."""

import datetime

DE, EN = "DE", "EN"

REASONS = {
    # code: (German, English)
    "start": ("Wird gestartet", "Starting"),
    "disabled": ("Ausgeschaltet", "Switched off"),
    "missing": ("Gerät gibt es in FHEM nicht mehr", "The device is no longer in FHEM"),
    "manual": (
        "Von Hand geschaltet, Automatik wieder ab {until}",
        "Switched by hand, automatic again at {until}",
    ),
    "foreign": (
        "Von Hand eingeschaltet, bleibt an",
        "Switched on by hand, stays on",
    ),
    "paused": ("Pause bis {until}", "Paused until {until}"),
    "started": (
        "Von dir gestartet, läuft bis {until}",
        "Started by you, runs until {until}",
    ),
    "not_allowed": (
        "Wartet: Die Bedingung ist nicht erfüllt",
        "Waiting: the condition isn't met",
    ),
    "reached": ("Fertig, das Ziel ist erreicht", "Done, the goal is reached"),
    "done": ("Für heute fertig", "Done for today"),
    "sun": ("Läuft mit Sonnenstrom", "Runs on solar power"),
    "sun_wait": (
        "Läuft weiter, die Wolke ist hoffentlich gleich weg",
        "Keeps running, hopefully the cloud is gone soon",
    ),
    "min_on": (
        "Läuft noch bis {until}, damit es nicht zu oft schaltet",
        "Runs until {until}, to avoid switching too often",
    ),
    "min_off": (
        "Kurze Pause bis {at}, damit es nicht zu oft schaltet",
        "Short break until {at}, to avoid switching too often",
    ),
    "price": (
        "Läuft, der Strom ist gerade günstig: {ct} ct",
        "Runs, power is cheap right now: {ct} ct",
    ),
    "limit": (
        "Wartet: Das Haus bezieht sonst zu viel Strom auf einmal",
        "Waiting: the house would need too much power at once",
    ),
    "plan": ("Läuft nach Plan bis {until}", "Runs as planned until {until}"),
    "plan_sun": (
        "Läuft bis {until}, jetzt ist die beste Sonne",
        "Runs until {until}, this is the best sun",
    ),
    "plan_cheap": (
        "Läuft bis {until}, jetzt ist der Strom am günstigsten",
        "Runs until {until}, power is cheapest now",
    ),
    "plan_forced": (
        "Läuft bis {until}, damit es rechtzeitig fertig wird",
        "Runs until {until} to be finished in time",
    ),
    "waiting": ("Startet voraussichtlich um {at}", "Will probably start at {at}"),
    "waiting_sun": (
        "Startet voraussichtlich um {at}, dann scheint die Sonne",
        "Will probably start at {at}, the sun shines then",
    ),
    "waiting_cheap": (
        "Startet voraussichtlich um {at}, dann ist der Strom günstiger",
        "Will probably start at {at}, power is cheaper then",
    ),
    "no_values": (
        "Wartet auf Werte vom Stromzähler",
        "Waiting for values of the electricity meter",
    ),
    "soon": ("Genug Sonne, startet gleich", "Enough sun, starts in a moment"),
    "no_sun": (
        "Wartet auf Sonne: {watt} übrig, {need} nötig",
        "Waiting for sun: {watt} left, {need} needed",
    ),
    "no_sun_next": (
        "Wartet auf Sonne: {watt} übrig, {need} nötig. Voraussichtlich um {at}",
        "Waiting for sun: {watt} left, {need} needed. Probably at {at}",
    ),
    "hint": ("Am besten um {at} starten", "Best start at {at}"),
    "hint_now": ("Jetzt starten ist am besten", "Now is the best time to start"),
    "nothing": ("Kein passender Zeitpunkt gefunden", "No suitable time found"),
    "unreachable": (
        "Reagiert nicht auf Befehle, bitte prüfen",
        "Doesn't react to commands, please check",
    ),
    "would": ("Würde jetzt laufen: ", "Would run now: "),
    "idle": (" (braucht gerade fast nichts)", " (needs almost nothing right now)"),
}

STATES = {
    "surplus": ("{watt} Überschuss", "{watt} surplus"),
    "buying": ("{watt} aus dem Netz", "{watt} from the grid"),
    "balanced": ("Ausgeglichen", "Balanced"),
    "price": ("Strompreis {ct} ct", "Price {ct} ct"),
    "setup": ("Bitte einrichten", "Please set up"),
    "no_values": ("Keine Werte vom Stromzähler", "No values of the electricity meter"),
    "off": ("Ausgeschaltet", "Switched off"),
    "advice": ("Nur Tipps", "Only advice"),
    "running": (", läuft: {names}", ", running: {names}"),
}

NOTIFY = {
    "unreachable": ("{name} reagiert nicht", "{name} doesn't react"),
    "unreachable_text": (
        "Der Energie-Manager hat {name} dreimal geschaltet, der Status hat sich "
        "nicht geändert.",
        "The energy manager switched {name} three times, its state didn't change.",
    ),
    "hint": ("{name}: jetzt starten", "{name}: start now"),
    "hint_text": (
        "Jetzt ist die beste Zeit, {share} % des Stroms kommen voraussichtlich von "
        "der Sonne.",
        "Now is the best time, about {share} % of the power will come from the sun.",
    ),
    "hint_cheap": (
        "Jetzt ist der Strom am günstigsten.",
        "Power is cheapest now.",
    ),
}


def pick(table, key, lang):
    entry = table.get(key) or ("", "")
    return entry[0] if lang == DE else entry[1]


def decimal(value, digits, lang):
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if lang == DE else text


def watt(value, lang):
    if value is None:
        return "-"
    if abs(value) >= 1000:
        return decimal(value / 1000, 1, lang) + " kW"
    return f"{round(value)} W"


def clock(ts, now=None, lang=EN):
    """07:30, with "tomorrow" if it isn't today"""
    moment = datetime.datetime.fromtimestamp(ts)
    text = moment.strftime("%H:%M")
    if now is not None:
        days = (moment.date() - datetime.date.fromtimestamp(now)).days
        if days == 1 and text != "00:00":
            return (f"morgen {text}") if lang == DE else f"{text} tomorrow"
    return text


def fill(text, info, now, lang):
    values = {}
    for key, value in info.items():
        if key in ("at", "until"):
            values[key] = clock(value, now, lang)
        elif key in ("watt", "need"):
            values[key] = watt(value, lang)
        elif key == "ct":
            values[key] = decimal(value, 1, lang)
        else:
            values[key] = value
    return text.format(**values)


def reason(code, info, now, lang):
    return fill(pick(REASONS, code, lang), info, now, lang)


def both(key, **values):
    """text for the notification center"""
    return {lang: pick(NOTIFY, key, lang).format(**values) for lang in (DE, EN)}
