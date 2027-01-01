"""Internet radio: finds stations, keeps favorites and plays them on the
speakers FHEM knows.

fhempy doesn't stream itself. A speaker gets the address of the station with
its own set command and loads the stream from the internet, the page in the
browser does the same. From then on the events of the speaker tell whether
it plays.
"""

import asyncio
import functools
import json
import os
import time
import uuid

import aiohttp

from .. import fhem, generic, utils
from ..core import catalog, fhemweb, page_answers
from ..home_organizer.home_organizer import (
    decode,
    dumps,
    keep_reply,
    page_html,
    page_language,
    read_file,
    write_file,
)
from . import directory, speakers, stream

CATALOG_MAX_AGE = 60
# a speaker needs some seconds to load a stream
START_TIMEOUT = 30
# between two stations a speaker stops for a moment
STOP_DELAY = 8
# within this time a speaker may still report the address of the last station
SWITCH_TIME = 20
TITLE_INTERVAL = 30
# after a start of fhempy
RESUME_TRIES = 8
RESUME_DELAY = 10
MAX_FAVORITES = 60
MAX_RECENT = 12
MAX_SEEN = 600
VOLUME_STEP = 5
MAX_SLEEP = 24 * 60
OFF = "off"
CONNECTING = "connecting"
PLAYING = "playing"


# of the page (action of set apply)
CHANGES = (
    "play",
    "heard",
    "stop",
    "step",
    "loudness",
    "speakers",
    "sleep",
    "add",
    "remove",
    "order",
    "own",
    "country",
)


class RadioError(Exception):
    """code: text of the page, the message itself is for FHEM"""

    def __init__(self, code, message, name=""):
        super().__init__(message)
        self.code = code
        self.name = name


def option(name):
    """a name as choice of a set command: no spaces, commas and colons"""
    return "_".join(name.replace(",", " ").replace(":", " ").split())


def id_of(url):
    """the same address is the same station"""
    return "url-" + uuid.uuid5(uuid.NAMESPACE_URL, url).hex[:12]


def valid_station(entry):
    """station of the page or the file, None if something is wrong with it"""
    if not isinstance(entry, dict):
        return None
    url = str(entry.get("url") or "").strip()
    name = directory.clean(entry.get("name"))
    if not directory.valid_url(url) or not name:
        return None
    logo = str(entry.get("logo") or "").strip()
    tags = entry.get("tags") if isinstance(entry.get("tags"), list) else []
    bitrate = entry.get("bitrate")
    return {
        "id": str(entry.get("id") or "")[:40] or id_of(url),
        "name": name,
        "url": url,
        "logo": logo if directory.valid_url(logo) else "",
        "country": directory.clean(entry.get("country"), 2),
        "tags": [directory.clean(t, 24) for t in tags[:3]],
        "codec": directory.clean(entry.get("codec"), 12),
        "bitrate": bitrate if isinstance(bitrate, int) else 0,
    }


class radio(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.directory = directory.Directory(logger)
        self.lang = "EN"
        self.favorites = []
        self.recent = []
        self.speakers = {}
        self.selected = []
        self.country = ""
        self.station = None
        self.state = OFF
        self.volume = None
        self.title = ""
        self.artist = ""
        self.sleep_until = 0
        self.error = None
        # speakers which play the station, and when it was started
        self._active = []
        self._confirmed = False
        self._started = 0.0
        # stations the page has shown, it only names their id
        self._seen = {}
        self._listening = []
        self._lock = asyncio.Lock()
        # the events of a speaker save too, without the lock of the commands
        self._save_lock = asyncio.Lock()
        self._check = None
        self._sleep_task = None
        self._title_task = None
        self._session = None
        self._options = None
        self._replies = {}
        self._answers = page_answers.PageAnswers(self)

    # --- FHEM -----------------------------------------------------------------

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_attr_config(
            {
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language of the page, default from attr global language.",
                },
                "country": {
                    "default": "",
                    "help": "Country whose stations are preferred, two letters "
                    "like AT, DE or CH. Empty: the country of your browser.",
                },
                "own_speakers": {
                    "default": "",
                    "help": "Speakers the radio doesn't recognize itself, comma "
                    "separated: device:set command with $URL (and $NAME), e.g. "
                    "Kitchen:playStream $URL",
                },
            }
        )
        await self.set_get_config(
            {
                "search": {
                    "args": ["text"],
                    "text": True,
                    "help": "Searches radio stations, e.g. get Radio search jazz",
                },
                "status": {"help": "What is playing, as JSON."},
                "stations": {
                    "args": ["query"],
                    "help": "Stations as JSON (used by the page).",
                },
                "title": {
                    "args": ["id"],
                    "help": "Song of a station as JSON (used by the page).",
                },
                "page": {"help": "The page (used by FHEMWEB)."},
                "reply": {
                    "args": ["rid"],
                    "help": "Result of a change of the page (used by the page).",
                },
            }
        )
        await self.load()
        await self.update_sets()
        await self.set_icon("it_radio")
        await fhemweb.setup_room(hash, "Radio", "it_radio", "it_radio")
        self.lang = await page_language(hash, self._attr_language)
        self._session = aiohttp.ClientSession()
        self.create_async_task(self.start_up())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await super().Undefine(hash)
        self._stop_listening()
        await self.directory.close()
        if self._session is not None:
            await self._session.close()

    # FHEM FUNCTION
    @classmethod
    async def Delete(cls, hash):
        def remove():
            try:
                os.remove(cls.path_of(hash["NAME"]))
            except FileNotFoundError:
                pass

        await utils.run_blocking(functools.partial(remove))

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        return page_html(self.hash["NAME"], "fhempyRadio", "radio.js")

    def get_page(self, hash, params):
        return self.page()

    async def update_sets(self):
        """the set commands, with the favorites and speakers to choose from"""
        names = list(dict.fromkeys(option(s["name"]) for s in self.favorites))
        options = (tuple(names), tuple(self.speakers))
        if options == self._options:
            return
        self._options = options
        favorites = {"options": ",".join(names)} if names else {}
        players = {"options": ",".join(self.speakers)} if self.speakers else {}
        await self.set_set_config(
            {
                "play": {
                    "args": ["station"],
                    "argsh": ["station", "speaker", "volume", "sleep"],
                    "text": True,
                    "params": {"station": {"optional": True, "default": ""}},
                    "help": "Plays a station: name of a favorite, any other name "
                    "(it is searched) or a stream address. Without a name: the "
                    "last station.<br>Optional: speaker=, volume=, sleep=, e.g. "
                    "set Radio play Radio Wien speaker=Bath volume=20 sleep=30",
                },
                "stop": {"help": "Stops the radio."},
                "favorite": {
                    "args": ["favorite"],
                    "text": True,
                    **favorites,
                    "help": "Plays a favorite, by name or number.",
                },
                "next": {"help": "Plays the next favorite."},
                "prev": {"help": "Plays the previous favorite."},
                "speaker": {
                    "args": ["speaker"],
                    "text": True,
                    **players,
                    "help": "Where the radio plays. Several speakers: separated by "
                    "commas. A running station moves along.",
                },
                "volume": {
                    "args": ["volume"],
                    "params": {"volume": {"format": "int"}},
                    "options": "slider,0,1,100",
                },
                "volume_up": {"help": f"{VOLUME_STEP} % louder"},
                "volume_down": {"help": f"{VOLUME_STEP} % quieter"},
                "sleep": {
                    "args": ["minutes"],
                    "options": "off,15,30,45,60,90,120",
                    "help": "Stops the radio after these minutes, off: not anymore.",
                },
                "on": {"help": "Plays the last station."},
                "off": {"help": "Like stop."},
                "toggle": {"help": "On or off."},
                "add_favorite": {
                    "args": ["station"],
                    "text": True,
                    "params": {"station": {"optional": True, "default": ""}},
                    "help": "Adds a station (name or stream address) to the "
                    "favorites, without a name the one that plays.",
                },
                "remove_favorite": {
                    "args": ["favorite"],
                    "text": True,
                    **favorites,
                },
                "apply": {
                    "args": ["data"],
                    "help": "Change made on the page (used by the page).",
                },
            }
        )

    # --- storage --------------------------------------------------------------

    @staticmethod
    def path_of(name):
        return os.path.join(os.getcwd(), ".fhempy", "radio", f"{name}.json")

    async def load(self):
        path = self.path_of(self.hash["NAME"])
        data = await utils.run_blocking(functools.partial(read_file, path, self.logger))

        def stations(key):
            entries = data.get(key)
            found = [
                valid_station(e) for e in (entries if isinstance(entries, list) else [])
            ]
            return [s for s in found if s]

        self.favorites = stations("favorites")
        self.recent = stations("recent")
        self.station = valid_station(data.get("station"))
        chosen = data.get("speakers")
        self.selected = [str(n) for n in chosen] if isinstance(chosen, list) else []
        self.country = str(data.get("country") or "")[:2]
        until = data.get("sleep_until")
        self.sleep_until = until if isinstance(until, int | float) else 0
        self._active = list(self.selected) if data.get("playing") else []

    async def save(self):
        async with self._save_lock:
            text = json.dumps(
                {
                    "favorites": self.favorites,
                    "recent": self.recent,
                    "station": self.station,
                    "speakers": self.selected,
                    "country": self.country,
                    "sleep_until": self.sleep_until,
                    "playing": self.state != OFF,
                },
                ensure_ascii=False,
                indent=1,
            )
            path = self.path_of(self.hash["NAME"])
            await utils.run_blocking(functools.partial(write_file, path, text))

    # --- speakers -------------------------------------------------------------

    async def start_up(self):
        """after a start of fhempy the speakers may still play, but a speaker
        of fhempy has to connect again first"""
        async with self._lock:
            await self.find_speakers()
        before = self._active
        for _ in range(RESUME_TRIES if before and self.station else 1):
            if self.state != OFF:
                # somebody already started a station
                return
            active = [n for n in before if n in self.speakers]
            if self.station and any(
                speakers.playing(self.speakers[n].readings) for n in active
            ):
                self._active = active
                self._confirmed = True
                self.state = PLAYING
                self._restart_sleep()
                self._watch_title()
                break
            if before and self.station:
                await asyncio.sleep(RESUME_DELAY)
        else:
            self._active = []
            self.sleep_until = 0
        self._read_volume()
        await self.update_readings()

    async def find_speakers(self):
        infos = await catalog.devices(self.hash, CATALOG_MAX_AGE)
        own = speakers.parse_own(self._attr_own_speakers)
        found = speakers.find(infos, own)
        found.pop(self.hash["NAME"], None)
        # the events are newer than the list
        for name, speaker in found.items():
            if name in self._listening and name in self.speakers:
                speaker.readings = self.speakers[name].readings
                if speaker.problem == "offline" and not speakers.gone(speaker.readings):
                    speaker.problem = ""
        self.speakers = found
        if infos:
            self.selected = [n for n in self.selected if n in found]
        if not self.selected:
            usable = [n for n, s in found.items() if not s.problem]
            self.selected = usable[:1]
        await self.update_sets()
        await self.listen()

    async def listen(self):
        """events only of the speakers in use"""
        wanted = sorted(
            {n for n in (*self.selected, *self._active) if n in self.speakers}
        )
        if wanted == self._listening:
            return
        new = [n for n in wanted if n not in self._listening]
        self._stop_listening()
        self._listening = wanted
        for name in wanted:
            fhem.register_event_listener(name, self.handle_event)
        await fhem.setEventDevices(self.hash, wanted)
        # what happened before the first event
        if new:
            catalog.get().invalidate(new)
            infos = await catalog.devices(self.hash, CATALOG_MAX_AGE)
            for name in new:
                if name in infos:
                    readings = dict(infos[name].get("readings") or {})
                    self.speakers[name].readings = readings

    def _stop_listening(self):
        for name in self._listening:
            fhem.unregister_event_listener(name, self.handle_event)
        self._listening = []

    async def handle_event(self, device, reading, value):
        speaker = self.speakers.get(device)
        if speaker is None:
            return
        speaker.readings[reading] = value
        if reading in speakers.VOLUME and device in self._players()[:1]:
            volume = speakers.volume({reading: value})
            if volume is not None and volume != self.volume:
                self.volume = volume
                await self.update_readings()
            return
        if device not in self._active:
            return
        if reading == "mediaContentId" and self._taken_over(speaker, value):
            await self.stopped()
            return
        if reading in speakers.STATE_READINGS:
            await self.look_at_speakers()

    def _players(self):
        return self._active or self.selected

    def _taken_over(self, speaker, address):
        return (
            speaker.tells_address
            and address not in ("", "None", None, self.station["url"])
            and len(self._active) == 1
            and time.monotonic() - self._started > SWITCH_TIME
        )

    def _still_plays(self):
        """also true if a speaker doesn't tell it"""
        return any(
            speakers.playing(self.speakers[n].readings) is not False
            for n in self._active
            if n in self.speakers
        )

    async def look_at_speakers(self):
        if self._still_plays():
            self._cancel_check()
            if not self._confirmed:
                self._confirmed = True
                self.state = PLAYING
                self.error = None
                await self.update_readings()
        elif self._confirmed and self._check is None:
            self._check = self.create_async_task(self._check_later(STOP_DELAY))

    def _cancel_check(self):
        check, self._check = self._check, None
        if check is not None and check is not asyncio.current_task():
            self.cancel_async_task(check)

    async def _check_later(self, seconds):
        """somebody stopped the speaker, or it never started"""
        await asyncio.sleep(seconds)
        self._check = None
        if not self._active:
            return
        if self._still_plays():
            await self.look_at_speakers()
            return
        if not self._confirmed:
            label = ", ".join(self._label(n) for n in self._active)
            self._set_error(
                RadioError(
                    "silent", f"{label} doesn't play {self.station['name']}", label
                )
            )
        await self.stopped()

    def _label(self, name):
        speaker = self.speakers.get(name)
        return speaker.label if speaker else name

    def _set_error(self, error):
        self.error = {"code": error.code, "text": str(error), "name": error.name}
        self.logger.warning(str(error))

    async def command(self, name, args):
        cmd = f"CommandSet(undef, {fhem.perlString(name + ' ' + args)}) // ''"
        error = await fhem.run_command(self.hash, cmd)
        return directory.clean(error, 200) if error else ""

    def _find_speaker(self, text):
        """name of the device for a name or alias"""
        if text in self.speakers:
            return text
        wanted = directory.plain(text)
        for speaker in self.speakers.values():
            names = (directory.plain(speaker.name), directory.plain(speaker.label))
            if wanted in names:
                return speaker.name
        raise RadioError("unknown_speaker", f"No speaker {text}", text)

    def find_speaker_names(self, text):
        """names of the devices for 'Bath,Living room'"""
        parts = [p.strip() for p in str(text).split(",") if directory.plain(p)]
        if not parts:
            raise RadioError("no_speaker", "No speaker given")
        return list(dict.fromkeys(self._find_speaker(p) for p in parts))

    async def wanted_speakers(self, text):
        try:
            return self.find_speaker_names(text)
        except RadioError:
            # maybe it is new
            await self.find_speakers()
            return self.find_speaker_names(text)

    # --- play and stop --------------------------------------------------------

    async def play(self, station, names=None, volume=None):
        """called with the lock"""
        if names:
            await self._select(names)
        if not self.selected:
            await self.find_speakers()
        if not self.selected:
            raise RadioError(
                "no_speaker",
                "No speaker found which can play a stream. The page can also play "
                "in the browser.",
            )
        station = await self._playable(station)
        for name in [n for n in self._active if n not in self.selected]:
            await self._stop_speaker(name)
        self._cancel_check()
        self.station = station
        self.error = None
        self.title = self.artist = ""
        self._confirmed = False
        self._started = time.monotonic()
        self._active = list(self.selected)
        self.state = CONNECTING
        self._remember(station)
        await self.listen()
        await self.update_readings()
        problem = await self._start_speakers(self._active, volume)
        if not self._active:
            await self.stopped()
            self._set_error(problem)
            await self.update_readings()
            raise problem
        # also if it played something else before or doesn't tell its state
        if self._still_plays():
            self._confirmed = True
            self.state = PLAYING
        elif not self._confirmed:
            self._check = self.create_async_task(self._check_later(START_TIMEOUT))
        self._read_volume(volume)
        self._watch_title()
        await self.update_readings()
        await self.save()
        self.create_async_task(self.directory.clicked(station["id"]))
        if problem is not None:
            self._set_error(problem)
            await self.update_readings()

    async def _start_speakers(self, names, volume):
        """returns the last problem, speakers with one aren't active anymore"""
        problem = None
        for name in names:
            speaker = self.speakers[name]
            if volume is not None and speaker.volume:
                await self.command(name, f"{speaker.volume} {volume}")
            error = await self.command(name, speakers.play_args(speaker, self.station))
            if error:
                problem = RadioError(
                    "speaker", f"{speaker.label}: {error}", speaker.label
                )
                self._active = [n for n in self._active if n != name]
        return problem

    async def _playable(self, station):
        """with the stream of a playlist address"""
        if not stream.is_playlist(station["url"]):
            return station
        try:
            url = await stream.resolve(self._session, station["url"])
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            self.logger.debug(f"Playlist {station['url']}: {exc!r}")
            return station
        return {**station, "url": url}

    def _remember(self, station):
        others = [s for s in self.recent if s["id"] != station["id"]]
        self.recent = [station, *others][:MAX_RECENT]

    async def _stop_speaker(self, name):
        speaker = self.speakers.get(name)
        if speaker is None or not speaker.stop:
            return
        error = await self.command(name, speaker.stop)
        if error:
            self.logger.warning(f"{name} {speaker.stop}: {error}")

    async def stop(self):
        """called with the lock. Only speakers which play the radio: another
        one may play something else by now"""
        names = self._active
        await self.stopped()
        for name in names:
            await self._stop_speaker(name)

    async def stopped(self):
        """the radio is silent, by a command or because of the speaker"""
        self._cancel_check()
        self._active = []
        self._confirmed = False
        self.state = OFF
        self.title = self.artist = ""
        self.sleep_until = 0
        for attribute in ("_sleep_task", "_title_task"):
            task = getattr(self, attribute)
            setattr(self, attribute, None)
            if task is not None and task is not asyncio.current_task():
                self.cancel_async_task(task)
        await self.update_readings()
        await self.save()

    async def _select(self, names):
        unknown = [n for n in names if n not in self.speakers]
        if unknown:
            raise RadioError("unknown_speaker", f"No speaker {unknown[0]}", unknown[0])
        self.selected = list(names)
        await self.listen()

    async def choose_speakers(self, names):
        """called with the lock: a running station moves along"""
        await self._select(names)
        if self.state != OFF:
            for name in [n for n in self._active if n not in names]:
                await self._stop_speaker(name)
            new = [n for n in names if n not in self._active]
            self._active = list(names)
            self._started = time.monotonic()
            problem = await self._start_speakers(new, None)
            if problem is not None:
                self._set_error(problem)
            else:
                self.error = None
            if not self._active:
                await self.stopped()
                raise problem
            self._confirmed = False
            self._cancel_check()
            self._check = self.create_async_task(self._check_later(START_TIMEOUT))
            await self.look_at_speakers()
        self._read_volume()
        await self.update_readings()
        await self.save()

    def _read_volume(self, wanted=None):
        names = self._players()
        if names and names[0] in self.speakers:
            known = speakers.volume(self.speakers[names[0]].readings)
            self.volume = wanted if wanted is not None else known

    async def change_volume(self, volume):
        volume = max(0, min(100, int(volume)))
        done = False
        for name in self._players():
            speaker = self.speakers.get(name)
            if speaker is not None and speaker.volume:
                error = await self.command(name, f"{speaker.volume} {volume}")
                if error:
                    raise RadioError("speaker", f"{speaker.label}: {error}", name)
                done = True
        if not done:
            raise RadioError("no_volume", "The volume of this speaker can't be set")
        self.volume = volume
        await self.update_readings()

    # --- stations -------------------------------------------------------------

    def favorite(self, text):
        """favorite by number, id or name, None if there is none"""
        text = str(text).strip()
        if text.isdecimal() and 1 <= int(text) <= len(self.favorites):
            return self.favorites[int(text) - 1]
        wanted = directory.plain(text)
        for entry in self.favorites:
            if text == entry["id"] or (
                wanted and wanted == directory.plain(entry["name"])
            ):
                return entry
        return None

    async def station_for(self, text):
        """station for what somebody typed"""
        text = str(text or "").strip()
        if not text:
            station = self.station or next(iter(self.favorites), None)
            if station is None:
                raise RadioError("no_station", "No station yet, e.g. play Radio Wien")
            return station
        found = self.favorite(text)
        if found:
            return found
        if directory.valid_url(text):
            host = text.split("/")[2].split("@")[-1].split(":")[0]
            return valid_station(
                {
                    "id": id_of(text),
                    "url": text,
                    "name": host,
                }
            )
        if "://" in text:
            raise RadioError("bad_url", "Only http(s) addresses without spaces")
        try:
            found = await self.directory.find(text, self.own_country())
        except directory.DirectoryError as exc:
            raise RadioError("directory", str(exc)) from exc
        if not found:
            raise RadioError("not_found", f"No station {text} found", text)
        return found

    def own_country(self):
        own = str(self._attr_country or "").strip().upper()
        return own if directory.COUNTRY.fullmatch(own) else self.country

    def known_station(self, station_id):
        """station the page names by its id"""
        for entry in (*self.favorites, *self.recent, self.station):
            if entry and entry["id"] == station_id:
                return entry
        return self._seen.get(station_id)

    def _see(self, stations):
        for entry in stations:
            self._seen.pop(entry["id"], None)
            self._seen[entry["id"]] = entry
        while len(self._seen) > MAX_SEEN:
            self._seen.pop(next(iter(self._seen)))

    async def add_favorite(self, station):
        if any(s["id"] == station["id"] for s in self.favorites):
            return
        if len(self.favorites) >= MAX_FAVORITES:
            raise RadioError("full", f"Not more than {MAX_FAVORITES} favorites")
        self.favorites.append(station)
        await self.favorites_changed()

    async def remove_favorite(self, station):
        self.favorites = [s for s in self.favorites if s["id"] != station["id"]]
        await self.favorites_changed()

    async def favorites_changed(self):
        await self.update_sets()
        await self.update_readings()
        await self.save()

    def neighbour(self, step):
        if not self.favorites:
            raise RadioError("no_favorites", "No favorites yet")
        number = self.favorite_number()
        if not number:
            return self.favorites[0 if step > 0 else -1]
        return self.favorites[(number - 1 + step) % len(self.favorites)]

    def favorite_number(self):
        for number, entry in enumerate(self.favorites, start=1):
            if self.station and entry["id"] == self.station["id"]:
                return number
        return 0

    # --- title ----------------------------------------------------------------

    def _watch_title(self):
        if self._title_task is not None:
            self.cancel_async_task(self._title_task)
        self._title_task = self.create_async_task(self._title_loop(self.station))

    async def _title_loop(self, station):
        while True:
            title = await self.read_title(station)
            if title is None:
                return
            if title != (self.title, self.artist):
                self.title, self.artist = title
                await self.update_readings()
            await asyncio.sleep(TITLE_INTERVAL)

    async def read_title(self, station):
        """(title, artist), None if the station never sends it"""
        try:
            text = await stream.read_title(self._session, station["url"])
        except (aiohttp.ClientError, TimeoutError, EOFError, ValueError) as exc:
            # e.g. an old server with an answer aiohttp doesn't understand
            self.logger.debug(f"No title of {station['name']}: {exc!r}")
            return None
        if text is None:
            return None
        return stream.split_title(text, station["name"])

    # --- sleep timer ----------------------------------------------------------

    async def sleep_in(self, minutes):
        """called with the lock, 0: no timer"""
        if minutes and self.state == OFF:
            raise RadioError("not_playing", "The radio doesn't play")
        self.sleep_until = time.time() + minutes * 60 if minutes else 0
        self._restart_sleep()
        await self.update_readings()
        await self.save()

    def _restart_sleep(self):
        if self._sleep_task is not None:
            self.cancel_async_task(self._sleep_task)
            self._sleep_task = None
        if self.sleep_until:
            self._sleep_task = self.create_async_task(self._sleep(self.sleep_until))

    async def _sleep(self, until):
        await asyncio.sleep(max(0, until - time.time()))
        async with self._lock:
            if self.sleep_until == until:
                await self.stop()

    @staticmethod
    def minutes_of(text):
        text = str(text).strip().lower()
        if text in ("off", "0", ""):
            return 0
        try:
            minutes = int(text)
        except ValueError:
            minutes = -1
        if not 0 < minutes <= MAX_SLEEP:
            raise RadioError("minutes", f"Minutes from 1 to {MAX_SLEEP}, or off")
        return minutes

    # --- readings -------------------------------------------------------------

    def tile(self):
        """what the dashboard offers: favorites and speakers"""
        return {
            "favorites": [
                {"n": n, "name": s["name"], "logo": s["logo"]}
                for n, s in enumerate(self.favorites[:12], start=1)
            ],
            "speakers": [
                {"name": s.name, "label": s.label}
                for s in self.speakers.values()
                if not s.problem or s.name in self.selected
            ],
        }

    async def update_readings(self):
        on = self.state != OFF
        station = self.station or {}
        until = time.localtime(self.sleep_until) if self.sleep_until else None
        values = {
            "state": self.state,
            "station": station.get("name", ""),
            "title": self.title,
            "artist": self.artist,
            "logo": station.get("logo", ""),
            "stream": station.get("url", "") if on else "",
            "favorite": self.favorite_number(),
            "speaker": ",".join(self._players()),
            "sleep_until": time.strftime("%H:%M", until) if until else "off",
            "favorites": ",".join(s["name"].replace(",", " ") for s in self.favorites),
            "error": self.error["text"] if self.error else "",
            "tile": dumps(self.tile()),
        }
        if self.volume is not None:
            values["volume"] = self.volume
        await fhem.readingsBeginUpdate(self.hash)
        for reading, value in values.items():
            await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)
        await fhem.readingsEndUpdate(self.hash, 1)

    # --- set commands -----------------------------------------------------------

    async def _run(self, action):
        """one command after the other; returns the text of an error"""
        async with self._lock:
            try:
                await action
            except RadioError as exc:
                return str(exc)
        return ""

    async def set_play(self, hash, params):
        return await self._run(self._play_params(params))

    async def _play_params(self, params):
        volume = params.get("volume")
        if volume not in (None, ""):
            try:
                volume = max(0, min(100, int(volume)))
            except ValueError:
                raise RadioError("volume", "volume is a number from 0 to 100") from None
        else:
            volume = None
        minutes = self.minutes_of(params["sleep"]) if params.get("sleep") else None
        names = None
        if params.get("speaker"):
            names = await self.wanted_speakers(params["speaker"])
        await self.play(await self.station_for(params["station"]), names, volume)
        if minutes is not None:
            await self.sleep_in(minutes)

    async def set_on(self, hash, params):
        if self.state != OFF:
            return ""
        return await self._run(self._play_params({"station": ""}))

    async def set_stop(self, hash, params):
        return await self._run(self.stop())

    async def set_off(self, hash, params):
        return await self.set_stop(hash, params)

    async def set_toggle(self, hash, params):
        if self.state == OFF:
            return await self.set_on(hash, params)
        return await self.set_stop(hash, params)

    async def set_favorite(self, hash, params):
        found = self.favorite(params.get("favorite", ""))
        if found is None:
            return f"No favorite {params.get('favorite', '')}"
        return await self._run(self.play(found))

    async def _step(self, step):
        await self.play(self.neighbour(step))

    async def set_next(self, hash, params):
        return await self._run(self._step(1))

    async def set_prev(self, hash, params):
        return await self._run(self._step(-1))

    async def _speaker(self, text):
        await self.choose_speakers(await self.wanted_speakers(text))

    async def set_speaker(self, hash, params):
        return await self._run(self._speaker(params.get("speaker", "")))

    async def set_volume(self, hash, params):
        return await self._run(self.change_volume(params["volume"]))

    async def set_volume_up(self, hash, params):
        return await self._run(self.change_volume((self.volume or 0) + VOLUME_STEP))

    async def set_volume_down(self, hash, params):
        return await self._run(self.change_volume((self.volume or 0) - VOLUME_STEP))

    async def _sleep_text(self, text):
        await self.sleep_in(self.minutes_of(text))

    async def set_sleep(self, hash, params):
        return await self._run(self._sleep_text(params.get("minutes", "")))

    async def _add_favorite(self, text):
        await self.add_favorite(await self.station_for(text))

    async def set_add_favorite(self, hash, params):
        return await self._run(self._add_favorite(params["station"]))

    async def set_remove_favorite(self, hash, params):
        found = self.favorite(params.get("favorite", ""))
        if found is None:
            return f"No favorite {params.get('favorite', '')}"
        return await self._run(self.remove_favorite(found))

    async def set_attr_language(self, hash):
        self.lang = await page_language(hash, self._attr_language)

    # --- page -------------------------------------------------------------------

    def status(self):
        return {
            "lang": self.lang,
            "state": self.state,
            "station": self.station,
            "title": self.title,
            "artist": self.artist,
            "volume": self.volume,
            "sleep_until": self.sleep_until,
            "country": self.own_country(),
            "error": None,
            "problem": self.error,
            "favorites": self.favorites,
            "recent": self.recent,
            "speakers": [
                {
                    "name": s.name,
                    "label": s.label,
                    "room": s.room,
                    "problem": s.problem,
                    "on": s.name in self.selected,
                    "volume": bool(s.volume),
                }
                for s in self.speakers.values()
            ],
        }

    async def _full_status(self):
        if not self._lock.locked():
            await self.find_speakers()
        return dumps(self.status())

    async def get_status(self, hash, params):
        return await self._answers.get("status", self._full_status)

    async def get_search(self, hash, params):
        text = str(params.get("text") or "").strip()

        async def search():
            try:
                found, _ = await self.directory.search(text, "")
            except directory.DirectoryError as exc:
                return str(exc)
            return (
                "\n".join(
                    f"{s['name']} ({s['country'] or '-'}): {s['url']}" for s in found
                )
                or "Nothing found"
            )

        return await self._answers.get("search" + text, search, 2.5)

    async def get_stations(self, hash, params):
        try:
            query = decode(params.get("query", ""))
            if not isinstance(query, dict):
                raise ValueError("invalid data")
            offset = int(query.get("offset") or 0)
        except (TypeError, ValueError) as exc:
            return dumps({"error": str(exc)})
        name, tag, country = (
            str(query.get(k) or "") for k in ("name", "tag", "country")
        )
        return await self._answers.get(
            f"stations {name}|{tag}|{country}|{offset}",
            functools.partial(self._stations, name, tag, country, offset),
        )

    async def _stations(self, name, tag, country, offset):
        try:
            found, more = await self.directory.search(name, country, tag, offset)
        except directory.DirectoryError as exc:
            return dumps({"error": str(exc), "code": "directory"})
        self._see(found)
        return dumps({"stations": found, "more": more, "size": directory.PAGE})

    async def get_title(self, hash, params):
        station = self.known_station(params.get("id", ""))
        if station is None:
            return dumps({"title": "", "artist": "", "never": True})

        async def read():
            title = await self.read_title(station)
            return dumps(
                {
                    "title": title[0] if title else "",
                    "artist": title[1] if title else "",
                    "never": title is None,
                }
            )

        return await self._answers.get("title " + station["id"], read)

    async def set_apply(self, hash, params):
        try:
            data = decode(params.get("data", ""))
            if not isinstance(data, dict):
                raise ValueError("invalid data")
        except ValueError as exc:
            return dumps({"error": str(exc)})
        rid = str(data.get("rid") or uuid.uuid4().hex)
        error = None
        async with self._lock:
            try:
                await self.change(data)
            except RadioError as exc:
                error = {"code": exc.code, "text": str(exc), "name": exc.name}
            except (TypeError, ValueError) as exc:
                error = {"code": "", "text": str(exc), "name": ""}
        result = {**self.status(), "problem": error or self.error}
        # the page fetches the result with get reply <rid>
        keep_reply(self._replies, rid, dumps(result))
        return ""

    def _station_of_page(self, data):
        station = self.known_station(str(data.get("id") or ""))
        if station is None:
            raise RadioError("not_found", "Unknown station")
        return station

    async def change(self, data):
        """one change of the page"""
        change = getattr(self, f"change_{data.get('action')}", None)
        if data.get("action") not in CHANGES or change is None:
            raise ValueError("unknown action")
        await change(data)

    async def change_play(self, data):
        station = self._station_of_page(data) if data.get("id") else None
        await self.play(station or await self.station_for(""))

    async def change_heard(self, data):
        """played in the browser"""
        station = self._station_of_page(data)
        self._remember(station)
        await self.save()
        self.create_async_task(self.directory.clicked(station["id"]))

    async def change_stop(self, data):
        await self.stop()

    async def change_step(self, data):
        await self._step(1 if data.get("step") == 1 else -1)

    async def change_loudness(self, data):
        await self.change_volume(int(data.get("volume")))

    async def change_speakers(self, data):
        names = [str(n) for n in data.get("names") or []]
        await self.choose_speakers(names or self.selected)

    async def change_sleep(self, data):
        await self.sleep_in(self.minutes_of(data.get("minutes")))

    async def change_add(self, data):
        await self.add_favorite(self._station_of_page(data))

    async def change_remove(self, data):
        await self.remove_favorite({"id": str(data.get("id"))})

    async def change_order(self, data):
        order = {str(n): i for i, n in enumerate(data.get("ids") or [])}
        self.favorites.sort(key=lambda s: order.get(s["id"], len(order)))
        await self.favorites_changed()

    async def change_country(self, data):
        self.country = directory.clean(data.get("country"), 2).upper()
        await self.save()

    async def change_own(self, data):
        station = valid_station(
            {k: data.get(k) for k in ("name", "url", "logo")} | {"id": ""}
        )
        if station is None:
            raise RadioError("bad_url", "A name and an http(s) address are needed")
        await self.add_favorite(station)

    def get_reply(self, hash, params):
        rid = params.get("rid", "")
        if rid not in self._replies:
            return dumps({"pending": True})
        return self._replies.pop(rid)
