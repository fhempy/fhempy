# autodiscovery

Finds devices in your network and via Bluetooth and offers to create them in FHEM.
fhempy defines `fhempy_discovery` on its own once after the installation, you don't
have to do anything.

```
define fhempy_discovery fhempy autodiscovery
```

## What happens

- Found devices are listed right on the detail page of `fhempy_discovery` and in the
  setup window after the installation. *Search now* starts a search at once.
- A device that shows up while FHEM is running opens a popup in every open FHEMWEB
  page: *Create*, *Ignore* or *Later*. Each device pops up only once, also with several
  fhempy instances (peers).
- Nothing is created automatically, you always decide.
- While the detail page is open, new devices show up there instead of a popup.
- Devices which already exist in FHEM aren't offered. The list *Found devices* shows
  them collapsed below the new devices (*Already in FHEM*, with a link to the device),
  ignored devices as well (*Ignored*, button *Offer again*). A search field filters
  the list by name, type, model or IP.
- A device deleted in FHEM is offered again in *Found devices* within a minute
  (without popup), *Create* sets it up again.

Found are:

| How | Devices |
|-----|---------|
| mDNS | Google Cast, HomeKit (not paired yet), Spotify Connect, Matter (commissioning mode) |
| UPnP | DLNA media renderers |
| Bluetooth | eQ-3 thermostats, Nespresso, Xiaomi/Ninebot scooters, Mi Flora, Mi thermometers, Mi scales, Oral-B toothbrushes, Govee, Matter devices to pair |
| Search | Tuya, Gree air conditioners, Xiaomi WiFi devices (miio), GoodWe inverters |
| MQTT | Every ESPHome/Zigbee2MQTT/Tasmota/... device which sends Home Assistant MQTT discovery |

## Notification center
With a [notification center](../notifications/README.md) (`define notifications fhempy notifications`) the bell in FHEMWEB shows *2 new devices found* with their names and a *Set up* button, which opens the list of found devices. Dismissed, it comes back only when another new device is found, not when a Bluetooth device comes and goes.

## MQTT devices

autodiscovery listens for Home Assistant MQTT discovery messages (`homeassistant/#`) on

- the broker on this computer (port 1883, e.g. Mosquitto or the MQTT2_SERVER of FHEM),
- brokers announced via mDNS (`_mqtt._tcp`),
- the broker of a `mqtt_ha_discovery` device, if you have one.

Each new device is offered on its own, *Create* defines a MQTT2_DEVICE with
`readingList` and `setList` (switch, light, sensor). *Create all* doesn't create MQTT
devices. If FHEM itself isn't connected to the broker yet (no MQTT2_SERVER on that port,
no MQTT2_CLIENT), a MQTT2_CLIENT `mqtt_broker` is created first, with `autocreate no`.
After connecting, autodiscovery sends `online` to `homeassistant/status`, like Home
Assistant does, so the devices send their discovery messages again.

Zigbee2MQTT needs `homeassistant: true` in its configuration.yaml to send them.

### Zigbee pairing

While a Zigbee2MQTT is running on one of these brokers, the detail page and the
*Found devices* dialog show *Start pairing*: Zigbee2MQTT lets new Zigbee devices join
for 254 seconds (countdown, *Stop pairing* ends it earlier). New devices show up as
found devices. "Running" is known from the retained messages `<base_topic>/bridge/state`
(online/offline, last will) and `<base_topic>/bridge/info` (only Zigbee2MQTT sends
`permit_join` there), no polling. Readings: `zigbee2mqtt` (running/not running),
`zigbee_pairing` (on/off/unavailable), `zigbee_pairing_until`.

### Zigbee2MQTT settings

`bridge/info` also has the settings of Zigbee2MQTT. The reading `zigbee_settings` shows
the ones worth a check, the [doctor](../doctor/README.md) suggests better values with a
button. By hand (Zigbee2MQTT 2 or newer, `<bridge>` from `get fhempy_discovery zigbee`):

`set fhempy_discovery zigbeeSettings <bridge> availability:on,mqtt_log:warning`

| Setting | Values |
|---|---|
| `availability`, `homeassistant`, `elapsed` | `on`, `off` |
| `log_level`, `mqtt_log` (log of every published message) | `debug`, `info`, `warning`, `error` |
| `last_seen` | `disable`, `ISO_8601`, `ISO_8601_local`, `epoch` |

Zigbee2MQTT writes them to its configuration.yaml and is restarted if needed. If it refuses
a change or doesn't answer, `zigbee_settings_error` shows why.

## Integrations of Home Assistant

About 230 integrations of Home Assistant which [ha_integration](../ha_integration/README.md) can run
describe how their devices are recognized, e.g. Sonos, Synology, WLED, Android TV or Reolink. fhempy
suggests the integration for a found device. *Add* opens its setup dialog, the integration
already knows the address of the device.

- Modules of fhempy go first. If one of them found the same device, or a device in FHEM has its
  address in the definition, the integration is only listed in *Also possible with Home Assistant*,
  without a popup.
- An integration which is set up already decides itself if a found device is new. It also learns the new
  address if the router gave one to its device.
- Bluetooth sensors are listed without a popup.
- Some devices announce nothing and are recognized by their MAC address and the name the router
  knows. For this fhempy sends a small packet to every address of the network once an hour.
- Cloud services can't be found in the network, choose them in *Install modules*.

`attr fhempy_discovery home_assistant 0` switches these suggestions off.

## Residents

*Add resident* searches the phones in your network and via Bluetooth. Pick the phone
of the person (and its Bluetooth address, the phone has to show its Bluetooth settings
during the search). fhempy creates

- `presence_<Name>_phone` (arp_presence) and `presence_<Name>_bluetooth` (bt_presence),
- `rr_<Name>` (ROOMMATE) and, if there is none yet, `rgr_Residents` (RESIDENTS).

The person is at home if any of both sees the phone.

## Bluetooth tags

*Add Bluetooth tag*: hold the tag right next to the Raspberry Pi, the tag with by far
the strongest signal is created as ble_presence device. AirTags and other Find My
tags change their address and aren't supported.

## Bluetooth scan

All Bluetooth modules share one scan, it runs passively where possible and stops while
a module connects to a device. If the adapter has problems the scan falls back to 10
seconds every 5 minutes for one hour.

The passive scan needs BlueZ with `--experimental` (and Linux 5.10 or newer). Without
it the scan runs actively, the reading `bluetooth_warning` and the detail page of
`fhempy_discovery` show a warning with a command to copy. Run it once on the Raspberry
Pi, it starts BlueZ with `--experimental`, also after a reboot.

## Attributes

| Attribute | Default | |
|-----------|---------|--|
| `popup` | 1 | 0: no popups, the devices are only listed |
| `ble` | continuous | `interval`: scan every `ble_interval` seconds, `off`: no Bluetooth |
| `ble_interval` | 300 | Seconds between two scans with `ble interval` |
| `notify` | | Name of a push device, found devices are also sent to your phone |
| `home_assistant` | 1 | 0: don't suggest integrations of Home Assistant |
| `mqtt` | auto | MQTT broker for MQTT devices: `auto`, `off` or `host[:port]` |
| `mqtt_username`, `mqtt_password` | | Login of the MQTT broker, if needed |
| `disable` | 0 | 1: stops all searches |

## Set / Get

- `set fhempy_discovery scan`: searches again now
- `set fhempy_discovery createAll`: creates all found devices without required input
- `set fhempy_discovery recreate <id>` / `recreateAll`: sets up MQTT devices which
  are in FHEM already again like new ones (readingList, setList, webCmd, stateFormat,
  devStateIcon, alias (friendly name), icon and the readings model, manufacturer,
  zigbeeModel/modelId are set like for a new device, attrTemplate leftovers removed).
  The FHEM name and the other attributes (room, group...) stay, so DOIFs and notifies
  keep working.
  In the dialog: *Set up again* in *Already in FHEM*.
- `set fhempy_discovery ignore <id>` / `unignore <id>`
- `set fhempy_discovery zigbeePairing [on|off]`: pairing of Zigbee2MQTT for 254s,
  only available while Zigbee2MQTT is running
- `get fhempy_discovery zigbee`: Zigbee2MQTT running, pairing and its end as JSON
- `get fhempy_discovery candidates`: all found devices as JSON (new, in FHEM, ignored)

## For developers

See [DEVELOPMENT.md](../../../../../../DEVELOPMENT.md#autodiscovery), every module
describes in its `manifest.json` how it's found.
