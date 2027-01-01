# Device pages (device_pages)

WLED, printer, router, NAS, ESPHome, Zigbee2MQTT: many devices have a web page of their own, but it only opens at home. With this module you open all of them inside FHEM, at home and away. FHEM passes the pages on, so **one** access to FHEM is enough for any number of pages.

```
define geraeteseiten fhempy device_pages
```

<img src="screenshot.png" width="720" alt="List of the device pages">

## How to use it

1. Define the device. The pages are searched right away, this takes a few seconds up to a minute.
2. Open the device page of `geraeteseiten` and tap a page.

With [Fresh UI](../fresh_ui/README.md) the pages are in the menu and open inside of it, see below.

That's all. On top are the pages which belong to devices in FHEM, with the name they have there, below everything else that was found at home. A page which is missing is added with its address (*Own address*). With ⋮ you rename or hide a page.

FHEM searches again once a day. If a device gets a new address, its page keeps name and login.

## In the menu of Fresh UI

[ESPHome](../esphome/README.md) and [Zigbee2MQTT](../zigbee2mqtt/README.md) installed with fhempy appear in the menu of Fresh UI by themselves, right after their installation. You don't even have to define `device_pages`, that is done as well. Existing installations are switched over at the first start after the update: the pages come into the menu, and the weblinks these modules created before (`esphome_dashboard`, `z2m_frontend`) are removed. A weblink you changed, e.g. its room or address, stays. If you delete `device_pages`, it isn't created again.

Every other page is put into the menu with ⋮ and *Show in menu*, or taken out of it. *Show under Functions* in the settings of its device (gear) does the same. ESPHome and Zigbee2MQTT are only shown in the view for professionals, pages you add to the menu yourself are always there.

ESPHome and Zigbee2MQTT take over the colours of Fresh UI, light and dark too. If you choose a theme in Zigbee2MQTT or a light or dark mode in ESPHome itself, this one stays. All other pages look as usual.

## Away from home

The pages work wherever FHEMWEB works: with [remote_access](../remote_access/README.md), a VPN or your own https address. Nothing has to be set up per page, no port has to be opened.

## Login

If a page asks for user and password with a dialog of the browser (Basic or Digest), a form of fhempy appears instead. The login is stored encrypted, you enter it once. All other logins work as usual and stay, also on your other devices. *Forget login and data* (⋮) removes everything that was stored for a page.

Because the logins stay, everybody who may use your FHEMWEB can open these pages.

## Security

- A device page runs isolated from FHEM. It can't read FHEM, its cookies or your password, and can't act in your name. It is as powerful as any other website you open. Leave the `csrfToken` of FHEMWEB switched on (default), it stops commands sent by foreign websites.
- The login of FHEMWEB is never sent to a device.
- Opening a page creates a secret address, valid for this page only. It ends 30 minutes after the page was closed, at the latest after 24 hours. Don't share the address of an opened page.
- Certificates of devices are not checked, they are nearly always self-signed.
- Only pages of the list can be opened, there is no free access to the home network.

## What doesn't work

- Pages which need to be installed as an app or store large data in the browser (service worker, IndexedDB).
- Old pages made of frames which reach into each other.
- Links from one page to another port or device open directly, so only at home. Add the target as its own page.
- Logins at a foreign server (Google, manufacturer cloud) which come back to the page.
- WebSerial, microphone and camera, e.g. to flash an ESP from the browser.

Such pages can still be opened directly with the symbol on the top right, at home.

## Commands

| Command | |
|---|---|
| `set <name> search` | search now |
| `set <name> add <url> [name]` | add a page, e.g. `192.168.1.20` or `https://nas:5001` |
| `set <name> remove <url>` | remove a page and what is stored for it |
| `set <name> known` | take over the pages of ESPHome and Zigbee2MQTT now, these modules do that by themselves |
| `get <name> pages` | all pages as JSON |

## Attributes

| Attribute | |
|---|---|
| `language` | `DE` or `EN`, default from `attr global language` |
| `search_network` | `off`: only addresses of FHEM devices, the home network isn't searched. Default `on` |

## Readings

- `state`: `searching` or the number of pages
- `pages`: number of pages
- `menu_pages`: pages in the menu of Fresh UI as JSON
- `device_menu`: pages which belong to a FHEM device as JSON, for the switch in the settings of this device

## How it works

The search looks at the addresses of your FHEM devices and tries the usual web ports in the home network (/24). Requests to `/fhempy_pages/` in FHEMWEB are passed on to fhempy, which talks to the device. FHEM isn't blocked by that, large downloads and live values (WebSocket) work too. The list, cookies and logins are in `.fhempy/device_pages/`, readable only for FHEM.
