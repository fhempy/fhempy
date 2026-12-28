
# Tibber
Get data and realtime consumption from Tibber.

# Usage
```
define myt fhempy tibber TOKEN
```

TOKEN: Your token from tibber.

Go to https://developer.tibber.com/ to get your API token.

# Cheapest time
The readings `cheapest_price_*` and `highest_price_*` tell when power is cheapest and most expensive from now on.

For a duration of your own, e.g. a dishwasher which runs 3 hours and has to be done at 7:00:
```
set myt cheapest_window 3 07:00
```
The result is in the readings `cheapest_window_start`, `cheapest_window_end` and `cheapest_window_price` (average). The
time at the end is optional, hours can be a fraction like `1.5`. It uses the prices known when you call it, the ones of
tomorrow arrive in the early afternoon. To start the dishwasher then:
```
define dishwasher_start notify myt:cheapest_window_start:.* { fhem("defmod dishwasher_at at ${EVTPART1}T$EVTPART2 set dishwasher on") }
```

Readings create an event only when their value changes.
