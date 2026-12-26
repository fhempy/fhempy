
# huawei_modbus
This module connects to the SUN2000 inverters of Huawei via ModBus TCP interface.

# Usage
```
define my_inverter fhempy huawei_modbus IP [PORT] [SLAVE_ID]
```

## Readings for the dashboard
Besides the values of the inverter, all inverter modules write the same readings, the [dashboard](../dashboard/README.md)
shows them on its energy page: `pv_power`, `grid_power` (positive while power is bought, negative while it is sold),
`load_power` (all in W) and `battery_soc` (%), as far as the inverter reports them.
