"""ESPHome devices in FHEM without MQTT.

fhempy talks to the ESP with ESPHome's native API: the ESP tells which
entities it has and pushes every change. One FHEM device per ESP, see
entities.py for the readings and set commands. The connection is shared with
esphome_ble_proxy and infrared (core/esphome_api).
"""

import asyncio
import html
import json
import re

from aioesphomeapi import model

from .. import fhem, generic, utils
from ..core import esphome_api, notify
from . import entities, mqtt_switch

USAGE = "Usage: define <name> fhempy esphome_device <host>[:port] [encryption_key]"
# the states of all entities arrive one by one, collect them for one update
COLLECT_TIME = 0.05
LOG_LEVELS = ("none", "error", "warn", "info", "debug", "verbose")
LOG_CONTROL = re.compile(r"\x1b\[[0-9;]*m")
# readings and commands of the module, entities can't use these names
RESERVED = (
    "state",
    "name",
    "model",
    "address",
    "mac",
    "project",
    "esphome_version",
    "deep_sleep",
    "connection",
    "connection_error",
    "lastError",
    "event",
    "event_data",
    "action_result",
    "replace_mqtt_device",
)
ARRAYS = {
    model.UserServiceArgType.BOOL_ARRAY: model.UserServiceArgType.BOOL,
    model.UserServiceArgType.INT_ARRAY: model.UserServiceArgType.INT,
    model.UserServiceArgType.FLOAT_ARRAY: model.UserServiceArgType.FLOAT,
    model.UserServiceArgType.STRING_ARRAY: model.UserServiceArgType.STRING,
}

# optional arguments of an action without default value
DEFAULTS = {
    model.UserServiceArgType.BOOL: "off",
    model.UserServiceArgType.INT: "0",
    model.UserServiceArgType.FLOAT: "0",
}


def action_value(arg_type, text):
    """argument of an ESPHome action from the text of the set command"""
    if arg_type in ARRAYS:
        parts = [part.strip() for part in str(text).split(",") if part.strip()]
        return [action_value(ARRAYS[arg_type], part) for part in parts]
    if arg_type == model.UserServiceArgType.BOOL:
        return entities.to_bool(text)
    if arg_type == model.UserServiceArgType.INT:
        try:
            return int(str(text), 0)
        except ValueError:
            raise entities.CommandError(f"{text} is no whole number") from None
    if arg_type == model.UserServiceArgType.FLOAT:
        return entities.to_number(text)
    return str(text)


class esphome_device(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)
        self._esp = None
        self._device = entities.Device([])
        self._deep_sleep = False
        # [{reading: value}, {readings which always trigger}] in order
        self._pending = []
        self._flush_task = None
        self._unsubscribe_logs = None
        self._mqtt_device = ""
        self._offered_update = {}

    @staticmethod
    def validate_define(args, argsh):
        return None if esphome_api.valid_define(args, argsh) else USAGE

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        error = self.validate_define(args, argsh)
        if error:
            return error
        await super().Define(hash, args, argsh)
        self._errors.track_connection(self.hash)
        await self.set_attr_config(
            {
                "esp_log": {
                    "default": "none",
                    "options": ",".join(LOG_LEVELS),
                    "help": "Writes the log of the ESP to the fhempy log, up to "
                    "this level.",
                }
            }
        )
        self._host, self._port = esphome_api.parse_host(args[3])
        self._key = esphome_api.encryption_key(args, argsh)
        name = self.hash["NAME"]
        self._deep_sleep = await fhem.ReadingsVal(name, "deep_sleep", "") == "yes"
        if await fhem.ReadingsVal(name, "state", "") == "":
            await fhem.readingsSingleUpdate(self.hash, "state", "connecting", 1)
        if self.undefined:
            return None
        self._esp = esphome_api.subscribe(
            self.logger,
            self._host,
            self._port,
            self._key,
            on_connect=self._on_connect,
            on_disconnect=self._on_disconnect,
            on_connect_error=self._on_connect_error,
        )
        return None

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stop_logs()
        esp, self._esp = self._esp, None
        if esp is not None:
            await esp.close()
        await super().Undefine(hash)

    @property
    def _session(self):
        return self._esp.session if self._esp is not None else None

    # --- connection -------------------------------------------------------------

    async def _on_connect(self, session):
        info = session.info
        self._deep_sleep = info.has_deep_sleep
        self._device = entities.Device(
            entities.build(
                session.entities, info.devices, RESERVED, session.client.api_version
            )
        )
        await self._write_info(info)
        await self._update_sets(session)
        await fhem.setDefaultAttrs(self.hash, self._device.attributes())
        if self._esp is None or self._esp.session is not session:
            return
        session.client.subscribe_states(self._on_state)
        session.client.subscribe_service_calls(self._on_service_call)
        self._start_logs(session)
        self._errors.success()
        await self._show_connection("connected")
        self.create_async_task(self._find_mqtt_device(info))

    async def _write_info(self, info):
        readings = {
            "name": info.friendly_name or info.name,
            # name in the network, autodiscovery finds the device with it
            "address": f"{info.name}.local",
            "mac": info.mac_address,
            "model": info.model,
            "esphome_version": info.esphome_version,
            "deep_sleep": "yes" if info.has_deep_sleep else "no",
        }
        if info.project_name:
            readings["project"] = f"{info.project_name} {info.project_version}".strip()
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for name, value in readings.items():
                await fhem.readingsBulkUpdateIfChanged(self.hash, name, value)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def _show_connection(self, text):
        """state shows the connection if the ESP has no main function (the
        reading connection always shows it)"""
        current = await fhem.ReadingsVal(self.hash["NAME"], "state", "")
        if not self._device.has_state or current in (
            "",
            "connecting",
            "disconnected",
            "encryption key required",
            "wrong encryption key",
        ):
            await fhem.readingsSingleUpdateIfChanged(self.hash, "state", text, 1)

    async def _on_disconnect(self, expected_disconnect):
        self._unsubscribe_logs = None
        if self._deep_sleep:
            # it sleeps, not a problem
            return
        self._errors.failed(f"{self._host} disconnected", expected=True)
        await self._show_connection("disconnected")

    async def _on_connect_error(self, exc):
        text = esphome_api.error_state(exc)
        if text != "disconnected":
            # the user has to do something
            await fhem.readingsSingleUpdateIfChanged(self.hash, "state", text, 1)
        elif self._deep_sleep:
            return
        else:
            await self._show_connection(text)
        self._errors.failed(
            f"Connection to {self._host} failed", exc=exc, traceback=False
        )

    # --- states -----------------------------------------------------------------

    def _on_state(self, state):
        entity = self._device.find(state)
        # deleted, but another module still uses the connection
        if entity is None or self.undefined:
            return
        try:
            readings = self._device.readings(state)
        except Exception:
            self.logger.exception(f"Failed to read the state of {entity.name}")
            return
        always = isinstance(entity, entities.Event)
        self._write(readings, always)
        if isinstance(entity, entities.Update):
            self.create_async_task(self._offer_update(entity, state))

    def _write(self, readings, always=False):
        """Writes readings soon, together with others which arrive now.
        always: an event even without a change, e.g. a button press"""
        last = self._pending[-1] if self._pending else None
        if last is None or last[0].keys() & readings.keys():
            # on and off right after each other are two events
            last = [{}, set()]
            self._pending.append(last)
        last[0].update(readings)
        if always:
            last[1].update(readings)
        if self._flush_task is None or self._flush_task.done():
            self._flush_task = self.create_async_task(self._flush())

    async def _flush(self):
        await asyncio.sleep(COLLECT_TIME)
        while self._pending:
            readings, always = self._pending.pop(0)
            await fhem.readingsBeginUpdate(self.hash)
            try:
                for name, value in readings.items():
                    if name in always:
                        await fhem.readingsBulkUpdate(self.hash, name, value)
                    else:
                        await fhem.readingsBulkUpdateIfChanged(self.hash, name, value)
            finally:
                await fhem.readingsEndUpdate(self.hash, 1)

    def _on_service_call(self, call):
        """homeassistant.event of the YAML: an event in FHEM. Actions of Home
        Assistant aren't known here."""
        if self.undefined:
            return
        if not call.is_event:
            self.logger.debug(f"Ignored Home Assistant action {call.service}")
            return
        data = json.dumps(dict(call.data), ensure_ascii=False)
        self._write({"event": call.service, "event_data": data}, always=True)

    # --- firmware updates ---------------------------------------------------------

    async def _offer_update(self, entity, state):
        latest = state.latest_version
        available = (
            not state.missing_state
            and not state.in_progress
            and latest
            and latest != state.current_version
        )
        offered = latest if available else ""
        if self._offered_update.get(entity.name) == offered:
            return
        self._offered_update[entity.name] = offered
        key = f"update_{entity.name}"
        if not available:
            await notify.withdraw(self.hash, key)
            return
        name = self.hash["NAME"]
        title = self._session.info.friendly_name if self._session else ""
        title = title or name
        await notify.publish(
            self.hash,
            key,
            {
                "DE": f"Neue Firmware {latest} für {title}",
                "EN": f"New firmware {latest} for {title}",
            },
            message={
                "DE": f"Installiert ist {state.current_version}.",
                "EN": f"Installed: {state.current_version}.",
            },
            details=state.release_summary,
            url=state.release_url,
            revision=latest,
            actions=[
                notify.action(
                    {"DE": "Jetzt aktualisieren", "EN": "Update now"},
                    f"set {name} {entity.name}_install",
                )
            ],
        )

    # --- log of the ESP -------------------------------------------------------------

    def _start_logs(self, session):
        self._stop_logs()
        if self._attr_esp_log not in LOG_LEVELS[1:]:
            return
        level = model.LogLevel[f"LOG_LEVEL_{self._attr_esp_log.upper()}"]
        self._unsubscribe_logs = session.client.subscribe_logs(
            self._on_log, log_level=level
        )

    def _stop_logs(self):
        unsubscribe, self._unsubscribe_logs = self._unsubscribe_logs, None
        session = self._session
        if unsubscribe is None or session is None:
            return
        try:
            unsubscribe()
            # the ESP sends its log until it is told to stop
            session.client.subscribe_logs(
                lambda _: None, log_level=model.LogLevel.LOG_LEVEL_NONE
            )()
        except Exception:
            self.logger.debug("Failed to stop the log of the ESP", exc_info=True)

    def _on_log(self, message):
        text = message.message
        if isinstance(text, bytes):
            text = text.decode("utf-8", "replace")
        text = LOG_CONTROL.sub("", text).strip()
        if message.level <= model.LogLevel.LOG_LEVEL_ERROR:
            self.logger.error(text)
        elif message.level == model.LogLevel.LOG_LEVEL_WARN:
            self.logger.warning(text)
        else:
            self.logger.info(text)

    async def set_attr_esp_log(self, hash):
        if self._session is not None:
            self._start_logs(self._session)

    # --- set commands -----------------------------------------------------------------

    async def _update_sets(self, session):
        conf = {}
        for entity in self._device.entities:
            for command, (action, widget) in entity.sets().items():
                conf[command] = self._entity_command(entity, action, widget)
        for service in session.services:
            self._add_action(conf, service)
        if self._mqtt_device:
            conf["replace_mqtt_device"] = {
                "args": ["device"],
                "options": self._mqtt_device,
                "help": "Deletes the MQTT device of this ESP and gives its name, "
                "alias, room and group to this device.",
            }
        await self.set_set_config(conf)

    @staticmethod
    def _entity_command(entity, action, widget):
        conf = {
            "function": "set_entity",
            "function_param": (entity, action),
            "help": html.escape(entity.info.name or "Main function of the ESP"),
        }
        if widget is not None:
            conf["args"] = ["value"]
            conf["options"] = widget
            # texts, passwords and codes may contain spaces or be empty
            conf["text"] = True
            conf["params"] = {"value": {"optional": True}}
        return conf

    @staticmethod
    def _add_action(conf, service):
        """action (api: actions:) of the YAML"""
        name = entities.clean_name(service.name)
        if name in conf or name in RESERVED:
            name = f"action_{name}"
        names = [arg.name for arg in service.args]
        texts = [arg.type == model.UserServiceArgType.STRING for arg in service.args]
        conf[name] = {
            "function": "set_action",
            "function_param": service,
            "params": {
                arg.name: (
                    {"default": arg.default_value or DEFAULTS.get(arg.type, "")}
                    if arg.optional
                    else {"format": "str"}
                )
                for arg in service.args
            },
            "help": html.escape(
                service.description or f"Action {service.name} of the ESPHome YAML"
            )
            + (f"<br>Arguments: {html.escape(', '.join(names))}" if names else ""),
        }
        if names:
            conf[name]["args"] = names
            conf[name]["argsh"] = names
            conf[name]["text"] = texts[-1]

    # FHEM FUNCTION
    async def Set(self, hash, args, argsh):
        if (
            len(args) > 1
            and args[1] != "?"
            and args[1] not in self._conf_set
            and self._session is None
        ):
            return f"{hash['NAME']} is not connected to the ESP"
        return await super().Set(hash, args, argsh)

    async def set_entity(self, hash, params):
        entity, action = params["function_param"]
        session = self._session
        if session is None:
            return f"{hash['NAME']} is not connected to the ESP"
        value = params.get("value")
        try:
            if value is None and self._needs_value(entity, params["cmd"]):
                return f"Usage: set {hash['NAME']} {params['cmd']} <value>"
            entity.send(session.client, action, value)
        except entities.CommandError as exc:
            return str(exc)
        except Exception as exc:
            self.logger.debug(f"set {params['cmd']} failed", exc_info=True)
            return f"The ESP didn't take the command: {utils.describe_exception(exc)}"
        return ""

    @staticmethod
    def _needs_value(entity, command):
        # the code of a lock or alarm and a text may be empty
        return entity.sets()[command][1] is not None and not isinstance(
            entity, (entities.Lock, entities.Alarm, entities.Text)
        )

    async def set_action(self, hash, params):
        service = params["function_param"]
        session = self._session
        if session is None:
            return f"{hash['NAME']} is not connected to the ESP"
        try:
            data = {
                arg.name: action_value(arg.type, params[arg.name])
                for arg in service.args
            }
        except entities.CommandError as exc:
            return str(exc)
        responds = model.SupportsResponseType
        if service.supports_response in (None, responds.NONE):
            try:
                await session.client.execute_service(service, data)
            except Exception as exc:
                return (
                    f"The ESP didn't take the action: {utils.describe_exception(exc)}"
                )
            return ""
        # FHEM mustn't wait for the answer
        self.create_async_task(self._run_action(session, service, data))
        return ""

    async def _run_action(self, session, service, data):
        with_data = service.supports_response != model.SupportsResponseType.STATUS
        try:
            response = await session.client.execute_service(
                service, data, return_response=with_data
            )
        except Exception as exc:
            result = f"{service.name} failed: {utils.describe_exception(exc)}"
        else:
            if response is None or not response.success:
                error = response.error_message if response is not None else ""
                result = f"{service.name} failed: {error or 'no answer'}"
            else:
                result = response.response_data.decode("utf-8", "replace") or "ok"
        self._write({"action_result": result}, always=True)

    # --- change from MQTT ---------------------------------------------------------------

    async def _find_mqtt_device(self, info):
        """The ESP may already be in FHEM via MQTT"""
        found = await mqtt_switch.find(self.hash, [info.name])
        device = found.get(info.name, "")
        session = self._session
        if device == self._mqtt_device or session is None:
            return
        self._mqtt_device = device
        await self._update_sets(session)

    async def set_replace_mqtt_device(self, hash, params):
        device = params.get("device", "")
        if not device or device != self._mqtt_device:
            return f"Usage: set {hash['NAME']} replace_mqtt_device {self._mqtt_device}"
        error = await mqtt_switch.replace(hash, device)
        if error:
            return error
        self._mqtt_device = ""
        if self._session is not None:
            await self._update_sets(self._session)
        return ""
