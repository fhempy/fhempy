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
| ⚠️ **Devices reporting errors** | the state of the device or module says error/failed |
| 📜 **Errors in the FHEM log** | every log line of level 0–2, grouped (messages which only differ in numbers, addresses or line numbers are one entry with a count) and explained for known messages: missing module or Perl package, unknown command, missing Perl function, *Please define ... first*, network timeouts, Perl warnings and syntax errors, missing files and permissions |
| 💾 **Unsaved changes** | with *Save now* |
| 🔒 **Security notice** | the SecurityCheck notice of FHEM (attr global motd) |

Every finding can be hidden for good (*Don't show again*), log entries can be marked as read (they come back when the message appears again). *Mark all as read* (`set doctor mark_all_read`) marks every error, warning and note as read at once: a log entry comes back when the message appears again, any other finding when its problem was gone and comes again.

## How it works

Nothing is polled. FHEM hands every log line to the device (`%logInform`, like the event monitor of FHEMWEB), lines of level 0–2 are collected and fhempy is told with one event at most every 2 seconds (reading `log_new`). At start the end of the current log file is read once. Devices are checked again after changes in FHEM (define, delete, attr, save) and once an hour, because whether a device went quiet is a question of time.

Readings: `state` (`ok`, `2 errors, 5 warnings`), `errors`, `warnings`, `infos`. A notify on `doctor:errors:.*` can send a push message.

## Commands

| Command | |
|---|---|
| `set doctor check` | checks everything again now |
| `set doctor ignore <id>` | hides a finding for good |
| `set doctor unignore_all` | shows all hidden findings again |
| `set doctor mark_all_read` | marks all errors, warnings and notes as read |
| `set doctor unread_all` | shows the findings marked as read again |
| `set doctor fix save` / `fix motd` / `fix log:<id>` | saves, hides the security notice, marks a log entry as read |
| `get doctor findings` | all findings as JSON |

## Attributes

| Attribute | |
|---|---|
| `dead_days` | days without a reading after which a device counts as quiet (default 7) |
| `read_log` | `1` (default): errors of the FHEM log are shown, `0`: not |
| `language` | `DE` or `EN`, default from `attr global language` |
