# fhempy peers (e.g. extend Bluetooth range)
fhempy can run modules on other computers (peers), e.g. a Raspberry Pi close to your Bluetooth devices or a more powerful machine for video object detection. FHEM finds peers on its own and creates a `fhempy_peer_<IP>` device.

## Run a module on a peer
- **New device**: "+ Install modules" shows "Runs on" as soon as FHEM knows a peer. The FHEM server is preselected, choose the peer instead. The module is installed on the peer only. Modules which work on FHEM itself (e.g. the health check or the timeline) always run on the FHEM server and don't offer the choice.
- **Existing device**: set its attribute `IODev` to the peer, e.g. `attr <device> IODev fhempy_peer_<IP>`. Data the module stored on the FHEM server (e.g. a login or pairing) isn't moved.

## Install a peer from FHEM (no terminal needed)
1. Prepare the Raspberry Pi with the [Raspberry Pi Imager](https://www.raspberrypi.com/software/): in the settings set a host name (e.g. `fhempy-bt`), user and password and **enable SSH**.
2. Start the Pi and enter in FHEM:
```
set fhempy_local installPeer fhempy-bt.local pi <password>
```
Use the host name from step 1 with `.local` or the IP address of the Pi, and the user and password you set. The reading `peer_install` of `fhempy_local` shows the progress (system packages, Python, fhempy, service). When it's done, `fhempy_peer_<IP>` is ready. The password is only used for this installation, fhempy doesn't store it.

The peer gets everything at once: the system packages for the Bluetooth modules, Bluetooth permissions for the [auto recovery](bluetooth.md#bluetooth-auto-recovery) and a systemd service which starts fhempy on boot. Running `installPeer` again repairs an installation.

## Install a peer from its terminal
Log in to the peer (not your FHEM machine) and run:
```
curl -fsSL https://raw.githubusercontent.com/fhempy/fhempy/master/install_systemd_fhempy.sh | sudo bash
```
fhempy runs as the user who called `sudo`. If autodiscovery doesn't work (it's based on zeroconf), define the peer yourself: `define fhempy_peer_IP BindingsIo IP:15733 fhempy`.

## Log file and update
The peer's log: `journalctl -u fhempy -f`. Update a peer like the local fhempy with `set fhempy_peer_<IP> update`.

[← Back to the README](../README.md)
