"""Small interface for modules which hand a notification to the
notification center (fhempy module notifications).

    from ..core import notify

    await notify.publish(
        self.hash,
        "update",
        {"DE": "Zigbee2MQTT 2.7.0 verfügbar", "EN": "Zigbee2MQTT 2.7.0 available"},
        message={"DE": "Installiert ist 2.6.0.", "EN": "Installed: 2.6.0."},
        details=release_notes,
        url=release_url,
        revision="2.7.0",
        actions=[notify.action({"DE": "Jetzt aktualisieren", "EN": "Update now"},
                               f"set {name} update")],
    )
    await notify.withdraw(self.hash, "update")

Texts are plain strings or dicts by language (DE, EN). The key is unique per
device (the device name is put in front). Publishing the same key again
updates the notification. A notification the user dismissed comes back only
with another revision (e.g. the next version). Without notification device
nothing happens, the last state of each key is kept in this process and
handed over when the notification device starts.
"""

import asyncio
import base64
import json
import time

from .. import fhem

LEVELS = ("info", "warning", "error")
# kept for a notification device which is defined later
_pending = {}
_listeners = []
# notification devices of this process whose Define is running: they take
# _pending over when they are ready, a set through FHEM would only block FHEM
# and fail with "Command not available" while the device starts
_expected = set()
# commands for a notification device in another process (through FHEM)
_queue = []
_drain_task = None
# FHEM sends the Defines right after fhempy connected: commands of the first
# seconds wait until a notification device of this process had the chance to
# start (the set through FHEM waited for the busy fhempy and blocked FHEM)
STARTUP_WAIT = 20
_first_send = None


def action(label, command):
    """button of a notification: label (str or dict by language) runs the
    FHEM command"""
    return {"label": label, "cmd": str(command)}


def link(label, url):
    """button of a notification which opens a page: url like
    ?detail=<device> (FHEMWEB) or https://..."""
    return {"label": label, "url": str(url)}


def full_key(hash, key):
    return f"{hash['NAME']}:{key}"


def encode(data):
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def build(hash, key, title, message="", **fields):
    level = fields.get("level") or "info"
    if level not in LEVELS:
        raise ValueError(f"level must be one of {', '.join(LEVELS)}")
    item = {
        "key": full_key(hash, key),
        "source": hash["NAME"],
        "title": title,
        "message": message or "",
        "level": level,
        "details": fields.get("details") or "",
        "url": fields.get("url") or "",
        "revision": str(fields.get("revision") or ""),
        "actions": list(fields.get("actions") or []),
    }
    if fields.get("progress"):
        item["progress"] = True
    return item


async def publish(hash, key, title, message="", **fields):
    """creates or updates a notification; fields: level (info, warning,
    error), details (longer text, e.g. release notes), url, revision,
    actions (list of action()), progress (True: something is running)"""
    item = build(hash, key, title, message, **fields)
    _pending[item["key"]] = item
    return await _send(hash, "publish " + encode(item))


async def withdraw(hash, key):
    """removes the notification, e.g. the update was installed"""
    name = full_key(hash, key)
    _pending[name] = None
    return await _send(hash, "withdraw " + encode({"key": name}))


async def withdraw_all(hash):
    """removes all notifications of the device, e.g. it was deleted"""
    prefix = hash["NAME"] + ":"
    for key in _pending:
        if key.startswith(prefix):
            _pending[key] = None
    return await _send(hash, "withdraw " + encode({"prefix": prefix}))


async def resolved(hash, key):
    """the problem doesn't exist (any more): like withdraw, but cheap enough
    for every poll. It sends something only after a notification and once
    after the start (a notification stored before a restart)"""
    name = full_key(hash, key)
    if name in _pending and _pending[name] is None:
        return ""
    return await withdraw(hash, key)


async def withdraw_others(hash, prefix, keep):
    """removes the notifications whose key starts with prefix except keep:
    for keys which aren't known after a restart, e.g. warning ids"""
    prefix = full_key(hash, prefix)
    names = [full_key(hash, key) for key in keep]
    for key in _pending:
        if key.startswith(prefix) and key not in names:
            _pending[key] = None
    return await _send(hash, "withdraw " + encode({"prefix": prefix, "keep": names}))


def forget(name):
    """the device was deleted, renamed or disabled: a notification device
    which starts later doesn't get its notifications any more"""
    for key in _pending:
        if key.startswith(name + ":"):
            _pending[key] = None


async def login_failed(hash, service, relogin=None, message=None, _connection=True):
    """the cloud login of a device expired or was refused: warning with a
    button to log in again (FHEM command relogin, otherwise the detail page
    of the device, where the login is done). Sets the reading connection to
    auth_error too (core/connection.py)."""
    name = hash["NAME"]
    if _connection:
        from . import connection

        await connection.update(
            hash, connection.AUTH_ERROR, f"{service} login refused or expired"
        )
    button = {"DE": "Neu anmelden", "EN": "Log in again"}
    actions = [action(button, relogin) if relogin else link(button, f"?detail={name}")]
    return await publish(
        hash,
        "login",
        {
            "DE": f"Anmeldung bei {service} abgelaufen ({name})",
            "EN": f"{service} login expired ({name})",
        },
        message
        or {
            "DE": "Die Daten werden nicht mehr aktualisiert, bis du dich neu "
            "anmeldest.",
            "EN": "Data is not updated until you log in again.",
        },
        level="warning",
        actions=actions,
    )


async def login_ok(hash, _connection=True):
    """login works (again): removes the login warning, connection online"""
    if _connection:
        from . import connection

        if connection.status(hash) != connection.ONLINE:
            await connection.update(hash, connection.ONLINE)
    return await resolved(hash, "login")


def pending():
    """state of all keys published in this process (None: withdrawn)"""
    return dict(_pending)


async def _send(hash, command):
    # in this process: straight to the device, no round trip through FHEM
    if _listeners:
        await _listeners[0](command)
        return ""
    if _expected:
        return ""
    # notification device in another fhempy process (or none at all), in the
    # background: the caller never waits for FHEM
    global _drain_task, _first_send
    if _first_send is None:
        _first_send = time.monotonic()
    _queue.append((hash, command))
    if _drain_task is None or _drain_task.done():
        _drain_task = asyncio.create_task(_drain())
    return ""


async def _drain():
    wait = _first_send + STARTUP_WAIT - time.monotonic()
    if wait > 0:
        await asyncio.sleep(wait)
    while _queue:
        hash, command = _queue.pop(0)
        if _listeners or _expected:
            # a device of this process started meanwhile, it adopted pending()
            continue
        cmd = (
            "my ($d) = grep { ($defs{$_}{TYPE} // '') eq 'fhempy' && "
            "($defs{$_}{FHEMPYTYPE} // '') eq 'notifications' } sort keys %defs;"
            f" $d ? (CommandSet(undef, \"$d \" . {fhem.perlString(command)}) // '')"
            " : ''"
        )
        try:
            await fhem.sendCommandHash(hash, cmd)
        except Exception:  # noqa: BLE001 - a notification must never break the caller
            pass


async def drained():
    """waits until all commands for another process were sent (tests)"""
    while _drain_task is not None and not _drain_task.done():
        await asyncio.shield(_drain_task)


def expect(token):
    """a notification device of this process is being defined (token: the
    device), commands stay in pending() until it registers"""
    _expected.add(token)


def register(listener, token=None):
    """the notification device takes commands of this process directly"""
    if listener not in _listeners:
        _listeners.append(listener)
    _expected.discard(token)


def unregister(listener, token=None):
    if listener in _listeners:
        _listeners.remove(listener)
    _expected.discard(token)
