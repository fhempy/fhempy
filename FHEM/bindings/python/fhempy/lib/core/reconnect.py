"""Events that tell a module its device is reachable again.

The poll loop of generic.FhemModule (poll()) backs off while a device doesn't
answer. These watchers end the wait as soon as the device shows up again,
so a long backoff doesn't delay the reconnect:

    self.poll(self.update, 300)
    self.reconnect_on_ble_advertisement(mac)   # Bluetooth devices

Modules with their own event (UDP broadcast, zeroconf, MQTT availability)
call self.reconnect_now() from it.
"""

import time

# an advertisement after this many seconds without one: the device is back
BLE_SILENCE = 120


class BleAdvertisementWatch:
    """Calls on_back() when address advertises again after a silence. Only
    registered on the shared Bluetooth scan (core/ble_scanner) while
    started, no scan of its own. A device which advertises but refuses the
    connection triggers on_back() only once per start(), the backoff of the
    poll loop handles the rest."""

    def __init__(self, logger, address, on_back, silence=BLE_SILENCE):
        self.logger = logger
        self.address = address.upper()
        self.on_back = on_back
        self.silence = silence
        self._scanner = None
        self._last = None

    @property
    def active(self):
        return self._scanner is not None

    def start(self):
        if self._scanner is not None:
            return
        self._last = None
        self._scanner = self._shared_scanner()
        self._scanner.add_callback(self._advertisement, proxies=True)

    def _shared_scanner(self):
        # bleak is only installed with the Bluetooth modules
        from . import ble_scanner

        return ble_scanner.BleScanner.get_instance(self.logger)

    def stop(self):
        if self._scanner is None:
            return
        self._scanner.remove_callback(self._advertisement)
        self._scanner = None

    def _advertisement(self, device, advertisement):
        if device.address.upper() != self.address:
            return
        now = time.monotonic()
        last, self._last = self._last, now
        if last is not None and now - last < self.silence:
            return
        self.logger.debug(f"{self.address} advertises again, reconnecting")
        self.on_back()
