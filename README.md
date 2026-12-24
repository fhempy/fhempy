<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/fhempy/fhempy/master/docs/images/logo-dark.svg">
    <img alt="fhempy" src="https://raw.githubusercontent.com/fhempy/fhempy/master/docs/images/logo-light.svg" width="440">
  </picture>
</p>

<p align="center">
  <a href="#-matter"><img src="https://img.shields.io/badge/Matter-supported-brightgreen?style=for-the-badge" alt="Matter supported" height="36"></a>
</p>

<p align="center">
  <b>96 ready-to-use integrations for <a href="https://fhem.de">FHEM</a>, written in Python. Now with Matter support.</b>
</p>

<p align="center">
  <a href="https://pypistats.org/packages/fhempy"><img src="https://img.shields.io/pypi/dm/fhempy" alt="Downloads"></a>
  <a href="https://github.com/fhempy/fhempy"><img src="https://img.shields.io/badge/python-3.12--3.15-blue" alt="Python 3.12-3.15"></a>
  <a href="https://pypi.org/project/fhempy/"><img src="https://img.shields.io/pypi/v/fhempy" alt="Version"></a>
  <a href="https://github.com/fhempy/fhempy/commits/master"><img src="https://img.shields.io/github/last-commit/fhempy/fhempy" alt="Last commit"></a>
  <a href="https://paypal.me/todominik"><img src="https://img.shields.io/badge/buy%20me%20a%20coffee-thx-yellow" alt="Buy me a coffee"></a>
</p>

<p align="center">
  <a href="#-quick-start">Quick start</a> ·
  <a href="#-matter">Matter</a> ·
  <a href="#-ai">AI</a> ·
  <a href="#-remote-access">Remote access</a> ·
  <a href="#-timeline">Timeline</a> ·
  <a href="#-habits">Habits</a> ·
  <a href="#-automations">Automations</a> ·
  <a href="#-tablet-dashboard">Tablets</a> ·
  <a href="#-modules">Modules</a> ·
  <a href="#-troubleshooting">Troubleshooting</a> ·
  <a href="#fhempy-peers-eg-extend-bluetooth-range">Remote peers</a> ·
  <a href="#write-your-own-module">Write your own module</a>
</p>

## ✨ Why fhempy?
- **Matter support**: control Matter lights, plugs, sensors, thermostats, locks and blinds directly from FHEM, also devices behind Hue, IKEA or Aqara bridges. And the other way round: use your FHEM devices in Apple Home, Google Home and Alexa, with voice control. See [Matter](#-matter).
- **Talk to FHEM with AI**: ask Claude or a local AI model *"switch off all lights when I leave the house"* and it creates the DOIF for you, which you approve with one click. See [AI](#-ai).
- **What happened at home?** The timeline shows all events as a readable story per day, e.g. of your holidays, without technical noise. See [Timeline](#-timeline).
- **Learns your habits**: switch the light on every time the motion sensor triggers, and after 3 times in a row fhempy suggests it as automation. Only what you do by hand counts, DOIF, notify and at are never learned. See [Habits](#-habits).
- **A modern dashboard for your tablets**: on the wall, next to the couch or at the front door, set up in a minute on the tablet itself, with doorbell camera and door opener. See [Tablet dashboard](#-tablet-dashboard).
- **FHEM on your phone, from anywhere**: one `define` gives you a fixed https address with password, no VPN app and no port forwarding. See [Remote access](#-remote-access).
- **Lots of devices out of the box**: Tuya, Xiaomi, Google Cast, Spotify, Zigbee2MQTT, ESPHome, solar inverters, cars, Bluetooth sensors and many more.
- **No Python fiddling**: fhempy sets up its own Python environment (even a newer Python if your system's is too old) and every module installs its libraries automatically the first time you use it.
- **Feels like any other FHEM device**: `define`, `set`, `get`, `attr` and readings work as usual.
- **Extend your range**: run modules on a remote Raspberry Pi, e.g. close to your Bluetooth devices.

## 🔗 Matter
fhempy brings [Matter](https://csa-iot.org/all-solutions/matter/) to FHEM. It installs and runs the same Matter server Home Assistant uses, no extra hardware or Docker needed:
```
define matter fhempy matter
set matter pair <code>
```
Use the pairing code printed on the device, or create one in Apple Home, Google Home or Alexa ("Connect to other apps"); the device keeps working there too. Every Matter device gets its own FHEM device with the matching commands (`on`, `off`, `pct`, `ct`, `position`, `desired-temp`, `lock`...) and readings. The [Matter README](FHEM/bindings/python/fhempy/lib/matter/README.md) explains every step, and the reading `next_step` always tells you what to do next.

**Your FHEM devices in Apple Home, Google Home and Alexa**: the Matter bridge makes FHEM devices available as Matter devices, so you can switch them in these apps and with Siri, Google Assistant/Gemini or Alexa. Everything stays local, no cloud account or gassistant-fhem/alexa-fhem setup needed:
```
define matterbridge fhempy matter_bridge
set matterbridge add Livingroom_Light
```
Then scan the QR code shown in FHEMWEB with your app. The [Matter bridge README](FHEM/bindings/python/fhempy/lib/matter_bridge/README.md) explains every step.

## 🤖 AI
Control FHEM in plain language with AI apps like Claude Desktop, Claude Code, LM Studio or Cursor:
```
define AI fhempy mcp_server
```
Copy the secret address shown in FHEMWEB into your AI app, then ask *"Which lights are on?"* or *"Switch off all lights when I leave the house."* Automations created by the AI wait for your approval, your passwords are never sent to the AI. The [MCP server README](FHEM/bindings/python/fhempy/lib/mcp_server/README.md) explains every step.

## 🎙️ Voice assistant
Talk to your FHEM, by voice or typed, right in FHEMWEB and on the tablet dashboard:
```
define assistant fhempy voice_assistant
```
Open the device, pick the AI (Gemini with a free quota, Claude or Ollama in your own network), paste the key and tap *Try it*. Then press the microphone button on any page and ask *"Is a window open somewhere?"*, say *"Blinds down except the bedroom"* or *"When the front door opens after 10 pm, hall light to 30 %"*. New automations are drafts until you say yes, locks, alarm systems and deleting always ask first, and no port is opened. The [voice assistant README](FHEM/bindings/python/fhempy/lib/voice_assistant/README.md) explains every step.

## 📱 Remote access
Open FHEM on your phone while you're away, in the normal browser:
```
define remote fhempy remote_access
```
Open the device in FHEMWEB, log in to Tailscale (free, with your Google, Microsoft, Apple or GitHub account) and allow access once. Then scan the QR code with your phone: FHEM is at `https://fhem.<your-name>.ts.net`, protected by a password. No VPN app, no port forwarding in the router, and FHEMWEB in your home network stays as it is. The [remote access README](FHEM/bindings/python/fhempy/lib/remote_access/README.md) explains every step.

## 🔔 Push notifications
Notifications on your phone and tablet, without app and without account (replaces Pushbullet):
```
define push fhempy push
```
Open the device on the phone and tap *Enable notifications*. Then send from notify or DOIF with `set push message Washing machine is done`, on Android also with picture and buttons which run FHEM commands. The [push README](FHEM/bindings/python/fhempy/lib/push/README.md) explains every step.

## 🕒 Timeline
See what happened at home, e.g. during your holidays:
```
define timeline fhempy timeline
```
fhempy records the events of all FHEM devices and shows them on the device page as a story per day: doors, lights, motion, who came home. Signal strength, last seen and similar technical events are hidden automatically, temperatures and power become small daily curves, and everything unusual while nobody was at home is highlighted. The [timeline README](FHEM/bindings/python/fhempy/lib/timeline/README.md) explains every step.

## 🧠 Habits
fhempy learns what you switch by hand and suggests it as automation:
```
define habits fhempy habits
```
When you switch the light on after the motion sensor triggered and this would have been right 3 times in a row, the device page suggests *"When Hallway motion on (only if it is dark), then: set Hallway_light on"*. `set habits accept 1` creates a notify which switches from then on. Changes by DOIF, notify, at and other modules are never learned, FHEM tells fhempy for every set command who sent it. Conditions like brightness, temperature, weather, presence or the time of day are learned from the data (information gain), chance is ruled out with a binomial test. Habits which depend on many values at once get a model over all values (lasso logistic regression) instead of a few conditions. The [habits README](FHEM/bindings/python/fhempy/lib/habits/README.md) explains every step.

## 🧩 Automations
Build automations without DOIF syntax, for beginners and power users:
```
define automations fhempy doif_editor
```
A full page editor like in Home Assistant: drag triggers, conditions, actions and devices from the sidebar into *WHEN*, *AND ONLY IF* and *THEN*, or start from a recipe (light on motion, appliance done, window open → heating ...) and fhempy only asks for the devices. The automation is shown as a sentence, live values show what is true right now, and the result is a normal DOIF which you can still edit by hand. Undo, keyboard shortcuts and the live DOIF code are there for power users. The [Automations README](FHEM/bindings/python/fhempy/lib/doif_editor/README.md) explains every step.

<img src="FHEM/bindings/python/fhempy/lib/doif_editor/screenshot-editor.png" width="720" alt="Automations editor">

## 🔍 Search
One search box for everything in FHEM, on every page:
```
define search fhempy search
```
Press **Ctrl+K** (⌘K on the Mac) or **/** and type: `kitchen` shows the room and its devices, `kitchen light off` switches the lights right away, `blind bath 50%` sets the blind, `set ` suggests devices, commands and values (Tab completes), `lamp:bri` finds readings and `list lamp` runs the command and shows the answer. Umlauts and upper case don't matter. The [search README](FHEM/bindings/python/fhempy/lib/search/README.md) explains every step.

<img src="FHEM/bindings/python/fhempy/lib/search/screenshot.png" width="720" alt="Search box">

## 🏠 Rooms
Rooms of the home and technical groups kept apart:
```
define rooms fhempy home_organizer
```
FHEM uses the attribute `room` for rooms (kitchen, bath) and for technical groups (Zigbee, MQTT2_DEVICE, Logs). fhempy tells them apart, shows every device without a room with a suggestion and lets you drag devices into rooms, their technical groups stay. The dashboard then shows only the rooms of the home and the FHEMWEB menu folds the technical groups under *Technik*. The [rooms README](FHEM/bindings/python/fhempy/lib/home_organizer/README.md) explains every step.

<img src="FHEM/bindings/python/fhempy/lib/home_organizer/screenshot.png" width="720" alt="Rooms page">

## 🩺 Health check
What is wrong in FHEM, in plain language:
```
define doctor fhempy doctor
```
Empty batteries, devices which went quiet or are unreachable, rules with errors, unsaved changes and the errors of the FHEM log, grouped and explained (*the FHEM module MAX can't be loaded, mostly a Perl package is missing*), each with a button to fix or open it. The log is not polled, FHEM hands every error line to fhempy. The [health check README](FHEM/bindings/python/fhempy/lib/doctor/README.md) explains every step.

<img src="FHEM/bindings/python/fhempy/lib/doctor/screenshot.png" width="720" alt="Health check">

## 🛎️ Notification center
Updates and problems of all modules in one place, with a button:
```
define notifications fhempy notifications
```
A bell with the number of open notifications at the top right of every FHEMWEB page. Modules hand over what needs you, e.g. *Zigbee2MQTT 2.7.0 available* with the release notes and an *Update now* button. Every notification can be snoozed or dismissed until something new comes. Phones get them only if you want (`attr notifications push <push device>`). The [notifications README](FHEM/bindings/python/fhempy/lib/notifications/README.md) explains every step.

<img src="FHEM/bindings/python/fhempy/lib/notifications/screenshot.png" width="720" alt="Notifications">

## 📱 Tablet dashboard
A modern dashboard for the tablets at home, in its own look and without configuration in FHEM:
```
define tablets fhempy dashboard
```
Open the device, scan the QR code with the tablet and choose where it is: on the wall, at the couch or at the door. Rooms and tiles come from your FHEM rooms, open windows are shown by name, and when somebody rings the door tablet shows the camera live, lets you talk and opens the door. Every tablet keeps its own layout. The [dashboard README](FHEM/bindings/python/fhempy/lib/dashboard/README.md) explains every step.

## 🚀 Quick start

### 1. Install fhempy
Copy & paste this line into the FHEM command field and press enter:
```
{eval GetFileFromURL("https://raw.githubusercontent.com/fhempy/fhempy/master/install_fhempy.pl")}
```

That's it. FHEM downloads the fhempy files and creates `fhempy_local`, which sets up everything else on its own. No restart, no `sudo` and no system packages needed. A window shows the progress until fhempy is ready, the state of `fhempy_local` in the room *fhempy* shows it too:

1. `Installing fhempy: 1/4 installing uv`
2. `Installing fhempy: 2/4 installing Python 3.13` (only if your system Python is older)
3. `Installing fhempy: 3/4 installing fhempy`
4. `Installing fhempy: 4/4 starting fhempy`

`fhempy_local` turns green with the fhempy version as soon as it's ready. If something goes wrong, the state shows the reason in red.

<p align="center"><img src="docs/images/install-dialog.png" alt="fhempy installation window: progress and setup tiles for Matter, Matter Bridge, Zigbee2MQTT and AI (MCP server)" width="800"></p>

When fhempy is ready, the window offers Matter, Matter Bridge, Zigbee2MQTT and the AI MCP server: one click creates the device.

On a new installation fhempy also creates `fhempy_start`, the [getting started](FHEM/bindings/python/fhempy/lib/getting_started/README.md) checklist: language, rooms, find devices, dashboard, notifications, health check, timeline and backup, each step with one button.

> [!NOTE]
> fhempy runs with Python 3.12 to 3.15. You don't need to upgrade your system for that: if your Python is older than 3.13 (e.g. Debian 12 Bookworm or Raspberry Pi OS Bookworm) or newer than fhempy supports, fhempy installs Python 3.13 for itself with [uv](https://docs.astral.sh/uv/). uv also installs all Python packages, which is much faster than pip.
>
> On Python 3.15 the `object_detection` module doesn't work yet, because there's no LiteRT (`ai-edge-litert`) for Python 3.15 so far.

The line runs [install_fhempy.pl](install_fhempy.pl): it adds the fhempy update source, downloads the fhempy FHEM modules (`update all pythonbinding`), loads them and defines `fhempy_local`. Running it again is harmless, e.g. after a failed try. If nothing happens at all, FHEM couldn't download the script from GitHub.

Optional: `sudo apt install libcpanel-json-xs-perl` makes FHEM decode fhempy messages much faster. Check it with `{InternalVal("fhempy_local", "JSON_BACKEND", "")}` in FHEM.

### 2. Bluetooth modules and piclock only: system packages
Most modules need nothing else. The Bluetooth modules ble_presence, bt_presence, eq3bt, miflora, mitemp and the piclock module still build some of their libraries, which needs these packages:
```
sudo apt install python3-dev python3-venv libffi-dev libssl-dev libjpeg-dev zlib1g-dev autoconf build-essential libglib2.0-dev libdbus-1-dev bluez libbluetooth-dev git
```

### 3. Define your first device
fhempy searches your network and Bluetooth on its own ([autodiscovery](FHEM/bindings/python/fhempy/lib/autodiscovery/README.md)). Found devices are shown right after the installation, new ones later as a popup, one click creates them.

The easiest way: click **+ Install modules** next to `fhempy_local` in the room *fhempy*. Search or browse all modules, click one and press *Set up*. If a module needs more information (e.g. a login or an IP address), the window asks for it and creates the device for you.

<p align="center"><img src="docs/images/module-installer.png" alt="fhempy module installer: search, categories and a tile with logo for every module" width="700"></p>

Of course you can also define devices like any other FHEM device, pick a module from the [list below](#-modules), for example:
```
define matter fhempy matter
define castdevice fhempy googlecast "Living Room"
define eq3bt fhempy eq3bt 00:11:22:33:44:66:77
```
The module's README (linked in the list) explains its options. Its Python libraries are installed automatically on first use.

### 🔄 Updates
Click the update icon of `fhempy_local` or run `set fhempy_local update`. fhempy installs the new version, restarts and also updates its FHEM modules (`10_BindingsIo.pm`, `10_fhempy.pm`, ...) and reloads them in FHEM. FHEM `update` and `shutdown restart` aren't needed for fhempy anymore. With `attr fhempy_local autoUpdate 1` fhempy installs new releases automatically at night (`autoUpdateTime`, default 03:00).

### 🐳 Docker
Running FHEM in Docker? There are two ways:

**Separate containers (recommended)**: [fhempy-docker](https://github.com/fhem/fhempy-docker) provides a ready-made image per module, e.g. `ghcr.io/fhem/fhempy-docker-<modulename>:latest`. System packages and security updates come with the image, nothing is installed into a running container. Start the container in the same network as FHEM and connect it with `define fhempy_peer_<modulename> BindingsIo fhempy-<modulename>:15733 fhempy`.

**Directly in the FHEM container** (e.g. [fhem-docker](https://github.com/fhem/fhem-docker)): fine for modules which only need Python packages (most cloud and network modules). fhempy creates its own Python environment in `.fhempy` of the FHEM directory, so keep that directory on a volume. Modules which need system packages (`apt install ...`) should use a separate container: packages installed into a running container are lost when it is recreated and don't get updates with the image.

For Bluetooth and Matter (both ways):
- Bluetooth: BlueZ runs on the host, the container needs `network_mode: host` and the host's D-Bus socket (`/run/dbus:/run/dbus:ro`)
- Matter: `network_mode: host` with IPv6, for Bluetooth commissioning also `cap_add: [NET_ADMIN, NET_RAW]`. Node.js is installed automatically, no D-Bus or Avahi needed.

## 🧩 Modules

### ☀️ Energy & solar
|Module | Description|
|-------|------------|
|[alphaesscloud](FHEM/bindings/python/fhempy/lib/alphaesscloud/)|Alpha ESS inverter cloud integration|
|[energie_gv_at](FHEM/bindings/python/fhempy/lib/energie_gv_at/)|Retrieve current Austrian energy status|
|[fusionsolar](FHEM/bindings/python/fhempy/lib/fusionsolar/README.md)|Retrieve data from FusionSolar|
|[goodwe](FHEM/bindings/python/fhempy/lib/goodwe/)|Get data from GoodWe inverters|
|[huawei_modbus](FHEM/bindings/python/fhempy/lib/huawei_modbus/)|Retrieve data from Huawei inverters|
|[netzburgenland_smartmeter](FHEM/bindings/python/fhempy/lib/netzburgenland_smartmeter/README.md)|Smart meter of Netz Burgenland: consumption and feed-in today, yesterday, month, year, meter reading and highest quarter hour power|
|[rct_power](FHEM/bindings/python/fhempy/lib/rct_power/README.md)|RCT Power inverter|
|[tibber](FHEM/bindings/python/fhempy/lib/tibber/README.md)|Get consumption data from tibber|
|[wienernetze_smartmeter](FHEM/bindings/python/fhempy/lib/wienernetze_smartmeter/)|Retrieve data from Wiener Netze smartmeter|
|[zappi](FHEM/bindings/python/fhempy/lib/zappi/README.md)|Zappi charger|

### 🚗 Cars
|Module | Description|
|-------|------------|
|[bmw](FHEM/bindings/python/fhempy/lib/bmw/README.md)|BMW and MINI (e.g. iX3) via official BMW CarData: battery, range, charging, doors, position, live values|
|[kia_hyundai](FHEM/bindings/python/fhempy/lib/kia_hyundai/README.md)|Kia/Hyundai/Genesis car, official Pleos API (EU) or app interface|
|[seatconnect](FHEM/bindings/python/fhempy/lib/seatconnect/README.md)|Control your Seat/Cupra car|
|[skoda_api](FHEM/bindings/python/fhempy/lib/skoda_api/README.md)|Skoda car via the official MyŠkoda Public API|
|[skodaconnect](FHEM/bindings/python/fhempy/lib/skodaconnect/README.md)|Control your Skoda car (old, unofficial Skoda Connect login)|
|[volvo](FHEM/bindings/python/fhempy/lib/volvo/)|Retrieve infos from your Volvo car (only new API)|
|[volvo_software_update](FHEM/bindings/python/fhempy/lib/volvo_software_update/README.md)|Get notified about Volvo software updates|

### 🏠 Smart home devices
|Module | Description|
|-------|------------|
|[appliance_monitor](FHEM/bindings/python/fhempy/lib/appliance_monitor/README.md)|Washing machine, dryer and dishwasher on a metering plug: learns the programs, tells program, time left, end time and done within 30 seconds, gets better with every program|
|[erelax_vaillant](FHEM/bindings/python/fhempy/lib/erelax_vaillant/README.md)|Control eRelax Vaillant|
|[esphome](FHEM/bindings/python/fhempy/lib/esphome/README.md)|Installs and starts the ESPHome dashboard for easy ESPHome device management|
|[esphome_device](FHEM/bindings/python/fhempy/lib/esphome_device/README.md)|ESPHome devices directly in FHEM without MQTT: found automatically, live values, relays, lights, blinds, thermostats, actions and events|
|[gree_climate](FHEM/bindings/python/fhempy/lib/gree_climate/README.md)|Control Gree HVAC devices|
|[heating_control](FHEM/bindings/python/fhempy/lib/heating_control/README.md)|Heating control for mixer, circulation pump and room thermostats: very simple schedules, vacation in one tap, learns the right flow temperature with the weather forecast|
|[homekit](FHEM/bindings/python/fhempy/lib/homekit/README.md)|Control HomeKit devices|
|[infrared](FHEM/bindings/python/fhempy/lib/infrared/README.md)|Control TVs, air conditioners and fans by infrared (and 433 MHz) via ESPHome IR/RF proxies, learn the buttons of the original remote|
|[matter](FHEM/bindings/python/fhempy/lib/matter/README.md)|Control Matter devices (lights, plugs, sensors, thermostats, locks, blinds), also devices behind Hue/IKEA/Aqara bridges|
|[matter_bridge](FHEM/bindings/python/fhempy/lib/matter_bridge/README.md)|Use FHEM devices in Apple Home, Google Home, Alexa and SmartThings, including voice control|
|[meross](FHEM/bindings/python/fhempy/lib/meross/README.md)|Control Meross devices|
|[miio](FHEM/bindings/python/fhempy/lib/miio/README.md)|Control Xiaomi WiFi devices|
|[mqtt_ha_discovery](FHEM/bindings/python/fhempy/lib/mqtt_ha_discovery/)|Support Home Assistant MQTT discovery|
|[nefit](FHEM/bindings/python/fhempy/lib/nefit/README.md)|Control Nefit devices|
|[pyit600](FHEM/bindings/python/fhempy/lib/pyit600/README.md)|Control Salus iT600 devices|
|[ring](FHEM/bindings/python/fhempy/lib/ring/README.md)|Ring doorbell/chime/cam|
|[tuya](FHEM/bindings/python/fhempy/lib/tuya/README.md)|Recommended: control Tuya devices locally incl. real-time updates (only WiFi devices)|
|[tuya_cloud](FHEM/bindings/python/fhempy/lib/tuya_cloud/README.md)|Control Tuya devices via cloud incl. real-time updates (WiFi & ZigBee)|
|[tuya_smartlife](FHEM/bindings/python/fhempy/lib/tuya_smartlife/README.md)|Recommended: control Tuya devices via cloud incl. real-time updates (WiFi & ZigBee)|
|[ventilation](FHEM/bindings/python/fhempy/lib/ventilation/README.md)|Ventilation hints: when airing a room helps (humidity inside against outside, CO2, cooling) and when not, warns about windows open too long|
|[warema](FHEM/bindings/python/fhempy/lib/warema/)|Control Warema devices|
|[xiaomi_gateway3](FHEM/bindings/python/fhempy/lib/xiaomi_gateway3/README.md)|Xiaomi Gateway V3 (only V3!)|
|[xiaomi_tokens](FHEM/bindings/python/fhempy/lib/xiaomi_tokens/README.md)|Retrieve all Xiaomi tokens from the cloud|
|[zigbee2mqtt](FHEM/bindings/python/fhempy/lib/zigbee2mqtt/README.md)|Install, update and run a Zigbee2MQTT server|

### 📶 Bluetooth
|Module | Description|
|-------|------------|
|[ble_fitness](FHEM/bindings/python/fhempy/lib/ble_fitness/README.md)|Heart rate straps (Polar, Garmin, Wahoo), power meters and smart trainers (Wahoo KICKR, Tacx, Elite): live values, workout summary, ERG mode|
|[ble_monitor](FHEM/bindings/python/fhempy/lib/ble_monitor/README.md)|Supports a lot of BLE devices|
|[ble_presence](FHEM/bindings/python/fhempy/lib/ble_presence/README.md)|Presence detection incl. RSSI for Bluetooth Low Energy|
|[ble_reset](FHEM/bindings/python/fhempy/lib/ble_reset/README.md)|Resets all Bluetooth adapters every few hours|
|[blue_connect](FHEM/bindings/python/fhempy/lib/blue_connect/README.md)|Blue Connect pool sensor|
|[bt_presence](FHEM/bindings/python/fhempy/lib/bt_presence/README.md)|Presence detection incl. RSSI for Bluetooth|
|[chefbbq](FHEM/bindings/python/fhempy/lib/chefbbq/README.md)|CHEFBBQ Bluetooth BBQ thermometer with 4 probes|
|[eq3bt](FHEM/bindings/python/fhempy/lib/eq3bt/README.md)|Control EQ3 Bluetooth thermostats|
|[esphome_ble_proxy](FHEM/bindings/python/fhempy/lib/esphome_ble_proxy/README.md)|ESPHome Bluetooth proxies as additional Bluetooth adapters for all Bluetooth modules|
|[gfprobt](FHEM/bindings/python/fhempy/lib/gfprobt/)|Control GF Pro Bluetooth irrigation control|
|[mantra_ble](FHEM/bindings/python/fhempy/lib/mantra_ble/README.md)|mAntra ceiling fan lamps|
|[miflora](FHEM/bindings/python/fhempy/lib/miflora/README.md)|Xiaomi BLE plant sensor|
|[miscale](FHEM/bindings/python/fhempy/lib/miscale/README.md)|Xiaomi Mi Scale V1/2 support|
|[mitemp](FHEM/bindings/python/fhempy/lib/mitemp/README.md)|Xiaomi BLE temperature/humidity sensor|
|[mitemp2](FHEM/bindings/python/fhempy/lib/mitemp2/README.md)|Xiaomi BLE temperature/humidity sensor v2|
|[nespresso_ble](FHEM/bindings/python/fhempy/lib/nespresso_ble/README.md)|Nespresso Bluetooth coffee machine|
|[oralb](FHEM/bindings/python/fhempy/lib/oralb/README.md)|Oral-B iO, Genius and Smart toothbrushes: live brushing time, mode and pressure, battery, last session, settings (ring colour, brushing time, modes)|
|[scooter](FHEM/bindings/python/fhempy/lib/scooter/README.md)|Xiaomi and Ninebot e-scooters (also with Scooter Hacking Utility firmware): battery, range, mileage, connects automatically when nearby|
|[smlight_ble_proxy](FHEM/bindings/python/fhempy/lib/smlight_ble_proxy/README.md)|Bluetooth of SMLIGHT SLZB gateways (SLZB-OS) as additional receiver for the Bluetooth modules|

### 🎵 Media
|Module | Description|
|-------|------------|
|[bose_soundtouch](FHEM/bindings/python/fhempy/lib/bose_soundtouch/README.md)|Bose SoundTouch speakers usable again after the Bose cloud shutdown: presets, internet radio, multiroom, text to speech, set up automatically, same commands as BOSEST|
|[dlna_dmr](FHEM/bindings/python/fhempy/lib/dlna_dmr/)|Control DLNA MediaRenderer devices|
|[googlecast](FHEM/bindings/python/fhempy/lib/googlecast/README.md)|Control Cast devices and stream Spotify|
|[google_translate_tts](FHEM/bindings/python/fhempy/lib/google_translate_tts/README.md)|Online text to speech with Google Translate (no account) for Cast speakers, Bose SoundTouch and the voice assistant|
|[piper](FHEM/bindings/python/fhempy/lib/piper/README.md)|Local text to speech without cloud: natural voices for Cast speakers, Bose SoundTouch and the voice assistant|
|[spotify](FHEM/bindings/python/fhempy/lib/spotify/README.md)|Control Spotify Connect and use FHEM as Spotify Connect player|

### 🔍 Presence & discovery
|Module | Description|
|-------|------------|
|[arp_presence](FHEM/bindings/python/fhempy/lib/arp_presence/)|ARP based presence detection, works also for iOS|
|[autodiscovery](FHEM/bindings/python/fhempy/lib/autodiscovery/README.md)|Finds devices in your network and via Bluetooth, adds residents and Bluetooth tags|
|[discover_ble](FHEM/bindings/python/fhempy/lib/discover_ble/README.md)|Replaced by autodiscovery|
|[discover_mdns](FHEM/bindings/python/fhempy/lib/discover_mdns/README.md)|Replaced by autodiscovery|
|[discover_upnp](FHEM/bindings/python/fhempy/lib/discover_upnp/README.md)|Replaced by autodiscovery|

### 🧰 Information & tools
|Module | Description|
|-------|------------|
|[dashboard](FHEM/bindings/python/fhempy/lib/dashboard/README.md)|Modern dashboard for wall, couch and door tablets: set up on the tablet in a minute, doorbell with live video, talking and door opener|
|[doif_editor](FHEM/bindings/python/fhempy/lib/doif_editor/README.md)|Automations: visual full page editor for DOIF with drag and drop, recipes and the overview of all automations|
|[doctor](FHEM/bindings/python/fhempy/lib/doctor/README.md)|Health check: empty batteries, quiet or unreachable devices, rule errors and FHEM log errors, grouped and explained in plain language with a fix button|
|[ddnssde](FHEM/bindings/python/fhempy/lib/ddnssde/)|Dynamic DNS updater for the free ddnss.de service|
|[fhem_forum](FHEM/bindings/python/fhempy/lib/fhem_forum/README.md)|Notifies about unread replies and posts in the FHEM forum, with filter for terms|
|[fresh_ui](FHEM/bindings/python/fhempy/lib/fresh_ui/README.md)|Fresh, modern look for FHEMWEB: start page with what needs you, rooms at a glance, commands confirmed by the device, clear device pages, Ctrl+K command bar, light and dark mode, phone layout, switchable back to classic|
|[geizhals](FHEM/bindings/python/fhempy/lib/geizhals/README.md)|Retrieve prices from geizhals|
|[geosphere](FHEM/bindings/python/fhempy/lib/geosphere/README.md)|Official weather of GeoSphere Austria for your address: station values, rain in the next minutes, forecast with solar radiation for PV and weather warnings|
|[getting_started](FHEM/bindings/python/fhempy/lib/getting_started/README.md)|Getting started: checklist for a new FHEM (language, rooms, devices, dashboard, notifications, health check, timeline, backup), each step with one button|
|[github_backup](FHEM/bindings/python/fhempy/lib/github_backup/)|Backup FHEM config to GitHub|
|[github_restore](FHEM/bindings/python/fhempy/lib/github_restore/)|Restore FHEM config from GitHub|
|[habits](FHEM/bindings/python/fhempy/lib/habits/README.md)|Learns what you switch by hand (e.g. light on with the motion sensor) and suggests it as automation after 3 times in a row|
|[home_organizer](FHEM/bindings/python/fhempy/lib/home_organizer/README.md)|Rooms: sets up the rooms of the home in one page, tells technical groups (Zigbee, MQTT2_DEVICE, Logs) apart, devices by drag and drop, the dashboard shows only real rooms|
|[ikos](FHEM/bindings/python/fhempy/lib/ikos/README.md)|Check prices for Ikos resorts|
|[mcp_server](FHEM/bindings/python/fhempy/lib/mcp_server/README.md)|Control FHEM with AI apps (Claude, LM Studio...), the AI can also create automations for you|
|[notifications](FHEM/bindings/python/fhempy/lib/notifications/README.md)|Notification center in FHEMWEB: updates and problems of all modules with a button, e.g. a new Zigbee2MQTT version with Update button, optional on the phone|
|[object_detection](FHEM/bindings/python/fhempy/lib/object_detection/README.md)|TensorFlow Lite object detection|
|[openmeteo_weather](FHEM/bindings/python/fhempy/lib/openmeteo_weather/README.md)|Weather and forecast from Open-Meteo (replaces google_weather)|
|[openwrt](FHEM/bindings/python/fhempy/lib/openwrt/README.md)|Manage an OpenWrt router: devices and presence, WireGuard VPN server with QR codes, VPN connections with devices, services or an own Wi-Fi through them, everything editable in LuCI|
|[piclock](FHEM/bindings/python/fhempy/lib/piclock/README.md)|Create a LED clock with MAX7219|
|[prusalink](FHEM/bindings/python/fhempy/lib/prusalink/README.md)|Prusa 3D printer|
|[push](FHEM/bindings/python/fhempy/lib/push/README.md)|Push notifications to phones and tablets (Android, iPhone), no app and no account, replaces Pushbullet|
|[remote_access](FHEM/bindings/python/fhempy/lib/remote_access/README.md)|FHEM on your phone from anywhere: https address with password via Tailscale Funnel, no VPN app or port forwarding|
|[search](FHEM/bindings/python/fhempy/lib/search/README.md)|One search box for everything in FHEM (Ctrl+K on every page): devices, rooms, readings, commands with suggestions, "kitchen light off" switches right away|
|[system_update](FHEM/bindings/python/fhempy/lib/system_update/README.md)|Keeps the Raspberry Pi up to date: security updates every night, backup before and health check after each update, critical packages only on your click|
|[timeline](FHEM/bindings/python/fhempy/lib/timeline/README.md)|What happened at home, e.g. during the holidays: all events as readable story per day, without technical noise|
|[voice_assistant](FHEM/bindings/python/fhempy/lib/voice_assistant/README.md)|Talk to FHEM by voice or text: questions, switching and automations with Gemini, Claude or Ollama, microphone button in FHEMWEB and the dashboard|
|[websitetests](FHEM/bindings/python/fhempy/lib/websitetests/)|Do some basic website checks|
|[wienerlinien](FHEM/bindings/python/fhempy/lib/wienerlinien/README.md)|Wiener Linien departure times|
|[wireguard](FHEM/bindings/python/fhempy/lib/wireguard/README.md)|Your own VPN server into the home network: QR code for the WireGuard app, port forwarding via UPnP, also connects other sites|
|[wireguard_client](FHEM/bindings/python/fhempy/lib/wireguard_client/README.md)|Connect this computer to a WireGuard VPN server elsewhere (FRITZ!Box, OpenWrt, fhempy wireguard): paste the configuration or scan its QR code, site to site without port forwarding|
|[helloworld](FHEM/bindings/python/fhempy/lib/helloworld/)|Hello World example for developers to start writing their own module|

## 🩺 Troubleshooting
- **`fhempy_local` stays red**: open the device `fhempyserver_15733` in FHEM. Its reading `python` shows the Python version fhempy found, or why it can't start.
- **Where is the log?** fhempy writes its own log file next to the FHEM log: `log/fhempy-YYYY-MM-DD.log`. Set `attr fhempyserver_15733 verbose 5` for debug output.
- **`Installing fhempy failed: ...`**: the state of `fhempy_local` names the reason, the fhempy log has the details. If uv can't be downloaded from github.com and the system Python has no venv support, run `sudo apt install python3-venv` and restart fhempy with `set fhempyserver_15733 restart`.
- **A module doesn't work**: check its README first. Questions are welcome in the [FHEM forum](https://forum.fhem.de/), bugs in the [GitHub issues](https://github.com/fhempy/fhempy/issues).

## ESPHome Bluetooth proxies
An ESP32 with ESPHome's `bluetooth_proxy` extends the range of all Bluetooth LE modules which use the shared scan or bleak (autodiscovery, ble_fitness, ble_presence, ble_monitor, oralb, blue_connect, eq3bt, gfprobt, mitemp2, scooter). Define one [esphome_ble_proxy](FHEM/bindings/python/fhempy/lib/esphome_ble_proxy/README.md) device per ESP32, ready-made proxies are found by autodiscovery. fhempy connects each device through the adapter or proxy with the best signal.

SMLIGHT SLZB gateways (e.g. SLZB-06MU) with SLZB-OS have their own BLE proxy, which forwards advertisements without replacing the firmware (Zigbee and Thread border router keep working). Define one [smlight_ble_proxy](FHEM/bindings/python/fhempy/lib/smlight_ble_proxy/README.md) device per gateway. It only receives advertisements (autodiscovery, ble_presence, ble_monitor), connections still need a local adapter or an ESPHome proxy.

## Bluetooth auto recovery
Modules using Bluetooth LE via bleak (ble_fitness, blue_connect, eq3bt, gfprobt, mitemp2) detect a stuck Bluetooth adapter and try to recover it automatically. After 3 failed connection attempts in a row (connect errors, or scans which don't see any device at all) the adapter gets recovered, each time escalating one stage further:
1. Power cycle the adapter via BlueZ D-Bus. No extra permissions needed besides the `bluetooth.conf` policy from the module README.
2. Reset the adapter via [bluetooth-auto-recovery](https://github.com/Bluetooth-Devices/bluetooth-auto-recovery) (MGMT power cycle, USB reset). Requires `CAP_NET_ADMIN` for the fhempy process.
3. Restart bluetoothd via `sudo -n systemctl restart bluetooth`. Requires a sudoers entry.

If bluetoothd doesn't answer on D-Bus at all, it gets restarted right away. Stages without the required permissions are skipped. Two recoveries of the same adapter are at least 5 minutes apart (doubling up to 1 hour while the adapter doesn't recover). The reading `connection_recovery` shows the last recovery of a device.

Allow stage 2 by adding `CAP_NET_ADMIN` to the service which starts fhempy (`fhem` on FHEM installations, `fhempy` on remote peers):
```
sudo systemctl edit fhem
```
```
[Service]
AmbientCapabilities=CAP_NET_ADMIN
```

Allow stage 3 via `sudo visudo` (replace `fhem` with the user running fhempy, e.g. `pi` on remote peers):
```
fhem    ALL=NOPASSWD: /usr/bin/systemctl restart bluetooth
```

## fhempy peers (e.g. extend Bluetooth range)
fhempy can run modules on other computers (peers), e.g. a Raspberry Pi close to your Bluetooth devices or a more powerful machine for video object detection. FHEM finds peers on its own and creates a `fhempy_peer_<IP>` device; set a device's `IODev` to it to run that device there.

### Install a peer from FHEM (no terminal needed)
1. Prepare the Raspberry Pi with the [Raspberry Pi Imager](https://www.raspberrypi.com/software/): in the settings set a host name (e.g. `fhempy-bt`), user and password and **enable SSH**.
2. Start the Pi and enter in FHEM:
```
set fhempy_local installPeer fhempy-bt.local pi <password>
```
Use the host name from step 1 with `.local` or the IP address of the Pi, and the user and password you set. The reading `peer_install` of `fhempy_local` shows the progress (system packages, Python, fhempy, service). When it's done, `fhempy_peer_<IP>` is ready. The password is only used for this installation, fhempy doesn't store it.

The peer gets everything at once: the system packages for the Bluetooth modules, Bluetooth permissions for the [auto recovery](#bluetooth-auto-recovery) and a systemd service which starts fhempy on boot. Running `installPeer` again repairs an installation.

### Install a peer from its terminal
Log in to the peer (not your FHEM machine) and run:
```
curl -fsSL https://raw.githubusercontent.com/fhempy/fhempy/master/install_systemd_fhempy.sh | sudo bash
```
fhempy runs as the user who called `sudo`. If autodiscovery doesn't work (it's based on zeroconf), define the peer yourself: `define fhempy_peer_IP BindingsIo IP:15733 fhempy`.

### Log file and update
The peer's log: `journalctl -u fhempy -f`. Update a peer like the local fhempy with `set fhempy_peer_<IP> update`.

## 🏗️ How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/fhempy/fhempy/master/docs/images/architecture-dark.svg">
    <img alt="fhempy architecture: FHEM devices talk via BindingsIo to the fhempy Python process, which talks to your devices and cloud services. Optional fhempy peers run on other computers." src="https://raw.githubusercontent.com/fhempy/fhempy/master/docs/images/architecture-light.svg" width="860">
  </picture>
</p>

In short:

1. **FHEM** – you define a device as usual, e.g. `define livingroom fhempy googlecast`.
2. **BindingsIo** – forwards everything for that device (define, set, attr, ...) to fhempy. `fhempy_local` is created during installation and connects to the fhempy on the same computer.
3. **fhempy** – a Python process that FHEM starts automatically. It loads the matching Python module (here `googlecast`), which talks to your device or cloud service.
4. **Back to FHEM** – readings and state changes travel the same way back and show up in FHEM like for any other device.

Optionally fhempy can also run on **another computer** (a [fhempy peer](#fhempy-peers-eg-extend-bluetooth-range)), e.g. a Raspberry Pi next to a Bluetooth thermostat. FHEM finds it automatically and creates a `fhempy_peer_...` BindingsIo; set a device's `IODev` to it to run that device there.

### Worker processes

fhempy keeps all modules in one process as long as their Python libraries fit together. Nothing has to be configured:

- **Conflicting libraries:** a module whose libraries can't be installed together with the modules already running (e.g. it needs `paho-mqtt` 2 while another one needs 1.6.1) automatically gets its own **worker process** with its own Python environment. Modules which fit into an existing worker share it.
- **Blocking modules:** a module which blocked fhempy for more than 1 s three times within an hour is moved to its own worker process, so it doesn't freeze the other devices anymore.
- **Crashes:** a crashed worker is started again and defines its devices again; the other devices keep running.

The decision is stored in `.fhempy/workers.json` and checked again after an update. The log lines of a worker start with its name, e.g. `[tuya_cloud]`. Set the environment variable `FHEMPY_WORKERS=0` to run all modules in the fhempy process like before.

<details>
<summary>Details for developers</summary>

| Part | What it does |
| --- | --- |
| [10_fhempy.pm](FHEM/10_fhempy.pm) | The FHEM module behind every `define ... fhempy ...` device. Hands all calls to its BindingsIo with `IOWrite`. |
| [10_BindingsIo.pm](FHEM/10_BindingsIo.pm) | DevIo device that connects to fhempy via websocket and exchanges JSON messages. |
| [10_fhempyServer.pm](FHEM/10_fhempyServer.pm) | Starts the local fhempy process. |
| [fhempy](FHEM/bindings/python/fhempy/) | The Python (asyncio) server: receives the messages, runs the module function and replies. |

Example: `define castdevice fhempy googlecast "Living Room"`

1. The fhempy device sends `IOWrite` to BindingsIo.
2. BindingsIo sends a JSON websocket message to fhempy.
3. fhempy loads the module (`googlecast`), creates an instance and calls its `Define` function.
4. FHEM waits for the answer, the same way as for Perl modules, and fhempy returns the result as JSON via websocket.

At any time a module can call FHEM functions like `readingsSingleUpdate(...)` via the fhem.py module (`fhem.readingsSingleUpdate(...)`).

Worker processes ([core/workers.py](FHEM/bindings/python/fhempy/lib/core/workers.py), [core/worker_groups.py](FHEM/bindings/python/fhempy/lib/core/worker_groups.py)) run the same binding. FHEM only talks to the main fhempy process, which passes the messages of devices in a worker through a local unix socket and keeps FHEM's waiting logic in one place.

</details>

## Write your own module
Check the [helloworld example](FHEM/bindings/python/fhempy/lib/helloworld/) for writing an own module. Be aware that no function which is called from FHEM is allowed to run longer than 1s. In general no blocking code should be used with asyncio. If you want to call blocking code, use utils.run_blocking.

## 🤝 Contributing
Due to limited time I'm unable to fully support fhempy on my own and I'm looking for developers to help maintain and enhance the project. Bug fixes, new modules and documentation improvements are all welcome, just open an issue or a pull request. See [DEVELOPMENT.md](DEVELOPMENT.md) to get started.

Your support would mean a lot!
