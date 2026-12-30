# Energy manager (energy_manager)

Runs the wallbox, the hot water, the pool pump and everything else FHEM can switch when the sun shines or power is
cheap. It finds the inverter and the meter by itself, plans the next 24 hours with the solar forecast and the prices,
always tells why something runs or waits, and what it saved.

```
define energie fhempy energy_manager
```

or with the module installer. Everything else is done on the page of the device:

1. **Check the values it found** (solar, grid, battery, price) and press *Looks good*.
2. **Choose a device** from the suggestions.
3. **Say when it should run**: *Only with sun*, *Every day* (some hours or kWh, until a time) or *Only advice*.

![Energy manager](screenshot.png)

It works with readings of any FHEM module: fhempy modules, integrations of Home Assistant
([ha_integration](../ha_integration/README.md)), MQTT, Modbus, HomeMatic, Shelly, ... The inverters and meters
fhempy knows are used right away, for all others the page offers the readings which fit.

## The three ways to run

| Way | What it does | Example |
|---|---|---|
| Only with sun (`sun`) | on while there is enough surplus | heating rod, air conditioner |
| Every day (`daily`) | reaches its hours or kWh until the time, with sun if possible, otherwise in the cheapest hours. If there is sun left afterwards it goes on (can be switched off) | car charged by 7:00, pool pump 5 hours |
| Only advice (`hint`) | switches nothing, tells the best time to start and sends a [notification](../notifications/README.md) then | washing machine, dishwasher |

The devices are listed by priority, the first one gets the sun first, the arrow moves a device up. Devices with a
command for the power (a wallbox with `current`, a heating rod with `power`) follow the sun step by step instead of only
switching on and off, this is found automatically too.

**Switched by hand?** The manager keeps its hands off this device for 2 hours. *Automatic* ends that at once, *Run
now* runs it for 2 hours, *Pause* keeps it off for 24 hours.

**Just have a look first?** *Only advice* at the top switches nothing and only tells what it would do.

## More options of a device

| Option | Default | Meaning |
|---|---|---|
| `power` | learned | W. Not needed if the device measures its power |
| `hours`, `kwh` | 4 | goal of the day for `daily`, kwh counts instead of the hours |
| `until` | midnight | `daily`: finished by, e.g. `07:00`. `hint`: latest end |
| `extra` | 1 | `daily`: goes on with sun after the goal |
| `block` | 0 | `daily`: without interruption |
| `sun_share` | 100 | % of the power which must come from the sun, 50: half of it may be bought |
| `price_max` | 0 (off) | also runs if power is cheaper (ct/kWh) |
| `min_on`, `min_off` | 10, 5 | minutes, protects compressors and relays |
| `only_if` | | runs only if, e.g. `Car:plugged=1` |
| `done_if` | | finished as soon as, e.g. `Car:soc>=80` or `Boiler:temperature>=60` |
| `on_cmd`, `off_cmd` | found | set commands, also with a value: `charge_mode Fast` |
| `level_cmd` | found | set command for the power, `level_unit` `A1`/`A3` (ampere with 1 or 3 phases), `W` or `%`, `level_min` and `level_max` |
| `notify` | 1 | `hint`: notification when the best time begins |

Conditions are `Device:reading` with `=`, `!=`, `<`, `<=`, `>` or `>=`.

## House and price

The gear at the top:

- **Values**: *Automatic* or a reading. The grid power is positive when power is bought, the battery power is positive when it is
  charged, *Flip* turns it around. W or kW is recognized, or can be chosen.
- **Tariff**: a fixed price (with a night tariff), the price of the European power exchange for a price zone (AT, DE-LU, CH, ...) plus
  VAT and fees, or the reading of a device. A [tibber](../tibber/README.md) device is used automatically, with the prices of
  today and tomorrow. Until a price is entered 30 ct/kWh are assumed.
- **Feed-in**: what a kWh sold earns. It is subtracted from what the sun saves.
- **Battery**: up to this charge (80 %) the battery gets the sun first, 0 % puts the devices first. What the battery
  delivers never counts as surplus. The manager doesn't control the battery.
- **Limits**: the most power bought from the grid for planned devices, and a surplus which is always left.
- **Solar forecast**: the location of FHEM (`attr global latitude/longitude`) or an address. The module learns how much
  your system makes of the sun at every hour of the day, also shadows and the direction of the roof. With a
  [timeline](../timeline/README.md) it learns from the last 14 days right away. The size (kWp) helps until then.

## Commands

| Command | Example |
|---|---|
| `set <name> mode auto\|advice\|off` | `off` also switches off what the manager switched on |
| `set <name> run <device> [hours]` | `set energie run Boiler 1` |
| `set <name> pause <device> [hours]` | `set energie pause Wallbox 12` |
| `set <name> resume <device>` | back to automatic |
| `set <name> add <device> [sun\|daily\|hint] [hours] [until]` | `set energie add PoolPump daily 5 20:00` |
| `set <name> change <device> <option> <value>` | `set energie change Wallbox kwh 20` |
| `set <name> remove <device>` | |
| `set <name> rescan` | reads the devices and the forecast again |
| `get <name> best <hours> [W] [until]` | `get energie best 2 1200 20:00`: best time to start something |
| `get <name> status` | everything the page shows as JSON |

`change` works well in automations, e.g. a car which needs more energy before a long trip:

```
define di_trip DOIF ([Calendar:trip] eq "tomorrow") (set energie change Wallbox kwh 40) DOELSE (set energie change Wallbox kwh 15)
```

## Readings

| Reading | Meaning |
|---|---|
| `state` | in one sentence what happens |
| `solar_power`, `grid_power`, `load_power`, `battery_power` | W |
| `battery_soc`, `price` | %, EUR/kWh |
| `surplus` | W the devices may use together, averaged over a minute |
| `forecast_today`, `forecast_tomorrow` | kWh |
| `running` | devices the manager runs, separated by comma |
| `energy_today`, `solar_energy_today` | kWh of the managed devices, and how much of it came from the sun |
| `saved_today`, `saved_total` | EUR compared with grid power at the average price |
| `<device>_state` | `running`, `waiting`, `done`, `paused`, `hint`, `advice`, `off`, `problem` |
| `<device>_reason` | why |
| `<device>_next_start` | `2026-06-10 13:00` or `none` |
| `<device>_hours_today`, `<device>_energy_today` | hours, kWh |

## evcc and wallboxes with their own solar mode

If [evcc](https://evcc.io) or the wallbox itself already charges with the sun, don't let two programs control the
same wallbox. Either evcc charges and the energy manager looks after all other devices: the wallbox then is simply a part of
the house consumption. Or leave the wallbox in its fast mode and add it here: `on_cmd` and `off_cmd` take any set command,
e.g. `charge_mode Fast` and `charge_mode Stopped`.

## Good to know

- A cloud or a kettle switches nothing: the surplus is averaged, it has to be there for 2 minutes and to be gone for 5.
- Without values of the meter for 30 minutes nothing starts with sun, planned devices still run.
- If a device doesn't react after three tries, a notification tells it.
- **If FHEM or fhempy stops, devices which are on stay on.** The manager continues after the start. Devices which must not run
  forever need their own protection (thermostat, `on-for-timer`).
- Data for the internet: for the forecast [Open-Meteo](https://open-meteo.com) gets the location rounded to
  about 1 km, for exchange prices [energy-charts.info](https://energy-charts.info) gets the price zone. Nothing else is
  sent, and nothing at all without solar power and exchange price.
- Everything is stored in `.fhempy/energy_manager/<name>.json`.
- `attr <name> language DE|EN`, default is the language of FHEM.
