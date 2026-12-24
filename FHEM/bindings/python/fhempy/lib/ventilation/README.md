# Ventilation hints (ventilation)

Tells for every room when airing helps and when it doesn't, and warns when a window has been open too long. The advice is in readings (for dashboards, DOIF and notify) and, if you want, in the [notification center](../notifications/README.md).

```
define lueften fhempy ventilation
```

Nothing to set up: the module finds the rooms, their sensors and windows by itself.

## What it finds

| | How it is recognised |
|---|---|
| **Room sensors** | devices with a `humidity` or `co2` reading in a FHEM room (attribute `room`) |
| **Windows** | contacts: `contact` reading (Zigbee2MQTT `true`/`false`, HomeMatic `open`/`tilted`/`closed`) or `genericDeviceType contact`. Doors (`genericDeviceType door` or `garage`) only when you list them in `attr windows` |
| **Outside** | the weather device: `openmeteo_weather`, `geosphere`, `Weather`, `PROPLANTA`, `DWD_OpenData`. Or your own sensor with `attr <name> outdoor_sensor <device>` |

Devices are recognised by their readings and their type, never by their name. A humidity sensor which looks like an outdoor sensor by its name or room is only suggested (reading `outdoor_suggestion`), it counts once you set `attr <name> outdoor_sensor <device>`.

If a room has several sensors, the one with the highest humidity counts (the damp corner decides).

## The advice

Relative humidity alone is misleading: cold winter air at 90 % holds much less water than room air at 60 %. The module compares the **absolute humidity** (g of water per m³ of air) inside and outside.

| Advice (`<room>_advice`) | When |
|---|---|
| `ventilate` | humidity at or above `humidity_max` (60 %) and the air outside is drier by at least `min_difference` (1 g/m³), or CO2 at or above `co2_max` (1200 ppm), or the room is warmer than `temperature_max` (25 °C) and it is at least 2 °C cooler outside |
| `airing` | the same, while a window of the room is open |
| `dont_ventilate` | humid room, but the air outside is even more humid (summer): airing would make it worse |
| `keep_closed` | hot room and it is even hotter outside |
| `ok` | nothing to do |
| `unknown` | the room has no values |

An advice ends only when the value is clearly better again (3 % humidity, 150 ppm CO2, 0.5 °C), so it doesn't flicker.

## Windows open too long

With `window_minutes auto` (default) the limit depends on the outdoor temperature: 5 minutes at 0 °C or colder, 10 up to 5 °C, 15 up to 10 °C, 20 up to 15 °C, no warning when it is warmer. Without outdoor temperature the limit is 15 minutes from October to April. A number sets a fixed limit, `0` turns the warning off.

## Messages

With `attr <name> notify all` (default) the notification center shows
- *Bad: airing helps* after the advice lasted `notify_delay` minutes (10). It disappears when you open the window or the air is fine again.
- *Kitchen window open for 10 min* as warning. It disappears when the window is closed.

`notify windows` sends only the window warnings, `notify off` nothing. Phones get the messages if the notification center forwards them to a push device (`attr notifications push <push device>`).

## Readings

| Reading | Meaning |
|---|---|
| `state` | e.g. `Air: Bad; Open too long: Kitchen window` |
| `ventilate` | rooms where airing is advised, comma separated, `none` |
| `windows_open`, `windows_open_too_long` | window devices, comma separated, `none` |
| `outdoor_device`, `outdoor_temperature`, `outdoor_humidity`, `outdoor_abs_humidity` | values outside |
| `<room>_advice`, `<room>_reason` | advice and reason (`humidity`, `co2`, `cooling`, `humid_outside`, `hot_outside`) |
| `<room>_text` | the advice as sentence in your language |
| `<room>_temperature`, `<room>_humidity`, `<room>_abs_humidity`, `<room>_dew_point`, `<room>_co2` | values of the room |
| `<room>_windows_open` | number of open windows |

`<room>` is the FHEM room without umlauts and spaces, e.g. `Kueche` for *Küche*.

`get <name> advice` returns everything as JSON for dashboards. `set <name> rescan` finds the devices again (happens by itself when devices are defined, deleted or get another room).

## Attributes

| Attribute | Default | |
|---|---|---|
| `outdoor_sensor` | weather device | device with outdoor temperature and humidity |
| `windows` | | additional contacts, e.g. doors |
| `exclude_devices` | | sensors or contacts which don't count |
| `rooms` | all | only these FHEM rooms |
| `humidity_max` | 60 | % relative humidity |
| `co2_max` | 1200 | ppm |
| `temperature_max` | 25 | °C |
| `min_difference` | 1.0 | g/m³ |
| `window_minutes` | auto | minutes, `0`: never |
| `notify` | all | `all`, `windows`, `off` |
| `notify_delay` | 10 | minutes |
| `language` | global | `de`, `en` |

Everything is event based: each new value of a sensor, window or the weather evaluates again, a timer only wakes up when a window reaches its limit or an advice lasted long enough for a message.
