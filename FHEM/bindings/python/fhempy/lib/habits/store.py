"""SQLite database of habits: the time series of all readings and the
learned rules.

New values are only appended to the table pending. Sorting each of them into
the table series right away rewrote a page of the database per reading, more
than a gigabyte a day on a busy FHEM. So series is written once a day, from
the snapshot of the history, which also leaves out the values dropped since."""

import json
import os
import sqlite3
import threading
import time

from .miner import compact

SCHEMA = (
    # value has no type: numbers stay numbers, texts stay texts
    "CREATE TABLE IF NOT EXISTS series (name TEXT NOT NULL, t REAL NOT NULL,"
    " value, PRIMARY KEY (name, t)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS pending (name TEXT NOT NULL, t REAL NOT NULL, value)",
    "CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)",
)


# the series are sorted into their table this often
MERGE_SECONDS = 86400


def _to_json(value):
    return value.to_json()


class Store:
    def __init__(self, path):
        self.path = path
        self._db = None
        self._lock = threading.Lock()
        # time of the last snapshot
        self._merged = 0.0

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
            row = self._db.execute(
                "SELECT value FROM state WHERE key = 'merged'"
            ).fetchone()
            if row is None:
                self._set_merged(time.time())
            else:
                self._merged = float(row[0])
            self._db.commit()

    def _set_merged(self, now):
        self._merged = now
        self._db.execute(
            "INSERT OR REPLACE INTO state (key, value) VALUES ('merged', ?)",
            (str(now),),
        )

    def merge_due(self):
        # abs: the clock may have been wrong
        return abs(time.time() - self._merged) >= MERGE_SECONDS

    def close(self):
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None

    def load(self):
        """(learned state or None, series rows sorted by name and time). The
        rows are read one after the other: all of them at once took more memory
        than the history they are for."""
        with self._lock:
            row = self._db.execute(
                "SELECT value FROM state WHERE key = 'miner'"
            ).fetchone()
        state = json.loads(row[0], object_hook=compact) if row else None
        return state, self._rows()

    def _rows(self):
        with self._lock:
            if self._db is None:
                return
            yield from self._db.execute(
                "SELECT name, t, value FROM series UNION ALL"
                " SELECT name, t, value FROM pending ORDER BY name, t"
            )

    def write(self, inserted, state=None, series=None):
        """inserted: new values (name, time, value), state: the learned rules
        (json) or None if unchanged, series: History.snapshot(), replaces
        everything stored and includes the new values"""
        with self._lock:
            db = self._db
            if db is None:
                return
            # all or nothing, also when the disk is full
            with db:
                if series is None:
                    db.executemany(
                        "INSERT INTO pending (name, t, value) VALUES (?, ?, ?)",
                        inserted,
                    )
                else:
                    db.execute("DELETE FROM series")
                    db.execute("DELETE FROM pending")
                    db.executemany(
                        "INSERT INTO series (name, t, value) VALUES (?, ?, ?)",
                        (
                            (name, t, value)
                            for name, times, values in series
                            for t, value in zip(times, values)
                        ),
                    )
                    self._set_merged(time.time())
                if state is not None:
                    db.execute(
                        "INSERT OR REPLACE INTO state (key, value) VALUES ('miner', ?)",
                        (json.dumps(state, separators=(",", ":"), default=_to_json),),
                    )
