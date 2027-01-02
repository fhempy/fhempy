"""Reads the values of the system fhempy runs on straight from /proc and
/sys: no command is started and FHEM isn't copied (FHEM's SYSMON forks the
whole FHEM process for every query). Pure functions with a root directory
so the tests can use a fake /proc and /sys. Blocking file reads: the module
calls collect() in a thread.
"""

import os
import re
import struct
import time

KB = 1024
MB = 1024 * 1024
# Raspberry Pi firmware: bits of get_throttled (vcgencmd get_throttled)
THROTTLED_FILE = "sys/devices/platform/soc/soc:firmware/get_throttled"
UNDERVOLTAGE_NOW = 0x1
CAPPED_NOW = 0x2
THROTTLED_NOW = 0x4
SOFT_LIMIT_NOW = 0x8
UNDERVOLTAGE_BOOT = 0x10000
THROTTLED_BOOT = 0x20000 | 0x40000 | 0x80000
# thermal zones which measure the CPU (first found wins), else zone 0
CPU_ZONE_TYPES = ("cpu-thermal", "cpu_thermal", "x86_pkg_temp", "soc_thermal")
# Raspberry Pi revision code: bit 23 = new style, bits 20-22 = memory size
REVISION_NEW = 1 << 23
REVISION_MEMORY = [256 * MB, 512 * MB] + [(1 << n) * 1024 * MB for n in range(5)]
# ARM only tells a number for its cores (CPU part in /proc/cpuinfo)
ARM_IMPLEMENTER = 0x41
ARM_CORES = {
    0xB76: "ARM1176",
    0xC07: "Cortex-A7",
    0xC08: "Cortex-A8",
    0xC09: "Cortex-A9",
    0xC0F: "Cortex-A15",
    0xD03: "Cortex-A53",
    0xD04: "Cortex-A35",
    0xD05: "Cortex-A55",
    0xD07: "Cortex-A57",
    0xD08: "Cortex-A72",
    0xD09: "Cortex-A73",
    0xD0A: "Cortex-A75",
    0xD0B: "Cortex-A76",
    0xD0C: "Neoverse-N1",
    0xD0D: "Cortex-A77",
    0xD41: "Cortex-A78",
}
# what mainboards without a real name write into their DMI fields
DMI_PLACEHOLDERS = {
    "",
    "default string",
    "none",
    "not applicable",
    "not specified",
    "o.e.m.",
    "oem",
    "system manufacturer",
    "system product name",
    "system version",
    "to be filled by o.e.m.",
    "unknown",
}


def _path(root, rel):
    return os.path.join(root, rel)


def read_text(root, rel):
    try:
        with open(_path(root, rel), encoding="utf-8", errors="replace") as file:
            return file.read()
    except OSError:
        return None


def read_int(root, rel):
    text = read_text(root, rel)
    try:
        return int(text.strip())
    except (AttributeError, ValueError):
        return None


def cpu_times(root):
    """{"cpu": [user, nice, system, idle, iowait, irq, softirq], "cpu0": ...}
    from /proc/stat in clock ticks"""
    result = {}
    for line in (read_text(root, "proc/stat") or "").splitlines():
        if not line.startswith("cpu"):
            continue
        parts = line.split()
        try:
            result[parts[0]] = [int(v) for v in parts[1:8]]
        except ValueError:
            continue
    return result


def boot_time(root):
    """epoch seconds of the system start (btime in /proc/stat) or None"""
    for line in (read_text(root, "proc/stat") or "").splitlines():
        if line.startswith("btime "):
            try:
                return int(line.split()[1])
            except (IndexError, ValueError):
                return None
    return None


def cpu_percent(before, after):
    """[user, nice, sys, idle, iowait, irq, softirq] in percent between two
    cpu_times() rows, None without a difference"""
    if not before or not after or len(before) != len(after):
        return None
    diff = [max(0, a - b) for a, b in zip(after, before)]
    total = sum(diff)
    if total <= 0:
        return None
    return [100.0 * d / total for d in diff]


def busy(percents):
    """CPU busy in percent: everything but idle and iowait"""
    if not percents:
        return None
    return 100.0 - percents[3] - percents[4]


def core_count(root):
    return len([k for k in cpu_times(root) if k != "cpu"])


def loadavg(root):
    parts = (read_text(root, "proc/loadavg") or "").split()
    if len(parts) < 3:
        return None
    try:
        return tuple(float(p) for p in parts[:3])
    except ValueError:
        return None


def uptime(root):
    parts = (read_text(root, "proc/uptime") or "").split()
    try:
        return float(parts[0])
    except (IndexError, ValueError):
        return None


def meminfo(root):
    """{"MemTotal": bytes, ...} from /proc/meminfo"""
    result = {}
    for line in (read_text(root, "proc/meminfo") or "").splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if not parts:
            continue
        try:
            value = int(parts[0])
        except ValueError:
            continue
        result[key.strip()] = value * KB if len(parts) > 1 else value
    return result


def memory(root):
    """{"ram": (total, used, free), "swap": (total, used, free)} in bytes;
    used RAM without buffers and cache (MemAvailable)"""
    info = meminfo(root)
    result = {}
    total = info.get("MemTotal")
    if total:
        available = info.get("MemAvailable")
        if available is None:
            available = (
                info.get("MemFree", 0) + info.get("Buffers", 0) + info.get("Cached", 0)
            )
        result["ram"] = (total, max(0, total - available), available)
    swap_total = info.get("SwapTotal")
    if swap_total:
        free = info.get("SwapFree", 0)
        result["swap"] = (swap_total, max(0, swap_total - free), free)
    return result


def cpu_temperature(root):
    """°C of the CPU or None"""
    base = "sys/class/thermal"
    try:
        zones = sorted(
            z for z in os.listdir(_path(root, base)) if z.startswith("thermal_zone")
        )
    except OSError:
        return None
    chosen = None
    for zone in zones:
        kind = (read_text(root, f"{base}/{zone}/type") or "").strip()
        if kind in CPU_ZONE_TYPES:
            chosen = zone
            break
    for zone in ([chosen] if chosen else []) + zones:
        value = read_int(root, f"{base}/{zone}/temp")
        if value is not None:
            # millidegrees (some old kernels: degrees)
            return value / 1000.0 if abs(value) > 200 else float(value)
    return None


def cpu_frequency(root):
    """current clock of cpu0 in MHz or None"""
    for name in ("scaling_cur_freq", "cpuinfo_cur_freq"):
        value = read_int(root, f"sys/devices/system/cpu/cpu0/cpufreq/{name}")
        if value:
            return value // 1000
    return None


def cpufreq_policies(root):
    """cpufreq directories, one for each group of cores with the same clock"""
    base = "sys/devices/system/cpu/cpufreq"
    try:
        names = sorted(os.listdir(_path(root, base)))
    except OSError:
        return []
    return [f"{base}/{n}" for n in names if n.startswith("policy")]


def time_in_state(root):
    """{MHz: time in 10 ms} of the first cpufreq policy since boot, {} if
    the kernel doesn't count it (cpufreq stats)"""
    paths = [f"{p}/stats/time_in_state" for p in cpufreq_policies(root)]
    paths.append("sys/devices/system/cpu/cpu0/cpufreq/stats/time_in_state")
    for rel in paths:
        text = read_text(root, rel)
        if not text:
            continue
        result = {}
        for line in text.splitlines():
            parts = line.split()
            if len(parts) != 2:
                continue
            try:
                result[int(parts[0]) // 1000] = int(parts[1])
            except ValueError:
                continue
        if result:
            return result
    return {}


def clock_shares(before, after):
    """{MHz: percent of the time} between two time_in_state() results"""
    if not after:
        return {}
    diff = {mhz: max(0, t - (before or {}).get(mhz, 0)) for mhz, t in after.items()}
    total = sum(diff.values())
    if total <= 0:
        return {}
    return {mhz: 100.0 * t / total for mhz, t in diff.items()}


def average_clock(shares):
    if not shares:
        return None
    return sum(mhz * share for mhz, share in shares.items()) / 100.0


def throttling(root):
    """{"undervoltage", "throttled", "undervoltage_boot", "throttled_boot"}
    as bools, None if the system doesn't tell (not a Raspberry Pi)"""
    text = read_text(root, THROTTLED_FILE)
    if text is not None:
        try:
            bits = int(text.strip(), 16)
        except ValueError:
            bits = None
        if bits is not None:
            return {
                "undervoltage": bool(bits & UNDERVOLTAGE_NOW),
                "throttled": bool(bits & (CAPPED_NOW | THROTTLED_NOW | SOFT_LIMIT_NOW)),
                "undervoltage_boot": bool(bits & UNDERVOLTAGE_BOOT),
                "throttled_boot": bool(bits & THROTTLED_BOOT),
            }
    # newer Raspberry Pi kernels: hwmon rpi_volt with an alarm file
    base = "sys/class/hwmon"
    try:
        names = sorted(os.listdir(_path(root, base)))
    except OSError:
        return None
    for name in names:
        if (read_text(root, f"{base}/{name}/name") or "").strip() == "rpi_volt":
            alarm = read_int(root, f"{base}/{name}/in0_lcrit_alarm")
            if alarm is None:
                return None
            return {"undervoltage": alarm == 1}
    return None


def mount_points(root):
    """set of all mount points, None if the kernel doesn't tell"""
    lines = (read_text(root, "proc/self/mounts") or "").splitlines()
    points = set()
    for line in lines:
        parts = line.split()
        if len(parts) > 1:
            # blanks in paths are written as octal codes
            path = parts[1].replace("\\040", " ").replace("\\011", "\t")
            points.add(path)
    return points or None


def find_mount(path, points):
    """mount point to measure for path or None: a directory which isn't
    mounted (USB stick not plugged in) would show the values of the file
    system around it. Newer Raspberry Pi OS mounts the boot partition at
    /boot/firmware, /boot is a normal directory of / there."""
    path = path.rstrip("/") or "/"
    if points is None:
        return path
    for candidate in (path, os.path.realpath(path)):
        if candidate in points:
            return candidate
    if path == "/boot" and "/boot/firmware" in points:
        return "/boot/firmware"
    return None


def filesystem(path):
    """(total, used, available) bytes of the file system mounted at path,
    like df (used + available < total because of reserved blocks)"""
    try:
        st = os.statvfs(path)
    except OSError:
        return None
    total = st.f_blocks * st.f_frsize
    if total <= 0:
        return None
    free = st.f_bfree * st.f_frsize
    return total, total - free, st.f_bavail * st.f_frsize


def network(root, interface):
    """(rx bytes, tx bytes, speed Mbit/s or None) or None if the interface
    doesn't exist"""
    base = f"sys/class/net/{interface}"
    rx = read_int(root, f"{base}/statistics/rx_bytes")
    tx = read_int(root, f"{base}/statistics/tx_bytes")
    if rx is None or tx is None:
        return None
    speed = read_int(root, f"{base}/speed")
    return rx, tx, speed if speed and speed > 0 else None


def network_interfaces(root):
    """names of real network interfaces (no lo, bridges, tunnels, docker)"""
    base = "sys/class/net"
    try:
        names = sorted(os.listdir(_path(root, base)))
    except OSError:
        return []
    return [
        n
        for n in names
        if n != "lo" and os.path.exists(_path(root, f"{base}/{n}/device"))
    ]


def process_name(comm, cmdline):
    """readable name of a process: FHEM and fhempy by their command line"""
    args = cmdline.split("\0")
    joined = " ".join(args)
    if "fhem.pl" in joined:
        return "FHEM"
    if "fhempy" in joined:
        return "fhempy"
    # kernel workers carry their job in the name (kworker/0:1-events)
    if comm.startswith("kworker/"):
        return "kworker"
    return comm


def processes(root):
    """{pid: (name, cpu ticks, rss bytes)} of all processes"""
    page = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096
    result = {}
    try:
        pids = [p for p in os.listdir(_path(root, "proc")) if p.isdigit()]
    except OSError:
        return result
    for pid in pids:
        stat = read_text(root, f"proc/{pid}/stat")
        if not stat:
            continue
        start, end = stat.find("("), stat.rfind(")")
        if start < 0 or end < 0:
            continue
        comm = stat[start + 1 : end]
        fields = stat[end + 2 :].split()
        try:
            ticks = int(fields[11]) + int(fields[12])
            rss = int(fields[21]) * page
        except (IndexError, ValueError):
            continue
        cmdline = ""
        if comm in ("perl", "python", "python3") or comm.startswith("python"):
            cmdline = read_text(root, f"proc/{pid}/cmdline") or ""
        result[int(pid)] = (process_name(comm, cmdline), ticks, rss)
    return result


def process_memory(root, pid):
    """bytes of RAM, memory shared with other processes in parts (PSS). The
    kernel tells it only for processes of the same user, else everything the
    process uses (RSS)."""
    for name, key in (("smaps_rollup", "Pss:"), ("status", "VmRSS:")):
        for line in (read_text(root, f"proc/{pid}/{name}") or "").splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[0] == key and parts[1].isdigit():
                return int(parts[1]) * KB
    return 0


def process_usage(before, after, seconds, ticks_per_second):
    """[(name, percent of one core, rss bytes)] grouped by name, highest
    first; processes which started in between count from their start"""
    if not after or seconds <= 0:
        return []
    groups = {}
    for pid, (name, ticks, rss) in after.items():
        old = (before or {}).get(pid)
        used = ticks - old[1] if old and old[0] == name else ticks if before else 0
        percent, memory = groups.get(name, (0.0, 0))
        groups[name] = (
            percent + 100.0 * max(0, used) / ticks_per_second / seconds,
            memory + rss,
        )
    rows = [(name, p, m) for name, (p, m) in groups.items()]
    rows.sort(key=lambda r: (-r[1], -r[2], r[0]))
    return rows


def ticks_per_second():
    try:
        return os.sysconf("SC_CLK_TCK")
    except (AttributeError, ValueError, OSError):
        return 100


def _hex(value):
    try:
        return int(value, 16)
    except ValueError:
        return None


def cpuinfo(root):
    """([{key: value}] of each core, {key: value} of the whole board) from
    /proc/cpuinfo; the board lines (Revision, Model) are at the end"""
    cores, board = [], {}
    for line in (read_text(root, "proc/cpuinfo") or "").splitlines():
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if key == "processor":
            cores.append({})
        elif key in ("Revision", "Model"):
            board[key] = value
        elif key and cores:
            cores[-1][key] = value
    return cores, board


def core_name(core):
    """readable name of a core, "" if unknown"""
    if _hex(core.get("CPU implementer", "")) == ARM_IMPLEMENTER:
        name = ARM_CORES.get(_hex(core.get("CPU part", "")))
        if name:
            return name
    name = re.sub(r"\((R|TM)\)", "", core.get("model name", ""), flags=re.IGNORECASE)
    # the clock in the name of Intel CPUs isn't the highest one
    name = name.partition("@")[0].strip().removesuffix("CPU")
    return " ".join(name.split())


def cpu_names(cores):
    """[(name, number of cores)], more than one for big and small cores"""
    counts = {}
    for core in cores:
        name = core_name(core)
        counts[name] = counts.get(name, 0) + 1
    return list(counts.items())


def dmi(root, field):
    value = " ".join((read_text(root, f"sys/class/dmi/id/{field}") or "").split())
    return "" if value.lower() in DMI_PLACEHOLDERS else value


def model(root, board):
    """like Raspberry Pi 4 Model B Rev 1.4, for a PC manufacturer and type,
    None if the system doesn't tell"""
    for rel in ("proc/device-tree/model", "sys/firmware/devicetree/base/model"):
        name = (read_text(root, rel) or "").strip("\0 \n")
        if name:
            return name
    if board.get("Model"):
        return board["Model"]
    for vendor_field, name_field in (
        ("sys_vendor", "product_name"),
        ("board_vendor", "board_name"),
    ):
        vendor, name = dmi(root, vendor_field), dmi(root, name_field)
        if vendor.upper() == "LENOVO" and vendor_field == "sys_vendor":
            # the name is only an order number there
            name = dmi(root, "product_version") or name
        if name:
            known = name.lower().startswith(vendor.lower())
            return name if known else f"{vendor} {name}"
    return None


def installed_memory(root, board):
    """bytes: installed size on a Raspberry Pi (its revision code tells),
    else what the kernel can use, which is a bit less"""
    revision = _hex(board.get("Revision", ""))
    if revision is not None and revision & REVISION_NEW:
        size = (revision >> 20) & 7
        if size < len(REVISION_MEMORY):
            return REVISION_MEMORY[size]
    return meminfo(root).get("MemTotal")


def os_name(root):
    """e.g. "Debian GNU/Linux 13 (trixie)" or None"""
    for rel in ("etc/os-release", "usr/lib/os-release"):
        for line in (read_text(root, rel) or "").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.partition("=")[2].strip().strip("\"'") or None
    return None


def hardware(root="/"):
    """what the computer is; doesn't change while it runs. No serial number
    and no MAC address: people post this in forums."""
    cores, board = cpuinfo(root)
    clocks = [read_int(root, f"{p}/cpuinfo_max_freq") for p in cpufreq_policies(root)]
    return {
        "model": model(root, board),
        "cpus": cpu_names(cores),
        "max_mhz": max((c for c in clocks if c), default=0) // 1000 or None,
        "machine": os.uname().machine,
        # a 64 bit kernel often runs with a 32 bit system on a Raspberry Pi
        "bits": struct.calcsize("P") * 8,
        "memory": installed_memory(root, board),
        "os": os_name(root),
        "kernel": (read_text(root, "proc/sys/kernel/osrelease") or "").strip() or None,
    }


def collect(root="/", filesystems=(), interfaces=(), with_processes=True):
    """one snapshot of everything (blocking, a few ms)"""
    points = mount_points(root)
    mounts = {name: find_mount(path, points) for name, path in filesystems}
    snapshot = {
        "time": time.monotonic(),
        "cpu": cpu_times(root),
        "load": loadavg(root),
        "uptime": uptime(root),
        "boot": boot_time(root),
        "memory": memory(root),
        "temp": cpu_temperature(root),
        "freq": cpu_frequency(root),
        "clock": time_in_state(root),
        "throttling": throttling(root),
        "mounts": mounts,
        "filesystems": {n: filesystem(m) if m else None for n, m in mounts.items()},
        "network": {name: network(root, dev) for name, dev in interfaces},
    }
    if with_processes:
        snapshot["processes"] = processes(root)
    return snapshot
