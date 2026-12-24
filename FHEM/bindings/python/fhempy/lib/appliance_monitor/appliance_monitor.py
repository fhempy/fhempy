"""Washing machine, dryer or dishwasher behind a metering plug: learns its
programs from the power and tells what runs, how long it still takes and
when it is done (within 30 seconds). See learn.py for the learning and
README.md for the user side.

    define Waschmaschine fhempy appliance_monitor Plug_basement washer
"""

import asyncio
import datetime
import html
import json
import os
import time

from .. import fhem, generic
from ..core import notify
from . import learn

# readings of metering plugs with the power in W, the first one found is used
POWER_READINGS = (
    "power",
    "cur_power",
    "current_power",
    "currentPower",
    "actPower",
    "ENERGY_Power",
    "active_power",
    "load_power",
)
# a done appliance turns back to off after this
DONE_HOURS = 12
# optimizing runs this long after a program ended and every night at 3 am
OPTIMIZE_AFTER_RUN = 10 * 60
OPTIMIZE_HOUR = 3
# the optimizer stops with the best parameters so far after this
OPTIMIZE_SECONDS = 10 * 60
# the running program is saved this often (minutes), so a restart of fhempy
# continues it
SAVE_MINUTES = 5
# longest name of a program
NAME_LENGTH = 40
# readings of the "done by" device which mean somebody is at the appliance
DONE_BY_ACTIVE = ("motion", "occupancy", "presence", "occupied")
DONE_BY_ACTIVE_VALUES = ("on", "motion", "detected", "true", "1", "yes", "open")
DONE_BY_QUIET = (
    "battery",
    "batteryPercent",
    "battery_low",
    "voltage",
    "rssi",
    "linkquality",
    "temperature",
    "humidity",
    "illuminance",
    "lux",
    "brightness",
    "last_seen",
    "update_state",
)
NAMES = {
    "de": {
        "washer": "Waschmaschine",
        "dryer": "Trockner",
        "dishwasher": "Spülmaschine",
    },
    "en": {"washer": "Washing machine", "dryer": "Dryer", "dishwasher": "Dishwasher"},
}
DATA_VERSION = 1


def data_path(name):
    return os.path.join(os.getcwd(), ".fhempy", "appliance_monitor", f"{name}.json")


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, separators=(",", ":"))
    os.replace(temp, path)


def done_by_triggers(reading, value):
    """an event of the "done by" device which means somebody is at the
    appliance: motion detected, the door opened or closed, a button"""
    if reading in DONE_BY_QUIET or reading.startswith("."):
        return False
    if reading in DONE_BY_ACTIVE:
        return str(value).strip().lower() in DONE_BY_ACTIVE_VALUES
    return True


def number(value):
    try:
        return float(str(value).split()[0])
    except (ValueError, IndexError):
        return None


def clock(timestamp):
    return datetime.datetime.fromtimestamp(timestamp).strftime("%H:%M")


def stamp(timestamp):
    return datetime.datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")


class appliance_monitor(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.plug = ""
        self.lang = "en"
        self.watch = learn.ApplianceWatch()
        self.names = {}
        self.stats = {}
        self.state = "off"
        self.done_at = None
        self._done_by_seen = 0
        self._listening = []
        self._wake = asyncio.Event()
        self._timer = None
        self._expiry = None
        self._soon = None
        self._optimizing = False
        self._power_reading = None
        self._last_save_minute = -1
        self._loaded = False

    @staticmethod
    def validate_define(args, argsh):
        if len(args) < 4 or (len(args) > 4 and args[4] not in learn.APPLIANCES):
            return (
                "Usage: define <name> fhempy appliance_monitor <plug> "
                "[washer|dryer|dishwasher]"
            )
        return None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self.hash = hash
        usage = self.validate_define(args, argsh)
        if usage:
            return usage
        self.plug = args[3]
        self._def_type = args[4] if len(args) > 4 else ""
        language = await fhem.AttrVal("global", "language", "EN")
        self.lang = "de" if str(language).lower() == "de" else "en"

        await self.set_attr_config(
            {
                "type": {
                    "default": "",
                    "options": "washer,dryer,dishwasher",
                    "help": "washer, dryer or dishwasher. Empty: from the "
                    "definition or the names of the device and the plug. Only "
                    "used until programs are learned (pauses of a washer, a "
                    "dryer has none).",
                },
                "power_reading": {
                    "default": "",
                    "help": "Reading of the plug with the power in W. Empty: "
                    "found automatically (power, cur_power, ENERGY_Power, ...).",
                },
                "done_by": {
                    "default": "",
                    "help": "Device which says the appliance was emptied: a "
                    "door contact, a motion sensor or a button next to it. "
                    "Its events set a done appliance to off and remove the "
                    "notification.",
                },
                "notifications": {
                    "default": "on",
                    "options": "on,off",
                    "help": "Tell in the notification center (and on the "
                    "phones with push) when the program is done.",
                },
            }
        )
        await self.set_set_config(self.set_config())
        await self.set_get_config(
            {
                "programs": {"help": "Learned programs with runs and length."},
                "accuracy": {
                    "help": "How well the time left was predicted, before and "
                    "after the last optimization."
                },
            }
        )
        await self.set_icon(self.icon())
        await self.load()
        self._power_reading = await self.find_power_reading()
        await self.register_events()
        await self.update_readings(force=True)
        self.create_async_task(self.nightly, restart=True)
        self.arm_expiry()
        if not self.stats and len(learn.usable_runs(self.watch.runs)) >= 4:
            self.optimize_soon(60)

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await self.unregister_events()
        if self._loaded:
            await self.save()
        await super().Undefine(hash)

    # FHEM FUNCTION
    @classmethod
    async def Delete(cls, hash):
        """the device is gone for good: its learned programs too"""
        path = data_path(hash["NAME"])
        for name in (path, path + ".tmp"):
            try:
                os.remove(name)
            except OSError:
                pass

    # --- setup ---

    def what(self):
        value = getattr(self, "_attr_type", "") or self._def_type
        if value in learn.APPLIANCES:
            return value
        return learn.appliance_guess(f"{self.hash['NAME']} {self.plug}")

    def icon(self):
        return {"dryer": "scene_dryer", "dishwasher": "scene_dishwasher"}.get(
            self.what(), "scene_washing_machine"
        )

    async def label(self):
        """name for texts: alias or what it is"""
        alias = await fhem.AttrVal(self.hash["NAME"], "alias", "")
        if alias:
            return alias
        return NAMES[self.lang].get(self.what() or "", self.hash["NAME"])

    def set_config(self):
        options = ",".join(str(p) for p in sorted(learn.programs(self.watch.runs)))
        return {
            "seen": {
                "help": "The appliance was emptied: state off, the "
                "notification is gone."
            },
            "optimize": {
                "help": "Optimize the learning now (it runs by itself after "
                "every program and every night)."
            },
            "program_name": {
                "args": ["program", "name"],
                "text": True,
                "params": {"program": {"format": "int"}},
                "options": options,
                "help": "Name of a learned program, e.g. program_name 2 Cotton 60.",
            },
            "forget_program": {
                "args": ["program"],
                "params": {"program": {"format": "int"}},
                "options": options,
                "help": "Forget all runs of a learned program (e.g. a wrong "
                "one), it is learned anew.",
            },
        }

    async def find_power_reading(self):
        wanted = getattr(self, "_attr_power_reading", "")
        if wanted:
            return wanted
        for name in POWER_READINGS:
            value = await fhem.ReadingsVal(self.plug, name, "")
            if value not in ("", None) and number(value) is not None:
                return name
        return None

    def done_by(self):
        return (getattr(self, "_attr_done_by", "") or "").strip()

    async def set_attr_type(self, hash):
        if not self._loaded:
            return
        self.watch.what = self.what()
        await self.set_icon(self.icon())
        await self.update_readings(force=True)

    async def set_attr_power_reading(self, hash):
        if not self._loaded:
            return
        self._power_reading = await self.find_power_reading()

    async def set_attr_done_by(self, hash):
        if not self._loaded:
            return
        await self.register_events()
        await self.update_readings(force=True)

    async def register_events(self):
        await self.unregister_events()
        names = [n for n in (self.plug, self.done_by()) if n]
        for name in names:
            fhem.register_event_listener(name, self.handle_event)
        self._listening = names
        await fhem.setEventDevices(self.hash, names)

    async def unregister_events(self):
        for name in self._listening:
            fhem.unregister_event_listener(name, self.handle_event)
        self._listening = []

    # --- learned data ---

    async def load(self):
        data = await asyncio.to_thread(_read_json, data_path(self.hash["NAME"]))
        if data is None:
            data = await self.import_from_dashboard() or {}
        runs = [r for r in data.get("runs") or [] if isinstance(r, dict)]
        self.watch = learn.ApplianceWatch(self.what(), runs, data.get("params"))
        self.names = {str(k): str(v) for k, v in (data.get("names") or {}).items() if v}
        self.stats = data.get("stats") or {}
        state = data.get("state") or {}
        self.done_at = state.get("done_at")
        self.state = "done" if self.done_at else "off"
        snap = state.get("running")
        if snap and self.watch.resume(snap):
            self.state = "running"
            self.logger.info("continues the running program")
            self.arm_timer()
        self._loaded = True
        await self.set_set_config(self.set_config())

    def data(self):
        return {
            "version": DATA_VERSION,
            "plug": self.plug,
            "runs": self.watch.runs,
            "names": self.names,
            "params": self.watch.params,
            "stats": self.stats,
            "state": {"done_at": self.done_at, "running": self.watch.snapshot()},
        }

    async def save(self):
        # a copy: the loop goes on while the thread writes
        data = json.loads(json.dumps(self.data()))
        try:
            await asyncio.to_thread(_write_json, data_path(self.hash["NAME"]), data)
        except OSError as exc:
            self.logger.error(f"Failed to save the learned programs: {exc}")

    async def import_from_dashboard(self):
        """programs the dashboard learned for this plug before this module
        existed"""
        result = await fhem.sendCommandHash(
            self.hash,
            "join(',', grep { ($defs{$_}{FHEMPYTYPE} // '') eq 'dashboard' }"
            " sort keys %defs)",
        )
        if not isinstance(result, str) or result.startswith("Exception"):
            return None
        for dashboard in [d for d in result.split(",") if d]:
            raw = await fhem.ReadingsVal(dashboard, ".appliances", "")
            try:
                old = json.loads(raw) if raw else {}
            except ValueError:
                continue
            runs = (
                (old.get("runs") or {}).get(self.plug)
                if isinstance(old, dict)
                else None
            )
            if not runs:
                continue
            runs = [dict(r) for r in runs if isinstance(r, dict)]
            for run in runs:
                run.pop("program", None)
            for run in runs:
                if len(run.get("bins") or []) >= 3:
                    run["program"] = learn.assign_program(
                        runs, run, learn.DEFAULT_PARAMS
                    )
            done_by = learn_done_by(
                await fhem.AttrVal(dashboard, "appliance_done_by", ""), self.plug
            )
            if done_by and not self.done_by():
                await fhem.CommandAttr(
                    self.hash, f"{self.hash['NAME']} done_by {done_by}"
                )
            self.logger.info(f"took over {len(runs)} learned programs from {dashboard}")
            return {"runs": runs}
        return None

    # --- the power of the plug ---

    async def handle_event(self, device, reading, value):
        if device == self.done_by() and device != self.plug:
            await self.done_by_event(reading, value)
            return
        if device != self.plug:
            return
        if self._power_reading is None and reading in POWER_READINGS:
            self._power_reading = reading
        if reading != self._power_reading:
            return
        await self.feed(number(value), time.time())

    async def feed(self, power, now):
        watch = self.watch
        minutes = len(watch.bins)
        result = watch.feed(power, now)
        await self.handle_result(result)
        if watch.running and len(watch.bins) != minutes:
            if len(watch.bins) // SAVE_MINUTES != self._last_save_minute:
                self._last_save_minute = len(watch.bins) // SAVE_MINUTES
                await self.save()
        await self.update_readings()
        self.arm_timer()

    def arm_timer(self):
        """done is "no power for a while", which sends no event: one task
        sleeps until the watch has something to tell"""
        self._wake.set()
        if self._timer is None or self._timer.done():
            self._timer = self.create_async_task(self.watch_timer())

    async def watch_timer(self):
        while True:
            at = self.watch.next_check()
            self._wake.clear()
            if at is None:
                await self._wake.wait()
                continue
            timeout = max(0.0, at - time.time()) + 0.1
            try:
                await asyncio.wait_for(self._wake.wait(), timeout)
            except TimeoutError:
                await self.handle_result(self.watch.tick(time.time()))
                await self.update_readings()

    async def handle_result(self, result):
        if result is None:
            return
        if result in ("start", "resume"):
            self.done_at = None
            self.state = "running"
            self.arm_expiry()
            await notify.withdraw(self.hash, "done")
            if result == "resume":
                self.logger.info("power is back: it was a pause, not the end")
            await self.save()
            return
        if result == "short":
            # e.g. a dishwasher pumping out after drying: may extend the run
            await self.save()
            return
        # done
        run = self.watch.profile
        self.state = "done"
        self.done_at = time.time()
        if self._done_by_seen >= (self.watch.ended or 0):
            # the door opened before the end was sure: nothing to tell
            self.logger.info("done, already emptied")
            self.state = "off"
            self.done_at = None
            self.watch.keep_end()
        else:
            await self.publish_done(run)
        self.arm_expiry()
        await self.set_set_config(self.set_config())
        await self.save()
        await self.update_run_readings()
        self.optimize_soon(OPTIMIZE_AFTER_RUN)

    async def publish_done(self, run):
        if getattr(self, "_attr_notifications", "on") == "off":
            return
        label = await self.label()
        minutes = round(self.watch.seconds / 60)
        program = self.program_name(run.get("program") if run else None)
        await notify.publish(
            self.hash,
            "done",
            {"DE": f"{label} ist fertig", "EN": f"{label} is done"},
            message={
                "DE": f"{program}, {minutes} min",
                "EN": f"{program}, {minutes} min",
            },
            revision=str(int(self.done_at)),
            actions=[
                notify.action(
                    {"DE": "Ausgeräumt", "EN": "Emptied"},
                    f"set {self.hash['NAME']} seen",
                )
            ],
        )

    async def done_by_event(self, reading, value):
        if not done_by_triggers(reading, value):
            return
        self._done_by_seen = time.time()
        if self.state == "done":
            self.logger.info(f"emptied ({self.done_by()})")
            await self.set_seen(self.hash, {})

    def arm_expiry(self):
        if self._expiry is not None and not self._expiry.done():
            if self._expiry is not asyncio.current_task():
                self._expiry.cancel()
        if self.done_at is None:
            return

        async def later():
            await asyncio.sleep(
                max(0.0, self.done_at + DONE_HOURS * 3600 - time.time()) + 1
            )
            if self.state == "done":
                await self.set_seen(self.hash, {})

        self._expiry = self.create_async_task(later())

    # --- readings ---

    def program_name(self, program):
        if not program:
            return "-"
        name = self.names.get(str(program))
        if name:
            return name
        return f"Programm {program}" if self.lang == "de" else f"Program {program}"

    def status(self, now=None):
        """what the dashboard and the readings show"""
        now = time.time() if now is None else now
        watch = self.watch
        status = {
            "what": self.what() or "",
            "state": self.state,
            "by": self.done_by(),
            "typical": learn.typical_seconds(
                [r["seconds"] for r in watch.runs[-learn.APPLIANCE_KEEP :]]
            ),
        }
        if watch.running:
            status["state"] = "paused" if watch.idle_since is not None else "running"
            status["since"] = int(watch.start)
            if watch.idle_since is not None:
                status["idle"] = int(watch.idle_since)
            guess = watch.predict(now)
            if guess is not None:
                status["end"] = guess["end"]
                status["like"] = guess["like"]
                status["program"] = guess["program"]
            elif learn.usable_runs(watch.runs):
                # programs are learned, but none is like this one
                status["typical"] = None
                status["new"] = True
        elif self.state == "done" and self.done_at:
            status["at"] = int(self.done_at)
            if watch.profile:
                status["program"] = watch.profile.get("program")
        if status.get("program"):
            status["program_name"] = self.program_name(status["program"])
        # the learned programs, the dashboard names them (set program_name)
        status["programs"] = [
            {
                "program": program,
                "name": self.names.get(str(program), ""),
                "runs": entry["runs"],
                "minutes": round((entry["seconds"] or 0) / 60),
            }
            for program, entry in sorted(learn.programs(watch.runs).items())
        ]
        return status

    async def update_readings(self, force=False, now=None):
        now = time.time() if now is None else now
        status = self.status(now)
        readings = {"state": status["state"]}
        if status["state"] in ("running", "paused"):
            program = status.get("program")
            if program:
                readings["program"] = self.program_name(program)
            elif status.get("new"):
                readings["program"] = "neu" if self.lang == "de" else "new"
            else:
                readings["program"] = "-"
            readings["started"] = clock(status["since"])
            if "end" in status:
                left = max(0, status["end"] - now)
                readings["remaining"] = int(round(left / 60))
                readings["end_time"] = clock(status["end"])
                total = max(1, status["end"] - status["since"])
                readings["progress"] = min(
                    99, int(100 * (now - status["since"]) / total)
                )
            else:
                readings["remaining"] = "-"
                readings["end_time"] = "-"
                readings["progress"] = "-"
        else:
            readings["remaining"] = 0
            readings["end_time"] = "-"
            readings["progress"] = 0 if status["state"] == "off" else 100
        found = learn.programs(self.watch.runs)
        readings["programs"] = len(found)
        readings["runs"] = len(learn.usable_runs(self.watch.runs))
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for name, value in readings.items():
                await fhem.readingsBulkUpdateIfChanged(self.hash, name, value)
            if force or getattr(self, "_last_status", None) != status:
                self._last_status = status
                await fhem.readingsBulkUpdate(
                    self.hash, ".status", json.dumps(status, separators=(",", ":")), 1
                )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_run_readings(self):
        run = self.watch.profile
        if not run:
            return
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdate(
                self.hash, "last_program", self.program_name(run.get("program"))
            )
            await fhem.readingsBulkUpdate(
                self.hash, "last_duration", int(round(run["seconds"] / 60))
            )
            await fhem.readingsBulkUpdate(
                self.hash, "last_end", stamp(run["start"] + run["seconds"])
            )
            error = learn.guess_error(run)
            if error is not None:
                await fhem.readingsBulkUpdate(self.hash, "last_error", round(error, 1))
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    # --- getting better ---

    def optimize_soon(self, seconds):
        if self._soon is not None and not self._soon.done():
            self._soon.cancel()

        async def later():
            await asyncio.sleep(seconds)
            await self.optimize()

        self._soon = self.create_async_task(later())

    async def nightly(self):
        while True:
            now = datetime.datetime.now()
            # spread over a few minutes, several appliances don't optimize
            # at the same time
            minute = sum(map(ord, self.hash["NAME"])) % 50
            at = now.replace(hour=OPTIMIZE_HOUR, minute=minute, second=0, microsecond=0)
            if at <= now:
                at += datetime.timedelta(days=1)
            await asyncio.sleep((at - now).total_seconds())
            if not self.nightly_needed():
                self.logger.debug("no new programs, nightly optimization skipped")
                continue
            await self.optimize()

    def nightly_needed(self):
        """nothing new since the last optimization (it ran after the last
        program already): the result would be the same, it only cost
        minutes of full CPU on a Raspberry Pi"""
        return self.stats.get("learned") != self.learned_key()

    def learned_key(self):
        """changes with every learned, forgotten or renumbered program"""
        usable = learn.usable_runs(self.watch.runs)
        return [
            len(usable),
            sum(int(run.get("start") or 0) for run in usable),
            sum(int(run.get("program") or 0) for run in usable),
        ]

    async def optimize(self):
        """replays the learned runs with many parameter sets, keeps the best"""
        if self._optimizing:
            return "optimizing already"
        runs = json.loads(json.dumps(self.watch.runs))
        learned = self.learned_key()
        if len(learn.usable_runs(runs)) < 4:
            return "at least 4 learned programs needed"
        self._optimizing = True
        try:
            result = await asyncio.to_thread(
                learn.optimize,
                runs,
                self.watch.params,
                self.what(),
                time.monotonic() + OPTIMIZE_SECONDS,
            )
        finally:
            self._optimizing = False
        if result is None:
            return "at least 4 learned programs needed"
        before = dict(self.watch.params)
        self.watch.set_params(result["params"])
        self.stats = {
            "at": int(time.time()),
            "runs": result["runs"],
            "mae": result["details"]["mae"],
            "false_ends": result["details"]["false_ends"],
            "cost": result["cost"],
            "before": result["before"],
            "default": result["default"],
            "learned": learned,
        }
        if before != self.watch.params:
            self.logger.info(
                f"learning optimized with {result['runs']} programs: error "
                f"{result['before']} -> {result['cost']}, {self.watch.params}"
            )
        await self.save()
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdate(
                self.hash, "accuracy", result["details"]["mae"]
            )
            await fhem.readingsBulkUpdate(
                self.hash, "optimized", stamp(self.stats["at"])
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
        await self.update_readings(force=True)
        return None

    # --- set and get ---

    async def set_seen(self, hash, params):
        self.watch.keep_end()
        self.done_at = None
        if self.state == "done":
            self.state = "off"
        self.arm_expiry()
        await notify.withdraw(self.hash, "done")
        await self.save()
        await self.update_readings()
        return ""

    async def set_optimize(self, hash, params):
        self.create_async_task(self.optimize())
        return ""

    async def set_program_name(self, hash, params):
        program = str(params["program"])
        if int(program) not in learn.programs(self.watch.runs):
            return f"No learned program {program}"
        name = " ".join(str(params.get("name") or "").split())[:NAME_LENGTH]
        if name:
            self.names[program] = name
        else:
            self.names.pop(program, None)
        await self.save()
        await self.update_readings(force=True)
        return ""

    async def set_forget_program(self, hash, params):
        program = int(params["program"])
        runs = self.watch.runs
        before = len(runs)
        runs[:] = [r for r in runs if r.get("program") != program]
        if len(runs) == before:
            return f"No learned program {program}"
        self.names.pop(str(program), None)
        self.watch.set_params(self.watch.params)
        await self.set_set_config(self.set_config())
        await self.save()
        await self.update_readings(force=True)
        return ""

    async def get_programs(self, hash, params):
        found = learn.programs(self.watch.runs)
        if not found:
            return "No program learned yet."
        lines = []
        for program, entry in sorted(found.items()):
            lines.append(
                f"{program}: {self.program_name(program)}, {entry['runs']} runs, "
                f"about {round((entry['seconds'] or 0) / 60)} min, last "
                f"{stamp(entry['last'])}"
            )
        return "\n".join(lines)

    async def get_accuracy(self, hash, params):
        if not self.stats:
            return (
                "Not optimized yet, needs at least 4 learned programs "
                f"({len(learn.usable_runs(self.watch.runs))} so far)."
            )
        lines = [
            f"Optimized {stamp(self.stats['at'])} with {self.stats['runs']} programs.",
            f"Time left is off by {self.stats['mae']} min on average "
            "(replayed, each program only from the ones before it).",
            f"Error score: {self.stats['cost']} (before {self.stats['before']}, "
            f"without optimizing {self.stats['default']}).",
            f"Pauses taken for the end: {self.stats['false_ends']}.",
            f"Parameters: {json.dumps(self.watch.params)}",
        ]
        errors = [learn.guess_error(r) for r in self.watch.runs[-10:]]
        errors = [e for e in errors if e is not None]
        if errors:
            lines.append(
                f"Live, last {len(errors)} programs: off by "
                f"{round(sum(errors) / len(errors), 1)} min on average."
            )
        return "\n".join(lines)

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.programs_table() + str(detail or "")

    def programs_table(self):
        """learned programs on the detail page, each with a name field which
        runs set program_name"""
        de = self.lang == "de"
        found = learn.programs(self.watch.runs)
        title = "Gelernte Programme" if de else "Learned programs"
        if not found:
            text = (
                "Noch nichts gelernt: einfach ein Programm laufen lassen."
                if de
                else "Nothing learned yet: just run a program."
            )
            return (
                f'<div class="makeTable wide"><span class="mkTitle">{title}</span>'
                f'<table class="block wide"><tr><td>{text}</td></tr></table></div>'
            )
        save = "Speichern" if de else "Save"
        rows = []
        for program, entry in sorted(found.items()):
            name = html.escape(self.names.get(str(program), ""), quote=True)
            empty = html.escape(
                f"Programm {program}" if de else f"Program {program}", quote=True
            )
            rows.append(
                f'<tr><td>{program}</td><td><form class="apmName" '
                f'data-program="{program}" style="margin:0">'
                f'<input type="text" value="{name}" placeholder="{empty}" '
                f'maxlength="{NAME_LENGTH}" size="20"> <input type="submit" value="{save}">'
                f"</form></td><td>{entry['runs']}×</td>"
                f"<td>~{round((entry['seconds'] or 0) / 60)} min</td></tr>"
            )
        device = json.dumps(self.hash["NAME"])
        script = (
            "<script>(function(){var dev=" + device + ";"
            "document.querySelectorAll('form.apmName').forEach(function(f){"
            "f.addEventListener('submit',function(e){e.preventDefault();"
            "var v=f.querySelector('input[type=text]').value"
            ".replace(/[\\r\\n]+/g,' ').trim().replace(/;/g,';;');"
            "var c='set '+dev+' program_name '+f.dataset.program+(v?' '+v:'');"
            "FW_cmd(FW_root+'?cmd='+encodeURIComponent(c)+'&XHR=1',"
            "function(r){if(r)FW_okDialog(r);});});});})();</script>"
        )
        return (
            f'<div class="makeTable wide"><span class="mkTitle">{title}</span>'
            f'<table class="block wide">{"".join(rows)}</table></div>{script}'
        )


def learn_done_by(value, plug):
    """the "done by" device of plug in the dashboard attribute
    appliance_done_by 'Plug_A:Door,Plug_B:Motion'"""
    for entry in str(value or "").replace(",", " ").split():
        name, _, device = entry.partition(":")
        if name == plug and device:
            return device
    return ""
