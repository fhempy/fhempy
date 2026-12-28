# Notification center (notifications)

One place for the technical notifications of all fhempy modules, each with a button: a new Zigbee2MQTT version with its release notes and an *Update now* button, an expired cloud login with *Log in again*, and so on.

```
define notifications fhempy notifications
```

<img src="screenshot.png" width="720" alt="Notifications">

FHEMWEB shows a bell with the number of open notifications at the top right of every page. A click opens the list, the detail page of the device shows all notifications including the dismissed and snoozed ones. The tablet dashboard doesn't show them, they are technical.

Every notification has
- **its buttons**, e.g. *Update now* runs `set z2m update`
- **Later** to hide it for 1 hour, 4 hours, a day or a week
- **Dismiss** to hide it until the module reports something new (e.g. the next version)
- **Show changes** for longer texts like release notes, **Learn more** for a link

Nothing is polled: the open FHEMWEB pages get every change right away over their existing connection.

A notification disappears on its own as soon as its subject is done: the update is installed, the error is solved, the login works again. The same happens when its device is deleted, renamed or disabled.

## On the phone (optional)

With a [push](../push/README.md) device new notifications are sent to the phones too, with the buttons:

```
attr notifications push push
attr notifications push_level warning
```

## Which modules send notifications

| Module | Notification |
|---|---|
| [appliance_monitor](../appliance_monitor/README.md) | washing machine, dryer or dishwasher done, with *Emptied* |
| [zigbee2mqtt](../zigbee2mqtt/README.md) | new Zigbee2MQTT version with release notes and *Update now* |

## For module developers

```python
from ..core import notify

await notify.publish(
    self.hash,
    "update",  # key, unique per device
    {"DE": "Version 2.7.0 verfügbar", "EN": "Version 2.7.0 available"},
    message={"DE": "Installiert ist 2.6.3.", "EN": "Installed: 2.6.3."},
    level="info",  # info, warning, error
    details=release_notes,  # markdown, shown with Show changes
    url="https://example.org/release",
    revision="2.7.0",  # dismissed until the revision changes
    actions=[
        notify.action(
            {"DE": "Jetzt aktualisieren", "EN": "Update now"},
            f"set {self.hash['NAME']} update",
        )
    ],
)
await notify.withdraw(self.hash, "update")  # e.g. after the update
```

Every notification needs a `withdraw` when its subject is done, also if that happened while fhempy didn't run. `await notify.resolved(self.hash, "offline")` is made for that: call it with every poll which works, it only sends something after a notification and once after the start. For keys which aren't known after a restart (e.g. warning ids) use `await notify.withdraw_others(self.hash, "warning_", current_keys)`.

`notify.link(label, "?detail=<device>")` is a button which opens a page instead of running a command (FHEMWEB address starting with `?` or `/`, or `https://...`).

For cloud logins: `await notify.login_failed(self.hash, "Tuya", f"set {name} login")` shows *Tuya login expired* with *Log in again* (without command the button opens the detail page), `await notify.login_ok(self.hash)` after each successful request removes it (cheap, only sends something after a warning or once after start).

Texts are plain strings or dicts by language. Publishing the same key again updates the notification without a new event or push. `progress=True` shows a spinner and disables the buttons (e.g. while the update runs). Without notification device nothing happens, notifications of the same fhempy process are handed over when the device is defined later.

From FHEM (e.g. a DOIF) a notification can be created with JSON:

```
set notifications publish {"key":"heating:filter","title":"Change the filter","level":"warning","actions":[{"label":"Done","cmd":"set notifications withdraw heating:filter"}]}
```

## Commands

| Command | |
|---|---|
| `set notifications publish <JSON>` | creates or updates a notification (key, title, message, level, details, url, revision, actions) |
| `set notifications withdraw <key>` | removes a notification |
| `set notifications dismiss <key>` | hides it until the module reports something new |
| `set notifications snooze <key> 1h\|4h\|1d\|1w` | hides it for a while |
| `set notifications run <key> <n>` | runs the command of button n |
| `set notifications undismiss_all` | shows dismissed and snoozed notifications again |
| `set notifications clear` | removes all notifications |
| `get notifications list` | all notifications as JSON |

Notifications of a deleted device are removed with it. Readings: `state` (`2 notifications`), `count`, `level` (worst open level or `none`), `new` (key of the latest new notification, e.g. for a notify), `last_action`.

## Attributes

| Attribute | |
|---|---|
| `bell` | `1` (default): the bell on every FHEMWEB page, `0`: only the detail page |
| `push` | name of a push device, empty (default): no phone notifications |
| `push_level` | lowest level sent to the phones: `info` (default), `warning`, `error` |
| `language` | `DE` or `EN`, default from `attr global language` |
