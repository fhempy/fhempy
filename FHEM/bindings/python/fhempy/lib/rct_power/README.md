
# rct_power
Module to commnuicate with RCT Power inverters.

# Usage
```
define my_inverter fhempy rct_power IP
```

 - IP: IP address of the inverter

## Readings for the dashboard
Besides the values of the inverter, all inverter modules write the same readings, the [dashboard](../dashboard/README.md)
shows them on its energy page: `pv_power`, `grid_power` (positive while power is bought, negative while it is sold),
`load_power` (all in W) and `battery_soc` (%), as far as the inverter reports them.
