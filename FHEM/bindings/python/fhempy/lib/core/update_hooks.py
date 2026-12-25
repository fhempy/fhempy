"""Callbacks which run right before fhempy installs an update.

A module which wants to remember something before the update (e.g.
update_guard: which devices report values) registers a coroutine function:

    from ..core import update_hooks

    update_hooks.register(self.before_update)
    ...
    update_hooks.unregister(self.before_update)

before_update(target) gets the requirement which is installed, e.g. "fhempy"
or "fhempy==2.40.1". A callback which fails or takes longer than TIMEOUT
doesn't stop the update.
"""

import asyncio
import logging

logger = logging.getLogger(__name__)

# seconds all callbacks together may take, the update must not hang
TIMEOUT = 20

_callbacks = []


def register(callback):
    if callback not in _callbacks:
        _callbacks.append(callback)


def unregister(callback):
    if callback in _callbacks:
        _callbacks.remove(callback)


async def _call(callback, target):
    try:
        await callback(target)
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("Callback before the update failed")


async def before_update(target):
    if not _callbacks:
        return
    tasks = [asyncio.ensure_future(_call(cb, target)) for cb in list(_callbacks)]
    _, pending = await asyncio.wait(tasks, timeout=TIMEOUT)
    for task in pending:
        logger.warning("Callback before the update took too long, update goes on")
        task.cancel()
