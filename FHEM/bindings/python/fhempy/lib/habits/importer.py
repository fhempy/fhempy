"""Start with history: the events which FHEM already logged (timeline module,
FileLog, DbLog) are replayed, so habits doesn't need weeks of new events
before the first suggestion.

Logged events have no origin: it is unknown whether a person or an
automation switched a device. A change of a device FHEM can switch counts as
user action like a wall switch, except when an automation which names the
device in its definition probably caused it (Miner.set_automations). Habits
which are automated already are found before the suggestion anyway
(covered_by).

Each source is read day by day, oldest first, so only one day is in memory
at a time."""

import datetime
import glob
import os
import re
import sqlite3
import time

from ..timeline.store import events_source

# the newest days which are read
DAYS = 14
# layers of the timeline (timeline.store.LAYERS)
LAYERS = ("story", "trend", "tech")
# events of one day, more are left out (e.g. a power meter every second)
MAX_PER_DAY = 200000
# 2026-11-30_08:00:00 device reading: value
_FILELOG = re.compile(r"^(\d{4}-\d\d-\d\d)_(\d\d:\d\d:\d\d(?:\.\d+)?) (\S+) (.*)$")
_FILELOG_BYTES = re.compile(rb"^\d{4}-\d\d-\d\d_\d\d:\d\d:\d\d")
_READING = re.compile(r"^([\w.\-/]+): ?(.*)$")
# 2026-11-30 08:00:00 of DbLog
_DBLOG_TIME = "%Y-%m-%d %H:%M:%S"


def days(now, count=DAYS):
    """(start, end) of the last count local days including today, oldest
    first"""
    today = datetime.date.fromtimestamp(now)
    result = []
    for back in range(count - 1, -1, -1):
        day = today - datetime.timedelta(days=back)
        start = time.mktime(day.timetuple())
        end = time.mktime((day + datetime.timedelta(days=1)).timetuple())
        result.append((start, min(end, now)))
    return result


def parse_event(event):
    """(reading, value) of a FHEM event: "brightness: 50" or "on" (state)"""
    match = _READING.match(event)
    if match:
        return match.group(1), match.group(2).strip()
    return "state", event.strip()


_HOURS = {}


def _hour(day, hour):
    """local time of the full hour, strptime for each line is too slow for
    big log files"""
    key = (day, hour)
    moment = _HOURS.get(key)
    if moment is None:
        if len(_HOURS) > 100000:
            _HOURS.clear()
        moment = datetime.datetime.strptime(f"{day} {hour}", "%Y-%m-%d %H").timestamp()
        _HOURS[key] = moment
    return moment


def parse_filelog_line(line):
    """(time, device, reading, value) or None"""
    match = _FILELOG.match(line.rstrip("\r\n"))
    if not match:
        return None
    day, clock, device, event = match.groups()
    try:
        moment = _hour(day, clock[:2]) + int(clock[3:5]) * 60 + int(clock[6:8])
    except ValueError:
        return None
    if "." in clock:
        moment += float("0" + clock[8:])
    reading, value = parse_event(event)
    return moment, device, reading, value


def parse_dblog_row(row):
    """TIMESTAMP, DEVICE, READING, VALUE separated by tabs"""
    parts = row.split("\t")
    if len(parts) != 4:
        return None
    stamp, device, reading, value = parts
    try:
        moment = datetime.datetime.strptime(stamp[:19], _DBLOG_TIME).timestamp()
    except ValueError:
        return None
    return moment, device, reading, value


class TimelineSource:
    """the SQLite databases of the timeline module (read only)"""

    def __init__(self, paths):
        self.connections = []
        self.tables = []
        for path in paths:
            try:
                db = sqlite3.connect(
                    f"file:{path}?mode=ro", uri=True, check_same_thread=False
                )
                table = events_source(db)
                db.execute(f"SELECT 1 FROM {table} LIMIT 1")
            except sqlite3.Error:
                continue
            self.connections.append(db)
            self.tables.append(table)

    def day(self, start, end):
        """events of a day; one query per layer, so the index (layer, ts) of
        the timeline is used, not a scan of all events"""
        events = []
        for db, table in zip(self.connections, self.tables):
            for layer in LAYERS:
                try:
                    events.extend(
                        db.execute(
                            f"SELECT ts, device, reading, value FROM {table}"
                            " WHERE layer = ? AND ts >= ? AND ts < ? LIMIT ?",
                            (layer, start, end, MAX_PER_DAY),
                        ).fetchall()
                    )
                except sqlite3.Error:
                    continue
        return events

    def close(self):
        for db in self.connections:
            db.close()
        self.connections = []


class FileLogSource:
    """log files of FileLog, oldest first; lines are read once, in order"""

    def __init__(self, files, since):
        existing = [f for f in files if os.path.isfile(f)]
        # older files first, files untouched since the start are left out
        self.files = sorted(
            (f for f in existing if os.path.getmtime(f) >= since),
            key=os.path.getmtime,
        )
        self._handles = []
        self._next = []
        for path in self.files:
            try:
                offset = _start(path, since)
                handle = open(path, encoding="utf-8", errors="replace")
                handle.seek(offset)
            except OSError:
                continue
            self._handles.append(handle)
            self._next.append(None)

    def day(self, start, end):
        events = []
        for index, handle in enumerate(self._handles):
            item = self._next[index]
            self._next[index] = None
            while True:
                if item is None:
                    line = handle.readline()
                    if not line:
                        break
                    item = parse_filelog_line(line)
                    if item is None:
                        continue
                if item[0] >= end:
                    # belongs to a later day
                    self._next[index] = item
                    break
                if item[0] >= start and len(events) < MAX_PER_DAY:
                    events.append(item)
                item = None
        return events

    def close(self):
        for handle in self._handles:
            handle.close()
        self._handles = []


def _stamp(moment):
    return time.strftime("%Y-%m-%d_%H:%M:%S", time.localtime(moment))


def _start(path, since):
    """byte offset of the first line at or after since, without reading the
    lines before it: log files can hold years (bisection, the lines are
    sorted by time)"""
    target = _stamp(since).encode()
    with open(path, "rb") as handle:
        handle.seek(0, os.SEEK_END)
        low, high = 0, handle.tell()
        while high - low > 65536:
            middle = (low + high) // 2
            handle.seek(middle)
            handle.readline()  # the rest of a line
            line = b""
            for _ in range(50):
                line = handle.readline()
                if not line or _FILELOG_BYTES.match(line):
                    break
            if line and line[:19] < target:
                low = middle
            else:
                high = middle
        if not low:
            return 0
        handle.seek(low)
        handle.readline()
        return handle.tell()


def filelog_files(patterns):
    """all files of FileLog patterns like ./log/lamp-%Y-%m.log"""
    files = set()
    for pattern in patterns:
        if not pattern:
            continue
        files.update(glob.glob(re.sub(r"%[A-Za-z]", "*", pattern)))
    return sorted(files)


def dblog_query(name, start, end):
    """Perl which returns the events of DbLog name between start and end"""
    begin = time.strftime(_DBLOG_TIME, time.localtime(start))
    finish = time.strftime(_DBLOG_TIME, time.localtime(end))
    return (
        "do { my $h = $defs{" + _perl(name) + "}; "
        "my $c = defined(&DbLog_ConnectNewDBH) ? \\&DbLog_ConnectNewDBH : "
        "defined(&_DbLog_ConnectNewDBH) ? \\&_DbLog_ConnectNewDBH : undef; "
        "my $dbh = ($h && $c) ? eval { $c->($h) } : undef; "
        "my $t = ($h && $h->{HELPER} && $h->{HELPER}{TH}) || 'history'; "
        "my $r = $dbh ? eval { $dbh->selectall_arrayref("
        '"SELECT TIMESTAMP, DEVICE, READING, VALUE FROM $t WHERE TIMESTAMP >= ? '
        "AND TIMESTAMP < ? ORDER BY TIMESTAMP LIMIT " + str(MAX_PER_DAY) + '", '
        "undef, " + _perl(begin) + ", " + _perl(finish) + ") } : undef; "
        "$dbh->disconnect if $dbh; "
        '$r ? join("\\n", map { join("\\t", map { my $v = $_ // \'\'; '
        "$v =~ s/[\\t\\n]/ /g; $v } @$_) } @$r) : '' }"
    )


def _perl(text):
    return "'" + str(text).replace("\\", "\\\\").replace("'", "\\'") + "'"


def merge(*sources):
    """the events of all sources, sorted, the same event of several sources
    only once"""
    events = sorted(
        (float(t), str(d), str(r), str(v))
        for source in sources
        for t, d, r, v in source
    )
    result = []
    seen = set()
    second = None
    for event in events:
        moment = int(event[0])
        if moment != second:
            second = moment
            seen = set()
        key = event[1:]
        if key in seen:
            continue
        seen.add(key)
        result.append(event)
    return result
