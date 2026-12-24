"""Ventilation hints: when airing a room helps (absolute humidity inside
against outside, CO2, cooling on hot days), when it doesn't, and which
window has been open too long. Readings for dashboards and rules, messages
through the notification center (module notifications).

Event based: every new value of a sensor, a window or the weather evaluates
again, a timer only wakes up when a window reaches its limit or an advice
has lasted long enough for a message.
"""

import asyncio
import html
import json
import re
import time

from .. import fhem, generic
from ..core import notify
from . import advice, discover

EVENT_DELAY = 1.0
RELOAD_DELAY = 5.0
UMLAUTS = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"}
)
ROOM_KEY = re.compile(r"[^A-Za-z0-9_]+")
NOTIFY_MODES = ("all", "windows", "off")

ATTRS = {
    "outdoor_sensor": {
        "default": "",
        "help": "Device with the outdoor temperature and humidity. Empty: the "
        "weather device (openmeteo_weather, geosphere, Weather, ...).",
    },
    "windows": {
        "default": "",
        "help": "Additional window or door contacts, comma separated. Window "
        "contacts are found by themselves, doors (genericDeviceType door or "
        "garage) only count when they are listed here.",
    },
    "exclude_devices": {
        "default": "",
        "help": "Sensors or contacts which don't count, comma separated.",
    },
    "rooms": {
        "default": "",
        "help": "Only these FHEM rooms, comma separated. Empty: every room "
        "with a humidity or CO2 sensor or a window contact.",
    },
    "humidity_max": {
        "default": "60",
        "format": "float",
        "help": "Relative humidity in % from which airing is advised (default 60).",
    },
    "co2_max": {
        "default": "1200",
        "format": "float",
        "help": "CO2 in ppm from which airing is advised (default 1200).",
    },
    "temperature_max": {
        "default": "25",
        "format": "float",
        "help": "Room temperature in °C from which airing to cool down is "
        "advised if it is cooler outside, or keeping the windows closed if it "
        "is hotter outside (default 25).",
    },
    "min_difference": {
        "default": "1.0",
        "format": "float",
        "help": "Outdoor air must hold at least this much less water (g/m³) "
        "than the room air for airing against humidity (default 1.0).",
    },
    "window_minutes": {
        "default": "auto",
        "help": "Minutes a window may be open before the warning. auto: by "
        "the outdoor temperature (5 min at 0 °C or less, 10 up to 5 °C, 15 up "
        "to 10 °C, 20 up to 15 °C, none when warmer), 0: never.",
    },
    "notify": {
        "default": "all",
        "options": ",".join(NOTIFY_MODES),
        "help": "Messages in the notification center: all (airing advised and "
        "windows open too long), windows (only windows) or off.",
    },
    "notify_delay": {
        "default": "10",
        "format": "float",
        "help": "Minutes an airing advice must last before the message (default 10).",
    },
    "language": {
        "default": "",
        "options": "de,en",
        "help": "Language of texts, default: attr global language.",
    },
}

SETS = {
    "rescan": {"help": "Find the rooms, sensors and windows again."},
}

GETS = {
    "advice": {"help": "Advice of all rooms as JSON (for dashboards)."},
}

TEXTS = {
    "DE": {
        (
            advice.VENTILATE,
            advice.HUMIDITY,
        ): "Lüften lohnt sich: innen {h} % ({ai} g/m³), draußen {ao} g/m³",
        (advice.VENTILATE, advice.CO2): "Lüften: CO2 {co2} ppm",
        (
            advice.VENTILATE,
            advice.COOLING,
        ): "Lüften kühlt: innen {ti} °C, draußen {to} °C",
        (
            advice.AIRING,
            advice.HUMIDITY,
        ): "Wird gelüftet: innen {h} % ({ai} g/m³), draußen {ao} g/m³",
        (advice.AIRING, advice.CO2): "Wird gelüftet: CO2 {co2} ppm",
        (
            advice.AIRING,
            advice.COOLING,
        ): "Wird gelüftet: innen {ti} °C, draußen {to} °C",
        (
            advice.DONT_VENTILATE,
            advice.HUMID_OUTSIDE,
        ): "Nicht lüften: draußen ist die Luft feuchter ({ao} g/m³, innen {ai} g/m³)",
        (
            advice.KEEP_CLOSED,
            advice.HOT_OUTSIDE,
        ): "Fenster zu lassen: draußen {to} °C, innen {ti} °C",
        (advice.OK, ""): "Luft in Ordnung",
        (advice.UNKNOWN, ""): "Keine Werte",
        "close": "Fenster schließen",
        "state_ventilate": "Lüften: {rooms}",
        "state_windows": "Zu lange offen: {windows}",
        "state_ok": "Alles in Ordnung",
        "state_none": "Keine Sensoren gefunden",
        "notify_title": "{room}: Lüften lohnt sich",
        "notify_cooling": "{room}: Lüften kühlt",
        "window_title": "{window} seit {minutes} min offen",
        "window_message": "Draußen {to} °C. Schließen spart Heizenergie.",
        "window_message_plain": "Schließen spart Heizenergie.",
        "room": "Raum",
        "advice": "Empfehlung",
        "humidity": "Feuchte",
        "temperature": "Temperatur",
        "windows": "Fenster",
        "outdoor": "Draußen",
        "open": "offen",
    },
    "EN": {
        (
            advice.VENTILATE,
            advice.HUMIDITY,
        ): "Airing helps: inside {h} % ({ai} g/m³), outside {ao} g/m³",
        (advice.VENTILATE, advice.CO2): "Airing advised: CO2 {co2} ppm",
        (
            advice.VENTILATE,
            advice.COOLING,
        ): "Airing cools: inside {ti} °C, outside {to} °C",
        (
            advice.AIRING,
            advice.HUMIDITY,
        ): "Airing: inside {h} % ({ai} g/m³), outside {ao} g/m³",
        (advice.AIRING, advice.CO2): "Airing: CO2 {co2} ppm",
        (advice.AIRING, advice.COOLING): "Airing: inside {ti} °C, outside {to} °C",
        (
            advice.DONT_VENTILATE,
            advice.HUMID_OUTSIDE,
        ): "Don't air: the air outside is more humid ({ao} g/m³, inside {ai} g/m³)",
        (
            advice.KEEP_CLOSED,
            advice.HOT_OUTSIDE,
        ): "Keep windows closed: outside {to} °C, inside {ti} °C",
        (advice.OK, ""): "Air is fine",
        (advice.UNKNOWN, ""): "No values",
        "close": "close the window",
        "state_ventilate": "Air: {rooms}",
        "state_windows": "Open too long: {windows}",
        "state_ok": "All fine",
        "state_none": "No sensors found",
        "notify_title": "{room}: airing helps",
        "notify_cooling": "{room}: airing cools",
        "window_title": "{window} open for {minutes} min",
        "window_message": "Outside {to} °C. Closing it saves heating energy.",
        "window_message_plain": "Closing it saves heating energy.",
        "room": "Room",
        "advice": "Advice",
        "humidity": "Humidity",
        "temperature": "Temperature",
        "windows": "Windows",
        "outdoor": "Outside",
        "open": "open",
    },
}


def room_key(room):
    key = ROOM_KEY.sub("_", str(room).translate(UMLAUTS)).strip("_")
    return key or "room"


def split_list(value):
    return [v.strip() for v in str(value or "").split(",") if v.strip()]


def fmt(value, digits=1):
    if value is None:
        return "-"
    return f"{value:.{digits}f}"


def parse_time(text):
    try:
        return time.mktime(time.strptime(str(text), "%Y-%m-%d %H:%M:%S"))
    except (TypeError, ValueError, OverflowError):
        return None


class Room:
    def __init__(self, name):
        self.name = name
        self.key = room_key(name)
        self.sensors = []
        self.windows = []
        self.values = {}
        self.advice = advice.UNKNOWN
        self.reason = ""
        self.since = time.time()
        self.notified = False


class ventilation(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.infos = {}
        self.rooms = {}
        self.windows = {}
        self.outdoor = None
        self.outdoor_values = {"temperature": None, "humidity": None}
        self.suggestion = None
        self.language = "EN"
        self._listening = []
        self._room_keys = set()
        self._eval_handle = None
        self._eval_task = None
        self._reload_handle = None
        self._timer_handle = None
        self._stopping = False
        self._ready = False

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        self._stopping = False
        await super().Define(hash, args, argsh)
        await self.set_set_config(SETS)
        await self.set_get_config(GETS)
        await self.set_attr_config(ATTRS)
        await self.set_icon("vent_ventilation")
        await fhem.readingsSingleUpdate(self.hash, "state", "starting", 1)
        self.create_async_task(self.start())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        for handle in (self._eval_handle, self._reload_handle, self._timer_handle):
            if handle is not None:
                handle.cancel()
        await self.unregister_events()
        await super().Undefine(hash)

    @classmethod
    async def Delete(cls, hash):
        await notify.withdraw_all(hash)

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        # no command to FHEM here, it waits for this answer
        return self.render() + str(detail)

    # --- attributes: every change finds the devices again ---

    def __getattr__(self, name):
        if name.startswith("set_attr_") and name[9:] in ATTRS:
            return self.schedule_reload
        raise AttributeError(name)

    def schedule_reload(self, hash=None, delay=RELOAD_DELAY):
        if self._stopping or not self._ready:
            return
        if self._reload_handle is not None:
            self._reload_handle.cancel()
        loop = asyncio.get_running_loop()
        self._reload_handle = loop.call_later(
            delay, lambda: self.create_async_task(self.reload())
        )

    async def set_rescan(self, hash, params):
        await self.reload()
        return ""

    async def get_advice(self, hash, params):
        return json.dumps(self.summary(), ensure_ascii=False)

    # --- start, devices, events ---

    async def start(self):
        self._ready = True
        await self.reload()

    def settings(self):
        return advice.Settings(
            humidity_max=self._attr_humidity_max,
            co2_max=self._attr_co2_max,
            temperature_max=self._attr_temperature_max,
            min_difference=self._attr_min_difference,
        )

    async def read_language(self):
        if self._attr_language:
            return self._attr_language.upper()
        result = await fhem.sendCommandHash(
            self.hash, "AttrVal('global', 'language', 'EN')"
        )
        return "DE" if str(result or "").strip().upper() == "DE" else "EN"

    async def read_infos(self):
        extra = split_list(self._attr_windows) + split_list(self._attr_outdoor_sensor)
        cmd = (
            "my %r; my $re = " + fhem.perlString(discover.READING_PATTERN) + ";"
            " my %x = map { $_ => 1 } split(',', "
            + fhem.perlString(",".join(extra))
            + ");"
            " foreach my $d (keys %defs) { my $h = $defs{$d};"
            " next if ($h->{TEMPORARY} || defined($h->{SNIPPET}));"
            " my $g = AttrVal($d, 'genericDeviceType', '');"
            " my $hit = ($x{$d} || $g =~ /^(contact|door|garage)$/) ? 1 : 0;"
            " my (%rd, %tm); foreach my $n (keys %{$h->{READINGS} // {}}) {"
            " next if ($n !~ /$re/); $hit = 1 if ($n ne 'state');"
            " $rd{$n} = $h->{READINGS}{$n}{VAL}; $tm{$n} = $h->{READINGS}{$n}{TIME} }"
            " next if (!$hit);"
            " $r{$d} = { TYPE => $h->{TYPE}, FHEMPYTYPE => ($h->{FHEMPYTYPE} // ''),"
            " room => AttrVal($d, 'room', ''), alias => AttrVal($d, 'alias', ''),"
            " generic => $g,"
            " sets => ($h->{TYPE} =~ /^(Weather|PROPLANTA|DWD_OpenData)$/ ? ''"
            " : (getAllSets($d) // '')), readings => \\%rd, times => \\%tm } }"
            " to_json(\\%r)"
        )
        result = await fhem.sendCommandHash(self.hash, cmd)
        try:
            infos = json.loads(result)
            return infos if isinstance(infos, dict) else {}
        except (TypeError, ValueError):
            self.logger.error(f"Failed to read the FHEM devices: {result}")
            return {}

    async def reload(self):
        if self._stopping:
            return
        self._reload_handle = None
        self.language = await self.read_language()
        self.infos = await self.read_infos()
        found = discover.discover(
            self.infos,
            own_name=self.hash["NAME"],
            outdoor=self._attr_outdoor_sensor.strip(),
            windows=split_list(self._attr_windows),
            exclude=split_list(self._attr_exclude_devices),
            rooms=split_list(self._attr_rooms),
        )
        self.outdoor = found["outdoor"]
        self.suggestion = discover.suggest_outdoor(self.infos, found)
        old_rooms = self.rooms
        self.rooms = {}
        for name, entry in found["rooms"].items():
            room = old_rooms.get(name) or Room(name)
            room.sensors = entry["sensors"]
            room.windows = entry["windows"]
            self.rooms[name] = room
        for room in old_rooms.values():
            if room.name not in self.rooms and room.notified:
                await notify.withdraw(self.hash, "ventilate_" + room.key)
        old_windows = self.windows
        self.windows = {}
        for room in self.rooms.values():
            for name in room.windows:
                self.windows[name] = self.window_state(
                    name, room, old_windows.get(name)
                )
        for name, window in old_windows.items():
            if name not in self.windows and window.get("notified"):
                await notify.withdraw(self.hash, "window_" + name)
        await self.register_events()
        await self.evaluate()

    def window_state(self, name, room, old):
        info = self.infos.get(name, {})
        is_open = discover.window_open(info)
        reading = discover.contact_reading(info)
        since = parse_time((info.get("times") or {}).get(reading)) or time.time()
        if old and old.get("open") == is_open:
            since = old["since"]
        return {
            "room": room.name,
            "alias": info.get("alias") or name,
            "reading": reading,
            "open": is_open,
            "since": since,
            "notified": bool(old and old.get("notified") and is_open),
        }

    def used_devices(self):
        names = set(self.windows)
        for room in self.rooms.values():
            names.update(room.sensors)
        if self.outdoor:
            names.add(self.outdoor)
        return sorted(names)

    async def register_events(self):
        await self.unregister_events()
        names = self.used_devices()
        for name in names:
            fhem.register_event_listener(name, self.handle_event)
        fhem.register_event_listener("global", self.handle_global_event)
        self._listening = names + ["global"]
        await fhem.setEventDevices(self.hash, self._listening)

    async def unregister_events(self):
        for name in self._listening:
            fhem.unregister_event_listener(name, self.handle_event)
            fhem.unregister_event_listener(name, self.handle_global_event)
        if self._listening and self._stopping:
            await fhem.setEventDevices(self.hash, [])
        self._listening = []

    def handle_event(self, device, reading, value):
        info = self.infos.setdefault(device, {"readings": {}})
        info.setdefault("readings", {})[reading] = value
        window = self.windows.get(device)
        if window and reading == window["reading"]:
            is_open = discover.window_open(info)
            if is_open != window["open"]:
                window["open"] = is_open
                window["since"] = time.time()
        self.request_evaluation()

    def handle_global_event(self, device, reading, value):
        words = str(value).split(" ")
        if words[0] in ("DEFINED", "DELETED", "RENAMED"):
            self.schedule_reload()
        elif words[0] in ("ATTR", "DELETEATTR") and len(words) > 2:
            if words[2] in ("room", "alias", "genericDeviceType") or (
                words[1] == "global" and words[2] == "language"
            ):
                self.schedule_reload()

    def request_evaluation(self, delay=EVENT_DELAY):
        if self._stopping or not self._ready or self._eval_handle is not None:
            return
        loop = asyncio.get_running_loop()
        self._eval_handle = loop.call_later(delay, self._start_evaluation)

    def _start_evaluation(self):
        self._eval_handle = None
        if self._eval_task is not None and not self._eval_task.done():
            self.request_evaluation()
            return
        self._eval_task = self.create_async_task(self.evaluate())

    # --- evaluation ---

    def text(self, key, **values):
        texts = TEXTS.get(self.language, TEXTS["EN"])
        return texts.get(key, TEXTS["EN"].get(key, "")).format(**values)

    def window_limit(self):
        return advice.window_limit(
            self.outdoor_values.get("temperature"), self._attr_window_minutes
        )

    def room_text(self, room):
        values = room.values
        inside = advice.absolute_humidity(
            values.get("temperature"), values.get("humidity")
        )
        outside = advice.absolute_humidity(
            self.outdoor_values.get("temperature"), self.outdoor_values.get("humidity")
        )
        text = self.text(
            (room.advice, room.reason),
            h=fmt(values.get("humidity"), 0),
            ai=fmt(inside),
            ao=fmt(outside),
            co2=fmt(values.get("co2"), 0),
            ti=fmt(values.get("temperature")),
            to=fmt(self.outdoor_values.get("temperature")),
        )
        if room.advice in (
            advice.DONT_VENTILATE,
            advice.KEEP_CLOSED,
        ) and self.open_windows(room):
            text += ", " + self.text("close")
        return text

    def open_windows(self, room):
        return [n for n in room.windows if self.windows.get(n, {}).get("open")]

    async def evaluate(self):
        if self._stopping:
            return
        now = time.time()
        if self.outdoor:
            self.outdoor_values = discover.outdoor_values(
                self.infos.get(self.outdoor, {})
            )
        else:
            self.outdoor_values = {"temperature": None, "humidity": None}
        settings = self.settings()
        for room in self.rooms.values():
            room.values = discover.room_values(room.sensors, self.infos)
            previous = (room.advice, room.reason)
            result = advice.room_advice(
                room.values,
                self.outdoor_values,
                settings,
                previous,
                window_open=bool(self.open_windows(room)),
            )
            if result != previous:
                # airing after a ventilate advice keeps the time of the advice
                if not (previous[0] == advice.VENTILATE and result[0] == advice.AIRING):
                    room.since = now
                room.advice, room.reason = result
        await self.update_notifications(now)
        await self.update_readings(now)
        self.schedule_timer(now)

    def notify_rooms(self):
        return self._attr_notify == "all"

    def notify_windows(self):
        return self._attr_notify in ("all", "windows")

    async def update_notifications(self, now):
        delay = max(0.0, self._attr_notify_delay) * 60
        for room in self.rooms.values():
            wanted = (
                self.notify_rooms()
                and room.advice == advice.VENTILATE
                and now - room.since >= delay
            )
            key = "ventilate_" + room.key
            if wanted and not room.notified:
                title = (
                    "notify_cooling"
                    if room.reason == advice.COOLING
                    else "notify_title"
                )
                await notify.publish(
                    self.hash,
                    key,
                    {
                        lang: self._text_in(lang, title, room=room.name)
                        for lang in TEXTS
                    },
                    {lang: self._room_text_in(lang, room) for lang in TEXTS},
                    revision=str(int(room.since)),
                )
                room.notified = True
            elif (
                room.notified
                and not wanted
                and (room.advice != advice.VENTILATE or not self.notify_rooms())
            ):
                await notify.withdraw(self.hash, key)
                room.notified = False
        await self.update_window_notifications(now)

    async def update_window_notifications(self, now):
        limit = self.window_limit()
        for name, window in self.windows.items():
            key = "window_" + name
            too_long = (
                self.notify_windows()
                and window["open"]
                and limit is not None
                and now - window["since"] >= limit * 60
            )
            if too_long and not window["notified"]:
                minutes = int((now - window["since"]) // 60)
                temp = self.outdoor_values.get("temperature")
                await notify.publish(
                    self.hash,
                    key,
                    {
                        lang: self._text_in(
                            lang,
                            "window_title",
                            window=window["alias"],
                            minutes=minutes,
                        )
                        for lang in TEXTS
                    },
                    {
                        lang: self._text_in(
                            lang,
                            "window_message"
                            if temp is not None
                            else "window_message_plain",
                            to=fmt(temp),
                        )
                        for lang in TEXTS
                    },
                    level="warning",
                    revision=str(int(window["since"])),
                )
                window["notified"] = True
            elif window["notified"] and not too_long:
                await notify.withdraw(self.hash, key)
                window["notified"] = False

    def _text_in(self, lang, key, **values):
        return TEXTS[lang].get(key, "").format(**values)

    def _room_text_in(self, lang, room):
        current = self.language
        self.language = lang
        try:
            return self.room_text(room)
        finally:
            self.language = current

    def too_long(self, now):
        limit = self.window_limit()
        if limit is None:
            return []
        return [
            name
            for name, window in self.windows.items()
            if window["open"] and now - window["since"] >= limit * 60
        ]

    def state_text(self, now):
        if not self.rooms:
            return self.text("state_none")
        parts = []
        ventilate = [
            r.name for r in self.rooms.values() if r.advice == advice.VENTILATE
        ]
        if ventilate:
            parts.append(self.text("state_ventilate", rooms=", ".join(ventilate)))
        windows = [self.windows[n]["alias"] for n in self.too_long(now)]
        if windows:
            parts.append(self.text("state_windows", windows=", ".join(windows)))
        return "; ".join(parts) or self.text("state_ok")

    async def update_readings(self, now):
        out = self.outdoor_values
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "outdoor_device", self.outdoor or "none"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "outdoor_temperature", fmt(out.get("temperature"))
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "outdoor_humidity", fmt(out.get("humidity"), 0)
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash,
                "outdoor_abs_humidity",
                fmt(
                    advice.absolute_humidity(
                        out.get("temperature"), out.get("humidity")
                    )
                ),
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "outdoor_suggestion", self.suggestion or "none"
            )
            for room in self.rooms.values():
                await self.room_readings(room)
            ventilate = [
                r.name for r in self.rooms.values() if r.advice == advice.VENTILATE
            ]
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "ventilate", ",".join(ventilate) or "none"
            )
            too_long = self.too_long(now)
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "windows_open_too_long", ",".join(too_long) or "none"
            )
            open_windows = [n for n, w in self.windows.items() if w["open"]]
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "windows_open", ",".join(open_windows) or "none"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "state", self.state_text(now)
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
        keys = {room.key for room in self.rooms.values()}
        for key in self._room_keys - keys:
            await fhem.CommandDeleteReading(self.hash, f"{self.hash['NAME']} {key}_.*")
        self._room_keys = keys

    async def room_readings(self, room):
        values = room.values
        prefix = room.key + "_"
        temp, hum = values.get("temperature"), values.get("humidity")
        entries = {
            "advice": room.advice,
            "reason": room.reason or "none",
            "text": self.room_text(room),
            "temperature": fmt(temp),
            "humidity": fmt(hum, 0),
            "abs_humidity": fmt(advice.absolute_humidity(temp, hum)),
            "dew_point": fmt(advice.dew_point(temp, hum)),
            "windows_open": str(len(self.open_windows(room))),
        }
        if values.get("co2") is not None:
            entries["co2"] = fmt(values["co2"], 0)
        for name, value in entries.items():
            await fhem.readingsBulkUpdateIfChanged(self.hash, prefix + name, value)

    # --- timer: only when something is due ---

    def next_wakeup(self, now):
        moments = []
        if self.notify_rooms():
            delay = max(0.0, self._attr_notify_delay) * 60
            for room in self.rooms.values():
                if room.advice == advice.VENTILATE and not room.notified:
                    moments.append(room.since + delay)
        limit = self.window_limit()
        if limit is not None:
            for window in self.windows.values():
                if window["open"] and not window["notified"]:
                    moments.append(window["since"] + limit * 60)
        future = [m for m in moments if m > now]
        if len(future) < len(moments):
            # something is due already (e.g. a limit changed): right away
            return now + 1
        return min(future) if future else None

    def schedule_timer(self, now):
        if self._timer_handle is not None:
            self._timer_handle.cancel()
            self._timer_handle = None
        if self._stopping:
            return
        wakeup = self.next_wakeup(now)
        if wakeup is None:
            return
        loop = asyncio.get_running_loop()
        self._timer_handle = loop.call_later(
            max(1.0, wakeup - now + 0.5), self.request_evaluation, 0
        )

    # --- for dashboards and the detail page ---

    def summary(self):
        now = time.time()
        rooms = []
        for room in self.rooms.values():
            values = room.values
            rooms.append(
                {
                    "room": room.name,
                    "advice": room.advice,
                    "reason": room.reason,
                    "text": self.room_text(room),
                    "since": int(room.since),
                    "temperature": values.get("temperature"),
                    "humidity": values.get("humidity"),
                    "co2": values.get("co2"),
                    "abs_humidity": advice.absolute_humidity(
                        values.get("temperature"), values.get("humidity")
                    ),
                    "sensors": room.sensors,
                    "windows": [
                        {
                            "device": name,
                            "alias": self.windows[name]["alias"],
                            "open": self.windows[name]["open"],
                            "since": int(self.windows[name]["since"]),
                        }
                        for name in room.windows
                        if name in self.windows
                    ],
                }
            )
        out = self.outdoor_values
        return {
            "outdoor": {
                "device": self.outdoor,
                "temperature": out.get("temperature"),
                "humidity": out.get("humidity"),
                "abs_humidity": advice.absolute_humidity(
                    out.get("temperature"), out.get("humidity")
                ),
            },
            "window_limit": self.window_limit(),
            "open_too_long": self.too_long(now),
            "rooms": rooms,
        }

    def render(self):
        esc = html.escape
        now = time.time()
        rows = []
        colors = {
            advice.VENTILATE: "#2e7d32",
            advice.AIRING: "#1565c0",
            advice.DONT_VENTILATE: "#c62828",
            advice.KEEP_CLOSED: "#ef6c00",
        }
        for room in self.rooms.values():
            values = room.values
            opened = []
            for name in self.open_windows(room):
                window = self.windows[name]
                minutes = int((now - window["since"]) // 60)
                opened.append(f"{esc(window['alias'])} ({minutes} min)")
            color = colors.get(room.advice, "inherit")
            rows.append(
                "<tr>"
                f"<td>{esc(room.name)}</td>"
                f"<td style='color:{color}'>{esc(self.room_text(room))}</td>"
                f"<td>{fmt(values.get('humidity'), 0)} %</td>"
                f"<td>{fmt(values.get('temperature'))} °C</td>"
                f"<td>{', '.join(opened) or '-'}</td>"
                "</tr>"
            )
        out = self.outdoor_values
        outdoor = (
            f"{esc(self.text('outdoor'))}: {fmt(out.get('temperature'))} °C, "
            f"{fmt(out.get('humidity'), 0)} % "
            f"({fmt(advice.absolute_humidity(out.get('temperature'), out.get('humidity')))} g/m³)"
            + (f" – {esc(self.outdoor)}" if self.outdoor else "")
        )
        head = "".join(
            f"<th>{esc(self.text(k))}</th>"
            for k in ("room", "advice", "humidity", "temperature", "windows")
        )
        return (
            "<div class='fhempyVentilation' style='margin:0.5em 0 1em'>"
            f"<div style='margin-bottom:0.4em'>{outdoor}</div>"
            "<table class='block wide'>"
            f"<tr>{head}</tr>{''.join(rows)}</table></div>"
        )
