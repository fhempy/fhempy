"""SQLite file with the energy values of the portal, so older days don't have
to be loaded again. All functions block."""

import os
import sqlite3
import threading

SCHEMA = (
    # start: Unix seconds, step: quarter, day or month
    "CREATE TABLE IF NOT EXISTS energy (point TEXT, flow TEXT, step TEXT,"
    " start INTEGER, kwh REAL, PRIMARY KEY (point, flow, step, start))"
    " WITHOUT ROWID",
    # what was asked for: also periods without any value
    "CREATE TABLE IF NOT EXISTS loaded (point TEXT, flow TEXT, step TEXT,"
    " start INTEGER, at INTEGER, count INTEGER,"
    " PRIMARY KEY (point, flow, step, start)) WITHOUT ROWID",
)


class Store:
    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        self._db = None

    def _open(self):
        if self._db is None:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            # when somebody is at home can be seen in the values
            os.close(os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600))
            self._db = sqlite3.connect(self.path, check_same_thread=False)
            for statement in SCHEMA:
                self._db.execute(statement)
        return self._db

    def close(self):
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None

    def save(self, point, flow, step, values, period=None, now=0):
        """values: {start: kWh}, period: start of the period they were asked
        for. Unchanged values are not written again."""
        with self._lock:
            db = self._open()
            with db:
                db.executemany(
                    "INSERT INTO energy VALUES (?, ?, ?, ?, ?)"
                    " ON CONFLICT DO UPDATE SET kwh = excluded.kwh"
                    " WHERE kwh <> excluded.kwh",
                    [(point, flow, step, s, v) for s, v in values.items()],
                )
                if period is not None:
                    db.execute(
                        "INSERT OR REPLACE INTO loaded VALUES (?, ?, ?, ?, ?, ?)",
                        (point, flow, step, period, int(now), len(values)),
                    )

    def values(self, point, flow, step, start, end):
        """{start: kWh}, in the order of time"""
        with self._lock:
            return dict(
                self._open().execute(
                    "SELECT start, kwh FROM energy WHERE point = ? AND flow = ?"
                    " AND step = ? AND start >= ? AND start < ? ORDER BY start",
                    (point, flow, step, start, end),
                )
            )

    def last(self, point, flow, step):
        """start of the newest value or None"""
        with self._lock:
            return (
                self._open()
                .execute(
                    "SELECT max(start) FROM energy WHERE point = ? AND flow = ?"
                    " AND step = ?",
                    (point, flow, step),
                )
                .fetchone()[0]
            )

    def loaded(self, point, flow, step, period):
        """(time it was loaded, number of values) or None"""
        with self._lock:
            return (
                self._open()
                .execute(
                    "SELECT at, count FROM loaded WHERE point = ? AND flow = ?"
                    " AND step = ? AND start = ?",
                    (point, flow, step, period),
                )
                .fetchone()
            )
