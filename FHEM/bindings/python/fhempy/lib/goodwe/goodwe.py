
import goodwe as gw
from goodwe.inverter import OperationMode

from .. import fhem, generic, utils


class goodwe(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)
        self.inverter = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self._errors.track_connection(hash)

        attr_config = {
            "interval": {
                "default": 300,
                "format": "int",
                "help": "Change interval in seconds, default is 300s.",
            }
        }
        await self.set_attr_config(attr_config)

        set_config = {
            "operation_mode": {
                "args": ["mode"],
                "options": "general,off_grid,backup,eco,peak_shaving,eco_charge,eco_discharge",
                "help": "Change operations mode of the inverter.",
            }
        }
        await self.set_set_config(set_config)

        if len(args) != 4:
            return "Usage: define inverter fhempy goodwe IP"

        self.ip = args[3]

        self.create_async_task(self.update_loop, restart=True)

    # FHEM FUNCTION
    async def Set(self, hash, args, argsh):
        if len(args) > 1 and args[1] in self._conf_set and self.inverter is None:
            return (
                "Not connected to the inverter yet, please check that it is "
                "reachable at " + str(getattr(self, "ip", ""))
            )
        return await super().Set(hash, args, argsh)

    async def set_operation_mode(self, hash, params):
        if params["mode"] == "general":
            set_mode = OperationMode.GENERAL
        elif params["mode"] == "off_grid":
            set_mode = OperationMode.OFF_GRID
        elif params["mode"] == "backup":
            set_mode = OperationMode.BACKUP
        elif params["mode"] == "eco":
            set_mode = OperationMode.ECO
        elif params["mode"] == "peak_shaving":
            set_mode = OperationMode.PEAK_SHAVING
        elif params["mode"] == "eco_charge":
            set_mode = OperationMode.ECO_CHARGE
        elif params["mode"] == "eco_discharge":
            set_mode = OperationMode.ECO_DISCHARGE
        else:
            set_mode = OperationMode.GENERAL
        self.create_async_task(self.send_operation_mode(set_mode))

    async def send_operation_mode(self, set_mode):
        try:
            await self.inverter.set_operation_mode(set_mode)
            await fhem.readingsSingleUpdate(
                self.hash, "operation_mode", self.get_enum_name(set_mode), 1
            )
        except Exception as exc:
            # runs in background, FHEM already got the reply of the set
            self.logger.error(
                "Failed to set operation mode: " + utils.describe_exception(exc)
            )

    def get_enum_name(self, enum_value):
        for name, value in OperationMode.__members__.items():
            if value == enum_value:
                return name

    async def update_loop(self):
        self.inverter = None
        while self.inverter is None:
            try:
                self.inverter = await gw.connect(self.ip)
                self._errors.success(key="connect")
            except Exception:
                self._errors.failed(
                    "Failed to connect to inverter, retrying in the background",
                    key="connect",
                )
                await fhem.readingsSingleUpdate(self.hash, "state", "offline", 1)
                await self._errors.wait(30, key="connect")

        while True:
            try:
                runtime_data = await self.inverter.read_runtime_data()
                await self.handle_data(runtime_data)

                operation_mode = await self.inverter.get_operation_mode()
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "operation_mode", self.get_enum_name(operation_mode), 1
                )
                self._errors.success()
            except Exception:
                self._errors.failed("Failed to read data from inverter")
                await fhem.readingsSingleUpdate(self.hash, "state", "error", 1)
            await self._errors.wait(self._attr_interval)

    @staticmethod
    def energy_readings(data):
        """readings with the same names and signs for all inverters, the
        dashboard shows them: W, grid_power is positive while power is bought.
        The names of the sensors differ between the families of inverters,
        their grid power is positive while power is sold."""

        def first(*names):
            return next((data[n] for n in names if data.get(n) is not None), None)

        grid = first("active_power", "meter_active_power", "pgrid")
        values = {
            "pv_power": first("ppv", "ppv_total"),
            "grid_power": None if grid is None else -grid,
            "load_power": first("house_consumption"),
            "battery_soc": first("battery_soc"),
        }
        return {name: value for name, value in values.items() if value is not None}

    async def handle_data(self, runtime_data):
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for sensor in self.inverter.sensors():
                if sensor.id_ in runtime_data:
                    reading = utils.gen_reading_name(sensor.name)
                    if sensor.unit:
                        reading += "_" + sensor.unit
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash,
                        reading,
                        runtime_data[sensor.id_],
                    )
            for reading, value in self.energy_readings(runtime_data).items():
                await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)
            await fhem.readingsBulkUpdateIfChanged(self.hash, "state", "connected")
        except Exception:
            self.logger.exception("Failed to update readings")
        await fhem.readingsEndUpdate(self.hash, 1)
