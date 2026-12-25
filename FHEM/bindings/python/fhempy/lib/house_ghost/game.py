"""Game logic of House Ghost, without FHEM: the module feeds events (motion,
door contacts, light changes, taps on the phone) and the clock into Game and
carries out the actions Game returns (say a text, flicker a room, blow out
the lights of a room, restore the lights at the end).

Only lights are ever switched. Heating, locks, alarm systems, blinds and
plugs are never part of the game: scan() takes only devices which are lights
by their type (genericDeviceType, sets with dimming, matterType, ...).
"""

import random
import re

from ..dashboard import model as dashboard_model
from ..home_organizer import classify
from ..matter_bridge import devices as kinds

LIGHT_KINDS = ("light", "dimmer")
OFF_WORDS = ("off", "aus", "false", "0", "closed")
# values of a motion sensor or door contact: somebody is there
SENSOR_ACTIVE = ("motion", "on", "open", "opened", "1", "true", "detected", "occupied")
TEMP_READINGS = ("temperature", "measured-temp", "temp", "currentTemperature")
# seconds
HINT_EVERY = 30
FLICKER_EVERY = 20
CHALLENGE_TIME = 45
GHOST_MOVES_AFTER = 150
# a challenge "exactly N lamps on" must hold that long
STABLE_FOR = 3
WRONG_TAP_PENALTY = 10
BLINK_TIMES = 3
# motion seen that recently: the ghost doesn't start there (somebody is
# already in the room)
BUSY_FOR = 120

TEXTS = {
    "DE": {
        "start": "Huhuu! Ich bin der Hausgeist und habe mich versteckt. "
        "Findet mich in {minutes} Minuten so oft ihr könnt!",
        "flicker": "Habt ihr das Flackern gesehen?",
        "lights": "In meinem Raum gibt es {n} Lampen.",
        "light1": "In meinem Raum gibt es nur eine Lampe.",
        "window": "Hier kann man ein Fenster oder eine Tür öffnen.",
        "nowindow": "Hier gibt es kein Fenster mit Sensor.",
        "cold": "Brr, mir ist kalt. Hier ist es am kältesten.",
        "warm": "Ah, schön warm hier. Wärmer als in jedem anderen Raum.",
        "temp": "Hier hat es ungefähr {t} Grad.",
        "music": "Hier könnte man Musik hören.",
        "motion": "Hier passt ein Bewegungsmelder auf mich auf.",
        "nomotion": "Hier sieht mich kein Bewegungsmelder.",
        "length": "Mein Raum hat {n} Buchstaben.",
        "letter": "Mein Raum beginnt mit {letter}.",
        "nohint": "Ich bin immer noch da. Sucht weiter!",
        "found": "Oh nein, ihr habt mich gefunden!",
        "trap": "Ich puste die Lichter aus! Schließt die Lichtfalle: "
        "macht alle Lampen hier wieder an!",
        "count": "Ich puste die Lichter aus! Macht genau {n} Lampen hier an, "
        "nicht mehr und nicht weniger.",
        "count1": "Ich puste die Lichter aus! Macht genau eine Lampe hier an.",
        "blink": "Blinkt mich weg: schaltet {lamp} {n} mal ein!",
        "caught": "Aaah, gefangen! {points} Punkte.",
        "failed": "Zu langsam! Ich fliehe in einen anderen Raum.",
        "moved": "Hihi, mir war langweilig. Ich bin umgezogen!",
        "wrong": "Hier ist niemand. Hihi!",
        "next": "Aber ich habe noch Geschwister! Der nächste Geist hat "
        "sich schon versteckt.",
        "end": "Die Zeit ist um! Ihr habt {ghosts} Geister gefangen, {points} Punkte.",
        "end_record": "Die Zeit ist um! Ihr habt {ghosts} Geister gefangen, "
        "{points} Punkte. Neuer Rekord!",
        "stopped": "Spiel beendet. Bis zum nächsten Mal!",
    },
    "EN": {
        "start": "Boo! I am the house ghost and I am hiding. "
        "Find me as often as you can in {minutes} minutes!",
        "flicker": "Did you see the lights flicker?",
        "lights": "My room has {n} lamps.",
        "light1": "My room has only one lamp.",
        "window": "You can open a window or a door here.",
        "nowindow": "There is no window with a sensor here.",
        "cold": "Brr, I am cold. This is the coldest room.",
        "warm": "Ah, nice and warm here. Warmer than any other room.",
        "temp": "It is about {t} degrees here.",
        "music": "You could listen to music here.",
        "motion": "A motion sensor is watching me here.",
        "nomotion": "No motion sensor can see me here.",
        "length": "My room has {n} letters.",
        "letter": "My room starts with {letter}.",
        "nohint": "I am still here. Keep looking!",
        "found": "Oh no, you found me!",
        "trap": "I blow out the lights! Close the light trap: "
        "turn all lamps here on again!",
        "count": "I blow out the lights! Turn on exactly {n} lamps here, "
        "no more and no less.",
        "count1": "I blow out the lights! Turn on exactly one lamp here.",
        "blink": "Blink me away: turn {lamp} on {n} times!",
        "caught": "Aaah, caught! {points} points.",
        "failed": "Too slow! I flee to another room.",
        "moved": "Hehe, I got bored. I moved to another room!",
        "wrong": "Nobody here. Hehe!",
        "next": "But I have brothers and sisters! The next ghost is already hiding.",
        "end": "Time is up! You caught {ghosts} ghosts, {points} points.",
        "end_record": "Time is up! You caught {ghosts} ghosts, {points} "
        "points. New record!",
        "stopped": "Game over. See you next time!",
    },
}


def text(lang, key, **values):
    table = TEXTS.get(lang) or TEXTS["EN"]
    return table[key].format(**values)


def is_on(value):
    """state of a light: on, dim 50%, 80 -> True; off, 0 -> False"""
    word = str(value or "").strip().lower()
    if not word:
        return False
    first = re.split(r"[\s:]", word)[0]
    if first in OFF_WORDS or word.startswith("off"):
        return False
    number = kinds.number(word)
    if number is not None and re.fullmatch(r"[\d.,]+\s*%?", word):
        return number > 0
    return True


def number(value):
    return kinds.number(value)


def _info(name, entry):
    attrs = entry.get("attrs") or {}
    return {
        "NAME": name,
        "TYPE": entry.get("TYPE", ""),
        "FHEMPYTYPE": entry.get("FHEMPYTYPE", ""),
        "alias": attrs.get("alias", ""),
        "room": attrs.get("room", ""),
        "sets": entry.get("sets", ""),
        "readings": entry.get("readings") or {},
        "attrs": {
            "genericDeviceType": attrs.get("genericDeviceType", ""),
            "matterType": attrs.get("matterType", ""),
        },
        "disabled": str(attrs.get("disable", "")) == "1",
        "IODev": entry.get("IODev", ""),
    }


def _temperature(readings):
    for name in TEMP_READINGS:
        if name in readings:
            value = number(readings[name])
            if value is not None and -30 < value < 60:
                return value
    return None


def scan(devices, decisions=None, exclude=()):
    """rooms of the home with what the game can use.
    devices: catalog entries {name: {TYPE, readings, sets, attrs}}.
    Returns ({room: {lights, motion, contacts, temps, media}}, speakers).
    Only rooms with at least one light are playable."""
    infos = {n: _info(n, e) for n, e in (devices or {}).items()}
    gateways = {i["IODev"] for i in infos.values() if i["IODev"]}
    classes = classify.classify(infos, decisions or {}, gateways)
    rooms = {}
    speakers = []
    for name in sorted(infos, key=str.lower):
        info = infos[name]
        if info["disabled"] or name in exclude:
            continue
        sets = kinds.set_names(info["sets"])
        if "speak" in sets:
            speakers.append(name)
        try:
            kind = kinds.detect_type(info)
        except (AttributeError, TypeError, ValueError):
            kind = None
        readings = info["readings"]
        temp = _temperature(readings) if kind not in LIGHT_KINDS else None
        media = "speak" in sets or dashboard_model.media.is_media(info)
        for room in classify.real_rooms_of(info, classes):
            entry = rooms.setdefault(
                room,
                {"lights": [], "motion": [], "contacts": [], "temps": [], "media": []},
            )
            if kind in LIGHT_KINDS and "on" in sets and "off" in sets:
                entry["lights"].append(
                    {
                        "name": name,
                        "label": dashboard_model.display_name(info, room),
                        "level": kinds._first(kinds.LEVEL_SETS, sets) or "",
                    }
                )
            elif kind == "motion" or "occupancy" in readings:
                entry["motion"].append(name)
            elif kind == "contact":
                entry["contacts"].append(name)
            if temp is not None:
                entry["temps"].append(temp)
            if media:
                entry["media"].append(name)
    playable = {r: e for r, e in rooms.items() if e["lights"]}
    return playable, speakers


def hints(room, rooms, lang):
    """hints for the room of the ghost, the weak ones first. Each hint is
    (kind, text); kind flicker means: flicker a lamp of the room."""
    info = rooms[room]
    result = []
    n = len(info["lights"])
    result.append(
        ("lights", text(lang, "light1") if n == 1 else text(lang, "lights", n=n))
    )
    result.append(("window", text(lang, "window" if info["contacts"] else "nowindow")))
    temps = {
        r: sum(i["temps"]) / len(i["temps"]) for r, i in rooms.items() if i["temps"]
    }
    if room in temps:
        if len(temps) > 1 and temps[room] == min(temps.values()):
            result.append(("temp", text(lang, "cold")))
        elif len(temps) > 1 and temps[room] == max(temps.values()):
            result.append(("temp", text(lang, "warm")))
        else:
            result.append(("temp", text(lang, "temp", t=round(temps[room]))))
    if info["media"]:
        result.append(("music", text(lang, "music")))
    result.append(("motion", text(lang, "motion" if info["motion"] else "nomotion")))
    letters = len(re.sub(r"[^\w]", "", room))
    result.append(("length", text(lang, "length", n=letters)))
    result.append(("letter", text(lang, "letter", letter=room.strip()[:1].upper())))
    return result


def points_for(seconds, penalty=0):
    """points for one ghost: quick is worth more"""
    return max(10, 100 - int(seconds) // 3 - penalty)


class Game:
    """One round. Methods return a list of actions:
    ("say", text), ("flicker", room), ("blow_out", room), ("end", result)."""

    def __init__(self, rooms, lang="DE", minutes=10, player="", rng=None):
        self.rooms = rooms
        self.lang = lang
        self.minutes = minutes
        self.player = player
        self.rng = rng or random.Random()
        self.state = "idle"
        self.room = None
        self.previous = None
        self.started = 0
        self.ends = 0
        self.hidden_since = 0
        self.ghosts = 0
        self.points = 0
        self.penalty = 0
        self.hint_list = []
        self.given = []
        self.next_hint = 0
        self.next_flicker = 0
        self.challenge = None
        self.lights = {}
        self.busy = {}
        self.log = []
        # points of the best round so far, None: first round
        self.best = None

    # --- helpers -------------------------------------------------------------

    def t(self, key, **values):
        return text(self.lang, key, **values)

    def say(self, key, **values):
        message = self.t(key, **values)
        self.log.append(message)
        del self.log[:-20]
        return ("say", message)

    def room_of(self, device):
        for room, info in self.rooms.items():
            names = (
                [lamp["name"] for lamp in info["lights"]]
                + info["motion"]
                + info["contacts"]
            )
            if device in names:
                return room
        return None

    def lamps(self, room):
        return [lamp["name"] for lamp in self.rooms[room]["lights"]]

    def light_on(self, name):
        return self.lights.get(name, False)

    def remaining(self, now):
        return max(0, int(self.ends - now))

    # --- round ---------------------------------------------------------------

    def start(self, now):
        self.state = "hunting"
        self.started = now
        self.ends = now + self.minutes * 60
        actions = [self.say("start", minutes=self.minutes)]
        actions += self.hide(now)
        return actions

    def hide(self, now):
        """the ghost picks a room: not where it was, not where somebody is"""
        choices = [r for r in self.rooms if r != self.room] or list(self.rooms)
        quiet = [r for r in choices if now - self.busy.get(r, -BUSY_FOR) >= BUSY_FOR]
        self.previous = self.room
        self.room = self.rng.choice(quiet or choices)
        self.state = "hunting"
        self.challenge = None
        self.hidden_since = now
        self.penalty = 0
        self.hint_list = hints(self.room, self.rooms, self.lang)
        self.given = []
        self.next_hint = now + 3
        self.next_flicker = now + 8
        return [("flicker", self.room)]

    def tick(self, now):
        if self.state in ("idle", "over"):
            return []
        if now >= self.ends:
            return self.finish(now)
        actions = []
        if self.state == "challenge":
            actions += self.check(now)
            if self.state == "challenge" and now >= self.challenge["until"]:
                actions.append(self.say("failed"))
                actions += self.hide(now)
            return actions
        if now - self.hidden_since >= GHOST_MOVES_AFTER:
            actions.append(self.say("moved"))
            return actions + self.hide(now)
        if now >= self.next_flicker:
            self.next_flicker = now + FLICKER_EVERY
            actions.append(("flicker", self.room))
        if now >= self.next_hint:
            self.next_hint = now + HINT_EVERY
            if self.hint_list:
                kind, message = self.hint_list.pop(0)
                self.given.append(message)
                self.log.append(message)
                del self.log[:-20]
                actions.append(("say", message))
            else:
                actions.append(self.say("nohint"))
        return actions

    def finish(self, now):
        self.state = "over"
        self.challenge = None
        record = self.best is not None and self.points > self.best
        key = "end_record" if record else "end"
        result = {
            "ghosts": self.ghosts,
            "points": self.points,
            "player": self.player,
            "record": record,
        }
        return [self.say(key, ghosts=self.ghosts, points=self.points), ("end", result)]

    # --- events --------------------------------------------------------------

    def presence(self, room, now, tapped=False):
        """somebody is in room: motion, a door contact or a tap on the phone"""
        if room is None:
            return []
        self.busy[room] = now
        if self.state != "hunting":
            return []
        if room == self.room:
            return self.found(now)
        if tapped:
            self.penalty += WRONG_TAP_PENALTY
            return [self.say("wrong")]
        # walking through other rooms costs nothing and stays quiet
        return []

    def sensor(self, device, reading, value, now):
        """event of a motion sensor or door contact"""
        word = str(value).strip().lower()
        if reading not in ("state", "motion", "occupancy", "contact", "presence"):
            return []
        if word in SENSOR_ACTIVE:
            return self.presence(self.room_of(device), now)
        return []

    def light(self, device, value, now):
        """state of a lamp changed (not by the game itself)"""
        on = is_on(value)
        was = self.lights.get(device, False)
        self.lights[device] = on
        if self.state != "challenge" or device not in self.lamps(self.room):
            return []
        if on and not was:
            self.challenge["switched_on"][device] = (
                self.challenge["switched_on"].get(device, 0) + 1
            )
        return self.check(now)

    # --- challenge -----------------------------------------------------------

    def found(self, now):
        self.state = "challenge"
        lamps = self.lamps(self.room)
        n = len(lamps)
        kinds_ = ["trap", "blink"] + (["count"] if n >= 2 else [])
        kind = self.rng.choice(kinds_)
        challenge = {
            "kind": kind,
            "until": now + CHALLENGE_TIME,
            "found_after": now - self.hidden_since,
            "switched_on": {},
            "stable_since": None,
        }
        actions = [self.say("found")]
        if kind == "blink":
            lamp = self.rng.choice(self.rooms[self.room]["lights"])
            challenge.update(lamp=lamp["name"], times=BLINK_TIMES)
            actions.append(self.say("blink", lamp=lamp["label"], n=BLINK_TIMES))
        else:
            for name in lamps:
                self.lights[name] = False
            actions.append(("blow_out", self.room))
            if kind == "trap":
                actions.append(self.say("trap"))
            else:
                target = self.rng.randint(1, n - 1)
                challenge["target"] = target
                actions.append(
                    self.say("count1") if target == 1 else self.say("count", n=target)
                )
        self.challenge = challenge
        return actions

    def solved(self, now):
        c = self.challenge
        lamps = self.lamps(self.room)
        if c["kind"] == "blink":
            return c["switched_on"].get(c["lamp"], 0) >= c["times"]
        on = sum(1 for name in lamps if self.light_on(name))
        if c["kind"] == "trap":
            return on == len(lamps)
        if on == c["target"]:
            if c["stable_since"] is None:
                c["stable_since"] = now
            return now - c["stable_since"] >= STABLE_FOR
        c["stable_since"] = None
        return False

    def check(self, now):
        if self.state != "challenge" or not self.solved(now):
            return []
        points = points_for(self.challenge["found_after"], self.penalty)
        self.ghosts += 1
        self.points += points
        actions = [self.say("caught", points=points)]
        if self.ends - now > 30:
            actions.append(self.say("next"))
            actions += self.hide(now)
        else:
            actions += self.finish(now)
        return actions

    # --- page ----------------------------------------------------------------

    def status(self, now):
        data = {
            "state": self.state,
            "player": self.player,
            "ghosts": self.ghosts,
            "points": self.points,
            "remaining": self.remaining(now) if self.state != "idle" else 0,
            "hints": list(self.given),
            "log": list(self.log),
            "rooms": sorted(self.rooms, key=str.lower),
        }
        if self.state == "challenge" and self.challenge:
            c = self.challenge
            data["challenge"] = {
                "kind": c["kind"],
                "left": max(0, int(c["until"] - now)),
                "target": c.get("target"),
                "times": c.get("times"),
                "done": c["switched_on"].get(c.get("lamp"), 0),
                "room": self.room,
            }
        if self.state == "over":
            data["room"] = self.room
        return data
