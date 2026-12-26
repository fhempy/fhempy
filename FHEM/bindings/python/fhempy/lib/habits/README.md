# Habits

habits learns what you switch by hand and suggests it as automation. Example: you come home, the motion sensor in
the hallway triggers and you switch on the light, every evening. After this would have been right 3 times in a row,
habits suggests *"When Hallway motion on (only if it is dark), then: set Hallway_light on"*. Accept it and FHEM
switches the light from then on.

## Set up

```
define habits fhempy habits
```

Or use the *Habits* tile in *Install modules* of the fhempy device. Nothing else has to be configured, habits learns
from all devices. The FHEM modules of fhempy have to be up to date (`update all https://raw.githubusercontent.com/fhempy/fhempy/master/controls_pythonbinding.txt`, restart FHEM), otherwise the state
says *FHEM update needed*.

New suggestions appear on the device page with *Accept* and *Reject* buttons, as readings `suggestion_<n>` and, if
there is a [push](../push/README.md) device, on your phone. With a [notifications](../notifications/README.md) device
they also show up in the notification center (one entry for all open suggestions; a single one can be accepted or
rejected right there). A dismissed entry comes back with the next new suggestion.

| Command | |
|---|---|
| `set habits accept <n>` | creates the automation (a `notify`, for times of day an `at`) in the room *Habits*. It runs in FHEM itself, also when fhempy is stopped, and you can change or delete it like any other notify |
| `set habits reject <n>` | never suggests it again |
| *edit* (button) | with the [automations editor](../doif_editor/README.md): opens the suggestion there as a new DOIF, e.g. to change the time, add a condition or another device. Saving it there counts as accepted (`set habits adopted <n> <name>`). Not for suggestions with a model over many values, only habits can decide them |
| `get habits draft <n>` | the suggestion as DOIF definition and attributes (JSON), used by the editor |
| `set habits reset` | forgets everything learned |
| `set habits import_history [days]` | forgets what was learned and learns again from what FHEM logged (default 14 days) |
| `get habits suggestions` | all open suggestions |
| `get habits rule <n>` | statistics of a suggestion and how strongly each context value is linked with it |
| `get habits candidates` | what habits is still learning, with the most strongly linked values (from 10 observations on, only links chance can't explain among all values). It answers right away; the linked values of the 5 best candidates take a while with thousands of readings and are shown from the next `get` on |
| `set habits decide <name>` | used by automations with a model over many values, decides whether to switch now |
| `get habits twins` | devices which are in FHEM twice |
| `set habits separate <device:reading>` | they are no twins, learn them separately again |

### Start with history

habits doesn't have to wait weeks for new events: right after `define` it replays what FHEM already logged in the
last 14 days. With the [timeline](../timeline/README.md) module it reads its database, which has all events of FHEM;
without it FileLog files and DbLog databases (the same event of several sources counts once). The reading `history` says how many events it learned from, suggestions found in the
history appear right away (without a push for each of them). Logged events don't say who switched a device, so a
change of a device FHEM can switch counts as user action like a wall switch. habits first reads the definitions of
all DOIF, notify, at, watchdog, WeekdayTimer, THRESHOLD and sequence devices. A change of a device which such a
definition names counts as automated when another device of the definition had an event up to 5 s before, the
automation itself had an event up to 3 s before or after (a DOIF writes its readings after its commands), or within
90 s of a time of the definition. Changes right after an event of any automation don't count either. The log says how
many changes were left out this way. What is automated already is never suggested anyway (see below).
`set habits import_history 30` learns again from the last 30 days.

## Only what people do

Only your own actions are learned, never what is already automated:

- **Set commands**: FHEM remembers for every `set` which client sent it. Commands from FHEMWEB, telnet, apps and voice
  assistants (connected through FHEMWEB or telnet) are user actions. Commands of DOIF, notify, at, watchdog and all
  other modules come without client and are automations. habits doesn't look at device names for this.
- **fhempy modules**: set commands of the tablet dashboard, the Matter bridge (Apple Home, Google Home, Alexa) and the
  MCP server (AI) are user actions (attribute `user_modules`), those of all other fhempy modules are automations.
- **Switched outside FHEM**: when a light goes on without any set command (wall switch, the button of a Shelly,
  Tuya or Zigbee device, its own app), that's a user action too. It doesn't matter which switch it was: habits learns
  that the light went on and switches it with FHEM in the future. This works for lights, radios, blinds, TVs and every
  other device FHEM can switch the same way: `set <device> on`, *playing* as `play`, channels like
  `set <device> state_l1 ON`, and positions, brightness or volume (`pct 100`): a blind moving by hand is learned
  with the position where it stops. Sensors (`genericDeviceType` motion,
  contact, ...) are only triggers. Changes right after a command of an automation are ignored, they might be caused
  by it (e.g. a DOIF publishing to MQTT). `attr habits physical 0` turns this off.
- **Scenes**: when 4 or more devices are switched within seconds of each other (a scene or script in an app, a group,
  "all off"), none of them is learned: the scene is the habit, not each of its lamps. Up to 3 devices together, and
  devices switched more than 4 seconds apart, still count. `get habits candidates` shows how many scenes were left out.
- **Messages and gateways**: readings of logs and messages (`log`, `log_level`, `message`, `error`, ...) are neither
  triggers nor conditions, neither are dates and times (departure times, server time) and seconds since 1970. A reading which comes up to 2 seconds before or after the actions of 3 or more devices, for
  at least 30 % of its changes, reports these actions (e.g. a gateway or hub) instead of causing them: it is no trigger
  from then on, and its suggestions are withdrawn.
- **Devices which follow others by themselves**: when a device changes without a set command within 1.5 seconds after
  another device (a group, a binding, a bridge or an automation outside FHEM, e.g. lamps which follow each other), no
  person did that. Rules whose hits are mostly like that aren't suggested, neither are times of day for such an
  action, and suggestions are withdrawn when it shows later.
- **Leaving a room**: when you switch off right after a motion or presence sensor reported, and that sensor stays quiet
  for 5 minutes afterwards, you left the room: the last motion was you walking out, it is no trigger for switching
  off. These switch offs teach a rule *When the sensor reports no motion for N minutes, then off* instead. N is
  learned from the times the sensor was quiet while the device was on and someone came back (reading, watching TV): the
  shortest whole minute which wouldn't have switched off too early in more than 20 % of the cases, plus a margin
  (2 to 60 minutes). It is suggested after 5 such switch offs and 20 quiet times. Accepted, it becomes a notify which
  starts an `at +N minutes` with every report of the sensor, so the device goes off N minutes after the last motion.
- **Off when someone is there**: *When motion (occupancy, presence) is reported, then off* is not suggested when the
  sensor is in the area of the device, even if it reported right before you switched off many times. Someone is there
  when it reports, switching off because of that makes no sense; leaving the room is learned as rule *no motion for N
  minutes, then off* (above). Same area means a common FHEM room (`attr room`, without `hidden` and rooms named like a
  TYPE, e.g. from autocreate), or without rooms a sensor which switches the device on or with which someone left.
  Motion in another room is allowed: *motion in the living room (and none in the bathroom any more), then bathroom
  light off*.
- **Already automated**: when a DOIF switches the light on with the motion sensor, you never do it by hand, so it is
  never suggested. In addition habits checks before each suggestion whether a notify, DOIF, at or another
  automation already uses the trigger and the device, and doesn't suggest it then.

### The same device twice

A lamp can be in FHEM twice, e.g. through zigbee2mqtt and a second integration, or as an MQTT2 device and a dummy that
mirrors it. Without merging, every habit would be learned twice and a switch at one of them would look like a second
action at the other one. habits recognises twins by behaviour, not by names: their readings change to the same value
within 1.5 seconds, at least 10 times and for at least 90 % of the changes of both. Two lamps of a group change
together too, so for devices FHEM can switch, a set command to one of them must also have switched the other one
(at least twice). The device which gets your set commands stays, the other one is ignored from then on and a set to
it counts as a set to the one that stays. Twins which later change apart (less than 80 % together) are separated
again, `get habits twins` lists them and `set habits separate <device:reading>` separates them by hand.

## How it learns

Every user action becomes a candidate rule with each event of the minute before (`window`, e.g. *motion on*, *door
open*, *TV on*) and with the time of day (*every day at 22:30*). Each later trigger is an observation:

- **hit**: you did the action within the window
- **miss**: you didn't, or did something else with the device
- **nothing**: the device already was in that state (the automation wouldn't have changed anything) or an automation
  switched it

Every reading of every device FHEM reports is context, nothing is preselected: brightness, temperatures, weather,
presence, the TV input, the state of the washing machine, a window... plus dark or bright, workday or weekend and the
time of day. habits keeps the changes of every reading as time series (technical readings like RSSI excluded). Readings which
change often (brightness, power) are thinned out, but the value at the time of every observation is kept, so
for each observation it knows all values at that moment, and for text values also how long ago they changed (*door
opened 2 minutes ago*). Context can matter, but doesn't have to: for each candidate a small decision tree looks at
all values and takes the split with the highest **information gain** (mutual information between "condition holds"
and hit/miss), at most 2 conditions, e.g. *only if lux ≤ 40* or *only if it is dark and the TV input is HDMI 2*. A
condition is only added if it explains at least 2 misses, single misses are noise. `get habits rule <n>` shows the
dependency of the strongest values in percent (information gain relative to the uncertainty of the outcome).

With thousands of values, some separate hits and misses by pure chance. That's why the condition is learned only from
the observations *before* the last 3 hits, and these 3 hits have to be predicted correctly with it (forward
validation): "3 times in a row" are always 3 times on new data.

### Habits which depend on many values

Some habits depend on many values a little each (brightness, a bit the time, whether the TV is on, the outside
temperature, ...), no two hard conditions describe them. When the conditions aren't enough and there are at least 40
observations, habits learns a **model over all values**: a logistic regression with L1 penalty (lasso). Every value
adds to the probability that you switch now, values which don't help get the weight 0, so with few observations only
the strongest ones count and with more data more come in. The penalty is chosen by cross validation, and like the
conditions the model has to predict the last 3 hits on new data. `get habits rule <n>` shows each value with its
share of the decision.

A model can't be written as condition of a notify: the automation of such a rule is a notify (or at) with
`set habits decide <name>`, habits calculates the probability with the current values and switches if it is at
least 50 % (reading `last_decision`). These automations only run while fhempy runs, the ones with conditions run in
FHEM itself.

A rule is suggested when

- it would have been right the last 3 times in a row under its condition (`min_streak`, hits at least 30 minutes
  apart),
- its hit rate is at least 80 % (`min_confidence`, older observations count less, half-life 30 days),
- chance can't explain it: a binomial test against how often you do the action anyway gives p ≤ 0.01
  (`max_p_value`). This also gives the **lift**: how many times more often the action follows the trigger than by
  chance.
- with a condition or a model it needs more hits: the condition was picked out of thousands of values, 3 of 3 under it
  can be chance. The lower bound of the 95 % Wilson interval of its hit rate must be at least 50 % (4 of 4).

When several triggers come before the same action (door open, then motion), the best one is suggested: highest hit
rate, lowest p-value, shortest delay.

## Attributes

| Attribute | Default | |
|---|---|---|
| `window` | 60 | seconds between trigger and your action |
| `min_streak` | 3 | times in a row it must have been right |
| `min_confidence` | 80 | minimum hit rate in percent |
| `max_p_value` | 0.01 | highest probability that the hits are chance |
| `physical` | 1 | learn changes without set command (wall switches, buttons on the device, other apps) |
| `user_modules` | dashboard,matter_bridge,mcp_server | fhempy modules whose set commands come from people |
| `ignore_devices` | | regexp of devices which are never learned |
| `automation_room` | Habits | room of the created automations |
| `push` | 1 | send new suggestions to the phones of the push module |

What habits learned is stored in the SQLite database `.fhempy/habits/<name>.db`: new values once a minute, the
rules every 6 hours, when fhempy stops and after each accept or reject. Once a day the values are sorted and the ones
which aren't needed any more are removed, this keeps the writes on SD cards and USB sticks low.
