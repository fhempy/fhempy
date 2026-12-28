"""Logins of the Xiaomi accounts: .fhempy/xiaomi_camera/accounts.json

{user id: {"token": ..., "regions": [...], "created": [did, ...]}}
Only the pass token of Xiaomi is stored, never the password.
"""

import functools
import json
import os

from .. import utils
from ..core import live
from ..home_organizer.home_organizer import read_file

# next to the ones of core/live.py
API_PORT = 11986
WEBRTC_PORT = 18557

# user id -> Account of xiaomi_camera.py
running = {}
# None: not read yet
_accounts = None


def path():
    return os.path.join(os.getcwd(), ".fhempy", "xiaomi_camera", "accounts.json")


def _write(text):
    os.makedirs(os.path.dirname(path()), mode=0o700, exist_ok=True)
    tmp = path() + ".tmp"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(text)
    os.replace(tmp, path())


async def _save():
    text = json.dumps(_accounts, indent=1)
    await utils.run_blocking(functools.partial(_write, text))


async def load(logger):
    global _accounts
    if _accounts is None:
        data = await utils.run_blocking(functools.partial(read_file, path(), logger))
        if _accounts is None:
            _accounts = data


def get(user_id):
    return (_accounts or {}).get(user_id)


async def update(user_id, **values):
    """Stores changed values only"""
    account = _accounts.setdefault(user_id, {"regions": [], "created": []})
    if all(account.get(key) == value for key, value in values.items()):
        return
    new_token = values.get("token", account.get("token")) != account.get("token")
    account.update(values)
    await _save()
    if new_token:
        await server.stop()


async def remove(user_id):
    if (_accounts or {}).pop(user_id, None) is not None:
        await _save()
        await server.stop()


def secrets():
    """The part of the configuration of go2rtc"""
    lines = [
        f"  {json.dumps(user_id)}: {json.dumps(account['token'])}"
        for user_id, account in (_accounts or {}).items()
        if account.get("token")
    ]
    return "\n".join(["xiaomi:", *lines, ""]) if lines else ""


server = live.Live("xiaomi", API_PORT, WEBRTC_PORT, secrets)
