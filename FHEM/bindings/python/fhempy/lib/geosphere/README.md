# geosphere
Official weather of [GeoSphere Austria](https://www.geosphere.at) (formerly ZAMG) for your home, no account and no API key:

- **Now**: values of the nearest weather station (temperature, humidity, wind, gusts, rain, sunshine, global radiation, snow depth), new every 10 minutes.
- **Rain in the next minutes**: *Regen in 20 min (leicht)* or *trocken in den nächsten 3 h*, from the 15 minute nowcast for exactly your place.
- **Forecast**: today, tomorrow and the day after (min/max temperature, rain, hours of sunshine, solar radiation in kWh/m² for PV, gusts) and the next 12 hours.
- **Weather warnings**: the official warnings of your municipality (storm, rain, snow, black ice, thunderstorm, heat, cold) with level yellow/orange/red. They also appear in the notification center (module notifications).

Only for Austria (the forecast and nowcast also cover the regions next to the border).

# Usage
Just enter your address:
```
define weather fhempy geosphere Stephansplatz 1, Wien
```

Without address the location of FHEM is used (`attr global latitude` and `attr global longitude`):
```
define weather fhempy geosphere
```

The nearest weather station is chosen on its own. Other stations nearby are offered in `set weather station` (with distance), `get weather stations` lists them.

Move to another place any time:
```
set weather location Hauptplatz 1, 8010 Graz
```

Addresses are looked up once via [Nominatim](https://nominatim.openstreetmap.org) (OpenStreetMap), `LATITUDE,LONGITUDE` (e.g. `48.21,16.37`) works as well.

# Set
- `location <address>`: new location (saved in `attr location`), station, forecast and warnings follow.
- `station <station>`: weather station for the current values, `auto` = the nearest one.
- `update`: load everything now.

# Get
- `stations`: the 10 weather stations next to the location with id, distance and altitude.

# Readings
| Reading | Meaning |
|---|---|
| `state` | e.g. `4.2 °C, Regen in 20 min (leicht), Warnung Sturm (gelb)` |
| `temperature`, `humidity`, `dewpoint` | station values (°C, %) |
| `pressure`, `pressure_sealevel` | air pressure at the station and at sea level (hPa) |
| `wind_speed`, `wind_gust`, `wind_direction`, `wind_direction_text` | km/h, degrees, N/NE/... |
| `rain_10min`, `sunshine_10min`, `global_radiation`, `snow_depth` | mm, minutes, W/m², cm of the last 10 minutes |
| `observed` | time of the station values |
| `station_name`, `station_id`, `station_distance`, `station_altitude`, `stations_nearby` | the station used (km, m) |
| `rain_now` | `yes` / `no` |
| `rain_starts_in`, `rain_ends_in` | minutes until rain starts or ends (`-` if not within the next hours) |
| `rain_next_hour`, `rain_next_2h` | mm of precipitation |
| `rain_type`, `rain_forecast` | rain/snow/sleet/freezing rain, text for the state |
| `fc_today_*`, `fc_tomorrow_*`, `fc_day2_*` | `temp_min`, `temp_max` (°C), `rain` (mm), `sunshine` (h), `radiation` (kWh/m²), `wind_gust` (km/h), `weather`, `date` |
| `fc_h00_*` … `fc_h11_*` | the next 12 hours: `time`, `temp`, `rain`, `clouds` (%), `radiation` (W/m²), `weather` |
| `warning_level`, `warning_color` | highest level of all warnings: 0 none, 1 yellow, 2 orange, 3 red |
| `warning_count`, `warnings` | number of warnings and a line per warning |
| `warning_1_*` … | `type`, `level`, `start`, `end`, `text` of each warning, highest level first |
| `municipality` | municipality of the warnings |
| `location`, `location_coordinates` | the place found for the address |

Example: close the awning when gusts are coming:
```
define n_gusts notify weather:wind_gust:.* { fhem("set awning up") if ReadingsNum("weather","wind_gust",0) > 50 }
```

# Attributes
- `location`: address or `LAT,LON`, set by `set location`.
- `station`: id of the weather station, set by `set station`; empty = nearest.
- `language`: `de` or `en` for texts, default: `attr global language`.
- `notifications`: `on` (default) / `off`, weather warnings in the notification center.

# Data
Data: [GeoSphere Austria](https://data.hub.geosphere.at), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): TAWES station data, INCA nowcast, NWP forecast and the warnings of [warnungen.geosphere.at](https://warnungen.geosphere.at). Station values are loaded every 10 minutes, the nowcast every 5 minutes, the forecast every hour. The warnings are loaded only when GeoSphere changed them (checked every 5 minutes).
