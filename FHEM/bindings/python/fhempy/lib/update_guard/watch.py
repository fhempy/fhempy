"""What update_guard knows about the devices, without FHEM: how often each
device reports values (learned from samples), the plan of a check after an
update and its result.

A sample is {name: row} with row = {"t": epoch of the newest value reading,
"type": TYPE, "state": STATE, "only_state": True if the device has no
reading besides state, "reach": {reading: value} of the connection readings,
"error": text of an error reading, "disabled": bool, "fhempy": FHEMPYTYPE}.
"""

import datetime
import re

# days of learned gaps which are kept
HISTORY_DAYS = 7
# a device gets at least this long after the start to report
MIN_WAIT = 10 * 60
# only devices which never were silent longer than this have to report a
# value. Lamps, contacts and other things people use are silent longer every
# night: silence says nothing about them, they are only checked for a lost
# connection or an error
REGULAR = 6 * 3600
# a device must be known this long, before it is only checked for errors too
MIN_KNOWN = 24 * 3600
# the result is shown as ok when all devices which report within this time
# are back, rarely reporting devices are watched afterwards
QUICK = 2 * 3600
# devices with a problem are read again this often, they may come back
RECHECK = 3600

# module types which are no devices in the home, they don't report values
NOT_DEVICES = {
    "DOIF",
    "notify",
    "at",
    "FileLog",
    "DbLog",
    "SVG",
    "watchdog",
    "FHEMWEB",
    "telnet",
    "Global",
    "eventTypes",
    "readingsGroup",
    "readingsProxy",
    "weblink",
    "dummy",
    "structure",
    "LightScene",
    "WeekdayTimer",
    "Twilight",
    "allowed",
    "autocreate",
    "logProxy",
    "HTTPSRV",
    "BindingsIo",
    "fhempyServer",
}
# fhempy tools: their readings say nothing about the update
NOT_DEVICES_FHEMPY = {"update_guard", "notifications", "doctor", "timeline"}
# readings which don't count as a value: written by fhempy itself while a
# device starts or fails
NOT_VALUES = (
    "update_status",
    "startup",
    "connection",
    "connection_error",
    "availability",
    "error",
    "last_error",
)
ERROR_READINGS = ("error", "last_error", "connection_error")
REACH_READINGS = {
    "state": (),
    "availability": ("offline", "unavailable"),
    "available": ("false", "0", "no", "offline"),
    "reachable": ("false", "0", "no"),
    "online": ("false", "0", "no"),
    "connection": ("disconnected", "offline", "lost", "error", "auth_error"),
    "Activity": ("dead",),
}
BAD_STATE_RE = re.compile(
    r"\b(disconnected|unreachable|offline|dead|unavailable|lost|error|failed|"
    r"fehler|exception|connecting|initiali[sz]ing|not connected|"
    r"login required|auth_error|retry|retrying)\b",
    re.IGNORECASE,
)

OK = "ok"
WAITING = "waiting"
SILENT = "silent"
ERROR = "error"


def is_bad(row):
    """the device says it has no connection or an error"""
    if BAD_STATE_RE.search(str(row.get("state") or "")):
        return True
    for reading, value in (row.get("reach") or {}).items():
        bad = REACH_READINGS.get(reading)
        if reading == "state":
            if BAD_STATE_RE.search(str(value)):
                return True
        elif bad and str(value).strip().lower() in bad:
            return True
    return False


def error_text(row):
    for reading in ERROR_READINGS:
        value = str((row.get("reach") or {}).get(reading) or "").strip()
        if value:
            return value
    if is_bad(row):
        return str(row.get("state") or "")
    return ""


def is_device(name, row, ignore=None):
    if row.get("disabled"):
        return False
    if row.get("type") in NOT_DEVICES:
        return False
    if row.get("fhempy") in NOT_DEVICES_FHEMPY:
        return False
    if ignore is not None and ignore.fullmatch(name):
        return False
    return True


def counts_as_value(reading, value, only_state):
    """an event of a device which is checked: is it a value?"""
    if reading in NOT_VALUES:
        return False
    if reading == "state":
        # fhempy devices write state "connecting" etc. while they start
        return only_state and not BAD_STATE_RE.search(str(value))
    return True


class Learner:
    """how long each device is silent at most between two values"""

    def __init__(self, data=None):
        self.devices = {}
        if isinstance(data, dict):
            for name, item in data.items():
                if isinstance(item, dict) and isinstance(item.get("t"), (int, float)):
                    gaps = item.get("gaps")
                    item["gaps"] = gaps if isinstance(gaps, dict) else {}
                    self.devices[str(name)] = item

    def to_json(self):
        return self.devices

    def add(self, sample, now):
        """sample of all devices; devices missing in it were deleted"""
        oldest = (
            datetime.date.fromtimestamp(now) - datetime.timedelta(days=HISTORY_DAYS)
        ).isoformat()
        devices = {}
        for name, row in sample.items():
            previous = self.devices.get(name)
            gaps = dict(previous["gaps"]) if previous else {}
            t = row["t"]
            if previous and t > previous["t"]:
                gap = t - previous["t"]
                day = datetime.date.fromtimestamp(t).isoformat()
                gaps[day] = max(gaps.get(day, 0), round(gap))
            gaps = {day: gap for day, gap in gaps.items() if day >= oldest}
            item = {key: value for key, value in row.items() if key != "reach"}
            item["since"] = previous.get("since", now) if previous else now
            item["bad"] = is_bad(row)
            if item["bad"]:
                item["bad_at"] = now
            elif previous and previous.get("bad_at", 0) > now - HISTORY_DAYS * 86400:
                item["bad_at"] = previous["bad_at"]
            item["error"] = error_text(row)
            item["gaps"] = gaps
            devices[name] = item
        self.devices = devices

    @staticmethod
    def max_gap(item):
        gaps = item.get("gaps") or {}
        return max(gaps.values()) if gaps else None

    def learned(self):
        return sum(
            1
            for name, item in self.devices.items()
            if item.get("gaps") and is_device(name, item)
        )


def plan(devices, started, grace, interval, ignore=None):
    """what is expected from each device after the start (epoch started):
    {"devices": {name: item}, "skipped": {name: reason}}

    item["value"]: it has to report a value until the deadline, otherwise
    only a lost connection or an error at the deadline is a problem."""
    items = {}
    skipped = {}
    for name, item in devices.items():
        if not is_device(name, item, ignore):
            continue
        if item.get("bad"):
            skipped[name] = "offline"
            continue
        usual = Learner.max_gap(item) or 0
        silent = started - item["t"]
        known = started - item.get("since", started) >= MIN_KNOWN
        if known and 0 < usual <= REGULAR and silent > max(3600, 3 * usual + interval):
            # stopped reporting already before the update
            skipped[name] = "silent before"
            continue
        gap = max(usual, silent)
        value = known and gap <= REGULAR
        if not value and item.get("bad_at"):
            # goes offline now and then on its own, e.g. a TV
            skipped[name] = "often offline"
            continue
        wait = max(MIN_WAIT, 1.5 * gap + interval) if value else MIN_WAIT
        items[name] = {
            "deadline": round(started + grace + wait),
            "status": WAITING,
            "value": value,
            "type": item.get("type", ""),
            "only_state": bool(item.get("only_state")),
            "error_before": item.get("error", ""),
            "error": "",
        }
    return {"devices": items, "skipped": skipped}


def evaluate(check, rows, now, queried=()):
    """rows: current sample of the devices which didn't report yet (queried:
    the names asked for, a name without row was deleted).
    Returns the names whose status changed."""
    changed = []
    started = check["started"]
    for name, item in list(check["devices"].items()):
        if item["status"] == OK:
            continue
        row = rows.get(name)
        if row is None:
            if name in queried:
                # deleted in the meantime
                del check["devices"][name]
                changed.append(name)
            continue
        if row.get("disabled"):
            # switched off by the user
            del check["devices"][name]
            changed.append(name)
            continue
        bad = is_bad(row)
        error = error_text(row)
        if error == item.get("error_before") and not bad:
            # an old error text, not the reason
            error = ""
        if row["t"] > started and not bad:
            status = OK
        elif now >= item["deadline"]:
            if bad:
                status = ERROR
            else:
                status = SILENT if item["value"] else OK
        else:
            status = WAITING
        if status == OK:
            error = ""
            item["reported"] = row["t"] > started
        if status != item["status"] or error != item.get("error", ""):
            item["status"] = status
            item["error"] = error
            changed.append(name)
    return changed


def summary(check):
    devices = check["devices"].values()
    ok = sum(1 for d in devices if d["status"] == OK)
    waiting = [d for d in devices if d["status"] == WAITING]
    problems = sum(1 for d in devices if d["status"] in (SILENT, ERROR))
    quick_end = check["started"] + check.get("grace", 0) + QUICK
    quick_waiting = sum(1 for d in waiting if d["deadline"] <= quick_end)
    return {
        "total": len(check["devices"]),
        "ok": ok,
        "reported": sum(1 for d in devices if d["status"] == OK and d.get("reported")),
        "waiting": len(waiting),
        "quick_waiting": quick_waiting,
        "problems": problems,
    }


def phase(check):
    """checking: frequent devices aren't back yet, problems, ok"""
    s = summary(check)
    if s["problems"]:
        return "problems"
    if s["quick_waiting"]:
        return "checking"
    return "ok"


def next_wake(check, now):
    """epoch of the next decision: next deadline of a waiting device,
    devices with a problem are read again from time to time"""
    times = [d["deadline"] for d in check["devices"].values() if d["status"] == WAITING]
    if any(d["status"] in (SILENT, ERROR) for d in check["devices"].values()):
        times.append(now + RECHECK)
    return min(times, default=now)


def finished(check):
    """every device is fine; with a problem the check goes on, the device
    may come back"""
    return all(d["status"] == OK for d in check["devices"].values())
