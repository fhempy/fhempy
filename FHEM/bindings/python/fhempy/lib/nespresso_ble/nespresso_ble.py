import asyncio
import functools
import logging
import time

from .. import fhem, generic
from .. import utils as fpyutils
from .nespresso import BLE_ERRORS, NespressoDetect

# status update while the machine is reachable
UPDATE_INTERVAL = 300
# while it isn't reachable: retried as soon as the shared Bluetooth scan
# receives an advertisement of it, otherwise backoff up to 30 minutes (every
# connect attempt blocks the adapter for 20s)
RETRY_MAX = 1800
# an advertisement after this many seconds without one: the machine is back
ADVERT_SILENCE = 120


class nespresso_ble(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.nespressodetect = None
        self.task = None
        self.auth = None
        self.device_info = None
        self.sensors_data = None
        self._error = None
        self._errors = fpyutils.ErrorLogger(logger)
        self._scanner = None
        self._last_advert = None
        # pygatt logs every failed connect as error before raising it, the
        # module reports it once as warning and retries in the background
        logging.getLogger("pygatt.backends.gatttool.gatttool").setLevel(
            logging.CRITICAL
        )
        # logging.getLogger("nespresso_ble").setLevel(logging.DEBUG)

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)

        self.set_conf_list = {
            "authkey": {"args": ["authkey"]},
            "brew": {
                "args": ["coffee_type", "temperature"],
                "params": {
                    "temperature": {"default": "high", "optional": True},
                    "coffee_type": {"default": "lungo", "optional": True},
                },
                "help": "1. parameter: ristretto, espresso, lungo, hotwater, americano<br>2. parameter: Temperature with values low, mid, high",
            },
            "easybrew": {
                "args": ["coffee_type"],
                "options": "ristretto,espresso,lungo,hotwater,americano",
            },
            "recipe": {"help": "Not yet supported"},
            "updateStatus": {},
        }
        await self.set_set_config(self.set_conf_list)
        if len(args) < 4:
            return "Usage: define devicename fhempy nespresso_ble <MAC> [<AUTHKEY>]"
        await fhem.readingsBeginUpdate(hash)
        await fhem.readingsBulkUpdateIfChanged(hash, "state", "offline")
        await fhem.readingsEndUpdate(hash, 1)
        self.mac = args[3]
        hash["MAC"] = args[3]
        self._errors.track_connection(hash)

        # check if there is already an authkey
        if len(args) > 4:
            self.auth = args[4]
        else:
            self.auth = await fhem.ReadingsVal(self.hash["NAME"], "authkey", "")

        if self.auth != "":
            self.nespressodetect = NespressoDetect(self.auth, self.mac)
            self.nespressodetect.set_keep_connected(True)
            self.task = self.create_async_task(self.update_status_task())
        return ""

    async def update_status_task(self):
        try:
            while True:
                if self.nespressodetect:
                    await self.update_status()
                if self._errors.is_failing():
                    self._watch_advertisements()
                else:
                    self._stop_watching()
                await self._errors.wait(UPDATE_INTERVAL, maximum=RETRY_MAX)
        finally:
            self._stop_watching()

    def _watch_advertisements(self):
        """Event-based reconnect: the machine is only connectable while it
        advertises, the shared Bluetooth scan tells when it is back."""
        if self._scanner is not None:
            return
        from ..core import ble_scanner

        self._last_advert = None
        self._scanner = ble_scanner.BleScanner.get_instance(self.logger)
        self._scanner.add_callback(self._advertisement, proxies=False)

    def _stop_watching(self):
        if self._scanner is None:
            return
        self._scanner.remove_callback(self._advertisement)
        self._scanner = None

    def _advertisement(self, device, advertisement):
        if device.address.upper() != self.mac.upper():
            return
        now = time.monotonic()
        last, self._last_advert = self._last_advert, now
        # only when it shows up again: a machine which advertises but
        # refuses the connection must not be retried with every
        # advertisement, the backoff handles that
        if last is not None and now - last < ADVERT_SILENCE:
            return
        if self._errors.is_failing():
            self.logger.debug("Coffee machine advertises, connecting")
            self._errors.retry_now()

    # FHEM FUNCTION
    async def Set(self, hash, args, argsh):
        if self.auth and "authkey" in self.set_conf_list:
            del self.set_conf_list["authkey"]
            await self.set_set_config(self.set_conf_list)
        return await super().Set(hash, args, argsh)

    async def set_authkey(self, hash, params):
        self.auth = params["authkey"]
        await self.set_set_config(self.set_conf_list)
        await fhem.readingsSingleUpdateIfChanged(self.hash, "authkey", self.auth, 1)
        if self.task:
            self.cancel_async_task(self.task)
        await self.stop_nespressodetect()
        self.nespressodetect = NespressoDetect(self.auth, self.mac)
        self.nespressodetect.set_keep_connected(True)
        self.task = self.create_async_task(self.update_status_task())

    async def stop_nespressodetect(self):
        if self.nespressodetect is None:
            return
        nespressodetect = self.nespressodetect
        self.nespressodetect = None
        try:
            await fpyutils.run_blocking(functools.partial(nespressodetect.stop))
        except Exception:
            self.logger.exception("Failed to stop BLE connection")

    async def Undefine(self, hash):
        await super().Undefine(hash)
        self._stop_watching()
        await self.stop_nespressodetect()

    async def set_easybrew(self, hash, params):
        params["temperature"] = "medium"
        await self.set_brew(hash, params)

    async def set_brew(self, hash, params):
        try:
            coffee_type = params["coffee_type"]
            temp = params["temperature"]
            fpyutils.run_blocking_task(
                functools.partial(
                    self.nespressodetect.make_coffee, self.mac, temp, coffee_type
                )
            )
        except Exception:
            await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "offline", 1)

    async def set_updateStatus(self, hash, params):
        if self.task is not None and not self.task.done():
            # the update loop tries now, also while it backs off
            self._errors.retry_now()
        else:
            self.create_async_task(self.update_status())

    async def update_status(self):
        from ..core import ble_scanner

        # gatttool connects on the same adapter, the shared scan pauses
        async with ble_scanner.paused():
            await fpyutils.run_blocking(
                functools.partial(self.blocking_update_status)
            )
        if self._error is None:
            self._errors.success()
        else:
            self._errors.failed(
                "Coffee machine not reachable, retrying in the background",
                exc=self._error,
                expected=isinstance(self._error, BLE_ERRORS),
            )

        if self.device_info:
            for mac, dev in self.device_info.items():
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "manufacturer", dev.manufacturer, 1
                )
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "serial_nr", dev.serial_nr, 1
                )
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "model_nr", dev.model_nr, 1
                )
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "device_name", dev.device_name, 1
                )
                if dev.device_name:
                    await fhem.readingsSingleUpdateIfChanged(
                        self.hash, "state", "online", 1
                    )
                else:
                    await fhem.readingsSingleUpdateIfChanged(
                        self.hash, "state", "offline", 1
                    )
        else:
            await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "offline", 1)

        if self.sensors_data:
            for mac, data in self.sensors_data.items():
                for name, val in data.items():
                    await fhem.readingsSingleUpdateIfChanged(self.hash, name, val, 1)

    def blocking_update_status(self):
        # logged in update_status (ErrorLogger needs the event loop)
        self._error = None
        detect = self.nespressodetect
        if detect is None:
            return
        try:
            self.device_info = detect.get_info()
            detect.get_sensors()
            self.sensors_data = detect.get_sensor_data()
        except Exception as exc:
            self._error = exc
            self.sensors_data = None
            self.device_info = None
