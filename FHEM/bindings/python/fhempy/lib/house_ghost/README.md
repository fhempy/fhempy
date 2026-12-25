# House Ghost (Hausgeist)

A smart home game for the whole family. A ghost hides in one room of your home. The lamps there flicker and the ghost gives hints over a speaker ("Brr, I am cold, this is the coldest room"). Walk there: a motion sensor, a door contact or a tap on the phone finds it. Then the ghost sets a small light task. Solve it in 45 seconds and it is caught, and the next ghost hides. How many ghosts do you catch in 10 minutes?

```
define hausgeist fhempy house_ghost
```

Open the device on your phone: the page shows the rooms, starts the game and shows the hints, the time and the task.

## What you need

- At least **two rooms with a lamp** (attribute `room` of the lamps). That's enough to play, the phone shows and reads the hints.
- Nicer with: motion sensors or door contacts (the ghost is found when you walk in), a speaker with `set <device> speak <text>` (googlecast, bose_soundtouch, ...), temperature sensors (better hints).

The game finds rooms, lamps, sensors and speakers itself. Technical groups like Zigbee are no rooms (same rules as the module Rooms, `home_organizer`, its decisions are used).

## Safe for your home

- Only **lamps** are switched. Heating, locks, alarm systems, blinds and plugs are never part of the game.
- After the game every lamp is back as before: on, off and brightness. The states are kept in a file during the round, so this also works after a crash or restart of fhempy.
- Lamps you don't want in the game: tap them on the page (attribute `exclude`).
- FHEM sends events of the game devices to fhempy only while a round runs.

## How a round works

1. `set hausgeist start [player]` or the button on the page. The ghost hides in a room nobody was in during the last 2 minutes.
2. Every 20 s a lamp in its room flickers, every 30 s it gives a new hint: number of lamps, window or door, coldest/warmest room, music, motion sensor, number of letters and finally the first letter of the room.
3. Motion or an opened door in the ghost's room finds it. Walking through other rooms costs nothing. Rooms without sensor: tap the room on the page (`set hausgeist here <room>`), a wrong room costs 10 points.
4. The ghost blows out the lights and sets one of three tasks:
   - **Light trap**: turn on all lamps of the room again.
   - **Count**: turn on exactly N lamps (rooms with 2 or more lamps), held for 3 seconds.
   - **Blink**: turn one named lamp on 3 times.
5. Solved: caught, 10 to 100 points (the faster found, the more). Too slow: the ghost flees to another room. Not found within 2.5 minutes: it moves.
6. When the time is up the score goes into the high score list.

## Set

| Command | |
|---|---|
| `start [player]` | starts a round, the name is for the high score |
| `stop` | ends the round, the lamps go back |
| `here <room>` | somebody is in this room (used by the page) |
| `flicker <room>` | lets a lamp of the room flicker once, to try it |
| `reset_scores` | deletes the high score list |

## Get

`status` (running round as JSON), `setup` (rooms, lamps, sensors, speakers as JSON), `page`.

## Attributes

| Attribute | |
|---|---|
| `rooms` | rooms the ghost may hide in, comma separated, empty: all rooms with a lamp |
| `exclude` | lamps the game never switches |
| `speaker` | devices which speak the hints, empty: the first speaker found, `none`: no speech |
| `round_minutes` | length of a round, default 10 |
| `language` | DE or EN, default from `attr global language` |

## Readings

`state` (ready, hunting, challenge), `hint` (last thing the ghost said), `ghosts`, `points`, `last_ghosts`, `last_points`, `highscore`.
