
# Zigbee2MQTT
This module installs and runs Zigbee2MQTT.

## Usage

Check if NodeJS is installed on your system
```
node --version
```
If it is not installed yet, follow the next steps:
```
curl -fsSL https://deb.nodesource.com/setup_current.x | sudo -E bash -
sudo apt install nodejs
```

When NodeJS was successfully installed you can go on in FHEM:

```
define z2m fhempy zigbee2mqtt
```

Wait a few minutes for the installation to finish. There are some readings which show you the status. It can take up to 10 minutes or sometimes even more.

The reading "installation" is going to be set to "successful" when finished.

### Web page

With [Fresh UI](../fresh_ui/README.md), *Zigbee2MQTT* appears in the menu as soon as the
installation is finished. The page opens inside FHEM, away from home too
([device_pages](../device_pages/README.md)). Without Fresh UI a weblink is created.
An older weblink `z2m_frontend` is replaced by it at the first start after the update,
unless you changed it.
Port and path are taken from `frontend` in `configuration.yaml`.

### Configuration

A new installation gets a `FHEM-ROOT-DIRECTORY/.fhempy/zigbee2mqtt/data/configuration.yaml`
with the adapter on `/dev/ttyUSB0` and the MQTT broker on `localhost`. Zigbee2MQTT
creates its own random network key at the first start, and it announces its devices
(`homeassistant`), so [autodiscovery](../autodiscovery/README.md) offers them in FHEM.

An existing configuration is never changed. If the adapter already has paired devices
from another installation, copy the `data` directory of that installation before the
first start, otherwise the devices have to be paired again.

### Start
```
set z2m start
```

### Stop
```
set z2m stop
```

### Update
```
set z2m update
```
The update stops Zigbee2MQTT, pulls the new version, always reinstalls the
dependencies (`pnpm install --frozen-lockfile`), builds it (`pnpm run build`)
and starts it again. The reading "update" shows the current step, the fhempy
log shows the pnpm output if a step fails.

If `node_modules` doesn't fit the installed version (e.g. after an
interrupted update), the dependencies are installed again on the next start.

### New versions in the notification center
Once a day (and after each start) the module asks GitHub for the latest
Zigbee2MQTT release. Readings `latest_version` and `update_available` show
the result. With a [notification center](../notifications/README.md)
(`define notifications fhempy notifications`) a new version appears there
with its release notes and an *Update now* button, which runs `set z2m update`.
While the update runs the notification shows a spinner, afterwards it is gone
(or says that the update failed, with *Try again*).

```
set z2m check_update
```
checks right away. `attr z2m update_check 0` turns the daily check off.

## Logging

Zigbee2MQTT writes its own log files to:

FHEM-ROOT-DIRECTORY/.fhempy/zigbee2mqtt/data/log/

The console output of Zigbee2MQTT goes to `FHEM-ROOT-DIRECTORY/.fhempy/log/<NAME>.log` (rotated at 5 MB), not to the fhempy log. If Zigbee2MQTT crashes, the last lines are written to the fhempy log.
