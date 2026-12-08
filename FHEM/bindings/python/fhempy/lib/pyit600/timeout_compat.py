"""pyit600 0.5.1 uses ``with async_timeout.timeout(...)`` (without async).
async-timeout 5 removed the plain ``with``: every request of the gateway
failed with "'Timeout' object does not support the context manager protocol".
This timeout works with ``with`` and ``async with``, like async-timeout 4 did.
"""

import asyncio


class _Timeout:
    def __init__(self, delay):
        self._delay = delay
        self._handle = None
        self._task = None
        self._expired = False

    def __enter__(self):
        self._task = asyncio.current_task()
        if self._delay is not None and self._task is not None:
            self._handle = asyncio.get_running_loop().call_later(
                self._delay, self._expire
            )
        return self

    def _expire(self):
        self._expired = True
        self._task.cancel()

    def __exit__(self, exc_type, exc, tb):
        if self._handle is not None:
            self._handle.cancel()
            self._handle = None
        if exc_type is asyncio.CancelledError and self._expired:
            self._task.uncancel()
            raise asyncio.TimeoutError from exc
        return False

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc, tb):
        return self.__exit__(exc_type, exc, tb)


def timeout(delay):
    return _Timeout(delay)


def install():
    """pyit600's gateway uses this module instead of async_timeout"""
    import types

    from pyit600 import gateway

    if getattr(gateway.async_timeout, "_fhempy_compat", False):
        return
    compat = types.ModuleType("async_timeout_compat")
    compat.timeout = timeout
    compat._fhempy_compat = True
    gateway.async_timeout = compat
