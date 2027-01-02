import asyncio
import logging
import os
import subprocess
import sys
import time
import types

import pytest
from tests.utils import mock_fhem

from fhempy.lib.core import child_process, workers
from fhempy.lib.system_monitor import memory_report, ram, sysinfo
from fhempy.lib.system_monitor import system_monitor as mod

logger = logging.getLogger(__name__)

NAME = "sysmon"
MB = 1024 * 1024


class FakeSystem:
    """a fake / with proc and sys like on a Raspberry Pi"""

    def __init__(self, root):
        self.root = root
        self.write("proc/loadavg", "0.52 0.40 0.30 1/200 1234\n")
        self.write("proc/uptime", "93784.12 300000.00\n")
        self.meminfo(used_mb=1000)
        self.stat(user=1000, idle=9000)
        self.write("sys/class/thermal/thermal_zone0/type", "cpu-thermal\n")
        self.temp(52.3)
        self.write("sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq", "1800000\n")
        self.clock({600: 1000, 1800: 100})
        self.throttled("0x0")
        self.write("sys/class/net/eth0/statistics/rx_bytes", str(100 * MB))
        self.write("sys/class/net/eth0/statistics/tx_bytes", str(20 * MB))
        self.write("sys/class/net/eth0/speed", "1000")
        self.process(100, "perl", 1000, "perl\0fhem.pl\0fhem.cfg")
        self.process(200, "python3", 500, "python3\0-m\0fhempy.lib.fhem_pythonbinding")
        self.process(300, "kworker/0:1-events", 10)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def meminfo(self, used_mb, total_mb=4000):
        available = (total_mb - used_mb) * 1024
        self.write(
            "proc/meminfo",
            f"MemTotal: {total_mb * 1024} kB\nMemFree: 100 kB\n"
            f"MemAvailable: {available} kB\nSwapTotal: {1024 * 100} kB\n"
            f"SwapFree: {1024 * 75} kB\n",
        )

    def stat(self, user, idle):
        self.write(
            "proc/stat",
            f"cpu  {user} 0 0 {idle} 0 0 0 0 0 0\n"
            f"cpu0 {user} 0 0 {idle} 0 0 0 0 0 0\n"
            f"cpu1 0 0 0 0 0 0 0 0 0 0\nbtime 1766000000\n",
        )

    def temp(self, celsius):
        self.write("sys/class/thermal/thermal_zone0/temp", f"{int(celsius * 1000)}\n")

    def clock(self, ticks):
        lines = "".join(f"{mhz * 1000} {t}\n" for mhz, t in ticks.items())
        self.write("sys/devices/system/cpu/cpufreq/policy0/stats/time_in_state", lines)

    def throttled(self, value):
        self.write("sys/devices/platform/soc/soc:firmware/get_throttled", value + "\n")

    def process(self, pid, comm, ticks, cmdline="", parent=1):
        fields = (
            ["S", str(parent)] + ["0"] * 9 + [str(ticks), "0"] + ["0"] * 8 + ["1000"]
        )
        self.write(f"proc/{pid}/stat", f"{pid} ({comm}) " + " ".join(fields) + "\n")
        self.write(f"proc/{pid}/cmdline", cmdline)

    def ram(self, pid, pss_mb):
        self.write(
            f"proc/{pid}/smaps_rollup",
            f"0-1 ---p 0 00:00 0 [rollup]\nRss: {900 * 1024} kB\n"
            f"Pss: {int(pss_mb * 1024)} kB\nPss_Dirty: 1 kB\n",
        )


@pytest.fixture
def system(tmp_path):
    return FakeSystem(tmp_path)


def test_sysinfo_reads_proc_and_sys(system):
    root = str(system.root)
    assert sysinfo.loadavg(root) == (0.52, 0.40, 0.30)
    assert sysinfo.boot_time(root) == 1766000000
    assert sysinfo.cpu_temperature(root) == pytest.approx(52.3)
    assert sysinfo.cpu_frequency(root) == 1800
    assert sysinfo.time_in_state(root) == {600: 1000, 1800: 100}
    total, used, free = sysinfo.memory(root)["ram"]
    assert total == 4000 * MB and used == 1000 * MB
    assert sysinfo.memory(root)["swap"][1] == 25 * MB
    assert sysinfo.throttling(root) == {
        "undervoltage": False,
        "throttled": False,
        "undervoltage_boot": False,
        "throttled_boot": False,
    }
    system.throttled("0x50005")
    state = sysinfo.throttling(root)
    assert state["undervoltage"] and state["throttled"] and state["undervoltage_boot"]
    assert sysinfo.network(root, "eth0") == (100 * MB, 20 * MB, 1000)
    assert sysinfo.network(root, "wlan0") is None
    names = {name for name, _, _ in sysinfo.processes(root).values()}
    assert names == {"FHEM", "fhempy", "kworker"}


def test_hwmon_undervoltage(tmp_path):
    (tmp_path / "sys/class/hwmon/hwmon1").mkdir(parents=True)
    (tmp_path / "sys/class/hwmon/hwmon1/name").write_text("rpi_volt\n")
    (tmp_path / "sys/class/hwmon/hwmon1/in0_lcrit_alarm").write_text("1\n")
    assert sysinfo.throttling(str(tmp_path)) == {"undervoltage": True}
    assert sysinfo.throttling(str(tmp_path / "nothing")) is None


def test_shares_and_usage():
    shares = sysinfo.clock_shares({600: 1000, 1800: 100}, {600: 1300, 1800: 200})
    assert shares == {600: 75.0, 1800: 25.0}
    assert sysinfo.average_clock(shares) == 900
    before = {1: ("FHEM", 100, 0), 2: ("fhempy", 50, 0)}
    after = {1: ("FHEM", 160, 10), 2: ("fhempy", 60, 5), 3: ("new", 20, 1)}
    rows = sysinfo.process_usage(before, after, 2.0, 100)
    assert rows[0] == ("FHEM", 30.0, 10)
    assert ("new", 10.0, 1) in rows and ("fhempy", 5.0, 5) in rows


def test_parse_attributes():
    assert mod.parse_filesystems("fs_root:/:Root,/boot, /media/usb1") == [
        ("fs_root", "/"),
        ("fs_boot", "/boot"),
        ("fs_media_usb1", "/media/usb1"),
    ]
    assert mod.parse_interfaces("ethernet:eth0:Ethernet,wlan0") == [
        ("ethernet", "eth0"),
        ("wlan0", "wlan0"),
    ]
    assert mod.filesystem_text((1000 * MB, 250 * MB, 700 * MB), "/") == (
        "Total: 1000 MB, Used: 250 MB, 27 %, Available: 700 MB at /"
    )


@pytest.fixture
def setup(mocker, system):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = {"filesystems": "fs_root:/"}
    mock_fhem.attributes["global"] = {"language": "DE"}

    async def no_loop(self):
        return None

    mocker.patch.object(mod.system_monitor, "measure_loop", no_loop)
    published = []

    async def publish(hash, key, title, message="", **fields):
        published.append(("publish", key, title))

    async def withdraw(hash, key):
        published.append(("withdraw", key))

    mocker.patch("fhempy.lib.core.notify.publish", publish)
    mocker.patch("fhempy.lib.core.notify.withdraw", withdraw)
    system.published = published
    disk = {"value": (10000 * MB, 5000 * MB, 5000 * MB)}
    mocker.patch.object(sysinfo, "filesystem", lambda path: disk["value"])
    system.disk = disk
    yield system
    mock_fhem.attributes.pop(NAME, None)


async def define(system):
    device = mod.system_monitor(logger)
    await device.Define(
        {"NAME": NAME, "FHEMPYTYPE": "system_monitor"},
        [NAME, "fhempy", "system_monitor"],
        {},
    )
    device.root = str(system.root)
    device.current = device.collect()
    return device


async def step(device, seconds=60):
    device.previous = device.current
    device.current = device.collect()
    device.current["time"] = device.previous["time"] + seconds
    await device.report()
    return dict(mock_fhem.readings.get(NAME, {}))


@pytest.mark.asyncio
async def test_readings_like_sysmon(setup):
    system = setup
    device = await define(system)
    # 60 s: cpu0 busy 1500 of 6000 ticks (2 cores), clock 3/4 at 600 MHz
    system.stat(user=2500, idle=13500)
    system.clock({600: 1000 + 4500, 1800: 100 + 1500})
    system.process(100, "perl", 1000 + 1200, "perl\0fhem.pl")
    system.process(200, "python3", 500 + 300, "python3\0-m\0fhempy")
    readings = await step(device)
    assert readings["cpu_percent"] == "25"
    assert readings["stat_cpu_percent"].split()[0] == "25.00"
    assert readings["cpu_temp"] == "52.3"
    assert readings["cpu_freq"] == "900"
    assert readings["cpu_freq_max_percent"] == "25"
    assert readings["loadavg"] == "0.52 0.40 0.30"
    assert readings["ram"] == (
        "Total: 4000.00 MB, Used: 1000.00 MB, 25.00 %, Free: 3000.00 MB"
    )
    assert readings["ram_used_percent"] == "25"
    assert readings["swap"].startswith("Total: 100.00 MB, Used: 25.00 MB,  25.00 %")
    assert readings["fs_root"] == (
        "Total: 10000 MB, Used: 5000 MB, 50 %, Available: 5000 MB at /"
    )
    assert readings["fhem_cpu"] == "20" and readings["fhempy_cpu"] == "5"
    assert readings["top_cpu"] == "FHEM 20 %, fhempy 5 %"
    assert readings["undervoltage"] == "no"
    assert readings["cpu_core_count"] == "2"
    assert readings["starttime"] == "1766000000"
    assert readings["warnings"] == "none"
    assert readings["state"] == "CPU 25 %, 52.3 °C, 900 MHz"
    assert "eth0" not in readings


def advance(device, seconds=60):
    device.previous = device.current
    device.current = device.collect()
    device.current["time"] = device.previous["time"] + seconds
    return device.readings()


@pytest.mark.asyncio
async def test_small_changes_cause_no_events(setup):
    system = setup
    device = await define(system)
    system.stat(user=2500, idle=13500)
    await step(device)
    # a bit warmer, a bit more load and memory: nothing worth an event
    system.temp(52.6)
    system.stat(user=2500 + 1560, idle=13500 + 4440)
    system.meminfo(used_mb=1010)
    out = advance(device)
    assert "cpu_temp" not in out and "cpu_percent" not in out and "ram" not in out
    system.temp(55.0)
    out = advance(device)
    assert out["cpu_temp"] == "55.0"


@pytest.mark.asyncio
async def test_warnings(setup):
    system = setup
    device = await define(system)
    system.temp(81.0)
    system.throttled("0x50005")
    system.disk["value"] = (10000 * MB, 9500 * MB, 300 * MB)
    readings = await step(device)
    assert "81 °C" in readings["warnings"]
    assert "Unterspannung" in readings["warnings"]
    assert "fs_root" in readings["warnings"]
    assert readings["undervoltage"] == "yes" and readings["throttled"] == "yes"
    keys = {p[1] for p in system.published if p[0] == "publish"}
    assert keys == {"temp", "undervoltage", "fs:fs_root"}
    assert "⚠" in readings["state"]
    # cooler, but within the hysteresis: still warned, no new notification
    system.temp(72.0)
    system.throttled("0x50000")
    count = len(system.published)
    readings = await step(device)
    assert "°C" in readings["warnings"] and "Unterspannung" not in readings["warnings"]
    assert system.published[count:] == [("withdraw", "undervoltage")]
    system.temp(60.0)
    system.disk["value"] = (10000 * MB, 5000 * MB, 5000 * MB)
    readings = await step(device)
    assert readings["warnings"] == "none"


@pytest.mark.asyncio
async def test_gets(setup):
    system = setup
    device = await define(system)
    system.clock({600: 1000 + 4500, 1800: 100 + 1500})
    system.process(100, "perl", 1000 + 1200, "perl\0fhem.pl")
    await step(device)
    processes = await device.get_processes(device.hash, {})
    assert processes.splitlines()[1].startswith("FHEM")
    clock = await device.get_clock(device.hash, {})
    assert "1800" in clock and "25.0 %" in clock and "900 MHz" in clock
    assert await device.get_uptime(device.hash, {}) == "1 days, 02 hours, 03 minutes"


@pytest.mark.asyncio
async def test_network_when_asked(setup):
    system = setup
    mock_fhem.attributes[NAME]["network-interfaces"] = "ethernet:eth0"
    device = await define(system)
    system.write("sys/class/net/eth0/statistics/rx_bytes", str(110 * MB))
    readings = await step(device)
    assert readings["ethernet"] == "RX: 110.00 MB, TX: 20.00 MB, Total: 130.00 MB"
    assert readings["ethernet_diff"] == "RX: 10.00 MB, TX: 0.00 MB, Total: 10.00 MB"
    assert readings["ethernet_speed"] == "1000"


def test_find_mount(system):
    system.write(
        "proc/self/mounts",
        "/dev/a / ext4 rw 0 0\n/dev/b /boot/firmware vfat rw 0 0\n"
        "/dev/c /media/my\\040stick vfat rw 0 0\n",
    )
    points = sysinfo.mount_points(str(system.root))
    assert points == {"/", "/boot/firmware", "/media/my stick"}
    assert sysinfo.find_mount("/", points) == "/"
    assert sysinfo.find_mount("/boot", points) == "/boot/firmware"
    assert sysinfo.find_mount("/boot", points | {"/boot"}) == "/boot"
    # not mounted: not the values of the file system around it
    assert sysinfo.find_mount("/media/usb1", points) is None
    assert sysinfo.find_mount("/media/usb1", None) == "/media/usb1"


@pytest.mark.asyncio
async def test_boot_partition_and_missing_stick(setup):
    system = setup
    mock_fhem.attributes[NAME]["filesystems"] = "fs_boot:/boot,fs_usb:/media/usb1"
    system.write(
        "proc/self/mounts",
        "/dev/a / ext4 rw 0 0\n/dev/b /boot/firmware vfat rw 0 0\n",
    )
    device = await define(system)
    readings = await step(device)
    assert readings["fs_boot"].endswith("at /boot/firmware")
    assert readings["fs_usb"].endswith("at /media/usb1 (not available)")


@pytest.mark.asyncio
async def test_no_averages_over_a_short_time(setup, mocker):
    system = setup
    device = await define(system)
    clock = {"now": 1000.0}
    collect = device.collect

    def collect_at():
        return dict(collect(), time=clock["now"])

    mocker.patch.object(device, "collect", collect_at)
    averages = {"cpu_percent", "cpu_freq", "fhempy_cpu", "top_cpu"}

    def readings():
        return mock_fhem.readings.get(NAME, {})

    assert await device.measure() == mod.MIN_WINDOW
    assert readings()["cpu_temp"] == "52.3" and not averages & set(readings())
    # an attribute was set 2 s later, fhempy is busy with that
    clock["now"] += 2
    system.stat(user=1200, idle=9000)
    system.process(200, "python3", 700, "python3\0-m\0fhempy")
    assert await device.measure() == mod.MIN_WINDOW - 2
    assert not averages & set(readings())
    # the average is over the whole time since the first measurement
    clock["now"] += 18
    system.stat(user=1200, idle=9600)
    system.clock({600: 2500, 1800: 600})
    assert await device.measure() == 60
    assert readings()["cpu_percent"] == "25"
    assert readings()["cpu_freq"] == "900"
    assert readings()["fhempy_cpu"] == "10"
    # after that the normal interval
    clock["now"] += 60
    system.process(200, "python3", 880, "python3\0-m\0fhempy")
    assert await device.measure() == 60
    assert readings()["fhempy_cpu"] == "3"


PI4_CORE = "processor\t: {n}\nCPU implementer\t: 0x41\nCPU part\t: {part}\n\n"


def raspberry(system):
    system.write("proc/device-tree/model", "Raspberry Pi 4 Model B Rev 1.4\0")
    system.write(
        "proc/cpuinfo",
        "".join(PI4_CORE.format(n=n, part="0xd08") for n in range(4))
        + "Revision\t: c03114\nSerial\t\t: 10000000abcdef01\n"
        "Model\t\t: Raspberry Pi 4 Model B Rev 1.4\n",
    )
    system.write("sys/devices/system/cpu/cpufreq/policy0/cpuinfo_max_freq", "1800000\n")
    system.write("etc/os-release", 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\n')
    system.write("proc/sys/kernel/osrelease", "6.12.47+rpt-rpi-v8\n")


def machine(info, name, bits):
    return dict(info, machine=name, bits=bits)


def test_hardware_of_a_raspberry(system):
    raspberry(system)
    info = machine(sysinfo.hardware(str(system.root)), "aarch64", 64)
    # 4 GB from the revision code, the kernel only sees 4000 MB
    assert mod.hardware_readings(info) == {
        "hardware": "Raspberry Pi 4 Model B Rev 1.4",
        "hardware_cpu": "4 x Cortex-A72, max. 1800 MHz, 64 bit (aarch64)",
        "hardware_ram": "4 GB",
        "os": "Debian GNU/Linux 13 (trixie)",
        "kernel": "6.12.47+rpt-rpi-v8",
    }
    text = mod.cpu_text(machine(info, "aarch64", 32))
    assert text.endswith("32 bit system, 64 bit kernel (aarch64)")
    assert mod.cpu_text(machine(info, "armv7l", 32)).endswith("32 bit (armv7l)")


def test_hardware_of_a_pc(system):
    system.write("sys/class/dmi/id/sys_vendor", "Intel(R) Client Systems\n")
    system.write("sys/class/dmi/id/product_name", "NUC8i3BEH\n")
    system.write(
        "proc/cpuinfo",
        "processor\t: 0\nmodel name\t: Intel(R) Core(TM) i3-8109U CPU @ 3.00GHz\n\n"
        "processor\t: 1\nmodel name\t: Intel(R) Core(TM) i3-8109U CPU @ 3.00GHz\n",
    )
    info = machine(sysinfo.hardware(str(system.root)), "x86_64", 64)
    readings = mod.hardware_readings(info)
    assert readings == {
        "hardware": "Intel(R) Client Systems NUC8i3BEH",
        "hardware_cpu": "2 x Intel Core i3-8109U, 64 bit (x86_64)",
        "hardware_ram": "3.9 GB",
    }
    # names nobody filled in: the mainboard instead
    system.write("sys/class/dmi/id/sys_vendor", "To Be Filled By O.E.M.\n")
    system.write("sys/class/dmi/id/product_name", "To Be Filled By O.E.M.\n")
    root = str(system.root)
    assert sysinfo.model(root, {}) is None
    system.write("sys/class/dmi/id/board_vendor", "ASRock\n")
    system.write("sys/class/dmi/id/board_name", "J5040-ITX\n")
    assert sysinfo.model(root, {}) == "ASRock J5040-ITX"
    system.write("sys/class/dmi/id/sys_vendor", "LENOVO\n")
    system.write("sys/class/dmi/id/product_name", "10MQS02A00\n")
    system.write("sys/class/dmi/id/product_version", "ThinkCentre M710q\n")
    assert sysinfo.model(root, {}) == "LENOVO ThinkCentre M710q"


def test_big_and_small_cores(system):
    parts = ["0xd05"] * 4 + ["0xd0b"] * 4
    system.write(
        "proc/cpuinfo",
        "".join(PI4_CORE.format(n=n, part=p) for n, p in enumerate(parts)),
    )
    for policy, khz in (("policy0", 1800000), ("policy4", 2400000)):
        system.write(
            f"sys/devices/system/cpu/cpufreq/{policy}/cpuinfo_max_freq", str(khz)
        )
    info = machine(sysinfo.hardware(str(system.root)), "aarch64", 64)
    assert mod.cpu_text(info) == (
        "4 x Cortex-A55 + 4 x Cortex-A76, max. 2400 MHz, 64 bit (aarch64)"
    )


@pytest.mark.asyncio
async def test_hardware_is_read_and_written_once(setup, mocker):
    system = setup
    raspberry(system)
    device = await define(system)
    readings = await step(device)
    assert readings["hardware"] == "Raspberry Pi 4 Model B Rev 1.4"
    assert readings["hardware_ram"] == "4 GB"
    answer = device.get_hardware(device.hash, {})
    assert answer.splitlines()[0] == "Model:   Raspberry Pi 4 Model B Rev 1.4"
    assert "abcdef01" not in answer + str(readings)
    again = mocker.patch.object(sysinfo, "hardware")
    assert "hardware" not in advance(device)
    again.assert_not_called()


def test_process_memory(system):
    root = str(system.root)
    assert sysinfo.process_memory(root, 100) == 0
    # a process of another user: the kernel only tells its RSS
    system.write("proc/100/status", "Name: perl\nVmRSS:    2048 kB\n")
    assert sysinfo.process_memory(root, 100) == 2 * MB
    system.ram(100, 1)
    assert sysinfo.process_memory(root, 100) == MB


@pytest.fixture
def fhempy_tree(setup, mocker, monkeypatch):
    """fhempy (200) with a worker (210, forked by 205) which runs a program
    (211), a program of a module (220) with a child (221) and another (230)"""
    system = setup
    for pid, parent, size in (
        (100, 1, 300),
        (200, 1, 100),
        (205, 200, 10),
        (210, 205, 50),
        (211, 210, 5),
        (220, 200, 200),
        (221, 220, 1),
        (230, 200, 7),
    ):
        if pid > 200:
            system.process(pid, "node", 0, parent=parent)
        system.ram(pid, size)
    mocker.patch.object(os, "getpid", lambda: 200)
    monkeypatch.setattr(child_process, "modules", {220: "matter"})
    router = types.SimpleNamespace(
        devices={
            "a": {"group": "x", "type": "timeline"},
            "b": {"group": "x", "type": "dashboard"},
        },
        workers={
            "x": types.SimpleNamespace(proc=types.SimpleNamespace(pid=210)),
            "stopped": types.SimpleNamespace(proc=None),
        },
    )
    monkeypatch.setattr(workers, "get_router", lambda: router)
    monkeypatch.setattr(memory_report, "last", None)
    return system


async def ram_step(device):
    device.current["processes"] = sysinfo.processes(device.root)
    await device.collect_ram(device.current)
    return device.readings()


@pytest.mark.asyncio
async def test_ram_of_fhem_fhempy_and_modules(fhempy_tree):
    system = fhempy_tree
    device = await define(system)
    out = await ram_step(device)
    assert out["fhem_ram"] == "300"
    assert out["fhempy_ram"] == "373"
    # modules in the main process aren't known yet
    assert "top_ram_modules" not in out
    sizes = {
        (("device", "search"), "code"): 20 * MB,
        (("device", "search"), "First cache"): 40 * MB,
        (("device", "wled"), "code"): MB,
        (("library", "aiohttp"), "code"): 90 * MB,
    }
    memory_report.last = {"time": time.time(), "sizes": sizes}
    device._ram_time = None
    out = await ram_step(device)
    assert "fhem_ram" not in out
    top = "matter 201 MB, search 60 MB, dashboard+timeline 55 MB"
    assert out["top_ram_modules"] == top
    # measured again only after some minutes
    system.ram(100, 400)
    device.current.pop("ram")
    assert "fhem_ram" not in await ram_step(device)
    device.current["time"] += mod.RAM_INTERVAL
    out = await ram_step(device)
    assert out["fhem_ram"] == "400"
    # small changes cause no events
    assert "fhempy_ram" not in out and "top_ram_modules" not in out
    system.ram(220, 230)
    device._ram_time = None
    out = await ram_step(device)
    assert out["top_ram_modules"].startswith("matter 231 MB")
    assert out["fhempy_ram"] == "403"


@pytest.mark.asyncio
async def test_no_ram_without_processes(fhempy_tree):
    mock_fhem.attributes[NAME]["processes"] = "off"
    device = await define(fhempy_tree)
    assert "processes" not in device.current
    await device.collect_ram(device.current)
    assert "fhem_ram" not in device.readings()


@pytest.mark.asyncio
async def test_modules_are_measured_by_themselves(fhempy_tree, mocker):
    device = await define(fhempy_tree)
    calls = []

    async def measure():
        calls.append(1)

    mocker.patch.object(memory_report, "measure", measure)
    await ram_step(device)
    assert device._memory_task is None
    device._modules_time -= mod.MODULES_DELAY
    await ram_step(device)
    await device._memory_task
    # a measurement without a result isn't repeated all the time
    await ram_step(device)
    await asyncio.sleep(0)
    assert calls == [1]
    # the next one only after some hours
    memory_report.last = {"time": time.time(), "sizes": {}}
    device._modules_time -= mod.MODULES_DELAY
    await ram_step(device)
    memory_report.last["time"] -= mod.MODULES_INTERVAL
    await ram_step(device)
    await device._memory_task
    assert calls == [1, 1]


@pytest.mark.skipif(sys.platform != "linux", reason="needs /proc")
@pytest.mark.asyncio
async def test_ram_of_real_processes(monkeypatch):
    monkeypatch.setattr(workers, "get_router", lambda: None)
    code = "x = b'1' * 50 * 1024 * 1024; print(1, flush=True); input()"
    proc = child_process.start(
        [sys.executable, "-c", code],
        module="example",
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    try:
        await asyncio.to_thread(proc.stdout.readline)
        usage = await ram.measure("/", sysinfo.processes("/"))
    finally:
        await child_process.stop(proc)
    assert 50 * MB < usage["modules"]["example"] < 80 * MB
    assert usage["fhempy"] > usage["modules"]["example"] + 10 * MB


@pytest.mark.asyncio
async def test_get_processes_counts_shared_memory_once(fhempy_tree):
    device = await define(fhempy_tree)
    await step(device)
    lines = (await device.get_processes(device.hash, {})).splitlines()
    assert any(line.startswith("FHEM ") and "300 MB" in line for line in lines)
