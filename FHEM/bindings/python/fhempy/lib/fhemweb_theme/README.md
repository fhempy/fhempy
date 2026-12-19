# Modern FHEMWEB

A modern look for FHEMWEB, for beginners and pros: a sidebar with your rooms, rooms as cards, clear device pages with everything a pro needs, a command bar on **Ctrl+K**, light and dark mode and a layout for phones.

```
define modern_ui fhempy fhemweb_theme
```

Reload the FHEMWEB page, that's it. Nothing in FHEM is changed for it: all your devices, rooms, attributes and the pages of other modules (plots, readingsGroup, DOIF, fhempy pages) stay as they are and keep working inside the new layout. `set modern_ui disable WEB` or the switch in the settings bring back the classic look of an instance, deleting the device removes the look completely. `?fhth=off` in the address shows a single page in the classic look.

<img src="screenshot.png" width="720" alt="Room page with cards">

<img src="screenshot_dark.png" width="720" alt="Device page in dark mode">

## Pages

| Page | What it shows |
|---|---|
| **Room** | Devices as cards with switches, sliders, blind and thermostat controls, summary chips (temperature, lights on, windows, power), scene buttons of LightScene devices and *All off*. Sections come from the `group` attribute; devices without a group are sorted by what they are (genericDeviceType, set commands, readings), not by their name. Plots and readingsGroups are embedded unchanged. |
| **Device** | Controls and all set commands with a command line, today's history from the FileLog, where the device is used (DOIF, notify, FileLog, LightScene ...), tabs for readings, attributes (with explanation, edit, add, delete), internals, the raw definition (edit with `modify`), live events and the log. Favourite, rename, copy and delete at the top. |
| **Command bar** | Ctrl+K, ⌘K or **/**: devices with their switch, rooms, readings, pages and the commandref; `>` runs FHEM commands with suggestions. Same results as the [search](../search/README.md) module. |
| **Events & log** | Live events with filter and pause, the FHEM log, warnings and a command line with Tab completion. |
| **All devices, automations, charts** | Every device with filter by module, all DOIF/notify/at with on/off switch, all plots. |
| **Add device** | Devices found by autodiscovery, the fhempy module installer or a manual `define`. |
| **Settings** | Light, dark or automatic, accent colour, density, start page, order and visibility of rooms, on/off. Each FHEMWEB instance has its own settings, e.g. a dark compact look for the tablet instance. |

Order and hiding of rooms and the start page are the FHEMWEB attributes `sortRooms`, `hiddenroom` and `defaultRoom` of the instance, so they also work in the classic look.

## Set

| Command | Description |
|---|---|
| `enable <instance>` | Modern look for a FHEMWEB instance (default for all instances) |
| `disable <instance>` | Classic look for a FHEMWEB instance, e.g. `set modern_ui disable WEBtablet` |
| `favorite <device>` | Adds a device to the favourites on the start page or removes it |

## Attributes

| Attribute | Description |
|---|---|
| `language` | `DE` or `EN`, default from `attr global language` |

## How it works

FHEMWEB loads `www/fhempy/fhemweb_theme.js` on every page as extension (like the search module). The script loads `fhemweb_theme.css`, reads the devices of the page from FHEMWEB (`jsonlist2`) and draws the new layout. Changes arrive over the normal FHEMWEB update channel, so switches and values update live. The original FHEMWEB widgets of embedded devices stay in the page, which is why plots, readingsGroups and module pages keep working.
