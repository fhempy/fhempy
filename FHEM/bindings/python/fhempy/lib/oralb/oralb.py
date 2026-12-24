"""Oral-B Bluetooth toothbrushes (iO, Genius, Smart, Pro, Triumph).

Live values come from the advertisements of the shared Bluetooth scan (local
adapters and ESPHome Bluetooth proxies), no connection is needed, the Oral-B
app and the iO Sense charger keep working while brushing.

The brush accepts only one connection. fhempy connects only shortly: after a
brushing session (battery, last session, settings), every few hours for the
battery and when a setting is changed. A setting changed while the brush
sleeps is applied as soon as it advertises again.
"""

import asyncio
import datetime
import re
import time

from .. import fhem, generic, utils
from ..core import ble_scanner, bluetoothle
from . import protocol

USAGE = "Usage: define toothbrush fhempy oralb <MAC>"
MAC_PATTERN = re.compile(r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")

CONNECT_TIMEOUT = 20
# don't try again right away after a failed connection attempt
CONNECT_RETRY = 30
# the brush sends its final values shortly after the session
READ_DELAY = 5
# not running for this long: the session is over (a short stop is a pause)
SESSION_END_DELAY = 10
# running again within this time with the timer going on: same session
SESSION_RESUME = 60
# a session shorter than this doesn't count (switched on by accident)
MIN_SESSION = 10
# the stored session is the one seen in the advertisements if both ended
# within this time
SAME_SESSION = 120
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
# a connection rarely works below this signal strength (dBm)
WEAK_SIGNAL = -88
# advertisement values which become readings
LIVE_READINGS = (
    "state",
    "mode",
    "brushing_time",
    "pressure",
    "sector",
    "sectors",
    "smiley",
)


def _brushing_time(value):
    try:
        seconds = int(value)
    except (TypeError, ValueError):
        raise ValueError("expected seconds") from None
    if not 30 <= seconds <= 600:
        raise ValueError("expected 30 to 600 seconds")
    return seconds


def _sector_count(value):
    if value in (None, ""):
        return None
    try:
        sectors = int(value)
    except (TypeError, ValueError):
        raise ValueError("expected a number of sectors") from None
    if not 1 <= sectors <= 8:
        raise ValueError("expected 1 to 8 sectors")
    return sectors


def _pacer(value):
    try:
        times = [int(part) for part in str(value).split(",") if part.strip()]
    except ValueError:
        raise ValueError("expected seconds per sector, e.g. 30,30,30,30") from None
    if not 1 <= len(times) <= 8 or not all(0 < item < 0xFF for item in times):
        raise ValueError("1 to 8 sectors with 1 to 254 seconds each")
    return times


def _modes(value):
    names = [part.strip() for part in str(value).split(",") if part.strip()]
    if not names:
        raise ValueError("expected at least one mode")
    values = []
    for name in names:
        mode = protocol.mode_value(name)
        if mode not in values:
            values.append(mode)
    return values


def _ring_color(value):
    value = str(value).strip().lower()
    if value in protocol.RING_COLORS:
        return value
    if re.fullmatch(r"#?[0-9a-f]{6}", value):
        return "#" + value.lstrip("#").upper()
    raise ValueError("expected " + ", ".join(protocol.RING_COLORS) + " or #RRGGBB")


MODE_OPTIONS = ",".join(protocol.BRUSHING_MODES_IO.values())

SETS = {
    "refresh": {
        "help": "Reads battery, last session and settings the next time the "
        "brush is awake.",
    },
    "sync_time": {
        "help": "Sets the clock of the brush to the time of fhempy.",
    },
    "ring_color": {
        "args": ["color"],
        "params": {"color": {"format": _ring_color}},
        "options": ",".join(protocol.RING_COLORS),
        "help": "Colour of the light ring (iO): white, yellow, orange, blue, "
        "turquoise, pink or #RRGGBB LED levels.",
    },
    "brushing_time": {
        "args": ["seconds", "sectors"],
        "params": {
            "seconds": {"format": _brushing_time},
            "sectors": {"format": _sector_count, "optional": True},
        },
        "help": "Brushing time in seconds (iO), split evenly over the sectors "
        "of the pacer, e.g. <code>set toothbrush brushing_time 120</code>. "
        "Optionally the number of sectors: <code>brushing_time 120 4</code>.",
    },
    "pacer": {
        "args": ["seconds"],
        "params": {"seconds": {"format": _pacer}},
        "help": "Seconds per sector of the pacer (iO), e.g. "
        "<code>set toothbrush pacer 30,30,30,30</code>.",
    },
    "brushing_modes": {
        "args": ["modes"],
        "params": {"modes": {"format": _modes}},
        "options": "multiple-strict," + MODE_OPTIONS,
        "help": "Modes of the mode button in this order (iO): " + MODE_OPTIONS,
    },
    "brush_head_reminder": {
        "args": ["state"],
        "params": {"state": {"options": "on,off"}},
        "options": "on,off",
        "help": "Brush head replacement reminder on the display (iO).",
    },
    "brush_head_replaced": {
        "help": "A new brush head is on, starts its counter again (iO).",
    },
    "cancel_pending": {
        "help": "Forgets settings which are waiting for the brush.",
    },
}


class oralb(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._mac = None
        self._conn = None
        self._scanner = None
        self._task = None
        self._retry_after = 0
        # settings waiting for the next connection: name -> (text, coroutine)
        self._pending = {}
        self._read_due = False
        self._last_read = 0
        self._last_seen = 0
        self._readings = {}
        self._protocol = None
        self._brushing = False
        self._brushing_time = 0
        self._resumed = False
        self._session_end = 0
        # wall clock end of the last session, seen or read from the brush
        self._last_brushed = None
        self._end_handle = None
        self._update_lock = asyncio.Lock()
        self._errors = utils.ErrorLogger(logger)
        self._midnight_handle = None
        self._delay_handle = None
        self._attr_read_after_brushing = "on"
        self._attr_battery_interval = 6

    @staticmethod
    def validate_define(args, argsh):
        if len(args) != 4 or not MAC_PATTERN.match(args[3]):
            return USAGE
        return None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        error = self.validate_define(args, argsh)
        if error:
            return error
        await super().Define(hash, args, argsh)

        await self.set_attr_config(
            {
                "read_after_brushing": {
                    "default": "on",
                    "options": "on,off",
                    "help": "Connect shortly after brushing for battery, the last "
                    "session and the settings. Off: only advertisements and set "
                    "commands, e.g. if the iO Sense charger should always get "
                    "the brush first.",
                },
                "battery_interval": {
                    "default": 6,
                    "format": "int",
                    "help": "Read the battery every this many hours while the "
                    "brush is awake, 0 = only after brushing.",
                },
            }
        )
        await self.set_set_config(dict(SETS))
        await self.set_icon("time_timer")

        self._mac = args[3].upper()
        self.hash["MAC"] = self._mac
        self._conn = bluetoothle.BluetoothLE(
            self.logger, self.hash, self._mac, reconnect=False
        )
        # nothing read yet: read everything when the brush shows up
        self._read_due = not await fhem.ReadingsVal(self.hash["NAME"], "model", "")
        await self._restore_sessions()
        self._schedule_midnight()
        self._scanner = ble_scanner.BleScanner.get_instance(self.logger)
        self._scanner.add_callback(self._advertisement)

    async def Undefine(self, hash):
        if self._scanner is not None:
            self._scanner.remove_callback(self._advertisement)
            self._scanner = None
        for handle in (self._midnight_handle, self._delay_handle, self._end_handle):
            if handle is not None:
                handle.cancel()
        self._midnight_handle = self._delay_handle = self._end_handle = None
        await super().Undefine(hash)
        if self._conn is not None:
            try:
                await self._conn.disconnect()
            except Exception:
                self.logger.exception("Failed to disconnect")

    # --- set commands ---

    async def set_refresh(self, hash, params):
        self._read_due = True
        if not self._connect_if_awake():
            await fhem.readingsSingleUpdate(
                self.hash, "last_setting", "refresh: waiting for the brush", 1
            )

    async def set_sync_time(self, hash, params):
        await self._queue("sync_time", "now", self._write_clock)

    async def set_ring_color(self, hash, params):
        color = params["color"]
        await self._queue(
            "ring_color",
            color,
            lambda client: self._write_setting(
                client,
                protocol.RING_COLOR,
                lambda current: protocol.build_ring_color(color, current),
            ),
        )

    async def set_brushing_time(self, hash, params):
        seconds = params["seconds"]
        sectors = params.get("sectors")

        def build(current):
            count = sectors or len(protocol.parse_pacer(current)) or 4
            times = protocol.split_brushing_time(seconds, count)
            return protocol.build_pacer(times, current)

        text = f"{seconds} s" + (f", {sectors} sectors" if sectors else "")
        await self._queue(
            "brushing_time",
            text,
            lambda client: self._write_setting(client, protocol.PACER, build),
        )
        self._pending.pop("pacer", None)

    async def set_pacer(self, hash, params):
        times = params["seconds"]
        await self._queue(
            "pacer",
            ",".join(str(item) for item in times),
            lambda client: self._write_setting(
                client,
                protocol.PACER,
                lambda current: protocol.build_pacer(times, current),
            ),
        )
        self._pending.pop("brushing_time", None)

    async def set_brushing_modes(self, hash, params):
        modes = params["modes"]
        text = ",".join(protocol.BRUSHING_MODES_IO[mode] for mode in modes)
        await self._queue(
            "brushing_modes",
            text,
            lambda client: self._write_setting(
                client,
                protocol.AVAILABLE_MODES,
                lambda current: protocol.build_modes(modes, current),
            ),
        )

    async def set_brush_head_reminder(self, hash, params):
        state = protocol.REFILL_ON if params["state"] == "on" else protocol.REFILL_OFF
        await self._queue(
            "brush_head_reminder",
            params["state"],
            lambda client: self._write_setting(
                client,
                protocol.REFILL,
                lambda current: protocol.build_refill(state, current),
                selector=False,
            ),
        )

    async def set_brush_head_replaced(self, hash, params):
        await self._queue(
            "brush_head_replaced",
            "yes",
            lambda client: self._write_setting(
                client,
                protocol.REFILL,
                lambda current: protocol.build_refill(protocol.REFILL_RESET, current),
                selector=False,
                verify=False,
            ),
        )

    async def set_cancel_pending(self, hash, params):
        self._pending = {}
        await self._update_pending()

    async def _queue(self, name, text, write):
        self._pending[name] = (text, write)
        await self._update_pending()
        if not self._connect_if_awake():
            await fhem.readingsSingleUpdate(
                self.hash,
                "last_setting",
                f"{name} {text}: waiting for the brush (press a button)",
                1,
            )

    async def _update_pending(self):
        text = ", ".join(f"{name} {item[0]}" for name, item in self._pending.items())
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "pending_settings", text or "none", 1
        )

    # --- advertisements ---

    def _advertisement(self, device, advertisement):
        if self._mac is None or device.address.upper() != self._mac:
            return
        data = (advertisement.manufacturer_data or {}).get(protocol.MANUFACTURER_ID)
        if data is None:
            return
        values = protocol.parse_advertisement(data)
        if values is None:
            return
        self._last_seen = time.monotonic()
        values["rssi"] = advertisement.rssi
        self._track_session(values)
        changed = {
            key: value
            for key, value in values.items()
            if key in LIVE_READINGS + ("rssi",) and self._readings.get(key) != value
        }
        if self._protocol != values["protocol"]:
            self._protocol = values["protocol"]
            changed["protocol"] = values["protocol"]
            changed["model"] = protocol.model_name(values["model"])
            changed["firmware"] = values["firmware"]
        if changed:
            self._readings.update(changed)
            self.create_async_task(self._update_readings(changed))
        if not self._brushing:
            self._connect_if_due()

    def _track_session(self, values):
        if values["state_raw"] == protocol.RUNNING:
            if self._end_handle is not None:
                self._end_handle.cancel()
                self._end_handle = None
            if self._delay_handle is not None:
                self._delay_handle.cancel()
                self._delay_handle = None
            if not self._brushing:
                self._brushing = True
                # the timer goes on after a short stop: no new session
                self._resumed = (
                    time.monotonic() - self._session_end < SESSION_RESUME
                    and values["brushing_time"] >= self._brushing_time > 0
                )
            self._brushing_time = values["brushing_time"]
            return
        if self._brushing and self._end_handle is None:
            loop = asyncio.get_running_loop()
            self._end_handle = loop.call_later(SESSION_END_DELAY, self._session_over)

    def _session_over(self):
        self._end_handle = None
        self._brushing = False
        self._session_end = time.monotonic()
        if self._brushing_time >= MIN_SESSION:
            self._last_brushed = datetime.datetime.now()
            self.create_async_task(self._count_session(0 if self._resumed else 1))
        self._resumed = False
        if self._attr_read_after_brushing == "on":
            # the brush stores the session shortly after
            loop = asyncio.get_running_loop()
            self._delay_handle = loop.call_later(READ_DELAY, self._read_after_session)

    def _read_after_session(self):
        self._delay_handle = None
        self._read_due = True
        self._connect_if_awake()

    async def _restore_sessions(self):
        """The counter is always there, also before the first session."""
        name = self.hash["NAME"]
        try:
            self._last_brushed = datetime.datetime.strptime(
                await fhem.ReadingsVal(name, "last_brushed", ""), TIME_FORMAT
            )
        except ValueError:
            self._last_brushed = None
        if await fhem.ReadingsVal(name, "sessions_today", "") == "":
            await fhem.readingsSingleUpdate(self.hash, "sessions_today", 0, 1)
        else:
            # fhempy didn't run at midnight
            await self._reset_sessions_today()

    async def _count_stored_session(self, session, clock_offset):
        """Counts a session which wasn't seen in the advertisements (weak
        signal, connected to the app or the charger)."""
        end = session["start"] + datetime.timedelta(
            seconds=session["duration"] - clock_offset
        )
        end = end.astimezone().replace(tzinfo=None)
        if (
            session["duration"] < MIN_SESSION
            or end.date() != datetime.date.today()
            or (
                self._last_brushed is not None
                and (end - self._last_brushed).total_seconds() < SAME_SESSION
            )
        ):
            return
        self._last_brushed = end
        await self._count_session(1)

    async def _count_session(self, number):
        today = datetime.date.today().isoformat()
        name = self.hash["NAME"]
        count = 0
        if await fhem.ReadingsVal(name, "sessions_date", "") == today:
            count = int(await fhem.ReadingsVal(name, "sessions_today", 0) or 0)
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdate(self.hash, "sessions_today", count + number)
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "last_brushed", self._last_brushed.strftime(TIME_FORMAT)
            )
            await fhem.readingsBulkUpdateIfChanged(self.hash, "sessions_date", today)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    def _schedule_midnight(self):
        now = datetime.datetime.now()
        tomorrow = datetime.datetime.combine(
            now.date() + datetime.timedelta(days=1), datetime.time(0, 0, 5)
        )
        loop = asyncio.get_running_loop()
        self._midnight_handle = loop.call_later(
            (tomorrow - now).total_seconds(), self._midnight
        )

    def _midnight(self):
        self._schedule_midnight()
        self.create_async_task(self._reset_sessions_today())

    async def _reset_sessions_today(self):
        today = datetime.date.today().isoformat()
        if await fhem.ReadingsVal(self.hash["NAME"], "sessions_date", "") != today:
            await fhem.readingsSingleUpdateIfChanged(
                self.hash, "sessions_today", 0, 1
            )

    async def _update_readings(self, values):
        async with self._update_lock:
            await fhem.readingsBeginUpdate(self.hash)
            try:
                for reading, value in values.items():
                    await fhem.readingsBulkUpdate(self.hash, reading, value)
            finally:
                await fhem.readingsEndUpdate(self.hash, 1)

    # --- connection ---

    def _battery_due(self):
        interval = self._attr_battery_interval
        if not interval or interval <= 0:
            return False
        return time.monotonic() - self._last_read > interval * 3600

    def _connect_if_due(self):
        if self._pending or self._read_due or self._battery_due():
            self._connect()

    def _connect_if_awake(self):
        """True if the brush advertised recently, a connection is tried."""
        if time.monotonic() - self._last_seen > 15 or self._brushing:
            return False
        self._retry_after = 0
        self._connect()
        return True

    def _connect(self):
        if self._conn is None or time.monotonic() < self._retry_after:
            return
        if self._task is not None and not self._task.done():
            return
        self._task = self.create_async_task(self._sync())

    async def _sync(self):
        try:
            await self._conn.connect_once(CONNECT_TIMEOUT, max_retries=1)
        except asyncio.CancelledError:
            raise
        except Exception:
            self.logger.debug("Connection failed", exc_info=True)
        if not self._conn.is_connected:
            self._retry_after = time.monotonic() + CONNECT_RETRY
            await self._not_reachable()
            return
        self._errors.success("connect")
        client = self._conn.client
        try:
            await self._unlock(client)
            await self._apply_pending(client)
            await self._read_all(client)
            self._read_due = False
            self._last_read = time.monotonic()
        except asyncio.CancelledError:
            raise
        except Exception:
            self.logger.warning("Failed to talk to the brush", exc_info=True)
            self._retry_after = time.monotonic() + CONNECT_RETRY
        finally:
            try:
                await self._conn.disconnect()
            except Exception:
                self.logger.debug("Failed to disconnect", exc_info=True)

    async def _not_reachable(self):
        rssi = self._readings.get("rssi")
        signal = f", signal {rssi} dBm" if rssi is not None else ""
        if rssi is not None and rssi < WEAK_SIGNAL:
            hint = "too weak, bring the brush closer or add an ESPHome Bluetooth proxy"
        else:
            hint = "the Oral-B app or the iO Sense charger may hold the connection"
        text = f"brush not reachable{signal} ({hint}), trying again"
        if self._pending:
            await fhem.readingsSingleUpdate(self.hash, "last_setting", text, 1)
        self._errors.failed(text, key="connect", exc=None, expected=True)

    @staticmethod
    def _characteristics(client):
        found = set()
        for service in client.services:
            for characteristic in service.characteristics:
                found.add(characteristic.uuid.lower())
        return found

    async def _unlock(self, client):
        """Newer firmware protects some values, the app unlocks them."""
        if protocol.ACCESS_CONTROL not in self._characteristics(client):
            return
        try:
            await client.write_gatt_char(
                protocol.ACCESS_CONTROL, protocol.ACCESS_KEY, response=True
            )
        except Exception:
            self.logger.debug("Unlock failed", exc_info=True)

    async def _apply_pending(self, client):
        for name in list(self._pending):
            text, write = self._pending[name]
            try:
                result = await write(client)
            except ValueError as exc:
                result = str(exc)
            except Exception as exc:
                self.logger.warning(f"Failed to set {name}", exc_info=True)
                result = f"failed ({exc.__class__.__name__})"
            if self._pending.get(name, (None, None))[1] is write:
                del self._pending[name]
            await fhem.readingsSingleUpdate(
                self.hash, "last_setting", f"{name} {text}: {result}", 1
            )
        await self._update_pending()

    async def _write_setting(self, client, uuid, build, selector=True, verify=True):
        if uuid not in self._characteristics(client):
            return "not supported by this brush"
        current = bytes(await client.read_gatt_char(uuid))
        value = build(current)
        if value == current:
            return "ok"
        await client.write_gatt_char(uuid, value, response=True)
        if not verify:
            return "ok"
        if bytes(await client.read_gatt_char(uuid)) == value:
            return "ok"
        if selector and uuid in protocol.SELECTOR:
            # older firmware: select the setting first, then write it
            await client.write_gatt_char(
                protocol.CONTROL, bytes([protocol.SELECTOR[uuid]]), response=True
            )
            await client.write_gatt_char(uuid, value, response=True)
            if bytes(await client.read_gatt_char(uuid)) == value:
                return "ok"
        return "not accepted by the brush"

    async def _write_clock(self, client):
        if protocol.CLOCK not in self._characteristics(client):
            return "not supported by this brush"
        now = datetime.datetime.now().astimezone()
        await client.write_gatt_char(
            protocol.CLOCK, protocol.build_clock(now), response=True
        )
        if protocol.TIMEZONE in self._characteristics(client):
            await client.write_gatt_char(
                protocol.TIMEZONE, protocol.build_timezone(now.utcoffset()), True
            )
        clock = protocol.parse_clock(await client.read_gatt_char(protocol.CLOCK))
        if clock is not None and abs((clock - now).total_seconds()) < 60:
            return "ok"
        return "not accepted by the brush"

    async def _read(self, client, available, uuid):
        if uuid not in available:
            return None
        try:
            return bytes(await client.read_gatt_char(uuid))
        except asyncio.CancelledError:
            raise
        except Exception:
            self.logger.debug(f"Failed to read {uuid}", exc_info=True)
            return None

    async def _read_all(self, client):
        available = self._characteristics(client)
        values = {}
        for uuid, parse in (
            (protocol.MODEL_ID, self._model_readings),
            (protocol.BATTERY, self._battery_readings),
            (protocol.AVAILABLE_MODES, self._modes_readings),
            (protocol.PACER, self._pacer_readings),
            (protocol.RING_COLOR, self._ring_readings),
            (protocol.REFILL, protocol.parse_refill),
            (protocol.CLOCK, self._clock_readings),
            (protocol.SESSION, self._session_readings),
        ):
            data = await self._read(client, available, uuid)
            if data:
                values.update(parse(data))
        if not values:
            return
        previous = await fhem.ReadingsVal(self.hash["NAME"], "last_session_start", "")
        await self._update_readings_if_changed(values)
        if values.get("last_session_start", previous) != previous:
            await self._count_stored_session(
                protocol.parse_session(data, self._protocol),
                values.get("clock_offset", 0),
            )

    def _model_readings(self, data):
        model = protocol.parse_model(data)
        if not model:
            return {}
        if self._protocol is not None:
            # model, protocol and firmware come from the advertisement, some
            # brushes report other versions here: the readings would alternate
            return {}
        self._protocol = model["protocol"]
        return {
            "model": protocol.model_name(model["model"]),
            "protocol": model["protocol"],
            "firmware": model["firmware"],
        }

    def _battery_readings(self, data):
        values = protocol.parse_battery(data, self._protocol)
        if "battery" in values:
            level = values.pop("battery")
            values["batteryPercent"] = level
            values["battery"] = "low" if level <= 15 else "ok"
        return values

    def _modes_readings(self, data):
        return {
            "brushing_modes": ",".join(
                protocol.mode_name(self._protocol, mode)
                for mode in protocol.parse_modes(data)
                if mode in protocol.BRUSHING_MODES_IO
            )
        }

    @staticmethod
    def _pacer_readings(data):
        times = protocol.parse_pacer(data)
        if not times:
            return {}
        return {
            "pacer": ",".join(str(item) for item in times),
            "brushing_target": sum(times),
        }

    @staticmethod
    def _ring_readings(data):
        color = protocol.parse_ring_color(data)
        return {"ring_color": color} if color else {}

    @staticmethod
    def _clock_readings(data):
        clock = protocol.parse_clock(data)
        if clock is None:
            return {}
        now = datetime.datetime.now(datetime.timezone.utc)
        return {
            "clock": clock.astimezone().strftime("%Y-%m-%d %H:%M:%S"),
            "clock_offset": round((clock - now).total_seconds()),
        }

    def _session_readings(self, data):
        session = protocol.parse_session(data, self._protocol)
        if session is None:
            return {}
        values = {
            "last_session_start": session["start"]
            .astimezone()
            .strftime(TIME_FORMAT),
            "last_session_duration": session["duration"],
            "last_session_target": session["target"],
            "last_session_mode": session["mode"],
            "last_session_high_pressure": session["high_pressure"],
            "last_session_id": session["id"],
        }
        if "battery" in session:
            values["last_session_battery"] = session["battery"]
        return values

    async def _update_readings_if_changed(self, values):
        async with self._update_lock:
            await fhem.readingsBeginUpdate(self.hash)
            try:
                for reading, value in values.items():
                    await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)
            finally:
                await fhem.readingsEndUpdate(self.hash, 1)
