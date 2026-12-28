"""Bluetooth for the integrations: passes on the advertisements of fhempy's
shared scan (core/ble_scanner), also the ones of ESPHome Bluetooth proxies. The
process of the integrations never uses the adapter itself."""

import asyncio
import contextlib
import logging
import time

# a button should react at once
COLLECT_TIME = 0.1
# Devices repeat the same advertisement all the time. Once in a while (s) is
# enough to know that they are still there.
REPEAT_TIME = 5
MAX_WAITING = 1000
FORGET_TIME = 600


def packed(device, advertisement):
    """for JSON, without the signal strength which always changes"""
    return {
        "address": device.address.upper(),
        "name": advertisement.local_name,
        "uuids": list(advertisement.service_uuids),
        "services": {k: v.hex() for k, v in advertisement.service_data.items()},
        "manufacturer": {
            str(k): v.hex() for k, v in advertisement.manufacturer_data.items()
        },
        "tx_power": advertisement.tx_power,
    }


class Feed:
    """send: async function, gets a list of advertisements"""

    def __init__(self, send):
        self.logger = logging.getLogger(__name__)
        self._send = send
        self._scanner = None
        self._task = None
        # address -> (last advertisement, when it was sent)
        self._last = {}
        self._waiting = []
        self._wake = asyncio.Event()

    def start(self):
        if self._task is not None:
            return
        # bleak is only loaded if somebody needs it
        from ..core import ble_scanner

        self._last.clear()
        self._waiting.clear()
        self._scanner = ble_scanner.BleScanner.get_instance(self.logger)
        self._scanner.add_callback(self._received)
        self._task = asyncio.create_task(self._run())

    async def stop(self):
        task, self._task = self._task, None
        if task is None:
            return
        self._scanner.remove_callback(self._received)
        self._scanner = None
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

    def refresh_names(self):
        """The user looks for a device"""
        if self._scanner is not None:
            self._scanner.refresh_names()

    @property
    def problem(self):
        """Why nothing can be received: "no adapter", "busy", "failed" or None"""
        state = self._scanner.scanning if self._scanner is not None else ""
        return state if state in ("no adapter", "busy", "failed") else None

    def _received(self, device, advertisement):
        data = packed(device, advertisement)
        now = time.monotonic()
        last, sent = self._last.get(data["address"], (None, 0))
        if last == data and now - sent < REPEAT_TIME:
            return
        self._last[data["address"]] = (data, now)
        if len(self._waiting) < MAX_WAITING:
            self._waiting.append({**data, "rssi": advertisement.rssi})
            self._wake.set()

    async def _run(self):
        cleaned = time.monotonic()
        while True:
            await self._wake.wait()
            await asyncio.sleep(COLLECT_TIME)
            self._wake.clear()
            waiting, self._waiting = self._waiting, []
            # the next ones wait until the process got these
            await self._send(waiting)
            now = time.monotonic()
            if now - cleaned > FORGET_TIME:
                # phones change their address all the time
                cleaned = now
                self._last = {
                    k: v for k, v in self._last.items() if now - v[1] < FORGET_TIME
                }
