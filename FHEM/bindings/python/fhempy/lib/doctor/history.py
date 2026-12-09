"""How many errors and warnings came per hour and day. Pure functions,
doctor.py keeps the data and stores it.

The data is a dict:
    last    time of the newest log line counted (lines of a log file read
            again after a restart are not counted twice)
    hours   {"2026-12-05T10": {"e": 2, "w": 3, "m": {key: [level, count]},
            "open": [errors, warnings]}}: log messages of this hour
            (grouped like the findings) and the open findings (not log) at
            the last check in this hour
    days    {"2026-12-05": {id: [level, kind, title]}}: findings (not log)
            which were open on this day
    msgs    {key: message}: an example message of every group
"""

import datetime

from . import checks

KEEP_DAYS = 30
HOURS_SHOWN = 48
MAX_MESSAGES = 50


def new():
    return {"last": "", "hours": {}, "days": {}, "msgs": {}}


def clean(data):
    """data read from a file, broken parts dropped"""
    result = new()
    if not isinstance(data, dict):
        return result
    result["last"] = str(data.get("last") or "")
    for name in ("hours", "days", "msgs"):
        if isinstance(data.get(name), dict):
            result[name] = data[name]
    return result


def log_time(value):
    """2026.12.05 10:00:01.123 -> 2026-12-05 10:00:01.123"""
    return str(value).replace(".", "-", 2)


def hour_key(time_):
    """2026-12-05 10:00:01 / datetime -> 2026-12-05T10"""
    if isinstance(time_, datetime.datetime):
        return time_.strftime("%Y-%m-%dT%H")
    return f"{str(time_)[:10]}T{str(time_)[11:13]}"


def _hour(data, key):
    return data["hours"].setdefault(key, {"e": 0, "w": 0, "m": {}})


def add_log(data, entries):
    """counts log entries [(time, level, message[, key])] of parse_log, only those
    newer than the last one counted. Returns how many were counted."""
    added = 0
    last = data.get("last", "")
    for entry in entries:
        time_, level, message = entry[:3]
        time_ = log_time(time_)
        if time_ <= last:
            continue
        last = time_
        hour = _hour(data, hour_key(time_))
        hour["e" if level <= 1 else "w"] += 1
        key = entry[3] if len(entry) > 3 else checks.normalize(message)
        item = hour["m"].get(key)
        if item is None:
            if len(hour["m"]) >= MAX_MESSAGES:
                added += 1
                continue
            item = hour["m"][key] = [level, 0]
            data["msgs"][key] = message[:400]
        item[0] = min(item[0], level)
        item[1] += 1
        added += 1
    data["last"] = last
    return added


def add_open(data, findings, now):
    """remembers the findings (not log) which are open now"""
    items = [f for f in findings if f.get("kind") != "log"]
    counts = [
        sum(f["level"] == "error" for f in items),
        sum(f["level"] == "warning" for f in items),
    ]
    _hour(data, hour_key(now))["open"] = counts
    day = data["days"].setdefault(now.strftime("%Y-%m-%d"), {})
    for f in items:
        if f["level"] in ("error", "warning"):
            day[f["id"]] = [f["level"], f.get("kind", ""), f.get("title", "")]


def prune(data, now, keep_days=KEEP_DAYS):
    first = now - datetime.timedelta(days=keep_days)
    first_hour, first_day = hour_key(first), first.strftime("%Y-%m-%d")
    data["hours"] = {k: v for k, v in data["hours"].items() if k >= first_hour}
    data["days"] = {k: v for k, v in data["days"].items() if k >= first_day}
    used = {key for hour in data["hours"].values() for key in hour.get("m", {})}
    data["msgs"] = {k: v for k, v in data["msgs"].items() if k in used}


def _keys(unit, now):
    if unit == "day":
        return [
            (now - datetime.timedelta(days=n)).strftime("%Y-%m-%d")
            for n in range(KEEP_DAYS - 1, -1, -1)
        ]
    return [
        hour_key(now - datetime.timedelta(hours=n))
        for n in range(HOURS_SHOWN - 1, -1, -1)
    ]


def _hours_of(data, unit, key):
    if unit == "day":
        return [v for k, v in data["hours"].items() if k[:10] == key]
    hour = data["hours"].get(key)
    return [hour] if hour else []


def series(data, unit, now, message=None):
    """[{key, e, w, open: [errors, warnings] or None}] for the chart: the
    last 48 hours or the last 30 days. open of a day is its highest.
    message: log id of a message, its count is added as k"""
    unit = "day" if unit == "day" else "hour"
    buckets = []
    for key in _keys(unit, now):
        hours = _hours_of(data, unit, key)
        opens = [h["open"] for h in hours if h.get("open")]
        buckets.append(
            {
                "key": key,
                "e": sum(h.get("e", 0) for h in hours),
                "w": sum(h.get("w", 0) for h in hours),
                "open": max(opens, key=sum) if opens else None,
            }
        )
        if message:
            buckets[-1]["k"] = sum(
                count
                for h in hours
                for key_, (_, count) in h.get("m", {}).items()
                if checks.log_id(key_) == message
            )
    return buckets


def trend(data, now):
    """errors and warnings of the log in the last 7 days and the 7 days
    before"""
    week = hour_key(now - datetime.timedelta(days=7))
    before = hour_key(now - datetime.timedelta(days=14))
    current = previous = 0
    for key, hour in data["hours"].items():
        count = hour.get("e", 0) + hour.get("w", 0)
        if key >= week:
            current += count
        elif key >= before:
            previous += count
    return {"week": current, "before": previous}


def detail(data, unit, key, lang="EN"):
    """what came in an hour or on a day: log messages (most first) and the
    findings which were open on that day"""
    unit = "day" if unit == "day" else "hour"
    groups = {}
    for hour in _hours_of(data, unit, key):
        for msg_key, (level, count) in hour.get("m", {}).items():
            group = groups.setdefault(msg_key, [level, 0])
            group[0] = min(group[0], level)
            group[1] += count
    messages = []
    for msg_key, (level, count) in groups.items():
        message = data["msgs"].get(msg_key, msg_key)
        messages.append(
            {
                "id": checks.log_id(msg_key),
                "level": "error" if level <= 1 else "warning",
                "count": count,
                "message": message,
                "help": checks.explain(message, lang),
            }
        )
    messages.sort(key=lambda m: (m["level"] != "error", -m["count"]))
    opened = [
        {"id": id_, "level": level, "kind": kind, "title": title}
        for id_, (level, kind, title) in data["days"].get(key[:10], {}).items()
    ]
    opened.sort(key=lambda f: (f["level"] != "error", f["title"]))
    hours = _hours_of(data, unit, key)
    return {
        "unit": unit,
        "key": key,
        "e": sum(h.get("e", 0) for h in hours),
        "w": sum(h.get("w", 0) for h in hours),
        "messages": messages,
        "open": opened,
    }
