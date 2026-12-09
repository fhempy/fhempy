import asyncio
import enum
import functools
import inspect
import json
import logging
import typing

from miio.click_common import DeviceGroupMeta
from miio.exceptions import DeviceException

from .. import fhem, generic, utils


class _NoReceiveErrors(logging.Filter):
    # python-miio logs every timeout of an unreachable device as error and
    # raises an exception afterwards, the module logs the offline state once
    def filter(self, record):
        return not record.getMessage().startswith("Got error when receiving")


logging.getLogger("miio.miioprotocol").addFilter(_NoReceiveErrors())

# types of older python-miio versions, still used in existing defines
LEGACY_TYPES = {
    "vacuum": "roborockvacuum",
    "fansa1": "fan",
    "fanv2": "fan",
    "fanza1": "fan",
    "fanza3": "fan",
    "fanza4": "fan",
    "plug": "chuangmiplug",
    "plugv1": "chuangmiplug",
    "plugv3": "chuangmiplug",
    "airhumidifierca1": "airhumidifier",
    "airhumidifiercb1": "airhumidifier",
}


class miio(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._set_list = {}
        self._device = None
        self._fct_update_tasks = {}
        self._cmd_lock = asyncio.Lock()
        self._attr_update_functions = ""
        self._errors = utils.ErrorLogger(logger)

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self._errors = utils.ErrorLogger(self.logger, hash, connection=True)

        self._attr_list = {
            "update_functions": {
                "default": "status:60,info:600",
                "help": (
                    "Define command which should be executed every X seconds.<br>"
                    "info:600 executes info every 600s<br>Default: status:60,info:600"
                ),
            }
        }
        await self.set_attr_config(self._attr_list)

        self.hash = hash
        if len(args) < 6:
            return "Usage: define miiodev fhempy miio <TYPE> <IP> <TOKEN>"
        self._miio_devtype = LEGACY_TYPES.get(args[3], args[3])
        self._miio_ip = args[4]
        self._miio_token = args[5]

        self._miio_device_class = None
        for device_class in DeviceGroupMeta._device_classes:
            if device_class.get_device_group().name == self._miio_devtype:
                self._miio_device_class = device_class
                break
        if self._miio_device_class is None:
            types = sorted(
                c.get_device_group().name for c in DeviceGroupMeta._device_classes
            )
            msg = f"Device type {self._miio_devtype} not found, use one of: " + (
                ", ".join(types)
            )
            self.logger.error(msg)
            await fhem.readingsSingleUpdateIfChanged(
                hash, "state", f"unknown type {self._miio_devtype}", 1
            )
            return msg

        # DeviceGroup.commands is overwritten by click >= 8.2 (Group takes commands
        # as second positional argument), use the metaclass registry instead
        for dev_cmd in self._miio_device_class._device_group_commands.keys():
            self._set_list[dev_cmd] = {"function": "set_command", "default": None}
            fct = self._miio_device_class._device_group_commands[dev_cmd].func
            sig = inspect.signature(fct)
            self._set_list[dev_cmd]["help"] = []
            if len(list(sig.parameters)) > 1:
                self._set_list[dev_cmd]["args"] = []
                for par in sig.parameters:
                    if sig.parameters[par].name == "self":
                        continue
                    self._set_list[dev_cmd]["args"].append(sig.parameters[par].name)
                    self._set_list[dev_cmd]["help"].append(str(sig.parameters[par]))
                    if len(list(sig.parameters)) == 2:
                        # set options if there is only one parameter
                        annot = sig.parameters[par].annotation
                        if not inspect.isclass(annot):
                            self.logger.debug("Annotation is not class: " + str(annot))
                        if inspect.isclass(annot) and issubclass(annot, enum.Enum):
                            self._set_list[dev_cmd]["options"] = ",".join(
                                list(map(lambda x: x.name, annot))
                            )
                        elif inspect.isclass(annot) and issubclass(annot, bool):
                            self._set_list[dev_cmd]["options"] = "on,off"

            helptext = ""
            if (
                "help" in self._miio_device_class._device_group_commands[dev_cmd].kwargs
                and self._miio_device_class._device_group_commands[dev_cmd].kwargs[
                    "help"
                ]
                is not None
            ):
                helptext = self._miio_device_class._device_group_commands[
                    dev_cmd
                ].kwargs["help"]
            self._set_list[dev_cmd]["help"] = (
                helptext + "<br>Arguments: " + " ".join(self._set_list[dev_cmd]["help"])
            )

        await self.set_set_config(self._set_list)
        self._device = self._miio_device_class(ip=self._miio_ip, token=self._miio_token)
        await fhem.readingsSingleUpdateIfChanged(hash, "state", "active", 1)
        await self.set_attr_update_functions(self.hash)

    async def set_attr_update_functions(self, hash):
        for task in self._fct_update_tasks.copy():
            self._fct_update_tasks[task].cancel()
            del self._fct_update_tasks[task]

        if self._attr_update_functions != "":
            fct_upd_list = self._attr_update_functions.split(",")
            for fct_upd in fct_upd_list:
                try:
                    fct, sec = fct_upd.split(":")
                    sec = int(sec)
                except ValueError:
                    self.logger.error("update_functions format is FUNCTION:SECONDS")
                    continue
                self._fct_update_tasks[fct] = self.create_async_task(
                    self.fct_update_loop(fct, sec)
                )

    async def fct_update_loop(self, fct_name, sec):
        while True:
            try:
                async with self._cmd_lock:
                    await asyncio.sleep(1)
                    await self.send_command(fct_name, None, raise_exc=True)
                self._errors.success()
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "presence", "online", 1
                )
            except Exception as exc:
                # an unreachable device is logged once, not on every retry
                self._errors.failed(
                    f"Device not reachable ({fct_name}), retrying in the background",
                    exc=exc,
                    traceback=not isinstance(exc, DeviceException),
                )
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "presence", "offline", 1
                )
            # every sec seconds while it answers; while it doesn't the first
            # retry comes soon (e.g. not answering yet after startup), then
            # the retries back off up to 15 minutes. A set command which
            # reaches the device ends the wait (send_command).
            await self._errors.wait(sec)

    async def set_command(self, hash, params):
        cmd = params["cmd"]
        self.create_async_task(self.send_command(cmd, params))

    def is_number(self, string):
        try:
            float(string)
            return True
        except ValueError:
            return False

    async def send_command(self, fct_name, params, raise_exc=False):
        if params is None:
            params = {}
        fct = self._device._device_group_commands[fct_name].func
        sig = inspect.signature(fct)
        args = []
        for par_name in sig.parameters:
            if par_name == "self":
                continue
            if par_name not in params or params[par_name] is None:
                continue
            ann = sig.parameters[par_name].annotation
            if inspect.isclass(ann) and issubclass(ann, enum.Enum):
                args.append(ann[params[par_name]])
            elif inspect.isclass(ann) and issubclass(ann, bool):
                args.append(params[par_name] == "on")
            elif ann == typing.List:
                args.append(json.loads(params[par_name]))
            elif hasattr(ann, "_name") and ann._name == "Tuple":
                args.append(tuple(map(int, params[par_name].split(","))))
            elif ann == inspect.Signature.empty:
                if self.is_number(params[par_name]):
                    args.append(float(params[par_name]))
                else:
                    args.append(params[par_name])
            else:
                args.append(ann(params[par_name]))
        # call function with arguments
        call_fct = getattr(self._device, fct_name)
        try:
            reply = await utils.run_blocking(functools.partial(call_fct, *args))
            if not raise_exc and self._errors.is_failing():
                # the device answers again: the update loops don't wait for
                # their next retry
                self._errors.retry_now()
        except Exception as exc:
            if raise_exc:
                raise exc
            if isinstance(exc, DeviceException):
                # connection errors (e.g. device offline) don't need a traceback,
                # an already reported offline device isn't logged again
                if self._errors.is_failing():
                    self.logger.debug(f"Failed to call {fct_name}: {exc}")
                else:
                    self.logger.error(f"Failed to call {fct_name}: {exc}")
            else:
                self.logger.exception(f"Failed to call {fct_name}")
            return

        # handle reply
        if hasattr(reply, "__dict__"):
            await fhem.readingsBeginUpdate(self.hash)
            try:
                st = dict(
                    (x, getattr(reply, x))
                    for x in reply.__class__.__dict__
                    if isinstance(reply.__class__.__dict__[x], property)
                )
                for prop in st:
                    if prop == "raw":
                        continue
                    try:
                        for data_name in st[prop]:
                            await fhem.readingsBulkUpdate(
                                self.hash,
                                prop + "_" + data_name,
                                st[prop][data_name],
                            )
                    except Exception:
                        await fhem.readingsBulkUpdate(self.hash, prop, st[prop])
            except Exception:
                self.logger.exception("Failed to update readings")
            await fhem.readingsEndUpdate(self.hash, 1)
        else:
            if (
                reply is not None
                and isinstance(reply, str)
                and reply.lower() != "['ok']"
            ):
                await fhem.readingsSingleUpdate(self.hash, fct.__name__, reply, 1)
        if fct_name != "status":
            # wait before status request as it takes some time for the miio device
            # to change the state
            await asyncio.sleep(2)
            await self.send_command("status", None)
