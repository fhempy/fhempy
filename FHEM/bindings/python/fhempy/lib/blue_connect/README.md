
# Blueriiot Blue Connect
This module can retrieve data from Blue Connect device locally via Bluetooth Low Energy.

## Installation
Add the following settings to `/etc/dbus-1/system.d/bluetooth.conf`
```
  <policy user="fhem">
    <allow own="org.bluez"/>
    <allow send_destination="org.bluez"/>
    <allow send_interface="org.bluez.GattCharacteristic1"/>
    <allow send_interface="org.bluez.GattDescriptor1"/>
    <allow send_interface="org.freedesktop.DBus.ObjectManager"/>
    <allow send_interface="org.freedesktop.DBus.Properties"/>
  </policy>
```
Set the user to the one which runs fhempy. On FHEM installations it's fhem, on remote peers it's normally pi.
Restart dbus afterwards: `sudo systemctl restart dbus`

A stuck Bluetooth adapter is recovered automatically, see [Bluetooth auto recovery](../../../../../../docs/bluetooth.md#bluetooth-auto-recovery) for the optional permissions.

## Usage
```
define my_blueconnect fhempy blue_connect MAC
```

## Commands
 - measure

## Readings
 - temperature
 - ph
 - orp
