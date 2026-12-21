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
The device page shows a bar chart with consumption upwards and feed-in downwards. Switch between the views at the top right:

- **Day**: quarter hours in kW, today and the 6 days before
- **Week** and **Month**: days in kWh, the last 12 weeks / 13 months
- **Year**: months in kWh, this year and the 2 years before

The arrows go to the previous/next period, hover over a bar for the exact value. Today's values appear as soon as Netz Burgenland publishes them (usually a few hours later).

`get strom quarter_hours [YYYY-MM-DD]` returns the values of a day (default today) as text.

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
- `quarter_hours [YYYY-MM-DD]`: quarter hour values (kWh) of a day.

## Set
- `update`: load the values now.
- `metering_point`: metering point to show.

The module uses the same (unofficial) interface as the web portal. It may stop working when Netz Burgenland changes the portal.
