# Fresh UI

A modern look for FHEMWEB, for beginners and pros: a sidebar with your rooms, rooms as cards, clear device pages with everything a pro needs, a command bar on **Ctrl+K**, light and dark mode and a layout for phones.

```
define fresh_ui fhempy fresh_ui
```

Reload the FHEMWEB page, that's it. Nothing in FHEM is changed for it: all your devices, rooms, attributes and the pages of other modules (plots, readingsGroup, DOIF, fhempy pages) stay as they are and keep working inside the new layout. `set fresh_ui disable WEB` or the switch in the settings bring back the classic look of an instance, deleting the device removes the look completely. `?fresh_ui=off` in the address shows a single page in the classic look.

<img src="screenshot.png" width="720" alt="Room page with cards">

<img src="screenshot_dark.png" width="720" alt="Device page in dark mode">

## Pages

| Page | What it shows |
|---|---|
| **Room** | Devices as cards with switches, sliders, blind and thermostat controls, summary chips (temperature, lights on, windows, power), scene buttons of LightScene devices and *All off*. Sections come from the `group` attribute; devices without a group are sorted by what they are (genericDeviceType, set commands, readings), not by their name. Plots and readingsGroups are embedded unchanged, with or without a group. **Arrange** lets you drag cards and whole sections with mouse or finger (see below). |
| **Device** | The page of the module (e.g. the plot of an SVG, its plot editor folded), a compact control card (switch, sliders, the quick commands of `webCmd` and one command line with all set commands in a list), tabs for readings (sortable by name, value or time of the last change), attributes (with explanation, edit, add, delete), internals, the raw definition (copy, edit with `modify`), live events and the log, next to today's history from the FileLog and where the device is used (DOIF, notify, FileLog, LightScene ...). Favourite, rename, copy and delete at the top. |
| **Command bar** | Ctrl+K, ⌘K or **/**: devices with their switch, rooms, readings, pages and the commandref; `>` runs FHEM commands with suggestions. Same results as the [search](../search/README.md) module. |
| **Events & log** | Live events with filter and pause, the FHEM log, warnings and a command line with Tab completion. |
| **All devices, automations, charts** | Every device with filter by module, all DOIF/notify/at with on/off switch, all plots. |
| **Add device** | Devices found by autodiscovery, the fhempy module installer or a manual `define`. |
| **Settings** | Light, dark or automatic, accent colour, density, start page, order and visibility of rooms, on/off. Each FHEMWEB instance has its own settings, e.g. a dark compact look for the tablet instance. |

**Arrange** stores the FHEM way, so the classic look shows the same: the order of the cards is the `sortby` attribute, a card dragged into another section gets that section as `group`, and the order of the sections is the FHEMWEB attribute `column` (`Room:group1,group2,...`) of the instance.

**Save changes** first shows what is not saved yet: the last commands (`save ?`) and the difference between the config file and what `save` would write. With configDB only the commands are shown.

Order and hiding of rooms and the start page are the FHEMWEB attributes `sortRooms`, `hiddenroom` and `defaultRoom` of the instance, so they also work in the classic look.

## Set

| Command | Description |
|---|---|
| `enable <instance>` | Modern look for a FHEMWEB instance (default for all instances) |
| `disable <instance>` | Classic look for a FHEMWEB instance, e.g. `set fresh_ui disable WEBtablet` |
| `favorite <device>` | Adds a device to the favourites on the start page or removes it |

## Get

| Command | Description |
|---|---|
| `savepreview` | Unsaved changes as JSON: the last commands and the difference between the config file and what `save` would write |

## Attributes

| Attribute | Description |
|---|---|
| `language` | `DE` or `EN`, default from `attr global language` |

## How it works

FHEMWEB loads `www/fhempy/fresh_ui.js` on every page as extension (like the search module). The script loads `fresh_ui.css`, reads the devices of the page from FHEMWEB (`jsonlist2`) and draws the new layout. Changes arrive over the normal FHEMWEB update channel, so switches and values update live. The original FHEMWEB widgets of embedded devices stay in the page, which is why plots, readingsGroups and module pages keep working.
