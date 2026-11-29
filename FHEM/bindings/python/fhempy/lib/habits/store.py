"""SQLite database of habits: the time series of all readings (each change
is written once, no rewrite of everything) and the learned rules."""

import json
import os
import sqlite3
import threading

SCHEMA = (
    # value has no type: numbers stay numbers, texts stay texts
    "CREATE TABLE IF NOT EXISTS series (name TEXT NOT NULL, t REAL NOT NULL,"
    " value, PRIMARY KEY (name, t)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)",
)


class Store:
    def __init__(self, path):
        self.path = path
        self._db = None
        self._lock = threading.Lock()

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
            self._db.commit()

    def close(self):
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None

    def load(self):
        """(learned state or None, series rows sorted by name and time)"""
        with self._lock:
            row = self._db.execute(
                "SELECT value FROM state WHERE key = 'miner'"
            ).fetchone()
            rows = self._db.execute(
                "SELECT name, t, value FROM series ORDER BY name, t"
            ).fetchall()
        state = json.loads(row[0]) if row else None
        return state, rows

    def write(self, changes, state=None):
        """changes of the history (cleared, inserted, deleted), state: the
        learned rules (json) or None if unchanged"""
        cleared, inserted, deleted = changes
        with self._lock:
            db = self._db
            if db is None:
                return
            if cleared:
                db.execute("DELETE FROM series")
            db.executemany("DELETE FROM series WHERE name = ? AND t = ?", deleted)
            # times only grow: a value deleted in the same batch was never
            # written
            gone = set(deleted)
            db.executemany(
                "INSERT OR REPLACE INTO series (name, t, value) VALUES (?, ?, ?)",
                [row for row in inserted if (row[0], row[1]) not in gone],
            )
            if state is not None:
                db.execute(
                    "INSERT OR REPLACE INTO state (key, value) VALUES ('miner', ?)",
                    (json.dumps(state, separators=(",", ":")),),
                )
            db.commit()
