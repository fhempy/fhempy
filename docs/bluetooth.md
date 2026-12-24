# Bluetooth

Most Bluetooth modules work without any setup. This page is for more range and for adapters which get stuck.

## ESPHome Bluetooth proxies
An ESP32 with ESPHome's `bluetooth_proxy` extends the range of all Bluetooth LE modules which use the shared scan or bleak (autodiscovery, ble_fitness, ble_presence, ble_monitor, oralb, blue_connect, eq3bt, gfprobt, mitemp2, scooter). Define one [esphome_ble_proxy](../FHEM/bindings/python/fhempy/lib/esphome_ble_proxy/README.md) device per ESP32, ready-made proxies are found by autodiscovery. fhempy connects each device through the adapter or proxy with the best signal.

SMLIGHT SLZB gateways (e.g. SLZB-06MU) with SLZB-OS have their own BLE proxy, which forwards advertisements without replacing the firmware (Zigbee and Thread border router keep working). Define one [smlight_ble_proxy](../FHEM/bindings/python/fhempy/lib/smlight_ble_proxy/README.md) device per gateway. It only receives advertisements (autodiscovery, ble_presence, ble_monitor), connections still need a local adapter or an ESPHome proxy.

## Bluetooth auto recovery
Modules using Bluetooth LE via bleak (ble_fitness, blue_connect, eq3bt, gfprobt, mitemp2) detect a stuck Bluetooth adapter and try to recover it automatically. After 3 failed connection attempts in a row (connect errors, or scans which don't see any device at all) the adapter gets recovered, each time escalating one stage further:
1. Power cycle the adapter via BlueZ D-Bus. No extra permissions needed besides the `bluetooth.conf` policy from the module README.
2. Reset the adapter via [bluetooth-auto-recovery](https://github.com/Bluetooth-Devices/bluetooth-auto-recovery) (MGMT power cycle, USB reset). Requires `CAP_NET_ADMIN` for the fhempy process.
3. Restart bluetoothd via `sudo -n systemctl restart bluetooth`. Requires a sudoers entry.

If bluetoothd doesn't answer on D-Bus at all, it gets restarted right away. Stages without the required permissions are skipped. Two recoveries of the same adapter are at least 5 minutes apart (doubling up to 1 hour while the adapter doesn't recover). The reading `connection_recovery` shows the last recovery of a device.

Allow stage 2 by adding `CAP_NET_ADMIN` to the service which starts fhempy (`fhem` on FHEM installations, `fhempy` on remote peers):
```
sudo systemctl edit fhem
```
```
[Service]
AmbientCapabilities=CAP_NET_ADMIN
```

Allow stage 3 via `sudo visudo` (replace `fhem` with the user running fhempy, e.g. `pi` on remote peers):
```
fhem    ALL=NOPASSWD: /usr/bin/systemctl restart bluetooth
```

[← Back to the README](../README.md)
