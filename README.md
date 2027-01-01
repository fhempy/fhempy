<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/fhempy/fhempy/master/docs/images/logo-dark.svg">
    <img alt="fhempy" src="https://raw.githubusercontent.com/fhempy/fhempy/master/docs/images/logo-light.svg" width="440">
  </picture>
</p>

<p align="center">
  <a href="#-control-matter-devices-and-use-fhem-in-apple-home-google-home-and-alexa"><img src="https://img.shields.io/badge/Matter-supported-brightgreen?style=for-the-badge" alt="Matter supported" height="36"></a>
</p>

<p align="center">
  <b>A modern look, 105 ready-to-use integrations, more than 680 from Home Assistant and smart helpers for <a href="https://fhem.de">FHEM</a>.<br>Installed with one line, no Python knowledge needed.</b>
</p>

<p align="center">
  <a href="https://pypistats.org/packages/fhempy"><img src="https://img.shields.io/pypi/dm/fhempy" alt="Downloads"></a>
  <a href="https://github.com/fhempy/fhempy"><img src="https://img.shields.io/badge/python-3.12--3.15-blue" alt="Python 3.12-3.15"></a>
  <a href="https://pypi.org/project/fhempy/"><img src="https://img.shields.io/pypi/v/fhempy" alt="Version"></a>
  <a href="https://github.com/fhempy/fhempy/commits/master"><img src="https://img.shields.io/github/last-commit/fhempy/fhempy" alt="Last commit"></a>
  <a href="https://paypal.me/todominik"><img src="https://img.shields.io/badge/buy%20me%20a%20coffee-thx-yellow" alt="Buy me a coffee"></a>
</p>

<p align="center">
  <a href="#-get-started-in-3-steps">Get started</a> ·
  <a href="#-recommended-modules">Recommended</a> ·
  <a href="#-what-fhempy-adds-to-fhem">What you get</a> ·
  <a href="#-modules">All modules</a> ·
  <a href="#-help">Help</a> ·
  <a href="#-for-advanced-users">Advanced</a> ·
  <a href="#-contributing">Contributing</a>
</p>

<p align="center"><img src="docs/images/readme/hero.png" alt="FHEM with fhempy's Fresh UI: start page on a laptop and a room on the phone" width="860"></p>

## 👋 What is fhempy?
[FHEM](https://fhem.de) is a free home automation server that runs on a Raspberry Pi or any Linux computer. fhempy is an add-on for FHEM. It brings three things:

- **A modern look**: Fresh UI turns FHEMWEB into a clear, extremely fast app with a start page, rooms, light and dark mode and a phone layout. Your devices and settings stay as they are.
- **Many more devices**: Matter, Tuya, Xiaomi, Google Cast, Spotify, Zigbee2MQTT, ESPHome, solar inverters, cars, Bluetooth sensors and many more, each with one `define`.
- **More than 680 integrations of Home Assistant**, without a Home Assistant installation: Reolink and other cameras, Roborock, Ecovacs, LG ThinQ, Tado and many more run [directly in FHEM](FHEM/bindings/python/fhempy/lib/ha_integration/README.md).
- **Smart helpers**: build automations without code, see what happened at home, get told what is wrong and use FHEM from anywhere.

fhempy devices work like any other FHEM device (`define`, `set`, `get`, `attr`, readings). fhempy sets up its own Python and installs what a module needs by itself.

## 🚀 Get started in 3 steps

### New to FHEM? One line installs everything
On a Raspberry Pi or any computer with Raspberry Pi OS, Debian or Ubuntu, paste this line into the terminal:
```
curl -fsSL https://raw.githubusercontent.com/fhempy/fhempy/master/install.sh | bash
```
It installs FHEM from its official source, fhempy and Fresh UI, sets a password and shows the address to open in your browser. Then go on with step 3. An existing FHEM stays as it is, only fhempy is added. [What it does in detail](docs/installation.md#fhem-and-fhempy-with-one-line)

<p align="center"><img src="docs/images/install-terminal.png" alt="Installer in the terminal: finished steps, progress bar and what is installed right now" width="720"></p>

### You already have FHEM

**1. Install fhempy.** Copy this line into the FHEM command field and press enter:
```
{eval GetFileFromURL("https://raw.githubusercontent.com/fhempy/fhempy/master/install_fhempy.pl")}
```
A window shows the progress. No restart, no `sudo` and no system packages needed. `fhempy_local` turns green when fhempy is ready. [More about the installation](docs/installation.md)

**2. Switch on the new look.**
```
define fresh_ui fhempy fresh_ui
```
Reload the page. `set fresh_ui disable WEB` brings back the classic look. [Fresh UI README](FHEM/bindings/python/fhempy/lib/fresh_ui/README.md)

**3. Add your devices.** fhempy finds devices in your network and via Bluetooth on its own and offers them, one click creates them. Or click **Add device** (in the classic look **+ Install modules** next to `fhempy_local`), pick a module and press *Set up*: if it needs a login or an IP address, the window asks for it.

<p align="center"><img src="docs/images/module-installer.png" alt="fhempy module installer: search, categories and a tile with logo for every module" width="480"></p>

On a new installation the [getting started](FHEM/bindings/python/fhempy/lib/getting_started/README.md) checklist `fhempy_start` leads you through the rest: language, rooms, devices, dashboard, notifications, health check, timeline and backup, each step with one button.

## ⭐ Recommended modules
These make FHEM much easier for everybody. Most of them are one button in the getting started checklist `fhempy_start`, or define them yourself:

| Module | Why | How to start |
|---|---|---|
| [Fresh UI](FHEM/bindings/python/fhempy/lib/fresh_ui/README.md) | Modern, extremely fast and lightweight look for FHEMWEB, on the computer and the phone | `define fresh_ui fhempy fresh_ui` |
| [Autodiscovery](FHEM/bindings/python/fhempy/lib/autodiscovery/README.md) | Finds devices in your network and via Bluetooth and offers them with one click | Nothing to do, fhempy creates `fhempy_discovery` on the first start |
| [Notifications](FHEM/bindings/python/fhempy/lib/notifications/README.md) | Updates and problems of all modules behind one bell, with a button | `define notifications fhempy notifications` |
| [Timeline](FHEM/bindings/python/fhempy/lib/timeline/README.md) | What happened at home, as a readable story per day | `define timeline fhempy timeline` |
| [Health check](FHEM/bindings/python/fhempy/lib/doctor/README.md) | Empty batteries, quiet devices and log errors in plain language | `define doctor fhempy doctor` |
| [Automations](FHEM/bindings/python/fhempy/lib/doif_editor/README.md) | Build automations without DOIF syntax | `define automations fhempy doif_editor` |
| Speech: [Google TTS](FHEM/bindings/python/fhempy/lib/google_translate_tts/README.md) or [Piper](FHEM/bindings/python/fhempy/lib/piper/README.md) | Speakers and the voice assistant can talk | Nothing to do for Google TTS, fhempy creates it the first time something speaks. For local voices without cloud: `define tts fhempy piper` |

Also worth a look: the [tablet dashboard](FHEM/bindings/python/fhempy/lib/dashboard/README.md) (`define tablets fhempy dashboard`), [push notifications](FHEM/bindings/python/fhempy/lib/push/README.md) to your phone (`define push fhempy push`), [remote access](FHEM/bindings/python/fhempy/lib/remote_access/README.md) to use FHEM while you are away (`define remote fhempy remote_access`) and a daily [backup](FHEM/bindings/python/fhempy/lib/github_backup/) of your configuration to a private GitHub repository (`define backup fhempy github_backup`).

## ✨ What fhempy adds to FHEM

### 🎨 A modern look for FHEMWEB
A modern look for FHEMWEB that is extremely fast, lightweight and full of features. `define fresh_ui fhempy fresh_ui` · [README](FHEM/bindings/python/fhempy/lib/fresh_ui/README.md)

- **Extremely fast**: a room opens in about 20 ms on a computer and in about 0.1 s with the slower processor of a phone. No page reload between start page, rooms and devices.
- **Lightweight**: no framework, nothing from other servers. The first visit loads about 400 KB, FHEMWEB's own scripts included, later visits about 20 KB.
- **At a glance**: a start page with what needs you (open windows, empty batteries, unreachable devices), all rooms, devices grouped by what they are, a quick view and large charts you can zoom and compare.
- **Reliable**: every switch waits until the device confirms it.
- **For pros too**: search and commands on **Ctrl+K**, a command line for whole lists with syntax check, attributes with help text and code editor, changes for many devices at once, live events and log.
- **Yours**: light and dark mode, any accent colour, a layout for the phone, and one click back to the classic look.

<sub>Measured in a test FHEM with 265 devices on a PC, the phone with a processor slowed down four times. How fast a page loads for the first time also depends on your FHEM server and network.</sub>

<table>
  <tr>
    <td width="50%"><img src="docs/images/readme/fresh-ui-room.png" alt="Room with lights, blinds, climate and plugs"></td>
    <td width="50%"><img src="docs/images/readme/fresh-ui-room-dark.png" alt="Room in dark mode"></td>
  </tr>
  <tr>
    <td><img src="docs/images/readme/fresh-ui-quick.png" alt="Quick view of a sensor with the last 24 hours"></td>
    <td><img src="docs/images/readme/fresh-ui-cmdbar.png" alt="Command bar: search devices and switch them right away"></td>
  </tr>
</table>

### 🧩 Automations without code
Drag *WHEN*, *AND ONLY IF* and *THEN* blocks together or start from a recipe (light on motion, appliance done, window open → heating off). The result is a normal DOIF you can still edit by hand. `define automations fhempy doif_editor` · [README](FHEM/bindings/python/fhempy/lib/doif_editor/README.md)

<p align="center"><img src="FHEM/bindings/python/fhempy/lib/doif_editor/screenshot-editor.png" width="720" alt="Automations editor"></p>

### 🔗 Control Matter devices and use FHEM in Apple Home, Google Home and Alexa
| What it does | How to start |
|---|---|
| **Matter** devices (lights, plugs, sensors, thermostats, locks, blinds, also behind Hue, IKEA or Aqara bridges) in FHEM, no extra hardware or Docker | `define matter fhempy matter` · [README](FHEM/bindings/python/fhempy/lib/matter/README.md) |
| **Your FHEM devices** in Apple Home, Google Home and Alexa, with voice control, all local | `define matterbridge fhempy matter_bridge` · [README](FHEM/bindings/python/fhempy/lib/matter_bridge/README.md) |

### 🏠 Know what's going on at home
| What it does | How to start |
|---|---|
| **Timeline**: what happened at home, e.g. during the holidays, as a readable story per day | `define timeline fhempy timeline` · [README](FHEM/bindings/python/fhempy/lib/timeline/README.md) |
| **Health check**: empty batteries, quiet devices, rule errors and log errors in plain language, with a fix button | `define doctor fhempy doctor` · [README](FHEM/bindings/python/fhempy/lib/doctor/README.md) |
| **Notification center**: updates and problems of all modules behind one bell | `define notifications fhempy notifications` · [README](FHEM/bindings/python/fhempy/lib/notifications/README.md) |
| **Energy manager**: runs wallbox, hot water and pool pump when the sun shines or power is cheap, tells why and what it saved | `define energie fhempy energy_manager` · [README](FHEM/bindings/python/fhempy/lib/energy_manager/README.md) |
| **Appliances**: washing machine, dryer and dishwasher on a metering plug, learns the programs and tells time left and when they are done | `define washer fhempy appliance_monitor <plug> washer` · [README](FHEM/bindings/python/fhempy/lib/appliance_monitor/README.md) |
| **Habits**: learns what you switch by hand and suggests it as automation after 3 times in a row | `define habits fhempy habits` · [README](FHEM/bindings/python/fhempy/lib/habits/README.md) |
| **Rooms**: sets up the rooms of the home and keeps technical groups (Zigbee, Logs) apart | `define rooms fhempy home_organizer` · [README](FHEM/bindings/python/fhempy/lib/home_organizer/README.md) |
| **Replace a device**: a new plug or sensor takes over name, room, automations and history of a broken one, also from another manufacturer | `define geraet_ersetzen fhempy device_replace` · [README](FHEM/bindings/python/fhempy/lib/device_replace/README.md) |

### 📱 FHEM on the phone, the tablet and by voice
| What it does | How to start |
|---|---|
| **Remote access**: FHEM from anywhere at a fixed https address with password, no VPN app and no port forwarding | `define remote fhempy remote_access` · [README](FHEM/bindings/python/fhempy/lib/remote_access/README.md) |
| **Device pages**: opens the web pages of WLED, printer, router, NAS... inside FHEM, at home and away. Finds them by itself, one access is enough for all | `define geraeteseiten fhempy device_pages` · [README](FHEM/bindings/python/fhempy/lib/device_pages/README.md) |
| **Push notifications** to phones and tablets, no app and no account | `define push fhempy push` · [README](FHEM/bindings/python/fhempy/lib/push/README.md) |
| **Tablet dashboard** for the wall, the couch and the front door, with doorbell camera | `define tablets fhempy dashboard` · [README](FHEM/bindings/python/fhempy/lib/dashboard/README.md) |
| **Voice assistant**: ask or switch by voice or text with Gemini, Claude or Ollama, new automations are drafts until you say yes | `define assistant fhempy voice_assistant` · [README](FHEM/bindings/python/fhempy/lib/voice_assistant/README.md) |
| **AI apps** (Claude, LM Studio, Cursor) control FHEM, automations wait for your approval | `define AI fhempy mcp_server` · [README](FHEM/bindings/python/fhempy/lib/mcp_server/README.md) |

## 🧩 Modules
Click a category to see its modules. Each module's README explains its options, its Python libraries are installed automatically on first use.

<details>
<summary><b>☀️ Energy & solar</b> (11)</summary>

|Module | Description|
|-------|------------|
|[alphaesscloud](FHEM/bindings/python/fhempy/lib/alphaesscloud/)|Alpha ESS inverter cloud integration|
|[energie_gv_at](FHEM/bindings/python/fhempy/lib/energie_gv_at/)|Retrieve current Austrian energy status|
|[energy_manager](FHEM/bindings/python/fhempy/lib/energy_manager/README.md)|Runs wallbox, hot water, pool pump and other devices with solar surplus or cheap power: finds inverter and meter, plans with forecast and prices, tells why and what it saved|
|[fusionsolar](FHEM/bindings/python/fhempy/lib/fusionsolar/README.md)|Retrieve data from FusionSolar|
|[goodwe](FHEM/bindings/python/fhempy/lib/goodwe/)|Get data from GoodWe inverters|
|[huawei_modbus](FHEM/bindings/python/fhempy/lib/huawei_modbus/)|Retrieve data from Huawei inverters|
|[netzburgenland_smartmeter](FHEM/bindings/python/fhempy/lib/netzburgenland_smartmeter/README.md)|Smart meter of Netz Burgenland: consumption and feed-in today, yesterday, month, year, meter reading and highest quarter hour power|
|[rct_power](FHEM/bindings/python/fhempy/lib/rct_power/README.md)|RCT Power inverter|
|[tibber](FHEM/bindings/python/fhempy/lib/tibber/README.md)|Get consumption data from tibber|
|[wienernetze_smartmeter](FHEM/bindings/python/fhempy/lib/wienernetze_smartmeter/)|Retrieve data from Wiener Netze smartmeter|
|[zappi](FHEM/bindings/python/fhempy/lib/zappi/README.md)|Zappi charger|

</details>

<details>
<summary><b>🚗 Cars</b> (7)</summary>

|Module | Description|
|-------|------------|
|[bmw](FHEM/bindings/python/fhempy/lib/bmw/README.md)|BMW and MINI (e.g. iX3) via official BMW CarData: battery, range, charging, doors, position, live values|
|[kia_hyundai](FHEM/bindings/python/fhempy/lib/kia_hyundai/README.md)|Kia/Hyundai/Genesis car, official Pleos API (EU) or app interface|
|[seatconnect](FHEM/bindings/python/fhempy/lib/seatconnect/README.md)|Control your Seat/Cupra car|
|[skoda_api](FHEM/bindings/python/fhempy/lib/skoda_api/README.md)|Skoda car via the official MyŠkoda Public API|
|[skodaconnect](FHEM/bindings/python/fhempy/lib/skodaconnect/README.md)|Control your Skoda car (old, unofficial Skoda Connect login)|
|[volvo](FHEM/bindings/python/fhempy/lib/volvo/)|Retrieve infos from your Volvo car (only new API)|
|[volvo_software_update](FHEM/bindings/python/fhempy/lib/volvo_software_update/README.md)|Get notified about Volvo software updates|

</details>

<details>
<summary><b>🏠 Smart home devices</b> (24)</summary>

|Module | Description|
|-------|------------|
|[appliance_monitor](FHEM/bindings/python/fhempy/lib/appliance_monitor/README.md)|Washing machine, dryer and dishwasher on a metering plug: learns the programs, tells program, time left, end time and done within 30 seconds, gets better with every program|
|[erelax_vaillant](FHEM/bindings/python/fhempy/lib/erelax_vaillant/README.md)|Control eRelax Vaillant|
|[esphome](FHEM/bindings/python/fhempy/lib/esphome/README.md)|Installs and starts the ESPHome dashboard for easy ESPHome device management|
|[esphome_device](FHEM/bindings/python/fhempy/lib/esphome_device/README.md)|ESPHome devices directly in FHEM without MQTT: found automatically, live values, relays, lights, blinds, thermostats, actions and events|
|[gree_climate](FHEM/bindings/python/fhempy/lib/gree_climate/README.md)|Control Gree HVAC devices|
|[ha_integration](FHEM/bindings/python/fhempy/lib/ha_integration/README.md)|More than 680 integrations of Home Assistant directly in FHEM, without a Home Assistant installation, e.g. Reolink and other cameras, Roborock, Ecovacs, LG ThinQ, Tado, Homematic IP, WLED, FRITZ!Box and Bluetooth sensors. Integrations for HACS with their GitHub link|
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
|[xiaomi_camera](FHEM/bindings/python/fhempy/lib/xiaomi_camera/README.md)|Cameras of the Xiaomi Home app (Mi Home): live video, sound, talking and still pictures, log in with a QR code|
|[xiaomi_gateway3](FHEM/bindings/python/fhempy/lib/xiaomi_gateway3/README.md)|Xiaomi Gateway V3 (only V3!)|
|[xiaomi_tokens](FHEM/bindings/python/fhempy/lib/xiaomi_tokens/README.md)|Retrieve all Xiaomi tokens from the cloud|
|[zigbee2mqtt](FHEM/bindings/python/fhempy/lib/zigbee2mqtt/README.md)|Install, update and run a Zigbee2MQTT server|

</details>

<details>
<summary><b>📶 Bluetooth</b> (19)</summary>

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

</details>

<details>
<summary><b>🎵 Media</b> (7)</summary>

|Module | Description|
|-------|------------|
|[bose_soundtouch](FHEM/bindings/python/fhempy/lib/bose_soundtouch/README.md)|Bose SoundTouch speakers usable again after the Bose cloud shutdown: presets, internet radio, multiroom, text to speech, set up automatically, same commands as BOSEST|
|[dlna_dmr](FHEM/bindings/python/fhempy/lib/dlna_dmr/)|Control DLNA MediaRenderer devices|
|[googlecast](FHEM/bindings/python/fhempy/lib/googlecast/README.md)|Control Cast devices and stream Spotify|
|[google_translate_tts](FHEM/bindings/python/fhempy/lib/google_translate_tts/README.md)|Online text to speech with Google Translate (no account) for Cast speakers, Bose SoundTouch and the voice assistant|
|[piper](FHEM/bindings/python/fhempy/lib/piper/README.md)|Local text to speech without cloud: natural voices for Cast speakers, Bose SoundTouch and the voice assistant|
|[radio](FHEM/bindings/python/fhempy/lib/radio/README.md)|Internet radio: thousands of stations on Cast, Bose, Sonos, DLNA and other speakers or in the browser, with favorites, sleep timer and dashboard tile|
|[spotify](FHEM/bindings/python/fhempy/lib/spotify/README.md)|Control Spotify Connect and use FHEM as Spotify Connect player|

</details>

<details>
<summary><b>🔍 Presence & discovery</b> (5)</summary>

|Module | Description|
|-------|------------|
|[arp_presence](FHEM/bindings/python/fhempy/lib/arp_presence/)|ARP based presence detection, works also for iOS|
|[autodiscovery](FHEM/bindings/python/fhempy/lib/autodiscovery/README.md)|Finds devices in your network and via Bluetooth, adds residents and Bluetooth tags|
|[discover_ble](FHEM/bindings/python/fhempy/lib/discover_ble/README.md)|Replaced by autodiscovery|
|[discover_mdns](FHEM/bindings/python/fhempy/lib/discover_mdns/README.md)|Replaced by autodiscovery|
|[discover_upnp](FHEM/bindings/python/fhempy/lib/discover_upnp/README.md)|Replaced by autodiscovery|

</details>

<details>
<summary><b>🧰 Information & tools</b> (37)</summary>

|Module | Description|
|-------|------------|
|[dashboard](FHEM/bindings/python/fhempy/lib/dashboard/README.md)|Modern dashboard for wall, couch and door tablets: set up on the tablet in a minute, doorbell with live video, talking and door opener|
|[doif_editor](FHEM/bindings/python/fhempy/lib/doif_editor/README.md)|Automations: visual full page editor for DOIF with drag and drop, recipes and the overview of all automations|
|[device_pages](FHEM/bindings/python/fhempy/lib/device_pages/README.md)|Web pages of your devices (WLED, printer, router, NAS, ESPHome, Zigbee2MQTT...) inside FHEM, at home and away: found automatically, isolated, login stored encrypted, no access per page needed|
|[device_replace](FHEM/bindings/python/fhempy/lib/device_replace/README.md)|Replace a device: a new device (also from another manufacturer) takes over name, room, automations, plots and history of a broken one, values with other names are matched, undo with one click|
|[doctor](FHEM/bindings/python/fhempy/lib/doctor/README.md)|Health check: empty batteries, quiet or unreachable devices, rule errors and FHEM log errors, grouped and explained in plain language with a fix button|
|[ddnssde](FHEM/bindings/python/fhempy/lib/ddnssde/)|Dynamic DNS updater for the free ddnss.de service|
|[fhem_forum](FHEM/bindings/python/fhempy/lib/fhem_forum/README.md)|Notifies about unread replies and posts in the FHEM forum, with filter for terms|
|[fresh_ui](FHEM/bindings/python/fhempy/lib/fresh_ui/README.md)|Fresh, modern look for FHEMWEB, extremely fast and lightweight: start page with what needs you, rooms at a glance, commands confirmed by the device, clear device pages, Ctrl+K command bar, light and dark mode, phone layout, switchable back to classic|
|[geizhals](FHEM/bindings/python/fhempy/lib/geizhals/README.md)|Retrieve prices from geizhals|
|[geosphere](FHEM/bindings/python/fhempy/lib/geosphere/README.md)|Official weather of GeoSphere Austria for your address: station values, rain in the next minutes, forecast with solar radiation for PV and weather warnings|
|[getting_started](FHEM/bindings/python/fhempy/lib/getting_started/README.md)|Getting started: checklist for a new FHEM (language, rooms, devices, dashboard, notifications, health check, timeline, backup), each step with one button|
|[github_backup](FHEM/bindings/python/fhempy/lib/github_backup/)|Backup FHEM config to GitHub|
|[github_restore](FHEM/bindings/python/fhempy/lib/github_restore/)|Restore FHEM config from GitHub|
|[habits](FHEM/bindings/python/fhempy/lib/habits/README.md)|Learns what you switch by hand (e.g. light on with the motion sensor) and suggests it as automation after 3 times in a row|
|[house_ghost](FHEM/bindings/python/fhempy/lib/house_ghost/README.md)|House Ghost: smart home game, a ghost hides in a room, lamps flicker and the speaker gives hints, find it and catch it with a small light task, every lamp is back as before afterwards|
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
|[system_monitor](FHEM/bindings/python/fhempy/lib/system_monitor/README.md)|CPU load, temperature, real clock history, memory, SD card and the processes which use the CPU, warnings for heat, under-voltage and a full disk; replaces SYSMON without forking FHEM, shows which module needs the memory of fhempy, also on fhempy peers|
|[system_update](FHEM/bindings/python/fhempy/lib/system_update/README.md)|Keeps the Raspberry Pi up to date: security updates every night, backup before and health check after each update, critical packages only on your click|
|[timeline](FHEM/bindings/python/fhempy/lib/timeline/README.md)|What happened at home, e.g. during the holidays: all events as readable story per day, without technical noise|
|[update_guard](FHEM/bindings/python/fhempy/lib/update_guard/README.md)|Checks after each fhempy update whether all devices still work, tells which ones don't and why, with buttons to connect them again or go back to the previous version|
|[voice_assistant](FHEM/bindings/python/fhempy/lib/voice_assistant/README.md)|Talk to FHEM by voice or text: questions, switching and automations with Gemini, Claude or Ollama, microphone button in FHEMWEB and the dashboard|
|[websitetests](FHEM/bindings/python/fhempy/lib/websitetests/)|Do some basic website checks|
|[wienerlinien](FHEM/bindings/python/fhempy/lib/wienerlinien/README.md)|Wiener Linien departure times|
|[wireguard](FHEM/bindings/python/fhempy/lib/wireguard/README.md)|Your own VPN server into the home network: QR code for the WireGuard app, port forwarding via UPnP, also connects other sites|
|[wireguard_client](FHEM/bindings/python/fhempy/lib/wireguard_client/README.md)|Connect this computer to a WireGuard VPN server elsewhere (FRITZ!Box, OpenWrt, fhempy wireguard): paste the configuration or scan its QR code, site to site without port forwarding|
|[helloworld](FHEM/bindings/python/fhempy/lib/helloworld/)|Hello World example for developers to start writing their own module|

</details>

## 🔄 Updates
Click the update icon of `fhempy_local` or run `set fhempy_local update`. fhempy installs the new version, restarts and also updates and reloads its FHEM modules, FHEM `update` and `shutdown restart` aren't needed for fhempy. With `attr fhempy_local autoUpdate 1` fhempy installs new releases automatically at night (`autoUpdateTime`, default 03:00).

## 🩺 Help
- **`fhempy_local` stays red**: open the device `fhempyserver_15733` in FHEM. Its reading `python` shows the Python version fhempy found, or why it can't start.
- **Where is the log?** fhempy writes its own log file next to the FHEM log: `log/fhempy-YYYY-MM-DD.log`. Set `attr fhempyserver_15733 verbose 5` for debug output.
- **`Installing fhempy failed: ...`**: the state of `fhempy_local` names the reason, the fhempy log has the details. If uv can't be downloaded from github.com and the system Python has no venv support, run `sudo apt install python3-venv` and restart fhempy with `set fhempyserver_15733 restart`.
- **A module doesn't work**: check its README first. Questions are welcome in the [FHEM forum](https://forum.fhem.de/), bugs in the [GitHub issues](https://github.com/fhempy/fhempy/issues).

## 🧰 For advanced users
- [Installation in detail](docs/installation.md): what the install line does, Python versions, system packages for Bluetooth modules
- [Docker](docs/docker.md): fhempy in its own container or in the FHEM container
- [Bluetooth](docs/bluetooth.md): ESPHome and SMLIGHT Bluetooth proxies, automatic recovery of stuck adapters
- [fhempy peers](docs/peers.md): run modules on another computer, e.g. a Raspberry Pi close to your Bluetooth devices
- [How fhempy works](docs/how-it-works.md): architecture, worker processes, write your own module

## 🤝 Contributing
Due to limited time I'm unable to fully support fhempy on my own and I'm looking for developers to help maintain and enhance the project. Bug fixes, new modules and documentation improvements are all welcome, just open an issue or a pull request. See [DEVELOPMENT.md](DEVELOPMENT.md) to get started.

Your support would mean a lot!
