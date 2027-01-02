"""System values of the computer fhempy runs on: CPU load, temperature,
real clock history, memory, file systems, network, the processes which use
the CPU, under-voltage and throttling of a Raspberry Pi, with warnings.

Replaces FHEM's SYSMON: the values come straight from /proc and /sys
(sysinfo.py, in a thread), FHEM isn't copied for each query, and a reading
only changes when its value changed noticeably (fewer events). Reading
names of SYSMON are kept where they exist (cpu_temp, cpu_freq, loadavg,
ram, swap, stat_cpu_percent, fs_*, network), so plots and rules keep
working. Defined on a fhempy peer (IODev) it monitors that computer.

    define sysmon fhempy system_monitor
"""

import asyncio
import datetime
import re
import time

from .. import fhem, generic
from ..core import notify
from . import memory_report, ram, sysinfo

DEFAULT_FILESYSTEMS = "fs_root:/:Root"
# first values this long after the start or a changed attribute
FIRST_DELAY = 5
# CPU load, clock and processes are averages: a shorter time only shows the
# start of the device itself (seconds, or the interval if it is shorter)
MIN_WINDOW = 20
# a reading changes only when its value moved at least this much
TOLERANCE = {
    "cpu_percent": 3,
    "cpu_temp": 0.5,
    "cpu_freq": 50,
    "cpu_freq_max_percent": 3,
    "loadavg": 0.25,
    "ram": 1,
    "swap": 1,
    "fs": 1,
    "process": 3,
    "top_cpu": 5,
}
TOP_PROCESSES = 3
TOP_MODULES = 3
# RAM changes slowly: FHEM, fhempy and modules with an own process this often
RAM_INTERVAL = 300
# the modules in the main process take up to some minutes of light work on a
# Raspberry Pi: when everything has started, then a few times a day
MODULES_DELAY = 900
MODULES_INTERVAL = 6 * 3600
# RAM readings change when a value moved this much (share, at least MB)
RAM_TOLERANCE = 0.03
RAM_MIN_TOLERANCE = 5
# processes below this (percent of one core) aren't listed in top_cpu
TOP_MIN_PERCENT = 1
# a warning goes away this much below its limit (no flapping)
HYSTERESIS = {"temp": 5, "ram": 5, "disk": 2}
READING_RE = re.compile(r"[^A-Za-z0-9._-]")

TEXTS = {
    "DE": {
        "temp": "CPU ist {v} °C heiß",
        "temp_msg": "Ab {l} °C wird es kritisch, ein Raspberry Pi drosselt ab "
        "80 °C den Takt. Kühlkörper, Lüfter oder ein Gehäuse mit mehr Luft "
        "helfen.",
        "undervoltage": "Unterspannung am Raspberry Pi",
        "undervoltage_msg": "Das Netzteil liefert zu wenig. Das kann zu "
        "Abstürzen und kaputten SD-Karten führen. Ein offizielles Netzteil "
        "oder ein kürzeres, dickeres Kabel hilft.",
        "disk": "{n} ist zu {v} % voll",
        "disk_msg": "{p}: noch {f} frei. Alte Logs, Backups oder "
        "die Timeline-Datenbank aufräumen.",
        "ram": "Arbeitsspeicher zu {v} % belegt",
        "ram_msg": "Größter Verbraucher: {t}. Wenn der Speicher voll ist, wird "
        "das System sehr langsam.",
    },
    "EN": {
        "temp": "CPU is {v} °C hot",
        "temp_msg": "From {l} °C on it gets critical, a Raspberry Pi lowers "
        "its clock at 80 °C. A heat sink, a fan or a case with more air "
        "helps.",
        "undervoltage": "Under-voltage on the Raspberry Pi",
        "undervoltage_msg": "The power supply delivers too little. This can "
        "cause crashes and broken SD cards. An official power supply or a "
        "shorter, thicker cable helps.",
        "disk": "{n} is {v} % full",
        "disk_msg": "{p}: {f} left. Clean up old logs, backups or the "
        "timeline database.",
        "ram": "Memory {v} % used",
        "ram_msg": "Biggest user: {t}. When memory is full the system gets very slow.",
    },
}


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def reading_name(value):
    return READING_RE.sub("_", value).strip("_") or "root"


def parse_filesystems(value):
    """SYSMON syntax "fs_root:/:Root,/boot": [(reading, mount point)]"""
    result = []
    for entry in str(value or "").split(","):
        entry = entry.strip()
        if not entry:
            continue
        parts = entry.split(":")
        if len(parts) >= 2 and parts[1]:
            name, path = parts[0], parts[1]
        else:
            path = parts[0]
            name = "fs_" + reading_name(path)
        result.append((reading_name(name), path))
    return result


def parse_interfaces(value):
    """SYSMON syntax "ethernet:eth0:Ethernet,wlan0": [(reading, interface)]"""
    result = []
    for entry in str(value or "").split(","):
        entry = entry.strip()
        if not entry:
            continue
        parts = entry.split(":")
        device = parts[1] if len(parts) >= 2 and parts[1] else parts[0]
        result.append((reading_name(parts[0]), device))
    return result


def mb(value):
    return value / sysinfo.MB


def size_text(value):
    if value >= 1024**3:
        return f"{value / 1024**3:.1f} GB"
    return f"{value / sysinfo.MB:.0f} MB"


def cpu_text(info):
    """like 4 x Cortex-A72, max. 1800 MHz, 64 bit (aarch64)"""
    parts = [" + ".join(f"{n} x {name or 'CPU'}" for name, n in info["cpus"])]
    if info["max_mhz"]:
        parts.append(f"max. {info['max_mhz']} MHz")
    bits = f"{info['bits']} bit"
    if info["bits"] == 32 and "64" in info["machine"]:
        bits = "32 bit system, 64 bit kernel"
    parts.append(f"{bits} ({info['machine']})")
    return ", ".join(p for p in parts if p)


def installed_text(size):
    """4 GB, 7.6 GB, 512 MB"""
    return size_text(size).replace(".0 GB", " GB")


def hardware_readings(info):
    """{reading: value} of sysinfo.hardware(), without unknown values"""
    if not info:
        return {}
    result = {
        "hardware": info["model"],
        "hardware_cpu": cpu_text(info),
        "hardware_ram": installed_text(info["memory"]) if info["memory"] else None,
        "os": info["os"],
        "kernel": info["kernel"],
    }
    return {name: value for name, value in result.items() if value}


def duration_text(seconds):
    seconds = int(seconds)
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    return f"{days} days, {hours:02d} hours, {rest // 60:02d} minutes"


def memory_text(total, used, free, swap=False):
    """SYSMON format of ram/swap (two spaces in swap like SYSMON)"""
    gap = ",  " if swap else ", "
    return (
        f"Total: {mb(total):.2f} MB, Used: {mb(used):.2f} MB{gap}"
        f"{100.0 * used / total:.2f} %, Free: {mb(free):.2f} MB"
    )


def filesystem_text(values, path):
    """SYSMON format of a file system reading"""
    if not values:
        return (
            f"Total: 0 MB, Used: 0 MB, 0 %, Available: 0 MB at {path} (not available)"
        )
    total, used, available = values
    percent = filesystem_percent(values)
    return (
        f"Total: {int(mb(total))} MB, Used: {int(mb(used))} MB, {percent} %, "
        f"Available: {int(mb(available))} MB at {path}"
    )


def filesystem_percent(values):
    """like df: used of what a user can use, rounded up"""
    total, used, available = values
    usable = used + available
    if usable <= 0:
        return 0
    return -(-100 * used // usable)


class Changes:
    """remembers the last written value of each reading: a new value is
    written only when it moved at least the tolerance"""

    def __init__(self):
        self.last = {}

    def moved(self, key, value, tolerance):
        old = self.last.get(key)
        if old is not None and value is not None and abs(value - old) < tolerance:
            return False
        self.last[key] = value
        return True

    def differs(self, key, value):
        if key in self.last and self.last[key] == value:
            return False
        self.last[key] = value
        return True


class system_monitor(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.root = "/"
        self.lang = "EN"
        self._memory_task = None
        # last start of the modules' measurement, at first the start itself
        self._modules_time = time.monotonic()
        self._ram_time = None
        # snapshot the averages start from, None: no averages this time
        self.previous = None
        self.current = None
        self.baseline = None
        self.rows = []
        self.changes = Changes()
        self.warnings = {}
        self._warnings_checked = False
        self.temp_avg = None
        self.values = {}
        # sysinfo.hardware(), read once
        self.hardware = None
        self._wake = asyncio.Event()

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        self.hash = hash
        if len(args) > 3:
            return "Usage: define <name> fhempy system_monitor"
        language = await fhem.AttrVal("global", "language", "EN")
        self.lang = "DE" if str(language).upper() == "DE" else "EN"
        await self.set_attr_config(
            {
                "interval": {
                    "default": 60,
                    "format": "int",
                    "help": "Seconds between two measurements (CPU values are "
                    "the average of this time).",
                    "function": "changed_config",
                },
                "filesystems": {
                    "default": DEFAULT_FILESYSTEMS,
                    "help": "File systems like SYSMON: "
                    "<reading>:<mount point>[:<comment>],... e.g. "
                    "fs_root:/:Root,fs_boot:/boot",
                    "function": "changed_config",
                },
                "network-interfaces": {
                    "default": "",
                    "help": "Network interfaces like SYSMON: "
                    "<reading>:<interface>[:<comment>],... e.g. "
                    "ethernet:eth0,wlan:wlan0. Empty: none (each one is an "
                    "event every interval).",
                    "function": "changed_config",
                },
                "processes": {
                    "default": "on",
                    "options": "on,off",
                    "format": "bool",
                    "help": "Readings top_cpu, fhem_cpu, fhempy_cpu, fhem_ram, "
                    "fhempy_ram and top_ram_modules: what uses the CPU and the "
                    "memory.",
                },
                "temp_warning": {
                    "default": 75,
                    "format": "int",
                    "help": "Warn from this CPU temperature (°C), 0: never.",
                },
                "disk_warning": {
                    "default": 90,
                    "format": "int",
                    "help": "Warn when a file system is this full (%), 0: never.",
                },
                "ram_warning": {
                    "default": 90,
                    "format": "int",
                    "help": "Warn when memory is this full (%), 0: never.",
                },
                "notifications": {
                    "default": "on",
                    "options": "on,off",
                    "help": "Warnings also in the notification center (and on "
                    "phones with push).",
                },
            }
        )
        await self.set_get_config(
            {
                "processes": {"help": "Processes with the most CPU right now."},
                "clock": {
                    "help": "How much of the time the CPU ran at which clock, "
                    "in the last interval and since the start."
                },
                "memory": {
                    "help": "Memory of the fhempy process per module, device and "
                    "library. Measured in the background, the next call shows "
                    "the result."
                },
                "uptime": {"help": "Running since."},
                "hardware": {
                    "help": "Model, CPU, memory and operating system, e.g. for "
                    "a question in the forum."
                },
            }
        )
        await self.set_icon("it_server")
        self.create_async_task(self.measure_loop, restart=True)

    def changed_config(self, hash):
        self._wake.set()

    def interval(self):
        return max(5, int(self._attr_interval or 60))

    async def measure_loop(self):
        delay = FIRST_DELAY
        while True:
            try:
                await asyncio.wait_for(self._wake.wait(), delay)
                # several attributes are often set right after each other
                await asyncio.sleep(1)
            except asyncio.TimeoutError:
                pass
            self._wake.clear()
            delay = await self.measure()

    async def measure(self):
        """one measurement, returns the seconds until the next one"""
        now = await asyncio.to_thread(self.collect)
        await self.collect_ram(now)
        needed = min(MIN_WINDOW, self.interval())
        window = now["time"] - self.baseline["time"] if self.baseline else 0
        # timers may fire a moment early
        complete = self.baseline is not None and window >= needed - 0.5
        self.previous = self.baseline if complete else None
        self.current = now
        if complete or self.baseline is None:
            self.baseline = now
            window = 0
        await self.report()
        return self.interval() if complete else max(1, needed - window)

    def collect(self):
        if self.hardware is None:
            self.hardware = sysinfo.hardware(self.root)
        return sysinfo.collect(
            self.root,
            parse_filesystems(self._attr_filesystems),
            parse_interfaces(getattr(self, "_attr_network-interfaces", "")),
            with_processes=bool(self._attr_processes),
        )

    async def collect_ram(self, now):
        """RAM of FHEM and fhempy every RAM_INTERVAL, starts the measurement
        of the modules when it's time"""
        if "processes" not in now:
            return
        # timers may fire a moment early
        if self._ram_time is None or now["time"] - self._ram_time > RAM_INTERVAL - 1:
            self._ram_time = now["time"]
            now["ram"] = await ram.measure(self.root, now["processes"])
        last = memory_report.last
        old = last is None or time.time() - last["time"] >= MODULES_INTERVAL
        if old and time.monotonic() - self._modules_time >= MODULES_DELAY:
            self.start_memory_measurement()

    # --- readings ------------------------------------------------------------

    def readings(self):
        """{reading: value} which changed noticeably since the last write"""
        before, now = self.previous or {}, self.current or {}
        out = {}
        self.cpu_readings(before, now, out)
        self.clock_readings(before, now, out)
        self.memory_readings(now, out)
        self.filesystem_readings(now, out)
        self.network_readings(before, now, out)
        self.process_readings(before, now, out)
        self.ram_readings(now, out)
        self.throttle_readings(now, out)
        if now.get("boot"):
            start = datetime.datetime.fromtimestamp(now["boot"])
            out["starttime"] = str(now["boot"])
            out["starttime_text"] = start.strftime("%d.%m.%Y %H:%M:%S")
        cores = len([k for k in now.get("cpu", {}) if k != "cpu"])
        if cores:
            out["cpu_core_count"] = str(cores)
        for name, value in hardware_readings(self.hardware or {}).items():
            if self.changes.differs(name, value):
                out[name] = value
        return out

    def cpu_readings(self, before, now, out):
        percents = sysinfo.cpu_percent(
            (before.get("cpu") or {}).get("cpu"), (now.get("cpu") or {}).get("cpu")
        )
        busy = sysinfo.busy(percents)
        if busy is not None:
            self.values["cpu_percent"] = round(busy)
            if self.changes.moved("cpu_percent", busy, TOLERANCE["cpu_percent"]):
                out["cpu_percent"] = str(round(busy))
                out["stat_cpu_percent"] = " ".join(f"{p:.2f}" for p in percents)
                out["stat_cpu_text"] = (
                    "user: {:.2f} %, nice: {:.2f} %, sys: {:.2f} %, idle: {:.2f} %, "
                    "io: {:.2f} %, irq: {:.2f} %, sirq: {:.2f} %".format(*percents)
                )
        temp = now.get("temp")
        if temp is not None:
            self.temp_avg = (
                temp if self.temp_avg is None else (3 * self.temp_avg + temp) / 4
            )
            self.values["cpu_temp"] = round(temp, 1)
            if self.changes.moved("cpu_temp", temp, TOLERANCE["cpu_temp"]):
                out["cpu_temp"] = f"{temp:.1f}"
            if self.changes.moved("cpu_temp_avg", self.temp_avg, TOLERANCE["cpu_temp"]):
                out["cpu_temp_avg"] = f"{self.temp_avg:.1f}"
        load = now.get("load")
        if load and self.changes.moved("loadavg", load[0], TOLERANCE["loadavg"]):
            out["loadavg"] = " ".join(f"{v:.2f}" for v in load)

    def clock_readings(self, before, now, out):
        if now.get("clock") and not before:
            # the counters alone are the average since the system start
            return
        shares = sysinfo.clock_shares(before.get("clock"), now.get("clock"))
        self.values["clock"] = shares
        freq = sysinfo.average_clock(shares) if shares else now.get("freq")
        if freq is not None:
            freq = int(round(freq))
            self.values["cpu_freq"] = freq
            if self.changes.moved("cpu_freq", freq, TOLERANCE["cpu_freq"]):
                out["cpu_freq"] = str(freq)
        if shares:
            top = shares.get(max(shares), 0.0)
            if self.changes.moved(
                "cpu_freq_max_percent", top, TOLERANCE["cpu_freq_max_percent"]
            ):
                out["cpu_freq_max_percent"] = str(round(top))

    def memory_readings(self, now, out):
        memory = now.get("memory") or {}
        for key in ("ram", "swap"):
            values = memory.get(key)
            if not values:
                continue
            total, used, free = values
            percent = 100.0 * used / total
            self.values[key] = percent
            if self.changes.moved(key, percent, TOLERANCE[key]):
                out[key] = memory_text(total, used, free, swap=key == "swap")
                out[f"{key}_used_percent"] = str(round(percent))

    def filesystem_readings(self, now, out):
        paths = dict(parse_filesystems(self._attr_filesystems))
        paths.update({n: m for n, m in (now.get("mounts") or {}).items() if m})
        for name, values in (now.get("filesystems") or {}).items():
            percent = filesystem_percent(values) if values else None
            self.values[f"fs:{name}"] = (percent, values, paths.get(name, ""))
            if percent is None:
                if self.changes.differs(f"fs:{name}", None):
                    out[name] = filesystem_text(None, paths.get(name, ""))
            elif self.changes.moved(f"fs:{name}", percent, TOLERANCE["fs"]):
                out[name] = filesystem_text(values, paths.get(name, ""))

    def network_readings(self, before, now, out):
        old = before.get("network") or {}
        for name, values in (now.get("network") or {}).items():
            if not values:
                out[name] = "not available"
                continue
            rx, tx, speed = values
            out[name] = (
                f"RX: {mb(rx):.2f} MB, TX: {mb(tx):.2f} MB, Total: {mb(rx + tx):.2f} MB"
            )
            if old.get(name):
                d_rx, d_tx = max(0, rx - old[name][0]), max(0, tx - old[name][1])
                out[f"{name}_diff"] = (
                    f"RX: {mb(d_rx):.2f} MB, TX: {mb(d_tx):.2f} MB, "
                    f"Total: {mb(d_rx + d_tx):.2f} MB"
                )
            if speed:
                out[f"{name}_speed"] = str(speed)

    def process_rows(self):
        before, now = self.previous or {}, self.current or {}
        seconds = (now.get("time") or 0) - (before.get("time") or 0)
        return sysinfo.process_usage(
            before.get("processes"),
            now.get("processes"),
            seconds,
            sysinfo.ticks_per_second(),
        )

    def process_readings(self, before, now, out):
        if not self._attr_processes or "processes" not in now:
            return
        if before.get("processes") is None:
            return
        rows = self.rows = self.process_rows()
        self.values["top"] = rows[:TOP_PROCESSES]
        by_name = {name: percent for name, percent, _ in rows}
        for name, reading in (("FHEM", "fhem_cpu"), ("fhempy", "fhempy_cpu")):
            if name not in by_name:
                continue
            value = by_name[name]
            if self.changes.moved(reading, value, TOLERANCE["process"]):
                out[reading] = str(round(value))
        top = [r for r in rows if r[1] >= TOP_MIN_PERCENT][:TOP_PROCESSES]
        names = tuple(r[0] for r in top)
        biggest = max(
            [abs(r[1] - self.changes.last.get(f"top:{r[0]}", -100)) for r in top] or [0]
        )
        if self.changes.differs("top_names", names) or biggest >= TOLERANCE["top_cpu"]:
            for name, percent, _ in top:
                self.changes.last[f"top:{name}"] = percent
            out["top_cpu"] = ", ".join(f"{n} {round(p)} %" for n, p, _ in top) or "none"

    def ram_readings(self, now, out):
        """in MB: fhem_ram, fhempy_ram and the modules which use most"""
        usage = now.get("ram")
        if usage is None:
            return
        for key in ("fhem", "fhempy"):
            if usage[key] and self.ram_moved(f"{key}_ram", usage[key]):
                out[f"{key}_ram"] = str(round(mb(usage[key])))
        measured = memory_report.last
        if measured is None or not measured.get("complete", True):
            # without the modules in the main process the order would be wrong
            return
        top = ram.biggest_modules(usage["modules"], measured, TOP_MODULES)
        last = self.changes.last
        known = {name for name, _ in last.get("top_ram_modules", ())}
        if known != {name for name, _ in top}:
            moved = True
        else:
            old = dict(last["top_ram_modules"]) if known else {}
            moved = any(self.ram_differs(old[name], size) for name, size in top)
        if moved and top:
            last["top_ram_modules"] = top
            out["top_ram_modules"] = ", ".join(
                f"{name} {round(mb(size))} MB" for name, size in top
            )

    @staticmethod
    def ram_differs(old, new):
        limit = max(RAM_MIN_TOLERANCE * sysinfo.MB, RAM_TOLERANCE * old)
        return abs(new - old) >= limit

    def ram_moved(self, key, value):
        old = self.changes.last.get(key)
        if old is not None and not self.ram_differs(old, value):
            return False
        self.changes.last[key] = value
        return True

    def throttle_readings(self, now, out):
        state = now.get("throttling")
        if not state:
            return
        self.values["throttling"] = state
        for key, reading in (
            ("undervoltage", "undervoltage"),
            ("throttled", "throttled"),
            ("undervoltage_boot", "undervoltage_since_boot"),
            ("throttled_boot", "throttled_since_boot"),
        ):
            if key in state:
                out[reading] = "yes" if state[key] else "no"

    def state_text(self):
        parts = []
        last = self.changes.last
        if last.get("cpu_percent") is not None:
            parts.append(f"CPU {round(last['cpu_percent'])} %")
        if last.get("cpu_temp") is not None:
            parts.append(f"{last['cpu_temp']:.1f} °C")
        if last.get("cpu_freq") is not None:
            parts.append(f"{round(last['cpu_freq'])} MHz")
        if self.warnings:
            parts.append("⚠ " + "; ".join(w for w in self.warnings.values()))
        return ", ".join(parts) or "measuring"

    # --- warnings ------------------------------------------------------------

    def check_warnings(self):
        """{key: (title, message)} of the warnings which are on now"""
        result = {}
        lang = self.lang
        temp = self.values.get("cpu_temp")
        limit = int(self._attr_temp_warning or 0)
        if limit and temp is not None:
            on = "temp" in self.warnings
            if temp >= limit or (on and temp > limit - HYSTERESIS["temp"]):
                result["temp"] = (
                    text(lang, "temp", v=f"{temp:.0f}"),
                    text(lang, "temp_msg", l=limit),
                )
        state = self.values.get("throttling") or {}
        if state.get("undervoltage"):
            result["undervoltage"] = (
                text(lang, "undervoltage"),
                text(lang, "undervoltage_msg"),
            )
        limit = int(self._attr_ram_warning or 0)
        ram = self.values.get("ram")
        if limit and ram is not None:
            on = "ram" in self.warnings
            if ram >= limit or (on and ram > limit - HYSTERESIS["ram"]):
                top = self.values.get("top") or []
                biggest = max(top, key=lambda r: r[2])[0] if top else "-"
                result["ram"] = (
                    text(lang, "ram", v=round(ram)),
                    text(lang, "ram_msg", t=biggest),
                )
        limit = int(self._attr_disk_warning or 0)
        for key, entry in self.values.items():
            if not key.startswith("fs:") or not limit:
                continue
            percent, values, path = entry
            if percent is None:
                continue
            on = key in self.warnings
            if percent >= limit or (on and percent > limit - HYSTERESIS["disk"]):
                result[key] = (
                    text(lang, "disk", n=key[3:], v=percent),
                    text(lang, "disk_msg", p=path, f=size_text(values[2])),
                )
        return result

    async def update_warnings(self, out):
        found = self.check_warnings()
        notifications = str(self._attr_notifications) != "off"
        if not self._warnings_checked:
            # warnings which are over since the last run of fhempy
            self._warnings_checked = True
            await notify.withdraw_others(self.hash, "", found if notifications else [])
        for key in set(self.warnings) - set(found):
            await notify.resolved(self.hash, key)
        for key, (title, message) in found.items():
            if key not in self.warnings and notifications:
                await notify.publish(
                    self.hash,
                    key,
                    title,
                    message,
                    level="warning",
                    url=f"?detail={self.hash['NAME']}",
                    revision=datetime.date.today().isoformat(),
                )
        self.warnings = {key: title for key, (title, _) in found.items()}
        out["warnings"] = "; ".join(self.warnings.values()) or "none"

    async def report(self):
        out = self.readings()
        await self.update_warnings(out)
        out["state"] = self.state_text()
        await fhem.readingsBeginUpdate(self.hash)
        try:
            for reading, value in out.items():
                await fhem.readingsBulkUpdateIfChanged(self.hash, reading, value)
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    # --- get -----------------------------------------------------------------

    async def get_processes(self, hash, params):
        rows = self.rows
        if not rows:
            return "No measurement yet, try again in a minute."
        names = {name for name, _, _ in rows[:15]}
        memory = await asyncio.to_thread(self.memory_by_name, names)
        lines = [f"{'Process':<24} {'CPU':>6} {'RAM':>9}"]
        for name, percent, _ in rows[:15]:
            size = size_text(memory.get(name, 0))
            lines.append(f"{name[:24]:<24} {percent:5.1f} % {size:>9}")
        lines.append("")
        lines.append("CPU in percent of one core over the last interval.")
        return "\n".join(lines)

    def memory_by_name(self, names):
        """{name: bytes} of the processes running now, shared memory counts
        in parts"""
        result = {}
        for pid, (name, _, _) in (self.current or {}).get("processes", {}).items():
            if name in names:
                size = sysinfo.process_memory(self.root, pid)
                result[name] = result.get(name, 0) + size
        return result

    def get_memory(self, hash, params):
        """The last measurement. FHEM waits for the answer of a get, so a new
        one (up to some minutes on a Raspberry Pi) runs in the background."""
        last = memory_report.last
        if memory_report.is_old(last, time.time()):
            self.start_memory_measurement()
        running = self._memory_task is not None and not self._memory_task.done()
        return memory_report.report(last, memory_report.first, running, self.lang)

    def start_memory_measurement(self):
        if self._memory_task is None or self._memory_task.done():
            self._modules_time = time.monotonic()
            self._memory_task = self.create_async_task(self.measure_memory())

    async def measure_memory(self):
        await memory_report.measure()
        # the next measurement shows the modules
        self._ram_time = None
        await fhem.readingsSingleUpdate(
            self.hash,
            "memory_measured",
            datetime.datetime.now().isoformat(sep=" ", timespec="seconds"),
            1,
        )

    async def get_clock(self, hash, params):
        now = (self.current or {}).get("clock") or {}
        if not now:
            return "The kernel doesn't count the time per clock (cpufreq stats)."
        recent = self.values.get("clock") or {}
        boot = sysinfo.clock_shares({}, now)
        lines = [f"{'MHz':>6} {'last interval':>14} {'since start':>12}"]
        for mhz in sorted(now, reverse=True):
            lines.append(
                f"{mhz:>6} {recent.get(mhz, 0):12.1f} % {boot.get(mhz, 0):10.1f} %"
            )
        avg = sysinfo.average_clock(recent)
        if avg:
            lines.append("")
            lines.append(f"Average last interval: {avg:.0f} MHz")
        return "\n".join(lines)

    async def get_uptime(self, hash, params):
        seconds = (self.current or {}).get("uptime")
        if seconds is None:
            return "unknown"
        return duration_text(seconds)

    def get_hardware(self, hash, params):
        values = hardware_readings(self.hardware or {})
        if not values:
            return "No measurement yet, try again in a minute."
        labels = {
            "hardware": "Model",
            "hardware_cpu": "CPU",
            "hardware_ram": "Memory",
            "os": "System",
            "kernel": "Kernel",
        }
        return "\n".join(
            f"{label + ':':<8} {values[name]}"
            for name, label in labels.items()
            if name in values
        )
