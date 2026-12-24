# Washing machine, dryer and dishwasher (appliance_monitor)

Learns the programs of a washing machine, dryer or dishwasher from the power of its metering plug. No setup, no
program list: it tells which program runs, how long it still takes, when it will be done and that it is done, within
30 seconds. It gets better with every program.

```
define Waschmaschine fhempy appliance_monitor Plug_basement washer
```

The plug is any FHEM device with the power in W (`power`, `cur_power`, `ENERGY_Power` of Tasmota, ...). `washer`,
`dryer` or `dishwasher` is optional, without it the names of the device and the plug are used. The
[dashboard](../dashboard/README.md) creates these devices by itself for the plugs it was told about (`appliance_<plug>`)
and takes over the programs it learned before.

## Readings

| Reading | Meaning |
|---|---|
| `state` | `off`, `running`, `paused` (no power in a running program: a pause of the program or its end), `done` |
| `program` | the learned program which runs, e.g. `Program 2` or its name (`set ... program_name`), `new` for a program not learned yet |
| `remaining` | minutes left |
| `end_time` | when it will be done, e.g. `14:35` |
| `progress` | percent done |
| `started` | when it started |
| `last_program`, `last_duration`, `last_end` | the last finished program |
| `last_error` | how many minutes the time left was off on average during the last program |
| `programs`, `runs` | learned programs and runs |
| `accuracy` | minutes the time left is off on average, after the last optimization |
| `optimized` | time of the last optimization |

A DOIF which announces the end 5 minutes before:

```
define di_laundry DOIF ([Waschmaschine:remaining] == 5 and [Waschmaschine] eq "running") (set Speaker speak Die Wäsche ist in 5 Minuten fertig)
```

## Done

`done` also comes as notification of the [notification center](../notifications/README.md) (and on the phones with
push), with an *Emptied* button. `set Waschmaschine seen` does the same. With `attr Waschmaschine done_by Washer_door`
the door contact (or a motion sensor or button next to the appliance) sets it to `off` by itself. If it reports
somebody before the end was sure, there is no message at all. After 12 hours `done` turns to `off` anyway.
`attr Waschmaschine notifications off` keeps the notification center quiet.

## How it learns

Every program is kept as power profile: the average power per minute and its pauses. Runs which look alike are one
learned program (*Program 1*, *Program 2*, ...). A running program is compared with the learned runs by dynamic time
warping, which allows it to run faster or slower than last time (more laundry, colder water). This tells

- **the program and the time left**: in the first minutes many programs look alike (filling, heating), then the time
  left is the middle of the alike programs. Once one program is clear, it is the time left of that program.
- **pause or end**: when the power drops where a learned program ends, or below every learned pause (standby, off),
  it is done 30 seconds later. Where a learned program pauses (soaking, cooling, a dishwasher drying an hour without
  power), it waits for that pause. A dryer has no pauses and ends after 30 seconds from the first program on. Only
  the very first programs and programs not learned yet wait 10 minutes.
- **mistakes are learned**: when the power comes back within 20 minutes after an end which was only waited for, it
  was a pause: the end is taken back (state `running` again, the notification is withdrawn) and the run is learned
  with this pause. A short burst up to 90 minutes later (a dishwasher pumping out after drying) is added to the run,
  so the next run of this program waits for it.

**Optimizing**: the comparison has a few settings (how the power is compared, how much faster or slower a program may
be, how alike a run must be, whether a run which so far is slower than the learned one also takes longer for the
rest, how long a learned pause may take). After every program (10 minutes later) and every night at 3 am the module
replays the learned programs with 400+ combinations of these settings, each program only from the programs before it,
exactly like it ran live, and keeps the combination with the smallest error. `get Waschmaschine accuracy` shows the
result, `set Waschmaschine optimize` starts it right away. It needs at least 4 learned programs and runs in the
background (a few seconds to a minute on a Raspberry Pi).

The last 60 runs are kept in `.fhempy/appliance_monitor/<name>.json` (when there are more, the oldest run of the program with
the most runs goes, so rarely used programs stay known). A running program survives a restart of fhempy.

## Naming programs

The programs are learned without names: *Program 1*, *Program 2*, … Give them names, then the readings, the notification
and the dashboard show e.g. *Cotton 60* instead:

- on the detail page of the device: the table *Learned programs* has a name field per program (runs and length help to
  tell them apart), *Save* sets it
- on the dashboard: the pencil next to a running or done appliance, or *Settings* → *Washing machine & co.* →
  *Name programs*
- in FHEM: `set <name> program_name 2 Cotton 60`

## Set

- `seen`: the appliance was emptied: `off`, the notification is gone
- `program_name <program> <name>`: e.g. `program_name 2 Cotton 60`, empty name: back to *Program 2*
- `forget_program <program>`: forget a wrong program, e.g. after a power cut in the middle of a program
- `optimize`: optimize now

## Get

- `programs`: learned programs with runs and typical length
- `accuracy`: how well the time left was predicted, before and after the last optimization

## Attributes

- `type`: `washer`, `dryer` or `dishwasher`, only used until programs are learned
- `power_reading`: reading of the plug with the power, empty: found automatically
- `done_by`: door contact, motion sensor or button which says the appliance was emptied
- `notifications`: `on` (default) or `off`
