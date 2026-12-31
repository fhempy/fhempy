"""Suggestions of Home Assistant's integrations, FHEM and the network are replaced"""

import asyncio
import json
import logging
import shutil
import subprocess
import time
from types import SimpleNamespace

import pytest
import pytest_asyncio

from fhempy.lib.autodiscovery import (
    catalog,
    engine as engine_module,
    home_assistant as module,
)
from fhempy.lib.autodiscovery.autodiscovery import public
from fhempy.lib.autodiscovery.engine import Engine
from fhempy.lib.ha_integration import found
from fhempy.lib.ha_integration.matchers import Matchers

WLED = {
    "name": "Regal",
    "host": "wled",
    "ip": "10.0.0.5",
    "addresses": ["10.0.0.5", "fe80::1%eth0"],
    "port": 80,
    "txt": {"mac": "aabbccddeeff"},
}
WLED_ID = "ha_integration:wled:aabbccddeeff"


class FakeFrontend:
    hash = {"NAME": "fhempy_discovery"}

    def __init__(self):
        self.popups = []

    async def candidates_changed(self):
        """nothing to show"""

    def popup_enabled(self):
        return True

    async def show_popup(self, candidates):
        self.popups.append([c["id"] for c in candidates])

    async def notify_phone(self, candidates):
        """no phone"""


class FakeHub:
    def __init__(self, entries=(), reason=None):
        self.name = "WLED"
        self.ready = True
        self.entries = set(entries)
        self.reason = reason
        self.asked = []

    def entry_ids(self):
        return set(self.entries)

    async def refuses(self, source, data):
        self.asked.append((source, data))
        if isinstance(self.reason, Exception):
            raise self.reason
        return self.reason


class Fhem:
    """devices: {name: DEF}"""

    def __init__(self):
        self.devices = {}
        self.defines = []

    async def send(self, hash, cmd):
        if "my @v = (" in cmd:
            values = cmd.split("my @v = (")[1].split(");;")[0].split(", ")
            return "\n".join(
                f"{v.strip(chr(39) + chr(34))} {name}"
                for name, definition in self.devices.items()
                for v in values
                if "ha_integration" not in definition
                and v.strip("'\"") in definition.lower()
            )
        if "my @d = sort" in cmd:
            return next(
                (n for n, d in self.devices.items() if d == "ha_integration wled"), ""
            )
        if "while (defined" in cmd:
            return cmd.split("my $n = ")[1].split(";;")[0].strip("\"'")
        if "grep { !defined" in cmd:
            return " ".join(
                name for name in ("WLED",) if name in cmd and name not in self.devices
            )
        return ""

    async def define(self, hash, definition):
        self.defines.append(definition)
        name, _, rest = definition.split(" ", 2)
        self.devices[name] = rest
        return ""


@pytest.fixture
def fhem(mocker):
    fake = Fhem()
    for mod in (engine_module, module):
        mocker.patch.object(mod.fhem, "sendCommandHash", side_effect=fake.send)
        mocker.patch.object(mod.fhem, "CommandDefine", side_effect=fake.define)
    return fake


@pytest_asyncio.fixture
async def engine(fhem, mocker):
    mocker.patch.object(engine_module, "POPUP_DELAY", 0)
    mocker.patch.object(module, "START_CHECK", 0.01)
    mocker.patch.object(module.Host, "find_with_netlink", lambda: {})
    mocker.patch.dict(found.hubs, clear=True)
    mocker.patch.dict(found.chosen, clear=True)
    eng = Engine(logging.getLogger(__name__))
    eng.catalog = catalog.load()
    eng.running = True
    eng.frontends.append(FakeFrontend())
    ha = eng.home_assistant
    ha.matchers = Matchers()
    ha.enabled = True
    ha._macs = {"10.0.0.5": "aa:bb:cc:dd:ee:ff", "10.0.0.6": "aa:bb:cc:dd:ee:00"}
    yield eng
    for task in ha._tasks:
        task.cancel()


async def finished(engine):
    while engine.home_assistant._tasks:
        await asyncio.gather(*engine.home_assistant._tasks, return_exceptions=True)
    if engine._popup_task:
        await engine._popup_task


async def find_wled(engine, **values):
    engine.home_assistant.found_service("_wled._tcp.local.", {**WLED, **values})
    await finished(engine)
    return engine.candidates.get(WLED_ID)


def add_cast(engine, ip="10.0.0.5", status="new"):
    values = {"name": "x", "ip": ip, "txt": {"fn": "TV", "id": "abc"}}
    entry, rule = next(
        catalog.match_mdns(engine.catalog, "_googlecast._tcp.local.", values)
    )
    cast = catalog.candidate(entry, rule, values, "mdns")
    engine.candidates[cast["id"]] = {**cast, "status": status}


@pytest.mark.asyncio
async def test_found_device_is_offered(engine):
    candidate = await find_wled(engine)
    assert candidate["status"] == "new"
    assert engine.frontends[0].popups == [[WLED_ID]]
    (shown,) = public([candidate], engine.alternative_to)
    assert shown["ha"] == "wled"
    assert shown["title"] == "Regal"
    assert shown["tested"] is True
    assert "alternative_to" not in shown
    json.dumps(shown)
    source, data = candidate["found"]
    assert source == "zeroconf"
    assert data["addresses"] == ["10.0.0.5", "fe80::1"]
    assert data["name"] == "Regal._wled._tcp.local."


@pytest.mark.asyncio
async def test_create_defines_the_integration_once(engine, fhem):
    await find_wled(engine)
    assert await engine.create({}, WLED_ID, "", {}) == ""
    assert fhem.defines == ["WLED fhempy ha_integration wled"]
    assert engine.candidates[WLED_ID]["device"] == "WLED"
    assert found.chosen["wled"][WLED_ID]["source"] == "zeroconf"
    engine.home_assistant._macs["10.0.0.7"] = "00:00:00:00:00:07"
    engine.home_assistant.found_service(
        "_wled._tcp.local.", {**WLED, "name": "Bad", "ip": "10.0.0.7"}
    )
    found.hubs["wled"] = FakeHub()
    await finished(engine)
    other = "ha_integration:wled:000000000007"
    assert await engine.create({}, other, "", {}) == ""
    assert len(fhem.defines) == 1
    assert set(found.chosen["wled"]) == {WLED_ID, other}


@pytest.mark.asyncio
async def test_device_in_fhem_with_the_address(engine, fhem):
    fhem.devices["lamp"] = "HTTPMOD http://10.0.0.5/json 60"
    candidate = await find_wled(engine)
    assert engine.alternative_to(candidate) == "lamp"
    assert engine.open_candidates() == []
    assert engine.frontends[0].popups == []


@pytest.mark.asyncio
async def test_module_of_fhempy_goes_first(engine):
    add_cast(engine)
    # Google Cast is only a function of the device
    candidate = await find_wled(engine)
    assert engine.alternative_to(candidate) == ""
    assert engine.alternative_to({**candidate, "ha": "cast"}) == "Google Cast"
    engine.candidates["googlecast:abc"]["module"] = "homekit"
    assert engine.alternative_to(candidate) == "Google Cast"
    # another device
    engine.candidates["googlecast:abc"]["ip"] = "10.0.0.6"
    assert engine.alternative_to(candidate) == ""


@pytest.mark.asyncio
async def test_general_integration_is_the_alternative(engine):
    candidate = await find_wled(engine)
    assert engine.alternative_to({**candidate, "ha": "upnp"}) == "WLED"


@pytest.mark.asyncio
async def test_integration_has_the_device(engine, fhem):
    fhem.devices["WLED"] = "ha_integration wled"
    hub = found.hubs["wled"] = FakeHub({"1"}, "already_configured")
    candidate = await find_wled(engine)
    assert candidate["status"] == "exists"
    assert candidate["device"] == "WLED"
    # the integration learns a new address
    engine.home_assistant._macs["10.0.0.9"] = "aa:bb:cc:dd:ee:ff"
    await find_wled(engine, ip="10.0.0.9", addresses=["10.0.0.9"])
    assert hub.asked[-1][1]["addresses"] == ["10.0.0.9"]
    # removed in the integration: offered again without a popup
    hub.entries, hub.reason = set(), None
    assert await engine.home_assistant.recheck() is True
    await finished(engine)
    assert candidate["status"] == "new"
    assert engine.frontends[0].popups == []
    # and set up again
    hub.entries, hub.reason = {"2"}, "already_configured"
    assert await engine.home_assistant.recheck() is True
    assert candidate["status"] == "exists"
    assert await engine.home_assistant.recheck() is False


@pytest.mark.asyncio
async def test_waits_until_the_integration_runs(engine, fhem):
    fhem.devices["WLED"] = "ha_integration wled"
    hub = found.hubs["wled"] = FakeHub({"1"}, "already_configured")
    hub.ready = False
    engine.home_assistant.found_service("_wled._tcp.local.", WLED)
    await asyncio.sleep(0.05)
    assert hub.asked == []
    assert engine.open_candidates() == []
    hub.ready = True
    await finished(engine)
    assert engine.candidates[WLED_ID]["status"] == "exists"


@pytest.mark.asyncio
async def test_integration_on_another_fhempy(engine, fhem, mocker):
    mocker.patch.object(module, "START_WAIT", 0)
    fhem.devices["WLED"] = "ha_integration wled"
    assert (await find_wled(engine))["status"] == "exists"


@pytest.mark.asyncio
async def test_not_suitable_device(engine, fhem):
    fhem.devices["WLED"] = "ha_integration wled"
    hub = found.hubs["wled"] = FakeHub({"1"}, "not_wled_device")
    assert await find_wled(engine) is None
    await find_wled(engine, port=81)
    assert len(hub.asked) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["cannot_connect", RuntimeError("timeout")])
async def test_unreachable_device_is_tried_again(engine, fhem, mocker, reason):
    mocker.patch.object(engine.home_assistant, "_search_network", mocker.AsyncMock())
    fhem.devices["WLED"] = "ha_integration wled"
    hub = found.hubs["wled"] = FakeHub({"1"}, reason)
    assert await find_wled(engine) is None
    hub.reason = None
    await engine.home_assistant.search()
    await finished(engine)
    assert engine.candidates[WLED_ID]["status"] == "new"


@pytest.mark.asyncio
async def test_ssdp_uses_the_description(engine, mocker):
    ha = engine.home_assistant
    ha._descriptions = SimpleNamespace(
        async_get_description_dict=mocker.AsyncMock(
            return_value={
                "deviceType": "urn:schemas-upnp-org:device:Basic:1",
                "manufacturer": "Synology",
                "friendlyName": "NAS",
            }
        )
    )
    headers = {
        "usn": "uuid:1::upnp:rootdevice",
        "st": "upnp:rootdevice",
        "location": "http://10.0.0.6:5000/x.xml",
    }
    ha.found_headers(headers)
    ha.found_headers(dict(headers))
    await finished(engine)
    ha._descriptions.async_get_description_dict.assert_awaited_once()
    candidate = engine.candidates["ha_integration:synology_dsm:aabbccddee00"]
    assert candidate["title"] == "NAS"
    assert candidate["found"][1]["upnp"]["manufacturer"] == "Synology"


@pytest.mark.asyncio
async def test_search_network(engine, mocker):
    table = {
        ("10.0.0.8", 2): ("ec:71:db:00:00:01", 2),
        ("10.0.0.9", 2): ("0c:ae:7d:00:00:01", 2),
    }
    names = {"10.0.0.8": "Einfahrt", "10.0.0.9": "Ring-1"}
    mocker.patch.object(module, "PROBE_WAIT", 0)
    mocker.patch.object(module.network, "local_networks", return_value=[])
    mocker.patch.object(module.Host, "find_with_netlink", lambda: table)
    mocker.patch.object(module.network, "hostname_of", side_effect=names.get)
    await engine.home_assistant.search()
    await finished(engine)
    camera = engine.candidates["ha_integration:reolink:ec71db000001"]
    assert camera["title"] == "Einfahrt"
    assert camera["found"] == (
        "dhcp",
        {"ip": "10.0.0.8", "hostname": "einfahrt", "macaddress": "ec71db000001"},
    )
    # fhempy has an own module without a search
    assert engine.candidates["ring:10.0.0.9"]["action"] == "installer"
    ring = engine.candidates["ha_integration:ring:0cae7d000001"]
    assert engine.alternative_to(ring) == "Ring"


@pytest.mark.asyncio
async def test_bluetooth_has_no_popup(engine):
    device = SimpleNamespace(address="AA:BB:CC:00:11:22", name=None)
    advertisement = SimpleNamespace(
        local_name="Ruuvi 1122",
        rssi=-60,
        manufacturer_data={1177: b"\x05\x00"},
        service_data={},
        service_uuids=[],
    )
    ha = engine.home_assistant
    ha.found_advertisement(
        device, SimpleNamespace(**{**vars(advertisement), "rssi": -95})
    )
    assert not ha._tasks
    ha.found_advertisement(device, advertisement)
    ha.found_advertisement(device, advertisement)
    assert len(ha._tasks) == 1
    await finished(engine)
    candidate = engine.candidates["ha_integration:ruuvitag_ble:aabbcc001122"]
    assert candidate["found"] == ("bluetooth", {"address": "AA:BB:CC:00:11:22"})
    assert engine.open_candidates() == [candidate]
    assert engine.frontends[0].popups == []


@pytest.mark.asyncio
async def test_waits_for_the_other_searches(engine):
    engine.home_assistant._settled = time.monotonic() + 100
    engine.home_assistant.found_service("_wled._tcp.local.", WLED)
    await asyncio.sleep(0.02)
    assert engine.candidates == {}


@pytest.mark.skipif(shutil.which("perl") is None, reason="needs perl")
def test_perl_code():
    defs = """
    $main::defs{hub} = {FHEMPYTYPE => 'ha_integration', DEF => 'ha_integration wled'};
    $main::defs{device} = {FHEMPYTYPE => 'ha_integration', DEF => 'ha_integration wled a1'};
    $main::defs{hue_lamp} = {FHEMPYTYPE => 'ha_integration', DEF => 'ha_integration hue b2'};
    $main::defs{lamp} = {TYPE => 'HTTPMOD', DEF => 'http://10.0.0.5:80/x 60'};
    $main::defs{other} = {TYPE => 'HTTPMOD', DEF => 'http://10.0.0.55/x 60'};
    $main::defs{ping} = {TYPE => 'PRESENCE', DEF => 'lan-ping 10.0.0.6'};
    $main::defs{empty} = {TYPE => 'dummy'};
    """

    def run(cmd):
        code = defs + "print eval { " + cmd.replace(";;", ";") + " };"
        result = subprocess.run(
            ["perl", "-we", code], capture_output=True, text=True, check=True
        )
        assert result.stderr == ""
        return result.stdout

    assert run(module.hub_cmd("wled")) == "hub"
    assert run(module.hub_cmd("hue")) == "hue_lamp"
    assert run(module.hub_cmd("tado")) == ""
    assert run(module.users_cmd(["10.0.0.5", "10.0.0.6"])) == "10.0.0.5 lamp"
