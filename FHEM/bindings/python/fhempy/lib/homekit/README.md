
# Homekit
This module represents devices which support homekit. It does NOT publish FHEM devices to Siri. If you have a device which supports homekit but doesn't have a proper FHEM module, you can use this module to integrate the device into FHEM.


# Usage
The easiest way: autodiscovery shows unpaired HomeKit devices in the network and via Bluetooth, enter the setup code there.

Without autodiscovery:
```
define homekit_device fhempy homekit
set homekit_device device <found device>
set homekit_device pair 123-45-678
```
The device lists the unpaired HomeKit devices it finds (readings `found`, `found_devices`). If only one is found it's chosen already, `set pair` with the setup code is enough.

With the id of the device:
```
define homekit_device fhempy homekit HOMEKITID PIN
```

 - HOMEKITID: It's normally the MAC address of the device.
 - PIN: HomeKit PIN from the HomeKit device (XXX-XX-XXX)

After pairing fhempy creates one FHEM device per accessory, named after the accessory (e.g. `hk_Kitchen_Lamp`). A bridge (Homebridge, Velux) gets one device per bridged accessory.

## Readings and set commands
Readings are named after the characteristic (`on`, `brightness`, `current_position`, `lock_current_state`). If two services of an accessory have the same characteristic, the service name is put in front (`outlet_1_on`, `outlet_2_on`). Values are text where HomeKit uses numbers (`locked`, `open`, `heat`), the reading `state` shows the main function (`on`, `closed`, `40 %`, `21.5 °C`).

Set commands depend on the device type:

| Device | Set commands |
|---|---|
| Light, switch, outlet, fan, valve | `on`, `off`, `toggle` |
| Window covering, window, door | `open`, `close`, `stop` |
| Garage door | `open`, `close` |
| Lock | `lock`, `unlock` |
| Thermostat | `desired-temp` |

Each writable characteristic has its own set command too (`brightness`, `target_position`, `target_heating_cooling_state off,heat,cool,auto`).

New devices get `icon`, `genericDeviceType`, `webCmd` and `alias` once.

### Attribute reading_style
 - `readable` (default): as described above
 - `classic`: reading names and values as in fhempy 2.38 and older (numbers instead of text, no service name in front, `state` stays `ready`). Devices which existed before the update get `classic` once, so notifies and DOIFs keep working. Change it to `readable` when you want the new readings.

## Bluetooth devices
HomeKit devices with Bluetooth LE (e.g. Eve Window Guard, Eve Door & Window) work without a hub. They use the Bluetooth scan all fhempy modules share. The device must not be paired with Apple Home, a HomeKit device has only one owner. Remove it there or reset it first. Bluetooth devices aren't polled, they report changes on their own (attribute interval isn't used).


# Thanks
Thanks to the aiohomekit project and Home Assistant which code I used to implement it for fhempy.