from .. import fhem, generic
from ..core import bluetoothle


class mitemp2(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._conn = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        if len(args) < 4:
            return "Usage: define mitemp fhempy mitemp2 <MAC>"
        self._mac = args[3]
        self.hash["MAC"] = self._mac
        self._conn = bluetoothle.BluetoothLE(
            self.logger,
            self.hash,
            self._mac,
        )
        self._conn.register_notification_listener(self.received_notification)
        # after every (re)connect, the sensor forgets the settings
        self._conn.register_connection_established_listener(self.configure_sensor)
        self.create_async_task(self._conn.connect())

    async def Undefine(self, hash):
        await super().Undefine(hash)
        if self._conn:
            await self._conn.disconnect()

    async def configure_sensor(self):
        """Called when the connection is established: before, the setup
        waited 30s for the connection and stopped for good with an error if
        the sensor wasn't in range at the start."""
        try:
            # enable notifications
            await self._conn.write_gatt_char(0x0038 - 1, b"\x01\x00")
            # enable lower power mode
            await self._conn.write_gatt_char(0x0046 - 1, b"\xf4\x01\x00")
        except Exception as exc:
            self.logger.warning(f"Failed to configure the sensor: {exc!r}")

    def received_notification(self, uuid, data):
        self.create_async_task(self.update_data(data))

    async def update_data(self, data):
        temp = int.from_bytes(data[0:2], byteorder="little", signed=True) / 100
        humidity = int.from_bytes(data[2:3], byteorder="little")
        voltage = int.from_bytes(data[3:5], byteorder="little") / 1000.0
        batteryLevel = min(
            int(round((voltage - 2.1), 2) * 100), 100
        )  # 3.1 or above --> 100% 2.1 --> 0 %
        if batteryLevel < 10:
            low_bat = "low"
        else:
            low_bat = "ok"

        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdate(self.hash, "temperature", temp)
        await fhem.readingsBulkUpdate(self.hash, "humidity", humidity)
        await fhem.readingsBulkUpdate(self.hash, "voltage", voltage)
        await fhem.readingsBulkUpdate(self.hash, "batteryLevel", batteryLevel)
        await fhem.readingsBulkUpdate(self.hash, "battery", low_bat)
        await fhem.readingsEndUpdate(self.hash, 1)
