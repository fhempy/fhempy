# Home Assistant integrations

Runs integrations of Home Assistant directly in FHEM, without a Home Assistant installation: their devices become FHEM devices, their values readings and their functions set commands.

This is not an official product of Home Assistant. HACS and custom integrations are not supported.

```
define home_assistant fhempy ha_integration
```

The page of the device lists the integrations, the module installer has them in its category *Home Assistant*. *Add* downloads one, then its setup dialog opens on the page. The devices appear in FHEM by themselves.

More than 600 of about 1000 integrations with a setup dialog can run. The search also shows the others and why they can't:

* The login needs a service only Home Assistant has (OAuth with an application of Home Assistant), e.g. Netatmo.
* The manufacturer sends the data to a public address of Home Assistant (webhook).
* They need the Bluetooth, MQTT, Modbus or cameras of Home Assistant.
* They only have calendars, notifications, voice assistants or calculate with other values.

These were tested with fhempy and simulated devices, all others are marked as not tested:

| Integration | Devices |
|---|---|
| `androidtv_remote` | Android TV, Google TV |
| `daikin` | Daikin air conditioners |
| `ecovacs` | Ecovacs Deebot vacuums |
| `homematicip_cloud` | Homematic IP with an Access Point |
| `lg_thinq` | LG ThinQ appliances |
| `roborock` | Roborock vacuums |
| `tado` | Tado thermostats |
| `wled` | WLED lights |

An integration can also be defined directly: `define wled fhempy ha_integration wled`.

## "Add integration to my Home Assistant" buttons

Many web pages have such a button. *Switch on* on the page of `home_assistant` lets it lead to FHEM:

1. *Switch on* sets the attribute `redirectTo fhempy_ha` for all FHEMWEB devices that don't use `redirectTo` yet. FHEMWEB then forwards the address of the button to the page, all other unknown addresses still open the start page.
2. Enter the address shown there as "Home Assistant URL" on [my.home-assistant.io](https://my.home-assistant.io). This is needed once per browser, it is only stored in the browser. A Home Assistant address can stay there as well.

The page always asks before it adds something. If the integration of the button is not in the list, it says so.

## Requirements

* About 100 MB of memory for the first integration, all of them share one process. Each further one needs about 3 to 20 MB.
* About 350 MB of disk space.
* Home Assistant needs Python 3.14, it is downloaded by itself if the system doesn't have it.
* The original files of a fixed Home Assistant version and the libraries come from PyPI and are stored in `.fhempy/ha`. Logins are stored there too (`.fhempy/ha/config`).

## Set

| Device | Command | Description |
|---|---|---|
| list | `add <integration>` | Creates the device of an integration |
| list | `my_button on\|off` | Buttons of web pages lead to FHEM |
| integration | `restart` | Connects the integration again |
| integration | `create_devices` | Creates devices again that were deleted in FHEM |
| device | | Depends on what the device can do at the moment, e.g. `on`, `off`, `pct`, `rgb`, `desired-temp`, `start`, `return_to_base` |

A deleted device doesn't come back by itself. Deleting the device of the integration removes its login, the last one also the libraries.

## Readings of the devices

The main function has the usual FHEM names (`state`, `pct`, `rgb`, `temperature`, `desired-temp`, `volume`, `battery`), all other values the English name of Home Assistant. `connection` is `online` or `offline`, `last_error` the error of the last command.

## Attributes

| Attribute | Description |
|---|---|
| `language` | `DE` or `EN`, default from `attr global language` |
