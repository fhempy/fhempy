import time

from greeclimate.air_conditioner import AirConditionerDevice
from greeclimate.device import (
    FanSpeed,
    HorizontalSwing,
    Mode,
    TemperatureUnits,
    VerticalSwing,
)
from greeclimate.discovery import Discovery
from greeclimate.network import Response

from .. import fhem, generic, utils


def _enum_name(enum, value):
    return enum(value).name if value is not None else None


class gree_climate(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)

        self.device = None
        self._last_state = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self._errors.track_connection(hash)

        attr_config = {
            "interval": {
                "default": 60,
                "format": "int",
                "help": "Change interval, default is 60.",
            }
        }
        await self.set_attr_config(attr_config)

        set_config = {
            "mode": {
                "args": ["mode"],
                "argsh": ["mode"],
                "params": {"mode": {"default": "Auto"}},
                "options": "Auto,Cool,Dry,Fan,Heat",
            },
            "desiredTemp": {
                "args": ["temperature"],
                "params": {"temperature": {"format": "int"}},
                "options": "slider,8,1,30",
            },
            "fan_speed": {
                "args": ["speed"],
                "options": "Auto,Low,MediumLow,Medium,MediumHigh,High",
            },
            "swing_horizontal": {
                "args": ["mode"],
                "options": (
                    "Default,FullSwing,Left,LeftCenter,Center,RightCenter,Right"
                ),
            },
            "swing_vertical": {
                "args": ["mode"],
                "options": (
                    "Default,FullSwing,FixedUpper,FixedUpperMiddle,FixedMiddle,"
                    "FixedLowerMiddle,FixedLower,SwingUpper,SwingUpperMiddle,"
                    "SwingMiddle,SwingLowerMiddle,SwingLower"
                ),
            },
            "fresh_air": {"args": ["onoff"], "options": "on,off"},
            "xfan": {"args": ["onoff"], "options": "on,off"},
            "anion": {"args": ["onoff"], "options": "on,off"},
            "sleep": {"args": ["onoff"], "options": "on,off"},
            "light": {"args": ["onoff"], "options": "on,off"},
            "quiet": {"args": ["onoff"], "options": "on,off"},
            "turbo": {"args": ["onoff"], "options": "on,off"},
            "steady_heat": {"args": ["onoff"], "options": "on,off"},
            "power_save": {"args": ["onoff"], "options": "on,off"},
            "on": {},
            "off": {},
        }
        await self.set_set_config(set_config)
        if len(args) != 4:
            return "Usage: define gree_scan fhempy gree_climate scan/name"
        await fhem.readingsSingleUpdate(self.hash, "state", "offline", 1)

        self.discovery = Discovery()

        self.name = args[3]
        if self.name == "scan":
            self.create_async_task(self.scan_devices())
            await self.set_set_config({})
        else:
            self.create_async_task(self.update_loop, restart=True)

    async def scan_devices(self, name=None):
        device_infos = await self.discovery.scan(wait_for=5)
        for device_info in device_infos:
            try:
                # greeclimate >= 4 keeps the AC properties in AirConditionerDevice
                device = AirConditionerDevice(device_info)
                await device.bind()
            except Exception as ex:
                self.logger.warning(
                    f"Failed to connect to device {device_info.name}: "
                    + utils.describe_exception(ex)
                )
                continue

            if name is None:
                await fhem.CommandDefine(
                    self.hash,
                    (
                        f"gree_{device.device_info.name} "
                        f"fhempy gree_climate {device.device_info.name}"
                    ),
                )
            elif device.device_info.name == name:
                return device
            device.close()
        return None

    async def Undefine(self, hash):
        await super().Undefine(hash)
        if self.device is not None:
            self.device.close()
            self.device = None

    async def connect_device(self):
        if self.device is not None:
            self.device.close()
        self.device = await self.scan_devices(self.name)
        self._last_state = None
        if self.device is not None:
            # greeclimate >= 2 answers state requests asynchronously
            self.device.add_handler(Response.DATA, self._handle_state)
            self.device.add_handler(Response.RESULT, self._handle_state)
            self._last_state = time.monotonic()

    def _handle_state(self, *args):
        self._last_state = time.monotonic()
        self.create_async_task(self.update_readings())

    async def update_once(self):
        if time.monotonic() - self._last_state > 3 * max(self._attr_interval, 60):
            self.logger.warning("Device stopped responding, searching it again")
            await fhem.readingsSingleUpdate(self.hash, "state", "offline", 1)
            await self.connect_device()
            if self.device is None:
                return
        try:
            await self.device.update_state()
            self._errors.success(key="state")
        except Exception:
            self._errors.failed("Failed to request device state", key="state")
            await self.connect_device()

    async def update_loop(self):
        while True:
            if self.device is None:
                await self.connect_device()
                if self.device is None:
                    self._errors.failed(
                        "Couldn't find device, retrying in the background", key="connect"
                    )
                    # backoff from 30s up to 15 minutes
                    await self._errors.wait(60, key="connect")
                    continue
                self._errors.success(key="connect")
                continue
            await self.update_once()
            await self._errors.wait(self._attr_interval, key="state")

    async def update_readings(self):
        if self.device is None or not self.device.has_valid_state:
            return
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "desiredTemp", self.device.target_temperature
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "temperature", self.device.current_temperature
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "mode", _enum_name(Mode, self.device.mode)
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash,
                "temperature_units",
                _enum_name(TemperatureUnits, self.device.temperature_units),
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "fan_speed", _enum_name(FanSpeed, self.device.fan_speed)
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "fresh_air", "on" if self.device.fresh_air else "off"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "xfan", "on" if self.device.xfan else "off"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "anion", "on" if self.device.anion else "off"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "sleep", "on" if self.device.sleep else "off"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "light", "on" if self.device.light else "off"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash,
                "horizontal_swing",
                _enum_name(HorizontalSwing, self.device.horizontal_swing),
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash,
                "vertical_swing",
                _enum_name(VerticalSwing, self.device.vertical_swing),
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "quiet", "on" if self.device.quiet else "off"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "turbo", "on" if self.device.turbo else "off"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "steady_heat", "on" if self.device.steady_heat else "off"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "power_save", "on" if self.device.power_save else "off"
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "state", "on" if self.device.power else "off"
            )
            # device info
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "ip", self.device.device_info.ip
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "port", self.device.device_info.port
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "brand", self.device.device_info.brand
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "model", self.device.device_info.model
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "name", self.device.device_info.name
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "version", self.device.device_info.version
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "mac", self.device.device_info.mac
            )
        except Exception:
            self.logger.exception("Failed to update_readings")
        await fhem.readingsEndUpdate(self.hash, 1)

    # FHEM FUNCTION
    async def Set(self, hash, args, argsh):
        if len(args) > 1 and args[1] in self._conf_set and self.device is None:
            return (
                "Air conditioner not found yet, please make sure it is switched "
                "on and in the same network"
            )
        return await super().Set(hash, args, argsh)

    async def set_on(self, hash, params):
        self.device.power = True
        self.create_async_task(self.send_command())

    async def set_off(self, hash, params):
        self.device.power = False
        self.create_async_task(self.send_command())

    async def set_mode(self, hash, params):
        self.device.power = True
        self.device.mode = Mode[params["mode"]]
        self.create_async_task(self.send_command())

    async def set_desiredTemp(self, hash, params):
        try:
            self.device.target_temperature = params["temperature"]
        except ValueError:
            # greeclimate >= 4.3.6 needs the temperature unit of the device
            # (first status answer) before it accepts a target temperature
            return "Temperature unit of the air conditioner not known yet, try again"
        self.create_async_task(self.send_command())

    async def set_fan_speed(self, hash, params):
        self.device.fan_speed = FanSpeed[params["speed"]]
        self.create_async_task(self.send_command())

    async def set_swing_horizontal(self, hash, params):
        self.device.horizontal_swing = HorizontalSwing[params["mode"]]
        self.create_async_task(self.send_command())

    async def set_swing_vertical(self, hash, params):
        self.device.vertical_swing = VerticalSwing[params["mode"]]
        self.create_async_task(self.send_command())

    async def set_fresh_air(self, hash, params):
        self.device.fresh_air = True if params["onoff"] == "on" else False
        self.create_async_task(self.send_command())

    async def set_xfan(self, hash, params):
        self.device.xfan = True if params["onoff"] == "on" else False
        self.create_async_task(self.send_command())

    async def set_anion(self, hash, params):
        self.device.anion = True if params["onoff"] == "on" else False
        self.create_async_task(self.send_command())

    async def set_sleep(self, hash, params):
        self.device.sleep = True if params["onoff"] == "on" else False
        self.create_async_task(self.send_command())

    async def set_light(self, hash, params):
        self.device.light = True if params["onoff"] == "on" else False
        self.create_async_task(self.send_command())

    async def set_quiet(self, hash, params):
        self.device.quiet = True if params["onoff"] == "on" else False
        self.create_async_task(self.send_command())

    async def set_turbo(self, hash, params):
        self.device.turbo = True if params["onoff"] == "on" else False
        self.create_async_task(self.send_command())

    async def set_steady_heat(self, hash, params):
        self.device.steady_heat = True if params["onoff"] == "on" else False
        self.create_async_task(self.send_command())

    async def set_power_save(self, hash, params):
        self.device.power_save = True if params["onoff"] == "on" else False
        self.create_async_task(self.send_command())

    async def send_command(self):
        # the device confirms the new values, readings follow via _handle_state
        try:
            await self.device.push_state_update()
        except Exception as exc:
            # runs in background, FHEM already got the reply of the set
            self.logger.error(
                "Failed to send command to air conditioner: "
                + utils.describe_exception(exc)
            )
