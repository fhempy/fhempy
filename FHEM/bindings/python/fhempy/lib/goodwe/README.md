
# GoodWe
This module retrieves data from goodwe inverters.

Library used: https://github.com/marcelblijleven/goodwe


# Usage
```
define inverter fhempy goodwe IP
```

IP: e.g. 192.168.1.123

## Readings for the dashboard
Besides the values of the inverter, all inverter modules write the same readings, the [dashboard](../dashboard/README.md)
shows them on its energy page: `pv_power`, `grid_power` (positive while power is bought, negative while it is sold),
`load_power` (all in W) and `battery_soc` (%), as far as the inverter reports them.
