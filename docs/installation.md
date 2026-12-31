# Installing fhempy

There are two ways, both need one line:

- **No FHEM yet, or you want everything set up**: the [installer for the terminal](#fhem-and-fhempy-with-one-line)
- **FHEM is running**: the [line for the FHEM command field](#the-install-line-in-detail)

## FHEM and fhempy with one line
For Raspberry Pi OS, Debian and Ubuntu, on a Raspberry Pi or any other computer:
```
curl -fsSL https://raw.githubusercontent.com/fhempy/fhempy/master/install.sh | bash
```

<p align="center"><img src="images/install-terminal.png" alt="Installer in the terminal with progress" width="720"></p>

It runs on its own and shows what it does. If `sudo` needs a password, it's asked once at the start. You can start it again at any time, e.g. after a lost connection, it goes on where it stopped. It needs 2 GB of free space.

**On a computer without FHEM** it
1. installs the system packages, also those the Bluetooth modules need,
2. installs FHEM from its official source [debian.fhem.de](https://debian.fhem.de),
3. installs fhempy,
4. switches on [Fresh UI](../FHEM/bindings/python/fhempy/lib/fresh_ui/README.md), creates the [getting started](../FHEM/bindings/python/fhempy/lib/getting_started/README.md) checklist and protects FHEM with a password. The user is `fhem`, the password is shown once at the end.

**An existing FHEM stays as it is.** It isn't restarted or updated, only fhempy is added. If your FHEM has a password, the installer asks for it. It also asks whether you want [Fresh UI](../FHEM/bindings/python/fhempy/lib/fresh_ui/README.md), both before the installation starts. Without a terminal it isn't switched on, the end shows the line for it. Is FHEM running in a container? See [fhempy with Docker](docker.md).

### What it sets up as root
| What | Where | Why |
|---|---|---|
| System packages | apt | Python, fast JSON for FHEM (`libcpanel-json-xs-perl`), Bluetooth, tools to build libraries |
| `CAP_NET_ADMIN` and `CAP_NET_RAW` for FHEM | `/etc/systemd/system/fhem.service.d/fhempy.conf` | Bluetooth scan and reset without root |
| Groups `bluetooth` and `gpio` for the FHEM user | | Access to Bluetooth |
| May restart the Bluetooth service, nothing else | `/etc/sudoers.d/fhempy-bluetooth` | [Bluetooth auto recovery](bluetooth.md#bluetooth-auto-recovery) |
| May install system updates with a small helper, nothing else | `/usr/local/sbin/fhempy-system-update`, `/etc/sudoers.d/fhempy-system-update` | [system_update](../FHEM/bindings/python/fhempy/lib/system_update/README.md) works without further setup. Nothing is updated until you define it. |

FHEM and fhempy themselves never run as root. The log is in `/var/log/fhempy-install.log`.

### Options
```
curl -fsSL https://raw.githubusercontent.com/fhempy/fhempy/master/install.sh | bash -s -- --lang de --no-password
```
- `--lang de` or `--lang en`: language of the installer and of a new FHEM (default: language or time zone of the system)
- `--no-password`: a new FHEM gets no password

### Password forgotten
This removes the password, set a new one with `set allowed_WEB basicAuth <user> <password>` in FHEM afterwards:
```
sudo systemctl stop fhem
sudo sed -i '/^attr allowed_WEB basicAuth /d' /opt/fhem/fhem.cfg
sudo systemctl start fhem
```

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

## Small Raspberry Pi: stay reachable during the installation
The installation of fhempy, on this computer and on a peer, runs with the lowest CPU and disk priority. With less than 1 GB of memory per CPU core it also builds and downloads less at the same time. If less than 200 MB of memory are available, the state says so.

If the memory still runs out or the system does nothing but swap, the installation is stopped before SSH and FHEM no longer answer. The state then shows `failed: stopped, not enough memory`. Stop other programs or restart the computer, then try again with `set TYPE=fhempyServer restart`.

This lowers the risk, it can't rule out a hang. For a Raspberry Pi you can't reach in person, schedule a restart before the installation and cancel it when everything runs:
```
sudo shutdown -r +60
sudo shutdown -c
```

## FHEM update and fhempy update
The two are independent. FHEM `update` updates FHEM, `set fhempy_local update` updates fhempy together with its FHEM modules.

Updates of fhempy and the packages of modules are installed with the lowest priority. If the memory runs out while they are downloaded or built, the installation is stopped, so that a small Raspberry Pi stays reachable. After a stopped update the installed version keeps running and the reading `update_status` shows the reason. Packages of a module are tried again after the next restart of fhempy.

Older installations added fhempy as an update source of FHEM, there FHEM `update` also downloads the newest FHEM modules of fhempy (never fhempy itself). `update list` shows whether you have it, remove it with:
```
update delete https://raw.githubusercontent.com/fhempy/fhempy/master/controls_pythonbinding.txt
```

If fhempy doesn't start anymore and can't update itself, run the install line again. It downloads the FHEM modules and start scripts again and keeps your devices.

Optional: `sudo apt install libcpanel-json-xs-perl` makes FHEM decode fhempy messages much faster. Check it with `{InternalVal("fhempy_local", "JSON_BACKEND", "")}` in FHEM.

## Bluetooth modules and piclock: system packages
The [installer for the terminal](#fhem-and-fhempy-with-one-line) installs these packages, also for an existing FHEM.

Most modules need nothing else. The Bluetooth modules ble_presence, bt_presence, eq3bt, miflora, mitemp and the piclock module still build some of their libraries, which needs these packages:
```
sudo apt install python3-dev python3-venv libffi-dev libssl-dev libjpeg-dev zlib1g-dev autoconf build-essential libglib2.0-dev libdbus-1-dev bluez libbluetooth-dev git
```

[← Back to the README](../README.md)
