"""Why did it happen: the set commands FHEM recorded with who issued them
(fhempy_setSource in 10_fhempy.pm) matched to the changes of the story.

action = (ts, device, args, source, module, by, trigger)
source: user (module = client TYPE e.g. FHEMWEB, by = its name, trigger =
its address), fhempy (by = the fhempy device, e.g. the dashboard) or auto
(module = TYPE e.g. DOIF, by = the DOIF, trigger = "device: event" or
"timer"). Pure functions, no FHEM access.
"""

import bisect
import collections

# a set command comes shortly before the event of the device, slow devices
# (radio, cloud) confirm it a few seconds later
MATCH_BEFORE = 15
MATCH_AFTER = 2
# the times of a command and its event are rounded
SAME_TIME = 0.05
MAX_STEPS = 4


def index(actions):
    """device -> (sorted times, actions in the same order)"""
    rows = collections.defaultdict(list)
    for action in actions:
        rows[action[1]].append(action)
    result = {}
    for device, found in rows.items():
        found.sort(key=lambda action: action[0])
        result[device] = ([action[0] for action in found], found)
    return result


def find(indexed, device, ts, value=None):
    """the set command which most likely caused the change of device at ts:
    the last one with this value (two quick commands are confirmed one after
    the other), else the last one before it, else the first one after it"""
    rows = indexed.get(device)
    if not rows:
        return None
    # the times are sorted once in index: a list per lookup made the story of
    # a device with thousands of set commands quadratic
    times, found = rows
    first = bisect.bisect_left(times, ts - MATCH_BEFORE)
    pos = bisect.bisect_right(times, ts + SAME_TIME)
    if value:
        for action in reversed(found[first:pos]):
            if value in action[2].split(" "):
                return action
    if pos > first:
        return found[pos - 1]
    if pos < len(times) and times[pos] <= ts + MATCH_AFTER:
        return found[pos]
    return None


def cause(action, infos=None):
    """dict for the detail page, with a readable text"""
    if action is None:
        return None
    ts, device, args, source, module, by, trigger = action
    result = {
        "ts": ts,
        "args": args,
        "source": source,
        "module": module,
        "by": by,
        "trigger": trigger,
        "text": text(action, infos or {}),
    }
    if by:
        result["by_label"] = _label(infos or {}, by)
    trigger_device = trigger_device_of(trigger)
    if trigger_device:
        result["trigger_device"] = trigger_device
        result["trigger_label"] = trigger_text(trigger, infos or {})
    return result


def _label(infos, name):
    info = infos.get(name) or {}
    alias = info.get("alias") or ""
    return alias or name


def trigger_device_of(trigger):
    """'Hallway: motion' -> 'Hallway'"""
    if not trigger or trigger == "timer" or ": " not in trigger:
        return ""
    return trigger.split(": ", 1)[0]


def trigger_text(trigger, infos):
    if not trigger:
        return ""
    if trigger == "timer":
        return "time"
    device = trigger_device_of(trigger)
    if not device:
        return trigger
    event = trigger.split(": ", 1)[1]
    return f"{_label(infos, device)}: {event}" if event else _label(infos, device)


def text(action, infos):
    """e.g. 'by DOIF di_hall, started by Hallway motion: motion'"""
    _, _, args, source, module, by, trigger = action
    if source == "user":
        where = module or "FHEM"
        return f"by hand ({where}{', ' + trigger if trigger else ''})"
    if source == "fhempy":
        if not by:
            return "by fhempy"
        return f"by {_label(infos, by)}"
    if by:
        out = f"by {module} {_label(infos, by)}" if module else f"by {by}"
    elif module:
        out = f"by a {module}"
    else:
        out = "by a command without client (e.g. a Perl function)"
    started = trigger_text(trigger, infos)
    if started:
        out += f", started by {started}"
    return out


def chain(device, ts, find_action, find_change, infos, value="", steps=MAX_STEPS):
    """steps back from the change of device at ts: [{device, ts, text,
    cause}], each started by the change of the trigger device before it.
    find_action(device, ts, value) -> action or None,
    find_change(device, before) -> (ts, reading, value) or None"""
    result = []
    seen = set()
    while device and steps > 0 and (device, round(ts)) not in seen:
        seen.add((device, round(ts)))
        steps -= 1
        action = find_action(device, ts, value)
        if action is None:
            result.append(
                {
                    "device": device,
                    "ts": ts,
                    "cause": None,
                    "text": f"{_label(infos, device)}: reported by the device itself "
                    "(no set command in FHEM)",
                }
            )
            break
        item = cause(action, infos)
        result.append(
            {
                "device": device,
                "ts": action[0],
                "cause": item,
                "text": f"{_label(infos, device)}: set {action[2]} {item['text']}",
            }
        )
        next_device = item.get("trigger_device")
        if not next_device:
            break
        change = find_change(next_device, action[0] + 1)
        if change is None:
            break
        device, ts, value = next_device, change[0], change[2]
    return result


def attach(entries, actions, infos):
    """adds the cause to the entries of the story (and their children)"""
    indexed = index(actions)
    for entry in entries:
        children = entry.get("children")
        if children:
            for child in children:
                found = cause(
                    find(indexed, child["device"], child["ts"], child.get("value")),
                    infos,
                )
                if found:
                    child["cause"] = found
            causes = {
                (c["cause"]["source"], c["cause"]["by"])
                for c in children
                if c.get("cause")
            }
            if len(causes) == 1 and all(c.get("cause") for c in children):
                entry["cause"] = children[0]["cause"]
            continue
        if entry.get("device"):
            found = cause(
                find(indexed, entry["device"], entry["ts"], entry.get("value")), infos
            )
            if found:
                entry["cause"] = found
    return entries
