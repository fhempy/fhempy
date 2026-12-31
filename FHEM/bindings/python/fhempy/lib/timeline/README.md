# Timeline

See what happened at home, e.g. during your holidays. fhempy records the events of all FHEM devices and shows them
on the device page as a story per day, newest first:

- doors and windows, locks, motion, lights, thermostats and who came home or left
- *on* and *off* become one entry with a duration ("Light sofa on, 3 h 12 min")
- something which goes on after midnight has its duration on both days ("Light sofa off, after 1 h 30 min")
- repeats are bundled ("Hallway motion, 14× until 09:15")
- devices switched together, e.g. by a scene, become one entry ("3 lights on")
- days without anything to tell are merged into one line
- while nobody is at home (RESIDENTS absent or gone), opened doors and motion are highlighted, smoke and water alarms
  always
- absences of a day or more are offered as buttons, e.g. *Away Aug 12 – Aug 26*

![Timeline with a few days of holidays: the opened terrace door while nobody was at home is highlighted](screenshot.png)

An open page shows new events by itself, a few seconds after they happened.

## Search

The search field filters the days on the page while you type and then searches the whole story, up to 2 years back:
*terrace door open* shows every time the door was open, the newest first. The words are looked for in the name, alias
and room of the device and in the name of the reading, words like *open*, *on*, *motion* or *away* (also in German) in
the value. `get timeline find 100 terrace door open` returns the same as JSON.

## Set up

```
define timeline fhempy timeline
```

Or use the *Timeline* tile in *Install modules* of the fhempy device. Then open the device `timeline`: that's it,
the timeline fills up as soon as something happens at home. The device is put into the room *Timeline*: a click on *Timeline* in the menu shows the timeline on the whole page. On wide screens the curves of each day are shown next to the story.

The FHEM modules of fhempy have to be up to date (`update all https://raw.githubusercontent.com/fhempy/fhempy/master/controls_pythonbinding.txt`, restart FHEM), otherwise the state says
*FHEM update needed*.

## Without technical noise

Every reading lands in one of three layers, nothing has to be configured:

| Layer | What | Shown as |
|---|---|---|
| Story | contact, motion, presence, lock, alarm, the state of lights and switches, desired temperature... | one line per change |
| Curves | numbers like temperature, humidity, power, energy | small curves per day (min/max per hour) |
| Technical | signal strength (RSSI, linkquality), last seen, voltages, versions, uptime, other text readings | hidden, "+ 1,411 technical events and measurements" |

fhempy decides by the name of the reading, its value (few fixed values or numbers), how often it changes and the
device: notify, at, DOIF, FileLog, gateways and dummies without room are never part of the story. A reading which
changes more than 60 times per hour is hidden automatically (not for doors, motion and presence, these are bundled).
It is marked *too frequent* in the list of hidden events and shown again when it changes less often for 3 days, or right away
with *Always show*.
The most frequent technical events (RSSI, linkquality, last seen...) are only counted by FHEM and never sent to
fhempy.

If something is wrong:

- **Hidden events**: the button in the bar, the number of hidden events next to each day and the link
  *+ … technical events and measurements* at the end of a day open the list of hidden events of that day (‹ › step
  to other days). It starts with the readings which send the most events, with their share of the day: these fill
  the database, *Stop recording* is right next to them. Below are the newest single events

- **Hide from story** next to an entry takes this reading out of the story, it is still recorded and listed in the hidden events of the day (attribute `hidden`). It asks whether every value of the reading or only this value is hidden, e.g. only `status: booting` of a router
- **Always show** in the list of hidden events shows a reading in the story (attribute `always_show`)
- **Stop recording** in the list of hidden events adds a reading (or only this value) to `skip_events`, FHEM doesn't send its events anymore and nothing is stored. *Delete recorded events* (`set <timeline> prune`) then deletes what was already stored
- **Only on change** next to a curve or a hidden event adds the reading to `event-on-change-reading` of the device, so FHEM only creates events when the value changes
- Click a device name for the history of the device (story and curves of the last 7 or 31 days) with an *Open device* button, Ctrl+click opens the device directly
- Curves which stayed the same all day are folded away, *Show unchanged curves* shows them
- Curves are grouped by device; hovering a curve (or touching it on a phone) shows the value and the hour
- Click a curve to open it big: one day, 7 or 31 days with ‹ › (or the arrow keys) to step back and forth, latest, min, max and average value, min–max band and the exact value under the mouse or finger
- Thermostats: measured and target temperature in one curve (target dashed), "set desired-temp 20" echoes of FHEM and the same target again don't show up in the story, which says "Heizung set to 20 °C"
- Readings that only send changes keep their value until the next event, so their curves don't break up
- The history of a device shows readable names with units, its curves with axes and the values which didn't change
- Doors, lights, motion, outlets and buttons: the history shows the state now ("Closed since 18:14"), how often and how long ("Open 24× in 7 days · 1 h 22 min in total") and one bar per day with the times it was open/on
- A device which reports *on* again while it is still on doesn't start a new entry; *still on for …* shows how long it has been on so far
- `set timeline auto <device>:<reading>` lets fhempy decide again

## Who did it? Why did it happen?

Every entry of the story says who switched it, right below the text:

- *by hand (FHEMWEB, 192.0.2.10)*: a click in FHEMWEB, telnet or another client, with the address
- *by DOIF di_hall, started by Hallway: motion*: an automation (DOIF, notify, at, watchdog...), with the event or
  *time* which started it. The rule and the device which started it are links
- *by tablet*: an fhempy module, e.g. the dashboard, matter_bridge or mcp_server
- nothing: the device reported it by itself, e.g. a wall switch, a button or another app

FHEM records each `set` command with its origin (the same hook as the habits module uses) and fhempy matches it to the
change of the device a few seconds later.

`get timeline why <device>` lists the last changes of a device with the whole chain back, e.g.

```
2026-12-05 21:14:03 Light sofa on
  <- Light sofa: set on by DOIF di_hall, started by Hallway: motion
  <- Hallway: reported by the device itself (no set command in FHEM)
```

`get timeline why <device> json` returns the same as JSON.

## Coming home

When somebody is at home again after 20 hours or more (RESIDENTS), a summary tells what was unusual meanwhile, e.g.
*14 days away: Terrace door open 1×* or *3 days away: everything quiet*. It is a notification of the module
[notifications](../notifications/README.md), which can also send it to your phone, and the reading `away_summary`, e.g. for
your own notify. The text is German or English (attribute `language` of `global`).

## Storage

Everything is stored in `.fhempy/timeline/<device name>.db` (SQLite) in the FHEM directory, no database server or
DbLog needed. The story and the daily curves are kept for 2 years (`keep_days`), hidden events for 14 days
(`keep_details_days`). To protect the SD card or USB stick, writes are collected for 5 minutes (a power failure loses at most these) and only appended to the
end; every 6 hours they are sorted into the tables. Opening the timeline, a device history or stopping fhempy writes the
collected events right away.

## Attributes

| Attribute | Default | |
|---|---|---|
| hidden | | readings which are never shown, e.g. `Hallway:motion Sensor1:*` |
| always_show | | readings which are always shown, e.g. `Washer:program` |
| skip_events | | regexp of events (`device:reading: value`) FHEM doesn't send at all |
| keep_days | 730 | days the story and curves are kept |
| away_summary | 20 | summary after an absence of at least this many hours, 0: never |
| keep_details_days | 14 | days hidden events are kept |

## Readings

- `state`: recording, starting or what is wrong
- `story_events_today`, `hidden_events_today`
- `last_story`: text of the last story event, e.g. for a notify. Updated 2 seconds after the event
- `away_summary`: what was unusual during the last absence
- `database_size`
- `prepared`: the last answer of a get which was prepared in the background (see below)

`get timeline entries [YYYY-MM-DD] [YYYY-MM-DD]` returns the timeline as JSON, `get timeline trends YYYY-MM-DD`
the curves of a day, `get timeline history device:reading <from> <to>` (Unix seconds) the values of a reading for the curves of
[Fresh UI](../fresh_ui/README.md), `get timeline details YYYY-MM-DD` the hidden events of a day, `get timeline noisy [YYYY-MM-DD]` the readings with the
most hidden events of a day (default today), e.g. to stop recording them with `set timeline ignore device:reading`.

FHEM waits for the answer of a get and is frozen meanwhile, so the gets never take long: an answer which isn't ready
after 0.3 seconds is prepared in the background, the get answers `{"loading": "<key>"}` and the reading `prepared`
changes to the key once it is ready. Ask again then, the prepared answer is kept until new events of its days arrive.
The detail page does this by itself.
