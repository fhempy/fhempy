# Automations (visual DOIF editor)

Build automations without knowing the DOIF syntax, from the first simple rule to complex ones with several cases,
waiting times and conditions. The result is always a normal DOIF: existing DOIFs open as they are, everything the editor
understands is shown as building blocks, the rest stays as code, unchanged parts are written back exactly as they were.

![Editor](screenshot-editor.png)

## The editor

The editor uses the whole page, like the automation editor of Home Assistant:

- **left: building blocks and devices.** Triggers (device reports, time, sunrise/sunset, regularly, period, event),
  conditions (device has value, only between times, presence, Perl expression), actions (switch device, wait, send
  message, set reading, FHEM command, Perl) and all devices by room with their current value. Drag them into the
  automation or tap them. A device dropped into *WHEN* becomes a fitting trigger (motion sensor → motion, contact →
  open, thermometer → above the current value), dropped into *THEN* a fitting action (light → on, thermostat → 21 °C,
  notification device → message). Typing in the search and Enter adds the first hit.
- **middle: the automation** as cards per case: *WHEN* (starts the automation), *AND ONLY IF* (is checked then) and
  *THEN* with the steps and waiting times as a timeline. *or*/*and* between blocks is one tap, blocks can be dragged
  between *WHEN* and *AND ONLY IF* (that switches between `[dev]` and `[?dev]`) and actions can be reordered. Above
  it, the whole automation is shown as a sentence, and every block shows live whether it is true right now.
- **right: settings of the selected block** with chips instead of typing: values the reading had, commands of the
  device, sliders, days of the week, waiting time. Without a selection: *Test* (what would happen now, what would have
  happened in the last days), *Settings* (all DOIF attributes as questions), *Code* (the DOIF as it is in FHEM,
  editable) and *Versions*.
- **phones:** blocks and settings open as bottom sheets, *Add* is a button at the bottom.
- **recipes** on the start page: light on motion, schedule, lights on at dusk, window open → heating, appliance done,
  door notification, everybody left. fhempy asks only for the devices (suggested by their type, not by name) and uses
  one device for all places of the recipe. Suggestions of the [habits](../habits/README.md) module are shown there too:
  *Edit* opens one as a new automation to change it before saving, saved it counts as accepted in habits.
- **find automations by device:** the search of the start page finds names and devices (alias or name). Automations that
  switch the device come first. *By device* groups the list by the switched devices instead of the rooms.
- **for power users:** undo/redo, Ctrl+S, Del, Ctrl+D (duplicate), `/` (search), nested logic with brackets
  (case menu), all DOIF attributes, Perl mode, the code view.
- **code editor for power users:** *Code* in the top bar (Ctrl+E) shows the whole DOIF as code instead of the blocks,
  *Visual* goes back (the code is parsed into blocks again). Every code field of the editor (definition, attributes,
  Perl mode, Perl expressions, FHEM and Perl commands) is a real editor: line numbers, colours, completion of devices
  after `[`, readings after `[device:`, set commands after `set device ` and DOIF attributes (as you type and with
  Ctrl+Space), Tab/Shift+Tab indents, Enter keeps the indentation, brackets and quotes close themselves, Ctrl+/
  comments lines out. While you type it checks brackets and quotes, unknown devices, readings and set commands, and
  FHEM itself parses the DOIF with a temporary device: errors are marked in the line they are about, a click on a
  problem jumps there. Once chosen, the code view stays the start view for the next rules.

  ![Code editor](screenshot-code.png)

Other parts:

- *What would happen now?* shows which case would be executed now and why (not), with hints to typical pitfalls
- *What would have happened?* replays the last days of the timeline through the rule (needs the timeline module)
- every save is checked with a temporary DOIF first and kept as version, older versions can be restored
- German or English, like `attr global language`

![Phone](screenshot-phone.png)

## Set up

```
define automations fhempy doif_editor
```

Or use the *Automations* tile in *Install modules* of the fhempy device. The device is put into the room *Automations*.

## Computed values

A value is calculated like a receipt from top to bottom, e.g. a cooking time, the duration of a light or of the
irrigation:

| Row | Example |
|---|---|
| Start with | 20 min |
| × factor depending on | weather: sunny 100 %, cloudy 80 % |
| + depending on | temperature: below 15 °C −5 min, from 28 °C +10 min |
| only if | any condition |
| Limits, rounding | at least 5, at most 40 |

Sources are readings of devices, the history of a reading (sum, minimum, maximum, average, number of changes or time
since the last change of the last hours, from the timeline), the time of day, weekday, month, inputs and other
values. fhempy computes the values and writes them as readings of this device, e.g. `Duration` and for minutes and
hours also `Duration_s` in seconds. Rules use them like any reading:

```
attr di_irrigation wait 0,[automations:Duration_s]
```

Inputs are readings which you set yourself, e.g. `set automations input Guests 4`.

## Whole rooms

A rule can watch a whole room instead of single devices, e.g. *a window or door in the living room is open* or *the
lowest temperature in the bedroom is below 18 °C*. Choose *Whole room* under the room in the device list of the editor
(only offered if the room has fitting devices) or use the set command:

```
set automations room_value Wohnzimmer open
set automations room_value Schlafzimmer temperature min
```

| Kind | Value | Devices |
|---|---|---|
| `open` | number of open windows/doors | contacts (`contact` reading, genericDeviceType contact/door) |
| `motion` | number of motion sensors with motion | `motion`/`occupancy` readings, genericDeviceType motion |
| `light` | number of lights on | lights and dimmers (on/off and brightness commands) |
| `temperature` | `min` (default), `max` or `avg` | temperature sensors and thermostats |
| `humidity` | `min` (default), `max` or `avg` | humidity sensors |

The devices are found by the room attribute and what they can do (readings, commands, genericDeviceType), not by their
names. New devices in the room count automatically. fhempy writes the readings `Wohnzimmer_open` and
`Wohnzimmer_open_devices` (which devices, e.g. for a message) to this device, rules use them like any reading:

```
define di_heating DOIF ([automations:Wohnzimmer_open] > 0) (set heating desired-temp 12)
```

The tab *Values* lists all room values with their devices.

## Overview of all automations

The tab *Relations* reads all DOIF, notify, at and watchdog devices:

- map: what starts each rule and what it switches, for the whole house, a room, a device or a rule
- health check: devices switched differently by several rules (with *wins* button which adds
  `[?winner:cmd_nr] != N` to the other rule), rules that trigger each other, missing devices, rules not executed for
  90 days, identical rules, values nobody uses
- *Why is it so?*: which rule switched a device last and what triggered it
- day plan: what happens today (DOIF timers, waiting times, at)
- changes: who changed which rule when, also changes made directly in FHEM

## Pause a rule

Guests, holidays, the cleaner is there: instead of switching a rule off and forgetting it, pause it.
The pause button on the rule card or in the editor offers 1, 2, 4, 8 hours, a day or a time of day.
The rule is switched off and comes back on by itself, also when fhempy was not running at that time.

```
set automations pause di_light 2h      # 30m, 2h, 1d or a time like 18:00 (at most 30 days)
set automations resume di_light        # end the pause now
set automations resume_all
```

Paused rules show *paused until 18:00* on their card (filter *Paused*). The readings `paused`
(number) and `paused_rules` (`Light hall until 18:00, ...`) can be used in a notify or a dashboard.
With a [notifications](../notifications/README.md) device the paused rules are listed in the notification center,
with a button *Resume all*. Switching the rule on or off by hand ends its pause.

Every device page gets a box *Who controls this?* and DOIF pages a button *Edit visually* (attribute
`device_pages`, default 1).

## Commands

| Command | |
|---|---|
| `set automations input <name> <value>` | value of an input |
| `set automations enable/disable <rule>` | switch a rule on or off |
| `set automations pause <rule> <duration>` | switch a rule off, it comes back on by itself (30m, 2h, 1d, 18:00) |
| `set automations resume <rule>` / `resume_all` | end a pause now |
| `set automations run <rule> <case>` | execute a case now |
| `set automations restore <rule> <version>` | restore a version |
| `set automations rename_rule <rule> <new_name>` | rename a rule (FHEM name), its versions move along. In the editor: click the name below the title |
| `set automations recompute` | compute all values again |
| `set automations room_value <room> <kind> [min/max/avg]` | value for a whole room, see above |
| `set automations room_value_delete <name>` | delete a room value |

The other set and get commands are used by the page and take base64 encoded JSON.
