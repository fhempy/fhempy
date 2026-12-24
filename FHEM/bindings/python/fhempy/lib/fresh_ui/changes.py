"""History of the configuration: every changed definition and attribute with
its old and new value, to look it up and to take it back.

FHEM only tells that something changed, not what it was before. So a copy of
all definitions and attributes is kept in a SQLite file next to the changes
and compared with FHEM: after an event of global for the devices it names,
after a start of FHEM or fhempy for all devices. Nothing is asked in between.
"""

import difflib
import json
import os
import sqlite3
import threading
import time

from .. import fhem

ROWS = 60
SHORT = 160
DIFF_LINES = 40
MAX_CHANGES = 20000
# attributes of a device defined a moment ago belong to its definition
NEW_SECONDS = 90
# FHEM changes them itself
SKIP = {("global", "motd"), ("global", "version")}

ALL_NAMES = (
    "to_json([grep { !$main::defs{$_}{TEMPORARY} && !$main::defs{$_}{VOLATILE} }"
    " sort keys %main::defs])"
)


def config_command(names):
    """Perl code: type, definition and attributes of the devices as JSON"""
    items = ",".join(fhem.perlString(name) for name in names)
    return (
        f"my %r; foreach my $d ({items}) {{ my $h = $main::defs{{$d}};"
        " next if (!$h || $h->{TEMPORARY} || $h->{VOLATILE});"
        " $r{$d} = { t => $h->{TYPE}, d => $h->{DEF} // '',"
        " a => $main::attr{$d} // {} } } to_json(\\%r)"
    )


def clean(name, info):
    """config of a device as it is stored, None: not recorded"""
    kind, definition = str(info.get("t") or ""), str(info.get("d") or "")
    # an "at" without repetition deletes itself
    if kind == "at" and not definition.lstrip().lstrip("+").startswith("*"):
        return None
    attrs = info.get("a") if isinstance(info.get("a"), dict) else {}
    return {
        "t": kind,
        "d": definition,
        "a": {k: str(v) for k, v in attrs.items() if (name, k) not in SKIP},
    }


def difference(old, new):
    """[(kind, name, old value, new value)], None: did not exist"""
    if old is None or new is None or old["t"] != new["t"]:
        rows = []
        if old is not None:
            rows.append(("deleted", old["t"], json.dumps(old), None))
        if new is not None:
            rows.append(("new", new["t"], None, json.dumps(new)))
        return rows
    rows = []
    if old["d"] != new["d"]:
        rows.append(("def", new["t"], old["d"], new["d"]))
    for name in sorted({*old["a"], *new["a"]}):
        before, after = old["a"].get(name), new["a"].get(name)
        if before != after:
            rows.append(("attr", name, before, after))
    return rows


def undo_commands(row):
    """[(FHEM command, its argument)] which take a change back"""
    _, _, device, kind, name, old, new, _ = row
    if kind == "attr":
        if old is None:
            return [("CommandDeleteAttr", f"{device} {name}")]
        return [("CommandAttr", f"{device} {name} {old}")]
    if kind == "def":
        return [("CommandModify", f"{device} {old}")]
    if kind == "renamed":
        return [("CommandRename", f"{new} {old}")]
    if kind == "deleted":
        info = json.loads(old)
        # userattr first: it brings other attributes
        names = sorted(info["a"], key=lambda n: (n != "userattr", n))
        return [("CommandDefine", f"{device} {info['t']} {info['d']}".rstrip())] + [
            ("CommandAttr", f"{device} {n} {info['a'][n]}") for n in names
        ]
    return []


def short(value):
    if value is None or len(value) <= SHORT:
        return value
    return value[:SHORT] + " …"


def diff_lines(old, new):
    """what changed in a long value, [] for a short one"""
    old, new = old or "", new or ""
    if "\n" not in old + new and max(len(old), len(new)) <= SHORT:
        return []
    lines = list(
        difflib.unified_diff(old.split("\n"), new.split("\n"), lineterm="", n=1)
    )[2:]
    return [line[:400] for line in lines[:DIFF_LINES]]


def describe(row, current):
    """a change for the page; current: config of the device now"""
    number, ts, device, kind, name, old, new, how = row
    item = {"id": number, "ts": ts, "d": device, "k": kind, "n": name, "how": how}
    if kind in ("new", "deleted"):
        info = json.loads(new or old)
        item["def"] = short(info["d"])
        item["attrs"] = len(info["a"])
        item["alias"] = info["a"].get("alias", "")
        item["undo"] = kind == "deleted" and current is None
        return item
    item.update(old=short(old), new=short(new), diff=diff_lines(old, new))
    if kind == "renamed":
        item["undo"] = current is not None and device == new
        return item
    if current is None:
        item["undo"] = False
        return item
    value = current["d"] if kind == "def" else current["a"].get(name)
    item["undo"] = value != old
    if value != new:
        item["now"] = short(value)
    return item


class Changes:
    """the file with the changes; all functions block"""

    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        self._db = None
        # the first look at FHEM is no change
        self.ready = False

    def open(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with self._lock:
            # definitions can contain passwords, like fhem.cfg
            os.close(os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600))
            self._db = sqlite3.connect(self.path, check_same_thread=False)
            self._db.executescript(
                "CREATE TABLE IF NOT EXISTS config (device TEXT PRIMARY KEY,"
                " data TEXT);"
                "CREATE TABLE IF NOT EXISTS changes (id INTEGER PRIMARY KEY"
                " AUTOINCREMENT, ts REAL, device TEXT, kind TEXT, name TEXT,"
                " old TEXT, new TEXT, how TEXT);"
                "CREATE INDEX IF NOT EXISTS changes_device ON changes (device, id);"
            )
            row = self._db.execute("SELECT 1 FROM config LIMIT 1").fetchone()
            self.ready = row is not None

    def close(self):
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None

    def _config(self, names=None):
        if names is None:
            rows = self._db.execute("SELECT device, data FROM config").fetchall()
        else:
            rows = []
            for name in names:
                rows += self._db.execute(
                    "SELECT device, data FROM config WHERE device = ?", (name,)
                ).fetchall()
        return {device: json.loads(data) for device, data in rows}

    def compare(self, found, names=None, how="live", ts=None):
        """found: {device: config} of FHEM now, for these names (None: all).
        Stores what is different and returns how many changes"""
        ts = ts or time.time()
        count = 0
        with self._lock:
            if self._db is None:
                return 0
            old = self._config(names)
            now = {n: clean(n, info) for n, info in found.items()}
            now = {n: info for n, info in now.items() if info is not None}
            for device in sorted({*old, *now}):
                before, after = old.get(device), now.get(device)
                if before == after:
                    continue
                if self.ready:
                    count += self._store(device, before, after, how, ts)
                self._write(device, after)
            self._db.execute(
                "DELETE FROM changes WHERE id <= (SELECT MAX(id) FROM changes) - ?",
                (MAX_CHANGES,),
            )
            self._db.commit()
            if names is None:
                self.ready = True
        return count

    def _write(self, device, info):
        if info is None:
            self._db.execute("DELETE FROM config WHERE device = ?", (device,))
        else:
            self._db.execute(
                "INSERT OR REPLACE INTO config VALUES (?, ?)",
                (device, json.dumps(info)),
            )

    def _store(self, device, before, after, how, ts):
        if before and after and before["t"] == after["t"]:
            last = self._db.execute(
                "SELECT id, ts, kind FROM changes WHERE device = ?"
                " ORDER BY id DESC LIMIT 1",
                (device,),
            ).fetchone()
            if last and last[2] == "new" and ts - last[1] < NEW_SECONDS:
                self._db.execute(
                    "UPDATE changes SET new = ? WHERE id = ?",
                    (json.dumps(after), last[0]),
                )
                return 0
        rows = difference(before, after)
        self._db.executemany(
            "INSERT INTO changes (ts, device, kind, name, old, new, how)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(ts, device, *row, how) for row in rows],
        )
        return len(rows)

    def rename(self, old, new):
        with self._lock:
            if self._db is None or old not in self._config([old]):
                return
            self._db.execute("DELETE FROM config WHERE device = ?", (new,))
            for table in ("config", "changes"):
                self._db.execute(
                    f"UPDATE {table} SET device = ? WHERE device = ?", (new, old)
                )
            self._db.execute(
                "INSERT INTO changes (ts, device, kind, name, old, new, how)"
                " VALUES (?, ?, 'renamed', '', ?, ?, 'live')",
                (time.time(), new, old, new),
            )
            self._db.commit()

    def rows(self, ids):
        with self._lock:
            if self._db is None:
                return []
            found = []
            for number in ids:
                found += self._db.execute(
                    "SELECT * FROM changes WHERE id = ?", (number,)
                ).fetchall()
            return found

    def page(self, device="", text="", before=0):
        """the newest changes for the page: {rows, more}"""
        where, args = ["1"], []
        if device:
            where.append("device = ?")
            args.append(device)
        if before:
            where.append("id < ?")
            args.append(before)
        for word in text.split():
            where.append(
                "(instr(lower(device), ?) OR instr(lower(name), ?)"
                " OR instr(lower(coalesce(old, '')), ?)"
                " OR instr(lower(coalesce(new, '')), ?))"
            )
            args += [word.lower()] * 4
        with self._lock:
            if self._db is None:
                return {"rows": [], "more": False}
            rows = self._db.execute(
                "SELECT * FROM changes WHERE "
                + " AND ".join(where)
                + " ORDER BY id DESC LIMIT ?",
                (*args, ROWS + 1),
            ).fetchall()
            config = self._config({row[2] for row in rows})
        return {
            "rows": [describe(row, config.get(row[2])) for row in rows[:ROWS]],
            "more": len(rows) > ROWS,
        }

    def cleanup(self, days):
        with self._lock:
            if self._db is not None:
                self._db.execute(
                    "DELETE FROM changes WHERE ts < ?", (time.time() - days * 86400,)
                )
                self._db.commit()
