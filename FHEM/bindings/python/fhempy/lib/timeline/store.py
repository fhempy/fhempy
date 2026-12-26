"""SQLite storage of the timeline. All methods are blocking, call them with
utils.run_blocking. One connection, used by one thread at a time."""

import datetime
import heapq
import math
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
    # New events and hourly values are only appended here, each flush writes a
    # few pages. Hundreds of readings are spread over as many pages of the
    # sorted tables: writing them there every minute was more than 1 GB a day
    # for 4 MB of data. merge() moves them there a few times a day.
    "CREATE TABLE IF NOT EXISTS recent ("
    " ts REAL NOT NULL, series INTEGER NOT NULL, value TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS recent_hourly ("
    " hour INTEGER NOT NULL, series INTEGER NOT NULL, min REAL, max REAL,"
    " sum REAL, n INTEGER, last REAL)",
    # the story lies together in its own pages
    "CREATE TABLE IF NOT EXISTS ev_story ("
    " ts REAL NOT NULL, series INTEGER NOT NULL, value TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS ev_story_ts ON ev_story (ts)",
    "CREATE INDEX IF NOT EXISTS ev_story_series_ts ON ev_story (series, ts)",
    # hidden events sorted by day (UTC, days since 1970) and reading: a day is
    # written and deleted in one piece, a reading of a day is read in one piece
    *(
        f"CREATE TABLE IF NOT EXISTS day_{layer} ("
        " day INTEGER NOT NULL, series INTEGER NOT NULL, ts REAL NOT NULL,"
        " n INTEGER NOT NULL, value TEXT NOT NULL,"
        " PRIMARY KEY (day, series, ts, n)) WITHOUT ROWID"
        for layer in ("trend", "tech")
    ),
    # days with events in these tables
    "CREATE TABLE IF NOT EXISTS days ("
    " layer TEXT NOT NULL, day INTEGER NOT NULL, PRIMARY KEY (layer, day))",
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
# them in small chunks in the background; until then the queries read both.
LEGACY_TABLE = "events"
LEGACY_STORY_INDEX = "events_story"
# Versions before the tables per day have the hidden events in ev_trend and
# ev_tech. move_step copies them, everything before the time in meta
# (moved_<layer>) is done; the queries read the rest from the old table.
# all events with device, reading, layer and category as text, for other
# modules which read the database (doif_editor history, habits import)
EVENTS_VIEW = "all_events"
# the same for the hourly values. An hour can have several rows (sum, n, min
# and max of a part of it), the one with the highest seq has the last value
HOURLY_VIEW = "all_hourly"
HOURLY_VIEW_SQL = (
    f"CREATE VIEW {HOURLY_VIEW} AS"
    " SELECT hour, device, reading, category, min, max, sum, n,"
    " COALESCE(last, sum / n) AS last, 0 AS seq FROM hourly"
    " UNION ALL"
    " SELECT r.hour, s.device, s.reading, s.category, r.min, r.max, r.sum, r.n,"
    " r.last, r.rowid FROM recent_hourly r CROSS JOIN series s ON s.id = r.series"
)
EVENT_COLUMNS = (
    "e.ts AS ts, s.device AS device, s.reading AS reading,"
    " e.value AS value, s.layer AS layer, s.category AS category"
)


def events_view_sql(old_layers, legacy):
    parts = [
        # CROSS JOIN: SQLite keeps this order, one look at recent
        f"SELECT {EVENT_COLUMNS} FROM recent e CROSS JOIN series s ON s.id = e.series",
        f"SELECT {EVENT_COLUMNS} FROM ev_story e JOIN series s ON s.id = e.series",
    ]
    for layer in HIDDEN_LAYERS:
        # a few lookups per reading instead of all events of all days
        parts.append(
            f"SELECT {EVENT_COLUMNS} FROM series s CROSS JOIN days d"
            f" CROSS JOIN day_{layer} e ON e.day = d.day AND e.series = s.id"
            f" WHERE s.layer = '{layer}' AND d.layer = '{layer}'"
        )
    for layer in old_layers:
        parts.append(
            f"SELECT {EVENT_COLUMNS} FROM ev_{layer} e JOIN series s"
            " ON s.id = e.series WHERE e.ts >= COALESCE((SELECT CAST(value AS REAL)"
            f" FROM meta WHERE key = 'moved_{layer}'), 0)"
        )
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


def hourly_source(db):
    """name of the table with all hourly values, see events_source"""
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_master")}
    return HOURLY_VIEW if HOURLY_VIEW in names else "hourly"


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
# events of versions before 2.28 moved at once
MIGRATE_CHUNK = 2000
# recent events are merged into the sorted tables when there are that many or
# the oldest one is that old (s)
MERGE_ROWS = 50_000
MERGE_SECONDS = 6 * 3600
# hidden events of older versions copied at once
MOVE_ROWS = 50_000
# page cache while many events are written in one transaction (KiB): with the
# usual 2 MB pages are written several times
MERGE_CACHE = 16_000
DAY = 86400


# events read before or after a period to find when something still on was
# switched on or off, devices may repeat their state in between
CONTEXT_EVENTS = 20


def day_of(ts):
    return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def day_start(day):
    return datetime.datetime.strptime(day, "%Y-%m-%d").timestamp()


def day_number(ts):
    return int(ts // DAY)


def add_hour(hours, key, values):
    """adds [category, min, max, sum, n, last] to the ones of the same hour"""
    known = hours.get(key)
    if known is None:
        hours[key] = list(values)
        return
    known[1] = min(known[1], values[1])
    known[2] = max(known[2], values[2])
    known[3] += values[3]
    known[4] += values[4]
    known[5] = values[5]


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
        # layers with an old table ev_<layer> -> everything before this time
        # is copied, see move_step
        self._old = {}
        # layer -> sorted days with events in day_<layer>
        self._days = {layer: [] for layer in HIDDEN_LAYERS}
        # what the tables recent and recent_hourly have: the story events and
        # the hourly values (hour, device, reading) -> [category, min, max,
        # sum, n, last], number of events and time of the oldest one
        self._recent_story = []
        self._recent_hours = {}
        self._recent_count = 0
        self._recent_first = None
        # (first day, first event) of the hidden events
        self._first_hidden = {}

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
            for layer, day in self._db.execute("SELECT layer, day FROM days"):
                self._days[layer].append(day)
            for days in self._days.values():
                days.sort()
            self._load_recent()
            self._create_view()

    def _load_recent(self):
        """what the last run didn't merge"""
        self._recent_count, self._recent_first = self._db.execute(
            "SELECT COUNT(*), MIN(ts) FROM recent"
        ).fetchone()
        self._recent_story = self._db.execute(
            "SELECT r.ts, r.series, r.value FROM recent r CROSS JOIN series s"
            " ON s.id = r.series WHERE s.layer = 'story' ORDER BY r.rowid"
        ).fetchall()
        self._recent_hours = {}
        for hour, sid, *values in self._db.execute(
            "SELECT hour, series, min, max, sum, n, last FROM recent_hourly"
            " ORDER BY rowid"
        ):
            device, reading, _, category = self._series_by_id[sid]
            add_hour(self._recent_hours, (hour, device, reading), [category, *values])

    def _create_view(self):
        for name in (EVENTS_VIEW, HOURLY_VIEW):
            self._db.execute(f"DROP VIEW IF EXISTS {name}")
        self._db.execute(events_view_sql(self._old, self._legacy))
        self._db.execute(HOURLY_VIEW_SQL)
        self._db.commit()

    def _check_legacy(self):
        names = {row[0] for row in self._db.execute("SELECT name FROM sqlite_master")}
        self._legacy = LEGACY_TABLE in names
        self._legacy_story_index = LEGACY_STORY_INDEX in names
        self._old = {}
        for layer in HIDDEN_LAYERS:
            if f"ev_{layer}" in names:
                row = self._db.execute(
                    "SELECT value FROM meta WHERE key = ?", (f"moved_{layer}",)
                ).fetchone()
                self._old[layer] = float(row[0]) if row else 0.0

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
        """appends to the table recent, _remember after the commit"""
        rows = [
            (ts, self._series_id(device, reading, layer, category), value)
            for ts, device, reading, value, layer, category in events
        ]
        self._db.executemany("INSERT INTO recent VALUES (?, ?, ?)", rows)
        return rows

    def _remember(self, rows):
        if not rows:
            return
        self._recent_count += len(rows)
        first = min(row[0] for row in rows)
        if self._recent_first is None or first < self._recent_first:
            self._recent_first = first
        self._recent_story += [
            row for row in rows if self._series_by_id[row[1]][2] == "story"
        ]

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
            rows = self._insert_events(events)
            db.executemany(
                "INSERT INTO actions VALUES (?, ?, ?, ?, ?, ?, ?)", list(actions)
            )
            db.executemany(
                "INSERT INTO recent_hourly VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (hour, self._series_id(device, reading, "trend", v[0]), *v[1:])
                    for (hour, device, reading), v in hourly.items()
                ],
            )
            db.executemany(
                "INSERT INTO daily VALUES (?, ?) ON CONFLICT (day)"
                " DO UPDATE SET hidden = hidden + excluded.hidden",
                list(hidden.items()),
            )
            db.commit()
            self._remember(rows)
            for key, values in hourly.items():
                add_hour(self._recent_hours, key, values)

    def merge_due(self, now=None):
        """True if the recent events should be moved into the sorted tables"""
        with self._lock:
            if self._recent_first is None:
                return False
            age = (now or time.time()) - self._recent_first
            return self._recent_count >= MERGE_ROWS or age >= MERGE_SECONDS

    def merge(self):
        """moves the recent events and hourly values into the sorted tables,
        in one transaction"""
        with self._lock:
            self._merge()

    def _merge(self):
        if not self._recent_count and not self._recent_hours:
            return
        db = self._db
        cache = db.execute("PRAGMA cache_size").fetchone()[0]
        db.execute(f"PRAGMA cache_size = -{MERGE_CACHE}")
        try:
            db.executemany(
                "INSERT INTO ev_story VALUES (?, ?, ?)", sorted(self._recent_story)
            )
            for layer in HIDDEN_LAYERS:
                self._insert_days(layer, "recent", "s.layer = ?", (layer,))
            self._merge_hours()
            db.execute("DELETE FROM recent")
            db.execute("DELETE FROM recent_hourly")
            db.commit()
        except Exception:
            # they stay in recent, the next merge tries again
            db.rollback()
            raise
        finally:
            db.execute(f"PRAGMA cache_size = {cache}")
        self._recent_story = []
        self._recent_hours = {}
        self._recent_count = 0
        self._recent_first = None
        self._read_days()

    def _insert_days(self, layer, source, where, args):
        """copies events of the table source into the table of the layer"""
        # OR IGNORE: the same event twice can only be a repeated copy
        self._db.execute(
            f"INSERT OR IGNORE INTO day_{layer}"
            f" SELECT CAST(e.ts / {DAY} AS INTEGER), e.series, e.ts, e.rowid, e.value"
            f" FROM {source} e CROSS JOIN series s ON s.id = e.series"
            f" WHERE {where} ORDER BY 1, 2, 3, 4",
            args,
        )
        self._db.execute(
            "INSERT OR IGNORE INTO days SELECT DISTINCT ?,"
            f" CAST(e.ts / {DAY} AS INTEGER) FROM {source} e CROSS JOIN series s"
            f" ON s.id = e.series WHERE {where}",
            (layer, *args),
        )

    def _read_days(self):
        days = {layer: [] for layer in HIDDEN_LAYERS}
        for layer, day in self._db.execute("SELECT layer, day FROM days ORDER BY day"):
            days[layer].append(day)
        self._days = days
        self._first_hidden = {}

    def _merge_hours(self):
        rows = sorted(
            (device, reading, hour, *values)
            for (hour, device, reading), values in self._recent_hours.items()
        )
        self._db.executemany(
            "INSERT INTO hourly"
            " (device, reading, hour, category, min, max, sum, n, last)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT (device, reading, hour) DO UPDATE SET"
            " min = MIN(min, excluded.min), max = MAX(max, excluded.max),"
            " sum = sum + excluded.sum, n = n + excluded.n,"
            " last = excluded.last",
            rows,
        )

    def needs_move(self):
        """True while hidden events of an older version have to be copied"""
        with self._lock:
            return bool(self._old)

    def move_step(self, limit=MOVE_ROWS):
        """copies about limit hidden events of an older version into the
        tables per day -> False when done. The old table is only dropped at
        the end: deleting its rows would write far more than the copy."""
        with self._lock:
            if not self._old:
                return False
            db = self._db
            layer, start = next(iter(self._old.items()))
            row = db.execute(
                f"SELECT ts FROM ev_{layer} WHERE ts > ? ORDER BY ts LIMIT 1 OFFSET ?",
                (start, limit),
            ).fetchone()
            end = row[0] if row else float("inf")
            cache = db.execute("PRAGMA cache_size").fetchone()[0]
            db.execute(f"PRAGMA cache_size = -{MERGE_CACHE}")
            try:
                self._insert_days(
                    layer, f"ev_{layer}", "e.ts >= ? AND e.ts < ?", (start, end)
                )
                if row is None:
                    end = db.execute(f"SELECT MAX(ts) FROM ev_{layer}").fetchone()[0]
                    # used by an older version again: only its new events
                    end = start if end is None else end + 0.001
                    db.execute(f"DROP VIEW IF EXISTS {EVENTS_VIEW}")
                    db.execute(f"DROP TABLE ev_{layer}")
                db.execute(
                    "INSERT OR REPLACE INTO meta VALUES (?, ?)",
                    (f"moved_{layer}", repr(end)),
                )
                db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.execute(f"PRAGMA cache_size = {cache}")
            self._read_days()
            self._check_legacy()
            if row is None:
                self._create_view()
            return bool(self._old)

    def migrate_step(self, limit=MIGRATE_CHUNK):
        """move at most limit events of the old table into the new ones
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
            moved = self._insert_events([row[1:] for row in rows if row[5] in LAYERS])
            db.execute(f"DELETE FROM {LEGACY_TABLE} WHERE rowid <= ?", (rows[-1][0],))
            db.commit()
            self._remember(moved)
            if self._recent_count >= MERGE_ROWS:
                self._merge()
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
                found = self._newest(layer, ids, before, limit)
                rows += [(ts, self._series_by_id[sid][1], v) for ts, sid, v in found]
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

    def _recent_rows(self, layer, ids, start, end):
        """(ts, series, value) not merged yet, ids None: all of the layer"""
        if layer == "story":
            rows = self._recent_story
        elif not self._recent_count:
            return []
        else:
            rows = self._db.execute(
                "SELECT ts, series, value FROM recent WHERE ts >= ? AND ts < ?",
                (start, end),
            )
        if ids is None:
            ids = self._ids(None, (layer,))[layer]
        wanted = set(ids)
        return [row for row in rows if row[1] in wanted and start <= row[0] < end]

    def _sorted_tables(self, layer, start, end):
        """(table, condition, arguments) of the sorted events of a layer
        between start and end, the newest first"""
        if layer == "story":
            return [("ev_story", "", ())]
        tables = []
        if layer in self._old and end > self._old[layer]:
            tables.append((f"ev_{layer}", "ts >= ? AND ", (self._old[layer],)))
        for day in reversed(self._days[layer]):
            if (day + 1) * DAY > start and day * DAY < end:
                tables.append((f"day_{layer}", "day = ? AND ", (day,)))
        return tables

    def _rows(self, layer, ids, start, end):
        """(ts, series, value) of all events of these series (None: of all)
        between start and end, in no particular order"""
        rows = self._recent_rows(layer, ids, start, end)
        for name, where, args in self._sorted_tables(layer, start, end):
            select = f"SELECT ts, series, value FROM {name} WHERE {where}"
            if ids is None:
                rows += self._db.execute(
                    select + "ts >= ? AND ts < ?", (*args, start, end)
                ).fetchall()
                continue
            for sid in ids:
                rows += self._db.execute(
                    select + "series = ? AND ts >= ? AND ts < ?",
                    (*args, sid, start, end),
                ).fetchall()
        return rows

    def _newest(self, layer, ids, before, limit):
        """(ts, series, value) of the newest events of each series up to
        before (inclusive), at least the newest limit of all of them"""
        end = math.nextafter(before, math.inf)
        recent = {}
        for row in self._recent_rows(layer, ids, 0, end):
            recent.setdefault(row[1], []).append(row)
        result = []
        tables = self._sorted_tables(layer, 0, end)
        for sid in ids:
            rows = sorted(recent.get(sid, ()), key=lambda row: row[0])[-limit:]
            for name, where, args in tables:
                # recent and the days can overlap, but not by more than a day
                if len(rows) >= limit and name.startswith("day_"):
                    if min(row[0] for row in rows) >= (args[0] + 1) * DAY:
                        break
                rows += self._db.execute(
                    f"SELECT ts, series, value FROM {name}"
                    f" WHERE {where}series = ? AND ts < ? ORDER BY ts DESC LIMIT ?",
                    (*args, sid, end, limit),
                ).fetchall()
            result += rows
        return result

    def _named(self, rows):
        """(ts, device, reading, value, category) of (ts, series, value)"""
        result = []
        for ts, sid, value in rows:
            device, reading, _, category = self._series_by_id[sid]
            result.append((ts, device, reading, value, category))
        return result

    def story(self, start, end):
        with self._lock:
            rows = self._named(self._rows("story", None, start, end))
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
            ids = self._ids(device, ("story",))["story"]
            rows = self._named(self._rows("story", ids, start, end))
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
            ids = self._ids(device, ("story",), reading)["story"]
            for sid in ids:
                rows += self._db.execute(
                    "SELECT ts, series, value FROM ev_story"
                    f" WHERE series = ? AND {where} LIMIT ?",
                    (sid, ts, limit),
                ).fetchall()
            start, end = (ts, math.inf) if after else (0, ts)
            rows = self._named(rows + self._recent_rows("story", ids, start, end))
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
        with self._lock:
            ids = self._ids(device, ("story",), reading)["story"]
            rows = self._named(self._newest("story", ids, time.time() + DAY, limit + 1))
            if self._legacy:
                rows += self._db.execute(
                    f"SELECT ts, device, reading, value, category FROM {LEGACY_TABLE}"
                    " WHERE layer = 'story' AND device = ? AND reading = ?"
                    " ORDER BY ts DESC LIMIT ?",
                    (device, reading, limit + 1),
                ).fetchall()
        rows.sort()
        return rows[-limit:], len(rows) > limit

    def _with_recent_hours(self, rows, start, end, device=None):
        """hourly rows of the table with the values not merged yet"""
        recent = {
            key: values
            for key, values in self._recent_hours.items()
            if start <= key[0] < end and device in (None, key[1])
        }
        if not recent:
            return rows
        hours = {}
        for row in rows:
            if row[:3] in recent:
                add_hour(hours, row[:3], row[3:])
        for key, values in recent.items():
            add_hour(hours, key, values)
        rows = [row for row in rows if row[:3] not in recent]
        rows += [(*key, *values) for key, values in hours.items()]
        return sorted(rows, key=lambda row: row[0])

    def device_hourly(self, device, start, end):
        with self._lock:
            rows = self._db.execute(
                f"SELECT {HOURLY_COLUMNS}"
                " FROM hourly WHERE device = ? AND hour >= ? AND hour < ?"
                " ORDER BY hour",
                (device, int(start), int(end)),
            ).fetchall()
            return self._with_recent_hours(rows, int(start), int(end), device)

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

    def reading_span(self, device, reading, start, end):
        """(time of the first event, of the first hourly row, number of events
        between start and end), times None if there are none"""
        first, count = [], 0
        with self._lock:
            for layer, ids in self._ids(device, LAYERS, reading).items():
                if not ids:
                    continue
                recent = self._recent_rows(layer, ids, 0, math.inf)
                first += [row[0] for row in recent]
                count += sum(start <= row[0] < end for row in recent)
                for name, where, args in self._sorted_tables(layer, 0, math.inf):
                    for sid in ids:
                        oldest, inside = self._db.execute(
                            f"SELECT (SELECT MIN(ts) FROM {name}"
                            f" WHERE {where}series = ?), (SELECT COUNT(*) FROM {name}"
                            f" WHERE {where}series = ? AND ts >= ? AND ts < ?)",
                            (*args, sid, *args, sid, start, end),
                        ).fetchone()
                        first.append(oldest)
                        count += inside
            if self._legacy:
                where = f"FROM {LEGACY_TABLE} WHERE device = ? AND reading = ?"
                first += self._db.execute(
                    f"SELECT MIN(ts) {where}", (device, reading)
                ).fetchone()
                count += self._db.execute(
                    f"SELECT COUNT(*) {where} AND ts >= ? AND ts < ?",
                    (device, reading, start, end),
                ).fetchone()[0]
            hours = [
                key[0] for key in self._recent_hours if key[1:] == (device, reading)
            ]
            hours += self._db.execute(
                "SELECT MIN(hour) FROM hourly WHERE device = ? AND reading = ?",
                (device, reading),
            ).fetchone()
        return (
            min((ts for ts in first if ts is not None), default=None),
            min((hour for hour in hours if hour is not None), default=None),
            count,
        )

    def reading_events(self, device, reading, start, end):
        """[(ts, value)] of a reading, with the last event before start"""
        rows, before = [], []
        just_before = math.nextafter(start, -math.inf)
        with self._lock:
            for layer, ids in self._ids(device, LAYERS, reading).items():
                if ids:
                    before += self._newest(layer, ids, just_before, 1)
                    rows += self._rows(layer, ids, start, end)
            rows = [(ts, value) for ts, _, value in rows]
            before = [(ts, value) for ts, _, value in before]
            if self._legacy:
                select = f"SELECT ts, value FROM {LEGACY_TABLE}"
                before += self._db.execute(
                    f"{select} WHERE device = ? AND reading = ? AND ts < ?"
                    " ORDER BY ts DESC LIMIT 1",
                    (device, reading, start),
                ).fetchall()
                rows += self._db.execute(
                    f"{select} WHERE device = ? AND reading = ? AND ts >= ? AND ts < ?",
                    (device, reading, start, end),
                ).fetchall()
        return ([max(before)] if before else []) + sorted(rows)

    def reading_hourly(self, device, reading, start, end):
        """[(hour, min, max, average)] of a reading"""
        with self._lock:
            rows = self._db.execute(
                f"SELECT {HOURLY_COLUMNS} FROM hourly WHERE device = ?"
                " AND reading = ? AND hour >= ? AND hour < ? ORDER BY hour",
                (device, reading, int(start), int(end)),
            ).fetchall()
            rows = self._with_recent_hours(rows, int(start), int(end), device)
        return [
            (row[0], row[4], row[5], row[6] / row[7])
            for row in rows
            if row[2] == reading
        ]

    def values_before(self, start, devices=None):
        """last hourly row of each reading in the 31 days before start: the
        value a reading still had at start if FHEM only sends changes.
        devices: name or names of the devices, None for all"""
        first = int(start) - CARRY_DAYS * 86400
        if devices is None:
            with self._lock:
                rows = self._db.execute(
                    f"SELECT {HOURLY_COLUMNS}, MAX(hour) FROM hourly"
                    " WHERE hour < ? AND hour >= ? GROUP BY device, reading",
                    (int(start), int(start) - CARRY_DAYS * 86400),
                ).fetchall()
                rows = [row[:-1] for row in rows]
                return self._with_recent_before(rows, first, int(start))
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
            return self._with_recent_before(result, first, int(start), set(devices))

    def _with_recent_before(self, rows, start, end, devices=None):
        """last hourly rows of readings with the ones not merged yet"""
        newest = {}
        for key in self._recent_hours:
            hour, device, reading = key
            if start <= hour < end and (devices is None or device in devices):
                pair = (device, reading)
                if pair not in newest or hour > newest[pair][0]:
                    newest[pair] = key
        result = []
        for row in rows:
            key = newest.get(row[1:3])
            if key is None or key[0] < row[0]:
                newest.pop(row[1:3], None)
                result.append(row)
            elif key[0] == row[0]:
                del newest[row[1:3]]
                hours = {key: list(row[3:])}
                add_hour(hours, key, self._recent_hours[key])
                result.append((*key, *hours[key]))
        return result + [(*key, *self._recent_hours[key]) for key in newest.values()]

    def prune(self, skip):
        """delete events and hourly values matching the regexp skip of
        "device:reading: value" (searched like FHEM does) -> (events, hourly values) deleted
        """
        with self._lock:
            db = self._db
            events = 0
            self._merge()
            for (device, reading, layer, _), sid in list(self._series.items()):
                for name, where, args in self._sorted_tables(layer, 0, math.inf):
                    where = f"FROM {name} WHERE {where}series = ?"
                    values = db.execute(
                        f"SELECT DISTINCT value {where}", (*args, sid)
                    ).fetchall()
                    for (value,) in values:
                        if skip.search(f"{device}:{reading}: {value}"):
                            events += db.execute(
                                f"DELETE {where} AND value = ?", (*args, sid, value)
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
            self._first_hidden = {}
        return events, hours

    def details(self, start, end, limit=500):
        """hidden events, newest first: (ts, device, reading, value, layer)"""
        rows = []
        with self._lock:
            for layer in HIDDEN_LAYERS:
                newest = heapq.nlargest(
                    limit, self._rows(layer, None, start, end), key=lambda row: row[0]
                )
                for ts, sid, value in newest:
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
            tables = [("recent", "", ())]
            for layer in HIDDEN_LAYERS:
                tables += self._sorted_tables(layer, start, end)
            for name, where, args in tables:
                # SQLite returns the value of the row with MAX(ts)
                for sid, n, value, last in self._db.execute(
                    f"SELECT series, COUNT(*), value, MAX(ts) FROM {name}"
                    f" WHERE {where}ts >= ? AND ts < ? GROUP BY series",
                    (*args, start, end),
                ):
                    device, reading, layer, _ = self._series_by_id[sid]
                    if layer in HIDDEN_LAYERS:
                        count(device, reading, n, value, last)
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
            rows = self._db.execute(
                f"SELECT {HOURLY_COLUMNS}"
                " FROM hourly WHERE hour >= ? AND hour < ? ORDER BY hour",
                (int(start), int(end)),
            ).fetchall()
            return self._with_recent_hours(rows, int(start), int(end))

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
        with self._lock:
            values = [
                self._recent_first,
                self._db.execute("SELECT MIN(ts) FROM ev_story").fetchone()[0],
            ]
            for layer in HIDDEN_LAYERS:
                if self._days[layer]:
                    if layer not in self._first_hidden:
                        # kept: it is sorted by reading, the whole day is read
                        self._first_hidden[layer] = self._db.execute(
                            f"SELECT MIN(ts) FROM day_{layer} WHERE day = ?",
                            (self._days[layer][0],),
                        ).fetchone()[0]
                    values.append(self._first_hidden[layer])
            for layer, moved in self._old.items():
                values += self._db.execute(
                    f"SELECT MIN(ts) FROM ev_{layer} WHERE ts >= ?", (moved,)
                ).fetchone()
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
            if self._recent_first is not None and self._recent_first < details_end:
                self._merge()
            for layer in HIDDEN_LAYERS:
                deleted = self._delete_day(layer, max(details_end, story_end), limit)
                if deleted:
                    return deleted
            deleted = db.execute(
                "DELETE FROM ev_story WHERE rowid IN"
                " (SELECT rowid FROM ev_story WHERE ts < ? LIMIT ?)",
                (story_end, limit),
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

    def _delete_day(self, layer, end, limit):
        """deletes readings of the oldest day if the whole day is before end,
        at least one of them and about limit events -> number deleted. They lie
        together: a day is a few hundred pages, not some of every page"""
        while self._days[layer] and (self._days[layer][0] + 1) * DAY <= end:
            day = self._days[layer][0]
            row = self._db.execute(
                f"SELECT series FROM day_{layer} WHERE day = ?"
                " ORDER BY series LIMIT 1 OFFSET ?",
                (day, limit - 1),
            ).fetchone()
            where, args = ("", ()) if row is None else (" AND series <= ?", row)
            deleted = self._db.execute(
                f"DELETE FROM day_{layer} WHERE day = ?{where}", (day, *args)
            ).rowcount
            if row is None:
                self._db.execute(
                    "DELETE FROM days WHERE layer = ? AND day = ?", (layer, day)
                )
            self._db.commit()
            self._read_days()
            if deleted:
                return deleted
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
