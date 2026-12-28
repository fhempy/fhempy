# Update guard (update_guard)

Checks after each fhempy update whether all devices still work. If some don't, it tells which ones and why, and offers two buttons: connect them again, or go back to the previous fhempy version.

```
define update_guard fhempy update_guard
```

Nothing else has to be set up. It learns on its own and checks every following fhempy update.

## How it works

**Before the update**
- Every 15 minutes the guard reads when each device last reported a value (one short read in FHEM). From this it learns the longest time each device was silent in the last 7 days.
- Right before fhempy installs an update, it reads once more and copies `fhem.cfg` and the state file to `.fhempy/update_guard/backup` (the last 3 copies are kept; with configDB nothing is copied).

**After the restart**
- The guard notices the new version and starts the check on its own.
- A device which reports regularly (never silent for more than 6 hours) must report a value again. It gets 1.5 times its longest silence, at least 10 minutes, plus the start time of fhempy.
- Lamps, window contacts and other devices which are silent for many hours anyway are only checked for a lost connection or an error. So are all devices during the first 24 hours after the guard was defined.
- Not counted: devices which were offline, had an error or were silent already before the update, disabled devices, rules, plots and dummies. Devices which go offline now and then on their own, e.g. a TV, are not counted either, unless they report regularly.
- `state` connecting, `connection` or `error` don't count as a value.

**The result**
- It is shown on the device page.
- Devices with a problem are also reported in the [notification center](../notifications/README.md). The notification disappears when all of them work again. It has a button to connect the devices again (fhempy devices only). The device page also has a button to go back to the previous version. It asks before it installs anything, the guard never goes back on its own.
- After going back, `autoUpdate` doesn't install the rejected version again. The next version is installed as usual.
- The guard keeps watching devices with a problem and reports when they work again.

## Set

| Command | What it does |
|---|---|
| `check` | Checks from now on whether all devices work, e.g. after a FHEM update |
| `reconnect` | Starts the fhempy devices again which don't work since the update |
| `rollback` | Installs the fhempy version which ran before the update and restarts fhempy |

## Get

| Command | What it shows |
|---|---|
| `report` | Result of each checked device, and the devices which weren't checked with the reason |
| `learned` | Longest time without values of each device |

## Attributes

| Attribute | Default | Meaning |
|---|---|---|
| `ignore` | | Regular expression of device names which aren't checked, e.g. `Test_.*` |
| `grace` | `300` | Seconds after the start before devices are expected to report. If fhempy starts the devices one by one on a busy system, it is 30 minutes |
| `notifications` | `on` | `on`: devices which don't work any more are reported in the notification center |

## Readings

| Reading | Meaning |
|---|---|
| `state` | `learning`, `ready`, `checking`, `ok` or `problems: <n>` |
| `result` | The result as a sentence (German or English, from `attr global language`) |
| `update` | e.g. `2.40.0 -> 2.40.1` |
| `check_started` | Start of the last check |
| `devices_total`, `devices_ok`, `devices_waiting`, `devices_problems` | Counts of the last check |
| `problem_devices` | Devices which don't work since the update, or `none` |
| `learned_devices` | Number of devices with a known rhythm |
| `last_backup` | Folder with the copy of the FHEM configuration |

## Limits

- Only fhempy updates are noticed automatically. After a FHEM update, use `set update_guard check`.
- If fhempy doesn't start at all after an update, the guard can't report it, because it runs in fhempy itself.
- Going back only changes the fhempy version. The copy of the FHEM configuration is not restored automatically.
- A device which reports wrong values isn't noticed.
