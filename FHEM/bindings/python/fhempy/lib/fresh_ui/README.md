# Fresh UI

A modern, extremely fast and lightweight look for FHEMWEB, for beginners and pros: a start page that shows what needs you, rooms at a glance, clear device pages with everything a pro needs, a command bar on **Ctrl+K**, light and dark mode and a layout for phones.

```
define fresh_ui fhempy fresh_ui
```

Reload the FHEMWEB page, that's it. Nothing in FHEM is changed for it: all your devices, rooms, attributes and the pages of other modules (plots, readingsGroup, DOIF, fhempy pages) stay as they are and keep working inside the new layout. `set fresh_ui disable WEB` or the switch in the settings bring back the classic look of an instance, deleting the device removes the look completely. `?fresh_ui=off` in the address shows a single page in the classic look.

The look follows **Material Design 3**. All colours are computed from one accent colour, for light and dark mode and always with readable text. Warnings and lamps that are on keep their own colours.

<img src="screenshot.png" width="720" alt="Room page, compact view">

<img src="screenshot_dark.png" width="720" alt="Room page in dark mode">

<img src="screenshot_quick.png" width="300" alt="Quick view on the phone">

## Pages

| Page | What it shows |
|---|---|
| **Start** | Temperature, lights, open windows and power of the house (a tap on a temperature shows its history, a tap on another number lists only the devices behind it: lights that are on, open windows and doors, everything that uses more than 0 W), *Needs you* (open windows, low batteries, unreachable devices; *Ignore* hides a problem until it was over once, e.g. a window until it was closed and is opened again), all rooms with their values, the six devices you switch most at this time of day (*Used often*, learned in this browser and kept only there), your favourites (hold a finger on one and pull it to its place, with the mouse just pull; a right click offers *Sort* with handles, also for the arrow keys; the order holds for all browsers) and the last events this browser has seen. Devices with the attribute `disable` count nowhere: not in the numbers of the house and the rooms and not in *Needs you*; their row says *disabled*. The groups can be moved: pull the head of one with the mouse, also into the other column, or hold a finger on it and pull (on the phone the groups fold to their heads meanwhile). A right click on the head, or a finger that holds without moving, offers the same as a menu and brings the original arrangement back. The phone keeps an order of its own, until you change it there it follows the one of the wide screen. |
| **Room** | *Compact* (default) shows one line per device with its switch, slider or buttons, grouped by its `group` attribute or by what the device is (devices without a kind of their own by `TYPE`). The groups are in alphabetical order, unless you ordered them yourself: pull the head of a group with the mouse, also into another column, or hold a finger on it and pull (as on the start page, with the same menu on a right click). Each room has its own order, also one of its own for each number of columns, so phone and computer can differ; until you change it the phone follows the computer. *Arrange* and the FHEMWEB attribute `column` order them for the classic look as well. A state too long for the line moves below the name. The head of a group sums it up (*2 of 7 on*, *all 4 closed*), windows, blinds and automations without anything unusual are folded. *Cards* shows the large cards. Lights of a group go off together and all blinds move together, both with *Undo*. The commands of `webCmd` (buttons, lists, sliders, with the names of `webCmdLabel`) are in the line of the device. A tap on a device opens the **quick view**: its controls and the last 24 hours, without leaving the room; *All details* leads to the device page. ReadingsGroups are embedded unchanged. The pencil (**Arrange**) lets you drag devices and whole groups with mouse or finger (see below). On the phone a swipe opens the next room. A device with the attribute `stateFormat` shows only this text (or its `devStateIcon`), all others the values that fit the device. The current power in W is taken from the first of the readings `power`, `cur_power`, `current_power`, `currentPower`, `actPower` and `ENERGY_Power`, as in the dashboard. On a computer a room with more than 20 devices has a filter field at the top (name, alias, type, group; Esc clears it). |
| **Device** | Opens with what you use: the page of the module or switch, sliders and `webCmd`, the commands you use most (learned per device in this browser), the main values with their last 24 hours, *Why?* and where the device is used (DOIF, notify, FileLog, LightScene ...). Everything else is behind the **gear**, in the two parts *Settings* and *Technical*. Devices without anything to use (notify, FileLog, gateways) open with *Technical*. |
| **Device: Settings** | Name, room, group, icon, kind, note and whether the device is shown in the user mode. Below them the options of the fhempy module in plain words, with switches, choices, units and its default value. An empty field is the default again. Every change can be undone. |
| **Device: Technical** | One section after the other in the same order for every device: readings (one line per value, sortable by name, value or time of the last change), attributes, the whole definition (copy, edit with `modify`), all commands (`set` with their help text, `get` with the answer below it), live events, the log, changes, internals and the **help of the module** from the FHEM commandref or the README of the fhempy module. Closed sections tell in their head what is in them. The desktop opens readings and attributes, the phone the readings, a DOIF, notify or at its definition; what you open or close stays that way in this browser. One search looks into all sections, also closed ones. Commands that restart, reset or delete something ask first. On a computer a double-click on the value of an attribute opens it for editing. *Set an attribute* lists all attributes with a short explanation, searches in names and help texts and shows the fitting input with suggestions (rooms, groups, readings, commands) and the full help; saved is only shown when FHEM really has the value, with *Undo*. Attributes with code (Perl, JSON, HTML, CSS, FHEM commands, icon lists) open in a large editor with syntax highlighting, line numbers and a hint for brackets that do not match. For `devStateIcon` a **preview** shows while you type how FHEMWEB draws it for the current state, or what is wrong and in which line; nothing is saved for it, and code that runs commands waits for a tap. One long line is formatted into readable ones when it is opened and saved: only white space between the parts of the code changes, never texts, regular expressions or comments. Attributes of modules that do not announce `textField-long` get the code back in one line. A tap on a reading with the chart symbol shows its history. A right click or a long press on a reading opens its menu: copy the value, let it send an event only when it changes (`event-on-change-reading`; all other readings keep their events, `event-on-update-reading` is set for them), record its history when nothing records it yet, or delete it. Rename, copy and delete are in the menu. |
| **User and pro mode** | *User* shows only what everybody at home uses: no DOIF, notify, at, logs and gateways, no technical rooms, no events, no settings and no command line, also not in the search. Favourites stay, and automations with something to press: `webCmd`, a command in `devStateIcon`, `uiTable` or `uiState`. A `webCmd` which can only be *on* or *off* is a switch. *Pro* (default) shows everything. Switch it at the bottom of the sidebar, on the phone at the end of *More*; every browser keeps its own choice. With which one new browsers start is a setting of each FHEMWEB instance. The menu and the settings of a device show or hide it in the user mode. The user mode tidies up, it is no access protection: use `allowed` for that. |
| **Pages of modules** | A room with only the [timeline](../timeline/README.md), the [automations](../doif_editor/README.md) or the [heating control](../heating_control/README.md) opens as a page over the whole width, in the colours of Fresh UI (light and dark). The automations are a list in *Compact* and tiles in *Cards*, the same choice as in the rooms. The gear opens their settings. These pages stand under *System* (phone: *More*). Press and hold one (or right click) to move it up to *Start* and *Favorites*, on the phone also to the top of *Rooms* and into the room bar, and back again. This holds for all browsers; `set fresh_ui page <device>` does the same. |
| **Changes** | Every changed definition and attribute with its old and new value, deleted devices too, for all devices and on the page of each device. *Take back* brings the old value back after a look at it, a deleted device comes back with its definition and attributes. Also changes made elsewhere (telnet, the classic look, the config file) are found. Kept for `changes_days` (365) in `.fhempy/fresh_ui/`, 0 switches it off. |
| **Why?** | With the [timeline](../timeline/README.md) module: what switched a device last (by hand, a DOIF, notify or at, an fhempy module, the device itself) and what started it, step by step back, on the device page and in the quick view. |
| **Command bar** | Ctrl+K, ⌘K or **/**: devices with their switch, rooms, readings, pages and the commandref; `>` runs FHEM commands with suggestions. A long command or a pasted list opens the command editor (see below). Same results as the [search](../search/README.md) module. |
| **Events & log** | Live events with filter and pause, the FHEM log, warnings and, across the whole page, a command line with Tab completion. Every command shows when it was sent, a slow answer also when it came. What FHEM answers stands in a box of its own headed *Answer* (or *Error*), its button copies the whole text, also when FHEMWEB runs on plain http. It grows with its text and takes a whole list, one command per line (a command goes on in the next line after a `\` or while a bracket of its Perl code is open). While you type it marks lines with open brackets, a single `;` in Perl code and unknown commands, devices or device types. The commands run one after the other and stop at the first error: correct it or skip it, the rest is still there. |
| **Change several devices** | *Change several* in "All devices" or in the menu of a room, or *Select all* next to the devices found in the command bar; further searches add to the selection. Then set, extend, remove, replace text in or delete the room, the group or any other attribute of all of them. A preview shows the old and new value of every device first, *Undo* brings the old values back. The bin deletes the selected devices: before it you see what uses each of them, afterwards the automations (DOIF, notify, at ...) and other devices that still mention them in their definition, with a link to each. They can be selected with one tap to change or delete them as well. *Undo* restores definition and attributes from the recorded changes. The devices Fresh UI itself runs on stay. Deleting a single device in its menu works the same way. |
| **All devices, automations, charts** | Every device with its live state, filter by module and by words, all DOIF/notify/at with on/off switch, all plots. |
| **Add device** | Devices found by autodiscovery, the fhempy module installer or a manual `define`. |
| **Settings** | Light, dark or automatic, accent colour (six ready ones or any colour you like), density, user or pro mode for new browsers, start page, order and visibility of rooms, on/off. Each FHEMWEB instance has its own settings, e.g. a dark compact look for the tablet instance. |

**Arrange** stores the FHEM way, so the classic look shows the same: the order of the cards is the `sortby` attribute, a card dragged into another section gets that section as `group`, and the order of the sections is the FHEMWEB attribute `column` (`Room:group1,group2,...`) of the instance. Remove the entry of the room there to get back the alphabetical order.

## Plots and history

* SVG devices are drawn by Fresh UI itself, from the data and the plot file of the device: sharp on every screen, readable on the phone, in light and dark mode, with the value under finger or mouse and a range from 6 hours to a year. Scales that do not belong together get a field of their own. The plot editor is on the page of the SVG device, the classic look stays as it was.
* Every reading the [timeline](../timeline/README.md) module records has a history without any plot device or log, numbers as a line, *on/off* or *open/closed* as a band. Values older than two weeks are shown per hour: the average as a line, lowest to highest as a band. Readings the timeline does not record and the time before it was installed come from a FileLog or DbLog.
* A tap on a chart shows it on the whole screen, on the phone upright or on its side. Zoom with two fingers, with the mouse wheel or by dragging over a range, a double tap goes back. One finger, the mouse or the arrow keys read the values at a moment. *Compare* adds readings of other devices, up to eight curves: those with the same unit share a scale, others get a field of their own. The browser remembers them for this chart.
* No timeline and no log: *Record history* in the menu of a reading (right click or long press) creates a FileLog for it.
* Readings with HTML are drawn as such: `<html>...</html>` as it is, like in FHEMWEB. In other values only tags for text, tables and links to web pages count, scripts and the like are left out.
* A `FileLog` is a row with its current file and a button for each `logtype`. Older files are on its device page.

## Can I trust what I see?

* The green dot means that FHEM has just answered, with the time it took. When FHEM or the network is gone, a red bar says so and since when the values are old. The page finds back by itself, also after a restart of FHEM.
* A switch moves at once, but the command only counts when the device reports the new value: then a check mark appears. Otherwise the line says *waiting for the device* or *not confirmed* and shows the state FHEM knows. A command that could not be sent is never shown as done.

**Save changes** stands at the top of every page as long as something is not saved yet, on the phone and on the desktop. It first shows what is not saved yet: the last commands (`save ?`) and the difference between the config file and what `save` would write. With configDB only the commands are shown.

Order and hiding of rooms and the start page are the FHEMWEB attributes `sortRooms`, `hiddenroom` and `defaultRoom` of the instance, so they also work in the classic look.

## Set

| Command | Description |
|---|---|
| `enable <instance>` | Modern look for a FHEMWEB instance (default for all instances) |
| `disable <instance>` | Classic look for a FHEMWEB instance, e.g. `set fresh_ui disable WEBtablet` |
| `favorite <device>` | Adds a device to the favourites on the start page or removes it |
| `favorites <devices>` | Order of the favourites: their devices, separated by commas, e.g. `set fresh_ui favorites lamp,heating`. Favourites that are not named come after them |
| `groups <order>` | Order of the groups on the start page: `often`, `needs`, `rooms`, `favorites`, `recent`. With a `/` between the two columns of a wide screen, e.g. `set fresh_ui groups favorites,often/needs,rooms,recent`, without it for the phone. `default` brings the original order back |
| `usermode <device> [show\|hide\|auto]` | Shows or hides a device in the user mode. `auto` (default): DOIF, notify, at, logs and gateways are hidden, except favourites and automations with something to press |
| `roomgroups default` | Brings the original order of the groups back in all rooms. The room pages store the order with `roomgroups <data>` in the reading `room_groups` |
| `ignore <device> [what]`, `unignore <device> [what]` | Hides a problem from *Needs you* until it was over once, or reports it again. `what`: `unreachable` (default), `open` or `battery` |
| `ignore <device> temperature`, `unignore <device> temperature` | The temperature of this sensor does not count for its room (e.g. a window contact in the sun), or counts again. Also in the menu of the reading (right click or long press). The reading stays |
| `temperature <inside\|outside> [sensor]` | Sensor for the indoor or outdoor temperature on top of the start page: `device` or `device:reading`, `none` hides it. Without a sensor the indoor temperature is the average of the rooms, the outdoor one a sensor in a garden or balcony room. Also with a right click or long press on the temperature. A tap shows its history: the one of the sensor, or the average of the rooms with the value of each room |
| `page <device>` | Moves the page of a module (timeline, automations, heating control) to the top of the sidebar or back to *System* |

## Get

| Command | Description |
|---|---|
| `savepreview` | Unsaved changes as JSON: the last commands and the difference between the config file and what `save` would write |

## Attributes

| Attribute | Description |
|---|---|
| `language` | `DE` or `EN`, default from `attr global language` |
| `changes_days` | Days changed definitions and attributes are kept (365), `0`: not recorded |

## How it works

Pages are drawn from the copy of all devices in this browser before the scripts of FHEMWEB start. Pages FHEMWEB has to make itself (plots of modules, `readingsGroup`, modules with their own page) show this copy at once on a tap and the whole page as soon as FHEM has answered.

FHEMWEB loads `www/fhempy/fresh_ui.js` on every page as extension (like the search module). The script loads `fresh_ui.css` (and `fresh_ui_code.js`, the code editor, with the first attribute you open and for the command line), reads the few values it needs of all devices with one `jsonlist2` and keeps them up to date over the normal FHEMWEB update channel. Rooms, devices and the start page are drawn from there without loading a new page, and a copy in the browser shows the last known picture while FHEM answers. FHEMWEB is asked for the whole page only where it has something of its own to show: readingsGroups and pages of modules. Their original widgets stay in the page, which is why they keep working.

## Icons

Icons of FHEM (`devStateIcon`, `icon`, `cmdIcon`, icons in a readingsGroup) are shown in the style of Material Design 3. Icons with a value, such as `fts_shutter_40`, `light_light_dim_60` or `measure_battery_25`, show this value. A colour (`secur_locked@green`) stays, in a tone that is readable in light and dark; without a colour the icon is neutral. Logos, icons without a counterpart and your own icons stay as they are; one of them in the attribute `icon` is shown for every kind of device. Nothing changes in your attributes and in the classic look. The icons are in `www/fhempy/fresh_ui_icons.js`, loaded with the first icon of FHEM.

Text has one scale on all pages, also in the pages of other fhempy modules: additions 12 px, text 14 px (15 px on the phone), headings of a section 16 px, titles 22 px. Names are bolder than values. Code, definitions and log files are the only text in a font with fixed width.

Icons: [Material Symbols](https://fonts.google.com/icons) (Apache License 2.0). Fonts: [Roboto Flex](https://github.com/googlefonts/roboto-flex) and [Roboto Mono](https://github.com/googlefonts/robotomono) (SIL Open Font License 1.1).
