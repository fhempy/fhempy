"""One connection status for all fhempy modules.

Every module used to say in its own words whether its device or cloud is
reachable (state "disconnected", "offline", "Login expired, please set
password", reading online 0/1, ...). The reading connection has the same
values for all of them, doctor, dashboard and notifications read it:

    online      the device/cloud answers
    connecting  connecting or logging in
    offline     not reachable, fhempy retries by itself
    auth_error  the login was refused or expired, the user has to log in
                again (notification with a button, see notify.login_failed)

connection_error keeps the text of the last problem (its timestamp tells
when it happened).

    from ..core import connection

    await connection.online(self.hash)
    await connection.offline(self.hash, "Timeout")
    await connection.auth_error(self.hash, "Ring")

utils.ErrorLogger(..., connection=True) or ErrorLogger.track_connection(hash)
sets online/offline from its failed()/success() calls.
"""

from .. import fhem

ONLINE = "online"
CONNECTING = "connecting"
OFFLINE = "offline"
AUTH_ERROR = "auth_error"
STATES = (ONLINE, CONNECTING, OFFLINE, AUTH_ERROR)
READING = "connection"
ERROR_READING = "connection_error"
# device name -> last status written by this process
_status = {}


def status(hash):
    """last status written in this process, None if none yet"""
    return _status.get(hash.get("NAME"))


async def update(hash, state, error=None):
    """write the readings (only changes); error: text of the problem"""
    if state not in STATES:
        raise ValueError(f"connection must be one of {', '.join(STATES)}")
    name = hash.get("NAME")
    if name is None:
        return
    _status[name] = state
    await fhem.readingsBeginUpdate(hash)
    try:
        await fhem.readingsBulkUpdateIfChanged(hash, READING, state)
        if error:
            await fhem.readingsBulkUpdateIfChanged(
                hash, ERROR_READING, str(error)[:300]
            )
    finally:
        await fhem.readingsEndUpdate(hash, 1)


async def online(hash):
    """works (again); removes a login warning of the notification center"""
    was = status(hash)
    await update(hash, ONLINE)
    if was == AUTH_ERROR or was is None:
        from . import notify

        await notify.login_ok(hash, _connection=False)


async def connecting(hash):
    await update(hash, CONNECTING)


async def offline(hash, error=None):
    # a refused login stays a login problem until it works again
    if status(hash) == AUTH_ERROR:
        if error:
            await update(hash, AUTH_ERROR, error)
        return
    await update(hash, OFFLINE, error)


async def auth_error(hash, service, error=None, relogin=None, message=None):
    """login refused or expired: reading and notification with a button to
    log in again (FHEM command relogin, otherwise the device page)"""
    await update(hash, AUTH_ERROR, error or f"{service} login refused or expired")
    from . import notify

    await notify.login_failed(
        hash, service, relogin=relogin, message=message, _connection=False
    )


def forget(hash):
    _status.pop(hash.get("NAME"), None)
