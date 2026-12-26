import ast
import asyncio
import functools
import html
import json
import re
import time

import tinytuya as tt

from .. import fhem, generic, utils
from . import broadcast, mappings, poll_schedule


class TuyaCloudError(Exception):
    pass


class tuya(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._tt_device = None
        self._monitor = None
        self._loop = None
        self._update_dps = []
        self._update_dps_task = None
        self._connected = False
        self._errors = utils.ErrorLogger(logger)
        self._watching = False
        self.tuya_cloud = None
        self.tt_key = ""
        self.tt_secret = ""
        self.last_status = None
        self.create_device_list = []
        self.update_lock = asyncio.Lock()
        self._cloud_lock = asyncio.Lock()
        self.master_switch = ""

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self._errors = utils.ErrorLogger(self.logger, hash, connection=True)
        if len(args) < 7:
            return (
                "Usage: define wifi_plug fhempy tuya"
                " setup <API_KEY> <API_SECRET> <DEVICE_ID> [<REGION>=eu]<br>"
                "OR if you want to define only one device with existing local key<br>"
                " <PRODUCTID> <DEVICE_ID> <IP> "
                "[<VERSION>=3.3] [<API_KEY>] [<API_SECRET>]"
            )

        self.tt_type = args[3]
        if self.tt_type == "setup":
            self.tt_key = args[4]
            self.tt_secret = args[5]
            self.tt_did = args[6]
            if len(args) == 8:
                self.tt_region = args[7]
            else:
                self.tt_region = "eu"
            await self.set_set_config({"scan_devices": {}})
            await fhem.readingsSingleUpdate(self.hash, "state", "ready", 1)
            # set internal
            hash["DEVICEID"] = 0
            hash["API_KEY"] = self.tt_key
            hash["API_SECRET"] = self.tt_secret
            hash["REGION"] = self.tt_region
            self.create_async_task(self._setup_cloud_for_scan())
            return

        await fhem.readingsSingleUpdateIfChanged(self.hash, "online", "0", 1)
        self.tt_productid = self.tt_type
        self.tt_region = "eu"
        self.tt_did = args[4]
        self.tt_ip = args[5]
        self.tt_version = 3.3
        self.tt_localkey = ""
        old_def_with_localkey = False
        if len(args) >= 7:
            if len(args[6]) < 16:
                self.tt_version = float(args[6])
            else:
                old_def_with_localkey = True
                self.tt_localkey = args[6]
        if len(args) >= 8:
            if old_def_with_localkey:
                self.tt_version = float(args[7])
                if len(args) == 10:
                    self.tt_key = args[8]
                    self.tt_secret = args[9]
            else:
                if len(args) == 9:
                    self.tt_key = args[7]
                    self.tt_secret = args[8]

        # set internal
        hash["DEVICEID"] = self.tt_did

        if self.tt_ip == "offline":
            await fhem.readingsSingleUpdate(
                self.hash, "state", "Change DEF and use IP instead of 'offline'", 1
            )
            return

        # read current energy just on define
        self.energy = await utils.readings_float(self.hash["NAME"], "energy")
        self.last_energy_ts = None
        self.last_energy_value = 0

        # set attributes
        self.attr_config = {
            "tuya_spec_functions": {"default": ""},
            "tuya_spec_status": {"default": ""},
            "localkey": {
                "default": self.tt_localkey,
                "help": "Use the localkey from the tuya setup device readings",
            },
            "update_interval": {
                "default": 10,
                "format": "int",
                "help": (
                    "Seconds between requests for measurement values"
                    " (power, current, voltage). Many devices don't send"
                    " them on their own. 0 disables the requests."
                ),
            },
        }
        await self.set_attr_config(self.attr_config)
        # this is needed to set default values
        await utils.handle_define_attr(self.attr_config, self, hash)
        await self.set_attr_localkey(self.hash)

    async def set_attr_localkey(self, hash):
        if self._attr_localkey == "":
            await fhem.readingsSingleUpdate(
                self.hash, "state", "attr localkey required", 1
            )
            return
        else:
            await self.close_connection()

            self.tt_localkey = self._attr_localkey

            # create device (logs in to the cloud in the background if needed),
            # stop a create_device still running for the old key
            create_task = getattr(self, "_create_device_task", None)
            if create_task is not None and not create_task.done():
                self.cancel_async_task(create_task)
            self._create_device_task = self.create_async_task(self.create_device())

    # seconds to wait for one Tuya cloud login (tinytuya uses no timeout)
    CLOUD_LOGIN_TIMEOUT = 30

    async def setup_cloud(self):
        """Log in to the Tuya cloud, retry with backoff on network errors
        (no internet yet after a reboot, connection reset by the cloud)."""
        if not self.tt_key or not self.tt_secret:
            return
        async with self._cloud_lock:
            await self._login_cloud()

    async def _login_cloud(self):
        while self.tuya_cloud is None:
            try:
                cloud = await asyncio.wait_for(
                    utils.run_blocking(
                        functools.partial(
                            tt.Cloud,
                            self.tt_region,
                            self.tt_key,
                            self.tt_secret,
                            self.tt_did,
                        )
                    ),
                    self.CLOUD_LOGIN_TIMEOUT,
                )
            except Exception as ex:
                if not utils.is_connection_error(ex):
                    raise
                self._errors.failed(
                    "Failed to connect to Tuya cloud, retrying", key="cloud"
                )
                delay = self._errors.next_delay("cloud", 10, 600)
                await fhem.readingsSingleUpdate(
                    self.hash,
                    "state",
                    f"cloud connection failed, retry in {int(delay)}s: "
                    + utils.describe_exception(ex)[:150],
                    1,
                )
                await asyncio.sleep(delay)
                continue
            self._errors.success(key="cloud")
            if not cloud.token:
                # wrong API key/secret or region, retrying doesn't help
                raise TuyaCloudError(f"Tuya cloud login failed: {cloud.error}")
            self.tuya_cloud = cloud

    async def _create_mapping_dev(self):
        self.tuya_spec_functions = []
        self.tuya_spec_status = []
        schema = mappings.knownSchemas[self.tt_type]["schema"]
        for schema_part in schema:
            # rename to values
            schema_part["values"] = schema_part["property"]
            schema_part["type"] = schema_part["values"]["type"]
            schema_part["dp_id"] = schema_part["id"]
            schema_part["desc"] = ""
            if schema_part["type"] == "bool":
                schema_part["type"] = "Boolean"
            elif schema_part["type"] == "value":
                schema_part["type"] = "Integer"
            elif schema_part["type"] == "enum":
                schema_part["type"] = "Enum"
            elif schema_part["type"] == "string":
                schema_part["type"] = "String"
            else:
                continue
            self.tuya_spec_status.append(schema_part)
            if schema_part["mode"] == "rw":
                self.tuya_spec_functions.append(schema_part)

        await self._generate_set()

        status = await self.setup_connection()
        await self.update_readings(status, set_ready=True)

    async def set_attr_dp(self, hash):
        # check defined dp_Xs and their value
        # set set_conf based on the set dp_Xs
        dp_conf = {}
        for attr_name in self.__dict__:
            if attr_name.find("_attr_dp_") != -1:
                dp_id = re.search(r"\d+$", attr_name)[0]
                dp_conf[dp_id] = self.__dict__[attr_name]
                for fct in self.tuya_spec_functions:
                    if fct["code"] == dp_conf[dp_id]:
                        fct["id"] = int(dp_id)
                for status in self.tuya_spec_status:
                    if status["code"] == dp_conf[dp_id]:
                        status["id"] = int(dp_id)

        await self._generate_set()

    async def _generate_set(self):
        set_conf = {}

        # identify master switch
        for fct in self.tuya_spec_functions:
            if fct["code"] == "switch_1":
                self.master_switch = fct["code"]
            elif fct["code"] == "switch_led" and self.master_switch == "":
                self.master_switch = fct["code"]
            elif fct["code"][0:6] == "switch" and self.master_switch == "":
                self.master_switch = fct["code"]

        for fct in self.tuya_spec_functions:
            if "id" not in fct:
                # no id configured for this function
                continue
            if fct["type"] == "Boolean":
                if fct["code"] == self.master_switch:
                    set_conf["on"] = {
                        "help": fct["desc"],
                        "function_param": fct,
                        "function": "set_boolean",
                    }
                    set_conf["off"] = {
                        "help": fct["desc"],
                        "function_param": fct,
                        "function": "set_boolean",
                    }
                else:
                    set_conf[fct["code"]] = {
                        "options": "on,off",
                        "args": ["onoff"],
                        "help": fct["desc"],
                        "function_param": fct,
                        "function": "set_boolean",
                    }
            elif fct["type"] == "Enum":
                values = fct["values"]
                if "translation" in values:
                    options = list(values["translation"].values())
                else:
                    options = values["range"]
                set_conf[fct["code"]] = {
                    "options": ",".join(options),
                    "args": ["new_val"],
                    "help": fct["desc"],
                    "function_param": fct,
                    "function": "set_other_types",
                }
            elif fct["type"] == "Integer":
                spec = fct["values"]
                step = spec["step"] / (10 ** spec["scale"])
                if self.tt_productid == "IAYz2WK1th0cMLmL":
                    min = spec["min"] / 2
                    max = spec["max"] / 2
                    slider = f"slider,{min},0.5,{max},1"
                else:
                    min = spec["min"] / (10 ** spec["scale"])
                    max = spec["max"] / (10 ** spec["scale"])
                    slider = f"slider,{min},{step},{max}"
                set_conf[fct["code"]] = {
                    "options": slider,
                    "args": ["new_val"],
                    "params": {"new_val": {"format": "float"}},
                    "help": fct["desc"],
                    "function_param": fct,
                    "function": "set_integer",
                }
            elif fct["type"] == "String":
                set_conf[fct["code"]] = {
                    "args": ["new_val"],
                    "help": fct["desc"],
                    "function_param": fct,
                    "function": "set_other_types",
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

        for st in self.tuya_spec_status:
            if st["code"] == "cur_power":
                set_conf["reset_energy"] = {}
                break

        await self.set_set_config(set_conf)

    async def set_reset_energy(self, hash, params):
        self.last_energy_ts = time.time()
        self.last_energy_value = 0
        await fhem.readingsSingleUpdateIfChanged(self.hash, "energy", 0, 1)

    async def set_create_device(self, hash, params):
        # name_deviceid from the set options, or only the device id (dialog)
        nameid = params["name"]
        for dev in self.create_device_list:
            if nameid in (dev["device_id"], dev["name_esc"] + "_" + dev["device_id"]):
                devname = f"tuya_local_{dev['device_id']}"
                ret = await fhem.CommandDefine(
                    self.hash,
                    (
                        f"{devname} fhempy tuya "
                        f"{dev['productid']} {dev['device_id']} {dev['ip']} "
                        f"{dev['version']} "
                        f"{self.tt_key} {self.tt_secret}"
                    ),
                )
                if ret:
                    return ret
                await fhem.CommandAttr(self.hash, f"{devname} alias {dev['name']}")
                await fhem.CommandAttr(
                    self.hash,
                    f"{devname} localkey {dev['local_key']}",
                )
                return None
        return f"Device {nameid} not found, please run scan_devices first"

    async def set_boolean(self, hash, params):
        switch_id = params["function_param"]["id"]
        onoff = False
        if "onoff" in params:
            if params["onoff"] == "on":
                onoff = True
        else:
            if params["cmd"] == "on":
                onoff = True
        self.send_dp(switch_id, onoff)

    async def set_integer(self, hash, params):
        index = params["function_param"]["id"]
        if "translation" in params["function_param"]["values"]:
            for val in params["function_param"]["values"]["translation"].keys():
                if (
                    params["function_param"]["values"]["translation"][val]
                    == params["new_val"]
                ):
                    new_val = val
        else:
            if self.tt_productid == "IAYz2WK1th0cMLmL":
                if params["function_param"]["code"] == "temp_set":
                    params["new_val"] *= 0.2
            new_val = int(
                params["new_val"] * (10 ** params["function_param"]["values"]["scale"])
            )
        self.send_dp(index, new_val)

    async def set_other_types(self, hash, params):
        index = params["function_param"]["id"]
        if "translation" in params["function_param"]["values"]:
            for val in params["function_param"]["values"]["translation"].keys():
                if (
                    params["function_param"]["values"]["translation"][val]
                    == params["new_val"]
                ):
                    params["new_val"] = val
        new_val = params["new_val"]
        self.send_dp(index, new_val)

    async def set_colour_data(self, hash, params):
        index = params["function_param"]["id"]
        rgb = self.fhemrgb2rgb(params["new_val"])
        hexvalue = tt.BulbDevice._rgb_to_hexvalue(rgb["r"], rgb["g"], rgb["b"], "A")
        await self.change_to_colour_mode()
        self.send_dp(index, hexvalue)

    async def set_colour_data_v2(self, hash, params):
        index = params["function_param"]["id"]
        rgb = self.fhemrgb2rgb(params["new_val"])
        hexvalue = tt.BulbDevice._rgb_to_hexvalue(rgb["r"], rgb["g"], rgb["b"], "B")
        await self.change_to_colour_mode()
        self.send_dp(index, hexvalue)

    async def change_to_colour_mode(self):
        if "work_mode" in self._conf_set:
            self.send_dp(self._conf_set["work_mode"]["function_param"]["id"], "colour")

    def send_dp(self, index, value):
        # commands are queued and sent by the monitor thread
        if self._monitor is None:
            self.logger.warning(f"Device not connected, can't set dp {index}")
            return
        self._monitor.command(self._tt_device, "set_value", index, value)

    def fhemrgb2rgb(self, rgb):
        red = int(rgb[0:2], base=16)
        green = int(rgb[2:4], base=16)
        blue = int(rgb[4:6], base=16)
        return {
            "r": red,
            "g": green,
            "b": blue,
        }

    # check if tuya_spec_functions and tuya_spec_status attr is set?
    async def check_tuya_attributes(self):
        self.tuya_spec_functions = await fhem.AttrVal(
            self.hash["NAME"], "tuya_spec_functions", "[]"
        )
        self.tuya_spec_status = await fhem.AttrVal(
            self.hash["NAME"], "tuya_spec_status", "[]"
        )
        self.tuya_spec_functions = self._parse_spec(
            "tuya_spec_functions", self.tuya_spec_functions
        )
        self.tuya_spec_status = self._parse_spec(
            "tuya_spec_status", self.tuya_spec_status
        )

        self._convert_values_to_json()

    def _parse_spec(self, attr, value):
        """List of the attribute value, [] if it is empty (e.g. FHEM answered
        nothing because the connection was closing) or invalid: the
        specification is then taken from the cloud again."""
        if not str(value).strip():
            return []
        try:
            spec = ast.literal_eval(str(value))
        except (ValueError, SyntaxError, MemoryError, RecursionError):
            self.logger.warning(f"Attribute {attr} is invalid, ignored")
            return []
        if not isinstance(spec, list):
            self.logger.warning(f"Attribute {attr} is no list, ignored")
            return []
        return spec

    def _convert_values_to_json(self):
        for spec in self.tuya_spec_functions + self.tuya_spec_status:
            if spec["values"] == "":
                spec["values"] = "{}"
            if isinstance(spec["values"], str):
                spec["values"] = json.loads(spec["values"])

    # get functions/status from tuya
    async def get_tuya_dev_specification(self):
        # Get specification
        resp = await utils.run_blocking(
            functools.partial(self.tuya_cloud.getdps, self.tt_did)
        )
        self.logger.debug(f"getdps: {resp}")
        return self._cloud_result(resp, "getdps")

    def _cloud_result(self, resp, call):
        # tinytuya returns {"Error": ...} or the Tuya response with success=False
        # and msg instead of raising
        if isinstance(resp, dict) and "result" in resp:
            return resp["result"]
        if isinstance(resp, dict):
            error = resp.get("msg") or resp.get("Error") or "unknown error"
            code = resp.get("code") or resp.get("Err")
            if code:
                error = f"{error} (code {code})"
        else:
            error = str(resp)
        raise TuyaCloudError(f"Tuya cloud request {call} failed: {error}")

    async def get_tuya_dev_info(self):
        resp = await utils.run_blocking(
            functools.partial(self.tuya_cloud.getdevices, True)
        )
        if "Error" in resp:
            self.logger.error(f"getdevices: {resp}")
            return {}

        # the response contains the local keys, don't log it
        self.logger.debug(f"getdevices: {len(resp.get('result', []))} devices")
        for dev in resp["result"]:
            if dev["id"] == self.tt_did:
                return dev
        return {}

    async def get_tuya_dev_description(self):
        # Get function description
        response_dict = await utils.run_blocking(
            functools.partial(self.tuya_cloud.getfunctions, self.tt_did)
        )
        self.logger.debug(f"getfunctions: {response_dict}")
        fct_desc = self._cloud_result(response_dict, "getfunctions")["functions"]
        fct_code_desc = {}
        for fct in fct_desc:
            fct_code_desc[fct["code"]] = fct["desc"]
        return fct_code_desc

    async def async_status_updated(self, status):
        async with self.update_lock:
            await self.update_readings(status)

    async def _add_desc_to_spec(self, spec_fcts, desc):
        for spec in spec_fcts:
            if spec["code"] in desc:
                spec["desc"] = desc[spec["code"]]
        return spec_fcts

    async def retrieve_tuya_specs(self):
        # retrieve cloud codes
        spec = await self.get_tuya_dev_specification()
        self.tuya_spec_functions = spec["functions"]
        self.tuya_spec_status = spec["status"]
        self._convert_values_to_json()
        desc = await self.get_tuya_dev_description()
        self.tuya_spec_functions = await self._add_desc_to_spec(
            self.tuya_spec_functions, desc
        )
        await fhem.CommandAttr(
            self.hash,
            (
                f"{self.hash['NAME']} tuya_spec_functions "
                f"{str(self.tuya_spec_functions)}"
            ),
        )
        await fhem.CommandAttr(
            self.hash,
            f"{self.hash['NAME']} tuya_spec_status {str(self.tuya_spec_status)}",
        )

    async def _create_cloudmapping_dev(self):
        await fhem.readingsSingleUpdate(self.hash, "state", "Initializing...", 1)
        # check if attributes are set
        await self.check_tuya_attributes()
        if len(self.tuya_spec_functions) == 0 and len(self.tuya_spec_status) == 0:
            # the cloud is only needed once to get the specification
            await self.setup_cloud()
            await self.retrieve_tuya_specs()
            info = await self.get_tuya_dev_info()
            await self.update_info_readings(info)
        else:
            self.info_dict = {
                "category": await fhem.ReadingsVal(self.hash["NAME"], "category", "")
            }

        status = await self.setup_connection()

        await self.prepare_attributes(status)
        await self.update_readings(status, set_ready=True)

    async def prepare_attributes(self, status):
        options = []
        dps = {}
        for opt in self.tuya_spec_status:
            options.append(opt["code"])
            dps[f"dp_{int(opt['dp_id']):02d}"] = ""

        for dp in list(status):
            dps[f"dp_{int(dp):02d}"] = ""

        attr_conf = {}
        for dp in list(dps):
            attr_conf[dp] = {
                "function": "set_attr_dp",
                "default": "",
                "options": ",".join(options),
            }
        self.attr_config.update(attr_conf)
        await self.set_attr_config(self.attr_config)
        await utils.handle_define_attr(self.attr_config, self, self.hash)

        # if spec contains dp_id
        for spec in self.tuya_spec_status + self.tuya_spec_functions:
            if "dp_id" in spec:
                dp = spec["dp_id"]
                code = spec["code"]
                val = await fhem.AttrVal(self.hash["NAME"], f"dp_{int(dp):02d}", "")
                if val == "":
                    if f"dp_{int(dp):02d}" in self.attr_config:
                        await fhem.CommandAttr(
                            self.hash,
                            f"{self.hash['NAME']} dp_{int(dp):02d} {code}",
                        )
                    else:
                        self.logger.warning(
                            f"dp_{int(dp):02d} in spec but not found locally."
                            " This should be reported to TuYa"
                        )
        await self.set_attr_dp(self.hash)

    def _open_device(self):
        # blocking: connect, detect available dps and read the current status
        device = tt.Device(
            self.tt_did,
            self.tt_ip,
            self.tt_localkey,
            version=self.tt_version,
            persist=True,
            connection_timeout=5,
            connection_retry_limit=2,
            connection_retry_delay=1,
        )
        try:
            dps = device.detect_available_dps()
            status = device.status()
            if not isinstance(status, dict) or "dps" not in status:
                raise ConnectionError(f"Failed to read status: {status}")
            if device.socket is None:
                raise ConnectionError("Connection closed after reading status")
        except Exception:
            device.close()
            raise
        available = dict.fromkeys(dps)
        available.update(status["dps"])
        return device, available

    async def setup_connection(self):
        """Connect to the device and start monitoring it.

        Returns the current status of all available dps. The connection
        stays open and the device pushes every status change, which is
        received by the tinytuya Monitor. The Monitor sends heartbeats and
        reconnects automatically.
        """
        self._loop = asyncio.get_running_loop()
        state_set = False
        try:
            while True:
                try:
                    device, status = await utils.run_blocking(
                        functools.partial(self._open_device)
                    )
                    self._errors.success("connect")
                    self._stop_watching()
                    break
                except Exception:
                    if not state_set:
                        await fhem.readingsSingleUpdateIfChanged(
                            self.hash, "online", "0", 1
                        )
                        state_set = True
                    # device offline: logged once, then only rare summaries
                    self._errors.failed(
                        "Failed to connect to device, retrying in the background",
                        key="connect",
                    )
                    # reconnect when the device broadcasts again, otherwise back
                    # off from 5s up to 15 minutes
                    await self._watch_broadcasts()
                    await self._errors.wait(5, key="connect")
        except asyncio.CancelledError:
            self._stop_watching()
            raise

        monitor = tt.Monitor(
            on_status=self._monitor_status,
            on_connect=self._monitor_connect,
            on_disconnect=self._monitor_disconnect,
            auto_reconnect=True,
            reconnect_backoff=5.0,
        )
        self._tt_device = device
        self._monitor = monitor
        self._connected = True
        # socket is already open, add() doesn't block
        handle = monitor.add(device)
        if isinstance(handle, (str, dict)):
            self._tt_device = None
            self._monitor = None
            device.close()
            raise ConnectionError(f"Failed to monitor device: {handle}")
        monitor.start()
        # numeric dps (power, current, voltage, ...) are often only sent on
        # request, dps without a value yet might be such measurements too
        self._update_dps = [
            int(dp)
            for dp, value in status.items()
            if value is None
            or (isinstance(value, (int, float)) and not isinstance(value, bool))
        ]
        self._start_update_dps_loop()
        return status

    def _start_update_dps_loop(self):
        if self._update_dps_task is not None and not self._update_dps_task.done():
            self.cancel_async_task(self._update_dps_task)
        self._update_dps_task = None
        if self._monitor is None or not self._update_dps:
            return
        if self._attr_update_interval > 0:
            self._update_dps_task = self.create_async_task(self._update_dps_loop())

    async def _update_dps_loop(self):
        loop = asyncio.get_running_loop()
        interval = self._attr_update_interval
        # not all devices at the same time
        slot = poll_schedule.acquire()
        try:
            due = poll_schedule.next_time(slot, interval, loop.time())
            while True:
                await asyncio.sleep(due - loop.time())
                due += interval
                if due <= loop.time():
                    # fhempy was busy or the system asleep
                    due = poll_schedule.next_time(slot, interval, loop.time())
                monitor = self._monitor
                device = self._tt_device
                if monitor is None or device is None:
                    return
                if not self._connected:
                    # the monitor would drop the command and log a warning
                    continue
                # changed values are pushed by the device and handled by the
                # monitor
                monitor.command(device, "updatedps", self._update_dps)
        finally:
            poll_schedule.release(slot)

    async def set_attr_update_interval(self, hash):
        self._start_update_dps_loop()

    async def _watch_broadcasts(self):
        if self._watching:
            return
        self._watching = True
        await broadcast.listener().watch(self.tt_did, self._device_broadcast)

    def _stop_watching(self):
        if not self._watching:
            return
        self._watching = False
        broadcast.listener().unwatch(self.tt_did, self._device_broadcast)

    def _device_broadcast(self, ip):
        """The device is back on the network (maybe with a new IP)."""
        if ip and ip != self.tt_ip:
            self.logger.info(
                f"Device announces IP {ip} instead of {self.tt_ip}, using it"
            )
            self.tt_ip = ip
        if self._errors.is_failing("connect"):
            self.logger.debug("Device broadcasts again, connecting")
            self._errors.retry_now()

    async def close_connection(self):
        self._stop_watching()
        if self._update_dps_task is not None:
            self.cancel_async_task(self._update_dps_task)
            self._update_dps_task = None
        monitor = self._monitor
        self._monitor = None
        self._tt_device = None
        if monitor is not None:
            await utils.run_blocking(functools.partial(monitor.stop))

    def _schedule(self, coro):
        # called from the monitor thread
        if self._loop is None or self._loop.is_closed():
            coro.close()
            return
        asyncio.run_coroutine_threadsafe(coro, self._loop)

    def _monitor_status(self, device, result):
        if not isinstance(result, dict) or "dps" not in result:
            self.logger.debug(f"Ignore message from device: {result}")
            return
        self._schedule(self.async_status_updated(result))

    def _monitor_connect(self, device, error):
        monitor = self._monitor
        if monitor is None:
            return
        self._connected = True
        # status changes while offline are not pushed, request the full status
        monitor.command(device, "status")
        self._call_in_loop(self._errors.success, "connection")
        self._schedule(fhem.readingsSingleUpdateIfChanged(self.hash, "online", "1", 1))

    def _monitor_disconnect(self, device, error):
        self._connected = False
        # the monitor reconnects itself: one line when the connection is lost,
        # one line when it's back (from _monitor_connect)
        self._call_in_loop(
            functools.partial(
                self._errors.failed,
                f"Connection to device lost ({error}), reconnecting",
                key="connection",
                exc=None,
            )
        )
        self._schedule(fhem.readingsSingleUpdateIfChanged(self.hash, "online", "0", 1))

    def _call_in_loop(self, function, *args):
        # called from the monitor thread
        if self._loop is None or self._loop.is_closed():
            return
        self._loop.call_soon_threadsafe(function, *args)

    async def create_device(self):
        try:
            if self.tt_key != "" and self.tt_secret != "":
                await self._create_cloudmapping_dev()
            elif self.tt_type in mappings.knownSchemas:
                await self._create_mapping_dev()
            else:
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "state", "Please use API_KEY and API_SECRET", 1
                )
        except TuyaCloudError as exc:
            self.logger.error(f"Failed create_device: {exc}")
            await fhem.readingsSingleUpdateIfChanged(self.hash, "state", str(exc), 1)
        except Exception:
            self.logger.exception("Failed create_device")

    def convert(self, value, schema):
        if schema["type"] == "Integer":
            values = schema["values"]
            if self.tt_productid == "IAYz2WK1th0cMLmL":
                if schema["code"] == "cur_voltage":
                    value /= 0.2
                elif schema["code"] == "upper_temp":
                    value /= 10
                elif schema["code"] == "temp_set":
                    value /= 0.2
            elif self.tt_productid in ["wifvoilfrqeo6hvu", "37mnhia3pojleqfh"]:
                if schema["code"] == "cur_voltage":
                    value /= 10
                elif schema["code"] == "cur_power":
                    value /= 10
            return value / (10 ** values["scale"])
        elif schema["type"] == "Boolean":
            if value is True:
                return "on"
            return "off"
        elif schema["type"] == "Enum":
            if "translation" in schema["values"]:
                if str(value) in schema["values"]["translation"]:
                    return schema["values"]["translation"][value]
        return value

    def alpha_to_dec(self, s):
        o = ord(s)
        if o >= ord("A") and o <= ord("Z"):
            return o - ord("A")
        if o >= ord("a") and o <= ord("z"):
            return o - ord("a") + 26
        if o >= ord("0") and o <= ord("9"):
            return o - ord("0") + 26 + 26
        if o == ord("/"):
            return 63
        return o

    def string_to_hexarr(self, s):
        resarr = []
        alphaarr = []
        for x in s:
            alphaarr.append(self.alpha_to_dec(x))
        x = 0
        while x < len(alphaarr):
            resarr.append(alphaarr[x] >> 2)
            resarr.append((alphaarr[x] & 0x03) << 2 | ((alphaarr[x + 1] & 0x30) >> 4))
            resarr.append(alphaarr[x + 1] & 0x0F)
            x += 2
        return resarr

    def convert_json(self, value, schema):
        flat_json = {}
        if "category" in self.info_dict and self.info_dict["category"] == "zndb":
            if schema["dp_id"] == 6:
                hexarr = self.string_to_hexarr(value)
                if len(hexarr) > 15:
                    flat_json["voltage"] = (
                        hexarr[1] << 8 | hexarr[2] << 4 | hexarr[3]
                    ) / 10
                    flat_json["current"] = (
                        hexarr[7] << 8 | hexarr[8] << 4 | hexarr[9]
                    ) / 1000
                    flat_json["power"] = hexarr[13] << 8 | hexarr[14] << 4 | hexarr[15]
        return flat_json

    async def update_info_readings(self, info_dict):
        self.info_dict = info_dict
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for reading in info_dict:
                if reading == "status":
                    continue
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, reading, info_dict[reading]
                )
        except Exception:
            self.logger.exception("Failed to update info readings")
        await fhem.readingsEndUpdate(self.hash, 1)

    async def update_readings(self, status, set_ready=False):
        if "dps" in status:
            status = status["dps"]
        state_set = not set_ready
        await fhem.readingsBeginUpdate(self.hash)
        try:
            stateused = False
            for dp in status:
                if status[dp] is None:
                    # dp detected, but no value reported yet
                    continue
                found = False
                for st in self.tuya_spec_status:
                    if "dp_id" in st and st["dp_id"] == int(dp):
                        found = True
                        reading = st["code"]
                        if st["code"] == self.master_switch:
                            reading = "state"
                            stateused = True
                        self.logger.debug(
                            f"handle type {st['type']} for dp_id "
                            f"{st['dp_id']} with value {status[dp]}"
                        )
                        if st["type"] == "Json":
                            if st["code"] in ["colour_data", "colour_data_v2"]:
                                await self.update_readings_colour(
                                    st["code"], status[dp]
                                )
                            else:
                                flat_json = self.convert_json(status[dp], st)
                                for name in flat_json:
                                    await fhem.readingsBulkUpdateIfChanged(
                                        self.hash,
                                        reading + "_" + name,
                                        flat_json[name],
                                    )
                        else:
                            if reading == "state":
                                state_set = True
                            if reading == "cur_power" and status[dp] > 0:
                                cur_power = self.convert(status[dp], st)

                                if (
                                    self.last_energy_ts is not None
                                    and self.last_energy_value > 0
                                ):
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
                                reading,
                                self.convert(status[dp], st),
                            )
                        break

                if not found:
                    await fhem.readingsBulkUpdateIfChanged(
                        self.hash,
                        f"dp_{int(dp):02d}",
                        status[dp],
                    )
            if not stateused:
                await fhem.readingsBulkUpdateIfChanged(self.hash, "online", "1")
            if not state_set:
                await fhem.readingsBulkUpdateIfChanged(self.hash, "state", "ready")
        except Exception:
            self.logger.exception("Failed to update readings")
        await fhem.readingsEndUpdate(self.hash, 1)

    async def Undefine(self, hash):
        await super().Undefine(hash)
        await self.close_connection()

    # The following code is only for setup/scan process via tuya cloud
    async def _setup_cloud_for_scan(self):
        try:
            await self.setup_cloud()
        except TuyaCloudError as exc:
            self.logger.error(str(exc))
            await fhem.readingsSingleUpdate(self.hash, "state", str(exc), 1)
            return
        await fhem.readingsSingleUpdate(self.hash, "state", "ready", 1)

    async def set_scan_devices(self, hash, params):
        self.create_async_task(self._scan_devices())

    async def _scan_devices(self):
        try:
            await self._scan_devices_and_show()
        except Exception as e:
            self.logger.exception("Device scan failed")
            await fhem.readingsSingleUpdate(self.hash, "state", f"scan failed: {e}", 1)
            await self._show_devices_dialog(f"Scan failed: {e}")

    async def _scan_devices_and_show(self):
        if self.tuya_cloud is None:
            # the login runs in the background and is retried
            await self._show_devices_dialog(
                "Not connected to the Tuya cloud yet, see state and the log."
            )
            return
        json_data = await utils.run_blocking(
            functools.partial(self.tuya_cloud.getdevices, verbose=True)
        )
        if "Error" in json_data:
            self.logger.error(f"getdevices: {json_data}")
            await fhem.readingsSingleUpdate(self.hash, "state", f"{json_data}", 1)
            await self._show_devices_dialog(
                f"Tuya cloud: {json_data.get('Error')} {json_data.get('Payload', '')}"
            )
            return

        # Filter to only Name, ID and Key, product_id, icon
        tuyadevices = []
        for i in json_data["result"]:
            item = {}
            item["name"] = i["name"].strip()
            item["id"] = i["id"]
            item["ip"] = i["ip"]
            item["sub"] = i["sub"]
            item["key"] = i["local_key"]
            item["product_id"] = i["product_id"]
            item["icon"] = i["icon"]
            item["category"] = i.get("category", "")
            await fhem.readingsBeginUpdate(self.hash)
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, item["id"] + "_name", item["name"]
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, item["id"] + "_id", item["id"]
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, item["id"] + "_localkey", item["key"]
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, item["id"] + "_productid", item["product_id"]
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash,
                item["id"] + "_icon",
                "https://images.tuyaeu.com/" + item["icon"],
            )
            await fhem.readingsEndUpdate(self.hash, 1)
            tuyadevices.append(item)

        # Display device list
        # the device list contains the local keys, don't log it
        self.logger.debug(f"Found {len(tuyadevices)} devices")
        await fhem.readingsSingleUpdate(
            self.hash,
            "state",
            f"found {len(tuyadevices)} devices, start local scan...",
            1,
        )

        # scan local devices to get IP
        self.logger.debug("Scan local devices...")
        devices = await utils.run_blocking(
            functools.partial(tt.deviceScan, False, 20, False, False)
        )

        def getIP(d, gwid):
            for ip in d:
                if gwid == d[ip]["gwId"]:
                    return (ip, d[ip]["version"])
            return (0, 0)

        self.logger.debug("Polling local devices...")
        count_found = 0
        self.create_device_list = []
        for i in tuyadevices:
            name = i["name"]
            id = i["id"]
            ip, ver = getIP(devices, i["id"])
            local_key = i["key"]
            productid = i["product_id"]

            # do not create device if no IP was discovered
            if ver == 0 and i["sub"] is True:
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, f"{id}_ip", "offline", 1
                )
                continue

            if ver == 0:
                # device not discovered
                ip = "offline"
                ver = "3.3"
            else:
                count_found += 1

            await fhem.readingsSingleUpdateIfChanged(self.hash, f"{id}_ip", ip, 1)
            await fhem.readingsSingleUpdateIfChanged(
                self.hash, f"{id}_version", str(ver), 1
            )

            # create FHEM device
            self.create_device_list.append(
                {
                    "name": name,
                    "name_esc": name.replace(" ", "_"),
                    "device_id": id,
                    "productid": productid,
                    "ip": ip,
                    "local_key": local_key,
                    "version": ver,
                    "icon": i["icon"],
                    "category": i.get("category", ""),
                }
            )

        # devices which can be created from setup
        set_conf = {"scan_devices": {}}
        set_conf["create_device"] = {"args": ["name"], "options": ""}
        options = []
        for dev in self.create_device_list:
            options.append(dev["name_esc"] + "_" + dev["device_id"])
        set_conf["create_device"]["options"] = ",".join(options)
        await self.set_set_config(set_conf)

        await fhem.readingsSingleUpdate(
            self.hash,
            "state",
            f"{count_found} devices found locally",
            1,
        )
        await self._show_devices_dialog()

    def _dialog_devices(self):
        # no local keys, the dialog creates devices via set create_device
        return [
            {
                "id": dev["device_id"],
                "name": dev["name"],
                "ip": dev["ip"],
                "version": str(dev["version"]),
                "icon": (
                    "https://images.tuyaeu.com/" + dev["icon"]
                    if dev.get("icon")
                    else ""
                ),
                "category": dev.get("category", ""),
                "online": dev["ip"] != "offline",
            }
            for dev in self.create_device_list
        ]

    def _dialog_javascript(self, function, *args):
        # also used in a <script> tag of the detail page
        params = ",".join(
            json.dumps(arg).replace("<", generic._JS_ESCAPED_LT)
            for arg in (self.hash["NAME"], *args)
        )
        return (
            'jQuery.getScript(FW_root+"/fhempy/tuya.js",'
            f"function(){{{function}({params})}})"
        )

    async def _show_devices_dialog(self, error=None):
        # opens the dialog in the browsers showing the detail page of this device
        javascript = self._dialog_javascript(
            "fhempyTuyaDevices", self._dialog_devices(), error
        )
        await fhem.FW_runJavascript(self.hash, javascript, self.hash["NAME"])

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        if getattr(self, "tt_type", "") != "setup":
            return detail
        return self._setup_html() + str(detail)

    def _setup_html(self):
        button = (
            '<a href="#" onclick="{js};return false;" style="display:inline-block;'
            "margin:0 10px 10px 0;padding:4px 14px;border-radius:14px;"
            'background:#4B8BBE;text-decoration:none;white-space:nowrap">'
            '<span style="color:#fff;font-weight:600">{text}</span></a>'
        )
        ret = '<div id="fhempyTuyaButtons">' + button.format(
            js=html.escape(self._dialog_javascript("fhempyTuyaScan")),
            text="&#128269; Search devices",
        )
        if self.create_device_list:
            count = len(self.create_device_list)
            ret += button.format(
                js=html.escape(
                    self._dialog_javascript(
                        "fhempyTuyaDevices", self._dialog_devices(), None
                    )
                ),
                text=f"Show found devices ({count})",
            )
        return ret + "</div>"

    async def update_readings_colour(self, code, hexcolour):
        if code == "colour_data":
            # only category dj (light) has old colour_data
            red, green, blue = tt.BulbDevice._hexvalue_to_rgb(hexcolour, "A")
        else:
            red, green, blue = tt.BulbDevice._hexvalue_to_rgb(hexcolour, "B")

        rgb_hex = f"{red:02x}{green:02x}{blue:02x}"
        await fhem.readingsBulkUpdate(
            self.hash,
            code,
            rgb_hex,
        )
