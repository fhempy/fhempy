import asyncio
import logging
import re

from pyit600.exceptions import IT600AuthenticationError, IT600ConnectionError
from pyit600 import IT600Gateway

from .. import fhem, generic, utils
from . import timeout_compat

timeout_compat.install()

_LOGGER = logging.getLogger(__name__)

# (field of the climate device, suffix of the reading)
DEVICE_READINGS = (
    ("available", "available"),
    ("current_temperature", "curtemp"),
    ("target_temperature", "targtemp"),
    ("hvac_action", "hvac_action"),
    ("current_humidity", "humidity"),
)


class pyit600(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)

        self.attr_config = {
            "update_interval": {
                "default": 60,
                "format": "int",
                "help": "Readings update intervall in seconds (default 60s).",
            },
            "update_readings": {
                "default": "always",
                "options": "always,onchange",
                "help": "Update readings only on value change or always (default always).",
            },
            "update_min_interval": {
                "default": 0,
                "format": "int",
                "help": "Update by interval in combination with onchange. Add multiplier (default 0 -> off, e.g. 5 -> 5x update_interval).",
            },
            "readings_device_id": {
                "default": "off",
                "options": "off,on",
                "help": "Create readings with device ID, also if device name is available (default off).",
            },
            "readings_cmpl_dev_str": {
                "default": "on",
                "options": "on,off",
                "help": "Create readings with all values of device (default on).",
            },
        }
        await self.set_attr_config(self.attr_config)

        if len(args) != 5:
            return "Usage: define my_salus_device fhempy pyit600 host euid"
        self.host = args[3]
        self.euid = args[4]
        self.debug = 1
        self.min_interval_timer = 1
        # don't log the euid, it's the gateway's encryption key
        _LOGGER.debug("define gateway")
        self.create_async_task(self.start_login())
        await fhem.readingsSingleUpdate(self.hash, "state", "connecting", 1)

    async def start_login(self):
        """Connect and poll, after a lost connection (e.g. gateway rebooted)
        connect again with backoff instead of giving up."""
        errors = utils.ErrorLogger(_LOGGER)
        while True:
            try:
                await self._login_and_update()
            except IT600AuthenticationError:
                # a wrong EUID doesn't get better with a retry
                await fhem.readingsSingleUpdate(
                    self.hash, "state", "Authentication error", 1
                )
                _LOGGER.error(
                    "Authentication error: check if the gateway EUID is correct"
                )
                return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                errors.failed(
                    "Connection to Salus gateway failed, retrying",
                    key="connect",
                    expected=isinstance(exc, IT600ConnectionError)
                    or utils.is_connection_error(exc),
                )
                await fhem.readingsSingleUpdate(
                    self.hash, "state", "Connection error, retrying", 1
                )
            await asyncio.sleep(errors.next_delay("connect", 10, 600))

    async def _login_and_update(self):
        # a new gateway object for every attempt: after async with its
        # session is closed (the library's singleton would keep that one)
        async with IT600Gateway(
            host=self.host, euid=self.euid, debug=self.debug
        ) as self.gateway:
            _LOGGER.debug("start login")
            await self.gateway.connect()
            await self.gateway.poll_status(send_callback=False)
            await self.prepare_set_commands()
            await self.update_readings()

    async def prepare_set_commands(self):
        self.set_config = {
            "target_temperature": {
                "args": ["climate_device_id", "temperature"],
                "params": {
                    "climate_device_id": {"format": "str"},
                    "temperature": {"default": 23, "format": "float"},
                },
                "help": (
                    "Parameters: deviceID Temperature <br>"
                    "e.g. set my_salus_device target_temperature 001e5e09020770e3 23<br>"
                ),
            }
        }
        await self.set_set_config(self.set_config)

    async def set_target_temperature(self, hash, params):
        self.create_async_task(
            self.gateway.set_climate_device_temperature(
                params["climate_device_id"], params["temperature"]
            )
        )

    async def update_readings(self):
        while True:
            _LOGGER.debug("update reading")
            await self.update_readings_once()
            await asyncio.sleep(self._attr_update_interval)

    async def update_readings_once(self):
        await self._poll_with_retry()

        try:
            climate_devices = self.gateway.get_climate_devices()

            if not climate_devices:
                await fhem.readingsSingleUpdate(
                    self.hash, "state", "No device found", 1
                )
                return

            await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "online", 1)

            if self._is_full_update_due():
                self.min_interval_timer = 1
                update = fhem.readingsSingleUpdate
            else:
                self.min_interval_timer += 1
                update = fhem.readingsSingleUpdateIfChanged

            for device_id, device in climate_devices.items():
                await self._update_device_readings(update, device_id, device)
        except Exception:
            self.logger.exception("Failed to update readings")

    async def _poll_with_retry(self):
        for remaining_attempts in reversed(range(60)):
            try:
                await self.gateway.poll_status(send_callback=False)
                return
            except Exception:
                if remaining_attempts == 0:
                    # start_login connects again
                    raise
                _LOGGER.info(
                    "Connection timeout - remaining attempts: %d",
                    remaining_attempts,
                )
                await fhem.readingsSingleUpdate(
                    self.hash, "state", "Connection timeout: retrying ...", 1
                )
                await asyncio.sleep(self._attr_update_interval)

    def _is_full_update_due(self):
        if self._attr_update_readings == "always":
            return True
        return (
            self._attr_update_min_interval > 0
            and self.min_interval_timer >= self._attr_update_min_interval
        )

    async def _update_device_readings(self, update, device_id, device):
        if self._attr_readings_cmpl_dev_str == "on":
            await update(self.hash, device_id, device, 1)

        device_str = str(device)
        name = self._find_value(device_str, "name")
        if name is None:
            _LOGGER.info("Error on reading device name!")
            return
        name = name.replace(" ", "").replace("'", "")

        if name == "unknown" or self._attr_readings_device_id == "on":
            name = device_id

        for field, suffix in DEVICE_READINGS:
            value = self._find_value(device_str, field)
            if value is None:
                _LOGGER.info("Error on reading %s!", field)
                continue
            await update(self.hash, f"{name}_{suffix}", value, 1)

    @staticmethod
    def _find_value(device_str, field):
        match = re.search(f"{field}=(.+?),", device_str)
        return match.group(1) if match else None