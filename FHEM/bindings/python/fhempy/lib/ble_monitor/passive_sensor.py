"""Base class for Bluetooth sensors read from fhempy's shared scan.

mitemp and miflora used to poll their sensor via GATT (bluepy/btlewrap) on
an adapter of their own. The sensors send their values in advertisements
anyway (Xiaomi MiBeacon), so they now get them through BLEmonitor, which is
fed by the shared scan of core/ble_scanner and by ESPHome Bluetooth proxies.
No second scan, no connection for the values.

A subclass sets READINGS ({bleparser key: reading name}) and the usage text.
Readings are written at most every update_interval seconds (like the old
poll interval), presence/state turn offline when nothing was received for
a while.
"""

import asyncio
import re
import time

from .. import fhem, generic
from .blemonitor import SCAN_SHARED, BLEmonitor

MAC_PATTERN = re.compile(r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")
DEFAULT_UPDATE_INTERVAL = 1200
# offline after this many update intervals without any advertisement
OFFLINE_INTERVALS = 3
OFFLINE_MIN = 900


def hci_number(value):
    """0 for "hci0", "0", "" or anything unknown, 1 for "hci1"..."""
    text = str(value or "")
    digits = text[len(text.rstrip("0123456789")) :]
    return int(digits) if digits else 0


class PassiveSensor(generic.FhemModule):
    # bleparser key -> reading name
    READINGS = {}
    USAGE = ""

    def __init__(self, logger):
        super().__init__(logger)
        self.blemonitor = None
        self._address = None
        self._registered_hci = None
        # values received since the readings were written
        self._pending = {}
        # None: nothing written yet, the first values are written right away
        self._last_flush = None
        self._offline_handle = None
        self._attr_update_interval = DEFAULT_UPDATE_INTERVAL
        self._attr_hci_device = "hci0"

    def attr_config(self):
        return {
            "update_interval": {
                "default": DEFAULT_UPDATE_INTERVAL,
                "format": "int",
                "help": "Write the readings at most every this many seconds, "
                "the sensor sends its values every few seconds.",
            },
            "hci_device": {
                "default": "hci0",
                "help": "Bluetooth adapter (hci0, hci1...). ESPHome Bluetooth "
                "proxies are used as well.",
            },
        }

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        await self.set_attr_config(self.attr_config())
        if len(args) < 4 or not MAC_PATTERN.match(args[3]):
            return self.USAGE

        self._address = args[3].upper()
        hash["MAC"] = self._address
        self._pending = {}
        self._last_flush = None
        self.blemonitor = BLEmonitor.getInstance(self.logger)
        self._register()
        self._schedule_offline()

    async def Undefine(self, hash):
        self._unregister()
        if self._offline_handle is not None:
            self._offline_handle.cancel()
            self._offline_handle = None
        return await super().Undefine(hash)

    # --- BLEmonitor device interface ---

    def mac(self):
        return self._address

    def hci(self):
        return self._registered_hci

    def scan(self):
        return SCAN_SHARED

    def encryption_key(self):
        return None

    def _register(self):
        self._registered_hci = hci_number(self._attr_hci_device)
        self.blemonitor.register_device(self)

    def _unregister(self):
        if self.blemonitor is not None and self._registered_hci is not None:
            self.blemonitor.unregister_device(self)
            self._registered_hci = None

    async def received_data(self, data):
        try:
            for key, reading in self.READINGS.items():
                if key in data and data[key] is not None:
                    self._pending[reading] = data[key]
            if "rssi" in data:
                self._pending["rssi"] = data["rssi"]
            self._schedule_offline()
            await fhem.readingsSingleUpdateIfChanged(self.hash, "presence", "online", 1)
            await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "online", 1)
            if self.auto_update() and self._flush_due():
                await self.flush()
            self.advertisement_received()
        except Exception:
            self.logger.exception("Failed to update readings")

    def advertisement_received(self):
        """Hook for subclasses, called after every advertisement."""

    def auto_update(self):
        """False: readings are only written on request (set update)."""
        return True

    def _flush_due(self):
        if self._last_flush is None:
            return True
        return time.monotonic() - self._last_flush >= self._attr_update_interval

    async def flush(self):
        """Writes the values received since the last time."""
        if not self._pending:
            return
        values, self._pending = self._pending, {}
        self._last_flush = time.monotonic()
        await fhem.readingsBeginUpdate(self.hash)
        for reading, value in values.items():
            await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)
        await fhem.readingsEndUpdate(self.hash, 1)

    # --- presence ---

    def offline_after(self):
        return max(OFFLINE_INTERVALS * self._attr_update_interval, OFFLINE_MIN)

    def _schedule_offline(self):
        if self._offline_handle is not None:
            self._offline_handle.cancel()
        loop = asyncio.get_running_loop()
        self._offline_handle = loop.call_later(self.offline_after(), self._offline)

    def _offline(self):
        self._offline_handle = None
        self.create_async_task(self._set_offline())

    async def _set_offline(self):
        await fhem.readingsSingleUpdateIfChanged(self.hash, "presence", "offline", 1)
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "offline", 1)

    # --- attributes ---

    async def set_attr_update_interval(self, hash):
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "update_interval", str(self._attr_update_interval), 1
        )
        self._schedule_offline()

    def set_attr_hci_device(self, hash):
        if self.blemonitor is None:
            return
        self._unregister()
        self._register()
