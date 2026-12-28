import asyncio
import json
import logging
import re
import shutil
import subprocess

import pytest
import pytest_asyncio
from aiohttp import web
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.doctor import events, load, shelly, zigbee
from fhempy.lib.doctor.doctor import doctor

from .test_doctor import FakeFhem, assert_valid_perl, dev

logger = logging.getLogger(__name__)
MAC = "AABBCCDDEEFF"


def by_id(found):
    return {f["id"]: f for f in found}


# --- bursts ---------------------------------------------------------------------


def burst(count, interval, values=20, others=None):
    return {
        "bursts": count,
        "events": count * values,
        "intervals": {str(interval): count - 1, **(others or {})},
    }


def test_bursts():
    infos = {
        n: dev(n) for n in ("meter", "rare", "random", "hour", "tool", "drift", "short")
    }
    infos["tool"]["TOOL"] = True
    counts = events.aggregate(
        [
            {
                "seconds": 3600,
                "bursts": {
                    "meter": burst(120, 30),
                    "drift": burst(60, 58, others={"59": 20, "60": 30}),
                    "rare": burst(12, 300 // 3),
                    "random": burst(20, 7, others={"20": 30, "40": 30, "55": 20}),
                    # regular, but only for a few minutes
                    "short": burst(10, 30),
                    "tool": burst(120, 30),
                    "deleted": burst(120, 30),
                },
            }
        ]
        * 2
    )
    found = load.bursts(counts, infos)
    assert [b["name"] for b in found] == ["meter", "drift"]
    assert found[0] == {"name": "meter", "interval": 30, "events": 20}
    listed = by_id(load.burst_findings(found, {"drift"}, "DE", infos))
    assert set(listed) == {"burst:meter"}
    assert listed["burst:meter"]["title"] == "meter: alle 30 s rund 20 Werte auf einmal"
    assert listed["burst:meter"]["fixes"] == [{"open": "meter"}]
    # counts of FHEM modules without bursts
    assert load.bursts(events.aggregate([{"seconds": 60, "devices": {}}]), infos) == []


# --- readings which change with every message -----------------------------------


def message_data(eocr=".*", eour="", users=()):
    return {
        "NAME": "sensor",
        "eocr": eocr,
        "eour": eour,
        "readings": {"last_seen": "x", "linkquality": "80", "occupancy": "true"},
        "users": list(users),
    }


def test_message_plan():
    plan = events.plan_messages(message_data(), {})
    assert plan["eocr"] == "(?!last_seen$|linkquality$).*"
    pattern = re.compile(plan["eocr"])
    assert not pattern.fullmatch("last_seen") and not pattern.fullmatch("linkquality")
    assert pattern.fullmatch("occupancy") and pattern.fullmatch("last_seen_by")
    # already changed, not set or every event wanted on purpose
    assert events.plan_messages(message_data(plan["eocr"]), {}) is None
    assert events.plan_messages(message_data(""), {}) is None
    assert events.plan_messages(message_data(eour=".*"), {}) is None
    rule = {
        "NAME": "n",
        "TYPE": "notify",
        "REGEXP": {"REGEXP": "sensor:last_seen.*"},
        "DEF": "",
    }
    plan = events.plan_messages(message_data(users=[rule]), {})
    assert plan["readings"] == ["linkquality"]
    # a log for everything only loses the readings, one naming it keeps it
    log = {"NAME": "l", "TYPE": "FileLog", "REGEXP": {"REGEXP": "sensor"}, "DEF": ""}
    plan = events.plan_messages(message_data(users=[log]), {})
    assert plan["readings"] == ["last_seen", "linkquality"] and plan["logged"] == ["l"]
    log["REGEXP"] = {"REGEXP": "sensor:linkquality.*"}
    plan = events.plan_messages(message_data(users=[log]), {})
    assert plan["readings"] == ["last_seen"]


def test_message_findings_leave_out_what_zigbee2mqtt_turns_off():
    stats = {
        "seconds": 3600,
        "devices": {
            "sensor": {"last_seen": [500, 0], "linkquality": [100, 10]},
            "still": {"linkquality": [500, 490]},
        },
    }
    infos = {"sensor": dev("sensor"), "still": dev("still")}
    (found,) = events.message_candidates(stats, infos)
    assert found["name"] == "sensor"
    plan = events.plan_messages(message_data(), {})
    report = {"messages": [dict(plan, name="sensor", rates=found["readings"])]}

    def titles(covered, applied=None):
        devices = events.message_devices(report, applied or {}, covered)
        return [f["title"] for f in events.message_findings(devices, "EN", infos)]

    assert "600 events/hour" in titles(set())[0]
    assert "100 events/hour" in titles({"last_seen"})[0]
    assert titles({"last_seen", "linkquality"}) == []
    assert titles(set(), {"sensor": {}}) == []

    def bridge(value):
        return {"b": {"settings": {"last_seen": value}, "device": "ad"}}

    # suggested for all devices, turned off, used by a rule, hidden, unknown
    assert "last_seen" in zigbee.covered_readings(bridge("ISO_8601"), {})
    assert "last_seen" in zigbee.covered_readings(bridge("disable"), None)
    assert "last_seen" not in zigbee.covered_readings(
        bridge("ISO_8601"), {"last_seen": 1}
    )
    assert "last_seen" not in zigbee.covered_readings(
        bridge("ISO_8601"), {}, {"zigbee:b/last_seen"}
    )
    assert zigbee.covered_readings({}, None) == set()


# --- the same Tuya device twice -------------------------------------------------


def tuya(name, module, id_="bf1", online="1", **extra):
    return dev(
        name,
        "fhempy",
        readings={"online": online} if online is not None else {},
        FHEMPYTYPE=module,
        DEVICEID=id_,
        **extra,
    )


def test_twins():
    def names(*items):
        return [
            (t["name"], t["keep"]) for t in load.twins({i["NAME"]: i for i in items})
        ]

    local, cloud = tuya("a", "tuya"), tuya("b", "tuya_cloud", online="on")
    assert names(local, cloud) == [("b", "a")]
    # another device, setup devices, turned off, local one unreachable
    assert names(local, tuya("b", "tuya_cloud", "bf2")) == []
    assert names(tuya("a", "tuya", 0), tuya("b", "tuya_cloud", 0)) == []
    assert names(local, tuya("b", "tuya_cloud", disable="1")) == []
    assert names(tuya("a", "tuya", online="0"), cloud) == []
    assert names(tuya("a", "tuya", online=None), cloud) == []
    # twice with the cloud
    assert names(tuya("s", "tuya_smartlife", online=None), cloud) == [("b", "s")]


def test_twin_findings():
    infos = {"a": tuya("a", "tuya"), "b": tuya("b", "tuya_cloud", online="on")}
    found = load.twins(infos)
    free = {"b": {"used": [], "logged": ["log"]}}
    (item,) = load.twin_findings(found, free, {}, "EN", infos, {})
    assert item["fixes"][0] == {"fix": "twin:b", "label": "twin"}
    assert "Logged by: log" in item["help"]
    used = {"b": {"used": ["n_lamp"], "logged": []}}
    (item,) = load.twin_findings(found, used, {}, "DE", infos, {})
    assert item["fixes"] == [{"open": "b"}] and "n_lamp" in item["help"]
    # FHEM didn't tell what uses it
    assert load.twin_findings(found, {}, {}, "DE", infos, {}) == []


# --- BOSEST and the governor ----------------------------------------------------


def test_bosest():
    infos = {
        "main": dev("main", "BOSEST", DEVICEID="0"),
        "kitchen": dev("kitchen", "BOSEST", DEVICEID="AA11"),
    }
    (item,) = load.bosest_findings(infos, "DE")
    assert item["title"].startswith("1 Bose")
    assert item["fixes"] == [
        {"fix": "bosest:kitchen", "label": "bosest", "name": "kitchen"}
    ]
    infos["bath"] = dev("bath", "BOSEST", DEVICEID="BB22", alias="Bath radio")
    (item,) = load.bosest_findings(infos, "EN", [], {"bath": "no such module"})
    assert [(f["label"], f["name"]) for f in item["fixes"]] == [
        ("bosestOne", "Bath radio"),
        ("bosestOne", "kitchen"),
    ]
    assert "Bath radio wasn't switched over: no such module." in item["help"]
    assert [l["name"] for l in item["links"]] == ["bath", "kitchen"]
    assert load.bosest_findings({"main": infos["main"]}, "DE") == []


@pytest.mark.asyncio
async def test_switch_bosest(module, mocker):
    devices = module.fake.devices
    devices["main"] = dev("main", "BOSEST", DEVICEID="0")
    devices["kitchen"] = dev("kitchen", "BOSEST", DEVICEID="AA11")
    devices["bath"] = dev("bath", "BOSEST", DEVICEID="BB22")
    switched = []
    answers = {"bath": "no such module"}

    async def switch_over(hash, name, legacy_type, value, definition, logger):
        switched.append((name, legacy_type, value, definition))
        if answers.get(name):
            return answers[name]
        devices[name] = dev(name, "fhempy", FHEMPYTYPE="bose_soundtouch")
        return ""

    mocker.patch("fhempy.lib.doctor.doctor.switch_over", switch_over)

    async def findings():
        found = json.loads(await module.get_findings(module.hash, {}))["findings"]
        return by_id(found)

    # an earlier result was hidden, the steps of this one are shown
    module.ignored.add("bosest_done")
    # clicked twice: only one switch over
    clicks = [fix(module, "bosest:kitchen") for _ in range(2)]
    assert await asyncio.gather(*clicks) == ["", "nothing to change"]
    assert switched == [("kitchen", "BOSEST", "AA11", "fhempy bose_soundtouch AA11")]
    found = await findings()
    done = found["bosest_done"]
    assert [l["name"] for l in done["links"]] == ["kitchen"]
    assert done["setup"] == {"module": "bose_soundtouch", "page": "bose_soundtouch.js"}
    assert [l["name"] for l in found["bosest"]["links"]] == ["bath"]

    assert await fix(module, "bosest:bath") == ""
    found = await findings()
    assert "no such module" in found["bosest"]["help"]
    answers.clear()
    assert await fix(module, "bosest:bath") == ""
    found = await findings()
    assert "bosest" not in found and len(found["bosest_done"]["links"]) == 2

    # back to BOSEST: offered again
    devices["kitchen"] = dev("kitchen", "BOSEST", DEVICEID="AA11")
    await module.check(["kitchen"])
    found = await findings()
    assert [l["name"] for l in found["bosest_done"]["links"]] == ["bath"]
    assert "bosest" in found
    assert await fix(module, "bosest:main") == "nothing to change"
    assert await fix(module, "bosest_keep") == ""
    assert "bosest_done" not in await findings()


def test_ondemand(tmp_path):
    def write(rel, value):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)

    base = "sys/devices/system/cpu/cpufreq"
    assert load.ondemand(str(tmp_path)) is None
    write(f"{base}/policy0/scaling_governor", "ondemand\n")
    write(f"{base}/policy0/stats/time_in_state", "600000 6000\n1800000 4000\n")
    write(f"{base}/ondemand/sampling_down_factor", "50\n")
    write(f"{base}/ondemand/sampling_rate", "100000\n")
    state = load.ondemand(str(tmp_path))
    assert state == {"hold": 5, "share": 40, "factor": 50, "wanted": 10, "keep": False}
    (item,) = load.ondemand_findings(state, "DE")
    assert "echo 10 | sudo tee" in item["detail"]
    assert "echo 50 | sudo tee" in item["detail"]
    assert "cpu_governor" not in item["detail"] and item["fixes"] == []
    write("etc/init.d/raspi-config", "echo $CPU_ONDEMAND_DOWN_SAMPLING_FACTOR")
    (item,) = load.ondemand_findings(load.ondemand(str(tmp_path)), "EN")
    assert "/etc/default/cpu_governor" in item["detail"]
    # already short, rarely at the maximum, other governor
    write(f"{base}/ondemand/sampling_down_factor", "10\n")
    assert load.ondemand(str(tmp_path)) is None
    write(f"{base}/ondemand/sampling_down_factor", "50\n")
    write(f"{base}/policy0/stats/time_in_state", "600000 9500\n1800000 500\n")
    assert load.ondemand(str(tmp_path)) is None
    write(f"{base}/policy0/scaling_governor", "schedutil\n")
    assert load.ondemand(str(tmp_path)) is None


# --- Shelly ---------------------------------------------------------------------


def test_shelly_addresses():
    def one(topic, **readings):
        data = {"dev": {"topics": [topic], "readings": readings}}
        return [(e["ip"], e["macs"]) for e in shelly.addresses(data)]

    assert one("plug", ip="192.168.1.5", mac="aa:bb:cc:dd:ee:ff") == [
        ("192.168.1.5", [MAC])
    ]
    assert one("shelly1-DDEEFF", ip="192.168.1.5") == [("192.168.1.5", ["DDEEFF"])]
    # nothing tells which device it has to be, not in the own network
    assert one("plug", ip="192.168.1.5") == []
    assert one("shelly1-DDEEFF", ip="8.8.8.8") == []
    assert one("shelly1-DDEEFF", ip="127.0.0.1") == []
    # one FHEM device for several Shellys
    assert one("a", a_ip="10.0.0.1", a_mac=MAC, b_ip="10.0.0.2", b_mac="1" * 12) == [
        ("10.0.0.1", [MAC]),
        ("10.0.0.2", ["1" * 12]),
    ]


class FakeShelly:
    def __init__(self):
        self.period = 30
        self.accepts = True
        self.info = {"type": "SHSW-25", "mac": MAC, "auth": False}
        self.status = 200

    async def handle(self, request):
        if request.path == "/shelly":
            return web.json_response(self.info)
        if self.status != 200:
            return web.Response(status=self.status)
        if "mqtt_update_period" in request.query and self.accepts:
            self.period = int(request.query["mqtt_update_period"])
        return web.json_response({"mqtt": {"update_period": self.period}})


class LoadFhem(FakeFhem):
    """FHEM with a Shelly, a sensor and a Tuya device defined twice"""

    def __init__(self):
        super().__init__()
        items = [
            dev("relay"),
            dev("sensor"),
            tuya("local", "tuya"),
            tuya("cloud", "tuya_cloud", online="on"),
        ]
        self.devices = {i["NAME"]: i for i in items}
        self.attrs = {"sensor": {"event-on-change-reading": ".*"}}
        self.named = {}
        self.users = {}

    async def send(self, hash, cmd):
        if "shellies/" in cmd:
            assert_valid_perl(cmd)
            data = {"ip": "192.168.1.5", "mac": MAC}
            return json.dumps({"relay": {"topics": ["relay"], "readings": data}})
        if "foreach my $n (@n)" in cmd:
            assert_valid_perl(cmd)
            return json.dumps(self.named)
        if "fhempy_eventUsers" in cmd:
            wanted = re.search(r"eventUsers\('([^']*)'", cmd).group(1).split(",")
            devices = {
                n: {
                    "NAME": n,
                    "eocr": self.attrs.get(n, {}).get("event-on-change-reading", ""),
                    "eour": "",
                    "readings": {"last_seen": "x", "power": "5"},
                    "users": list(self.users),
                }
                for n in wanted
            }
            return json.dumps({"devices": devices, "users": self.users})
        if "fhempy_eventStats" in cmd:
            stats = {"sensor": {"last_seen": [600, 0]}}
            return json.dumps({"seconds": 3600, "devices": stats, "bursts": {}})
        match = re.match(r"Command(Delete)?Attr\(undef, '(.*)'\)$", cmd)
        if match:
            name, attr, *value = match.group(2).split(" ", 2)
            self.attrs.setdefault(name, {}).pop(attr, None)
            if value:
                self.attrs[name][attr] = value[0]
            if attr == "disable":
                self.devices[name]["disable"] = value[0] if value else "0"
            return ""
        return await super().send(hash, cmd)


@pytest_asyncio.fixture
async def module(mocker, tmp_path, monkeypatch, aiohttp_server_url):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("doc", None)
    mock_fhem.attributes["doc"] = {}
    fake = LoadFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    mocker.patch.object(load, "ondemand", return_value=None)
    base = aiohttp_server_url["url"]
    real = shelly._url

    def url(ip, path, **params):
        assert ip == "192.168.1.5"
        return real(base, path, **params)

    mocker.patch.object(shelly, "_url", url)
    mocker.patch.object(doctor, "start", mocker.AsyncMock())
    doc = doctor(logger)
    doc.hash = {"NAME": "doc", "FHEMPYTYPE": "doctor"}
    await doc.Define(doc.hash, ["doc", "fhempy", "doctor"], {})
    doc.fake, doc.shelly = fake, aiohttp_server_url["shelly"]
    yield doc
    await doc.Undefine(doc.hash)


@pytest_asyncio.fixture
async def aiohttp_server_url():
    device = FakeShelly()
    app = web.Application()
    app.router.add_get("/{path}", device.handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    yield {"url": f"127.0.0.1:{port}", "shelly": device}
    await runner.cleanup()


async def fix(doc, id_):
    return await doc.set_fix(doc.hash, {"id": id_})


@pytest.mark.asyncio
async def test_shelly_changed_and_undone(module):
    await module.check()
    await module.check_shellies()
    found = by_id(module.findings)
    assert "30 s" in found[f"shelly:{MAC}"]["title"]
    # it doesn't take over the value
    module.shelly.accepts = False
    await fix(module, f"shelly:{MAC}")
    assert "didn't take over" in by_id(module.findings)[f"shelly:{MAC}"]["help"]
    assert module.shelly_applied == {}
    module.shelly.accepts = True
    await fix(module, "shelly:all")
    assert module.shelly.period == 300
    found = by_id(module.findings)
    assert f"shelly:{MAC}" not in found
    assert "30 s → 300 s" in found["shelly_done"]["help"]
    await fix(module, "shelly_undo")
    assert module.shelly.period == 30
    assert "shelly_done" not in by_id(module.findings)
    # changed by hand later: nothing to undo any more
    await fix(module, "shelly:all")
    module.shelly.period = 60
    await module.check_shellies()
    assert module.shelly_applied == {}


@pytest.mark.asyncio
async def test_shelly_only_the_right_device(module):
    await module.check()
    for info, status in (
        ({"mac": "001122334455"}, 200),
        ({"mac": MAC, "gen": 2}, 200),
        ({"mac": MAC}, 401),
    ):
        module.shelly.info, module.shelly.status = info, status
        await module.check_shellies()
        assert module.shellies == {}
    module.shelly.info, module.shelly.status = {"mac": MAC}, 200
    await module.check_shellies()
    # another device got the address since the last look
    module.shelly.info = {"mac": "001122334455"}
    await fix(module, f"shelly:{MAC}")
    assert module.shelly.period == 30 and module.shelly_errors


@pytest.mark.asyncio
async def test_shelly_used_values_not_with_all(module):
    module.fake.users = {
        "washer": {
            "NAME": "washer",
            "TYPE": "fhempy",
            "DEF": "appliance_monitor relay",
        }
    }
    await module.check()
    await module.check_shellies()
    assert "washer" in by_id(module.findings)[f"shelly:{MAC}"]["help"]
    await fix(module, "shelly:all")
    assert module.shelly.period == 30
    await fix(module, f"shelly:{MAC}")
    assert module.shelly.period == 300


@pytest.mark.asyncio
async def test_twin_turned_off_and_undone(module):
    module.fake.named = {"cloud": ["n_lamp"]}
    await module.check()
    assert by_id(module.findings)["twin:cloud"]["fixes"] == [{"open": "cloud"}]
    await fix(module, "twin:cloud")
    assert "cloud" not in module.fake.attrs
    module.fake.named = {}
    await module.check()
    # used since the last check: asked again right before
    module.fake.named = {"cloud": ["n_lamp"]}
    await fix(module, "twin:cloud")
    assert "cloud" not in module.fake.attrs
    module.fake.named = {}
    await fix(module, "twin:cloud")
    assert module.fake.attrs["cloud"] == {"disable": "1"}
    found = by_id(module.findings)
    assert "twin:cloud" not in found and "twin_done" in found
    await fix(module, "twin_undo")
    assert module.fake.attrs["cloud"] == {}
    found = by_id(module.findings)
    assert "twin:cloud" in found and "twin_done" not in found


@pytest.mark.asyncio
async def test_messages_changed_and_undone(module):
    await module.check()
    await module.evaluate_events(reset=False)
    assert "600 events/hour" in by_id(module.findings)["messages:sensor"]["title"]
    await fix(module, "messages:sensor")
    attrs = module.fake.attrs["sensor"]
    assert attrs["event-on-change-reading"] == "(?!last_seen$).*"
    assert "messages:sensor" not in by_id(module.findings)
    await fix(module, "events_undo:all")
    assert attrs["event-on-change-reading"] == ".*"


def test_usage_command():
    """devices which name another one, but not a longer or shorter name"""
    perl = shutil.which("perl")
    if perl is None:
        pytest.skip("no perl")
    code = (
        "use JSON::PP; sub to_json { JSON::PP->new->encode($_[0]) }"
        " our %defs = (lamp => {}, n_a => {DEF => 'lamp:on set x on'},"
        " n_b => {DEF => 'lamp.on'}, n_c => {DEF => 'lamp2 my-lamp my.lamp'},"
        " web => {DEF => 'lamp', TEMPORARY => 1}, d => {});"
        " our %attr = (d => {stateFormat => '[lamp:state]', comment => 'plug'},"
        " lamp => {alias => 'lamp'}); sub x { "
        + load.usage_command(["lamp", "plug"])
        + " } print x();"
    )
    result = subprocess.run([perl, "-e", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"lamp": ["d", "n_a"]}
