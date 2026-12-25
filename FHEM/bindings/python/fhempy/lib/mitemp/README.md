# Xiaomi Mi Bluetooth Low Energy Temperature / Humidity Sensor
This module is used to get data from the Xiaomi BLE temperature / humidity sensor (MJ_HT_V1, round display).

The sensor sends its values in Bluetooth advertisements. fhempy receives them through its shared Bluetooth scan, which all Bluetooth modules use, and through ESPHome Bluetooth proxies. The module doesn't connect to the sensor and doesn't run a scan of its own.

## Usage
```
define mi_temphum fhempy mitemp <MAC>
```

## Readings
- `temperature`, `humidity`, `battery`, `rssi`
- `presence` / `state`: `online` while advertisements are received, `offline` when nothing was received for 3 update intervals (at least 15 minutes)

## Attributes
- `update_interval`: write the readings at most every this many seconds (default 1200), the sensor sends every few seconds
- `hci_device`: Bluetooth adapter (default hci0)

The sensor sends the battery level less often than temperature and humidity, it may take a while until the reading shows up.
