"""SQLite storage of the timeline. All methods are blocking, call them with
utils.run_blocking. One connection, used by one thread at a time."""

import datetime
import os
import sqlite3
import threading
import time

SCHEMA = (
    # device, reading, layer and category of the events once per series
    # instead of as text in every row: half the size of the database, the
    # queries read half as many pages from the SD card
    "CREATE TABLE IF NOT EXISTS series ("
    " id INTEGER PRIMARY KEY, device TEXT NOT NULL, reading TEXT NOT NULL,"
    " layer TEXT NOT NULL, category TEXT NOT NULL,"
    " UNIQUE (device, reading, layer, category))",
    # one table per layer (story, trend, tech): the story lies together in
    # its own pages instead of spread over the whole file between the hidden
    # events
    *(
        statement
        for layer in ("story", "trend", "tech")
        for statement in (
            f"CREATE TABLE IF NOT EXISTS ev_{layer} ("
            " ts REAL NOT NULL, series INTEGER NOT NULL, value TEXT NOT NULL)",
            f"CREATE INDEX IF NOT EXISTS ev_{layer}_ts ON ev_{layer} (ts)",
            f"CREATE INDEX IF NOT EXISTS ev_{layer}_series_ts"
            f" ON ev_{layer} (series, ts)",
        )
    ),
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
    # readings which are tech because they change too often, busy: when they
    # last did
    "CREATE TABLE IF NOT EXISTS frequent ("
    " device TEXT NOT NULL, reading TEXT NOT NULL, busy REAL,"
    " PRIMARY KEY (device, reading))",
    # set commands with who issued them: source user/fhempy/auto, module (client
    # TYPE, DOIF, notify...), by (FHEMWEB, the DOIF, the fhempy device) and
    # trigger ("device: event" or "timer") of fhempy_setSource
    "CREATE TABLE IF NOT EXISTS actions ("
    " ts REAL NOT NULL, device TEXT NOT NULL, args TEXT NOT NULL,"
    " source TEXT NOT NULL, module TEXT NOT NULL, by TEXT NOT NULL,"
    " trigger TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS actions_device_ts ON actions (device, ts)",
    "CREATE INDEX IF NOT EXISTS actions_ts ON actions (ts)",
    "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)",
)

# Databases of versions before 2.28 have all events in the table events with
# device, reading, layer and category as text in each row. migrate_step moves
# them into the series tables in small chunks in the background; until then
# the queries read both.
LEGACY_TABLE = "events"
LEGACY_STORY_INDEX = "events_story"
# all events with device, reading, layer and category as text, for other
# modules which read the database (doif_editor history, habits import)
EVENTS_VIEW = "all_events"


def events_view_sql(legacy):
    parts = [
        f"SELECT e.ts AS ts, s.device AS device, s.reading AS reading,"
        f" e.value AS value, s.layer AS layer, s.category AS category"
        f" FROM ev_{layer} e JOIN series s ON s.id = e.series"
        for layer in ("story", "trend", "tech")
    ]
    if legacy:
        parts.append(
            f"SELECT ts, device, reading, value, layer, category FROM {LEGACY_TABLE}"
        )
    return f"CREATE VIEW {EVENTS_VIEW} AS " + " UNION ALL ".join(parts)


def events_source(db):
    """name of the table with all events in a timeline database opened by
    another module: the view of 2.28, else the table of older versions"""
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_master")}
    return EVENTS_VIEW if EVENTS_VIEW in names else LEGACY_TABLE


# hourly rows: the last value of hours written before it was stored is the
# average of the hour
HOURLY_COLUMNS = (
    "hour, device, reading, category, min, max, sum, n, COALESCE(last, sum / n)"
)
CARRY_DAYS = 31
# layers of events, see classify
LAYERS = ("story", "trend", "tech")
HIDDEN_LAYERS = ("trend", "tech")
# events deleted at once by the cleanup, the lock is free in between
CLEANUP_CHUNK = 2000
# old events moved into the series tables at once
MIGRATE_CHUNK = 2000


# events read before or after a period to find when something still on was
# switched on or off, devices may repeat their state in between
CONTEXT_EVENTS = 20


def day_of(ts):
    return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def day_start(day):
    return datetime.datetime.strptime(day, "%Y-%m-%d").timestamp()


def table(layer):
    if layer not in LAYERS:
        raise ValueError(f"unknown layer {layer}")
    return f"ev_{layer}"


class Store:
    def __init__(self, path):
        self.path = path
        self._db = None
        self._lock = threading.Lock()
        # (device, reading, layer, category) -> id and back
        self._series = {}
        self._series_by_id = {}
        # the old table events still has rows, see migrate_step
        self._legacy = False
        self._legacy_story_index = False

    def open(self):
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
            columns = [
                row[1] for row in self._db.execute("PRAGMA table_info(frequent)")
            ]
            if "busy" not in columns:
                # hidden for good before, now until they are quiet for a while
                self._db.execute("ALTER TABLE frequent ADD COLUMN busy REAL")
                self._db.execute("UPDATE frequent SET busy = ?", (time.time(),))
            self._db.commit()
            for row in self._db.execute(
                "SELECT id, device, reading, layer, category FROM series"
            ):
                self._series[row[1:]] = row[0]
                self._series_by_id[row[0]] = row[1:]
            self._check_legacy()
            self._create_view()

    def _create_view(self):
        self._db.execute(f"DROP VIEW IF EXISTS {EVENTS_VIEW}")
        self._db.execute(events_view_sql(self._legacy))
        self._db.commit()

    def _check_legacy(self):
        names = {row[0] for row in self._db.execute("SELECT name FROM sqlite_master")}
        self._legacy = LEGACY_TABLE in names
        self._legacy_story_index = LEGACY_STORY_INDEX in names

    def needs_migration(self):
        """True while events of a version before 2.28 still have to be moved"""
        with self._lock:
            return self._legacy

    def close(self):
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None

    def _series_id(self, device, reading, layer, category):
        key = (device, reading, layer, category)
        sid = self._series.get(key)
        if sid is None:
            sid = self._db.execute(
                "INSERT INTO series (device, reading, layer, category)"
                " VALUES (?, ?, ?, ?)",
                key,
            ).lastrowid
            self._series[key] = sid
            self._series_by_id[sid] = key
        return sid

    def _insert_events(self, events):
        rows = {layer: [] for layer in LAYERS}
        for ts, device, reading, value, layer, category in events:
            rows[layer].append(
                (ts, self._series_id(device, reading, layer, category), value)
            )
        for layer, values in rows.items():
            if values:
                self._db.executemany(
                    f"INSERT INTO {table(layer)} VALUES (?, ?, ?)", values
                )

    def _ids(self, device=None, layers=LAYERS, reading=None):
        """series ids per layer of a device (all devices: None)"""
        result = {layer: [] for layer in layers}
        for key, sid in self._series.items():
            if key[2] in result and device in (None, key[0]):
                if reading is None or key[1] == reading:
                    result[key[2]].append(sid)
        return result

    def add(self, events, hourly, hidden, actions=()):
        """events: (ts, device, reading, value, layer, category)
        hourly: (hour, device, reading) -> [category, min, max, sum, n, last]
        hidden: day -> number of hidden events
        actions: (ts, device, args, source, module, by, trigger)"""
        with self._lock:
            db = self._db
            self._insert_events(events)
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

    def migrate_step(self, limit=MIGRATE_CHUNK):
        """move at most limit events of the old table into the series tables
        -> number moved, 0 when done. Insert and delete in one transaction,
        an interrupted migration continues where it stopped."""
        with self._lock:
            if not self._legacy:
                return 0
            db = self._db
            rows = db.execute(
                "SELECT rowid, ts, device, reading, value, layer, category"
                f" FROM {LEGACY_TABLE} ORDER BY rowid LIMIT ?",
                (limit,),
            ).fetchall()
            if not rows:
                for name in (
                    "events_story",
                    "events_story_device",
                    "events_layer_ts",
                    "events_device_ts",
                ):
                    db.execute(f"DROP INDEX IF EXISTS {name}")
                db.execute(f"DROP VIEW IF EXISTS {EVENTS_VIEW}")
                db.execute(f"DROP TABLE IF EXISTS {LEGACY_TABLE}")
                db.execute(
                    "INSERT OR REPLACE INTO meta VALUES ('migrated', ?)",
                    (str(time.time()),),
                )
                db.commit()
                self._check_legacy()
                self._create_view()
                return 0
            self._insert_events([row[1:] for row in rows if row[5] in LAYERS])
            db.execute(f"DELETE FROM {LEGACY_TABLE} WHERE rowid <= ?", (rows[-1][0],))
            db.commit()
            return len(rows)

    def free_pages(self):
        """(free pages, page size): space the migration and cleanup freed"""
        with self._lock:
            free = self._db.execute("PRAGMA freelist_count").fetchone()[0]
            size = self._db.execute("PRAGMA page_size").fetchone()[0]
        return free, size

    def compact(self):
        """gives the freed space back to the file system: VACUUM INTO a copy
        next to the file (not into /tmp, often a small RAM disk), then the
        copy replaces the file. Holds the lock the whole time (the gets
        answer loading meanwhile)."""
        target = self.path + ".compact"
        with self._lock:
            if os.path.exists(target):
                os.remove(target)
            self._db.commit()
            self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            self._db.execute("VACUUM INTO ?", (target,))
            self._db.close()
            self._db = None
            try:
                os.replace(target, self.path)
                for suffix in ("-wal", "-shm"):
                    if os.path.exists(self.path + suffix):
                        os.remove(self.path + suffix)
            finally:
                self._db = sqlite3.connect(self.path, check_same_thread=False)
                self._db.execute("PRAGMA journal_mode=WAL")
                self._db.execute("PRAGMA synchronous=NORMAL")
            self._db.execute(
                "INSERT OR REPLACE INTO meta VALUES ('compacted', ?)",
                (str(time.time()),),
            )
            self._db.commit()

    def meta(self, key):
        with self._lock:
            row = self._db.execute(
                "SELECT value FROM meta WHERE key = ?", (key,)
            ).fetchone()
        return row[0] if row else None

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
        layers = ("story",) if story_only else LAYERS
        rows = []
        with self._lock:
            for layer, ids in self._ids(device, layers).items():
                for sid in ids:
                    rows += [
                        (ts, self._series_by_id[sid][1], value)
                        for ts, value in self._db.execute(
                            f"SELECT ts, value FROM {table(layer)}"
                            " WHERE series = ? AND ts <= ?"
                            " ORDER BY ts DESC LIMIT ?",
                            (sid, before, limit),
                        )
                    ]
            if self._legacy:
                layer = " AND layer = 'story'" if story_only else ""
                rows += self._db.execute(
                    f"SELECT ts, reading, value FROM {LEGACY_TABLE}"
                    " WHERE device = ? AND ts <= ?"
                    + layer
                    + " ORDER BY ts DESC LIMIT ?",
                    (device, before, limit),
                ).fetchall()
        rows.sort(key=lambda row: row[0], reverse=True)
        return rows[:limit]

    def _story_rows(self, where, args):
        """(ts, device, reading, value, category) of ev_story"""
        result = []
        for ts, sid, value in self._db.execute(
            f"SELECT ts, series, value FROM ev_story WHERE {where}", args
        ):
            device, reading, _, category = self._series_by_id[sid]
            result.append((ts, device, reading, value, category))
        return result

    def story(self, start, end):
        with self._lock:
            rows = self._story_rows("ts >= ? AND ts < ?", (start, end))
            if self._legacy:
                indexed = (
                    f" INDEXED BY {LEGACY_STORY_INDEX}"
                    if self._legacy_story_index
                    else ""
                )
                rows += self._db.execute(
                    "SELECT ts, device, reading, value, category"
                    f" FROM {LEGACY_TABLE}{indexed}"
                    " WHERE layer = 'story' AND ts >= ? AND ts < ?",
                    (start, end),
                ).fetchall()
        # like the old index (ts, device, reading, value, category)
        return sorted(rows)

    def device_story(self, device, start, end):
        with self._lock:
            rows = []
            for sid in self._ids(device, ("story",))["story"]:
                rows += self._story_rows(
                    "series = ? AND ts >= ? AND ts < ?", (sid, start, end)
                )
            if self._legacy:
                rows += self._db.execute(
                    "SELECT ts, device, reading, value, category"
                    f" FROM {LEGACY_TABLE}"
                    " WHERE layer = 'story' AND device = ? AND ts >= ? AND ts < ?",
                    (device, start, end),
                ).fetchall()
        return sorted(rows)

    def story_around(self, device, reading, ts, after, limit=CONTEXT_EVENTS):
        """the story events of a reading next to ts, the nearest first: before
        ts, or from ts on with after. Rows like story()"""
        rows = []
        where = "ts >= ? ORDER BY ts" if after else "ts < ? ORDER BY ts DESC"
        with self._lock:
            for sid in self._ids(device, ("story",), reading)["story"]:
                rows += self._story_rows(
                    f"series = ? AND {where} LIMIT ?", (sid, ts, limit)
                )
            if self._legacy:
                rows += self._db.execute(
                    f"SELECT ts, device, reading, value, category FROM {LEGACY_TABLE}"
                    f" WHERE layer = 'story' AND device = ? AND reading = ? AND {where}"
                    " LIMIT ?",
                    (device, reading, ts, limit),
                ).fetchall()
        return sorted(rows, key=lambda row: row[0], reverse=not after)[:limit]

    def story_series(self):
        """(device, reading) of all readings with story events"""
        with self._lock:
            found = {key[:2] for key in self._series if key[2] == "story"}
            if self._legacy:
                found |= set(
                    self._db.execute(
                        f"SELECT DISTINCT device, reading FROM {LEGACY_TABLE}"
                        " WHERE layer = 'story'"
                    )
                )
        return sorted(found)

    def newest_story(self, device, reading, limit):
        """the newest story events of a reading, sorted by ts like story(), and
        True if there are older ones"""
        rows = []
        with self._lock:
            for sid in self._ids(device, ("story",), reading)["story"]:
                rows += self._story_rows(
                    "series = ? ORDER BY ts DESC LIMIT ?", (sid, limit + 1)
                )
            if self._legacy:
                rows += self._db.execute(
                    f"SELECT ts, device, reading, value, category FROM {LEGACY_TABLE}"
                    " WHERE layer = 'story' AND device = ? AND reading = ?"
                    " ORDER BY ts DESC LIMIT ?",
                    (device, reading, limit + 1),
                ).fetchall()
        rows.sort()
        return rows[-limit:], len(rows) > limit

    def device_hourly(self, device, start, end):
        with self._lock:
            return self._db.execute(
                f"SELECT {HOURLY_COLUMNS}"
                " FROM hourly WHERE device = ? AND hour >= ? AND hour < ?"
                " ORDER BY hour",
                (device, int(start), int(end)),
            ).fetchall()

    def recorded_readings(self, device):
        """names of the readings of a device with events"""
        with self._lock:
            names = {key[1] for key in self._series if key[0] == device}
            if self._legacy:
                names |= {
                    row[0]
                    for row in self._db.execute(
                        f"SELECT DISTINCT reading FROM {LEGACY_TABLE} WHERE device = ?",
                        (device,),
                    )
                }
        return names

    def _reading_sources(self, device, reading):
        """(table, condition, arguments) of all events of a reading"""
        sources = [
            (table(layer), "series = ?", (sid,))
            for layer, ids in self._ids(device, LAYERS, reading).items()
            for sid in ids
        ]
        if self._legacy:
            sources.append(
                (LEGACY_TABLE, "device = ? AND reading = ?", (device, reading))
            )
        return sources

    def reading_span(self, device, reading, start, end):
        """(time of the first event, of the first hourly row, number of events
        between start and end), times None if there are none"""
        first, count = [], 0
        with self._lock:
            for name, where, args in self._reading_sources(device, reading):
                first.append(
                    self._db.execute(
                        f"SELECT MIN(ts) FROM {name} WHERE {where}", args
                    ).fetchone()[0]
                )
                count += self._db.execute(
                    f"SELECT COUNT(*) FROM {name} WHERE {where} AND ts >= ? AND ts < ?",
                    (*args, start, end),
                ).fetchone()[0]
            hour = self._db.execute(
                "SELECT MIN(hour) FROM hourly WHERE device = ? AND reading = ?",
                (device, reading),
            ).fetchone()[0]
        return min((ts for ts in first if ts is not None), default=None), hour, count

    def reading_events(self, device, reading, start, end):
        """[(ts, value)] of a reading, with the last event before start"""
        rows, before = [], []
        with self._lock:
            for name, where, args in self._reading_sources(device, reading):
                before += self._db.execute(
                    f"SELECT ts, value FROM {name} WHERE {where} AND ts < ?"
                    " ORDER BY ts DESC LIMIT 1",
                    (*args, start),
                ).fetchall()
                rows += self._db.execute(
                    f"SELECT ts, value FROM {name}"
                    f" WHERE {where} AND ts >= ? AND ts < ?",
                    (*args, start, end),
                ).fetchall()
        return ([max(before)] if before else []) + sorted(rows)

    def reading_hourly(self, device, reading, start, end):
        """[(hour, min, max, average)] of a reading"""
        with self._lock:
            return self._db.execute(
                "SELECT hour, min, max, sum / n FROM hourly WHERE device = ?"
                " AND reading = ? AND hour >= ? AND hour < ? ORDER BY hour",
                (device, reading, int(start), int(end)),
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
            events = 0
            for (device, reading, layer, _), sid in list(self._series.items()):
                values = db.execute(
                    f"SELECT DISTINCT value FROM {table(layer)} WHERE series = ?",
                    (sid,),
                ).fetchall()
                for (value,) in values:
                    if skip.search(f"{device}:{reading}: {value}"):
                        events += db.execute(
                            f"DELETE FROM {table(layer)}"
                            " WHERE series = ? AND value = ?",
                            (sid, value),
                        ).rowcount
            if self._legacy:
                pairs = db.execute(
                    f"SELECT DISTINCT device, reading FROM {LEGACY_TABLE}"
                ).fetchall()
                for device, reading in pairs:
                    values = db.execute(
                        f"SELECT DISTINCT value FROM {LEGACY_TABLE}"
                        " WHERE device = ? AND reading = ?",
                        (device, reading),
                    ).fetchall()
                    for (value,) in values:
                        if skip.search(f"{device}:{reading}: {value}"):
                            events += db.execute(
                                f"DELETE FROM {LEGACY_TABLE} WHERE device = ?"
                                " AND reading = ? AND value = ?",
                                (device, reading, value),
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
        """hidden events, newest first: (ts, device, reading, value, layer)"""
        rows = []
        with self._lock:
            for layer in HIDDEN_LAYERS:
                for ts, sid, value in self._db.execute(
                    f"SELECT ts, series, value FROM {table(layer)}"
                    " WHERE ts >= ? AND ts < ? ORDER BY ts DESC LIMIT ?",
                    (start, end, limit),
                ):
                    device, reading = self._series_by_id[sid][:2]
                    rows.append((ts, device, reading, value, layer))
            if self._legacy:
                rows += self._db.execute(
                    f"SELECT ts, device, reading, value, layer FROM {LEGACY_TABLE}"
                    " WHERE layer IN ('trend', 'tech') AND ts >= ? AND ts < ?"
                    " ORDER BY ts DESC LIMIT ?",
                    (start, end, limit),
                ).fetchall()
        rows.sort(key=lambda row: row[0], reverse=True)
        return rows[:limit]

    def noisy(self, start, end, limit=50):
        """hidden events stored between start and end: (number of all,
        [(device, reading, number, last value)]), the most frequent first"""
        # (device, reading) -> [number, last value, ts of the last value]
        found = {}

        def count(device, reading, n, value, last):
            entry = found.setdefault((device, reading), [0, None, None])
            entry[0] += n
            if entry[2] is None or last > entry[2]:
                entry[1], entry[2] = value, last

        with self._lock:
            for layer in HIDDEN_LAYERS:
                # SQLite returns the value of the row with MAX(ts)
                for sid, n, value, last in self._db.execute(
                    f"SELECT series, COUNT(*), value, MAX(ts) FROM {table(layer)}"
                    " WHERE ts >= ? AND ts < ? GROUP BY series",
                    (start, end),
                ):
                    count(*self._series_by_id[sid][:2], n, value, last)
            if self._legacy:
                for row in self._db.execute(
                    f"SELECT device, reading, COUNT(*), value, MAX(ts) FROM {LEGACY_TABLE}"
                    " WHERE layer IN ('trend', 'tech') AND ts >= ? AND ts < ?"
                    " GROUP BY device, reading",
                    (start, end),
                ):
                    count(*row)
        total = sum(entry[0] for entry in found.values())
        rows = sorted(
            (
                (device, reading, n, value)
                for (device, reading), (n, value, _) in found.items()
            ),
            key=lambda row: (-row[2], row[0], row[1]),
        )
        return total, rows[:limit]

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
        """-> start of the absence which ended now, else None"""
        ended = None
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
                ended = open_absence[0]
            self._db.commit()
        return ended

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
        """(device, reading) -> when it last changed too often"""
        with self._lock:
            return {
                (device, reading): busy or 0
                for device, reading, busy in self._db.execute(
                    "SELECT device, reading, busy FROM frequent"
                )
            }

    def add_frequent(self, device, reading, busy):
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO frequent (device, reading, busy)"
                " VALUES (?, ?, ?)",
                (device, reading, busy),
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
                self._db.execute(f"SELECT MIN(ts) FROM {table(layer)}").fetchone()[0]
                for layer in LAYERS
            ]
            if self._legacy:
                values += [
                    self._db.execute(
                        f"SELECT MIN(ts) FROM {LEGACY_TABLE} WHERE layer = ?",
                        (layer,),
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
                    f"DELETE FROM {table(layer)} WHERE rowid IN (SELECT rowid"
                    f" FROM {table(layer)} WHERE ts < ? LIMIT ?)",
                    (end, limit),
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
