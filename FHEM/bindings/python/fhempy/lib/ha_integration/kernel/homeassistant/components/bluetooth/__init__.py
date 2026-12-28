"""Bluetooth without an adapter: only one program should scan, that's fhempy.
It sends the advertisements it receives (bluetooth.py), they arrive here like
the ones of a remote scanner. Connections to devices are not possible.

The other files of this package are the original ones of Home Assistant.
"""

from pkgutil import extend_path

__path__ = extend_path(__path__, __name__)

import time  # noqa: E402

from bleak_retry_connector import BleakSlotManager  # noqa: E402
from bluetooth_adapters import BluetoothAdapters  # noqa: E402
from bluetooth_data_tools import (  # noqa: E402
    monotonic_time_coarse as MONOTONIC_TIME,  # noqa: F401
)
import habluetooth  # noqa: E402
from habluetooth import (  # noqa: E402, F401
    FALLBACK_MAXIMUM_STALE_ADVERTISEMENT_SECONDS,
    BaseHaRemoteScanner,
    BaseHaScanner,
    BluetoothReachabilityIntent,
    BluetoothScannerDevice,
    BluetoothScanningMode,
    HaBluetoothConnector,
    set_manager,
)
import habluetooth.manager  # noqa: E402
from home_assistant_bluetooth import (  # noqa: E402, F401
    BluetoothServiceInfo,
    BluetoothServiceInfoBleak,
)

from . import passive_update_processor  # noqa: E402
from .api import *  # noqa: E402, F403
from .const import DOMAIN, SOURCE_LOCAL  # noqa: E402, F401
from .manager import HomeAssistantBluetoothManager  # noqa: E402
from .match import BluetoothCallbackMatcher, IntegrationMatcher  # noqa: E402, F401
from .models import (  # noqa: E402, F401
    BluetoothCallback,
    BluetoothCallbackReplay,
    BluetoothChange,
)
from .storage import BluetoothStorage  # noqa: E402

SOURCE = "fhempy"
DATA_SCANNER = "fhempy_bluetooth"


class NoAdapters(BluetoothAdapters):
    """fhempy uses them"""

    adapters = {}
    default_adapter = ""


class NoManagement:
    """The library would open the adapters to reset them"""

    def __init__(self, *args, **kwargs):
        pass

    async def setup(self):
        raise PermissionError


class Scanner(BaseHaRemoteScanner):
    """What fhempy receives"""

    def __init__(self):
        super().__init__(SOURCE, SOURCE, connectable=False)
        self.started = time.monotonic()

    def receive(self, advertisements):
        now = MONOTONIC_TIME()
        for adv in advertisements:
            self._async_on_advertisement(
                adv["address"],
                adv["rssi"],
                adv["name"],
                adv["uuids"],
                {k: bytes.fromhex(v) for k, v in adv["services"].items()},
                {int(k): bytes.fromhex(v) for k, v in adv["manufacturer"].items()},
                adv["tx_power"],
                {},
                now,
            )


def scanner(hass):
    """None if no integration uses Bluetooth"""
    return hass.data.get(DATA_SCANNER)


async def async_setup(hass, config):
    habluetooth.manager.MGMTBluetoothCtl = NoManagement
    storage = BluetoothStorage(hass)
    await storage.async_setup()
    # fhempy starts the setup dialogs, nothing is discovered
    matcher = IntegrationMatcher([])
    matcher.async_setup()
    manager = HomeAssistantBluetoothManager(
        hass, matcher, NoAdapters(), storage, BleakSlotManager()
    )
    set_manager(manager)
    await manager.async_setup()
    await passive_update_processor.async_setup(hass)
    receiver = Scanner()
    receiver.async_setup()
    manager.async_register_hass_scanner(receiver)
    hass.data[DATA_SCANNER] = receiver
    return True
