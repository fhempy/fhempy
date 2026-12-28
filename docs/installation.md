# Installing fhempy

## The install line in detail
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

<p align="center"><img src="images/install-dialog.png" alt="fhempy installation window: progress and setup tiles for Matter, Matter Bridge, Zigbee2MQTT and AI (MCP server)" width="800"></p>

When fhempy is ready, the window offers Matter, Matter Bridge, Zigbee2MQTT and the AI MCP server: one click creates the device.

On a new installation fhempy also creates `fhempy_start`, the [getting started](../FHEM/bindings/python/fhempy/lib/getting_started/README.md) checklist: language, rooms, find devices, dashboard, notifications, health check, timeline and backup, each step with one button.

> [!NOTE]
> fhempy runs with Python 3.12 to 3.15. You don't need to upgrade your system for that: if your Python is older than 3.13 (e.g. Debian 12 Bookworm or Raspberry Pi OS Bookworm) or newer than fhempy supports, fhempy installs Python 3.13 for itself with [uv](https://docs.astral.sh/uv/). uv also installs all Python packages, which is much faster than pip.
>
> On Python 3.15 the `object_detection` module doesn't work yet, because there's no LiteRT (`ai-edge-litert`) for Python 3.15 so far.

The line runs [install_fhempy.pl](../install_fhempy.pl): it downloads the fhempy FHEM modules once, loads them and defines `fhempy_local`. Running it again is harmless, e.g. after a failed try. If nothing happens at all, FHEM couldn't download the script from GitHub.

## FHEM update and fhempy update
The two are independent. FHEM `update` updates FHEM, `set fhempy_local update` updates fhempy together with its FHEM modules.

Older installations added fhempy as an update source of FHEM, there FHEM `update` also downloads the newest FHEM modules of fhempy (never fhempy itself). `update list` shows whether you have it, remove it with:
```
update delete https://raw.githubusercontent.com/fhempy/fhempy/master/controls_pythonbinding.txt
```

If fhempy doesn't start anymore and can't update itself, run the install line again. It downloads the FHEM modules and start scripts again and keeps your devices.

Optional: `sudo apt install libcpanel-json-xs-perl` makes FHEM decode fhempy messages much faster. Check it with `{InternalVal("fhempy_local", "JSON_BACKEND", "")}` in FHEM.

## Bluetooth modules and piclock: system packages
Most modules need nothing else. The Bluetooth modules ble_presence, bt_presence, eq3bt, miflora, mitemp and the piclock module still build some of their libraries, which needs these packages:
```
sudo apt install python3-dev python3-venv libffi-dev libssl-dev libjpeg-dev zlib1g-dev autoconf build-essential libglib2.0-dev libdbus-1-dev bluez libbluetooth-dev git
```

[← Back to the README](../README.md)
