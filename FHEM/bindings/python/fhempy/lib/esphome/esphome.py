import asyncio
import os
import re
import socket
import sys

from fhempy.lib.generic import FhemModule

from .. import fhem
from ..core import child_process, notify, web_ui
from . import firmware

# the Device Builder learns the firmware versions of the devices via mDNS
# after its start
FIRMWARE_CHECK_DELAY = 600
FIRMWARE_CHECK_INTERVAL = 24 * 3600
# the devices announce their new version via mDNS after the restart
UPDATE_SETTLE = 30


class esphome(FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.proc = None
        self.outdated = []
        self._check_task = None
        self._updating = False
        # devices of the last notification (None: not sent since start)
        self._notified = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)

        self._set_list = {
            "start": {},
            "stop": {},
            "restart": {},
            "check_firmware": {
                "help": "Checks which devices run a firmware built with an "
                "older ESPHome than the installed one.",
            },
            "update_firmware": {
                "help": "Builds and installs the firmware of these devices "
                "over the air, one after the other.",
            },
        }
        await self.set_set_config(self._set_list)
        self._attr_list = {
            "disable": {"default": "0", "options": "0,1"},
            "port_dashboard": {"default": "6052", "help": "Default port ist 6052"},
        }
        await self.set_attr_config(self._attr_list)

        if self._attr_disable == "1":
            return

        await self.start_process()

        # first define: its page comes into FHEM right away
        first = await fhem.init_done(hash) == 1
        self.create_async_task(self.show_page(first))

    async def start_process(self):
        # ESPHome 2026.9 removed the built-in dashboard, it is now provided by
        # the separate ESPHome Device Builder. Run it with fhempy's own Python
        # so it finds the esphome CLI from the same environment.
        # The launcher fixes the MQTT client id of the Device Builder, it is
        # random otherwise and MQTT2_SERVER autocreates a new device on every
        # start.
        self._esphomeargs = [
            sys.executable,
            os.path.join(os.path.dirname(__file__), "device_builder_launcher.py"),
            "fhempy-" + re.sub(r"[^A-Za-z0-9_.-]", "_", self.hash["NAME"]),
            "esphome_config/",
            "--port",
            str(self._attr_port_dashboard),
        ]

        try:
            # the Device Builder compiles the firmwares: on a small
            # Raspberry Pi all cores and the memory of several compiler jobs
            # made the system swap until SSH and FHEM no longer answered
            self.proc = await child_process.start_async(
                self._esphomeargs,
                output_log=child_process.OutputLog(
                    child_process.log_path(self.hash["NAME"]), self.logger
                ),
                low_priority=True,
            )
        except Exception:
            self.logger.exception("Failed to start ESPHome Device Builder")
            await fhem.readingsSingleUpdate(self.hash, "state", "failed to start", 1)
            return "Failed to start ESPHome Device Builder"

        await fhem.readingsSingleUpdate(self.hash, "state", "running", 1)
        if self._check_task is None or self._check_task.done():
            self._check_task = self.create_async_task(self.check_firmware_loop())

    async def stop_process(self):
        if self._check_task is not None:
            self._check_task.cancel()
            self._check_task = None
        if self.proc is None:
            return
        # stop the process before talking to FHEM, FHEM might not answer
        # anymore during fhempy update or shutdown
        if await child_process.stop(self.proc):
            self.proc = None
            await fhem.readingsSingleUpdate(self.hash, "state", "stopped", 1)
        else:
            self.logger.error("Failed to stop esphome process")
            await fhem.readingsSingleUpdate(self.hash, "state", "failed to stop", 1)

    async def show_page(self, first):
        weblink = await fhem.checkIfDeviceExists(
            self.hash, "TYPE", "weblink", "NAME", "esphome_dashboard"
        )
        create = bool(first and not weblink)
        shown = await web_ui.show(self.hash, self._attr_port_dashboard, create=create)
        if create and not shown:
            await self.create_weblink()

    async def create_weblink(self):
        hostname = socket.gethostname()
        # name resolution can take seconds (DNS timeout), not in the loop
        local_ip = await asyncio.to_thread(socket.gethostbyname, hostname)
        await fhem.CommandDefine(
            self.hash,
            "esphome_dashboard weblink iframe http://"
            + local_ip
            + ":"
            + str(self._attr_port_dashboard)
            + "/",
        )
        await fhem.CommandAttr(
            self.hash,
            (
                "esphome_dashboard htmlattr width='900' height='700' "
                "frameborder='0' marginheight='0' marginwidth='0'"
            ),
        )
        await fhem.CommandAttr(self.hash, "esphome_dashboard room ESPHome")

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await self.stop_process()
        return await super().Undefine(hash)

    async def set_attr_disable(self, hash):
        if self._attr_disable == "0":
            await self.start_process()
        else:
            await self.stop_process()

    async def set_start(self, hash, params):
        self.create_async_task(self._restart())

    async def set_stop(self, hash, params):
        self.create_async_task(self.stop_process())

    async def _restart(self):
        await self.stop_process()
        await self.start_process()

    async def set_restart(self, hash, params):
        self.create_async_task(self._restart())

    # --- firmware of the devices ---

    def base_url(self):
        return f"http://127.0.0.1:{self._attr_port_dashboard}"

    async def check_firmware_loop(self):
        await asyncio.sleep(FIRMWARE_CHECK_DELAY)
        while True:
            await self.check_firmware()
            await asyncio.sleep(FIRMWARE_CHECK_INTERVAL)

    async def check_firmware(self):
        """None or the error"""
        try:
            devices = await firmware.list_devices(self.base_url())
        except Exception as exc:  # noqa: BLE001 - dashboard not ready yet
            self.logger.info(f"ESPHome devices could not be read: {exc}")
            return str(exc)
        self.outdated = firmware.outdated(devices)
        await fhem.readingsSingleUpdateIfChanged(
            self.hash,
            "firmware_outdated",
            ",".join(d["name"] for d in self.outdated) or "none",
            1,
        )
        if not self._updating:
            await self.notify_outdated()
        return None

    async def notify_outdated(self, failed=None):
        names = [f"{d['name']}:{d['deployed']}" for d in self.outdated]
        if failed is None and names == self._notified:
            return
        self._notified = names
        if not names:
            await notify.withdraw(self.hash, "firmware")
            return
        n = len(names)
        current = self.outdated[0]["current"]
        lines = [
            f"- {d['label']}: {d['deployed']} → {d['current']}" for d in self.outdated
        ]
        if failed:
            lines = [failed, ""] + lines
        await notify.publish(
            self.hash,
            "firmware",
            {
                "DE": f"ESPHome {current}: {n} Gerät{'e' if n > 1 else ''} "
                "mit älterer Firmware",
                "EN": f"ESPHome {current}: {n} device{'s' if n > 1 else ''} "
                "with older firmware",
            },
            "\n".join(lines),
            level="error" if failed else "info",
            revision=" ".join(sorted(names)),
            actions=[
                notify.action(
                    {"DE": "Aktualisieren", "EN": "Update"},
                    f"set {self.hash['NAME']} update_firmware",
                )
            ],
        )

    async def set_check_firmware(self, hash, params):
        self.create_async_task(self.check_firmware())

    async def set_update_firmware(self, hash, params):
        if self._updating:
            return "An update is already running"
        self.create_async_task(self.update_firmware())

    async def update_firmware(self):
        self._updating = True
        failed = []
        try:
            if await self.check_firmware() is not None:
                return
            devices = list(self.outdated)
            for number, device in enumerate(devices, 1):
                await notify.publish(
                    self.hash,
                    "firmware",
                    {
                        "DE": f"ESPHome: {device['label']} wird aktualisiert "
                        f"({number}/{len(devices)})",
                        "EN": f"ESPHome: updating {device['label']} "
                        f"({number}/{len(devices)})",
                    },
                    level="info",
                    revision=self._notified and " ".join(sorted(self._notified)),
                    progress=True,
                )
                code, lines = await self.upload(device)
                if code != 0:
                    failed.append(device["label"])
                    self.logger.error(
                        f"ESPHome update of {device['name']} failed: "
                        + " | ".join(lines[-5:])
                    )
        finally:
            self._updating = False
        await asyncio.sleep(UPDATE_SETTLE)
        await self.check_firmware()
        if failed:
            await self.notify_outdated(
                failed=f"Update failed: {', '.join(failed)} (see fhempy log)"
            )

    async def upload(self, device):
        try:
            return await firmware.upload(self.base_url(), device["configuration"])
        except Exception as exc:  # noqa: BLE001 - next device
            return 1, [str(exc)]
