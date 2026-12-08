
# fusionsolar
Access data from your Huawei Fusion Solar solar system via Huawei REST API.

# Usage

1. Login to https://eu5.fusionsolar.huawei.com/
2. Click on System - Personal Settings
3. Select Modify Personal Info
4. Change Auto-Logout If No Activity Within to Unlimited
5. Click save
6. Go to FHEM and do
```
define my_solar fhempy fusionsolar USERNAME PASSWORD REGION
```

 - USERNAME: Fusionsolar username
 - PASSWORD: Fusionsolar password
 - REGION: Default eu5, copy it from the first part of the URL

# Refused login

If FusionSolar refuses the login (e.g. the password was changed), the [notification center](../notifications/README.md) shows a warning with FusionSolar's message and a button to the device page. Network problems and server maintenance don't count, the module simply retries. The warning disappears after the next successful login.

# Attributes

 - interval: Update interval in seconds (default 300, minimum 60). FusionSolar refreshes its data every 5 minutes, so shorter intervals mostly fetch the same values again.

# Readings

Besides the current power values (`electrical_load`, `grid_power`, `from_grid_power`, `to_grid_power`, `inverter_output_power`, battery values and the inverter signals) the module creates:

 - Energy in kWh per period, prefix `day_`, `month_`, `year_` or `lifetime_`:
   - `<period>_pv_energy`: PV production
   - `<period>_consumption_energy`: consumption
   - `<period>_grid_import_energy`: bought from the grid
   - `<period>_grid_export_energy`: fed into the grid
   - `<period>_self_use_energy`: PV energy used directly
   - `<period>_battery_charge_energy` / `<period>_battery_discharge_energy`
 - `daily_grid_use_ratio`: share of today's consumption bought from the grid (%)
 - `daily_feed_in_ratio`: share of today's production fed into the grid (%)
 - `daily_income`: today's yield in the currency configured in FusionSolar
 - `plant_status`: e.g. connected or disconnected
 - `inverter_status`: e.g. `Standby : no sunlight`
 - `battery_mode`: e.g. `Maximum self-consumption`
 - `battery_capacity`: battery capacity in kWh

Readings are only created if FusionSolar provides the value.

# Connection problems

If FusionSolar is not reachable (e.g. maintenance) or the session expired, the module logs in again automatically. The wait before the next login starts at 30 seconds and doubles after every failure up to 15 minutes, so the module never gives up but doesn't trigger the FusionSolar captcha with too many logins. The state shows e.g. `login failed, reconnect in 900s`.

If FusionSolar asks for a captcha (verification code) at login, it blocks logins from your IP for a longer time. The module then waits 1 hour, if the captcha is still required 2 hours, and shows `captcha required, reconnect in 3600s`.
