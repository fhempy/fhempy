"""ESPHome Bluetooth proxy: an ESP32 as additional Bluetooth adapter for all
Bluetooth modules of fhempy (see core/ble_proxy)."""

import asyncio
import functools

from .. import fhem, generic, utils
from ..core import ble_proxy, esphome_api

USAGE = "Usage: define <name> fhempy esphome_ble_proxy <host>[:port] [encryption_key]"
READINGS_INTERVAL = 60


class esphome_ble_proxy(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)
        self._esp = None
        self._proxy = None
        self._readings_task = None
        self._last_advertisements = 0

    @staticmethod
    def validate_define(args, argsh):
        return None if esphome_api.valid_define(args, argsh) else USAGE

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        error = self.validate_define(args, argsh)
        if error:
            return error
        await super().Define(hash, args, argsh)
        await self.set_icon("bluetooth")

        self._host, self._port = esphome_api.parse_host(args[3])
        self._key = esphome_api.encryption_key(args, argsh)
        await fhem.readingsSingleUpdate(self.hash, "state", "connecting", 1)
        self._esp = esphome_api.subscribe(
            self.logger,
            self._host,
            self._port,
            self._key,
            on_connect=self._on_connect,
            on_disconnect=self._on_disconnect,
            on_connect_error=self._on_connect_error,
        )

    async def _on_connect(self, session):
        info, client = session.info, session.client
        flags = info.bluetooth_proxy_feature_flags_compat(client.api_version)
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "name", info.name)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "model", info.model)
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "esphome_version", info.esphome_version
        )
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "bluetooth_mac", info.bluetooth_mac_address or info.mac_address
        )
        await fhem.readingsEndUpdate(self.hash, 1)
        if not flags:
            await fhem.readingsSingleUpdate(
                self.hash, "state", "no bluetooth_proxy configured", 1
            )
            self.logger.error(
                f"{info.name} has no bluetooth_proxy, add 'bluetooth_proxy:' "
                "(and 'active: true' for connections) to its ESPHome YAML"
            )
            return
        await utils.run_blocking(functools.partial(ble_proxy.load_libraries))
        if self.undefined or self._esp is None or self._esp.session is not session:
            return
        self._drop_proxy()
        self._proxy = ble_proxy.register(
            self.logger, client, info, info.friendly_name or info.name
        )
        self._errors.success()
        await fhem.readingsSingleUpdate(
            self.hash,
            "active_connections",
            "yes" if self._proxy.connectable else "no (active: false)",
            1,
        )
        await fhem.readingsSingleUpdate(self.hash, "state", "connected", 1)
        if self._readings_task is None or self._readings_task.done():
            self._readings_task = self.create_async_task(self._update_readings())

    async def _on_disconnect(self, expected_disconnect):
        self._drop_proxy()
        await fhem.readingsSingleUpdate(self.hash, "state", "disconnected", 1)

    async def _on_connect_error(self, exc):
        await esphome_api.report_error(self, self._errors, self._host, exc)

    def _drop_proxy(self):
        if self._proxy is not None:
            ble_proxy.unregister(self._proxy)
            self._proxy = None

    async def _update_readings(self):
        while True:
            await asyncio.sleep(READINGS_INTERVAL)
            proxy = self._proxy
            if proxy is None:
                continue
            count = proxy.advertisements
            per_minute = max(0, count - self._last_advertisements)
            self._last_advertisements = count
            await fhem.readingsBeginUpdate(self.hash)
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "advertisements_per_minute", per_minute
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "connections_free", proxy.connections_free
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "connections_limit", proxy.connections_limit
            )
            await fhem.readingsEndUpdate(self.hash, 1)

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._drop_proxy()
        esp, self._esp = self._esp, None
        if esp is not None:
            await esp.close()
        await super().Undefine(hash)
