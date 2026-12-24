# ESPHome device

Brings [ESPHome](https://esphome.io) devices directly into FHEM, without MQTT and without Home Assistant. One FHEM device
per ESP with all its sensors, relays, lights, blinds and thermostats. The ESP sends every change immediately, nothing is
polled.

To build and flash the firmware, use the module [esphome](../esphome/README.md).

## Set up

Autodiscovery finds every ESP with `api:` in its YAML. If its API is encrypted, fhempy takes the key from the YAML files
of the [esphome](../esphome/README.md) module. If the firmware was built somewhere else, the tile asks for the key.

By hand:

```
define plug fhempy esphome_device plug.local
define plug fhempy esphome_device 192.168.1.50 <encryption key>
```

The key is in the YAML of the ESP:

```yaml
api:
  encryption:
    key: "..."
```

## Readings and set commands

The main function of the ESP (its only relay, light, blind, thermostat...) gets short names. Everything else starts with
the name from the YAML, e.g. `status_led` and `set plug status_led_on`.

| ESPHome | Readings | Set commands |
|---------|----------|--------------|
| switch | `state` | `on`, `off`, `toggle` |
| light | `state`, `pct`, `rgb`, `ct` (Kelvin), `white`, `effect` | `on`, `off`, `toggle`, `pct`, `rgb`, `ct`, `white`, `effect` |
| cover, valve | `state` (open, closed, opening, closing), `pct` (100 is open), `tilt` | `open`, `close`, `stop`, `pct`, `tilt` |
| climate, water_heater | `temperature`, `desired-temp`, `mode`, `action`, `fan_mode`, `swing_mode`, `preset` | `desired-temp`, `mode`, `fan_mode`, `swing_mode`, `preset` |
| fan | `state`, `fan_pct`, `oscillation`, `direction`, `preset` | `on`, `off`, `toggle`, `fan_pct`, `oscillation`, `direction`, `preset` |
| lock | `state` | `lock`, `unlock`, `open` |
| siren | `state` | `on`, `off`, `toggle`, `tone` |
| media_player | `state`, `volume`, `mute` | `play`, `pause`, `stop`, `volume`, `mute`, `play_url` |
| alarm_control_panel | `state` | `disarm`, `arm_home`, `arm_away`, `arm_night`, `arm_vacation`, `trigger` |
| sensor, binary_sensor, text_sensor | `<name>` | |
| number, select, text, date, time, datetime | `<name>` | `<name> <value>` |
| button | | `<name>` |
| event | `<name>`, an event for every press | |
| update | `<name>`, `<name>_installed`, `<name>_latest` | `<name>_install`, `<name>_check` |

Only what the ESP supports is shown. An ESP with several relays has no main function, all of them have their name in
front. An ESP with sensors only shows their values in `state`. The only temperature, humidity, illuminance, pressure,
power or energy sensor of an ESP is also available as the reading `temperature`, `humidity`...

Further readings: `connection` (online, offline), `name`, `address`, `mac`, `model`, `esphome_version`, `deep_sleep`.
Without main function `state` is the connection.

`icon`, `genericDeviceType`, `webCmd` and `devStateIcon` are set on the first connection, your own attributes stay.

## Actions

Actions of the YAML are set commands with arguments:

```yaml
api:
  actions:
    - action: play_tone
      variables:
        frequency: int
        title: string
      then:
        - logger.log: "..."
```

```
set plug play_tone 440 Hello
set plug play_tone frequency=440 title=Hello
```

Lists are separated with commas: `1,2,3`. The answer of an action which returns something is in the reading
`action_result`.

## Events

`homeassistant.event` in the YAML triggers an event in FHEM:

```yaml
on_press:
  - homeassistant.event:
      event: esphome.doorbell
      data:
        door: front
```

Readings: `event` (`esphome.doorbell`) and `event_data` (`{"door": "front"}`), e.g. for a notify on
`plug:event:.esphome.doorbell`.

## Change from MQTT

If the ESP is already in FHEM via MQTT, the tile of the autodiscovery shows it. Create the device, check its readings and
then use:

```
set plug replace_mqtt_device MQTT2_plug
```

This deletes the MQTT device and gives its name, alias, room, group, sortby and comment to the new device. The names of
readings and set commands may be different, so check your DOIFs, notifies and logs which use the device. After that,
`mqtt:` can be removed from the YAML.

## Firmware updates

If the YAML has an [update](https://esphome.io/components/update/) entity, a new version appears in the
[notifications](../notifications/README.md) with an update button. For firmware built with fhempy, the module
[esphome](../esphome/README.md) shows outdated devices.

## Attributes

- `esp_log`: writes the log of the ESP to the fhempy log, up to the given level (`none`, `error`, `warn`, `info`,
  `debug`, `verbose`). The ESP only sends what the `logger:` level in its YAML allows.

## Good to know

- [esphome_ble_proxy](../esphome_ble_proxy/README.md) and [infrared](../infrared/README.md) can use the same ESP at the
  same time, fhempy opens only one connection.
- ESPHome restarts the ESP if no program is connected to its API for 15 minutes. If fhempy isn't always running, set
  `reboot_timeout: 0s` in `api:`.
- Battery devices with `deep_sleep`: the readings keep their last values while the ESP sleeps, this isn't reported as an
  error. Set commands only work while it is awake.
- Cameras and voice assistants aren't supported.
