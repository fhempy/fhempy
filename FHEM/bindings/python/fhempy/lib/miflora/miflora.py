import asyncio
import time

from .. import fhem
from ..ble_monitor.passive_sensor import PassiveSensor
from ..core import bluetoothle

# battery level (byte 0) and firmware version (from byte 2) of the Mi Flora,
# the sensor doesn't send the battery in its advertisements
BATTERY_FIRMWARE_UUID = "00001a02-0000-1000-8000-00805f9b34fb"
CONNECT_TIMEOUT = 30
# after a failed read try again in an hour
BATTERY_RETRY = 3600


def parse_battery_firmware(data):
    """(battery %, firmware) from the battery/firmware characteristic."""
    data = bytes(data)
    battery = data[0]
    firmware = data[2:].split(b"\x00")[0].decode("ascii", "ignore").strip()
    return battery, firmware


class miflora(PassiveSensor):
    """Xiaomi Mi Flora plant sensor (Flower care, HHCCJCY01).

    Temperature, light, moisture and fertility come from the advertisements
    of the sensor (shared Bluetooth scan of fhempy and ESPHome Bluetooth
    proxies). Only battery and firmware need a short connection, once a day
    (attr battery_interval)."""

    READINGS = {
        "temperature": "temperature",
        "illuminance": "light",
        "moisture": "moisture",
        "conductivity": "fertility",
    }
    USAGE = "Usage: define mi_plant fhempy miflora <MAC>"

    def __init__(self, logger):
        super().__init__(logger)
        self._conn = None
        self._battery_task = None
        self._battery_due_at = 0
        self._attr_poll_type = "interval"
        self._attr_battery_interval = 24

    def attr_config(self):
        config = super().attr_config()
        config["poll_type"] = {
            "default": "interval",
            "options": "interval,manual",
            "help": "manual: readings are only written with set update.",
        }
        config["battery_interval"] = {
            "default": 24,
            "format": "int",
            "help": "Connect every this many hours to read battery and "
            "firmware, 0 = never.",
        }
        return config

    async def Define(self, hash, args, argsh):
        self._battery_due_at = 0
        ret = await super().Define(hash, args, argsh)
        if ret:
            return ret
        await self.set_set_config({"update": {}})

    async def Undefine(self, hash):
        ret = await super().Undefine(hash)
        if self._conn is not None:
            try:
                await self._conn.disconnect()
            except Exception:
                self.logger.debug("Failed to disconnect", exc_info=True)
        return ret

    def auto_update(self):
        return self._attr_poll_type != "manual"

    async def set_update(self, hash, params):
        await self.flush()
        self._battery_due_at = 0
        self._read_battery_if_due()

    async def advertisement_received(self):
        self._read_battery_if_due()

    def _read_battery_if_due(self):
        if self._attr_battery_interval <= 0:
            return
        if time.monotonic() < self._battery_due_at:
            return
        if self._battery_task is not None and not self._battery_task.done():
            return
        self._battery_task = self.create_async_task(self._read_battery())

    def _adapter(self):
        """None (best signal, also proxies) unless another adapter is set."""
        if self._attr_hci_device in ("", "hci0", "0"):
            return None
        return self._attr_hci_device

    async def _read_battery(self):
        self._battery_due_at = time.monotonic() + BATTERY_RETRY
        self._conn = bluetoothle.BluetoothLE(
            self.logger,
            self.hash,
            self._address,
            reconnect=False,
            adapter=self._adapter(),
        )
        try:
            await self._conn.connect_once(CONNECT_TIMEOUT, max_retries=1)
            if not self._conn.is_connected:
                self.logger.debug("Battery not read, sensor not reachable")
                return
            data = await self._conn.client.read_gatt_char(BATTERY_FIRMWARE_UUID)
            battery, firmware = parse_battery_firmware(data)
            await fhem.readingsBeginUpdate(self.hash)
            await fhem.readingsBulkUpdateIfChanged(self.hash, "battery", battery)
            if firmware:
                await fhem.readingsBulkUpdateIfChanged(self.hash, "firmware", firmware)
            await fhem.readingsEndUpdate(self.hash, 1)
            self._battery_due_at = time.monotonic() + self._attr_battery_interval * 3600
        except asyncio.CancelledError:
            raise
        except Exception:
            self.logger.debug("Failed to read the battery", exc_info=True)
        finally:
            try:
                await self._conn.disconnect()
            except Exception:
                self.logger.debug("Failed to disconnect", exc_info=True)

    async def set_attr_poll_type(self, hash):
        if self.auto_update():
            await self.flush()

    async def set_attr_battery_interval(self, hash):
        self._battery_due_at = 0
