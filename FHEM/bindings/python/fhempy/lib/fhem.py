import asyncio
import inspect
import itertools
import logging
import os
import platform
import socket
import time
from datetime import datetime

import websockets

from . import updates
from .json_utils import json_dumps, json_loads
from .version import __version__

logger = logging.getLogger(__name__)

function_active = []
# futures of commands waiting for a change of function_active
function_waiters = []
update_locks = {}
# task which called readingsBeginUpdate, to detect a missing readingsEndUpdate
update_lock_owners = {}
# readings commands collected between readingsBeginUpdate and readingsEndUpdate,
# they are sent to FHEM in one roundtrip on readingsEndUpdate
bulk_updates = {}
wsconnection = None
# time of the FHEM connection: right after connecting FHEM handles the Define
# of all fhempy devices (slow on small computers), replies sent meanwhile are
# expected to be slow and only logged as warning
connected_at = 0.0
STARTUP_PHASE = 300
release_check_lock = asyncio.Lock()
# name of the BindingsIo device of this fhempy (from its version request)
# and the newest version found, for the notification center
io_name = ""
latest_version = None
# callbacks for events of other FHEM devices: {device name: [callback]}
event_listeners = {}
# recorder device name -> callback, see setEventRecorder
recorder_listeners = {}
recorder_with_sets = set()
# ids to match FHEM replies to commands sent by fhempy
await_ids = itertools.count(1)
# BindingsIo updates readings from a list, no Perl code has to be compiled
# with eval for each update. Detected after the connection, older BindingsIo
# versions get Perl code.
structured_readings = False
# BindingsIo runs typed operations ("op" + "args", see BindingsIo_ops) instead
# of Perl code, values are never compiled as code. Protocol 2 and newer.
operations = False
# readings updates are sent without waiting for FHEM's reply. Protocol 3 and
# newer, BindingsIo doesn't send a reply for them.
readings_without_reply = False
# readings updates waiting to be sent: {device: [[trigger, readings], ...]}.
# They are sent in the next loop iteration, several updates of a device in a
# row become one readings update in FHEM (one message, one event trigger).
pending_readings = {}
_flush_task = None
_flush_lock = None
CAPABILITIES_NAME = "fhempy_capabilities"
CAPABILITIES_LABEL = "BindingsIo protocol check"
CAPABILITIES_CMD = (
    "defined(&BindingsIo_protocol) ? BindingsIo_protocol() : "
    "(defined(&BindingsIo_readings) ? 1 : 0)"
)


class _Readings(list):
    """readings of readingsBeginUpdate: [reading, value, changed, ifchanged]"""


# TODO use run_coroutine_threadsafe if asyncio.get_event_loop() == None
# this would make all functions threadsafe


def updateConnection(ws):
    global wsconnection, structured_readings, operations, readings_without_reply
    global connected_at, _flush_task, _flush_lock
    wsconnection = ws
    connected_at = time.time()
    # FHEM might have been updated or downgraded meanwhile
    structured_readings = False
    operations = False
    readings_without_reply = False
    # updates for the old connection are lost, like their commands
    pending_readings.clear()
    _flush_task = None
    _flush_lock = None


async def detect_capabilities():
    """Ask BindingsIo which messages it supports, once after connecting."""
    global structured_readings, operations, readings_without_reply
    while True:
        ret = await sendCommandName(
            CAPABILITIES_NAME, CAPABILITIES_CMD, label=CAPABILITIES_LABEL
        )
        if not no_answer(ret) or ret.reason == CONNECTION_CLOSED:
            break
        # FHEM is still busy (e.g. starting on a slow system): without an
        # answer fhempy would fall back to Perl code for every reading update,
        # which makes FHEM even slower, so ask again
        logger.info("Asking BindingsIo for its protocol again")
    try:
        protocol = int(ret)
    except (TypeError, ValueError):
        protocol = 0
    structured_readings = protocol >= 1
    operations = protocol >= 2
    readings_without_reply = protocol >= 3
    logger.debug(f"BindingsIo protocol {protocol}")


async def _op(name, op, args, perl, hash=None):
    """Run the operation op of BindingsIo, older BindingsIo get Perl code."""
    if not operations:
        if hash is not None:
            return await sendCommandHash(hash, perl)
        return await sendCommandName(name, perl)
    fields = {"op": op, "args": args}
    if hash is not None:
        return await sendCommandHash(hash, None, fields)
    return await sendCommandName(name, None, fields=fields)


async def _send_readings(hash, readings, do_trigger):
    if not readings_without_reply:
        return await sendCommandName(
            hash["NAME"], None, fields={"readings": readings, "trigger": do_trigger}
        )
    queue_readings(hash["NAME"], readings, do_trigger)
    return ""


def queue_readings(name, readings, do_trigger):
    """Sends the readings in the next loop iteration without waiting for
    FHEM's reply. Updates of the same device until then are sent together.

    FHEM handles the messages of a device in the order they arrive, so a
    command sent later (e.g. ReadingsVal) sees the new values: every command
    sends the waiting readings first (send_and_wait)."""
    global _flush_task
    trigger = 1 if do_trigger else 0
    batches = pending_readings.setdefault(name, [])
    if batches and batches[-1][0] == trigger:
        batches[-1][1].extend(readings)
    else:
        batches.append([trigger, list(readings)])
    if _flush_task is None or _flush_task.done():
        _flush_task = asyncio.get_running_loop().create_task(flush_readings())


def _get_flush_lock():
    global _flush_lock
    if _flush_lock is None:
        _flush_lock = asyncio.Lock()
    return _flush_lock


async def flush_readings():
    """Sends all waiting readings updates, in the order they were made."""
    lock = _get_flush_lock()
    if not pending_readings and not lock.locked():
        return
    async with lock:
        while pending_readings:
            name = next(iter(pending_readings))
            for trigger, readings in pending_readings.pop(name):
                await _send_without_reply(
                    {
                        "NAME": name,
                        "msgtype": "command",
                        "noreply": 1,
                        "readings": readings,
                        "trigger": trigger,
                    }
                )


async def _send_without_reply(msg):
    connection = wsconnection
    if connection is None or connection.is_closed():
        logger.debug(f"{msg['NAME']}: FHEM connection closed, readings not sent")
        return
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(f"<<< readings: {msg}")
    try:
        await connection.send(json_dumps(msg))
    except websockets.exceptions.ConnectionClosed:
        logger.debug(f"{msg['NAME']}: FHEM connection closed, readings not sent")
    except Exception:
        logger.exception(f"{msg['NAME']}: failed to send readings")


def fhempy_stopping():
    """True while fhempy undefines all devices for a restart, update or
    shutdown, False if a single device is deleted, modified or disabled"""
    return bool(getattr(wsconnection, "_stopping", False))


# FHEM waits this long (ms) for a function reply if it doesn't send its timeout,
# see BindingsIo_Write in 10_BindingsIo.pm
DEFAULT_FUNCTION_TIMEOUT = 3000
DEFAULT_DEFINE_TIMEOUT = 30000


def setFunctionActive(hash):
    entry = {"NAME": hash["NAME"], "id": hash.get("id"), "timer": None}
    timeout = hash.get("timeout")
    if timeout is None:
        if hash.get("function") == "Define":
            timeout = DEFAULT_DEFINE_TIMEOUT
        else:
            timeout = DEFAULT_FUNCTION_TIMEOUT
    try:
        entry["timer"] = asyncio.get_running_loop().call_later(
            int(timeout) / 1000, expireFunction, entry
        )
    except RuntimeError:
        # no running loop, the function stays active until it finishes
        pass
    function_active.append(entry)
    notifyFunctionWaiters()


def removeActiveFunction(entry):
    for i, active in enumerate(function_active):
        if active is entry:
            del function_active[i]
            return True
    return False


def expireFunction(entry):
    # FHEM stopped waiting for the reply, it handles commands of all devices again
    if removeActiveFunction(entry):
        if wsconnection is None or not wsconnection.is_closed():
            logger.warning(
                f"FHEM stopped waiting for {entry['NAME']}, "
                "commands of other devices are sent again"
            )
        notifyFunctionWaiters()


def setFunctionInactive(hash):
    entry = None
    for active in reversed(function_active):
        if active["NAME"] == hash.get("NAME") and active["id"] == hash.get("id"):
            entry = active
            break
    if entry is None:
        # function already expired or wasn't a function call
        return
    if entry["timer"] is not None:
        entry["timer"].cancel()
    removeActiveFunction(entry)
    notifyFunctionWaiters()


def notifyFunctionWaiters():
    for waiter in function_waiters:
        if not waiter.done():
            waiter.set_result(None)
    function_waiters.clear()


async def waitForFunction(name):
    # while FHEM waits for a function reply, it only handles
    # commands of the device which called the function
    while len(function_active) != 0 and function_active[-1]["NAME"] != name:
        waiter = asyncio.get_running_loop().create_future()
        function_waiters.append(waiter)
        try:
            await waiter
        finally:
            if waiter in function_waiters:
                function_waiters.remove(waiter)


async def getDeviceHashName(hash, typeinternal, typevalue, internal, value):
    if operations:
        args = _find_args(typeinternal, typevalue, internal, value)
        return await sendCommandName(
            hash["NAME"], None, hash, fields={"op": "find_device", "args": args}
        )
    cmd = (
        "foreach my $fhem_dev (sort keys %main::defs) {"
        + "  return $main::defs{$fhem_dev}{NAME} if("
        + _perlDeviceMatch(typeinternal, typevalue, internal, value)
        + ");;"
        + "}"
        + "return 0;;"
    )
    return await sendCommandHash(hash, cmd)


async def getUniqueId(hash):
    return await _op(hash["NAME"], "unique_id", {}, "getUniqueId()", hash)


async def init_done(hash):
    res = await _op(hash["NAME"], "init_done", {}, "$init_done", hash)
    return int(res)


async def ReadingsVal(name, reading, default):
    cmd = (
        f"ReadingsVal({perlString(name)}, {perlString(reading)}, {perlString(default)})"
    )
    args = {"name": name, "reading": reading, "default": str(default)}
    return await _op(name, "readings_val", args, cmd)


async def AttrVal(name, attr, default):
    cmd = f"AttrVal({perlString(name)}, {perlString(attr)}, {perlString(default)})"
    args = {"name": name, "attr": attr, "default": str(default)}
    return await _op(name, "attr_val", args, cmd)


async def InternalVal(name, internal, default):
    cmd = (
        f"InternalVal({perlString(name)}, {perlString(internal)}, "
        f"{perlString(default)})"
    )
    args = {"name": name, "internal": internal, "default": str(default)}
    return await _op(name, "internal_val", args, cmd)


async def addToDevAttrList(name, attr_list):
    cmd = f"addToDevAttrList({perlString(name)}, {perlString(attr_list)})"
    args = {"name": name, "list": attr_list}
    return await _op(name, "add_dev_attr_list", args, cmd)


def _setDevAttrListCmd(name, attr_list):
    attr_list += " IODev disable:0,1 "
    return (
        f"setDevAttrList({perlString(name)}, "
        f"{perlString(attr_list)}.$readingFnAttributes)"
    )


async def setDevAttrList(name, attr_list):
    args = {"name": name, "list": attr_list + " IODev disable:0,1 "}
    return await _op(
        name, "set_dev_attr_list", args, _setDevAttrListCmd(name, attr_list)
    )


async def getDeviceInfo(name, attrs, dev_attr_list=None):
    """Get $init_done and attribute values of a device in one roundtrip.

    attrs maps attribute names to their default values. If dev_attr_list is
    given, setDevAttrList is executed within the same roundtrip.
    Returns {"init_done": int, "attr": {attribute: value}}.
    """
    info = {"init_done": 0, "attr": {attr: str(d) for attr, d in attrs.items()}}
    if operations:
        args = {"name": name, "attrs": dict(info["attr"])}
        if dev_attr_list is not None:
            args["dev_attr_list"] = dev_attr_list + " IODev disable:0,1 "
        res = await sendCommandName(
            name, None, fields={"op": "device_info", "args": args}
        )
        return _device_info(name, info, res)

    name_esc = escapeValue(name)
    attr_vals = ",".join(
        f"'{escapeValue(attr)}'=>AttrVal('{name_esc}','{escapeValue(attr)}',"
        f"'{escapeValue(str(default))}')"
        for attr, default in attrs.items()
    )
    cmd = ""
    if dev_attr_list is not None:
        # needs to be the first command, BindingsIo adds the IODev list to it
        cmd = _setDevAttrListCmd(name, dev_attr_list) + ";;"
    cmd += "to_json({init_done=>$init_done,attr=>{" + attr_vals + "}})"

    res = await sendCommandName(name, cmd)
    return _device_info(name, info, res)


def _device_info(name, info, res):
    try:
        reply = res if isinstance(res, dict) else json_loads(res)
        info["init_done"] = int(reply["init_done"])
        for attr, value in reply["attr"].items():
            if attr in info["attr"] and value is not None:
                info["attr"][attr] = str(value)
    except Exception:
        logger.error(f"{name}: failed to get attribute values from FHEM")
    return info


def _get_update_lock(name):
    lock = update_locks.get(name)
    if lock is None:
        lock = update_locks[name] = asyncio.Lock()
    owner = update_lock_owners.get(name)
    if (
        lock.locked()
        and owner is not None
        and (owner is asyncio.current_task() or owner.done())
    ):
        # readingsBeginUpdate without readingsEndUpdate, usually caused by an
        # exception in the module between both calls. Waiting for the lock
        # would block all readings updates of this device for 120s.
        logger.debug(f"{name}: dropping unfinished readingsBeginUpdate")
        update_lock_owners.pop(name, None)
        bulk_updates.pop(name, None)
        lock.release()
    return lock


async def readingsBeginUpdate(hash):
    lock = _get_update_lock(hash["NAME"])
    try:
        await asyncio.wait_for(lock.acquire(), 120)
    except asyncio.TimeoutError:
        logger.error(
            f"{hash['NAME']}: readingsBeginUpdate couldn't acquire lock,"
            + " caused by readingsBeginUpdate without End or Single update inbetween"
        )
    update_lock_owners[hash["NAME"]] = asyncio.current_task()
    if structured_readings:
        bulk_updates[hash["NAME"]] = _Readings()
        return
    bulk_updates[hash["NAME"]] = [
        "readingsBeginUpdate($defs{'" + escapeValue(hash["NAME"]) + "'});;"
    ]


async def readingsBulkUpdateIfChanged(hash, reading, value):
    try:
        value = convertValue(value)
        entry = bulk_updates.get(hash["NAME"])
        if isinstance(entry, _Readings):
            entry.append([reading, value, None, 1])
            return
        cmd = (
            "readingsBulkUpdateIfChanged($defs{'"
            + escapeValue(hash["NAME"])
            + "'},'"
            + escapeValue(reading)
            + "','"
            + escapeValue(value)
            + "');;"
        )
        if hash["NAME"] not in bulk_updates:
            logger.error(
                f"{hash['NAME']}: readingsBulkUpdateIfChanged of reading {reading} "
                + "without readingsBeginUpdate"
            )
            return
        bulk_updates[hash["NAME"]].append(cmd)
    except Exception:
        logger.exception("Failed to do readingsBulkUpdateIfChanged")


async def readingsBulkUpdate(hash, reading, value, changed=None):
    try:
        value = convertValue(value)
        entry = bulk_updates.get(hash["NAME"])
        if isinstance(entry, _Readings):
            entry.append([reading, value, changed, 0])
            return
        if changed is None:
            cmd = (
                "readingsBulkUpdate($defs{'"
                + escapeValue(hash["NAME"])
                + "'},'"
                + escapeValue(reading)
                + "','"
                + escapeValue(value)
                + "');;"
            )
        else:
            cmd = (
                "readingsBulkUpdate($defs{'"
                + escapeValue(hash["NAME"])
                + "'},'"
                + escapeValue(reading)
                + "','"
                + escapeValue(value)
                + "', "
                + str(changed)
                + ");;"
            )
        if hash["NAME"] not in bulk_updates:
            logger.error(
                f"{hash['NAME']}: readingsBulkUpdate of reading {reading} "
                + "without readingsBeginUpdate"
            )
            return
        bulk_updates[hash["NAME"]].append(cmd)
    except Exception:
        logger.exception("Failed to do readingsBulkUpdate")


async def readingsEndUpdate(hash, do_trigger):
    if hash["NAME"] not in bulk_updates:
        logger.error(f"{hash['NAME']}: readingsEndUpdate without readingsBeginUpdate")
        return None
    cmds = bulk_updates.pop(hash["NAME"])
    if isinstance(cmds, _Readings):
        try:
            return await _send_readings(hash, cmds, do_trigger)
        finally:
            update_lock_owners.pop(hash["NAME"], None)
            lock = update_locks.get(hash["NAME"])
            if lock is not None and lock.locked():
                lock.release()
    cmds.append(
        "readingsEndUpdate($defs{'"
        + escapeValue(hash["NAME"])
        + "'},"
        + str(do_trigger)
        + ");;"
    )
    try:
        return await sendCommandHash(hash, "".join(cmds))
    finally:
        update_lock_owners.pop(hash["NAME"], None)
        lock = update_locks.get(hash["NAME"])
        if lock is not None and lock.locked():
            lock.release()


async def readingsSingleUpdate(hash, reading, value, do_trigger):
    async with _get_update_lock(hash["NAME"]):
        value = convertValue(value)
        if structured_readings:
            return await _send_readings(hash, [[reading, value, None, 0]], do_trigger)
        cmd = (
            "readingsSingleUpdate($defs{'"
            + escapeValue(hash["NAME"])
            + "'},'"
            + escapeValue(reading)
            + "','"
            + escapeValue(value)
            + "',"
            + str(do_trigger)
            + ")"
        )
        return await sendCommandHash(hash, cmd)


async def readingsSingleUpdateIfChanged(hash, reading, value, do_trigger):
    async with _get_update_lock(hash["NAME"]):
        value = convertValue(value)
        if structured_readings:
            return await _send_readings(hash, [[reading, value, None, 1]], do_trigger)
        cmd = (
            "readingsBeginUpdate($defs{'"
            + escapeValue(hash["NAME"])
            + "'});;readingsBulkUpdateIfChanged($defs{'"
            + escapeValue(hash["NAME"])
            + "'},'"
            + escapeValue(reading)
            + "','"
            + escapeValue(value)
            + "');;readingsEndUpdate($defs{'"
            + escapeValue(hash["NAME"])
            + "'},"
            + str(do_trigger)
            + ");;"
        )
        return await sendCommandHash(hash, cmd)


async def CommandDefine(hash, definition: str):
    cmd = f"CommandDefine(undef, {perlString(definition)})"
    ret = await _op(hash["NAME"], "define", {"def": definition}, cmd, hash)
    if ret is not None:
        return command_error(ret)

    pos_fhempy = definition.find(" fhempy ")
    if pos_fhempy == -1:
        pos_fhempy = definition.find(" PythonModule ")
    if pos_fhempy > 0:
        devname = definition.split(" ")[0]
        iodev = await AttrVal(hash["NAME"], "IODev", "")
        if iodev != "":
            await CommandAttr(hash, f"{devname} IODev {iodev}")

        fhempytype = definition.split(" ")[2]
        await CommandAttr(hash, f"{devname} group {fhempytype}")

        room = await AttrVal(hash["NAME"], "room", "")
        if room != "":
            await CommandAttr(hash, f"{devname} room fhempy")


async def CommandList(hash, listcmd):
    cmd = f"CommandList(undef, {perlString(listcmd)})"
    return await _op(hash["NAME"], "list", {"def": listcmd}, cmd, hash)


async def CommandAttr(hash, attrdef):
    cmd = f"CommandAttr(undef, {perlString(attrdef)})"
    return command_error(await _op(hash["NAME"], "attr", {"def": attrdef}, cmd, hash))


# names of the default attributes fhempy already handled for a device
DEFAULT_ATTRS_READING = ".defaultAttrs"


async def setDefaultAttrs(hash, attrs, name=None):
    """Sets each default attribute once per device, if it is empty.

    Afterwards the attribute belongs to the user: a changed or deleted value
    is kept, also after restarts and updates. The handled attributes are
    stored in the hidden reading .defaultAttrs of the device.

    attrs: {attribute: value}, name: device, default is the device of hash
    """
    name = name or hash["NAME"]
    marker = await ReadingsVal(name, DEFAULT_ATTRS_READING, "")
    done = set(filter(None, marker.split(",")))
    handled = False
    for attr, value in attrs.items():
        if attr in done or value is None or value == "":
            continue
        done.add(attr)
        handled = True
        if await AttrVal(name, attr, "") == "":
            await CommandAttr(hash, f"{name} {attr} {value}")
    if handled:
        await readingsSingleUpdate(
            {"NAME": name}, DEFAULT_ATTRS_READING, ",".join(sorted(done)), 0
        )


async def CommandDeleteAttr(hash, deldef):
    cmd = f"CommandDeleteAttr(undef, {perlString(deldef)})"
    return command_error(
        await _op(hash["NAME"], "delete_attr", {"def": deldef}, cmd, hash)
    )


async def CommandDeleteReading(hash, deldef):
    cmd = f"CommandDeleteReading(undef, {perlString(deldef)})"
    return command_error(
        await _op(hash["NAME"], "delete_reading", {"def": deldef}, cmd, hash)
    )


async def FW_runJavascript(hash, javascript, detail=None):
    """Runs javascript in the open FHEMWEB pages, only on the detail page of
    the device `detail` if given."""
    pagefilter = f"'FILTER=' . {perlString(detail)}, " if detail else ""
    cmd = (
        "if(defined(&FW_directNotify)) { "
        'foreach my $fw (devspec2array("TYPE=FHEMWEB:FILTER=TEMPORARY!=1")) { '
        f'FW_directNotify({pagefilter}"#FHEMWEB:$fw", '
        f'{perlString(javascript)}, ""); }} }} ""'
    )
    args = {"js": javascript, "detail": detail or ""}
    return await _op(hash["NAME"], "run_javascript", args, cmd, hash)


async def setEventDevices(hash, devices):
    """FHEM sends the events of these devices to fhempy, they are passed to
    the callbacks registered with register_event_listener.
    Returns False if the FHEM modules are too old (update all needed)."""
    devspec = ",".join(devices)
    cmd = (
        "defined(&fhempy_setEventDevices) ? "
        f"(fhempy_setEventDevices({perlString(hash['NAME'])}, {perlString(devspec)})"
        " // 'ok') : 'old'"
    )
    ret = await _op(hash["NAME"], "event_devices", {"devspec": devspec}, cmd, hash)
    return ret != "old"


async def setEventFilter(hash, regexp):
    """after setEventDevices: FHEM only sends events matching regexp
    ("device:reading: value"), collected for 0.3 s with the newest value of
    each device:reading. An empty regexp sends every event at once again.
    Returns "ok", "old" if the FHEM modules are too old or an error message."""
    cmd = (
        "defined(&fhempy_setEventFilter) ? "
        f"(fhempy_setEventFilter({perlString(hash['NAME'])}, {perlString(regexp)})"
        " // 'ok') : 'old'"
    )
    return await _op(hash["NAME"], "event_filter", {"regexp": regexp}, cmd, hash)


def register_event_listener(device, callback):
    """callback(device, reading, value) is called (and awaited if it is a
    coroutine function) for every event of device,
    events without reading name (e.g. "on") are passed as reading state.
    Keep it short, it runs in the loop which receives the messages from FHEM."""
    event_listeners.setdefault(device, []).append(callback)


def unregister_event_listener(device, callback):
    callbacks = event_listeners.get(device, [])
    if callback in callbacks:
        callbacks.remove(callback)
    if not callbacks:
        event_listeners.pop(device, None)
        for key in [k for k in _dispatched if k[0] == device]:
            del _dispatched[key]


# (device, reading) -> (value, time) of events dispatched right away. A device
# with an event filter (setEventFilter) gets the newest value 0.3 s later
# again in an eventlist if another fhempy device listens without filter.
_dispatched = {}
_dispatched_cleaned = 0.0
# an eventlist entry with the value dispatched within this time (s) is a repeat
REPEAT_WINDOW = 2.0
# older values are dropped this often (s), otherwise the last value of every
# reading stayed in memory, also of deleted devices
DISPATCHED_CLEANUP = 60


def _remember_dispatched(key, value, now):
    global _dispatched_cleaned
    if now - _dispatched_cleaned >= DISPATCHED_CLEANUP:
        _dispatched_cleaned = now
        for old in [k for k, v in _dispatched.items() if now - v[1] >= REPEAT_WINDOW]:
            del _dispatched[old]
    _dispatched[key] = (value, now)


async def dispatch_event(device, event, collected=False):
    """collected: from an eventlist (setEventFilter), skipped if the listeners
    got the same value already"""
    parts = event.split(": ", 1)
    if len(parts) > 1:
        reading, value = parts
    else:
        reading, value = "state", parts[0]
    callbacks = event_listeners.get(device)
    if not callbacks:
        return
    key = (device, reading)
    now = time.monotonic()
    if collected:
        last = _dispatched.get(key)
        if last is not None and last[0] == value and now - last[1] < REPEAT_WINDOW:
            return
    else:
        _remember_dispatched(key, value, now)
    for callback in list(callbacks):
        try:
            result = callback(device, reading, value)
            # plain functions are fine for listeners without anything to await
            if inspect.isawaitable(result):
                await result
        except Exception:
            logger.exception(f"Failed to handle event of {device}: {event}")


async def setEventRecorder(hash, enable, skip=""):
    """FHEM sends the events of all devices to fhempy, collected once per
    second, they are passed to the callback registered with
    register_recorder_listener. Events matching the regexp skip
    ("device:reading: value") are only counted.
    Returns "ok", "old" if the FHEM modules are too old (update all needed)
    or an error message."""
    cmd = (
        "defined(&fhempy_setEventRecorder) ? "
        f"(fhempy_setEventRecorder({perlString(hash['NAME'])}, "
        f"{1 if enable else 0}, {perlString(skip)}) // 'ok') : 'old'"
    )
    args = {"enable": 1 if enable else 0, "skip": skip}
    return await _op(hash["NAME"], "event_recorder", args, cmd, hash)


async def set_command_recorder(hash, enable):
    """with setEventRecorder: FHEM also sends every set command with who
    issued it, see register_recorder_listener(with_sets=True).
    Returns "ok", "old" if the FHEM modules are too old or an error message."""
    cmd = (
        "defined(&fhempy_setSetRecorder) ? "
        f"(fhempy_setSetRecorder({perlString(hash['NAME'])}, "
        f"{1 if enable else 0}) // 'ok') : 'old'"
    )
    args = {"enable": 1 if enable else 0}
    return await _op(hash["NAME"], "set_recorder", args, cmd, hash)


def register_recorder_listener(device, callback, with_sets=False):
    """callback(events, skipped) is awaited for each batch of events of the
    recorder device: events is a list of (time, device, reading, value),
    skipped maps device names to the number of skipped events.
    with_sets: callback(events, skipped, sets), sets is a list of
    (time, device, args, source, detail, by, trigger) of set_command_recorder
    (by/trigger are empty with older FHEM modules)."""
    recorder_listeners[device] = callback
    if with_sets:
        recorder_with_sets.add(device)
    else:
        recorder_with_sets.discard(device)


def unregister_recorder_listener(device, callback):
    if recorder_listeners.get(device) == callback:
        del recorder_listeners[device]
        recorder_with_sets.discard(device)


def _recorded_sets(args):
    sets = []
    if len(args) < 3 or not isinstance(args[2], list):
        return sets
    for entry in args[2]:
        try:
            timestamp, name, cmd, source, detail = entry[:5]
            by, trigger = (list(entry[5:7]) + ["", ""])[:2]
            sets.append(
                (
                    float(timestamp),
                    name,
                    str(cmd),
                    str(source),
                    str(detail),
                    str(by or ""),
                    str(trigger or ""),
                )
            )
        except (TypeError, ValueError):
            logger.debug(f"Invalid recorded set: {entry}")
    return sets


def _recorded_events(entries):
    """[(time, device, reading, value, skipped by)] of FHEM's entries"""
    events = []
    for entry in entries or []:
        try:
            timestamp, name, event = entry[:3]
            parts = event.split(": ", 1)
            if len(parts) > 1:
                reading, value = parts
            else:
                reading, value = "state", parts[0]
            skipped_by = entry[3].split(",") if len(entry) > 3 and entry[3] else ()
            events.append((float(timestamp), name, reading, value, skipped_by))
        except (TypeError, ValueError, AttributeError):
            logger.debug(f"Invalid recorded event: {entry}")
    return events


async def _call_recorder(device, events, skipped, sets):
    callback = recorder_listeners.get(device)
    if callback is None:
        return
    try:
        if device in recorder_with_sets:
            await callback(events, skipped, sets)
        else:
            await callback(events, skipped)
    except Exception:
        logger.exception(f"Failed to handle recorded events of {device}")


async def dispatch_recorded_events(device, args):
    """events of one recorder (FHEM modules before the shared record)"""
    if recorder_listeners.get(device) is None or not args:
        return
    events = [e[:4] for e in _recorded_events(args[0])]
    skipped = args[1] if len(args) > 1 and isinstance(args[1], dict) else {}
    await _call_recorder(device, events, skipped, _recorded_sets(args))


async def dispatch_shared_record(args):
    """events of all recorders of the connection, encoded and sent once by
    FHEM: [events, {recorder: skipped}, {recorder: sets}, recorders]"""
    if not args:
        return
    entries = _recorded_events(args[0])
    skipped = args[1] if len(args) > 1 and isinstance(args[1], dict) else {}
    sets = args[2] if len(args) > 2 and isinstance(args[2], dict) else {}
    names = args[3] if len(args) > 3 and isinstance(args[3], list) else []
    names = set(names) | set(sets) | set(skipped)
    for device in sorted(names):
        if recorder_listeners.get(device) is None:
            continue
        events = [e[:4] for e in entries if device not in e[4] and e[1] != device]
        own_skipped = skipped.get(device)
        own_sets = _recorded_sets([None, None, sets.get(device) or []])
        if not events and not own_skipped and not own_sets:
            continue
        await _call_recorder(
            device,
            events,
            own_skipped if isinstance(own_skipped, dict) else {},
            own_sets,
        )


async def checkIfDeviceExists(hash, typeinternal, typevalue, internal, value):
    if operations:
        args = _find_args(typeinternal, typevalue, internal, value)
        found = await sendCommandName(
            hash["NAME"], None, hash, fields={"op": "find_device", "args": args}
        )
        return 0 if str(found) in ("0", "") else 1
    cmd = (
        "foreach my $fhem_dev (sort keys %main::defs) {"
        + "  return 1 if("
        + _perlDeviceMatch(typeinternal, typevalue, internal, value)
        + ");;"
        + "}"
        + "return 0;;"
    )
    return await sendCommandHash(hash, cmd)


def _find_args(typeinternal, typevalue, internal, value):
    return {
        "typeinternal": typeinternal,
        "typevalue": typevalue,
        "internal": internal,
        "value": value,
    }


def _perlDeviceMatch(typeinternal, typevalue, internal, value):
    dev = "$main::defs{$fhem_dev}"
    return (
        f"defined({dev}{{{perlString(typeinternal)}}})"
        f" && {dev}{{{perlString(typeinternal)}}} eq {perlString(typevalue)}"
        f" && defined({dev}{{{perlString(internal)}}})"
        f" && {dev}{{{perlString(internal)}}} eq {perlString(value)}"
    )


# UTILS FUNCTIONS TO SEND COMMAND TO FHEM
def escapeValue(value):
    # escape value for a single quoted perl string
    return value.replace("\\", "\\\\").replace("'", "\\'")


def perlString(value):
    # single quoted perl string literal, perl doesn't interpolate its content
    return "'" + escapeValue(str(value)) + "'"


def convertValue(value):
    if value is None:
        value = ""
    if value is True:
        value = 1
    if value is False:
        value = 0
    if isinstance(value, datetime):
        value = value.strftime("%Y-%m-%d %H:%M:%S")

    return str(value)


async def _send_version_message(**fields):
    msg = json_dumps({"msgtype": "version", **fields})
    logger.debug("<<< WS: " + msg)
    await wsconnection.send(msg)


async def check_update():
    """Refresh release readings once, without installing or blocking FHEM."""
    if release_check_lock.locked():
        return
    async with release_check_lock:
        await _send_version_message(update_check="checking")
        try:
            versions = await updates.get_versions(__version__)
        except Exception as error:
            logger.error("Failed to check fhempy updates: %s", error)
            # Preserve the last successful version information on network errors.
            reason = str(error) or type(error).__name__
            await _send_version_message(update_check=f"failed: {reason}")
            return
        global latest_version
        latest_version = versions[0]
        await notify_update()
        await _send_version_message(
            version_available=versions[0],
            version_options=",".join(versions),
            update_check="ok",
            version_release_notes=(
                '<html><a href="https://github.com/fhempy/fhempy/releases" target="_blank">'
                "Release Notes</a></html>"
            ),
        )


async def set_io_name(name):
    """BindingsIo asked for the version: now the update notification knows
    which device runs set update"""
    global io_name
    if not name or name == io_name:
        return
    io_name = name
    await notify_update()


async def notify_update():
    """new fhempy version in the notification center (module
    notifications), with an Update button of the BindingsIo device"""
    if not io_name or latest_version is None:
        return
    from packaging.version import InvalidVersion, Version

    from .core import notify

    hash = {"NAME": io_name}
    try:
        newer = Version(latest_version) > Version(__version__)
    except InvalidVersion:
        return
    try:
        if not newer:
            await notify.withdraw(hash, "update")
            return
        await notify.publish(
            hash,
            "update",
            {
                "DE": f"fhempy {latest_version} verfügbar",
                "EN": f"fhempy {latest_version} available",
            },
            {
                "DE": f"Installiert ist {__version__}. fhempy startet nach dem "
                "Update neu, FHEM läuft weiter.",
                "EN": f"Installed: {__version__}. fhempy restarts after the "
                "update, FHEM keeps running.",
            },
            url="https://github.com/fhempy/fhempy/releases",
            revision=latest_version,
            actions=[
                notify.action(
                    {"DE": "Jetzt aktualisieren", "EN": "Update now"},
                    f"set {io_name} update",
                )
            ],
        )
    except Exception:
        logger.exception("Failed to hand the update to the notification center")


async def update_installed():
    """the update notification is done, don't wait for the next look for a
    release (it comes back if there is a newer version than the new one)"""
    if not io_name:
        return
    from .core import notify

    try:
        await notify.withdraw({"NAME": io_name}, "update")
        # another process has the notification center: before the restart
        await asyncio.wait_for(notify.drained(), 5)
    except Exception:
        logger.exception("Failed to remove the update notification")


async def send_latest_release():
    while True:
        try:
            await check_update()
        except Exception:
            logger.exception("Failed to update latest release infos")
        await asyncio.sleep(updates.CHECK_INTERVAL)


async def send_version():
    msg = {
        "version": __version__,
        "update_version_supported": 1,
        "install_peer_supported": 1,
        "python": platform.python_version(),
        "os": os.name,
        "system": platform.system(),
        "release": platform.release(),
        "hostname": socket.gethostname(),
    }
    await _send_version_message(**msg)


async def send_stopping():
    """Tell FHEM that fhempy restarts or shuts down: BindingsIo doesn't send
    functions anymore (they would only time out) until fhempy is back."""
    if wsconnection is None:
        return
    try:
        await asyncio.wait_for(
            wsconnection.send(json_dumps({"msgtype": "stopping"})), 5
        )
    except Exception:
        # connection lost already, FHEM notices that on its own
        logger.debug("Couldn't announce the restart to FHEM", exc_info=True)


async def send_default_response(hash, set_default_response):
    msg = {
        "msgtype": "set_update",
        "NAME": hash["NAME"],
        "set_default_response": set_default_response,
    }
    msg = json_dumps(msg)
    logger.debug("<<< WS: " + msg)
    global wsconnection
    await wsconnection.send(msg)


async def send_get_default_response(hash, get_default_response):
    """answer of "get <dev> ?": FHEM uses it for getAllGets (FHEMWEB,
    catalogs) instead of asking fhempy for every device"""
    msg = {
        "msgtype": "get_update",
        "NAME": hash["NAME"],
        "get_default_response": get_default_response,
    }
    msg = json_dumps(msg)
    logger.debug("<<< WS: " + msg)
    if wsconnection is None:
        # not connected: FHEM asks fhempy after connecting
        return
    await wsconnection.send(msg)


# first words of Perl code which say nothing about what the code does
PERL_KEYWORDS = {
    "my",
    "our",
    "local",
    "defined",
    "if",
    "unless",
    "return",
    "foreach",
    "for",
    "while",
    "do",
    "eval",
    "not",
    "{",
    "(",
}


def describeCommand(cmd, fields=None, label=None):
    """Short command description for error logs, the full command can contain
    reading values like tokens and is only logged on debug level."""
    if label:
        return label
    if cmd is None:
        if fields and fields.get("op"):
            return str(fields["op"])
        return "readings update"
    first = cmd.strip().split("(", 1)[0].split(" ", 1)[0].split(";", 1)[0][:50]
    if not first or first in PERL_KEYWORDS or first[0] in "$@%({":
        return "Perl code"
    return first


def _slow_fhem_log(sent_time):
    """Logger function for a slow FHEM reply: warning for commands sent in
    the startup phase after connecting (FHEM is still busy then), error
    otherwise"""
    if sent_time - connected_at < STARTUP_PHASE:
        return logger.warning
    return logger.error


async def send_and_wait(name, cmd, fields=None):
    """cmd: Perl code, None if fields contains a structured command"""
    fut = asyncio.get_running_loop().create_future()
    msg = {
        "awaitId": next(await_ids),
        "NAME": name,
        "msgtype": "command",
    }
    if cmd is not None:
        msg["command"] = cmd
    if fields:
        msg.update(fields)
    sent_time = time.time()

    def listener(rmsg):
        if rmsg is None:
            if not fut.done():
                fut.set_exception(ConnectionError("FHEM connection closed"))
            return
        try:
            recv_time = time.time()
            fhem_time = (recv_time - sent_time) * 1000
            if fhem_time > 5000:
                # log error message if fhem took too long to handle cmd
                _slow_fhem_log(sent_time)(
                    f"FHEM took {fhem_time:.0f}ms for {describeCommand(cmd, fields)} "
                    + f"of {name}"
                )
                logger.debug(f"Slow command: {cmd}")
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f">>> {rmsg['awaitId']:08d} {fhem_time:.2f}ms: {rmsg}")
            fut.set_result(rmsg)
        except Exception:
            logger.error(f"Failed to set result, received: {rmsg}")

    if pending_readings or (_flush_lock is not None and _flush_lock.locked()):
        # readings updated before this command have to arrive first
        await flush_readings()
    connection = wsconnection
    if connection.is_closed():
        raise ConnectionError("FHEM connection closed")
    connection.register_msg_listener(listener, msg["awaitId"])
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(f"<<< {msg['awaitId']:08d}: {msg}")
    try:
        try:
            await connection.send(json_dumps(msg))
        except websockets.exceptions.ConnectionClosed:
            fut.set_exception(ConnectionError("FHEM connection closed"))
        except Exception as e:
            logger.exception(f"Failed to send message via websocket: {e}")
            fut.set_exception(Exception("Failed to send message via websocket"))

        return await fut
    finally:
        # also cleans up when the reply didn't arrive in time
        connection.unregister_msg_listener(msg["awaitId"])


CONNECTION_CLOSED = "connection to FHEM closed"


class NoAnswer(str):
    """Result of a command FHEM didn't answer (timeout, connection closed).

    It is the empty string like before, so code which reads values gets its
    default. Code which runs a command (set, attr, delete...) has to tell it
    apart from a successful empty answer: use command_error() or
    run_command()."""

    def __new__(cls, reason):
        obj = super().__new__(cls, "")
        obj.reason = reason
        return obj


def no_answer(result):
    """True if FHEM didn't answer the command (result of sendCommand*)."""
    return isinstance(result, NoAnswer)


def command_error(result):
    """Error text of a command result, empty if it worked. A command FHEM
    didn't answer is an error, it might not have been executed."""
    if isinstance(result, NoAnswer):
        return f"FHEM didn't answer ({result.reason})"
    if result is None:
        return ""
    return result


async def run_command(hash, cmd):
    """Run Perl code of a command like CommandSet(...): returns the error text,
    empty if it worked, also an error if FHEM didn't answer."""
    return command_error(await sendCommandHash(hash, cmd))


async def sendCommandName(name, cmd, hash=None, fields=None, label=None):
    """label: what the command does, for logs (default: its first word)"""
    ret = ""
    timeout = 180
    start = time.time()
    try:
        await waitForFunction(name)
        end = time.time()
        duration = end - start
        if duration > 5:
            _slow_fhem_log(start)(
                f"{name}: waited {duration:.0f}s for FHEM before sending "
                + describeCommand(cmd, fields, label)
            )
        # wait max 180s for reply from FHEM
        if fields is None:
            jsonmsg = await asyncio.wait_for(send_and_wait(name, cmd), timeout)
        else:
            jsonmsg = await asyncio.wait_for(send_and_wait(name, cmd, fields), timeout)
        ret = jsonmsg["result"]
    except asyncio.TimeoutError:
        _slow_fhem_log(start)(
            f"{name}: no response from FHEM since {timeout}s for "
            + describeCommand(cmd, fields, label)
        )
        logger.debug(f"Command without response: {cmd}")
        ret = NoAnswer(f"no answer within {timeout}s")
    except ConnectionError:
        # the closed connection itself is logged by the binding
        logger.debug("FHEM connection closed, command not sent")
        ret = NoAnswer(CONNECTION_CLOSED)
    except Exception as e:
        logger.exception(f"Exception while waiting for reply: {e}")
        ret = str(e)

    return ret


async def sendCommandHash(hash, cmd, fields=None):
    return await sendCommandName(hash["NAME"], cmd, hash, fields=fields)
