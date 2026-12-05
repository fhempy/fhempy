# Search

One search box for everything in FHEM, on every FHEMWEB page. Press **Ctrl+K** (**⌘K** on the Mac), **/** or the *Search* button next to the command field and type.

```
define search fhempy search
```

<img src="screenshot.png" width="720" alt="Search box with the lights of the kitchen">

## What you can type

| You type | You get |
|---|---|
| `kitchen` | the room *kitchen* and all devices in it |
| `ceiling` | devices by name, alias, room, type or group, umlauts don't matter (`kueche` finds *Küche*) |
| `kitchen light off` | switches right away: the lights of the kitchen together, or one device |
| `blind bath 50%` | sets the percentage (`pct`, `dim`, `position`, `volume` ...) |
| `set ` | FHEM commands with suggestions: devices, then set commands, then values. **Tab** completes |
| `attr lamp dev` | attribute names of the device, `get lamp ` its get commands |
| `lamp:bri` | readings of a device, `brightness` all devices with this reading |
| `list lamp`, `{ReadingsVal(...)}` | runs the command, the answer is shown below the results |
| `event`, `log`, `save` | FHEMWEB pages and `save` |
| `HUEDevice` | the commandref of the module |

Spoken commands work in German and English: *an/aus/ein/einschalten*, *on/off*, *auf/zu/hoch/runter*, *open/close/up/down*, *toggle/umschalten*, *stop*, *lock/unlock*, *play/pause*. Words like *Licht*, *Lampen*, *Rollo*, *Steckdose*, *Heizung* (*light*, *blinds*, *plug*) choose the kind of device, a room name chooses the room.

Keys: **↑↓** choose, **Enter** opens or runs, **Tab** completes, **Esc** closes. The last results you opened are shown when the box is empty.

## How it works

FHEMWEB loads `www/fhempy/search.js` on every page as extension. The script asks the search device for the results of what you typed (`get search query`). The list of all devices with their set and get commands, readings and attributes is kept by fhempy and read again in the background when FHEM reports a change (define, delete, rename, attr), so typing never waits for FHEM to collect the set commands of all devices. The current state is read only for the shown results.

Other modules and your own code can use the search too:

```
get search find kitchen light off
```

answers with the results as JSON.

## Commands

| Command | |
|---|---|
| `set search refresh` | reads the list of all devices again (happens on its own) |
| `get search find <text>` | results for a text as JSON |
| `get search query <data>` | used by the search box |

## Attributes

| Attribute | |
|---|---|
| `hotkey` | `1` (default): Ctrl+K, / and the search button on every page, `0`: off |
| `language` | `DE` or `EN`, default from `attr global language` |
