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
from all devices. The FHEM modules of fhempy have to be up to date (`update all`, restart FHEM), otherwise the state
says *FHEM update needed*.

New suggestions appear on the device page with *Accept* and *Reject* buttons, as readings `suggestion_<n>` and, if
there is a [push](../push/README.md) device, on your phone.

| Command | |
|---|---|
| `set habits accept <n>` | creates the automation (a `notify`, for times of day an `at`) in the room *Habits*. It runs in FHEM itself, also when fhempy is stopped, and you can change or delete it like any other notify |
| `set habits reject <n>` | never suggests it again |
| `set habits reset` | forgets everything learned |
| `get habits suggestions` | all open suggestions |
| `get habits rule <n>` | statistics of a suggestion and how strongly each context value is linked with it |
| `get habits candidates` | what habits is still learning |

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
- **Already automated**: when a DOIF switches the light on with the motion sensor, you never do it by hand, so it is
  never suggested. In addition habits checks before each suggestion whether a notify, DOIF, at or another
  automation already uses the trigger and the device, and doesn't suggest it then.

## How it learns

Every user action becomes a candidate rule with each event of the minute before (`window`, e.g. *motion on*, *door
open*, *TV on*) and with the time of day (*every day at 22:30*). Each later trigger is an observation:

- **hit**: you did the action within the window
- **miss**: you didn't, or did something else with the device
- **nothing**: the device already was in that state (the automation wouldn't have changed anything) or an automation
  switched it

With every observation habits keeps a snapshot of all context values: brightness (lux), temperatures, weather,
humidity, presence, the state of other devices, dark or bright, workday or weekend and the time of day. For each
candidate a small decision tree finds the condition under which the rule holds: the split of a context value with the
highest **information gain** (mutual information between "condition holds" and hit/miss), at most 2 conditions, e.g.
*only if lux ≤ 40* or *only if it is dark and on workdays*. `get habits rule <n>` shows the dependency of each value
in percent (information gain relative to the uncertainty of the outcome).

A rule is suggested when

- it would have been right the last 3 times in a row under its condition (`min_streak`, hits at least 30 minutes
  apart),
- its hit rate is at least 80 % (`min_confidence`, older observations count less, half-life 30 days),
- chance can't explain it: a binomial test against how often you do the action anyway gives p ≤ 0.01
  (`max_p_value`). This also gives the **lift**: how many times more often the action follows the trigger than by
  chance.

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

What habits learned is stored in `.fhempy/habits/<name>.json`.
