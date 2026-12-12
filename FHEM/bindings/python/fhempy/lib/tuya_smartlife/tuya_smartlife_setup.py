import asyncio
import functools
import json
from io import BytesIO

from tuya_sharing import (
    CustomerDevice,
    LoginControl,
    Manager,
    SharingDeviceListener,
    SharingTokenListener,
)
from tuya_sharing.exceptions import ApiRequestException

import fhempy.lib.fhem as fhem
import fhempy.lib.fhem_pythonbinding as fpb
import fhempy.lib.utils as utils
from fhempy.lib.core import notify

from .const import APP_QR_CODE_HEADER, CONF_CLIENT_ID, CONF_SCHEMA

# the refresh token expired (1010) or the token isn't accepted anymore,
# a new login with the QR code is needed
LOGIN_EXPIRED_CODES = ("1010", "-9999999")
RETRY_CONNECT = 300
RETRY_QR_CODE = 30
# poll the login result every few seconds after the QR code is shown
QR_POLL_INTERVAL = 3
# request a new QR code after this time, stop after QR_MAX_CODES codes
QR_CODE_VALID = 240
QR_MAX_CODES = 5


class tuya_smartlife_setup:
    def __init__(self, logger, fhemdevice):
        self.logger = logger
        self.fhemdev = fhemdevice
        self.usercode = self.fhemdev.usercode
        self.hash = fhemdevice.hash
        self._t_devicelist = []
        self._ready = False
        self.device_manager = None
        self._closed = False

        # init login control
        self.login_control = LoginControl()

    async def login(self):
        # get token_info, terminal_id and endpoint from readings
        self.token_info = json.loads(
            await fhem.ReadingsVal(self.hash["NAME"], "token_info", "{}")
        )
        self.terminal_id = await fhem.ReadingsVal(self.hash["NAME"], "terminal_id", "")
        self.endpoint = await fhem.ReadingsVal(self.hash["NAME"], "endpoint", "")

        if self.token_info == {}:
            # no login yet: show a QR code and wait until it got scanned
            await self.qr_login()
        else:
            self.fhemdev.create_async_task(self.connect_to_smartlife())

    async def qr_login(self):
        """Show a QR code and connect as soon as the Smart Life app scanned it.

        The login result is polled in the background, there is nothing else
        to do for the user. An expired QR code is replaced automatically.
        """
        # an old setup asked to press scan_done, that button isn't needed anymore
        if await fhem.AttrVal(self.hash["NAME"], "webCmd", "") == "scan_done":
            await fhem.CommandDeleteAttr(self.hash, f"{self.hash['NAME']} webCmd")

        for _ in range(QR_MAX_CODES):
            qr_code = await self._request_qr_code()
            if qr_code is None:
                return
            await self._show_qr_code(qr_code)
            info = await self._wait_for_scan(qr_code)
            if info is not None:
                await self._login_successful(info)
                return

        await self._remove_qr_code()
        await fhem.readingsSingleUpdate(
            self.hash, "state", "QR code expired, please use set relogin", 1
        )

    async def _request_qr_code(self):
        retry = RETRY_QR_CODE
        while True:
            try:
                response = await utils.run_blocking(
                    functools.partial(
                        self.login_control.qr_code,
                        CONF_CLIENT_ID,
                        CONF_SCHEMA,
                        self.usercode,
                    )
                )
            except Exception as exc:
                self.logger.error(
                    f"Failed to get QR code from Smart Life: {exc}, retry in {retry}s"
                )
                await fhem.readingsSingleUpdate(
                    self.hash, "state", "connection failed, retrying", 1
                )
                await asyncio.sleep(retry)
                retry = min(retry * 2, 600)
                continue

            if response.get("success", False):
                return response["result"]["qrcode"]

            # mostly a wrong user code
            msg = response.get("msg", response.get("code", "unknown error"))
            self.logger.error(f"Smart Life login failed: {msg}")
            await fhem.readingsSingleUpdate(
                self.hash,
                "state",
                f"login failed: {msg}. Please check the user code "
                "(Smart Life app: Me > Settings > Account and Security > User Code)",
                1,
            )
            return None

    async def _show_qr_code(self, qr_code):
        self._qr_code = qr_code
        img = self._generate_qr_code(APP_QR_CODE_HEADER + qr_code)
        await fhem.readingsSingleUpdate(
            self.hash,
            "login_qr_code",
            "<html><div>Smart Life app: tap + (top right) and then Scan, "
            "fhempy connects automatically.</div>" + img + "</html>",
            1,
        )
        await fhem.readingsSingleUpdate(
            self.hash, "state", "please scan the QR code with the Smart Life app", 1
        )

    async def _remove_qr_code(self):
        await fhem.CommandDeleteReading(self.hash, f"{self.hash['NAME']} login_qr_code")

    async def _wait_for_scan(self, qr_code):
        """Poll the login result until the QR code got scanned or expired."""
        loop = asyncio.get_running_loop()
        end = loop.time() + QR_CODE_VALID
        while loop.time() < end:
            await asyncio.sleep(QR_POLL_INTERVAL)
            try:
                ret, info = await utils.run_blocking(
                    functools.partial(
                        self.login_control.login_result,
                        qr_code,
                        CONF_CLIENT_ID,
                        self.usercode,
                    )
                )
            except Exception as exc:
                # temporary network problem, try again with the next poll
                self.logger.debug(f"login_result failed: {exc}")
                continue
            if ret:
                return info
            # not scanned/confirmed in the app yet
        return None

    async def _login_successful(self, info):
        self.token_info = {
            "t": info.get("t"),
            "uid": info.get("uid"),
            "expire_time": info.get("expire_time"),
            "access_token": info.get("access_token"),
            "refresh_token": info.get("refresh_token"),
        }
        self.terminal_id = info.get("terminal_id")
        self.endpoint = info.get("endpoint")

        await self._remove_qr_code()
        await self.save_token_info()
        await fhem.readingsSingleUpdate(
            self.hash, "state", "login successful, connecting", 1
        )

        self.fhemdev.create_async_task(self.connect_to_smartlife())

    async def save_token_info(self):
        # save token_info to reading
        await fhem.readingsSingleUpdateIfChanged(
            self.hash,
            "token_info",
            json.dumps(self.token_info),
            1,
        )

        # save terminal_id and endpoint to reading
        await fhem.readingsSingleUpdateIfChanged(
            self.hash,
            "terminal_id",
            self.terminal_id,
            1,
        )
        await fhem.readingsSingleUpdateIfChanged(
            self.hash,
            "endpoint",
            self.endpoint,
            1,
        )

    async def connect_to_smartlife(self):
        # set relogin connects again, the old cloud MQTT must not stay open
        self._stop_mq()
        token_listener = TokenListener(self.logger, self)
        self.device_manager = Manager(
            CONF_CLIENT_ID,
            self.usercode,
            self.terminal_id,
            self.endpoint,
            self.token_info,
            token_listener,
        )

        t_cloud_setup = self

        class DeviceListener(SharingDeviceListener):
            """Device Update Listener."""

            def __init__(self, logger, manager) -> None:
                super().__init__()
                self.logger = logger
                self.manager = manager

            def update_device(
                self,
                device: CustomerDevice,
                updated_status_properties=None,
                dp_timestamps=None,
            ):
                self.logger.debug(f"update_device received for {device.id}")
                # copy: devices register on the event loop meanwhile
                for dev in list(t_cloud_setup.tuya_devices):
                    if dev.id == device.id:
                        try:
                            asyncio.run_coroutine_threadsafe(
                                dev.update(device), t_cloud_setup.fhemdev.loop
                            )
                        except Exception:
                            self.logger.exception("Failed to update device")

            def add_device(self, device: CustomerDevice):
                self.logger.info(f"add_device received for {device.id}")
                try:
                    asyncio.run_coroutine_threadsafe(
                        self.add_fhem_device(device), t_cloud_setup.fhemdev.loop
                    )
                except Exception:
                    self.logger.exception("Failed to add device")

            async def add_fhem_device(self, device: CustomerDevice):
                await t_cloud_setup._create_fhem_device(device.name, device.id)
                # the MQTT connection is running already, subscribe the new
                # device, otherwise it never gets updates
                t_cloud_setup.subscribe_device(device.id)

            def remove_device(self, device_id: str):
                self.logger.info(f"remove_device received for {device_id}")

        retry = RETRY_CONNECT
        while True:
            try:
                await utils.run_blocking(
                    functools.partial(self.device_manager.update_device_cache)
                )
                break
            except ApiRequestException as exc:
                if str(exc.error_code) in LOGIN_EXPIRED_CODES:
                    self.logger.error(
                        f"Smart Life login expired ({exc.error_message}), "
                        "please execute 'set relogin' and scan the QR code"
                    )
                    await fhem.readingsSingleUpdate(
                        self.hash, "state", "login expired, please use set relogin", 1
                    )
                    await notify.login_failed(
                        self.hash,
                        "Smart Life",
                        message={
                            "DE": "Die Geräte werden nicht mehr aktualisiert. "
                            "Auf der Geräteseite set relogin ausführen und den "
                            "QR-Code mit der Smart Life App scannen.",
                            "EN": "Devices are not updated anymore. Run set "
                            "relogin on the device page and scan the QR code "
                            "with the Smart Life app.",
                        },
                    )
                    return
                self.logger.error(
                    f"Failed to connect to Smart Life: {exc}, retry in {retry}s"
                )
            except Exception as exc:
                self.logger.error(
                    f"Failed to connect to Smart Life: {exc}, retry in {retry}s"
                )
            await fhem.readingsSingleUpdate(
                self.hash, "state", "connection failed, retrying", 1
            )
            await asyncio.sleep(retry)
            retry = min(retry * 2, 3600)

        listener = DeviceListener(self.logger, self.device_manager)
        self.device_manager.add_device_listener(listener)

        self._ready = True
        # FHEM devices of a former instance (defmod, disable) or of the former
        # login (relogin) still point to the old instance or device objects
        self._reattach_devices()

        await self._init_devices()

        # The cloud MQTT connection only gets updates for devices which are
        # set_up when it starts (also on its 2h renewal). The FHEM devices
        # register a few seconds later, so mark all devices of the account
        # here, otherwise random devices never get updates after a restart.
        for device in self.device_manager.device_map.values():
            device.set_up = True
        await utils.run_blocking(functools.partial(self._start_mq))
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "connected", 1)
        await notify.login_ok(self.hash)

    def _generate_qr_code(self, data: str) -> str:
        """Generate a base64 PNG string represent QR Code image of data."""
        import pyqrcode  # pylint: disable=import-outside-toplevel

        qr_code = pyqrcode.create(data)

        with BytesIO() as buffer:
            qr_code.svg(file=buffer, scale=4)
            return str(
                buffer.getvalue()
                .decode("ascii")
                .replace("\n", "")
                .replace(
                    (
                        '<?xml version="1.0" encoding="UTF-8"?>'
                        '<svg xmlns="http://www.w3.org/2000/svg"'
                    ),
                    "<svg style='width:228px;height:228px;'",
                )
            )

    async def Undefine(self, hash):
        # delete, defmod and attr disable: close the cloud MQTT connection,
        # otherwise its thread keeps running and a new define gets every
        # event twice
        self._closed = True
        self._ready = False
        self._stop_mq()

    def _start_mq(self):
        self.device_manager.refresh_mq()
        if self._closed:
            # deleted while the MQTT connection was started in this thread
            self._stop_mq()

    def _stop_mq(self):
        manager = self.device_manager
        mq = getattr(manager, "mq", None) if manager is not None else None
        if mq is None:
            return
        manager.mq = None
        try:
            mq.stop()
        except Exception:
            self.logger.debug("Failed to stop Smart Life MQTT", exc_info=True)

    @property
    def ready(self):
        return self._ready

    def register_tuya_device(self, device):
        if device not in self._t_devicelist:
            self._t_devicelist.append(device)
        self.subscribe_device(device.id)

    def subscribe_device(self, device_id):
        """Subscribe a device the running MQTT connection doesn't know yet."""
        manager = self.device_manager
        cloud_device = manager.device_map.get(device_id) if manager else None
        if cloud_device is None:
            return
        cloud_device.set_up = True
        mq = getattr(manager, "mq", None)
        if mq is None or cloud_device in mq.device:
            # not started yet: refresh_mq takes all set_up devices
            return
        try:
            if mq.client is None:
                # not connected yet, subscribed in on_connect
                mq.device.append(cloud_device)
            else:
                mq.subscribe_device(device_id, cloud_device)
        except Exception:
            self.logger.exception(f"Failed to subscribe {device_id}")

    def _reattach_devices(self):
        for instance in list(fpb.loadedModuleInstances.values()):
            child = getattr(instance, "device", None)
            if child is None or not hasattr(child, "reattach"):
                continue
            if getattr(child, "_t_setupdev", None) != self.hash["NAME"]:
                continue
            try:
                child.reattach(self)
            except Exception:
                self.logger.exception("Failed to reattach device")

    def unregister_tuya_device(self, device):
        # the device registers only after the setup device is ready
        if device in self._t_devicelist:
            self._t_devicelist.remove(device)

    @property
    def tuya_devices(self):
        return self._t_devicelist

    async def _create_fhem_device(self, name, device_id):
        devalias = name
        devname = "tuya_smartlife_" + device_id
        devname = utils.gen_fhemdev_name(devname)
        device_exists = await fhem.checkIfDeviceExists(
            self.hash, "FHEMPYTYPE", "tuya_smartlife", "DEVICEID", device_id
        )

        if not device_exists:
            self.logger.info(
                (
                    f"create: {devname} fhempy tuya_smartlife "
                    f"{self.hash['NAME']} {device_id}"
                )
            )
            # define each device (CommandDefine ... tuya_cloud_setup_dev deviceid
            await fhem.CommandDefine(
                self.hash,
                (f"{devname} fhempy tuya_smartlife {self.hash['NAME']} {device_id}"),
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
        await utils.run_blocking(
            functools.partial(self.device_manager.send_commands, deviceid, commands)
        )


class TokenListener(SharingTokenListener):
    def __init__(self, logger, tuya_smartlife_setup: tuya_smartlife_setup) -> None:
        """Init TokenListener."""
        self.logger = logger
        self.tuya_smartlife_setup = tuya_smartlife_setup

    def update_token(self, token_info):
        # token_info contains access and refresh token, don't log it
        self.logger.debug("update token info")
        self.tuya_smartlife_setup.token_info = token_info
        asyncio.run_coroutine_threadsafe(
            self.tuya_smartlife_setup.save_token_info(),
            self.tuya_smartlife_setup.fhemdev.loop,
        )
