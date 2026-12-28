# Replace device (device_replace)

A plug, sensor or lamp breaks, or you buy a better one, maybe from another manufacturer. Normally you then rename devices, fix every automation, copy the room and alias, and your plots start from zero. With this module the new device simply takes the place of the old one: name, room, automations, plots, logs, groups and dashboards keep working, the history goes on as one curve. Everything can be undone with one click.

```
define geraet_ersetzen fhempy device_replace
```

<img src="screenshot.png" width="720" alt="Replace device page">

## How to use it

1. Pair the new device as usual (Zigbee, Tasmota, Shelly, Matter ...).
2. Open the device page of `geraet_ersetzen` and choose the device that is replaced. Devices which sent nothing for a day are on top (*silent for 3 days*).
3. Choose the new device. fhempy suggests the devices which fit best: newly paired, no room yet, with matching values.
4. Check the summary: what stays (name, room, which automations, plots and groups keep working), which values are matched (*Power: power → ENERGY_Power*), then *Replace now*.

Values fhempy is not sure about are marked *please check* and can be chosen from a list. Nothing technical has to be typed.

## What happens

- The old device is removed, the new device gets its name. Everything in FHEM that names the device (notify, DOIF, at, watchdog, FileLog, DbLog, SVG plots, structures, readingsGroups, dashboards, also patterns like `Lamp.*`) keeps working without being changed.
- Values with other names are provided under the old name too, with every new value (a `userReadings` line on the new device, e.g. `power` from `ENERGY_Power`). Logs and plots therefore continue with the same reading names.
- Set commands with another name (`pct` → `dim`) are changed in the automations which use them.
- If the new device writes `ON`/`OFF` instead of `on`/`off`, `eventMap` translates it, so events and conditions like `[Lamp] eq "on"` keep working. Automations which read the reading itself (`[Lamp:state]`, `ReadingsVal("Lamp","state","")`) still see `ON`; the page names them, please check those.
- A meter (`energy`) goes on with the value of the new device, plots show a jump there.
- Room, alias, group, icon, sortby, comment and the names for voice assistants come from the old device. `stateFormat`, `devStateIcon`, `webCmd` and `widgetOverride` only if the new device has none. Technical attributes of the new device (IODev, readingList ...) stay.
- The configuration is saved afterwards. With `attr global autosave 0` FHEM does not save on its own, the page then asks you to click *Save config*.

## Undo

*Undo* (right after replacing or later in *Recently replaced*) puts everything back: the new device gets its old name and attributes, the old device is defined again with its last values, changed automations get their old definition. If a device was replaced twice, the later replacement has to be undone first. The last 20 replacements are kept in `.fhempy/device_replace/`.

## Commands

| Command | |
|---|---|
| `set <name> replace <old> <new>` | replace without the page, only values fhempy is sure about are matched |
| `set <name> undo [id]` | undo a replacement, without id the last one |
| `get <name> candidates <old>` | devices which probably replace old, as JSON |
| `get <name> preview <old> <new>` | what would change, as JSON |
| `get <name> devices` | devices and the last replacements, as JSON |

## Attributes

| Attribute | |
|---|---|
| `language` | `DE` or `EN`, default from `attr global language` |

## Readings

- `state`: `ready` or the last replacement
- `replacements`: number of replacements which can be undone
