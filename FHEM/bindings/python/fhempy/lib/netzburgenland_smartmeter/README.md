# netzburgenland_smartmeter
Values of your smart meter from the consumption portal of [Netz Burgenland](https://smartmeter.netzburgenland.at/enview/enView.Portal/) (Austria): consumption and, with a PV system, feed-in.

## Usage
Use the username (or e-mail) and password of the Netz Burgenland smart meter portal:
```
define strom fhempy netzburgenland_smartmeter USERNAME PASSWORD
```

All metering points (Zählpunkte) of the account are found on their own. The first one is shown, choose another with `set strom metering_point` (or define a second device with `attr metering_point`).

Netz Burgenland publishes the values with a delay: a day is complete on the next day, quarter hours usually a few hours later. The values are loaded once an hour (`attr interval`, at least 900 seconds).

## Chart
The device page shows a bar chart with consumption upwards and feed-in downwards.

In the **Fresh UI** it is the normal chart: switch between day (quarter hours in kW), week and month (days in kWh) and year (months in kWh), go back as far as you like. A tap opens it on the whole screen, there you can zoom and compare it with readings of other devices, e.g. the outdoor temperature.

The bars stand at the time of the measurement, not at the time fhempy loaded them. Values older than the regular update (quarter hours: 7 days, days: about 12 months, months: 3 years) are loaded from the portal when you look at them. How far back they go depends on Netz Burgenland. All values are kept in `.fhempy/netzburgenland_smartmeter/<device>.db`, so they are there right away the next time. The file is removed when you delete the device.

The other FHEMWEB styles show a simpler chart with the same views: the last 7 days, 12 weeks, 13 months and 3 years.

## Readings
All energy values in kWh, power in kW. With a PV system the same readings exist for the feed-in with the prefix `feedin_`.

|Reading|Meaning|
|-------|-------|
|energy_today|Energy today so far (until `last_value`)|
|energy_yesterday|Energy yesterday|
|energy_month / energy_last_month|Energy this month / last month|
|energy_year|Energy this year|
|meter_reading|Meter reading at `last_value`|
|power_last|Average power of the last known quarter hour|
|last_value|End of the last known quarter hour|
|power_max_month, power_max_month_time|Highest quarter hour power this month and when (important for a future power based grid tariff)|
|metering_point, address|Shown metering point|
|metering_points|All metering points of the account|

`state` shows the consumption (and feed-in) of yesterday, or `login failed: ...`. After a failed login fhempy doesn't try again on its own, so the account isn't locked. Fix the password (`defmod`) or run `set strom update`.

## Get
- `quarter_hours [YYYY-MM-DD]`: quarter hour values (kWh) of a day (default today) as text. An older day is loaded from the portal first, ask again after a moment then.
- `history <consumption|feedin> <from> <to> <quarter|day|month>`: values (kWh) between two times (Unix seconds) as JSON, used by the chart. `{"pending": true}` means they are being loaded, ask again.

## Set
- `update`: load the values now.
- `metering_point`: metering point to show.

The module uses the same (unofficial) interface as the web portal. It may stop working when Netz Burgenland changes the portal.
