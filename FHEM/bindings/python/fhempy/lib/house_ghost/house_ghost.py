"""House Ghost (Hausgeist): a smart home game.

A ghost hides in one room of the home. Lamps there flicker and the speaker
gives hints. Somebody walks into the room (motion sensor, door contact or a
tap on the phone), the ghost is found and sets a small light task. Solved:
caught, the next ghost hides. A round lasts round_minutes, the best rounds
are kept as high score.

Only lamps are switched, every lamp is back as before after the game (also
after a crash: the states are kept in a file until they are restored).
FHEM sends events of the game devices only while a round runs.
"""

import asyncio
import json
import os
import time

from .. import fhem, generic
from ..core import catalog
from . import game

CATALOG_MAX_AGE = 60
TICK = 1
FLICKER_PAUSE = 0.5
# an event which the game itself caused arrives within that time
OWN_EVENT_TIME = 6
MAX_SCORES = 10
MIN_ROOMS = 2
# seconds the last words and a running flicker may take at the end
END_WAIT = 20


class house_ghost(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.game = None
        self.rooms = {}
        self.speakers = []
        self.snapshot = {}
        self.touched = set()
        self.expected = {}
        self.listening = []
        self.actions = None
        self._worker = None
        self._loop = None
        self._lock = asyncio.Lock()
        self._ending = False
        self.last_error = ""

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_set_config(
            {
                "start": {
                    "args": ["player"],
                    "params": {"player": {"optional": True, "default": ""}},
                    "text": True,
                    "help": "Starts a round. Optional: name of the player or "
                    "team for the high score.",
                },
                "stop": {"help": "Ends the round, every lamp goes back."},
                "here": {
                    "args": ["room"],
                    "text": True,
                    "help": "Somebody is in this room (the phone page uses it "
                    "for rooms without motion sensor). A wrong room costs "
                    f"{game.WRONG_TAP_PENALTY} points.",
                },
                "flicker": {
                    "args": ["room"],
                    "text": True,
                    "help": "Lets the lamps of a room flicker once, to try it.",
                },
                "reset_scores": {"help": "Deletes the high score list."},
            }
        )
        await self.set_get_config(
            {
                "status": {"args": [], "help": "The running round as JSON."},
                "setup": {
                    "args": [],
                    "help": "Rooms, lamps, sensors and speakers the game uses, "
                    "as JSON.",
                },
                "page": {"args": [], "help": "The game page (used by FHEMWEB)."},
            }
        )
        await self.set_attr_config(
            {
                "rooms": {
                    "default": "",
                    "help": "Rooms the ghost may hide in, comma separated. "
                    "Empty: every room with a lamp.",
                },
                "exclude": {
                    "default": "",
                    "help": "Lamps the game never switches, comma separated.",
                },
                "speaker": {
                    "default": "",
                    "help": "Devices which speak the hints (set <device> speak), "
                    "comma separated. Empty: the first speaker found, "
                    "none: no speech, hints only on the page.",
                },
                "round_minutes": {
                    "default": "10",
                    "help": "Length of a round in minutes.",
                },
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language of the ghost and the page, default "
                    "from attr global language.",
                },
            }
        )
        await self.set_icon("scene_scene")
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "state", "ready")
        await fhem.readingsEndUpdate(self.hash, 1)
        self.create_async_task(self.restore_left_over())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        if self.game is not None and self.game.state in ("hunting", "challenge"):
            await self.end_round()
        await super().Undefine(hash)

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        name = json.dumps(self.hash["NAME"]).replace("<", generic._JS_ESCAPED_LT)
        return (
            '<div id="fhempyHouseGhost"></div><script>'
            'jQuery.getScript(FW_root+"/fhempy/house_ghost.js",'
            f"function(){{fhempyHouseGhost({name})}})</script>"
        )

    def get_page(self, hash, params):
        return self.page()

    # --- storage -------------------------------------------------------------

    def path(self, suffix):
        return os.path.join(
            os.getcwd(), ".fhempy", "house_ghost", f"{self.hash['NAME']}{suffix}"
        )

    def _read(self, suffix, default):
        try:
            with open(self.path(suffix), encoding="utf-8") as file:
                return json.load(file)
        except FileNotFoundError:
            return default
        except (OSError, ValueError):
            self.logger.exception(f"Failed to read {self.path(suffix)}")
            return default

    def _write(self, suffix, data):
        path = self.path(suffix)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=1)
        os.replace(tmp, path)

    def _remove(self, suffix):
        try:
            os.remove(self.path(suffix))
        except FileNotFoundError:
            pass

    async def read(self, suffix, default):
        return await asyncio.to_thread(self._read, suffix, default)

    async def write(self, suffix, data):
        await asyncio.to_thread(self._write, suffix, data)

    async def scores(self):
        data = await self.read(".json", {})
        scores = data.get("scores") if isinstance(data, dict) else None
        return scores if isinstance(scores, list) else []

    @staticmethod
    def _decisions():
        """real/technical rooms decided by the user in the module Rooms"""
        result = {}
        folder = os.path.join(os.getcwd(), ".fhempy", "home_organizer")
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            return result
        for name in names:
            if not name.endswith(".json"):
                continue
            try:
                with open(os.path.join(folder, name), encoding="utf-8") as file:
                    decisions = json.load(file).get("decisions", {})
                if isinstance(decisions, dict):
                    result.update({str(k): v for k, v in decisions.items()})
            except (OSError, ValueError, AttributeError):
                continue
        return result

    # --- FHEM ----------------------------------------------------------------

    async def language(self):
        lang = str(getattr(self, "_attr_language", "") or "")
        if not lang:
            cmd = "AttrVal('global', 'language', 'EN')"
            lang = str(await fhem.sendCommandHash(self.hash, cmd))
        return "DE" if lang.strip().upper() == "DE" else "EN"

    def _list_attr(self, name):
        value = str(getattr(self, f"_attr_{name}", "") or "")
        return [v.strip() for v in value.split(",") if v.strip()]

    async def load_setup(self, with_excluded=False):
        """all playable rooms (also the ones switched off by attr rooms),
        with_excluded: also the lamps of attr exclude"""
        devices = await catalog.devices(self.hash, CATALOG_MAX_AGE)
        decisions = await asyncio.to_thread(self._decisions)
        exclude = () if with_excluded else self._list_attr("exclude")
        return game.scan(devices or {}, decisions, exclude)

    def chosen_rooms(self, rooms):
        wanted = self._list_attr("rooms")
        if not wanted:
            return dict(rooms)
        return {r: i for r, i in rooms.items() if r in wanted}

    def chosen_speakers(self, speakers):
        wanted = self._list_attr("speaker")
        if [w.lower() for w in wanted] == ["none"]:
            return []
        if wanted:
            return wanted
        return speakers[:1]

    async def command(self, device, args):
        cmd = f"CommandSet(undef, {fhem.perlString(device + ' ' + args)}) // ''"
        error = await fhem.run_command(self.hash, cmd)
        if error:
            self.logger.warning(f"set {device} {args}: {error}")
        return error

    async def read_lights(self, lamps):
        """{name: {state, level}} now, lamps: [{name, level}]"""
        if not lamps:
            return {}
        parts = []
        for lamp in lamps:
            name = fhem.perlString(lamp["name"])
            level = fhem.perlString(lamp.get("level") or "")
            parts.append(
                f"$r{{{name}}} = {{state => ReadingsVal({name}, 'state', ''), "
                f"level => ({level} ne '' ? ReadingsVal({name}, {level}, '') : '')}}"
                f" if $defs{{{name}}};;"
            )
        cmd = "my %r;; " + " ".join(parts) + " to_json(\\%r)"
        answer = await fhem.sendCommandHash(self.hash, cmd)
        try:
            data = json.loads(answer)
        except (TypeError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    async def speak(self, message):
        await fhem.readingsSingleUpdate(self.hash, "hint", message, 1)
        for speaker in self.chosen_speakers(self.speakers):
            await self.command(speaker, "speak " + message)

    def expect(self, device, on):
        """the game switches device: its next event is not a player"""
        self.touched.add(device)
        self.expected.setdefault(device, []).append((on, time.monotonic()))

    def own_event(self, device, on):
        now = time.monotonic()
        waiting = [
            e for e in self.expected.get(device, []) if now - e[1] < OWN_EVENT_TIME
        ]
        for index, (value, _) in enumerate(waiting):
            if value == on:
                del waiting[: index + 1]
                self.expected[device] = waiting
                return True
        self.expected[device] = waiting
        return False

    async def switch(self, device, on):
        self.expect(device, on)
        await self.command(device, "on" if on else "off")

    async def flicker(self, room):
        info = self.rooms.get(room)
        if not info or not info["lights"]:
            return
        lamp = info["lights"][int(time.time()) % len(info["lights"])]["name"]
        was = self.game.light_on(lamp) if self.game else True
        for on in (not was, was, not was, was):
            await self.switch(lamp, on)
            await asyncio.sleep(FLICKER_PAUSE)

    async def blow_out(self, room):
        for lamp in self.rooms.get(room, {}).get("lights", []):
            await self.switch(lamp["name"], False)

    async def restore(self, snapshot, current=None, touched=None):
        """lamps back to the states before the game. current: {name: on}
        as the game knows it, touched: lamps which were switched meanwhile"""
        if current is None:
            now = await self.read_lights(
                [
                    {"name": n, "level": s.get("level_set", "")}
                    for n, s in snapshot.items()
                ]
            )
            current = {n: game.is_on(v.get("state")) for n, v in now.items()}
        for name, before in snapshot.items():
            was_on = game.is_on(before.get("state"))
            changed = name not in current or current[name] != was_on
            if not changed and not (touched and name in touched and was_on):
                continue
            level_set = before.get("level_set") or ""
            level = game.number(before.get("level"))
            if was_on and level_set and level:
                await self.command(name, f"{level_set} {level:g}")
            else:
                await self.command(name, "on" if was_on else "off")

    async def restore_left_over(self):
        """a round was running while fhempy stopped: lamps back"""
        snapshot = await self.read(".restore.json", None)
        if not isinstance(snapshot, dict) or not snapshot:
            return
        self.logger.info("Restoring the lamps of an interrupted round")
        await self.restore(snapshot)
        await asyncio.to_thread(self._remove, ".restore.json")

    # --- round ---------------------------------------------------------------

    async def set_start(self, hash, params):
        # FHEM gets no answer when the start takes longer than 50 ms, the
        # page shows the error from get status
        self.last_error = await self.start(params)
        return self.last_error

    async def start(self, params):
        async with self._lock:
            if self.game is not None and self.game.state in ("hunting", "challenge"):
                return "A round is running, set stop first"
            all_rooms, self.speakers = await self.load_setup()
            rooms = self.chosen_rooms(all_rooms)
            if len(rooms) < MIN_ROOMS:
                return (
                    f"The ghost needs at least {MIN_ROOMS} rooms with a lamp, "
                    f"found: {', '.join(rooms) or 'none'}. Rooms come from attr "
                    "room of the lamps."
                )
            try:
                minutes = max(1, min(60, int(float(self._attr_round_minutes))))
            except (TypeError, ValueError):
                minutes = 10
            self.rooms = rooms
            lamps = [lamp for info in rooms.values() for lamp in info["lights"]]
            states = await self.read_lights(lamps)
            self.snapshot = {
                lamp["name"]: {
                    "state": states.get(lamp["name"], {}).get("state", ""),
                    "level": states.get(lamp["name"], {}).get("level", ""),
                    "level_set": lamp["level"],
                }
                for lamp in lamps
                if lamp["name"] in states
            }
            await self.write(".restore.json", self.snapshot)
            self.touched = set()
            self.expected = {}
            lang = await self.language()
            self.game = game.Game(rooms, lang, minutes, str(params.get("player") or ""))
            scores = await self.scores()
            if scores:
                self.game.best = max(int(s.get("points", 0)) for s in scores)
            for name, state in self.snapshot.items():
                self.game.lights[name] = game.is_on(state["state"])
            await self.listen(rooms)
            self.actions = asyncio.Queue()
            self._worker = self.create_async_task(self.run_actions())
            await self.handle(self.game.start(time.monotonic()))
            self._loop = self.create_async_task(self.run_loop())
            await self.update_readings()
            return ""

    async def set_stop(self, hash, params):
        if self.game is None or self.game.state not in ("hunting", "challenge"):
            return "No round is running"
        await self.end_round(say="stopped")
        return ""

    async def set_here(self, hash, params):
        if self.game is None:
            return "No round is running"
        room = str(params.get("room", "")).strip()
        if room not in self.game.rooms:
            return f"Unknown room {room}"
        await self.handle(self.game.presence(room, time.monotonic(), tapped=True))
        return ""

    async def set_flicker(self, hash, params):
        room = str(params.get("room", "")).strip()
        if self.game is not None and self.game.state in ("hunting", "challenge"):
            return "Not during a round"
        self.rooms, self.speakers = await self.load_setup()
        if room not in self.rooms:
            return f"No lamp found in room {room}"
        lamps = self.rooms[room]["lights"]
        states = await self.read_lights(lamps[:1])
        on = game.is_on(states.get(lamps[0]["name"], {}).get("state"))
        for value in (not on, on, not on, on):
            await self.command(lamps[0]["name"], "on" if value else "off")
            await asyncio.sleep(FLICKER_PAUSE)
        return ""

    async def set_reset_scores(self, hash, params):
        await self.write(".json", {"scores": []})
        await fhem.readingsSingleUpdate(self.hash, "highscore", 0, 1)
        return ""

    async def listen(self, rooms):
        devices = []
        for info in rooms.values():
            devices += [lamp["name"] for lamp in info["lights"]]
            devices += info["motion"] + info["contacts"]
        self.listening = sorted(set(devices))
        for device in self.listening:
            fhem.register_event_listener(device, self.handle_event)
        await fhem.setEventDevices(self.hash, self.listening)

    async def stop_listening(self):
        for device in self.listening:
            fhem.unregister_event_listener(device, self.handle_event)
        self.listening = []
        try:
            await fhem.setEventDevices(self.hash, [])
        except Exception:  # noqa: BLE001 - FHEM may be gone on shutdown
            self.logger.debug("setEventDevices failed", exc_info=True)

    async def handle_event(self, device, reading, value):
        if self.game is None or self.game.state not in ("hunting", "challenge"):
            return
        now = time.monotonic()
        lamps = {
            lamp["name"] for info in self.rooms.values() for lamp in info["lights"]
        }
        if device in lamps:
            if reading != "state":
                return
            on = game.is_on(value)
            self.touched.add(device)
            if self.own_event(device, on):
                self.game.lights[device] = on
                return
            await self.handle(self.game.light(device, value, now))
        else:
            await self.handle(self.game.sensor(device, reading, value, now))

    async def run_loop(self):
        while self.game is not None and self.game.state in ("hunting", "challenge"):
            await asyncio.sleep(TICK)
            if self.game is None:
                return
            await self.handle(self.game.tick(time.monotonic()))

    async def handle(self, actions):
        """says and switches in order, the game goes on meanwhile"""
        changed = False
        for action in actions:
            if action[0] == "end":
                self.create_async_task(self.finish_round(action[1]))
            else:
                changed = True
                if self.actions is not None:
                    self.actions.put_nowait(action)
        if changed:
            await self.update_readings()

    async def run_actions(self):
        queue = self.actions
        while True:
            kind, value = await queue.get()
            try:
                if kind == "say":
                    await self.speak(value)
                elif kind == "flicker":
                    if self.game is not None and self.game.state == "hunting":
                        await self.flicker(value)
                elif kind == "blow_out":
                    await self.blow_out(value)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - one action must not end the game
                self.logger.exception(f"Game action {kind} failed")
            finally:
                queue.task_done()

    async def finish_round(self, result):
        """time is up: high score, lamps back"""
        scores = await self.scores()
        result = dict(result, date=time.strftime("%Y-%m-%d %H:%M"))
        scores.append(result)
        scores.sort(key=lambda s: (-int(s.get("points", 0)), s.get("date", "")))
        await self.write(".json", {"scores": scores[:MAX_SCORES]})
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdate(self.hash, "last_points", result["points"])
        await fhem.readingsBulkUpdate(self.hash, "last_ghosts", result["ghosts"])
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "highscore", scores[0].get("points", 0)
        )
        await fhem.readingsEndUpdate(self.hash, 1)
        await self.end_round()

    async def end_round(self, say=None):
        """round over: last words, then every lamp back as before"""
        if self._ending:
            return
        self._ending = True
        try:
            await self._end_round(say)
        finally:
            self._ending = False

    async def _end_round(self, say):
        if self.game is not None:
            if self.game.state in ("hunting", "challenge"):
                self.game.state = "over"
                self.game.challenge = None
            if say:
                self.game.log.append(game.text(self.game.lang, say))
        loop = self._loop
        if loop is not None and loop is not asyncio.current_task():
            loop.cancel()
        self._loop = None
        await self.stop_listening()
        queue = self.actions
        if queue is not None:
            # no more flickering or blowing out, only the last words
            words = []
            while not queue.empty():
                action = queue.get_nowait()
                queue.task_done()
                if action[0] == "say":
                    words.append(action)
            if say:
                words.append(("say", game.text(self.game.lang, say)))
            for action in words:
                queue.put_nowait(action)
            try:
                await asyncio.wait_for(queue.join(), END_WAIT)
            except TimeoutError:
                self.logger.warning("Last game actions took too long")
        current = dict(self.game.lights) if self.game is not None else None
        await self.restore(self.snapshot, current, self.touched)
        await asyncio.to_thread(self._remove, ".restore.json")
        self.snapshot = {}
        worker = self._worker
        if worker is not None and worker is not asyncio.current_task():
            worker.cancel()
        self._worker = None
        self.actions = None
        await self.update_readings()

    async def update_readings(self):
        g = self.game
        state = "ready" if g is None or g.state in ("idle", "over") else g.state
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        if g is not None:
            await fhem.readingsBulkUpdateIfChanged(self.hash, "ghosts", g.ghosts)
            await fhem.readingsBulkUpdateIfChanged(self.hash, "points", g.points)
        await fhem.readingsEndUpdate(self.hash, 1)

    # --- page ----------------------------------------------------------------

    async def get_status(self, hash, params):
        if self.game is None:
            data = {"state": "idle"}
        else:
            data = self.game.status(time.monotonic())
        data["lang"] = await self.language()
        data["scores"] = await self.scores()
        data["error"] = self.last_error
        return json.dumps(data, ensure_ascii=False)

    async def get_setup(self, hash, params):
        rooms, speakers = await self.load_setup(with_excluded=True)
        chosen = self.chosen_rooms(rooms)
        data = {
            "lang": await self.language(),
            "minutes": str(self._attr_round_minutes),
            "speakers": speakers,
            "speaker": self.chosen_speakers(speakers),
            "speaker_attr": str(getattr(self, "_attr_speaker", "") or ""),
            "exclude": self._list_attr("exclude"),
            "min_rooms": MIN_ROOMS,
            "rooms": [
                {
                    "name": room,
                    "on": room in chosen,
                    "lights": [
                        {"name": lamp["name"], "label": lamp["label"]}
                        for lamp in info["lights"]
                    ],
                    "motion": len(info["motion"]),
                    "contacts": len(info["contacts"]),
                    "media": len(info["media"]),
                }
                for room, info in sorted(rooms.items(), key=lambda r: r[0].lower())
            ],
        }
        return json.dumps(data, ensure_ascii=False)
