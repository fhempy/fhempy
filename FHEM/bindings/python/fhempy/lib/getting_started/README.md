# Getting started

A checklist for a new FHEM with fhempy. Each step says why it helps and has a button which opens the module installer with the right module:

1. Choose the language (`attr global language`)
2. Sort your rooms ([home_organizer](../home_organizer/README.md))
3. Find devices ([autodiscovery](../autodiscovery/README.md))
4. Dashboard for phone and tablet ([dashboard](../dashboard/README.md))
5. Notifications ([notifications](../notifications/README.md))
6. Health check ([doctor](../doctor/README.md))
7. Timeline ([timeline](../timeline/README.md))
8. Backup ([github_backup](../github_backup/README.md))

A step is done as soon as FHEM has a device of its module. Steps you don't need can be skipped. On a new installation fhempy defines `fhempy_start` once by itself; existing installations don't get it. When everything is done or skipped, the device can be deleted.

```
define fhempy_start fhempy getting_started
```

## Set
- `language DE|EN`: sets `attr global language`
- `skip <step>` / `unskip <step>`: marks a step as not needed / shows it again
- `refresh`: checks the steps again

## Get
- `status`: the steps as JSON

## Readings
- `state`: `3/8 done`, `done` when all steps are done or skipped
- `open_steps`: steps still open
