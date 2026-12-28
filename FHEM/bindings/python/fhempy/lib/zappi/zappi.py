import asyncio
import datetime
import functools
import time

import httpx

from .. import fhem, generic, utils
from pymyenergi import HOUR, connection as myenergi_connection
from pymyenergi.connection import Connection
from pymyenergi.zappi import Zappi
from pymyenergi.harvi import Harvi

# seconds between two requests of the energy of today
ENERGY_INTERVAL = 600


class _SharedSslHttpx:
    """httpx for pymyenergi: every client gets the same SSL context"""

    def __init__(self, ssl_context):
        self._ssl_context = ssl_context
        # the name pymyenergi calls: httpx.AsyncClient
        self.__dict__["AsyncClient"] = functools.partial(
            httpx.AsyncClient, verify=ssl_context
        )

    def __getattr__(self, name):
        return getattr(httpx, name)


async def share_ssl_context():
    """pymyenergi opens a new httpx client for every request and each one
    loads all CA certificates on the event loop (about a second on a
    Raspberry Pi). Load them once, in a thread."""
    if isinstance(myenergi_connection.httpx, _SharedSslHttpx):
        return
    context = await utils.run_blocking(functools.partial(httpx.create_ssl_context))
    myenergi_connection.httpx = _SharedSslHttpx(context)


class zappi(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)
        self.zappi_box = None
        self.harvis = []
        self.harvi_serials = []
        self._energy_day = None
        self._energy_read = 0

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
            "charge_mode": {
                "args": ["charge_mode"],
                "argsh": ["charge_mode"],
                "params": {"charge_mode": {"default": "Stopped", "optional": False}},
                "options": "Fast,Eco,Eco+,Stopped",
            },
            "green_energy_ratio": {"args": ["green_energy"], "options": "slider,0,10,100"},
            
           
        }
        await self.set_set_config(set_config)

        if len(args) < 5:
            return "Usage: define myZappiBox fhempy zappi serialnumber API_Key [harvi1] [harvi2] ... [harviN] \n [hari1] ... [harviN] are optional harvi serials"
        
        self.serialNo = args[3]
        self.Apikey = args[4]
        
        #get harvi serials from args
        if len(args) > 5:
            self.harvi_serials = args[5:]

        self.create_async_task(self.setup_connection())

    async def setup_connection(self):
            """
            Sets up the connection to the Zappi device and initializes the Zappi and Harvi objects.
            """
                
            await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "connecting",1)

            await share_ssl_context()
            conn = Connection(self.serialNo, self.Apikey)
            while True:
                try:
                    zappi_serial = await self.find_zappi_serial(conn)
                    self._errors.success(key="connect")
                    break
                except Exception:
                    self._errors.failed(
                        "Failed to query myenergi devices, retrying in the background",
                        key="connect",
                    )
                    await fhem.readingsSingleUpdateIfChanged(
                        self.hash, "state", "error", 1
                    )
                    await self._errors.wait(60, key="connect")
            if zappi_serial is None:
                self.logger.error(
                    f"No zappi found for hub {self.serialNo}, check serial and API key"
                )
                await fhem.readingsSingleUpdateIfChanged(
                    self.hash, "state", "no zappi found", 1
                )
                return
            self.zappi_box = Zappi(conn, zappi_serial)
           
            #iterate through harvi serials and create harvi objects
            for serial in self.harvi_serials:
                self.harvis.append(Harvi(conn, serial)) 

            if self.zappi_box != None:
                await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "connected",1)
                await self.zappi_box.refresh()
                            
                await fhem.readingsSingleUpdateIfChanged(self.hash, "zappi_serial", self.zappi_box.serial_number, 1)
                await fhem.readingsSingleUpdateIfChanged(self.hash, "zappi_firmware_version", self.zappi_box.firmware_version, 1)

                # add harvi serial numbers for every single harvi 
                for harvi in self.harvis:
                    await harvi.refresh()
                    harviname = ''.join(e for e in harvi.ct1.name if e.isalnum())
                    await fhem.readingsSingleUpdateIfChanged(self.hash, "harvi_serial_" + harviname, harvi.serial_number, 1)
                    await fhem.readingsSingleUpdateIfChanged(self.hash, "harvi_firmware_" + harviname, harvi.firmware_version, 1)
                
                await self.update_zappi_data()
            else:
                await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "disconnected", 1)

      

    async def find_zappi_serial(self, conn):
        """
        Returns the serial number of the zappi connected to the hub.

        The serial used for authentication is the hub serial. For a zappi v2
        with built-in hub it equals the zappi serial, for a zappi v1 with
        external hub it differs, therefore the zappi serial is looked up.
        """
        response = await conn.get("/cgi-jstatus-*")
        zappi_serials = []
        for group in response if isinstance(response, list) else [response]:
            if not isinstance(group, dict):
                continue
            for device in group.get("zappi") or []:
                if "sno" in device:
                    zappi_serials.append(str(device["sno"]))
        if str(self.serialNo) in zappi_serials:
            return str(self.serialNo)
        if zappi_serials:
            self.logger.info(
                f"Using zappi {zappi_serials[0]} found at hub {self.serialNo}"
            )
            return zappi_serials[0]
        return None

    # FHEM FUNCTION
    async def Set(self, hash, args, argsh):
        if len(args) > 1 and args[1] in self._conf_set and self.zappi_box is None:
            return (
                "Not connected to the zappi yet, please check serial number, "
                "API key and state"
            )
        try:
            return await super().Set(hash, args, argsh)
        except Exception as exc:
            return "Request to myenergi failed: " + utils.describe_exception(exc)

    async def set_green_energy_ratio(self, hash, params):
        # update green energy ratio
        green_eng = params["green_energy"]
        await fhem.readingsSingleUpdate(hash, "green_energy_min", green_eng, 1)
        await self.zappi_box.set_minimum_green_level(green_eng)
        
    async def long_running_task(self):
        await asyncio.sleep(30)
        await fhem.readingsSingleUpdate(self.hash, "state", "long running off", 1)

    async def set_charge_mode(self, hash, params):
        # set charge mode
        mode = params["charge_mode"]
        #self.zappi_box.refresh
        await self.zappi_box.set_charge_mode(mode)
        await fhem.readingsSingleUpdate(self.hash, "charge_mode", mode, 1)

   
        

    async def refresh_energy(self):
        """energy since midnight, a request of its own: the values stayed 0
        without it"""
        midnight = datetime.datetime.now().astimezone().replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        if (
            self._energy_day == midnight
            and time.monotonic() - self._energy_read < ENERGY_INTERVAL
        ):
            return
        try:
            await self.zappi_box.refresh_history_data(
                midnight.astimezone(datetime.timezone.utc), 24, HOUR
            )
            self._energy_day = midnight
            self._energy_read = time.monotonic()
            self._errors.success(key="energy")
        except Exception:
            self._errors.failed("Failed to read the energy of today", key="energy")

    async def update_zappi_data(self):
            """
            Updates the readings of the Zappi device and its associated Harvi devices.
            """
            while True:
                
                try:
                    await self.zappi_box.refresh()
                    await self.refresh_energy()

                    # Update Zappi readings
                    await fhem.readingsBeginUpdate(self.hash)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "operating_status", self.zappi_box.status)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "plug_status", self.zappi_box.plug_status)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "green_energy_min", self.zappi_box.minimum_green_level)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "green_energy_total", self.zappi_box.energy_green)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "energy_total", self.zappi_box.energy_total)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "energy_today", self.zappi_box.energy_total)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "firmware_update_available", self.zappi_box.update_available)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "charge_mode", self.zappi_box.charge_mode)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "locked", self.zappi_box.locked)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "lock_when_plugged", self.zappi_box.lock_when_pluggedin)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "lock_when_unplugged", self.zappi_box.lock_when_unplugged)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "charge_when_locked", self.zappi_box.charge_when_locked)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "charge_session_allowed", self.zappi_box.charge_session_allowed)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "power_grid", self.zappi_box.power_grid)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "power_generated", self.zappi_box.power_generated)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "smart_boosted_energy", self.zappi_box.boost_amount)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "power_ct1", self.zappi_box.ct1.power)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "power_ct2", self.zappi_box.ct2.power)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "power_ct3", self.zappi_box.ct3.power)
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "power_total", self.zappi_box.ct1.power + self.zappi_box.ct2.power + self.zappi_box.ct3.power)

                    # Iterate over the Harvi devices and update readings
                    for harvi in self.harvis:
                        await harvi.refresh()
                        harviname = ''.join(e for e in harvi.ct1.name if e.isalnum())
                        await fhem.readingsBulkUpdateIfChanged(self.hash, harviname + "_CT1", harvi.ct1.power)
                        await fhem.readingsBulkUpdateIfChanged(self.hash, harviname + "_CT2", harvi.ct2.power)
                        await fhem.readingsBulkUpdateIfChanged(self.hash, harviname + "_CT3", harvi.ct3.power)
                        
                       
                    """
                    if self.zappi_box.smart_boost_start_hour > -1:
                        smartBoostStart = self.zappi_box.smart_boost_start_hour + ":" + self.zappi_box.smart_boost_start_minute
                        await fhem.readingsBulkUpdateIfChanged(self.hash, "smart_boost_start",  smartBoostStart)
                    else:
                        await fhem.readingsBulkUpdateIfChanged(self.hash, "smart_boost_start",  "not set")
                    """
                    await fhem.readingsBulkUpdateIfChanged(self.hash, "smart_boost_amount", self.zappi_box.smart_boost_amount)
                    await fhem.readingsEndUpdate(self.hash, 1)
                    self._errors.success()
                except Exception:
                    self._errors.failed("Failed to update zappi readings")
                    
                
                
                await self._errors.wait(self._attr_interval)

    