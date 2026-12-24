# Oral-B toothbrush

Oral-B Bluetooth toothbrushes (iO, Genius, Genius X, Smart, Pro, Triumph) in FHEM: live brushing time, mode, pressure and pacer sector while you brush, battery, the last brushing session and the settings of the brush.

No Oral-B account, no cloud. The Oral-B app and the iO Sense charger keep working.

## Set up

Autodiscovery finds the brush as soon as it sends (press a button): click **Set up**. Or define it yourself:

```
define toothbrush fhempy oralb AA:BB:CC:DD:EE:FF
```

The brush is received by the local Bluetooth adapter and by [ESPHome Bluetooth proxies](../esphome_ble_proxy/README.md), whichever is closer.

## How it works

While you brush, the values come from the Bluetooth advertisements of the brush, fhempy doesn't connect. The brush accepts only one connection at a time, so fhempy only connects shortly:

- 5 seconds after brushing: battery, the last session and the settings
- every 6 hours while the brush is awake (charging): battery (`attr battery_interval`)
- when you change a setting

A setting changed while the brush sleeps waits (reading `pending_settings`) and is written as soon as the brush sends again, e.g. when you pick it up or put it on the charger. Every setting is read back after writing, the result is in the reading `last_setting`.

## Settings (set)

Settings work with iO brushes. Older brushes only show their values.

| Command | Description |
|---|---|
| `ring_color <colour>` | Colour of the light ring: white, yellow, orange, blue, turquoise, pink (or `#RRGGBB` LED levels) |
| `brushing_time <seconds> [sectors]` | Brushing time, split evenly over the sectors of the pacer, e.g. `set toothbrush brushing_time 120` |
| `pacer <s,s,...>` | Seconds per sector, e.g. `set toothbrush pacer 30,30,30,30` |
| `brushing_modes <mode,...>` | Modes of the mode button in this order, e.g. `daily_clean,sensitive,intense` |
| `brush_head_reminder on\|off` | Brush head replacement reminder on the display |
| `brush_head_replaced` | A new brush head is on, its counter starts again |
| `sync_time` | Sets the clock of the brush |
| `refresh` | Reads battery, last session and settings the next time the brush is awake |
| `cancel_pending` | Forgets settings which are still waiting for the brush |

## Readings

| Reading | Description |
|---|---|
| `state` | idle, running, off (after brushing), charging, sleeping, ... |
| `mode` | Current brushing mode |
| `brushing_time` | Seconds brushed in the current session |
| `pressure` | normal, high or none (not brushing) |
| `sector`, `sectors` | Pacer sector while brushing and number of sectors |
| `smiley` | Face on the display after brushing |
| `sessions_today` | Brushing sessions today (at least 10 seconds). A session fhempy didn't receive is counted when it is read from the brush (only the last one is stored) |
| `last_brushed` | End of the last brushing session |
| `batteryPercent`, `battery` | Battery in % and ok/low |
| `battery_runtime` | Brushing minutes left on this charge (iO) |
| `last_session_start`, `last_session_duration`, `last_session_target`, `last_session_mode`, `last_session_high_pressure`, `last_session_battery` | The last session stored in the brush (iO): start, seconds brushed, target, mode, seconds with too much pressure, battery at the end |
| `brushing_modes`, `pacer`, `brushing_target`, `ring_color` | Current settings |
| `brush_head_reminder`, `brush_head_days_left`, `brush_head_minutes_left` | Brush head replacement |
| `clock`, `clock_offset` | Clock of the brush and its difference in seconds |
| `model`, `protocol`, `firmware`, `rssi` | Brush details |
| `pending_settings`, `last_setting` | Settings waiting for the brush and the result of the last one |

## Attributes

| Attribute | Description |
|---|---|
| `read_after_brushing` | on (default): connect shortly after brushing. off: only advertisements and set commands, e.g. if the iO Sense charger should always get the brush first |
| `battery_interval` | Read the battery every this many hours while the brush is awake, 0 = only after brushing (default 6) |

## Notes

- Close the Oral-B app while fhempy changes a setting, the brush accepts only one connection.
- The protocol is based on the open source projects [oralb-ble](https://github.com/Bluetooth-Devices/oralb-ble), [ha-oralb-ble](https://github.com/straficchio/ha-oralb-ble) and [oralb-ha](https://github.com/thomasgregg/oralb-ha). Writing settings isn't documented by Oral-B: if a setting shows "not accepted by the brush", please open an issue with the model and firmware readings.
