# Infrared remote

Controls TVs, air conditioners, fans, LED strips and everything else with an infrared remote via an
[ESPHome IR/RF proxy](https://esphome.io/components/ir_rf_proxy/): a small ESP32 with an IR LED (and optionally an IR
receiver) on the network. 433/868 MHz radio remotes (sockets, blinds) work the same way with an RF transmitter.

Every learned button becomes a set command of the device, e.g. `set ir_livingroom tv_power`, so it can be used in
FHEMWEB, DOIF, the dashboard and everywhere else in FHEM.

## Set up

Proxies built with fhempy's esphome module (or without API encryption) are found by autodiscovery. Otherwise:

```
define ir_livingroom fhempy infrared ir-proxy.local
define ir_livingroom fhempy infrared 192.168.1.60 <encryption key>
```

Other sensors and relays of the same ESP: define an [esphome_device](../esphome_device/README.md) too, both share one
connection.

### ESPHome YAML (ESPHome 2026.1 or newer)

```yaml
remote_transmitter:
  id: ir_tx
  pin: GPIO4
  carrier_duty_percent: 50%

remote_receiver:          # optional, needed to learn codes
  id: ir_rx
  pin:
    number: GPIO5
    inverted: true
  tolerance: 25%

infrared:
  - platform: ir_rf_proxy
    name: IR transmitter
    remote_transmitter_id: ir_tx
  - platform: ir_rf_proxy
    name: IR receiver
    remote_receiver_id: ir_rx
```

For 433 MHz use `radio_frequency:` with `platform: ir_rf_proxy` and `carrier_duty_percent: 100%` on the transmitter.

## Learn the buttons

1. `set ir_livingroom learn tv_power`
2. press the button on the original remote within 30 seconds, aimed at the receiver
3. `set ir_livingroom tv_power` sends it

Without receiver, add codes from code lists (e.g. the IRDB or the manual of the device):

```
set ir_livingroom add tv_power nec 0x04 0x08
set ir_livingroom add tv_mute samsung 0x07 0x0F
set ir_livingroom add amp_power sony 0x10 0x15
set ir_livingroom add fan_speed pronto 0000 006D 0022 0002 0157 00AC ...
set ir_livingroom add light raw 9000,-4500,560,-560,560,-1690 ...
set ir_livingroom add socket_on rf raw 350,-1050,1050,-350 ...
```

## Commands

| Command | |
|---|---|
| `set <device> <code>` | sends a learned code |
| `set <device> learn <name>` | learns the next received code as `<name>` |
| `set <device> add <name> <protocol> <code>` | adds a code: `nec`, `samsung`, `sony`, `pronto`, `raw`, `rf raw` |
| `set <device> send_nec/send_samsung <address> <command>` | sends a code once without storing it |
| `set <device> send_sony <address> <command> [12/15/20]` | sends a Sony code (3 times) |
| `set <device> send_pronto <hex>` / `send_raw <timings>` | sends Pronto hex or raw timings (µs, negative = pause) |
| `set <device> rename <old> <new>` / `delete <name>` | manages the codes |

## Readings

| Reading | |
|---|---|
| `state` | connected, learning ..., learned ..., the last sent code |
| `received` | the last received signal, e.g. `nec 0x04 0x08` (receiver needed) |
| `received_code` | name of the learned code it matches, else `unknown` |
| `sent` | the last sent code |
| `ir`, `rf` | what the proxy can do: send, receive |
| `codes` | number of stored codes |

`received_code` lets an old remote control FHEM, e.g. `define di_remote DOIF ([ir_livingroom:received_code] eq "tv_power") (set lamp toggle)`.

The codes are stored in `.fhempy/infrared/<device>.json`.
