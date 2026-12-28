# Health check (doctor)

Finds what is wrong in your FHEM installation and says it in plain language, with a button to fix or open it.

```
define doctor fhempy doctor
```

<img src="screenshot.png" width="720" alt="Health check">

## What it finds

| | |
|---|---|
| 🔋 **Batteries** | `battery`, `batteryPercent`, `batteryState`, `battery_low` ... below 15 % or *low* |
| 💤 **Quiet devices** | lamps, sensors and other devices without any new reading for 7 days (attr `dead_days`): empty battery, out of range or removed |
| 📡 **Unreachable devices** | `state` disconnected/unreachable/offline, `availability` offline (Zigbee2MQTT), `reachable`/`available` false ... |
| 🧩 **Rules with errors** | DOIF, notify, at, watchdog with an `error` reading; *Open in editor* opens the DOIF in the Automations editor |
| 🧩 **Automations using devices which don't exist** | DOIF, notify, at and watchdog naming a renamed or deleted device: triggers (`["lamp:on"]`, the first regexp of notify and watchdog when it is a plain name like `door:open`), conditions (`[lamp]`, `[lamp:state]`, `ReadingsVal("lamp", ...)`, `AttrVal`, `InternalVal`, `Value`) and commands (`set lamp on`, `set a,b off`, `setreading`, `get`, `trigger`, `attr` ...). Regexps and devspecs can't be checked |
| ⚠️ **Devices reporting errors** | the state of the device or module says error/failed |
| 📜 **Errors in the FHEM log** | every log line of level 0–2, grouped (messages which only differ in numbers, addresses or line numbers are one entry with a count) and explained for known messages: missing module or Perl package, unknown command, missing Perl function, *Please define ... first*, network timeouts, Perl warnings and syntax errors, missing files and permissions |
| 🕸️ **Unused for months** | devices, DOIF, notify and watchdog without any new reading for 90 days (attr `unused_days`), disabled ones too, and devices unreachable for that long (only readings other than state/availability/connection count, they are often refreshed while the device is gone); *Delete* removes them right from the list after a confirmation which lists the rules still using the device |
| 🔗 **References to devices which don't exist** | a structure, LightScene, readingsGroup, readingsProxy or SVG naming a device which was renamed or deleted, an `IODev` pointing to nothing, a device list (`devices`, `hidden_devices`) of matter_bridge, mcp_server, dashboard ... with a name which doesn't exist (only plain names, `room=...` and regexps can't be checked); *Delete* removes the device after a confirmation, e.g. a plot or proxy of a device which is gone |
| ⏳ **Outdated forecasts** | a weather or solar forecast (Weather, DWD_OpenData, PROPLANTA, SolarForecast, OPENWEATHER, openmeteo_weather, geosphere) without new data for 12 hours (attr `stale_hours`, 0 = off): rules using it work with old values |
| 💽 **Storage runs low** | less than 10 % and 3 GB left on a local disk, checked every 5 minutes on the computer fhempy runs on. Listed as error, so it also comes as notification; the details show the biggest folders of FHEM |
| 📈 **FileLogs which write nothing any more** | FileLog without a new line for 90 days (attr `unused_days`) or whose files were always empty for that long; *Delete* asks first and lists the plots and rules using it. The log files are kept. Logs with `readonly` (like `Logfile`) are left out |
| 📈 **Plots without data** | SVG on a FileLog for which the log files hold no value in the last 90 days (attr `unused_days`; longer when the plot shows more), e.g. because the device was renamed or removed; *Delete* removes the plot after a confirmation (the .gplot file stays). The log files are read in the background once a day and with *Check now*. Only listed when it is certain: plots on DbLog, with Perl in `plotReplace`, a fixed date or offset, logs younger than 7 days and logs on another computer than fhempy are not checked |
| 📦 **Python environments no longer needed** | fhempy modules with conflicting requirements get their own Python environment (`.fhempy/workers/<group>/venv`, often a few hundred MB). When all devices of the module are deleted, it is listed with its size; *Remove* frees the space, fhempy creates it again when the module is used again |
| ⚡ **Presence checks which load the CPU** | PRESENCE devices in mode `local-bluetooth` or `lan-ping`: for every check FHEM forks its whole Perl process. *Switch all and save CPU* moves them to fhempy's [bt_presence](../bt_presence/README.md) and [arp_presence](../arp_presence/README.md), see below |
| 🖥️ **SYSMON which loads the CPU** | SYSMON in mode `local` forks the whole FHEM process for every query. *Switch and save CPU* moves it to fhempy's [system_monitor](../system_monitor/README.md), see below |
| 🐢 **Slow JSON in FHEM** | BindingsIo uses the pure Perl JSON::PP, which reads fhempy's messages about 50 times slower than Cpanel::JSON::XS. *Install and speed up* installs `libcpanel-json-xs-perl` and reloads BindingsIo, see below |
| 🐝 **Zigbee2MQTT settings** | settings of a running Zigbee2MQTT which cost load or hide problems, with *Change all* and *Undo*, see below |
| ⏱️ **Load spikes** | any device which makes FHEM busy for a moment again and again (measured, with a ranking), devices sending everything at once every few seconds (Shelly with one click), readings which change with every message, the same Tuya device defined twice, BOSEST, an `ondemand` governor holding the highest clock for seconds, see below |
| 💾 **Unsaved changes** | with *Save now* |
| 🔒 **Security notice** | the SecurityCheck notice of FHEM (attr global motd) |

Every device and rule in a finding is a link: the name in the title opens the device page, a DOIF opens in the Automations editor (when a doif_editor device exists). Devices named in a log message are shown below it as links; for *Please define ... first* these are the rules which use the missing device. Notes are listed first, then errors and warnings.

Nothing is deleted on its own. *Delete* asks first and shows which rules still use the device; FHEM is asked again right before deleting, so a device which reported meanwhile is not deleted. Save afterwards (*Save now*), otherwise the device is back after a restart of FHEM.

*Details* of a log entry list when it came (the last 20 times, and the first time) and mark this message in dark in the history chart above, so a "100×" shows whether it was one burst or every day. *Read* sets the count to 0 for good: lines read again from the log file after a restart are not counted again, the entry comes back with the next new line only.

Every finding can be hidden for good (*Don't show again*), log entries can be marked as read (they come back when the message appears again). *Mark all as read* (`set doctor mark_all_read`) marks every error, warning and note as read at once: a log entry comes back when the message appears again, any other finding when its problem was gone and comes again.

## History

Above the findings a chart shows how many errors and warnings came into the FHEM log per hour (last 48 hours) or per day (last 30 days), stacked red/amber, and as a blue dot how many errors and warnings (batteries, unreachable devices, rules ...) were open at that time. Above the chart: the last 7 days compared with the week before, so you see whether it gets better step by step. A click on a bar lists what came in that hour or on that day (most frequent first, explained) and which findings were open on that day.

The history is kept for 30 days in `.fhempy/doctor/<name>_history.json`. Log lines read again after a restart are not counted twice.

## Top events and event diet

FHEM counts how many events each reading of each device creates and how many of them only repeat the last value. The doctor collects the counts every hour and keeps the last 24 hours: below the history a **Top events** list shows the readings with the most events, how many of them were the same value and whether they can be reduced.

Sensors often send the same value again and again (`rssi`, `linkquality`, `voltage` …). Every such event goes to all DOIF, notify, logs and modules. A note lists the devices which save most with `event-on-change-reading`; *Change* sets it for one device, *Change all safe ones* for all of them. Value and time of the reading stay up to date, only the event without change is left out.

A reading is only changed if nothing which reacts on events of the device uses it: every device FHEM calls with its events is checked (DOIF and watchdog naming the reading, the device without reading or a pattern like `sensor:.*`, notify/FileLog regexps matching it). Used readings are listed with the rule, so you can check them yourself. Readings where a repeated value is an event of its own (`action`, `button`, `motion`, `state` …) are never offered. Logs and displays (FileLog, DbLog, readingsGroup) don't block: afterwards only changes are logged.

FHEM pitfall: once `event-on-change-reading` is set, readings in neither attribute send no events at all. The doctor therefore also sets `event-on-update-reading` for all other readings (`(?!(?:rssi|linkquality)$).*`), so everything else stays as it was. The old attributes are kept, *Undo all* restores them. Save afterwards.

How much it saves depends on the installation: the reading update itself still happens, only the distribution of the event is saved. It helps most where many devices listen to all events (readingsGroup or notify with `.*`, DbLog without filter, many fhempy event modules).

### Readings which change with every message

`event-on-change-reading .*` doesn't help a device which sends a new time stamp or signal strength with every message: `last_seen`, `elapsed` and `linkquality` of Zigbee2MQTT always change, so every message creates events. When these create 60 events per hour or more, the doctor offers to take them out: `(?!last_seen$|linkquality$).*`. The values are still updated, everything else is reported on every change as before. Not offered for readings a rule reacts on or a FileLog or DbLog names. *Undo all* of the event diet restores the old attribute.

If Zigbee2MQTT can turn `last_seen` or `elapsed` off for all devices (see [Zigbee2MQTT settings](#zigbee2mqtt-settings)), only that is suggested, not every single device as well.

## Load spikes

On a Raspberry Pi with the `ondemand` governor a single spike of 50-100 ms on one core raises the clock to its maximum, on Raspberry Pi OS for about 5 seconds. A few regular spikes per minute are enough to keep the CPU warm although the average load is low.

### Which devices cause them

FHEM measures its own CPU time for 5 minutes, first 15 minutes after the start, then every 6 hours, or right away with *Measure for 5 minutes now* (`set doctor spikes_measure`). A spike is more than 45 % of a core within 0.1 s. Every spike belongs to the device which started it, whatever its type: its timer, or the first device with an event when data came in. The box *Load spikes in FHEM* ranks the devices with spikes per hour, the time per spike and the devices which needed the CPU time, e.g. a notify or readingsGroup reacting to the events.

- A device with 24 or more spikes per hour is a note of its own, unless another note already suggests something for it (*see note below* in the ranking).
- Spikes from opening FHEM pages are counted separately and never blamed on a device.
- Only FHEM is measured, not fhempy or other programs. While measuring, `CallFn`, `DoTrigger` and `HandleTimeout` of fhem.pl are wrapped, which costs a few microseconds per call; afterwards the original functions are back.
- `attr doctor spike_stats 0` turns the regular measurement off.

### Known causes

| Found | How | Fix |
|---|---|---|
| **Shelly (1st generation) with MQTT sending all values every 30 s** | FHEM device with a topic `shellies/...`, the doctor asks the Shelly itself for `update_period` (once a day and with *Check now*) | *Send every 5 minutes* sets `mqtt_update_period=300` in the Shelly. Switching is still reported right away, power and energy may come less often: rules and modules using them are listed and such a Shelly isn't changed by *Set all to 5 minutes*. *Undo* restores the old period |
| **Other devices sending 10 or more values at once, at least once a minute** | FHEM counts these bursts and their interval together with the events | a hint where the interval is set (Tasmota `TelePeriod`, ESPHome `update_interval`, attribute `interval`) |
| **The same Tuya device twice** | same device ID in `tuya` and `tuya_cloud` or `tuya_smartlife`, the local one is connected | *Turn off the cloud device* sets `disable`, only if no definition, attribute, rule or log of FHEM names it, otherwise these are listed. Pages of fhempy like the dashboard or timeline aren't checked. *Undo* turns it on again |
| **BOSEST** | speakers of the FHEM module BOSEST: it runs a timer every 0.7 s for each of them | *Switch over* at each speaker defines it again for [bose_soundtouch](../bose_soundtouch/README.md) with the same name, attributes and readings; the steps are shown live in the doctor. `set <device> back_to_bosest` is the way back |
| **`ondemand` holds the highest clock for 2 s or more** | `sampling_down_factor` × `sampling_rate`, only if the CPU was at its highest clock for at least 10 % of the time since the start | only the commands to set and undo it. This mainly lowers the number, the work stays the same |

A Shelly is only asked and changed when its MAC address fits the FHEM device (reading `mac` or the end of the topic) and its reading `ip` is an address of the own network. One with a password isn't offered.

## Presence checks: save CPU

FHEM's PRESENCE module runs every check of the modes `local-bluetooth` and `lan-ping` with BlockingCall: FHEM forks its whole Perl process (often several hundred MB) and the child calls hcitool or ping. With a few devices every 15–30 seconds that is a fork every few seconds, which keeps the CPU busy and, on a Raspberry Pi, the clock up. fhempy's `bt_presence` (Bluetooth) and `arp_presence` (reads the neighbour table of the kernel) check the same without a fork.

The doctor lists these devices; *Switch all and save CPU* (or *Switch* for one) moves them:

- FHEM can't change the type of a device, so the PRESENCE device is deleted and defined again under the **same name** as `fhempy bt_presence <MAC>` or `fhempy arp_presence <IP>`. It is not renamed on purpose: a structure follows a rename and would then list the old device. A structure drops a deleted member, so its definition is put back right after the new device exists. Rules, structures, rooms and logs keep working with the name.
- All attributes are taken over (room, alias, group, icons, event-on-…, userattr …), the interval (`absentInterval`/`presentInterval` for Bluetooth, the shorter of both as `interval` for arp), `absenceThreshold`/`presenceThreshold` for Bluetooth, and `disable`. PRESENCE-only attributes (pingCount, powerCmd, timeouts …) are left out and listed in the finding.
- arp_presence only sees devices in fhempy's own network: addresses behind a router are skipped with a note, host names are resolved to an IPv4 address. It has no threshold, a phone saving power may show absent briefly more often.
- The state can change briefly while switching and trigger rules.

The old definition and attributes are kept: *Undo all* brings the PRESENCE devices back, *Keep* forgets them. Save afterwards.

## SYSMON: save CPU

FHEM's SYSMON collects its values with BlockingCall (attribute `nonblocking`, default 1): every interval FHEM forks its whole Perl process and the child runs cat, df and friends. fhempy's [system_monitor](../system_monitor/README.md) reads the same values from /proc and /sys without a fork, only reports noticeable changes and adds the real clock history, the processes which use the CPU and warnings.

*Switch and save CPU* deletes the SYSMON device and defines it again under the **same name** as `fhempy system_monitor`, the same way as PRESENCE above (structures, rules, plots and readingsGroups keep working). The interval (INTERVAL_BASE × first multiplier), `filesystems` (SYSMON without it: `root:/`, so the reading stays `root`), `network-interfaces` (SYSMON without it: eth0/wlan0 if they had values), `disable` and all general attributes are taken over. `user-defined`, `user-fn` and `exclude` don't exist in system_monitor and are listed in the finding. Only `local` SYSMON devices are offered, telnet/ssh query another computer. *Undo* brings SYSMON back, *Keep* forgets the old definition. Save afterwards.

## Fast JSON in FHEM

FHEM reads every message of fhempy with JSON. Without Cpanel::JSON::XS (or JSON::XS) BindingsIo falls back to the pure Perl JSON::PP: a readings message and its reply take about 87 µs instead of 1.8 µs (PC), large answers like the device list took 1-1.5 s instead of 80 ms on a Raspberry Pi 2.

*Install and speed up* is offered when fhempy runs on the FHEM computer. It runs `apt-get install libcpanel-json-xs-perl` in the background (as root, or with `sudo -n` if sudo needs no password), then reloads 10_BindingsIo, which uses it right away without a restart. If that isn't possible the finding shows the error and the command to run by hand (`sudo apt install libcpanel-json-xs-perl`, then restart FHEM). For a fhempy on another computer only the command is shown.

## Zigbee2MQTT settings

Needs an [autodiscovery](../autodiscovery/README.md) device: it reads the settings of every running Zigbee2MQTT (version 2 or newer) on its MQTT brokers and changes them, also on another computer.

| Setting | Suggested | Why |
|---|---|---|
| `availability` | on | Zigbee2MQTT tells when a device can't be reached any more, the doctor lists it under *Unreachable devices*. MQTT devices which are in FHEM already need `set <autodiscovery> recreateAll` once for the reading `availability` |
| `homeassistant` | on | without it autodiscovery finds no Zigbee devices |
| `log_level` | info | only if it is `debug` |
| `mqtt_log` (`log_namespaced_levels`, `z2m:mqtt`) | warning | otherwise every published message is written to the log and sent once more via MQTT |
| `last_seen`, `elapsed` | off | they change with every message and create an event in FHEM each time. Not suggested if the definition or an attribute of any FHEM device names the reading |

*Change* sets one setting, *Change all* all of them which aren't hidden, with one restart of Zigbee2MQTT at most (`availability` and `homeassistant` need it). The old values are kept: *Undo* restores them, *Keep* forgets them.

Only as a hint, because devices may have to be paired again: Zigbee channel 11 (the default, in the range of Wi-Fi channel 1) and the public default network key (only for a Zigbee2MQTT installed by the [zigbee2mqtt](../zigbee2mqtt/README.md) module on this computer).

## How it works

Nothing in FHEM is polled. FHEM hands every log line to the device (`%logInform`, like the event monitor of FHEMWEB), lines of level 0–2 are collected and fhempy is told with one event at most every 2 seconds (reading `log_new`). At start the end of the current log file is read once. Devices are checked again after changes in FHEM (define, delete, attr, save) and once an hour, because whether a device went quiet is a question of time.

Readings: `state` (`ok`, `2 errors, 5 warnings`), `errors`, `warnings`, `infos`. A notify on `doctor:errors:.*` can send a push message.

With a [notifications](../notifications/README.md) device, open errors also show up in the notification center: one entry "3 errors in FHEM" with the first five errors and a button to this page. When you dismiss it, it comes back as soon as a new error is found. Solving one of several errors doesn't bring it back. It is removed when there are no errors left (fixed, marked as read or ignored). Errors of the FHEM log leave the notification when they didn't come again for 24 hours, the list on this page keeps them.

## Commands

| Command | |
|---|---|
| `set doctor check` | checks everything again now |
| `set doctor ignore <id>` | hides a finding for good |
| `set doctor unignore_all` | shows all hidden findings again |
| `set doctor mark_all_read` | marks all errors, warnings and notes as read |
| `set doctor unread_all` | shows the findings marked as read again |
| `set doctor delete <name>` | deletes a device or rule listed as unused a device which refers to devices that don't exist or a plot or FileLog without data (nothing else) |
| `set doctor fix save` / `fix motd` / `fix log:<id>` | saves, hides the security notice, marks a log entry as read |
| `set doctor fix remove_env:<group>` | removes a Python environment listed as no longer needed (nothing else) |
| `set doctor events_measure` | evaluates the events counted so far now |
| `set doctor spikes_measure` | measures for 5 minutes which devices cause load spikes in FHEM |
| `set doctor fix events:<name>` / `fix events:all` | event-on-change-reading for the readings no rule uses |
| `set doctor fix messages:<name>` / `fix messages:all` | no events for `last_seen`, `elapsed`, `linkquality` despite `event-on-change-reading .*` |
| `set doctor fix events_undo:<name>` / `fix events_undo:all` | restores the old event attributes |
| `set doctor fix shelly:<MAC>` / `fix shelly:all` | the Shelly sends all values every 5 minutes |
| `set doctor fix shelly_undo` / `fix shelly_keep` | restores the old periods / forgets them |
| `set doctor fix twin:<name>` | turns off a cloud device which is also defined locally |
| `set doctor fix twin_undo` / `fix twin_keep` | turns these devices on again / forgets them |
| `set doctor fix presence:<name>` / `fix presence:all` | switches PRESENCE (local-bluetooth, lan-ping) to bt_presence/arp_presence under the same name |
| `set doctor fix presence_undo:<name>` / `fix presence_undo:all` / `fix presence_keep` | brings the PRESENCE devices back / forgets the old definitions |
| `set doctor fix sysmon:<name>` / `fix sysmon_undo:all` / `fix sysmon_keep` | switches SYSMON (local) to system_monitor under the same name / brings it back / forgets the old definition |
| `set doctor fix zigbee:<bridge>/<setting>` / `fix zigbee:<bridge>/all` | changes suggested settings of Zigbee2MQTT |
| `set doctor fix zigbee_undo:<bridge>` / `fix zigbee_keep:<bridge>` | restores the old settings / forgets them |
| `set doctor fix json_xs` | installs Cpanel::JSON::XS (`libcpanel-json-xs-perl`) and reloads BindingsIo |
| `get doctor findings` | all findings as JSON |
| `get doctor events` | top list of the events of the last 24 hours as JSON |
| `get doctor spikes` | devices with load spikes in the last measurement as JSON |
| `get doctor history hour` / `history day` | errors and warnings per hour / day as JSON |
| `get doctor history_of hour log:<id>` | like `history`, with the count of one log message as `k` |
| `get doctor history_detail day 2026-12-05` | what came on a day (or `hour 2026-12-05T10`) as JSON |

## Attributes

| Attribute | |
|---|---|
| `stale_hours` | hours without new data after which a forecast counts as outdated (default 12, 0 = off) |
| `dead_days` | days without a reading after which a device counts as quiet (default 7) |
| `unused_days` | days without a reading after which a device or rule is listed as unused and can be deleted (default 90, `0`: off) |
| `read_log` | `1` (default): errors of the FHEM log are shown, `0`: not |
| `language` | `DE` or `EN`, default from `attr global language` |
| `event_stats` | `1` (default): FHEM counts the events of all devices (top list, event diet), `0`: off |
| `spike_stats` | `1` (default): FHEM measures every 6 hours for 5 minutes which devices cause load spikes, `0`: only with `set doctor spikes_measure` |
