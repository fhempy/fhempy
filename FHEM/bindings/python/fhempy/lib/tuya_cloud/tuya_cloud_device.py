import asyncio
import colorsys
import functools
import json
import time
from random import randrange

import fhempy.lib.fhem as fhem
import fhempy.lib.fhem_pythonbinding as fpb
import fhempy.lib.utils as utils


class TuyaCloudError(Exception):
    """The Tuya cloud refused a request (device offline, no permission, ...)"""


def _result(response):
    """The result of a Tuya cloud response, TuyaCloudError if it failed."""
    if not isinstance(response, dict):
        raise TuyaCloudError("no answer from Tuya cloud")
    if not response.get("success", False):
        msg = response.get("msg") or "request failed"
        code = response.get("code")
        raise TuyaCloudError(f"{msg} (code {code})" if code is not None else msg)
    return response.get("result")


class tuya_cloud_device:
    def __init__(self, logger, fhemdevice):
        self.logger = logger
        self.fhemdev = fhemdevice
        self.hash = fhemdevice.hash
        self.readings_update_lock = asyncio.Lock()
        self.last_status = None
        # lastError shows why the device couldn't be loaded or switched
        self._errors = utils.ErrorLogger(logger, self.hash)

    async def Define(self, hash, args, argsh):
        self._t_setupdev = args[3]
        self._t_deviceid = args[4]
        self._t_devicelist = []
        self.hash["DEVICEID"] = self._t_deviceid

        self.tuyaiot = None
        self.default_code = None

        # read current energy just on define
        self.energy = await utils.readings_float(self.hash["NAME"], "energy")
        self.last_energy_ts = None
        self.last_energy_value = 0

        await fhem.readingsSingleUpdate(self.hash, "state", "ready", 1)
        self.fhemdev.create_async_task(self._init_device())

    async def Undefine(self, hash):
        if self.tuyaiot:
            self.tuyaiot.unregister_tuya_device(self)

    async def _init_device(self):
        await self._connect_to_setup_device()
        # a single failed cloud request after a restart must not leave the
        # device without set commands and values until the next restart
        while True:
            try:
                await self._setup_device()
                self._errors.success(key="setup")
                return
            except TuyaCloudError as ex:
                self._errors.failed(
                    "Failed to load device from Tuya cloud, retrying",
                    key="setup",
                    exc=ex,
                    expected=True,
                )
                await fhem.readingsSingleUpdate(self.hash, "state", str(ex), 1)
            except Exception:
                self._errors.failed(
                    "Failed to load device from Tuya cloud, retrying", key="setup"
                )
            await asyncio.sleep(self._errors.next_delay("setup", 30, 900))

    async def _connect_to_setup_device(self):
        while self.tuyaiot is None or self.tuyaiot.ready is False:
            self.tuyaiot = fpb.getFhemPyDeviceByName(self._t_setupdev)
            if self.tuyaiot is not None:
                self.tuyaiot = self.tuyaiot.tuya_cloud_device

            await asyncio.sleep(randrange(20))

        self.tuyaiot.register_tuya_device(self)

    async def _setup_device(self):
        # retrieve functions/status/types
        manager = self.tuyaiot.device_manager
        spec = await utils.run_blocking(
            functools.partial(manager.get_device_specification, self._t_deviceid)
        )
        if isinstance(spec, dict) and not spec.get("success", False):
            # some devices have no specification, they still report values
            await fhem.readingsSingleUpdate(
                self.hash, "state", spec.get("msg", "no specification"), 1
            )
            self._t_specification = {"functions": [], "status": []}
        else:
            self._t_specification = _result(spec)
        # retrieve general infos
        self._t_info = _result(
            await utils.run_blocking(
                functools.partial(manager.get_device_info, self._t_deviceid)
            )
        )
        await self.update_readings_dict(self._t_info)
        # retrieve current status
        self._t_status = _result(
            await utils.run_blocking(
                functools.partial(manager.get_device_status, self._t_deviceid)
            )
        )

        # setup set commands
        await self._generate_set()

        # update status
        await self.update_readings_arr(self._t_status)

    async def _generate_set(self):
        set_conf = {}
        for fct in self._t_specification["functions"]:
            if fct["type"] == "Boolean":
                set_conf[fct["code"]] = {
                    "options": "on,off",
                    "args": ["onoff"],
                    "function_param": fct,
                    "function": "set_boolean",
                }
            elif fct["type"] == "Enum":
                options = json.loads(fct["values"])["range"]
                set_conf[fct["code"]] = {
                    "options": ",".join(options),
                    "args": ["selected_val"],
                    "function_param": fct,
                    "function": "set_enum",
                }
            elif fct["type"] == "Integer":
                spec = json.loads(fct["values"])
                slider = f"slider,{spec['min']},{spec['step']},{spec['max']}"
                set_conf[fct["code"]] = {
                    "options": slider,
                    "args": ["selected_val"],
                    "params": {"selected_val": {"format": "int"}},
                    "function_param": fct,
                    "function": "set_integer",
                }
            elif fct["type"] == "String":
                set_conf[fct["code"]] = {
                    "args": ["new_val"],
                    "function_param": fct,
                    "function": "set_string",
                }
            elif fct["type"] == "Json":
                set_conf[fct["code"]] = {
                    "args": ["new_val"],
                    "function_param": fct,
                    "function": "set_json",
                }
                if fct["code"] == "colour_data":
                    set_conf[fct["code"]]["function"] = "set_colour_data"
                    set_conf[fct["code"]]["options"] = "colorpicker,RGB"
                elif fct["code"] == "colour_data_v2":
                    set_conf[fct["code"]]["function"] = "set_colour_data_v2"
                    set_conf[fct["code"]]["options"] = "colorpicker,RGB"

        set_conf = self.prepare_onoff_usage(set_conf)

        for st in self._t_specification["status"]:
            if st["code"] == "cur_power":
                set_conf["reset_energy"] = {}
                break

        await self.fhemdev.set_set_config(set_conf)

    def prepare_onoff_usage(self, set_conf):
        self.default_code = None
        if "switch" in set_conf:
            self.default_code = "switch"
        elif "switch_1" in set_conf:
            self.default_code = "switch_1"
        elif "switch_led" in set_conf:
            self.default_code = "switch_led"

        if self.default_code is not None:
            set_conf["on"] = {
                "function_param": {"code": self.default_code},
                "function": "set_boolean",
            }
            set_conf["off"] = {
                "function_param": {"code": self.default_code},
                "function": "set_boolean",
            }
            del set_conf[self.default_code]
        return set_conf

    async def set_reset_energy(self, hash, params):
        self.last_energy_ts = time.time()
        self.last_energy_value = 0
        await fhem.readingsSingleUpdateIfChanged(self.hash, "energy", 0, 1)

    async def set_boolean(self, hash, params):
        code = params["function_param"]["code"]
        onoff = False
        if "onoff" in params:
            if params["onoff"] == "on":
                onoff = True
        else:
            if params["cmd"] == "on":
                onoff = True
        return await self.send_commands([{"code": code, "value": onoff}])

    async def set_enum(self, hash, params):
        code = params["function_param"]["code"]
        return await self.send_commands(
            [{"code": code, "value": params["selected_val"]}]
        )

    async def set_string(self, hash, params):
        code = params["function_param"]["code"]
        return await self.send_commands([{"code": code, "value": params["new_val"]}])

    async def set_json(self, hash, params):
        code = params["function_param"]["code"]
        return await self.send_commands(
            [{"code": code, "value": json.loads(params["new_val"])}]
        )

    async def set_integer(self, hash, params):
        code = params["function_param"]["code"]
        return await self.send_commands(
            [{"code": code, "value": params["selected_val"]}]
        )

    async def set_colour_data(self, hash, params):
        # convert e.g. ff0000 to hsv (360, 255, 255) and set hsv values with json
        hsv = self.fhemrgb2hsv(params["new_val"])
        if self._t_info["category"] == "dj":
            hsv["s"] = int(hsv["s"] / 1000 * 255)
            hsv["v"] = int(hsv["v"] / 1000 * 255)
        code = params["function_param"]["code"]
        return await self.send_commands([{"code": code, "value": hsv}])

    async def set_colour_data_v2(self, hash, params):
        # convert e.g. ff0000 to hsv (360, 1000, 1000) and set hsv values with json
        hsv = self.fhemrgb2hsv(params["new_val"])
        code = params["function_param"]["code"]
        return await self.send_commands([{"code": code, "value": hsv}])

    def fhemrgb2hsv(self, rgb):
        red = int(rgb[0:2], base=16)
        green = int(rgb[2:4], base=16)
        blue = int(rgb[4:6], base=16)
        hsv = colorsys.rgb_to_hsv(red / 255, green / 255, blue / 255)
        return {
            "h": int(hsv[0] * 360),
            "s": int(hsv[1] * 1000),
            "v": int(hsv[2] * 1000),
        }

    async def send_commands(self, commands):
        if self.tuyaiot is None or not self.tuyaiot.ready:
            return "Tuya cloud not connected yet"
        try:
            _result(await self.tuyaiot.send_commands(self._t_deviceid, commands))
        except Exception as ex:
            self._errors.failed(
                f"Command {commands} failed", key="command", exc=ex, expected=True
            )
            return f"Tuya cloud: {utils.describe_exception(ex)}"
        self._errors.success(key="command")
        return None

    @property
    def id(self):
        return self._t_deviceid

    def _convert_code2fhem(self, code):
        if code == self.default_code:
            return "state"

        # pir device
        if code == "pir" and self._t_info["category"] == "pir":
            return "state"

        # smoke detector
        if code == "smoke_sensor_status":
            return "state"

        # water detector
        if code == "watersensor_state":
            return "state"

        # door window sensor
        if code == "doorcontact_state":
            return "state"

        return code

    def _convert_value2fhem(self, code, value):
        for code_def in self._t_specification["status"]:
            if code_def["code"] == code and code_def["type"] == "Integer":
                if self._t_info["product_id"] in [
                    "wifvoilfrqeo6hvu",
                    "37mnhia3pojleqfh",
                ]:
                    if code == "cur_voltage":
                        value /= 10
                    elif code == "cur_power":
                        value /= 10
                values = json.loads(code_def["values"])
                return value / (10 ** int(values["scale"]))

        if code == "icon":
            return (
                self.tuyaiot.device_manager.api.endpoint.replace("openapi", "images")
                + "/"
                + value
            )
        # pir device
        elif code == "pir" and self._t_info["category"] == "pir":
            if value == "pir":
                self.fhemdev.create_async_task(
                    self.reset_reading("state", "nomotion", 180)
                )
                return "motion"
        # door window sensor
        elif code == "doorcontact_state":
            if value is True:
                return "open"
            return "closed"

        if isinstance(value, bool):
            if value:
                return "on"
            return "off"
        return value

    async def reset_reading(self, reading, resetvalue, timeout):
        await asyncio.sleep(timeout)
        await fhem.readingsSingleUpdate(self.fhemdev.hash, reading, resetvalue, 1)

    async def update(self, device):
        # the cloud reports online/offline, the status doesn't contain it
        online = getattr(device, "online", None)
        if isinstance(online, bool):
            await fhem.readingsSingleUpdateIfChanged(
                self.hash, "online", "on" if online else "off", 1
            )
        await self.update_readings_dict(device.status)

    async def update_readings_arr(self, status_arr):
        async with self.readings_update_lock:
            await fhem.readingsBeginUpdate(self.hash)
            try:
                for status in status_arr:
                    if status["code"] in ["colour_data", "colour_data_v2"]:
                        await self.update_readings_hsv(
                            status["code"], json.loads(status["value"])
                        )
                    else:
                        await fhem.readingsBulkUpdateIfChanged(
                            self.hash,
                            self._convert_code2fhem(status["code"]),
                            self._convert_value2fhem(status["code"], status["value"]),
                        )
            except Exception:
                self.logger.exception(
                    f"Exception in handling status values from tuya: {status_arr}"
                )
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_readings_dict(self, status_dic):
        async with self.readings_update_lock:
            if self.last_status != status_dic:
                # the SDK changes the dictionary of the device in place
                self.last_status = status_dic.copy()
            else:
                return

            await fhem.readingsBeginUpdate(self.hash)
            try:
                for st_name in status_dic:
                    if st_name in ["colour_data", "colour_data_v2"]:
                        await self.update_readings_hsv(
                            st_name, json.loads(status_dic[st_name])
                        )
                    else:
                        if st_name == "cur_power" and status_dic[st_name] > 0:
                            cur_power = self._convert_value2fhem(
                                st_name, status_dic[st_name]
                            )

                            if self.last_energy_ts is not None:
                                # last value available
                                cur_energy = (
                                    (time.time() - self.last_energy_ts)
                                    * (self.last_energy_value + cur_power)
                                    / 2
                                ) / (3600 * 1000)
                                self.energy += cur_energy

                            self.last_energy_ts = time.time()
                            self.last_energy_value = cur_power
                            await fhem.readingsBulkUpdateIfChanged(
                                self.hash,
                                "energy",
                                round(self.energy, 3),
                            )
                        await fhem.readingsBulkUpdateIfChanged(
                            self.hash,
                            self._convert_code2fhem(st_name),
                            self._convert_value2fhem(st_name, status_dic[st_name]),
                        )
            except Exception:
                self.logger.exception("Failed to update readings")
            await fhem.readingsEndUpdate(self.hash, 1)

    async def update_readings_hsv(self, hsv_code, hsv_json):
        if hsv_code == "colour_data" and self._t_info["category"] == "dj":
            # only category dj (light) has old colour_data
            rgb = colorsys.hsv_to_rgb(
                int(hsv_json["h"]) / 360,
                int(hsv_json["s"]) / 255,
                int(hsv_json["v"]) / 255,
            )
        else:
            rgb = colorsys.hsv_to_rgb(
                int(hsv_json["h"]) / 360,
                int(hsv_json["s"]) / 1000,
                int(hsv_json["v"]) / 1000,
            )

        red = int(rgb[0] * 255)
        green = int(rgb[1] * 255)
        blue = int(rgb[2] * 255)
        rgb_hex = f"{red:02x}{green:02x}{blue:02x}"
        await fhem.readingsBulkUpdateIfChanged(
            self.hash,
            hsv_code,
            rgb_hex,
        )
