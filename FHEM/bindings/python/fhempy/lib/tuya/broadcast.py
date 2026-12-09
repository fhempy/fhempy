"""Event-based reconnect for local Tuya devices.

Tuya WiFi devices broadcast their id and IP every few seconds on UDP 6666 and
6667 (see discovery.py). While a device can't be reached, the module listens
for these broadcasts: when the device shows up again (first broadcast after a
silence, or with a new IP) it reconnects right away instead of waiting for
the next retry. One listener per process serves all devices and only runs
while at least one device waits for its broadcast.
"""

import asyncio
import logging
import socket
import time

from . import discovery

logger = logging.getLogger(__name__)

# a broadcast after this many seconds without one: the device is back
SILENCE = 60


def _now():
    return time.monotonic()


class _Protocol(asyncio.DatagramProtocol):
    def __init__(self, listener):
        self.listener = listener

    def datagram_received(self, data, addr):
        info = discovery.parse(data)
        if info is not None:
            self.listener.received(info, addr[0])

    def error_received(self, exc):
        # ICMP errors of a listening socket don't matter, keep listening
        return


def _socket(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        # autodiscovery listens on the same ports
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    sock.setblocking(False)
    sock.bind(("", port))
    return sock


class BroadcastListener:
    def __init__(self):
        # device id -> callbacks(ip)
        self._callbacks = {}
        # device id -> (last broadcast monotonic, ip)
        self._seen = {}
        self._transports = []
        self._failed = False

    async def watch(self, device_id, callback):
        """callback(ip) when the device shows up again."""
        self._callbacks.setdefault(device_id, []).append(callback)
        # what was heard before doesn't count, only new broadcasts
        self._seen.pop(device_id, None)
        if not self._transports and not self._failed:
            await self._start()

    def unwatch(self, device_id, callback):
        callbacks = self._callbacks.get(device_id, [])
        if callback in callbacks:
            callbacks.remove(callback)
        if not callbacks:
            self._callbacks.pop(device_id, None)
            self._seen.pop(device_id, None)
        if not self._callbacks:
            self._stop()
            self._failed = False

    def received(self, info, sender):
        device_id = info.get("gwId")
        callbacks = self._callbacks.get(device_id)
        if not callbacks:
            return
        ip = info.get("ip") or sender
        now = _now()
        last = self._seen.get(device_id)
        self._seen[device_id] = (now, ip)
        if last is not None and now - last[0] < SILENCE and last[1] == ip:
            return
        for callback in list(callbacks):
            try:
                callback(ip)
            except Exception:
                logger.exception("Failed to handle Tuya broadcast")

    async def _start(self):
        loop = asyncio.get_running_loop()
        try:
            for port in discovery.PORTS:
                transport, _ = await loop.create_datagram_endpoint(
                    lambda: _Protocol(self), sock=_socket(port)
                )
                self._transports.append(transport)
        except OSError as exc:
            # without the broadcasts the devices are retried by time only
            logger.debug(f"Can't listen for Tuya broadcasts: {exc}")
            self._failed = True
            self._stop()

    def _stop(self):
        for transport in self._transports:
            transport.close()
        self._transports = []


_listeners = []


def listener():
    """The listener of this process."""
    if not _listeners:
        _listeners.append(BroadcastListener())
    return _listeners[0]
