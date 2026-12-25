# Xiaomi Mi Flora
This module is used to get data from the Xiaomi Mi Flora plant sensor (Flower care).

The sensor sends temperature, light, moisture and fertility in Bluetooth advertisements. fhempy receives them through its shared Bluetooth scan, which all Bluetooth modules use, and through ESPHome Bluetooth proxies. The module doesn't run a scan of its own.

Only battery and firmware aren't advertised: the module connects shortly once a day to read them (attribute `battery_interval`).

## Usage
```
define mi_plant fhempy miflora <MAC>
```

## Readings
- `temperature`, `light` (lux), `moisture` (%), `fertility` (µS/cm), `rssi`
- `battery`, `firmware`: read once a day
- `presence` / `state`: `online` while advertisements are received, `offline` when nothing was received for 3 update intervals (at least 15 minutes)

## Set
- `update`: write the latest values now and read the battery

## Attributes
- `update_interval`: write the readings at most every this many seconds (default 1200)
- `poll_type`: `interval` (default) or `manual` (readings only with `set update`)
- `battery_interval`: hours between battery reads (default 24), 0 = never
- `hci_device`: Bluetooth adapter (default hci0)
