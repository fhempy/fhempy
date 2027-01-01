# Home Assistant integrations

Runs integrations of Home Assistant directly in FHEM, without a Home Assistant installation: their devices become FHEM devices, their values readings and their functions set commands.

This is not an official product of Home Assistant. Integrations made for HACS can be added with their GitHub link, see [Integrations from GitHub](#integrations-from-github-hacs).

*Install modules* of fhempy lists them in the category *Home Assistant*, the search finds them there as well. *Set up* opens the setup dialog, on a device which is only there for the setup:

```
define WLED fhempy ha_integration wled
```

[Autodiscovery](../autodiscovery/README.md) suggests the integration for many devices it finds in the network. Its setup dialog opens on the page of the device. The devices of the integration appear in FHEM by themselves.

As soon as there is a device, the device of the setup is deleted by itself, so FHEM only has the real devices. The integration goes on in the background. If the setup isn't finished or there is no device, it stays. FHEM shows unsaved changes afterwards: save the configuration.

The page of each device shows its integration and the state of it. *Manage* opens it, e.g. to add or remove an account or to change its settings. It opens by itself if it needs you, e.g. for a new login. The reading `integration` of each device has the state too. To add another account you can also use *Install modules* again.

The integration has a button *Change details* there for each account or device, if the integration offers it (about 200 do). It opens the setup dialog again with what you entered, e.g. to give it a new address or password. This also works while the device can't be reached. The devices, their names and settings in FHEM stay as they are. *Settings* are the other options of the integration.

Some accounts consist of parts, e.g. the places of a weather service, the roofs of a solar forecast or the repositories of GitHub. The integration lists them below the account, with buttons to add, change and remove them. 23 integrations have parts, e.g. `waqi`, `forecast_solar`, `google_weather`, `tomorrowio`, `github`, `nextdns`, `portainer` and `steam_online`.

If you delete the last device of an integration, the integration is deleted too after a minute, with its login.

About 680 of about 1000 integrations with a setup dialog can run. The search in the category *Home Assistant* also shows the others and why they can't:

* The login needs a service only Home Assistant has (OAuth with an application of Home Assistant), e.g. Netatmo.
* The manufacturer sends the data to a public address of Home Assistant (webhook).
* They have to connect to the device via Bluetooth.
* They need the MQTT or Modbus of Home Assistant.
* They only have calendars, notifications, voice assistants or calculate with other values.

These were tested with fhempy and simulated devices, all others are marked as not tested:

| Integration | Devices |
|---|---|
| `androidtv_remote` | Android TV, Google TV |
| `bthome` | Bluetooth sensors with BTHome, e.g. Shelly BLU, thermometers with ATC/pvvx firmware |
| `daikin` | Daikin air conditioners |
| `ecovacs` | Ecovacs Deebot vacuums |
| `generic` | Cameras with the address of a picture or stream |
| `govee_ble` | Govee Bluetooth thermometers |
| `homematicip_cloud` | Homematic IP with an Access Point |
| `ibeacon` | iBeacons: at home or away, distance |
| `lg_thinq` | LG ThinQ appliances |
| `mjpeg` | Cameras with an MJPEG stream |
| `reolink` | Reolink cameras, doorbells and recorders |
| `roborock` | Roborock vacuums |
| `ruuvitag_ble` | RuuviTag sensors |
| `tado` | Tado thermostats |
| `wled` | WLED lights |

## Cameras

37 integrations with cameras can run, e.g. `reolink`, `onvif`, `generic`, `mjpeg`, `ring`, `tplink` (Tapo), `ezviz`, `imou`, `foscam`, `axis`, `hikvision`, `doorbird`, `unifiprotect`, `blink`, `synology_dsm`, `motioneye` and `octoprint`. What the camera detects becomes readings (e.g. `motion`, `person`), what it can do set commands (e.g. the floodlight or the siren).

```
define Reolink fhempy ha_integration reolink
```

* The page of the device shows the current picture while it is open, Fresh UI also shows it in the room. The [dashboard](../dashboard/README.md) adds the cameras to its camera page by itself.
* `attr <camera> save_pictures_on motion,person` stores a picture when one of these readings changes to `on`, the buttons below the picture do the same. `set <camera> save_picture` stores one right away. The last 20 pictures are kept in `.fhempy/ha/pictures`, reading `last_picture` is the name of the newest one, e.g. for a `notify`.
* The images of other devices, e.g. the map of a robot, are shown on their page too.
* *Live* on the page of the device shows the video with sound, if the integration delivers a stream. *Talk* appears if the camera has a speaker and offers it in its stream (or with WebRTC, e.g. Ring). Browsers only allow the microphone on https pages. The dashboard shows the live picture too, also when somebody rings.
* The video is not converted, so a Raspberry Pi can do it. A browser which doesn't know the format of the camera (often H.265) shows no video: choose the smaller stream of the camera (mostly H.264) then. `mjpeg` and some others only have still pictures.
* *Recordings of the camera* on the page of the device lists what the camera or its recorder stored itself (`reolink`, `unifiprotect`, `motioneye`, `indi_allsky`): choose a day, then a recording. It is played with sound, with pause and a slider for the position. The camera is only asked when you open the list. A Reolink recording is in the temporary folder of the computer while you watch it, the integration deletes it after 10 minutes. If the browser can't show the high resolution (H.265), take the low one.
* The live picture and the recordings come from [go2rtc](https://github.com/AlexxIT/go2rtc), which fhempy downloads at the first use. It only runs while somebody watches. The browser connects to port 18556 (TCP and UDP) of the computer with fhempy.
* ffmpeg makes the still pictures of cameras which only have a stream and converts the sound for browsers, fhempy installs it if the system has none. 32-bit systems need `sudo apt install ffmpeg`.
* Home Assistant can receive events at a web address (webhook), fhempy has none. Reolink cameras send their events over a connection of their own, older ones are asked every 5 seconds. ONVIF cameras are asked with long polling.

## Bluetooth

23 integrations for sensors which send their values by themselves can run: `aranet`, `bluemaestro`, `bthome`, `chef_iq`, `govee_ble`, `ibeacon`, `inkbird`, `kegtron`, `leaone`, `moat`, `mopeka`, `private_ble_device`, `qingping`, `rapt_ble`, `ruuvitag_ble`, `sensirion_ble`, `sensorpro`, `sensorpush`, `thermobeacon`, `thermopro`, `tilt_ble`, `victron_ble` and `xiaomi_ble`.

They use the Bluetooth scan all modules of fhempy share, also the receivers of `esphome_ble_proxy` and `smlight_ble_proxy`. The setup dialog looks for devices for up to 30 seconds. Integrations which connect to a device, e.g. to switch it, can't run yet. A few of the above read some values with a connection, e.g. the battery of older Xiaomi sensors: these values are missing.

## Integrations from GitHub (HACS)

Many integrations are not part of Home Assistant, their authors offer them on GitHub, usually for HACS. fhempy can run them too:

1. Open *Install modules* and paste the GitHub link of the integration into the search, or into the field in the category *Home Assistant*.
2. *Trust and set up* installs it, then its setup dialog opens.

```
define Pump fhempy ha_integration <integration> <owner>/<repository>
```

* **It is code of a third party.** Neither fhempy nor Home Assistant has checked it, and it runs with the rights of fhempy. Only add integrations whose author you trust.
* fhempy checks first if the integration can run and tells why not. Not possible are integrations without a setup dialog, dashboard cards, themes and add-ons, integrations which need a part of Home Assistant fhempy doesn't have (e.g. its web pages, MQTT, calendars), and those which need a newer Home Assistant than the version fhempy uses.
* The newest release is installed, without releases the default branch. Nothing is updated by itself: the page of the device shows when there is a new version, *Update* or `set <name> update` installs it. If that fails, the last version goes on.
* If its libraries don't fit to the ones of the other integrations, it can't run together with them. The integrations of Home Assistant win.
* The browser and fhempy ask GitHub, only when you add an integration, update it or open its page.

## "Add integration to my Home Assistant" buttons

Many web pages have such a button. It can open the module installer with the integration:

1. *Switch on* at the top of the category *Home Assistant* sets the attribute `redirectTo fhempy_ha` for all FHEMWEB devices that don't use `redirectTo` yet. FHEMWEB then forwards the address of the button to the installer, all other unknown addresses still open the start page.
2. Enter the address shown there as "Home Assistant URL" on [my.home-assistant.io](https://my.home-assistant.io). This is needed once per browser, it is only stored in the browser. A Home Assistant address can stay there as well.

The buttons with which HACS opens a repository work the same way.

Nothing is installed before you press *Set up*.

## Logos

The installer shows the logos of [Home Assistant's collection](https://github.com/home-assistant/brands). The browser loads them from `brands.home-assistant.io` while the list is open, they are not part of fhempy. Without internet access it shows a symbol. All logos and names are trademarks of their owners and only identify the integration.

## Requirements

* About 80 MB of memory for the first integration, all of them share one process. Each further one needs about 3 to 15 MB.
* About 350 MB of disk space.
* Home Assistant needs Python 3.14, it is downloaded by itself if the system doesn't have it.
* The original files of a fixed Home Assistant version and the libraries come from PyPI and are stored in `.fhempy/ha`. Logins are stored there too (`.fhempy/ha/config`).

## Set

| Device | Command | Description |
|---|---|---|
| setup | `restart` | Connects the integration again |
| setup | `update` | Only integrations from GitHub: installs the newest version |
| setup | `create_devices` | Creates devices again that were deleted in FHEM |
| device | `save_picture` | Only cameras and images: stores the current picture |
| device | | Depends on what the device can do at the moment, e.g. `on`, `off`, `pct`, `rgb`, `desired-temp`, `start`, `return_to_base` |

The commands of *setup* are only there until the first device exists. A deleted device doesn't come back by itself, the button *Create* of its integration (*Manage*) creates it again. The last integration also removes the libraries.

## Readings of the devices

The main function has the usual FHEM names (`state`, `pct`, `rgb`, `temperature`, `desired-temp`, `volume`, `battery`), all other values the English name of Home Assistant. `connection` is `online` or `offline`, `integration` the state of the integration, e.g. `connected` or `login required`, `main_values` the readings for everyday use ([Fresh UI](../fresh_ui/README.md) shows them on the page of the device), `version` of an integration from GitHub is the installed release, `last_error` the error of the last command. Devices with pictures have their names in `pictures` and the newest stored one in `last_picture`.

## Attributes

| Attribute | Description |
|---|---|
| `language` | `DE` or `EN`, default from `attr global language` |
| `save_pictures_on` | Only cameras: readings, comma separated, which store a picture when they change to `on` |
