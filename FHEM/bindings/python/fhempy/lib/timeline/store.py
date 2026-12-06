"""SQLite storage of the timeline. All methods are blocking, call them with
utils.run_blocking. One connection, used by one thread at a time."""

import datetime
import os
import sqlite3
import threading
import time

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS events ("
    " ts REAL NOT NULL, device TEXT NOT NULL, reading TEXT NOT NULL,"
    " value TEXT NOT NULL, layer TEXT NOT NULL, category TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS events_layer_ts ON events (layer, ts)",
    "CREATE INDEX IF NOT EXISTS events_device_ts ON events (device, ts)",
    # min/max/average and last value per hour of numeric readings
    "CREATE TABLE IF NOT EXISTS hourly ("
    " hour INTEGER NOT NULL, device TEXT NOT NULL, reading TEXT NOT NULL,"
    " category TEXT NOT NULL, min REAL, max REAL, sum REAL, n INTEGER,"
    " last REAL, PRIMARY KEY (device, reading, hour))",
    "CREATE INDEX IF NOT EXISTS hourly_hour ON hourly (hour)",
    # number of hidden events per day, including the ones FHEM only counted
    "CREATE TABLE IF NOT EXISTS daily (day TEXT PRIMARY KEY, hidden INTEGER)",
    # nobody at home, end NULL while still absent
    "CREATE TABLE IF NOT EXISTS absences (start REAL PRIMARY KEY, end REAL)",
    # readings which became tech because they change too often
    "CREATE TABLE IF NOT EXISTS frequent ("
    " device TEXT NOT NULL, reading TEXT NOT NULL, PRIMARY KEY (device, reading))",
    # set commands with who issued them: source user/fhempy/auto, module (client
    # TYPE, DOIF, notify...), by (FHEMWEB, the DOIF, the fhempy device) and
    # trigger ("device: event" or "timer") of fhempy_setSource
    "CREATE TABLE IF NOT EXISTS actions ("
    " ts REAL NOT NULL, device TEXT NOT NULL, args TEXT NOT NULL,"
    " source TEXT NOT NULL, module TEXT NOT NULL, by TEXT NOT NULL,"
    " trigger TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS actions_device_ts ON actions (device, ts)",
    "CREATE INDEX IF NOT EXISTS actions_ts ON actions (ts)",
)


# The story is a small part of all events, its rows are spread over the
# whole file between the hidden ones. Read along events_layer_ts each row was
# another page of a database of several GB: on an SD card a week took up to
# half a minute after the page cache was dropped. These indexes contain
# the whole rows of the story, the queries read only them.
STORY_INDEXES = (
    "CREATE INDEX IF NOT EXISTS events_story ON events"
    " (ts, device, reading, value, category) WHERE layer = 'story'",
    "CREATE INDEX IF NOT EXISTS events_story_device ON events"
    " (device, ts, reading, value, category) WHERE layer = 'story'",
)


# hourly rows: the last value of hours written before it was stored is the
# average of the hour
HOURLY_COLUMNS = (
    "hour, device, reading, category, min, max, sum, n, COALESCE(last, sum / n)"
)
CARRY_DAYS = 31
# layers of events, see classify
LAYERS = ("story", "trend", "tech")
# events deleted at once by the cleanup, the lock is free in between
CLEANUP_CHUNK = 2000


def day_of(ts):
    return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def day_start(day):
    return datetime.datetime.strptime(day, "%Y-%m-%d").timestamp()


class Store:
    def __init__(self, path):
        self.path = path
        self._db = None
        self._lock = threading.Lock()

    def open(self, story_indexes=True):
        """story_indexes False: create_story_indexes is called later"""
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with self._lock:
            self._db = sqlite3.connect(self.path, check_same_thread=False)
            self._db.execute("PRAGMA journal_mode=WAL")
            # few writes on the SD card, a crash loses at most the last seconds
            self._db.execute("PRAGMA synchronous=NORMAL")
            for statement in SCHEMA:
                self._db.execute(statement)
            columns = [row[1] for row in self._db.execute("PRAGMA table_info(hourly)")]
            if "last" not in columns:
                # databases of versions before 2.14
                self._db.execute("ALTER TABLE hourly ADD COLUMN last REAL")
            self._db.commit()
        if story_indexes:
            self.create_story_indexes()

    def needs_story_indexes(self):
        """True for databases of versions before 2.27.5"""
        with self._lock:
            names = {
                row[0]
                for row in self._db.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'index'"
                )
            }
        return not {"events_story", "events_story_device"} <= names

    def create_story_indexes(self):
        """reads all events once, minutes on a database of several GB"""
        with self._lock:
            for statement in STORY_INDEXES:
                self._db.execute(statement)
            self._db.commit()

    def close(self):
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None

    def add(self, events, hourly, hidden, actions=()):
        """events: (ts, device, reading, value, layer, category)
        hourly: (hour, device, reading) -> [category, min, max, sum, n, last]
        hidden: day -> number of hidden events
        actions: (ts, device, args, source, module, by, trigger)"""
        with self._lock:
            db = self._db
            db.executemany("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)", events)
            db.executemany(
                "INSERT INTO actions VALUES (?, ?, ?, ?, ?, ?, ?)", list(actions)
            )
            db.executemany(
                "INSERT INTO hourly"
                " (hour, device, reading, category, min, max, sum, n, last)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT (device, reading, hour) DO UPDATE SET"
                " min = MIN(min, excluded.min), max = MAX(max, excluded.max),"
                " sum = sum + excluded.sum, n = n + excluded.n,"
                " last = excluded.last",
                [
                    (hour, device, reading, *values[:5], values[5])
                    for (hour, device, reading), values in hourly.items()
                ],
            )
            db.executemany(
                "INSERT INTO daily VALUES (?, ?) ON CONFLICT (day)"
                " DO UPDATE SET hidden = hidden + excluded.hidden",
                list(hidden.items()),
            )
            db.commit()

    def actions(self, start, end, devices=None):
        """(ts, device, args, source, module, by, trigger) sorted by ts"""
        with self._lock:
            if devices is None:
                return self._db.execute(
                    "SELECT ts, device, args, source, module, by, trigger"
                    " FROM actions WHERE ts >= ? AND ts < ? ORDER BY ts",
                    (start, end),
                ).fetchall()
            rows = []
            for device in sorted(set(devices)):
                rows += self._db.execute(
                    "SELECT ts, device, args, source, module, by, trigger"
                    " FROM actions WHERE device = ? AND ts >= ? AND ts < ?",
                    (device, start, end),
                ).fetchall()
            return sorted(rows)

    def last_actions(self, device, before, limit=10):
        """the newest set commands of a device before a time, newest first"""
        with self._lock:
            return self._db.execute(
                "SELECT ts, device, args, source, module, by, trigger FROM actions"
                " WHERE device = ? AND ts <= ? ORDER BY ts DESC LIMIT ?",
                (device, before, limit),
            ).fetchall()

    def last_events(self, device, before, limit=10, story_only=True):
        """the newest events of a device before a time, newest first:
        (ts, reading, value)"""
        layer = " AND layer = 'story'" if story_only else ""
        with self._lock:
            return self._db.execute(
                "SELECT ts, reading, value FROM events WHERE device = ?"
                " AND ts <= ?" + layer + " ORDER BY ts DESC LIMIT ?",
                (device, before, limit),
            ).fetchall()

    def story(self, start, end):
        with self._lock:
            return self._db.execute(
                "SELECT ts, device, reading, value, category"
                " FROM events INDEXED BY events_story"
                " WHERE layer = 'story' AND ts >= ? AND ts < ? ORDER BY ts",
                (start, end),
            ).fetchall()

    def device_story(self, device, start, end):
        with self._lock:
            return self._db.execute(
                "SELECT ts, device, reading, value, category FROM events"
                " WHERE layer = 'story' AND device = ? AND ts >= ? AND ts < ?"
                " ORDER BY ts",
                (device, start, end),
            ).fetchall()

    def device_hourly(self, device, start, end):
        with self._lock:
            return self._db.execute(
                f"SELECT {HOURLY_COLUMNS}"
                " FROM hourly WHERE device = ? AND hour >= ? AND hour < ?"
                " ORDER BY hour",
                (device, int(start), int(end)),
            ).fetchall()

    def values_before(self, start, devices=None):
        """last hourly row of each reading in the 31 days before start: the
        value a reading still had at start if FHEM only sends changes.
        devices: name or names of the devices, None for all"""
        if devices is None:
            with self._lock:
                rows = self._db.execute(
                    f"SELECT {HOURLY_COLUMNS}, MAX(hour) FROM hourly"
                    " WHERE hour < ? AND hour >= ? GROUP BY device, reading",
                    (int(start), int(start) - CARRY_DAYS * 86400),
                ).fetchall()
            return [row[:-1] for row in rows]
        if isinstance(devices, str):
            devices = [devices]
        result = []
        with self._lock:
            db = self._db
            for device in sorted(devices):
                # readings one after the other along the primary key: a few
                # lookups per reading instead of reading 31 days of all
                reading = ""
                while True:
                    row = db.execute(
                        "SELECT reading FROM hourly WHERE device = ? AND reading > ?"
                        " ORDER BY reading LIMIT 1",
                        (device, reading),
                    ).fetchone()
                    if row is None:
                        break
                    reading = row[0]
                    last = db.execute(
                        f"SELECT {HOURLY_COLUMNS} FROM hourly WHERE device = ?"
                        " AND reading = ? AND hour < ? AND hour >= ?"
                        " ORDER BY hour DESC LIMIT 1",
                        (
                            device,
                            reading,
                            int(start),
                            int(start) - CARRY_DAYS * 86400,
                        ),
                    ).fetchone()
                    if last is not None:
                        result.append(last)
        return result

    def prune(self, skip):
        """delete events and hourly values matching the regexp skip of
        "device:reading: value" (searched like FHEM does) -> (events, hourly values) deleted
        """
        with self._lock:
            db = self._db
            pairs = db.execute("SELECT DISTINCT device, reading FROM events").fetchall()
            events = 0
            for device, reading in pairs:
                values = db.execute(
                    "SELECT DISTINCT value FROM events WHERE device = ? AND reading = ?",
                    (device, reading),
                ).fetchall()
                gone = [
                    (device, reading, value)
                    for (value,) in values
                    if skip.search(f"{device}:{reading}: {value}")
                ]
                for row in gone:
                    events += db.execute(
                        "DELETE FROM events WHERE device = ? AND reading = ?"
                        " AND value = ?",
                        row,
                    ).rowcount
            # curves: a rule which doesn't depend on the value
            hourly = db.execute(
                "SELECT DISTINCT device, reading FROM hourly"
            ).fetchall()
            hours = 0
            for device, reading in hourly:
                if skip.search(f"{device}:{reading}: "):
                    hours += db.execute(
                        "DELETE FROM hourly WHERE device = ? AND reading = ?",
                        (device, reading),
                    ).rowcount
            db.commit()
        return events, hours

    def details(self, start, end, limit=500):
        with self._lock:
            return self._db.execute(
                "SELECT ts, device, reading, value, layer FROM events"
                " WHERE layer IN ('trend', 'tech') AND ts >= ? AND ts < ?"
                " ORDER BY ts DESC LIMIT ?",
                (start, end, limit),
            ).fetchall()

    def noisy(self, start, end, limit=50):
        """hidden events stored between start and end: (number of all,
        [(device, reading, number, last value)]), the most frequent first"""
        with self._lock:
            total = self._db.execute(
                "SELECT COUNT(*) FROM events"
                " WHERE layer IN ('trend', 'tech') AND ts >= ? AND ts < ?",
                (start, end),
            ).fetchone()[0]
            # SQLite returns the value of the row with MAX(ts)
            rows = self._db.execute(
                "SELECT device, reading, COUNT(*) AS n, value, MAX(ts) FROM events"
                " WHERE layer IN ('trend', 'tech') AND ts >= ? AND ts < ?"
                " GROUP BY device, reading ORDER BY n DESC, device, reading"
                " LIMIT ?",
                (start, end, limit),
            ).fetchall()
        return total, [row[:4] for row in rows]

    def hourly(self, start, end):
        with self._lock:
            return self._db.execute(
                f"SELECT {HOURLY_COLUMNS}"
                " FROM hourly WHERE hour >= ? AND hour < ? ORDER BY hour",
                (int(start), int(end)),
            ).fetchall()

    def hidden(self, first_day, last_day):
        with self._lock:
            return dict(
                self._db.execute(
                    "SELECT day, hidden FROM daily WHERE day >= ? AND day <= ?",
                    (first_day, last_day),
                ).fetchall()
            )

    def absence_changed(self, ts, absent):
        with self._lock:
            open_absence = self._db.execute(
                "SELECT start FROM absences WHERE end IS NULL"
            ).fetchone()
            if absent and open_absence is None:
                self._db.execute("INSERT INTO absences VALUES (?, NULL)", (ts,))
            elif not absent and open_absence is not None:
                self._db.execute(
                    "UPDATE absences SET end = ? WHERE start = ?",
                    (ts, open_absence[0]),
                )
            self._db.commit()

    def absences(self, start, end):
        with self._lock:
            return self._db.execute(
                "SELECT start, end FROM absences WHERE start < ?"
                " AND (end IS NULL OR end > ?) ORDER BY start",
                (end, start),
            ).fetchall()

    def long_absences(self, min_seconds, limit=10):
        now = time.time()
        with self._lock:
            return self._db.execute(
                "SELECT start, end FROM absences"
                " WHERE COALESCE(end, ?) - start >= ? ORDER BY start DESC LIMIT ?",
                (now, min_seconds, limit),
            ).fetchall()

    def frequent(self):
        with self._lock:
            return set(self._db.execute("SELECT device, reading FROM frequent"))

    def add_frequent(self, device, reading):
        with self._lock:
            self._db.execute(
                "INSERT OR IGNORE INTO frequent VALUES (?, ?)", (device, reading)
            )
            self._db.commit()

    def forget_frequent(self, device, reading):
        with self._lock:
            self._db.execute(
                "DELETE FROM frequent WHERE device = ? AND reading = ?",
                (device, reading),
            )
            self._db.commit()

    def first_ts(self):
        # per layer along the index instead of reading all events
        with self._lock:
            values = [
                self._db.execute(
                    "SELECT MIN(ts) FROM events WHERE layer = ?", (layer,)
                ).fetchone()[0]
                for layer in LAYERS
            ]
        values = [v for v in values if v is not None]
        return min(values) if values else None

    def cleanup(self, details_days, story_days):
        """delete everything older than the attributes keep_*days at once,
        timeline.cleanup_loop uses cleanup_step"""
        while self.cleanup_step(details_days, story_days):
            pass

    def cleanup_step(self, details_days, story_days, limit=CLEANUP_CHUNK):
        """delete at most limit old events -> number deleted, 0 when done.
        Along the index per layer and in small chunks: on a database of
        several GB one DELETE over all events read the whole file and held the
        lock for minutes, the timeline couldn't be loaded meanwhile."""
        now = time.time()
        details_end = now - details_days * 86400
        story_end = now - story_days * 86400
        with self._lock:
            db = self._db
            for layer in LAYERS:
                end = story_end if layer == "story" else max(details_end, story_end)
                deleted = db.execute(
                    "DELETE FROM events WHERE rowid IN (SELECT rowid FROM events"
                    " WHERE layer = ? AND ts < ? LIMIT ?)",
                    (layer, end, limit),
                ).rowcount
                if deleted:
                    db.commit()
                    return deleted
            deleted = db.execute(
                "DELETE FROM actions WHERE rowid IN (SELECT rowid FROM actions"
                " WHERE ts < ? LIMIT ?)",
                (story_end, limit),
            ).rowcount
            if deleted:
                db.commit()
                return deleted
            deleted = db.execute(
                "DELETE FROM hourly WHERE rowid IN (SELECT rowid FROM hourly"
                " WHERE hour < ? LIMIT ?)",
                (int(story_end), limit),
            ).rowcount
            if deleted:
                db.commit()
                return deleted
            db.execute("DELETE FROM daily WHERE day < ?", (day_of(story_end),))
            db.execute(
                "DELETE FROM absences WHERE end IS NOT NULL AND end < ?",
                (story_end,),
            )
            db.commit()
        return 0

    def size(self):
        try:
            return sum(
                os.path.getsize(self.path + suffix)
                for suffix in ("", "-wal")
                if os.path.exists(self.path + suffix)
            )
        except OSError:
            return 0
