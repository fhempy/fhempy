# System monitor (system_monitor)

Shows how the computer fhempy runs on is doing: CPU load, temperature, the real clock history, memory, SD card or disk, network and which processes use the CPU. Warns about heat, under-voltage of a Raspberry Pi, a full disk and full memory, also in the notification center.

It replaces FHEM's SYSMON and keeps its reading names, so plots, rules and readingGroups keep working. The [health check](../doctor/README.md) offers to switch an existing SYSMON with one click.

```
define sysmon fhempy system_monitor
```

## Why not SYSMON?

- **No copy of FHEM.** SYSMON collects its values with BlockingCall: every interval FHEM forks its whole Perl process (often several hundred MB) and the child runs `cat`, `df` and others. system_monitor reads `/proc` and `/sys` directly inside fhempy, in a background thread, without starting any program.
- **Fewer events.** A reading only changes when its value moved noticeably (CPU 3 points, temperature 0.5 °C, memory and disk 1 point, clock 50 MHz). Readings which stay the same cause no event, so notify, DOIF and FileLog have less to do.
- **Real values instead of snapshots.** CPU load is the average over the interval. With cpufreq statistics (Raspberry Pi OS and most Linux systems), `cpu_freq` is the average clock over the interval, and `cpu_freq_max_percent` tells how much of the time the CPU ran at its highest clock, instead of one random moment.
- **Which process uses the CPU and the memory**, FHEM and fhempy separately, and which fhempy modules need most memory.
- **Warnings** for heat, under-voltage, throttling, full disk and full memory.

### Measured

About 25 times less CPU per query than SYSMON, and no load peak:

| Per query | SYSMON | system_monitor |
|---|---|---|
| CPU time | 101 ms (79–132 ms) | 4 ms |
| Processes started | about 25 | 0 |
| Highest load within 100 ms | 73 % of one core | 6 % of one core |

The peak matters on a Raspberry Pi: with the `ondemand` governor of Raspberry Pi OS, a short load above 50 % of one core is enough to raise the clock to its maximum for several seconds.

How it was measured: a real FHEM with a 340 MB process and a real fhempy 2.38.0 on an x86 server, 18 queries each at an interval of 10 seconds, CPU of FHEM, fhempy and all child processes. The server has no CPU temperature or clock to read, so those two were not part of the test. It was not measured on a Raspberry Pi: its cores are slower, so both need more time there.

## Readings

| Reading | Meaning |
|---|---|
| `state` | e.g. `CPU 12 %, 52.3 °C, 900 MHz`, with ⚠ and the warnings |
| `cpu_percent` | CPU busy in percent over the interval (all cores) |
| `stat_cpu_percent`, `stat_cpu_text` | user, nice, sys, idle, iowait, irq, softirq in percent (like SYSMON) |
| `cpu_temp`, `cpu_temp_avg` | CPU temperature in °C and its smoothed value (like SYSMON) |
| `cpu_freq` | clock in MHz: average over the interval if the kernel counts it, else the current clock |
| `cpu_freq_max_percent` | percent of the interval at the highest clock |
| `cpu_core_count` | number of cores |
| `loadavg` | load average 1, 5 and 15 minutes (like SYSMON) |
| `ram`, `swap` | `Total: … MB, Used: … MB, … %, Free: … MB` (like SYSMON, used without buffers and cache) |
| `ram_used_percent`, `swap_used_percent` | the percentage alone, easier for rules and plots |
| file systems | one reading per entry of attribute `filesystems`, e.g. `fs_root`: `Total: … MB, Used: … MB, … %, Available: … MB at /` (like SYSMON) |
| network | per entry of attribute `network-interfaces`, e.g. `ethernet`, `ethernet_diff`, `ethernet_speed` (like SYSMON) |
| `fhem_cpu`, `fhempy_cpu` | CPU of FHEM and of all fhempy processes, in percent of one core |
| `top_cpu` | the three processes with the most CPU, e.g. `FHEM 12 %, fhempy 5 %, mosquitto 2 %` |
| `fhem_ram`, `fhempy_ram` | memory of FHEM and of fhempy in MB, a plain number for plots. fhempy counts with all programs its modules started (e.g. the Matter server) |
| `top_ram_modules` | the three fhempy modules with the most memory, e.g. `matter 281 MB, habits 62 MB, search 25 MB`, see [below](#which-module-needs-the-memory) |
| `undervoltage`, `throttled` | Raspberry Pi: under-voltage now, clock capped or throttled now (yes/no) |
| `undervoltage_since_boot`, `throttled_since_boot` | the same since the start |
| `starttime`, `starttime_text` | when the system started |
| `hardware` | what the computer is, e.g. `Raspberry Pi 4 Model B Rev 1.4`, for a PC manufacturer and type |
| `hardware_cpu` | e.g. `4 x Cortex-A72, max. 1800 MHz, 64 bit (aarch64)` |
| `hardware_ram` | memory, e.g. `4 GB`: the installed size on a Raspberry Pi, elsewhere what the system can use (a bit less) |
| `os`, `kernel` | operating system, e.g. `Debian GNU/Linux 13 (trixie)`, and kernel version |
| `warnings` | the current warnings or `none` |
| `memory_measured` | when `get sysmon memory` measured last |

The hardware is read once when fhempy starts, so it costs nothing afterwards and causes no events. Values the system doesn't tell are left out. Serial number and MAC address are not shown on purpose. In a Docker container `os` is the system of the container.

Not taken over from SYSMON: `uptime`, `uptime_text`, `fhemuptime`, `idletime` (they changed every interval; `get sysmon uptime` shows the running time), user-defined commands (`user-defined`, `user-fn`), FRITZ!Box values and telnet/ssh mode.

## Get

| Command | Result |
|---|---|
| `get sysmon processes` | the 15 processes with the most CPU in the last interval and their memory |
| `get sysmon memory` | memory of the fhempy process per module, device and library, see below |
| `get sysmon clock` | percent of time at each clock, last interval and since the start |
| `get sysmon uptime` | running time |
| `get sysmon hardware` | model, CPU, memory and operating system below each other, ready to copy into a forum post |

### Which module needs the memory

The reading `top_ram_modules` names the three modules which need most, `get sysmon memory` shows all details.

- `fhem_ram`, `fhempy_ram` and modules with an own process or program are measured every 5 minutes. Memory which several processes share is counted once, split between them. Their readings change when a value moved by 3 %, at least 5 MB. Programs of another user than fhempy's count with everything they use, the kernel doesn't tell more.
- The modules in the main process are measured 15 minutes after the start and then every 6 hours, `top_ram_modules` appears after the first time. This is the same measurement as `get sysmon memory`, which also updates the reading.
- Of a module in the main process only its data and code in Python count. Memory of C libraries can't be assigned to a module, so the real value can be higher.
- Modules which share a process appear together, e.g. `dashboard+timeline`.

`get sysmon memory` shows where the memory of the main process of fhempy goes:

```
Main process of fhempy: 118 MB, measured 02.03. 10:15
Change since the first measurement: 01.03. 09:58

Parts                                                   118.0 MB     +6.1
  Data and code in Python (tables below)                 71.2 MB     +5.8
  Libraries in C                                         12.4 MB
  Program files                                          22.0 MB
  Gaps and not assignable                                12.4 MB     +0.3

Modules with their devices                               24.9 MB     +5.8
  example_module                                         19.3 MB     +5.8
      myDevice _history                                  17.8 MB
  ...
```

- The measurement runs in the background, FHEM and all devices go on meanwhile. If there is no result yet, the first call starts it, call it again about a minute later (longer on a Raspberry Pi). The reading `memory_measured` changes when the result is there. A result older than 5 minutes is shown and measured again.
- The first measurement after the start of fhempy is kept: the last column shows what has grown since then. To find a leak, call it once and again a day later.
- Indented lines name the biggest parts of a module: device and variable, a background task (`task ...`) or a variable of the program. `unreferenced` are objects only libraries written in C hold.
- `Biggest collections` lists the lists and tables with the most entries.
- Modules with their own process are listed as a whole at the end.
- For a fhempy peer define the device with `IODev` of this peer.

## Attributes

| Attribute | Default | Meaning |
|---|---|---|
| `interval` | 60 | seconds between two measurements |
| `filesystems` | `fs_root:/:Root` | like SYSMON: `<reading>:<mount point>[:<comment>],…`, e.g. `fs_root:/,fs_boot:/boot/firmware,fs_usb:/media/usb` |
| `network-interfaces` | empty | like SYSMON: `<reading>:<interface>[:<comment>],…`, e.g. `ethernet:eth0,wlan:wlan0`. Off by default, because traffic changes every interval |
| `processes` | on | readings `top_cpu`, `fhem_cpu`, `fhempy_cpu`, `fhem_ram`, `fhempy_ram`, `top_ram_modules` |
| `temp_warning` | 75 | warn from this CPU temperature in °C, 0 = never |
| `disk_warning` | 90 | warn when a file system is this full (%), 0 = never |
| `ram_warning` | 90 | warn when memory is this full (%), 0 = never |
| `notifications` | on | warnings also in the [notification center](../notifications/README.md) (and as push to phones) |

A directory which isn't a mount point (e.g. a USB stick which isn't plugged in) shows `not available`. `/boot` means `/boot/firmware` when the boot partition is mounted there, like on newer Raspberry Pi OS.

CPU load, clock and processes are averages and appear about 25 seconds after the start or, with a shorter `interval`, after the second measurement. Programs which start and end between two measurements count in `cpu_percent`, but not in `fhem_cpu`, `fhempy_cpu` and `top_cpu`.

A warning goes away a bit below its limit (temperature 5 °C, memory 5 points, disk 2 points), so it doesn't come and go every minute. Under-voltage always warns, it can damage the SD card.

## Another computer (fhempy peer)

system_monitor measures the computer its fhempy runs on. For a second computer with its own fhempy ([peer](../../../../../../docs/peers.md), FHEM creates a `fhempy_peer_<IP>` device for it), set up a second one with "+ Install modules" and choose the peer in "Runs on", or on the command line:

```
define sysmon_garage fhempy system_monitor
attr sysmon_garage IODev fhempy_peer_192.168.1.30
```

Linux only (it reads `/proc` and `/sys`).
