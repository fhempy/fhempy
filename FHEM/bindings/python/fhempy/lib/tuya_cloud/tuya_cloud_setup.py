import asyncio
import functools
import json

import fhempy.lib.fhem as fhem
import fhempy.lib.utils as utils
import tuya_iot
from tuya_connector import TuyaCloudPulsarTopic, TuyaOpenPulsar

from .const import TUYA_ENDPOINT


class tuya_cloud_setup:
    def __init__(self, logger, fhemdevice):
        self.logger = logger
        self.fhemdev = fhemdevice
        self.hash = fhemdevice.hash
        self._t_devicelist = []
        self._ready = False
        self._errors = utils.ErrorLogger(logger)
        self.tuya_pulsar = None
        self.tuya_mq = None
        self._closed = False

    async def Define(self, hash, args, argsh):
        self._errors.track_connection(hash)
        self._t_apikey = args[4]
        self._t_apisecret = args[5]
        self._t_username = args[6]
        self._t_password = args[7]
        if len(args) > 8:
            self._t_apptype = args[8]
        else:
            self._t_apptype = "smartlife"

        if len(args) > 9:
            self._t_region = args[9]
        else:
            self._t_region = "Europe"
        self.hash["DEVICEID"] = 0

        self.fhemdev.create_async_task(self.run_setup())

    async def Undefine(self, hash):
        # delete, defmod and attr disable: close the cloud connections,
        # otherwise their threads keep running and a new define gets every
        # event twice
        self._closed = True
        self._ready = False
        self._stop_clients()

    def _get_region_url(self, region) -> str:
        for url in TUYA_ENDPOINT:
            if TUYA_ENDPOINT[url] == region:
                return url

    def _get_pulsar_endpoint(self, region):
        return "wss://mqe.tuya" + self._get_countrycode(self._t_region) + ".com:8285/"

    def _get_countrycode(self, region) -> str:
        if region == "Europe":
            return "eu"
        else:
            return "cn"

    async def run_setup(self):
        await fhem.readingsSingleUpdate(self.hash, "state", "connecting", 1)
        while True:
            try:
                connected = await self._init_tuya_sdk()
                self._errors.success(key="connect")
                break
            except asyncio.CancelledError:
                # deleted while the clients were started in a thread
                self._stop_clients()
                raise
            except Exception as ex:
                # e.g. no internet yet after a reboot, the cloud comes back
                self._stop_clients()
                self._errors.failed(
                    "Failed to connect to Tuya cloud, retrying", key="connect"
                )
                delay = self._errors.next_delay("connect", 10, 600)
                await fhem.readingsSingleUpdate(
                    self.hash,
                    "state",
                    f"connection failed, retry in {int(delay)}s: "
                    + utils.describe_exception(ex)[:150],
                    1,
                )
                await asyncio.sleep(delay)
        if connected is True:
            self._ready = True
            await fhem.readingsSingleUpdate(self.hash, "state", "connected", 1)
            await self._init_devices()

    def _stop_clients(self):
        """Stop the clients of a failed attempt before the next one starts."""
        for client in (self.tuya_pulsar, self.tuya_mq):
            if client is None:
                continue
            try:
                client.stop()
            except Exception:
                self.logger.debug("Failed to stop Tuya client", exc_info=True)
        self.tuya_pulsar = None
        self.tuya_mq = None

    async def _init_tuya_openpulsar(self):
        self.tuya_pulsar = TuyaOpenPulsar(
            self._t_apikey,
            self._t_apisecret,
            self._get_pulsar_endpoint(self._t_region),
            TuyaCloudPulsarTopic.PROD,
        )
        self.tuya_pulsar.start()

        # check if pulsar is working
        await asyncio.sleep(2)
        pulsar_connected = False
        try:
            pulsar_connected = self.tuya_pulsar.ws_app.sock.status == 101
        except Exception:
            pass

        if pulsar_connected is False:
            self.logger.error(
                "Please activate OpenPulsar: "
                + "https://developer.tuya.com/en/docs/iot/subscribe-mq?id=Kavqcrvckbh9h"
            )
            # pulsar not working
            self.tuya_pulsar.stop()
        else:
            self.logger.info("Tuya Open Pulsar connected")

    async def _init_tuya_sdk(self) -> bool:
        auth_type = tuya_iot.AuthType(0)
        api = tuya_iot.TuyaOpenAPI(
            self._get_region_url(self._t_region),
            self._t_apikey,
            self._t_apisecret,
            auth_type,
        )

        api.set_dev_channel("fhempy")

        response = (
            await utils.run_blocking(
                functools.partial(api.connect, self._t_username, self._t_password)
            )
            if auth_type == tuya_iot.AuthType.CUSTOM
            else await utils.run_blocking(
                functools.partial(
                    api.connect,
                    self._t_username,
                    self._t_password,
                    self._get_countrycode(self._t_region),
                    self._t_apptype,
                )
            )
        )
        if response.get("success", False) is False:
            if response.get("code", 0) == 2406:
                await fhem.readingsSingleUpdate(
                    self.hash, "state", "Tuya project too old, create new one", 1
                )
            else:
                await fhem.readingsSingleUpdate(
                    self.hash, "state", f"failed to login: {response}", 1
                )
                self.logger.error(f"Tuya login error response: {response}")
            return False

        await self._init_tuya_openpulsar()

        self.tuya_mq = tuya_iot.TuyaOpenMQ(api)
        self.tuya_mq.start()

        self.device_manager = tuya_iot.TuyaDeviceManager(api, self.tuya_mq)

        # Get device list
        self.home_manager = tuya_iot.TuyaHomeManager(
            api, self.tuya_mq, self.device_manager
        )
        await utils.run_blocking(
            functools.partial(self.home_manager.update_device_cache)
        )
        t_cloud_setup = self

        class DeviceListener(tuya_iot.TuyaDeviceListener):
            """Device Update Listener."""

            def __init__(self, logger) -> None:
                super().__init__()
                self.logger = logger

            def update_device(self, device: tuya_iot.TuyaDevice):
                self.logger.debug(f"update_device received for {device.id}")
                for dev in t_cloud_setup.tuya_devices:
                    if dev.id == device.id:
                        try:
                            asyncio.run_coroutine_threadsafe(
                                dev.update(device), t_cloud_setup.fhemdev.loop
                            )
                        except Exception:
                            self.logger.exception("Failed to update device")

            def add_device(self, device: tuya_iot.TuyaDevice):
                self.logger.info(f"add_device received for {device.id}")
                try:
                    asyncio.run_coroutine_threadsafe(
                        self.add_fhem_device(device), t_cloud_setup.fhemdev.loop
                    )
                except Exception:
                    self.logger.exception("Failed to add device")

            async def add_fhem_device(self, device: tuya_iot.TuyaDevice):
                await t_cloud_setup._create_fhem_device(device.name, device.id)
                if t_cloud_setup._closed:
                    return
                # new MQTT connection which includes the new device, the old
                # one has to stop, otherwise every event arrives twice
                old_mq = t_cloud_setup.tuya_mq
                if old_mq is not None:
                    try:
                        old_mq.stop()
                    except Exception:
                        self.logger.debug("Failed to stop Tuya MQTT", exc_info=True)
                new_mq = tuya_iot.TuyaOpenMQ(t_cloud_setup.device_manager.api)
                new_mq.start()
                t_cloud_setup.tuya_mq = new_mq
                t_cloud_setup.device_manager.mq = new_mq
                new_mq.add_message_listener(t_cloud_setup.device_manager.on_message)

            def remove_device(self, device_id: str):
                self.logger.info(f"remove_device received for {device_id}")

        __listener = DeviceListener(self.logger)
        self.device_manager.add_device_listener(__listener)

        def on_pulsar_message(msg):
            msg = json.loads(msg)
            status = msg.get("status", [])
            device = {"id": msg["devId"], "status": status}
            self.logger.debug(f"update_device received: {msg}")
            for dev in t_cloud_setup.tuya_devices:
                if dev.id == device["id"]:
                    try:
                        asyncio.run_coroutine_threadsafe(
                            dev.update_readings_arr(device["status"]),
                            t_cloud_setup.fhemdev.loop,
                        )
                    except Exception:
                        self.logger.exception("Failed to update device")

        self.tuya_pulsar.add_message_listener(on_pulsar_message)

        return True

    @property
    def ready(self):
        return self._ready

    def register_tuya_device(self, device):
        self._t_devicelist.append(device)

    def unregister_tuya_device(self, device):
        # the device registers only after the setup device is ready
        if device in self._t_devicelist:
            self._t_devicelist.remove(device)

    @property
    def tuya_devices(self):
        return self._t_devicelist

    async def _create_fhem_device(self, name, device_id):
        devalias = name
        devname = "tuya_cloud_" + device_id
        devname = utils.gen_fhemdev_name(devname)
        device_exists = await fhem.checkIfDeviceExists(
            self.hash, "FHEMPYTYPE", "tuya_cloud", "DEVICEID", device_id
        )

        if not device_exists:
            device_exists = await fhem.checkIfDeviceExists(
                self.hash, "FHEMPYTYPE", "tuya", "DEVICEID", device_id
            )

        if not device_exists:
            self.logger.info(
                (
                    f"create: {devname} fhempy tuya_cloud "
                    f"{self.hash['NAME']} {device_id}"
                )
            )
            # define each device (CommandDefine ... tuya_cloud_setup_dev deviceid
            await fhem.CommandDefine(
                self.hash,
                (f"{devname} fhempy tuya_cloud " f"{self.hash['NAME']} {device_id}"),
            )
            await fhem.CommandAttr(self.hash, f"{devname} alias {devalias}")
            # wait for FHEM to handle CommandDefine
            await asyncio.sleep(1)

    async def _init_devices(self):
        # wait for init to complete, otherwise devices might not be available yet
        while await fhem.init_done(self.hash) == 0:
            await asyncio.sleep(3)

        # retrieve devices from device_manager and create them
        for device_id in self.device_manager.device_map:
            await self._create_fhem_device(
                self.device_manager.device_map[device_id].name, device_id
            )
            await asyncio.sleep(1)

    async def send_commands(self, deviceid, commands):
        return await utils.run_blocking(
            functools.partial(self.device_manager.send_commands, deviceid, commands)
        )
