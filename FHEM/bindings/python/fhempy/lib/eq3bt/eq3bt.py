import asyncio
import time
import json
import datetime
from enum import IntEnum

from .. import fhem, generic, utils
from . import eq3btsmart as eq3
from .structures import HOUR_24_PLACEHOLDER as END_OF_DAY, NAME_TO_DAY as DAY_MAP

# notifications within this time are written to FHEM together
NOTIFY_DELAY = 1


class Mode(IntEnum):
    """Thermostat modes."""

    Unknown = -1
    Closed = 0
    Open = 1
    Auto = 2
    Manual = 3
    Away = 4
    Boost = 5


class eq3bt(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._last_update = 0
        self._mac = None
        self._pin = "0000"
        self.thermostat = None
        self._errors = utils.ErrorLogger(logger)
        self.notification_lock = asyncio.Lock()
        self._notify_task = None
        # readings as written last time, per group (status, id, schedule)
        self._written = {}
        # valve position and consumption, read from FHEM once
        self._consumption = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        attr_list = {
            "keep_connected": {
                "default": "on",
                "format": "str",
                "options": "on,off",
                "help": "On...keeps bluetooth low energy connection active which makes commands to be executed immediately",
            },
            "max_retries": {
                "default": 5,
                "format": "int",
                "help": "Maximum retries for connection setup, default=5.",
            },
        }
        await self.set_attr_config(attr_list)

        set_list_conf = {
            "on": {},
            "off": {},
            "desiredTemperature": {
                "args": ["target_temp"],
                "options": "slider,4.5,0.5,30,1",
            },
            "updateStatus": {},
            "boost": {
                "args": ["target_state"],
                "options": "on,off",
                "help": "Activate boost for 300s",
            },
            "mode": {"args": ["target_mode"], "options": "manual,automatic"},
            "eco": {},
            "comfort": {},
            "childlock": {"args": ["target_state"], "options": "on,off"},
            "resetConsumption": {
                "args": ["cons_var"],
                "options": "all,consumption,consumptionToday,consumptionYesterday",
            },
            "temperatureOffset": {
                "args": ["offset"],
                "params": {"offset": {"format": "float"}},
                "options": "slider,-3.5,0.5,3.5,1",
            },
            "windowOpenTemperature": {
                "args": ["temp"],
                "params": {"temp": {"format": "float"}},
                "options": "slider,5,0.5,30,1",
            },
            "windowOpenTime": {
                "args": ["minutes"],
                "params": {"minutes": {"format": "int"}},
                "options": "slider,0,5,60",
            },
            "ecoTemperature": {
                "args": ["temp"],
                "params": {"temp": {"format": "float"}},
                "options": "slider,4.5,0.5,30,1",
            },
            "comfortTemperature": {
                "args": ["temp"],
                "params": {"temp": {"format": "float"}},
                "options": "slider,4.5,0.5,30,1",
            },
            "weekprofile": {
                "args": ["weekprofile"],
                "params": {"weekprofile": {"format": "str"}},
                "help": 'Set a weekprofile in JSON format like: {"Mon":{"time":["07:00","17:00","24:00"],"temp":["17.0","21.0","18.0"]},"Tue":{"time":["07:00","17:00","24:00"],"temp":["17.0","21.0","18.0"]}}<br>JSON must not contain spaces',
            },
        }
        await self.set_set_config(set_list_conf)

        self.hash = hash
        if len(args) < 4:
            return "Usage: define eq3_livingroom fhempy eq3bt MAC PIN"
        self._mac = args[3]
        self.hash["MAC"] = self._mac
        if len(args) > 4:
            self._pin = args[4]
        self.logger.info(f"Define: eq3bt {self._mac}")

        await fhem.setDefaultAttrs(self.hash, {"icon": "sani_heating_temp"})
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "connecting", 1)

        self.thermostat = FhemThermostat(
            self.logger,
            self.hash,
            self._mac,
            keep_connection=self._attr_keep_connected == "on",
            notification_callback=self.notification_received,
            pin=self._pin,
        )

        self.create_async_task(self.check_online())
        self.create_async_task(self.consumption_rotate())
        return ""

    async def Undefine(self, hash):
        if self.thermostat:
            await self.thermostat.disconnect()
        return await super().Undefine(hash)

    def seconds_till_midnight(self):
        """Get the number of seconds until midnight."""
        n = datetime.datetime.now()
        return (
            ((24 - n.hour - 1) * 60 * 60) + ((60 - n.minute - 1) * 60) + (60 - n.second)
        )

    async def consumption_rotate(self):
        """Rotate consumption readings at midnight."""
        while True:
            await asyncio.sleep(self.seconds_till_midnight())
            async with self.notification_lock:
                consumption = await self.reading_float("consumptionToday")
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "consumptionYesterday", consumption, 1
                )
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "consumptionToday", "0", 1
                )
                self.consumption_changed()

    async def set_resetConsumption(self, hash, params):
        """Reset consumption readings."""
        cons_var = params["cons_var"]
        if cons_var == "all":
            readings = ("consumption", "consumptionYesterday", "consumptionToday")
        else:
            readings = (cons_var,)
        async with self.notification_lock:
            for reading in readings:
                await fhem.readingsSingleUpdateIfChanged(self.hash, reading, 0, 1)
            self.consumption_changed()

    def consumption_changed(self):
        """consumption readings were changed outside of update_readings"""
        self._consumption = None
        self._written.pop("status", None)

    async def set_attr_keep_connected(self, hash):
        self.thermostat.set_keep_connected(self._attr_keep_connected == "on")

    async def check_online(self):
        """Check if thermostat is online and update readings."""
        await self.thermostat.connect()

        waittime = 300
        if self._attr_keep_connected == "on":
            waittime = 60
        while True:
            try:
                if time.time() - self._last_update > (waittime * 4):
                    await fhem.readingsSingleUpdateIfChanged(
                        self.hash, "state", "update", 1
                    )
                    self._written.pop("status", None)
                await self.update_all()
                self._errors.success("offline")
                self._errors.success("update")
            except asyncio.CancelledError:
                self.logger.info("Stopped update loop")
                raise
            except asyncio.TimeoutError:
                await self._set_offline()
            except Exception:
                self._errors.failed(
                    "Failed to update, retrying in the background", "update"
                )
            # backoff while it isn't reachable (up to 15 minutes)
            key = "offline" if self._errors.is_failing("offline") else "update"
            await self._errors.wait(waittime, key=key)

    async def notification_received(self):
        """Handle notification from thermostat.

        The thermostat answers every query with a notification, one update
        alone brings nine of them. The readings are written once for all
        notifications that arrive within NOTIFY_DELAY."""
        if self._notify_task is not None and not self._notify_task.done():
            return
        self._notify_task = self.create_async_task(self._update_after_notify())

    async def _update_after_notify(self):
        await asyncio.sleep(NOTIFY_DELAY)
        # notifications from now on need another update
        self._notify_task = None
        async with self.notification_lock:
            await self.update_all_readings()

    async def update_all(self):
        """Update all data."""
        self.logger.debug("start update_all")
        await self.thermostat.update_all()

    async def reading_float(self, reading):
        """Numeric reading value, 0 if the reading is empty or not a number."""
        value = await fhem.ReadingsVal(self.hash["NAME"], reading, "0")
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    async def update_all_readings(self):
        """Update all readings."""
        await self.update_readings()
        await self.update_id_readings()
        await self.update_schedule_readings()

    async def _write_readings(self, group, pairs):
        """write a group of readings in one FHEM command, nothing if the
        values didn't change since they were written the last time"""
        if self._written.get(group) == pairs:
            return
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for reading, value in pairs:
                await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
        self._written[group] = pairs

    async def _consumption_values(self):
        """valve position and consumption of the last update, read from FHEM
        only once and then kept here (every FHEM request costs CPU there)"""
        if self._consumption is None:
            self._consumption = {
                reading: await self.reading_float(reading)
                for reading in ("valvePosition", "consumption", "consumptionToday")
            }
        return self._consumption

    async def update_readings(self):
        """Update readings."""
        old = await self._consumption_values()
        thermostat = self.thermostat
        pairs = [
            ("battery", thermostat.battery),
            ("boost", thermostat.boost),
            ("childlock", thermostat.locked),
            ("desiredTemperature", thermostat.target_temperature),
            ("ecoTemperature", thermostat.eco_temperature),
            ("temperatureOffset", thermostat.temperature_offset),
            ("comfortTemperature", thermostat.comfort_temperature),
            ("mode", thermostat.fhem_mode),
            ("state", thermostat.state),
            ("completeState", thermostat.mode_readable),
            ("valvePosition", thermostat.valve_state),
            ("awayEnd", thermostat.away_end),
            ("windowOpen", thermostat.window_open),
            ("windowOpenTemperature", thermostat.window_open_temperature),
            ("windowOpenTime", thermostat.window_open_time),
        ]
        valve_pos = thermostat.valve_state
        now = time.time()
        if valve_pos is not None and (now - self._last_update) < 400:
            consumption_diff = (
                (old["valvePosition"] + valve_pos)
                / 2
                / 100
                * (now - self._last_update)
                / 60
            )
        else:
            consumption_diff = 0
        consumption = round(old["consumption"] + consumption_diff, 2)
        consumption_today = round(old["consumptionToday"] + consumption_diff, 2)
        pairs += [("consumption", consumption), ("consumptionToday", consumption_today)]
        try:
            await self._write_readings("status", pairs)
        except Exception:
            self.logger.exception("Failed to update_readings")
            raise
        if valve_pos is not None:
            old["valvePosition"] = float(valve_pos)
        old["consumption"] = consumption
        old["consumptionToday"] = consumption_today
        self._last_update = now

    async def update_id_readings(self):
        await self._write_readings(
            "id",
            [
                ("firmware", self.thermostat.firmware_version),
                ("serialNumber", self.thermostat.device_serial),
            ],
        )

    async def update_schedule_readings(self):
        pairs = []

        def put(reading, value):
            pairs.append((reading, value))

        for day in list(self.thermostat.schedule.keys()):
            reading = f"schedule_{day}_1"
            if self.thermostat.schedule[day].base_temp == 0:
                put(reading, "-")
                last_change = "00:00"
                last_schedule = True
            elif self.thermostat.schedule[day].next_change_at == END_OF_DAY:
                put(
                    reading, f"00:00 - 24:00: {self.thermostat.schedule[day].base_temp}"
                )
                last_change = "00:00"
                last_schedule = True
            else:
                put(
                    reading,
                    f"00:00 - {self.thermostat.schedule[day].next_change_at.strftime('%H:%M')}: {self.thermostat.schedule[day].base_temp}",
                )
                last_change = self.thermostat.schedule[day].next_change_at.strftime(
                    "%H:%M"
                )
                last_schedule = False

            for h in range(0, 6):
                reading = f"schedule_{day}_{h + 2}"
                if (
                    h == 6
                    or last_schedule
                    or self.thermostat.schedule[day].hours[h].target_temp == 0
                ):
                    if last_schedule:
                        put(reading, "-")
                    else:
                        value = f"{last_change} - 24:00: {self.thermostat.schedule[day].base_temp}"
                        put(reading, value)
                    last_schedule = True
                else:
                    if (
                        self.thermostat.schedule[day].hours[h].next_change_at
                        == END_OF_DAY
                    ):
                        next_change = "24:00"
                        last_schedule = True
                    else:
                        next_change = (
                            self.thermostat.schedule[day]
                            .hours[h]
                            .next_change_at.strftime("%H:%M")
                        )

                    value = f"{last_change} - {next_change}: {self.thermostat.schedule[day].hours[h].target_temp}"
                    last_change = next_change
                    put(reading, value)
        await self._write_readings("schedule", pairs)

    async def _set_offline(self):
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "offline", 1)
        self._written.pop("status", None)
        # logged once, then only rare summaries until it's reachable again
        self._errors.failed(
            "Thermostat not reachable, retrying in the background",
            key="offline",
            expected=True,
        )

    async def set_and_update(self, fct):
        try:
            await fct
        except asyncio.TimeoutError:
            await self._set_offline()
            self.logger.error("Thermostat not reachable, command not executed")
            return
        async with self.notification_lock:
            await self.update_readings()

    def string_to_seconds(self, timestr):
        ftr = [3600, 60, 1]
        return sum([a * b for a, b in zip(ftr, map(int, timestr.split(":")))])

    # SET Functions BEGIN
    async def set_on(self, hash, params):
        self.create_async_task(
            self.set_and_update(self.thermostat.set_target_temperature(30))
        )

    async def set_off(self, hash, params):
        self.create_async_task(
            self.set_and_update(self.thermostat.set_target_temperature(4.5))
        )

    async def set_desiredTemperature(self, hash, params):
        temp = float(params["target_temp"])
        self.create_async_task(
            self.set_and_update(self.thermostat.set_target_temperature(temp))
        )

    async def set_ecoTemperature(self, hash, params):
        comfort_temp = float(
            await fhem.ReadingsVal(self.hash["NAME"], "comfortTemperature", "17.0")
        )
        self.create_async_task(
            self.set_and_update(
                self.thermostat.set_temperature_presets(
                    comfort_temp,
                    params["temp"],
                )
            )
        )

    async def set_comfortTemperature(self, hash, params):
        eco_temp = float(
            await fhem.ReadingsVal(self.hash["NAME"], "ecoTemperature", "15.0")
        )
        self.create_async_task(
            self.set_and_update(
                self.thermostat.set_temperature_presets(params["temp"], eco_temp)
            )
        )

    async def set_temperatureOffset(self, hash, params):
        self.create_async_task(
            self.set_and_update(
                self.thermostat.set_temperature_offset(params["offset"])
            )
        )

    async def set_windowOpenTemperature(self, hash, params):
        duration = await fhem.ReadingsVal(
            self.hash["NAME"], "windowOpenTime", "0:15:00"
        )
        duration_sec = self.string_to_seconds(duration)
        self.create_async_task(
            self.set_and_update(
                self.thermostat.set_window_open_config(
                    params["temp"],
                    duration_sec,
                )
            )
        )

    async def set_windowOpenTime(self, hash, params):
        temp = await fhem.ReadingsVal(self.hash["NAME"], "windowOpenTemperature", "5")
        temp = float(temp)
        self.create_async_task(
            self.set_and_update(
                self.thermostat.set_window_open_config(temp, params["minutes"] * 60)
            )
        )

    async def set_updateStatus(self, hash, params):
        self.create_async_task(self.update_all())

    async def set_boost(self, hash, params):
        self.create_async_task(
            self.set_and_update(
                self.thermostat.set_boost(params["target_state"] == "on")
            )
        )

    async def set_mode(self, hash, params):
        target_mode = params["target_mode"]
        if target_mode == "automatic":
            target_mode = eq3.Mode.Auto
        else:
            target_mode = eq3.Mode.Manual
        self.create_async_task(
            self.set_and_update(self.thermostat.set_fhem_mode(target_mode))
        )

    async def set_eco(self, hash, params):
        self.create_async_task(self.set_and_update(self.thermostat.activate_eco()))

    async def set_comfort(self, hash, params):
        self.create_async_task(self.set_and_update(self.thermostat.activate_comfort()))

    async def set_childlock(self, hash, params):
        self.create_async_task(
            self.set_and_update(
                self.thermostat.set_locked(params["target_state"] == "on")
            )
        )

    def check_weekprofile(self, profile_dict):
        """Return an error message if the weekprofile can't be sent to the device."""
        if not isinstance(profile_dict, dict):
            return "Weekprofile must be a JSON object with days as keys"
        for day_name, data in profile_dict.items():
            if day_name.lower() not in DAY_MAP:
                return (
                    f"Invalid day: '{day_name}'. Choose one of {list(DAY_MAP.keys())}"
                )
            if not isinstance(data, dict):
                return f"Invalid data for day '{day_name}'"
            times = data.get("time", [])
            temps = data.get("temp", [])
            if len(times) != len(temps) or len(times) == 0:
                return f"Day '{day_name}' needs the same number of times and temps"
            if len(times) > 7:
                return f"Weekprofile contains too many datapoints (>7) for day: '{day_name}'"
            last_minutes = 0
            for time_str, temp in zip(times, temps):
                try:
                    h, m = map(int, str(time_str).split(":"))
                    temp = float(temp)
                except (TypeError, ValueError):
                    return f"Invalid time '{time_str}' or temp '{temp}' for day '{day_name}'"
                minutes = h * 60 + m
                if (
                    m % 10
                    or not 0 <= m < 60
                    or minutes <= last_minutes
                    or minutes > 1440
                ):
                    return (
                        f"Invalid time '{time_str}' for day '{day_name}': times must "
                        "be ascending, in 10 minute steps and not later than 24:00"
                    )
                if not 4.5 <= temp <= 30 or temp * 2 != int(temp * 2):
                    return f"Invalid temp '{temp}' for day '{day_name}' (4.5-30 in 0.5 steps)"
                last_minutes = minutes
            if last_minutes != 1440:
                return f"Last time for day '{day_name}' must be 24:00"
        return None

    async def set_weekprofile(self, hash, params):
        try:
            profile_dict = json.loads(params["weekprofile"])
        except Exception as err:
            return f"Failed to parse weekprofile JSON payload: {err}"

        err = self.check_weekprofile(profile_dict)
        if err:
            return err

        self.create_async_task(
            self.set_and_update(self.thermostat.set_weekprofile(profile_dict))
        )

    # SET Functions END


class FhemThermostat(eq3.Thermostat):
    def __init__(self, logger, hash, mac, keep_connection, notification_callback, pin):
        self.logger = logger
        self._keep_conection = keep_connection
        super(FhemThermostat, self).__init__(
            logger,
            hash,
            mac,
            keep_connection=self._keep_conection,
            notification_callback=notification_callback,
            pin=pin,
        )

    async def disconnect(self):
        await super().disconnect()

    async def update_all(self):
        await super().update()
        await asyncio.sleep(3)
        await super().query_id()
        await asyncio.sleep(3)
        for day in range(0, 7):
            await super().query_schedule(day)
            await asyncio.sleep(1)

    async def set_temperature_presets(self, comfort_temp, eco_temp):
        await super().temperature_presets(comfort_temp, eco_temp)

    async def set_temperature_offset(self, temp):
        await super().set_temperature_offset(temp)

    async def set_window_open_config(self, temperature, duration):
        await super().window_open_config(temperature, duration)

    async def set_target_temperature(self, temp):
        await super().set_target_temperature(temp)

    async def set_boost(self, state):
        await super().set_boost(state)

    async def set_locked(self, state):
        await super().set_locked(state)

    async def set_fhem_mode(self, mode):
        await super().set_mode(mode)

    async def set_weekprofile(self, profile: dict) -> None:
        schedule_list = []
        for day_name, data in profile.items():
            times = data.get("time", [])
            temps = data.get("temp", [])

            hours_list = []
            for time_str, temp in zip(times, temps):
                h, m = map(int, time_str.split(":"))

                hours_list.append(
                    {
                        "target_temp": float(temp),
                        "next_change_at": (
                            END_OF_DAY
                            if h == 24 and m == 0
                            else datetime.time(hour=h, minute=m)
                        ),
                    }
                )

            if len(hours_list) > 0:
                schedule_list.append(
                    {
                        "cmd": "write",
                        "day": day_name.lower(),
                        "base_temp": hours_list[0]["target_temp"],
                        "next_change_at": hours_list[0]["next_change_at"],
                        "hours": hours_list[1:],
                    }
                )

        for day_schedule in schedule_list:
            await super().set_schedule(day_schedule)
            await asyncio.sleep(1)

        await self.update_all()

    @property
    def fhem_mode(self):
        if self._mode == Mode.Boost:
            return "boost"
        elif self._mode == Mode.Away:
            return "away"
        elif self._mode == Mode.Closed:
            return "manual"
        elif self._mode == Mode.Open:
            return "manual"
        elif self._mode == Mode.Manual:
            return "manual"
        elif self._mode == Mode.Auto:
            return "automatic"

    @property
    def state(self):
        if self._mode == Mode.Boost:
            return "boost"
        elif self._mode == Mode.Away:
            return "away"
        elif self._mode == Mode.Closed:
            return "off"
        elif self._mode == Mode.Open:
            return "on"
        elif self._mode == Mode.Manual:
            return "manual"
        elif self._mode == Mode.Auto:
            return "automatic"

    @property
    def battery(self):
        if self.low_battery:
            return "low"
        return "ok"
