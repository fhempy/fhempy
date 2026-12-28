"""
One shared Bluetooth LE scan for all modules of this fhempy instance.

An adapter can only run one discovery at a time and every scan disturbs WiFi
and connected Bluetooth devices, especially on the combined chip of a
Raspberry Pi. Modules don't scan on their own, they register a callback and
get every advertisement:

    scanner = BleScanner.get_instance(logger)
    scanner.add_callback(callback)          # callback(device, advertisement)
    scanner.remove_callback(callback)

It scans the default adapter, add_callback(..., adapter="hci1") scans that
adapter as well. ble_monitor gets its advertisements from here too, no module
opens its own scan (two scans on one adapter change each other's settings).

The scan runs continuously, passive (only listening) where BlueZ supports
advertisement monitors, active otherwise. A passive scan doesn't get the names
some devices only send on request, therefore a short active scan runs every
15 minutes. ESPHome Bluetooth proxies (core/ble_proxy) send their
advertisements to the same callbacks. While a module connects to a device the scan pauses
(async with scanner.paused()). After the Bluetooth recovery had to reset an
adapter, or with mode "interval", it only scans 10s every 5 minutes.
"""

import asyncio
import contextlib
import platform
import re
import time

from bleak import BleakScanner
from bleak.exc import BleakError

from .. import utils
from . import ble_proxy

MODE_CONTINUOUS = "continuous"
MODE_INTERVAL = "interval"

INTERVAL_SCAN_TIME = 10
DEFAULT_INTERVAL = 300
ACTIVE_REFRESH = 900
# back to continuous scanning after a recovery
RECOVERY_FALLBACK = 3600
NO_ADAPTER_RETRY = 600
# bleak imports its BlueZ backend (dbus_fast) on the first BleakScanner or
# BleakClient, that takes more than a second on a Raspberry Pi
BACKEND_MODULES = (
    "bleak.backends.bluezdbus.scanner",
    "bleak.backends.bluezdbus.client",
)
# another program (or ble_monitor) scans on the adapter right now
BUSY_RETRY = 60
# devices seen within this time are found without scanning again
RECENT_MAX_AGE = 60
# try passive again, e.g. after BlueZ was restarted with --experimental
PASSIVE_RETRY = 3600

PASSIVE_NEEDS_EXPERIMENTAL = "experimental"
PASSIVE_NEEDS_KERNEL = "kernel"
# starts bluetoothd with --experimental, also after a reboot
EXPERIMENTAL_COMMAND = (
    'B="$(ls /usr/libexec/bluetooth/bluetoothd /usr/lib/bluetooth/bluetoothd '
    '2>/dev/null | head -n1)" && [ -n "$B" ] && '
    "sudo mkdir -p /etc/systemd/system/bluetooth.service.d && "
    "printf '[Service]\\nExecStart=\\nExecStart=%s --experimental\\n' \"$B\" | "
    "sudo tee /etc/systemd/system/bluetooth.service.d/fhempy-experimental.conf "
    ">/dev/null && sudo systemctl daemon-reload && sudo systemctl restart bluetooth"
)


def kernel_supports_passive(release=None):
    """Passive scans need Linux 5.10 or newer."""
    match = re.match(r"(\d+)\.(\d+)", release or platform.release())
    if not match:
        return True
    return (int(match.group(1)), int(match.group(2))) >= (5, 10)


def passive_problem(error):
    """Why a passive scan failed: PASSIVE_NEEDS_EXPERIMENTAL,
    PASSIVE_NEEDS_KERNEL or '' (unknown)."""
    if not kernel_supports_passive():
        return PASSIVE_NEEDS_KERNEL
    text = str(error)
    if "experimental" in text or "AdvertisementMonitor" in text:
        return PASSIVE_NEEDS_EXPERIMENTAL
    return ""


def _passive_args():
    """BlueZ advertisement monitor patterns matching (nearly) all devices."""
    from bleak.args.bluez import OrPattern
    from bleak.assigned_numbers import AdvertisementDataType

    return {
        "or_patterns": [
            OrPattern(0, AdvertisementDataType.FLAGS, bytes([flags]))
            for flags in (0x02, 0x06, 0x1A)
        ]
    }


class BleScanner:
    instance: "BleScanner" = None

    @staticmethod
    def get_instance(logger) -> "BleScanner":
        if BleScanner.instance is None:
            BleScanner.instance = BleScanner(logger)
        return BleScanner.instance

    @staticmethod
    def running_instance() -> "BleScanner":
        """The scanner if a module uses it, None otherwise."""
        scanner = BleScanner.instance
        if scanner is not None and scanner._callbacks:
            return scanner
        return None

    def __init__(self, logger):
        self.logger = logger
        self._callbacks = []
        self._local_only = set()
        # callback -> additional adapter (e.g. "hci1") it needs
        self._adapters = {}
        # address -> {adapter: (BLEDevice, rssi, time)}
        self._recent = {}
        # adapters the running scan listens on, None is the default adapter
        self._listening = set()
        # find_device() calls waiting for an advertisement
        self._waiters = []
        self._task = None
        self._pause_count = 0
        # counts the pauses, a waiter knows if the scan paused meanwhile
        self._pauses = 0
        self._changed = asyncio.Event()
        self._mode = MODE_CONTINUOUS
        self._interval = DEFAULT_INTERVAL
        self._fallback_until = 0
        self._passive_supported = True
        self._passive_failed = 0
        self._last_active = 0
        self._refresh = False
        # why the passive scan doesn't work, see passive_problem()
        self.passive_problem = ""
        self._passive_logged = False
        self._state_callbacks = []
        self._errors = utils.ErrorLogger(logger)
        self.scanning = ""

    # --- API for modules ---

    def add_callback(self, callback, proxies=True, adapter=None):
        """proxies=False: only advertisements of the local adapters, for
        libraries which connect via BlueZ themselves (aiohomekit).
        adapter: scan this adapter (e.g. "hci1") as well, the default adapter
        is always scanned. The callback gets the advertisements of all
        adapters, see seen_by()."""
        if callback not in self._callbacks:
            self._callbacks.append(callback)
        if not proxies:
            self._local_only.add(callback)
        adapter = normalize_adapter(adapter)
        if self._adapters.get(callback) != adapter:
            if adapter:
                self._adapters[callback] = adapter
            else:
                self._adapters.pop(callback, None)
            # restart the scan with the new adapters
            self._changed.set()
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run(), name="ble_scanner")

    def remove_callback(self, callback):
        if callback in self._callbacks:
            self._callbacks.remove(callback)
        self._local_only.discard(callback)
        if self._adapters.pop(callback, None):
            self._changed.set()
        if not self._callbacks and self._task is not None:
            self._task.cancel()
            self._task = None

    def add_state_callback(self, callback):
        """callback() is called when passive_problem changes"""
        if callback not in self._state_callbacks:
            self._state_callbacks.append(callback)

    def remove_state_callback(self, callback):
        if callback in self._state_callbacks:
            self._state_callbacks.remove(callback)

    def _set_passive_problem(self, problem):
        if problem == self.passive_problem:
            return
        self.passive_problem = problem
        for callback in list(self._state_callbacks):
            try:
                callback()
            except Exception:
                self.logger.exception("Failed to handle Bluetooth scan state")

    def set_mode(self, mode, interval=DEFAULT_INTERVAL):
        self._mode = mode
        self._interval = max(INTERVAL_SCAN_TIME, interval)
        self._changed.set()

    def refresh_names(self):
        """A short active scan now, e.g. because the user looks for a new
        device: some only tell their name when they are asked."""
        self._refresh = True
        self._changed.set()

    def recent_device(self, address, max_age=RECENT_MAX_AGE, adapter=None):
        """(BLEDevice, rssi) seen within max_age seconds, otherwise None.
        adapter (e.g. "hci1"): only what this adapter received, None: the
        adapter with the best signal."""
        per_adapter = self._recent.get(address.upper()) or {}
        if adapter:
            entries = [per_adapter.get(adapter_name(adapter))]
        else:
            entries = list(per_adapter.values())
        limit = time.monotonic() - max_age
        fresh = [e for e in entries if e is not None and e[2] >= limit]
        if not fresh:
            return None
        best = max(fresh, key=lambda e: (e[1] if e[1] is not None else -999, e[2]))
        return best[0], best[1]

    def listens_on(self, adapter):
        """True if the shared scan receives the advertisements of this local
        adapter right now (None: the default adapter). A module then waits
        for the advertisement (wait_for_device) instead of scanning itself."""
        if self._task is None or self._task.done() or self._pause_count:
            return False
        return normalize_adapter(adapter) in self._listening

    def scans_adapter(self, adapter):
        """True if the shared scan uses this adapter (when it isn't paused),
        a scan of its own would disturb it."""
        if self._task is None or self._task.done():
            return False
        name = normalize_adapter(adapter)
        return name is None or name in self.adapters

    async def wait_for_device(self, address, adapter=None, timeout=30):
        """Waits for an advertisement of address received by adapter (None:
        any local adapter) through the shared scan, no second scan.
        Returns ((BLEDevice, rssi) or None, adapter_quiet): adapter_quiet is
        True only if the adapter was scanned all the time and received
        nothing at all, a hint that the adapter doesn't work."""
        loop = asyncio.get_running_loop()
        waiter = {
            "address": address.upper(),
            "adapter": adapter_name(adapter) if adapter else None,
            "future": loop.create_future(),
            "heard": False,
        }
        pauses = self._pauses
        self._waiters.append(waiter)
        try:
            found = await asyncio.wait_for(asyncio.shield(waiter["future"]), timeout)
            return found, False
        except asyncio.TimeoutError:
            quiet = (
                not waiter["heard"]
                and self._pauses == pauses
                and self.listens_on(adapter)
            )
            return None, quiet
        finally:
            self._waiters.remove(waiter)

    @contextlib.asynccontextmanager
    async def paused(self):
        """Stops the scan while connecting, some adapters can't do both."""
        self._pause_count += 1
        self._pauses += 1
        self._changed.set()
        try:
            yield
        finally:
            self._pause_count -= 1
            self._changed.set()

    def adapter_recovered(self):
        """The Bluetooth recovery had to reset an adapter, scan less."""
        self._fallback_until = time.monotonic() + RECOVERY_FALLBACK
        self._changed.set()

    @property
    def adapters(self):
        """Adapters scanned besides the default one, sorted."""
        return sorted(set(self._adapters.values()))

    @property
    def interval(self):
        return self._interval

    @property
    def effective_mode(self):
        if self._mode == MODE_INTERVAL or time.monotonic() < self._fallback_until:
            return MODE_INTERVAL
        return MODE_CONTINUOUS

    # --- scanning ---

    def _detection(self, device, advertisement):
        address = device.address.upper()
        adapter = adapter_of(device)
        self._recent.setdefault(address, {})[adapter] = (
            device,
            advertisement.rssi,
            time.monotonic(),
        )
        for waiter in self._waiters:
            if waiter["adapter"] and waiter["adapter"] != adapter:
                continue
            waiter["heard"] = True
            if waiter["address"] == address and not waiter["future"].done():
                waiter["future"].set_result((device, advertisement.rssi))
        for callback in list(self._callbacks):
            try:
                callback(device, advertisement)
            except Exception:
                self.logger.exception("Failed to handle Bluetooth advertisement")

    def proxy_detection(self, device, advertisement):
        """An advertisement received by an ESPHome Bluetooth proxy
        (core/ble_proxy). Not in recent_device(), that's only for the local
        adapters, ble_proxy knows the devices of the proxies."""
        for callback in list(self._callbacks):
            if callback in self._local_only:
                continue
            try:
                callback(device, advertisement)
            except Exception:
                self.logger.exception("Failed to handle Bluetooth advertisement")

    def _cleanup_recent(self):
        limit = time.monotonic() - 10 * RECENT_MAX_AGE
        for address, per_adapter in list(self._recent.items()):
            for adapter in [a for a, v in per_adapter.items() if v[2] < limit]:
                del per_adapter[adapter]
            if not per_adapter:
                del self._recent[address]

    async def _wait_changed(self, timeout):
        """Waits for a change (pause, mode) or the timeout, the caller checks
        the state afterwards. A change set before waiting isn't lost."""
        try:
            await asyncio.wait_for(self._changed.wait(), max(0, timeout))
        except asyncio.TimeoutError:
            pass
        self._changed.clear()

    async def _run(self):
        await load_backend()
        while True:
            try:
                self._cleanup_recent()
                if self._pause_count:
                    self.scanning = "paused"
                    await self._wait_changed(30)
                    continue
                if self.effective_mode == MODE_INTERVAL:
                    await self._scan(active=True, duration=INTERVAL_SCAN_TIME)
                    self.scanning = f"every {self._interval}s"
                    await self._wait_changed(self._interval)
                    continue
                if (
                    not self._passive_supported
                    and time.monotonic() - self._passive_failed > PASSIVE_RETRY
                ):
                    self._passive_supported = True
                if not self._passive_supported:
                    await self._scan(active=True, duration=ACTIVE_REFRESH)
                elif (
                    self._refresh
                    or time.monotonic() - self._last_active > ACTIVE_REFRESH
                ):
                    # names of some devices only come with an active scan
                    await self._scan(active=True, duration=INTERVAL_SCAN_TIME)
                else:
                    await self._scan(active=False, duration=ACTIVE_REFRESH)
            except asyncio.CancelledError:
                self.scanning = ""
                raise
            except Exception as exc:
                if "InProgress" in str(exc):
                    self.scanning = "busy"
                    self._errors.failed(
                        "Bluetooth adapter is busy, another program scans "
                        f"right now, retry in {BUSY_RETRY}s",
                        traceback=False,
                    )
                    await self._wait_changed(BUSY_RETRY)
                    continue
                if "No Bluetooth adapters" in str(exc) or "not found" in str(exc):
                    self.scanning = "no adapter"
                    if ble_proxy.active():
                        # only ESPHome Bluetooth proxies, that's fine
                        self.scanning = "proxies only"
                        await self._wait_changed(NO_ADAPTER_RETRY)
                        continue
                else:
                    self.scanning = "failed"
                self._errors.failed(
                    f"Bluetooth scan failed, retry in {NO_ADAPTER_RETRY}s"
                )
                await self._wait_changed(NO_ADAPTER_RETRY)

    def _passive_failed_with(self, exc):
        self._passive_supported = False
        self._passive_failed = time.monotonic()
        problem = passive_problem(exc)
        if problem != self.passive_problem or not self._passive_logged:
            self._passive_logged = True
            if problem == PASSIVE_NEEDS_EXPERIMENTAL:
                self.logger.warning(
                    "BlueZ runs without --experimental, Bluetooth is scanned "
                    "actively. Run once to scan passively: " + EXPERIMENTAL_COMMAND
                )
            else:
                self.logger.info(
                    f"Passive Bluetooth scan not possible ({exc}), scan active"
                )
        self._set_passive_problem(problem)

    def _new_scanner(self, active, adapter):
        kwargs = {"adapter": adapter} if adapter else {}
        if active:
            return BleakScanner(self._detection, scanning_mode="active", **kwargs)
        return BleakScanner(
            self._detection, scanning_mode="passive", bluez=_passive_args(), **kwargs
        )

    async def _start_extra(self, active, adapter):
        """Scanner of an additional adapter, None if it can't scan (it
        mustn't stop the scan of the default adapter)."""
        try:
            scanner = self._new_scanner(active, adapter)
            await scanner.start()
            return scanner
        except Exception as exc:
            if not active:
                try:
                    scanner = self._new_scanner(True, adapter)
                    await scanner.start()
                    return scanner
                except Exception as exc2:
                    exc = exc2
            self._errors.failed(
                f"Bluetooth scan on {adapter} failed: {exc}", traceback=False
            )
            return None

    async def _start_extras(self, active, adapters):
        """The started scanners and the adapters they scan."""
        extra = []
        listening = []
        for adapter in adapters:
            started = await self._start_extra(active, adapter)
            if started is not None:
                extra.append(started)
                listening.append(adapter)
        return extra, listening

    async def _scan(self, active, duration):
        """Scans until duration is over, the mode changes or a pause starts."""
        try:
            scanner = self._new_scanner(active, None)
        except (BleakError, ImportError, ValueError) as exc:
            if active:
                raise
            self._passive_failed_with(exc)
            return
        mode = self.effective_mode
        adapters = self.adapters
        try:
            await scanner.start()
        except BleakError as exc:
            if not active:
                # e.g. BlueZ without --experimental or an old kernel
                self._passive_failed_with(exc)
                return
            raise
        extra, listening = await self._start_extras(active, adapters)
        self._listening = {None} | {normalize_adapter(a) for a in listening}
        if not active:
            self._set_passive_problem("")
        self.scanning = "active" if active else "passive"
        self._errors.success()
        if active:
            self._refresh = False
            self._last_active = time.monotonic()
        try:
            end = time.monotonic() + duration
            while (
                time.monotonic() < end
                and not self._pause_count
                and self.effective_mode == mode
                and self.adapters == adapters
                and (active or not self._refresh)
            ):
                await self._wait_changed(end - time.monotonic())
        finally:
            self._listening = set()
            for running in [scanner] + extra:
                try:
                    await running.stop()
                except Exception:
                    self.logger.debug("Failed to stop Bluetooth scan", exc_info=True)


def normalize_adapter(adapter):
    """ "hci1" for 1, "1" or "hci1", None for the default adapter (hci0)."""
    if adapter is None or adapter == "":
        return None
    name = str(adapter)
    if name.isdigit():
        name = f"hci{name}"
    return None if name == "hci0" else name


def adapter_name(adapter):
    """ "hci0" for None, 0, "0" or "hci0", like the names of the adapters."""
    return normalize_adapter(adapter) or "hci0"


def adapter_of(device):
    """The local adapter (e.g. "hci0") which received the device, from its
    BlueZ object path /org/bluez/hci0/dev_..., "hci0" if unknown."""
    details = device.details if isinstance(device.details, dict) else {}
    match = re.search(r"/(hci\d+)(/|$)", str(details.get("path", "")))
    return match.group(1) if match else "hci0"


def address_type(device):
    """1 for a random, 0 for a public address (BlueZ AddressType)."""
    details = device.details if isinstance(device.details, dict) else {}
    props = details.get("props") or {}
    return 1 if props.get("AddressType") == "random" else 0


def paused():
    """Pauses the shared scan if it runs, for connecting to a device."""
    scanner = BleScanner.running_instance()
    if scanner is None:
        return contextlib.nullcontext()
    return scanner.paused()


def seen_by(device, adapter):
    """The device was received by this adapter (e.g. hci0), None: any."""
    if not adapter:
        return True
    details = device.details if isinstance(device.details, dict) else {}
    return f"/{adapter}/" in str(details.get("path", ""))


async def load_backend():
    """Import bleak's backend in a thread instead of on the event loop"""
    if platform.system() != "Linux":
        return
    for name in BACKEND_MODULES:
        await utils.import_module(name)
