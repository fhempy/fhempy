# Rooms (home_organizer)

FHEM has one attribute `room` for two different things: the **rooms of your home** (living room, kitchen, bath) and **technical groups** (Zigbee, MQTT2_DEVICE, Homematic, Logs, Batteries ...). After a few years most installations have more technical groups than rooms, and every tool that shows rooms (FHEMWEB menu, dashboard, voice assistants) shows both. This module keeps them apart.

```
define rooms fhempy home_organizer
```

<img src="screenshot.png" width="720" alt="Rooms page">

## The page

Open the device in FHEMWEB:

1. Tap one device or many on the left.
2. Tap the room. The rooms are always visible: on the right, on a phone at the bottom.

The devices are gone from the list at once, FHEM saves in the background. **Undo** takes back every change, one after the other.

- **Suggestions**: devices fhempy already has an idea for, sorted by room. *To Flur* takes all devices of one room, *Accept all suggestions* takes everything, the cross says a suggestion is wrong. There are new suggestions while you go on: when two devices named *Anna* are in one room, the other devices named *Anna* are suggested for it too.
- **Many devices**: search for a part of the name, show only lights, switches, blinds ... and take all of them with *Select all*. *Shift + click* selects a range. On a computer you can also drag the devices onto a room, or type the start of the room and press *Enter*. *Ctrl + Z* is undo, *Esc* clears the selection.
- **Which device is it?** Every tile has the symbol the device has in its room (also your own one from the attribute `icon`) and shows the current values: of two sensors called *Temperature* the one with 8 °C is outside. Symbol and values change as soon as the device reports something, and a tile lights up when its device is switched, opened or moved: press the switch or open the window and see which one it is. The torch lets a device show itself: with its own command (matter `identify`, zigbee2mqtt `effect`), a lamp blinks twice, a switch or plug is switched and back after 2 seconds. The page asks before it switches a plug, because something is connected to it. Press and hold a device (or click it with the right mouse button) to see all its readings and attributes, they change live. Doors, gates, locks, dummies and plugs with unknown state are never switched.
- **Needs no room**: for a weather service or a car. The device is not listed as device without room anymore, it has its own list.
- **Is this a room of the home?**: rooms fhempy isn't sure about, answer once with *Yes* or *No*.
- **A room**: tap it while no device is selected to see its devices, move them, take them out, rename the room or say it is no room.
- **Needs no room**: here the selected devices go into technical groups instead of rooms. Tap a group to put them in, tap it again to take them out, *New group* makes one. The other groups of a device stay.
- **Technical groups**: folded at the bottom, with the reason why fhempy thinks so, *Is a room* if it is wrong.

Moving a device only changes its room of the home: `Zigbee`, `MQTT2_DEVICE` and other groups stay in its `room` attribute, so nothing you built on them breaks. A device can't be moved into a technical group by mistake, groups are only offered under *Needs no room*.

## How rooms are told apart

1. your decision (*Is a room* / *Is no room*), always wins and is kept
2. rooms of FHEM and fhempy: `hidden`, `Unsorted`, `Logs`, `fhempy` ...
3. the name: words of rooms (Küche, Bad, Kinderzimmer Anna, EG, 1.OG, living room, kitchen ...) or technical words and names of module types (Zigbee, MQTT2_DEVICE, Homematic, Batterien, Logs, Alexa ...)
4. the devices: only DOIFs, notifies, logs, dummies and gateways → technical; most devices are also in a room of the home → a group across the home (e.g. *Favorites*); otherwise a room of the home

For rooms decided by 4 the page asks you. Suggestions for devices come from devices of the same hardware (`HM_1A2B3C_Sw_01` is in *Flur*, so `HM_1A2B3C_Sw_02` probably too), from devices with the same name, from the room in the name or alias, and from a word which only the devices of one room have in common (*Anna*); they are only suggestions.

## What other modules get

- **Dashboard**: the tablets show only the rooms of the home, technical groups never appear (no need to hide them on every tablet). The dashboards refresh when the groups change.
- **FHEMWEB menu**: the technical groups are folded under *Technik ▸* below the rooms of the home, with a link to this page (attr `fold_menu 0` turns it off). Nothing in your configuration changes for this.
- **Readings** for your own code: `rooms` (rooms of the home), `technical_rooms`, `unassigned` (number of devices without room).

Everything happens on FHEM events (define, delete, rename, attr room/alias), not by polling.

## Commands

| Command | |
|---|---|
| `set rooms move <device> [<room>]` | puts the device into a room of the home, its technical groups stay; without room: out of all rooms of the home. Several devices: `lamp1,lamp2` |
| `set rooms needs_room <device> yes\|no` | `no`: the device belongs to no room and is not listed as device without room |
| `set rooms group <device> add\|remove <group>` | puts the device into a technical group or takes it out, its rooms and other groups stay |
| `set rooms identify <device>` | the device shows itself (see above), the command doesn't ask |
| `set rooms undo` | takes back the last change |
| `set rooms room_kind <room> real\|technical\|auto` | room of the home or technical group, `auto`: fhempy decides again |
| `set rooms accept_suggestions` | puts every device without room into the suggested room |
| `set rooms refresh` | reads all rooms again |
| `get rooms overview` | rooms, groups and devices without room as JSON |

## Attributes

| Attribute | |
|---|---|
| `fold_menu` | `1` (default): technical groups folded in the FHEMWEB menu, `0`: menu as before |
| `language` | `DE` or `EN`, default from `attr global language` |
