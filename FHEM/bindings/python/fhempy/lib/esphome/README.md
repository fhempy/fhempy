
# ESPHome
This module installs and starts the ESPHome Device Builder (the ESPHome dashboard) to configure and update ESPHome devices via dashboard.

## Usage
```
define esp_home fhempy esphome
```
With [Fresh UI](../fresh_ui/README.md), *ESPHome* appears in the menu right away and opens inside FHEM, away from home too ([device_pages](../device_pages/README.md)). Without Fresh UI a weblink is created. An older weblink `esphome_dashboard` is replaced by it at the first start after the update, unless you changed it.

## Devices in FHEM
[esphome_device](../esphome_device/README.md) brings the devices into FHEM without MQTT. Autodiscovery finds them and takes the encryption key from the YAML files of this module.

## Firmware of the devices
ESPHome is updated together with fhempy. The devices keep the firmware they were installed with until you install them again. fhempy checks 10 minutes after the start and once a day which devices run a firmware built with an older ESPHome than the installed one:

- reading `firmware_outdated`: names of these devices or `none`
- `set <NAME> check_firmware`: check now
- `set <NAME> update_firmware`: build and install the firmware of these devices over the air, one after the other (takes a few minutes per device)

With a [notifications](../notifications/README.md) device, they show up in the notification center with an *Update* button, followed by the progress. Devices whose version is unknown (never seen online) are left out.

## MQTT
If ESPHome devices use `mqtt:`, the Device Builder connects to their broker for device discovery. fhempy starts it with the fixed MQTT client id `esphome-dashboard-fhempy-<NAME>`, so FHEM's MQTT2_SERVER autocreates only one MQTT2_DEVICE for it instead of a new one on every start.

## Logging
The output of the Device Builder (compile and upload logs too) goes to `FHEM-ROOT-DIRECTORY/.fhempy/log/<NAME>.log` (rotated at 5 MB), not to the fhempy log. If it crashes, the last lines are written to the fhempy log.
