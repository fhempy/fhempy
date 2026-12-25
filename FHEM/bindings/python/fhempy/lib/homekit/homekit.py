import asyncio
import json
import logging

import aiohomekit
from aiohomekit.controller.ip.connection import SecureHomeKitConnection
from aiohomekit.exceptions import AccessoryDisconnectedError, AccessoryNotFoundError
from aiohomekit.model import Accessories
from zeroconf import ServiceStateChange
from zeroconf.asyncio import AsyncServiceBrowser

from .. import fhem
from .. import fhem_pythonbinding as fhempy
from .. import generic, utils
from ..core import zeroconf
from . import services

# aiohomekit doesn't browse by itself, it attaches to an existing
# AsyncServiceBrowser for these types (find_brower_for_hap_type)
HOMEKIT_SERVICES = ["_hap._tcp.local.", "_hap._udp.local."]

# Bluetooth devices which are out of range or asleep
BLE_RETRY_INTERVAL = 60
# refresh of the found devices list while a device waits to be paired, only
# reads aiohomekit's discovery cache (no network traffic)
DISCOVERY_INTERVAL = 10
# hidden reading: the device got its reading style (old devices: classic)
STYLE_CHECKED = ".reading_style_checked"


_aiohomekit_connect_once = SecureHomeKitConnection._connect_once


async def _connect_once_closing(self):
    # aiohomekit keeps the TCP connection open if pair-verify fails (e.g. a
    # hanging Homebridge answers with garbage) and opens a new one on each
    # reconnect attempt, until fhempy runs out of file descriptors (#686)
    try:
        await _aiohomekit_connect_once(self)
    except BaseException:
        self._drop_transport()
        raise


SecureHomeKitConnection._connect_once = _connect_once_closing


def _on_service_state_change(
    zeroconf, service_type: str, name: str, state_change: ServiceStateChange
) -> None:
    # zeroconf calls handlers with keyword arguments (zeroconf=, service_type=,
    # name=, state_change=), so the parameter names must match exactly.
    # aiohomekit registers its own handler on the browser
    pass


class homekit(generic.FhemModule):

    controller: aiohomekit.Controller = None
    aiobrowser: AsyncServiceBrowser = None
    # controller which got the Bluetooth transport
    ble_controller: aiohomekit.Controller = None
    _controller_lock = asyncio.Lock()

    @staticmethod
    async def get_controller():
        async with homekit._controller_lock:
            if homekit.controller is None:
                await homekit._start_controller()
        return homekit.controller

    @staticmethod
    async def _start_controller():
        aio_zc = zeroconf.zeroconf.get_instance(
            logging.Logger("homekit")
        ).get_async_zeroconf()
        if homekit.aiobrowser is None:
            homekit.aiobrowser = AsyncServiceBrowser(
                aio_zc.zeroconf,
                HOMEKIT_SERVICES,
                handlers=[_on_service_state_change],
            )
        controller = aiohomekit.Controller(aio_zc)
        await controller.async_start()
        homekit.controller = controller

    @staticmethod
    async def start_ble(controller, logger):
        # aiohomekit only starts HAP-BLE if bleak was imported before it. Add it
        # on demand, setups with network devices only (e.g. Velux) don't need
        # a Bluetooth scan.
        async with homekit._controller_lock:
            if homekit.ble_controller is controller:
                return
            homekit.ble_controller = controller
            try:
                from .ble import SharedScanBleController

                await controller._async_register_backend(
                    SharedScanBleController(char_cache=controller._char_cache)
                )
            except Exception:
                logger.exception("HomeKit over Bluetooth not available")

    def __init__(self, logger):
        self._ready = asyncio.Event()
        self._setup_running = False
        self._owns_pairing = False
        self.pairing = None
        self._stop_listening = None
        self._model = None
        self._discovering = False
        self._found = {}
        self._selected = None
        self.aid = None
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)

    @property
    def ready(self):
        return self._ready

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)

        attr_config = {
            "interval": {
                "default": 60,
                "format": "int",
                "help": (
                    "Change interval, default is 60 seconds. Bluetooth devices "
                    "report changes on their own."
                ),
            },
            "pairing_data": {
                "default": "{}",
                "format": "json",
                "help": "Pairing data from HomeKit device",
            },
            "reading_style": {
                "default": services.READABLE,
                "options": ",".join(services.STYLES),
                "help": (
                    "readable: readings with text values (locked, open) and "
                    "the service name in front of duplicate names. classic: "
                    "reading names and values of fhempy 2.38 and older, "
                    "devices created before keep it."
                ),
            },
        }
        await self.set_attr_config(attr_config)

        self.set_config = {}
        await self.set_set_config(self.set_config)

        if len(args) == 3:
            paired_id = self._attr_pairing_data.get("AccessoryPairingID")
            if paired_id:
                # paired via set pair, the pairing data has the id
                hash["HOMEKIT_ID"] = paired_id
                self._setup_running = True
                self.create_async_task(self.setup_gateway_device(paired_id, None))
            else:
                self.create_async_task(self.discover_devices())
            return None
        if len(args) != 5:
            return "Usage: define homekit_device fhempy homekit [HOMEKITID PIN]"
        if args[4].find("-") > -1:
            # homekit pin found
            hash["HOMEKIT_ID"] = args[3]
            hash["HOMEKIT_PIN"] = args[4]
            # Attr calls (startup) must not start a second setup meanwhile
            self._setup_running = True
            self.create_async_task(
                self.setup_gateway_device(hash["HOMEKIT_ID"], args[4])
            )
        else:
            hash["HOMEKIT_GW"] = args[3]
            hash["HOMEKIT_AID"] = args[4]
            self.aid = int(args[4])
            self.create_async_task(self.setup_device(args[3], int(args[4])))

    async def Undefine(self, hash):
        self._discovering = False
        await super().Undefine(hash)
        if self._stop_listening is not None:
            self._stop_listening()
            self._stop_listening = None
        pairing = getattr(self, "pairing", None)
        self.pairing = None
        # accessory devices share the connection of their gateway
        if pairing is not None and self._owns_pairing:
            try:
                await pairing.close()
            except Exception:
                self.logger.exception("Failed to close HomeKit connection")

    async def set_attr_pairing_data(self, hash):
        # hash is the Attr message from FHEM, it doesn't carry the internals.
        # FHEM calls Attr on startup and when setup_gateway_device stores new
        # pairing data, only a changed pairing on a gateway needs a new setup.
        if "HOMEKIT_ID" not in self.hash or self._setup_running:
            return
        pairing = getattr(self, "pairing", None)
        if pairing is not None and pairing.pairing_data == self._attr_pairing_data:
            return
        self.create_async_task(
            self.setup_gateway_device(
                self.hash["HOMEKIT_ID"], self.hash.get("HOMEKIT_PIN")
            )
        )

    async def setup_gateway_device(self, homekitid, pin):
        self._setup_running = True
        try:
            await fhem.readingsSingleUpdateIfChanged(
                self.hash, "state", "connecting", 1
            )
            await self._setup_gateway_device(homekitid, pin)
        except Exception as ex:
            self.logger.exception("Failed to set up HomeKit device")
            await fhem.readingsSingleUpdate(self.hash, "state", f"error: {ex}", 1)
        finally:
            self._setup_running = False

    async def _setup_gateway_device(self, homekitid, pin):
        controller = await homekit.get_controller()

        self.pairing = None
        if self._attr_pairing_data == {}:
            # not paired yet
            if not pin:
                raise ValueError("not paired, set pair with the setup code")
            discovery = await self._wait_for_discovery(controller, homekitid)
            finish_pairing = await discovery.async_start_pairing(homekitid)
            self.pairing = await finish_pairing(pin)
            self._owns_pairing = True
            pairing_data = json.dumps(self.pairing.pairing_data)
            await fhem.CommandAttr(
                self.hash, f"{self.hash['NAME']} pairing_data {pairing_data}"
            )
        else:
            if self._attr_pairing_data.get("Connection") == "BLE":
                # aiohomekit needs the advertisement to connect
                await homekit.start_ble(controller, self.logger)
                await self._wait_for_discovery(controller, homekitid)
            self.pairing = controller.load_pairing(
                self._attr_pairing_data["AccessoryPairingID"],
                dict(self._attr_pairing_data),
            )
            self._owns_pairing = True

        name, accessories = await self._read_gateway()
        await fhem.readingsSingleUpdate(self.hash, "name", name, 1)

        for accessory in Accessories.from_list(accessories):
            dev_ex = await fhem.checkIfDeviceExists(
                self.hash,
                "HOMEKIT_GW",
                self.hash["NAME"],
                "HOMEKIT_AID",
                str(accessory.aid),
            )
            if dev_ex:
                continue

            devname = await self._free_device_name(accessory)
            await fhem.CommandDefine(
                self.hash,
                f"{devname} fhempy homekit {self.hash['NAME']} {accessory.aid}",
            )
            # new devices get the readable readings, devices which existed
            # before stay classic (setup_device)
            await fhem.CommandAttr(
                self.hash, f"{devname} reading_style {services.READABLE}"
            )

        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "ready", 1)
        self._ready.set()

    async def _free_device_name(self, accessory):
        """FHEM name from the accessory name (Livingroom Lamp ->
        hk_Livingroom_Lamp), a number behind it if it's taken"""
        label = utils.gen_fhemdev_name(str(accessory.name or ""))
        label = "".join(c for c in label if c.isalnum() or c in "_.")
        if not label:
            label = utils.gen_fhemdev_name(f"{self.hash['HOMEKIT_ID']}_{accessory.aid}")
        base = f"hk_{label}"
        name = base
        number = 2
        while await fhem.InternalVal(name, "NAME", "") != "":
            name = f"{base}_{number}"
            number += 1
        return name

    # --- devices waiting to be paired (define without id) ---

    async def discover_devices(self):
        """Lists the unpaired HomeKit devices in the network and via
        Bluetooth, set pair connects the chosen one."""
        self._discovering = True
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "state", "searching devices", 1
        )
        controller = await homekit.get_controller()
        await homekit.start_ble(controller, self.logger)
        while self._discovering:
            found = {}
            async for discovery in controller.async_discover():
                description = discovery.description
                if description is None or discovery.paired:
                    continue
                found[description.id] = description
            await self._update_found(found)
            await asyncio.sleep(DISCOVERY_INTERVAL)

    @staticmethod
    def _choice(description):
        # FHEMWEB dropdown values can't have spaces or commas
        label = utils.gen_fhemdev_name(str(description.name or "HomeKit"))
        label = "".join(c for c in label if c.isalnum() or c in "_.")
        return f"{label}_{description.id.replace(':', '').upper()}"

    async def _update_found(self, found):
        choices = {self._choice(d): d for d in found.values()}
        if choices.keys() == self._found.keys():
            return
        self._found = choices
        if self._selected not in choices:
            self._selected = next(iter(choices)) if len(choices) == 1 else None
        names = ", ".join(
            f"{d.name} ({getattr(d, 'model', '') or d.category.name.lower()})"
            for d in choices.values()
        )
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "found_devices", len(choices))
        await fhem.readingsBulkUpdateIfChanged(self.hash, "found", names or "-")
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "selected_device", self._selected or "-"
        )
        await fhem.readingsBulkUpdateIfChanged(
            self.hash,
            "state",
            "choose device and set pair" if choices else "searching devices",
        )
        await fhem.readingsEndUpdate(self.hash, 1)
        self.set_config = {
            "device": {
                "args": ["device"],
                "options": ",".join(choices),
                "function": "set_select_device",
            },
            "pair": {
                "args": ["code"],
                "params": {"code": {"format": "str"}},
                "function": "set_pair",
                "help": "Setup code printed on the device, e.g. 123-45-678",
            },
        }
        await self.set_set_config(self.set_config)

    async def set_select_device(self, hash, params):
        if params["device"] not in self._found:
            return "Device not found, choose one of " + ",".join(self._found)
        self._selected = params["device"]
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "selected_device", self._selected, 1
        )
        return ""

    async def set_pair(self, hash, params):
        if self._selected not in self._found:
            return "Choose the device first: set device"
        code = params["code"].strip()
        if len(code) == 8 and code.isdigit():
            code = f"{code[:3]}-{code[3:5]}-{code[5:]}"
        description = self._found[self._selected]
        self._discovering = False
        self.hash["HOMEKIT_ID"] = description.id
        hash["HOMEKIT_ID"] = description.id
        self.set_config = {}
        await self.set_set_config(self.set_config)
        self.create_async_task(self._pair_found(description.id, code))
        return ""

    async def _pair_found(self, homekitid, code):
        await self.setup_gateway_device(homekitid, code)
        if not self._ready.is_set():
            error = await fhem.ReadingsVal(self.hash["NAME"], "state", "")
            await fhem.readingsSingleUpdate(self.hash, "pair_error", error, 1)
            # wrong code or device gone, offer the list again
            self._found = {}
            self.create_async_task(self.discover_devices())

    async def _wait_for_discovery(self, controller, homekitid):
        # The accessory (e.g. Homebridge) might start after FHEM. async_find
        # returns as soon as zeroconf announces it, so keep waiting for it.
        # aiohomekit keys Bluetooth devices by the lowercase id
        homekitid = homekitid.lower()
        while True:
            try:
                return await controller.async_find(homekitid)
            except AccessoryNotFoundError:
                # not announced via mDNS, it might be a Bluetooth device
                await homekit.start_ble(controller, self.logger)
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "state", "waiting for device", 1
                )

    async def _read_gateway(self):
        # aiohomekit keeps reconnecting in the background and reconnects at
        # once when zeroconf announces the accessory. Wait for that connection
        # instead of failing when the accessory isn't up yet (FHEM start).
        connection = getattr(self.pairing, "connection", None)
        # only IP connections (_hap._tcp) have the reconnect loop
        ensure_connection = getattr(connection, "ensure_connection", None)
        while True:
            if ensure_connection is not None:
                await ensure_connection()
            try:
                name = await self.pairing.get_primary_name()
                accessories = await self.pairing.list_accessories_and_characteristics()
                return name, accessories
            except Exception as ex:
                if self._is_ble():
                    # out of range or asleep, try again later
                    self.logger.info(f"Waiting for HomeKit Bluetooth device: {ex}")
                    await fhem.readingsSingleUpdateIfChanged(
                        self.hash, "state", "waiting for device", 1
                    )
                    await asyncio.sleep(BLE_RETRY_INTERVAL)
                    continue
                if (
                    not isinstance(ex, AccessoryDisconnectedError)
                    or ensure_connection is None
                    or connection.is_connected
                ):
                    raise
                self.logger.info(f"Waiting for HomeKit device: {ex}")
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "state", "waiting for device", 1
                )

    async def setup_device(self, gw_device_name, aid):
        # load pairing data from homekit gateway
        self.aid = aid
        gw_device = fhempy.getFhemPyDeviceByName(gw_device_name)
        await gw_device.ready.wait()
        # use the gateway connection, aiohomekit keeps one pairing per
        # accessory id for zeroconf updates (reconnect) anyway
        self.pairing = gw_device.pairing
        gw_name = await self.pairing.get_primary_name()
        await fhem.readingsSingleUpdateIfChanged(self.hash, "gw_name", gw_name, 1)

        await self._check_reading_style()
        await self._build_commands()
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "ready", 1)

        if self._is_ble():
            await self.update_readings()
            await self.subscribe_events()
        else:
            self.create_async_task(self.update_readings_from_homekit())

    async def _check_reading_style(self):
        """Devices created before fhempy had readable readings keep the
        classic reading names and values, notifies and DOIFs use them."""
        name = self.hash["NAME"]
        if await fhem.ReadingsVal(name, STYLE_CHECKED, "") != "":
            return
        if await fhem.AttrVal(name, "reading_style", "") == "":
            self._attr_reading_style = services.CLASSIC
            await fhem.CommandAttr(
                self.hash, f"{name} reading_style {services.CLASSIC}"
            )
        await fhem.readingsSingleUpdate(self.hash, STYLE_CHECKED, "1", 0)

    async def set_attr_reading_style(self, hash):
        if self._model is None:
            return
        self._model = None
        await self._build_commands()
        await self.update_readings()

    def _accessory(self):
        accessories = getattr(self.pairing, "accessories", None) or []
        for accessory in accessories:
            if accessory.aid == self.aid:
                return accessory
        return None

    def _current_model(self):
        """model of the accessory, aiohomekit creates new objects on each
        read of all characteristics (IP polling)"""
        accessory = self._accessory()
        if accessory is None:
            return None
        if self._model is None or self._model.accessory is not accessory:
            self._model = services.AccessoryModel(accessory, self._attr_reading_style)
        return self._model

    def _char(self, iid):
        accessory = self._accessory()
        return accessory.characteristics.iid(iid) if accessory else None

    async def _build_commands(self):
        model = self._current_model()
        self.set_config = {}
        if model is None:
            await self.set_set_config(self.set_config)
            return
        readable = model.style == services.READABLE
        chars = {}
        for char, name in model.writable():
            config = services.set_options(char, model.style)
            if config is None:
                continue
            config.update({"function": "set_value", "function_param": char.iid})
            self.set_config[name] = config
            chars[name] = char
        for name, cmd in model.commands(chars).items():
            char = cmd["char"]
            same = chars.get(name) is char
            if cmd.get("alias"):
                config = services.set_options(char, model.style)
                config.update({"function": "set_value", "function_param": char.iid})
            elif same and not readable:
                # classic "set dev on on|off" keeps working, "set dev on" too
                params = self.set_config[name]["params"]["new_value"]
                params["default"] = "on" if cmd.get("value") else "off"
                continue
            else:
                config = {
                    "function": "set_command",
                    "function_param": {
                        "iid": char.iid,
                        "value": cmd.get("value"),
                        "toggle": cmd.get("toggle"),
                        "current": cmd["current"].iid if "current" in cmd else None,
                    },
                }
            self.set_config[name] = config
        await self.set_set_config(self.set_config)
        if readable:
            await fhem.setDefaultAttrs(self.hash, model.attributes())

    def _is_ble(self):
        return (
            self.pairing is not None
            and self.pairing.pairing_data.get("Connection") == "BLE"
        )

    async def subscribe_events(self):
        # Polling would drain the battery of a Bluetooth device. aiohomekit
        # reads the changed values when the state number in the advertisement
        # goes up and reports them as events.
        chars = []
        for accessory in self.pairing.accessories:
            if accessory.aid == self.aid:
                for service in accessory.services:
                    for char in service.characteristics:
                        if "ev" in char.perms:
                            chars.append((self.aid, char.iid))
        self._stop_listening = self.pairing.dispatcher_connect(self._on_events)
        await self.pairing.subscribe(chars)

    def _on_events(self, events):
        # events: {(aid, iid): {"value": value}}
        self.pairing.accessories.process_changes(events)
        if any(aid == self.aid for aid, _ in events):
            self.create_async_task(self.update_readings())

    async def update_readings_from_homekit(self):
        while True:
            try:
                await self.pairing.list_accessories_and_characteristics()
                await self.update_readings()
                self._errors.success()
            except Exception:
                self._errors.failed("Failed to update readings from HomeKit device")
            await self._errors.wait(self._attr_interval)

    async def update_readings(self):
        model = self._current_model()
        if model is None:
            return
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for char, name in model.readings():
                await fhem.readingsBulkUpdateIfChanged(
                    self.hash, name, model.value(char)
                )
            state = model.state() if model.style == services.READABLE else None
            if state is not None:
                await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    async def put_characteristic(self, iid, value):
        char = self._char(iid)
        if char is None:
            self.logger.error("HomeKit device not ready")
            return
        model = self._current_model()
        name = model.name(char)
        result = await self.pairing.put_characteristics([(self.aid, iid, value)])
        # the response only lists characteristics on errors (status != 0)
        errors = {k: v for k, v in (result or {}).items() if v.get("status")}
        if errors:
            self.logger.error(f"HomeKit device rejected {name}: {errors}")
            return
        if "pr" in char.perms:
            # don't wait for the next poll (interval) to show the new value
            self.pairing.accessories.process_changes(
                {(self.aid, iid): {"value": value}}
            )
            await self.update_readings()

    def set_value(self, hash, params):
        # new_value is already converted by its format (int, float, bool, str),
        # put in background so FHEM gets the reply at once
        self.create_async_task(
            self.put_characteristic(params["function_param"], params["new_value"])
        )

    def set_command(self, hash, params):
        cmd = params["function_param"]
        char = self._char(cmd["iid"])
        if char is None:
            return "HomeKit device not ready"
        value = cmd["value"]
        if cmd["toggle"]:
            on, off = cmd["toggle"]
            value = off if char.value else on
        elif cmd["current"] is not None:
            # stop: target position = current position
            current = self._char(cmd["current"])
            value = current.value if current else char.value
        self.create_async_task(self.put_characteristic(cmd["iid"], value))
        return ""
