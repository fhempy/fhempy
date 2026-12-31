import asyncio
import html
import json
import logging

import pytest

from fhempy.lib.autodiscovery import catalog, engine as engine_module
from fhempy.lib.autodiscovery.engine import Engine, define_arg
from fhempy.lib.core.replace_device import replace_cmd


class FakeFrontend:
    def __init__(self):
        self.hash = {"NAME": "fhempy_discovery"}
        self.popups = []
        self.notified = []
        self.changes = 0

    async def candidates_changed(self):
        self.changes += 1

    async def zigbee_changed(self):
        self.zigbee_changes = getattr(self, "zigbee_changes", 0) + 1

    def popup_enabled(self):
        return True

    async def show_popup(self, candidates):
        self.popups.append([c["id"] for c in candidates])

    async def notify_phone(self, candidates):
        self.notified.append([c["id"] for c in candidates])


@pytest.fixture
def fhem_mock(mocker):
    """Answers the Perl commands of the engine: nothing exists in FHEM,
    names are free, the store is empty."""
    commands = []
    defines = []

    async def send(hash, cmd):
        commands.append(cmd)
        if "getKeyValue" in cmd:
            return ""
        if "while (defined" in cmd:
            return cmd.split("my $n = ")[1].split(";;")[0].strip("\"'")
        if "return 0" in cmd:
            return "0"
        return ""

    async def define(hash, definition):
        defines.append(definition)
        return ""

    mocker.patch.object(engine_module.fhem, "sendCommandHash", side_effect=send)
    mocker.patch.object(engine_module.fhem, "CommandDefine", side_effect=define)
    return commands, defines


@pytest.fixture
def engine():
    eng = Engine(logging.getLogger(__name__))
    eng.catalog = catalog.load()
    eng.running = True
    frontend = FakeFrontend()
    eng.frontends.append(frontend)
    return eng


def cast_candidate(eng, name="Living Room", id="abc"):
    values = {"name": "x", "ip": "1.2.3.4", "txt": {"fn": name, "id": id}}
    entry, rule = next(
        catalog.match_mdns(eng.catalog, "_googlecast._tcp.local.", values)
    )
    return catalog.candidate(entry, rule, values, "mdns"), rule


@pytest.mark.asyncio
async def test_found_shows_popup_once(engine, fhem_mock, mocker):
    mocker.patch.object(engine_module, "POPUP_DELAY", 0)
    candidate, rule = cast_candidate(engine)
    await engine.found(candidate, rule)
    await engine.found(dict(candidate), rule)
    await engine._popup_task
    frontend = engine.frontends[0]
    assert frontend.popups == [["googlecast:abc"]]
    assert frontend.notified == [["googlecast:abc"]]
    assert engine.shown == {"googlecast:abc"}
    assert [c["id"] for c in engine.open_candidates()] == ["googlecast:abc"]
    # shown is stored for the other fhempy instances
    assert any("setKeyValue" in cmd for cmd in fhem_mock[0])


@pytest.mark.asyncio
async def test_existing_device_is_not_offered(engine, fhem_mock, mocker):
    async def exists(hash, cmd):
        return "1"

    mocker.patch.object(engine_module.fhem, "sendCommandHash", side_effect=exists)
    candidate, rule = cast_candidate(engine)
    await engine.found(candidate, rule)
    assert engine.open_candidates() == []
    assert engine._popup_task is None


def fhem_devices(mocker, devices):
    """FHEM with the devices {name: DEF} of the module googlecast"""

    async def send(hash, cmd):
        if "getKeyValue" in cmd or "setKeyValue" in cmd:
            return ""
        if "grep { !defined" in cmd:
            names = [n.strip("'\"") for n in cmd.rsplit(" (", 1)[1][:-2].split(", ")]
            return " ".join(n for n in names if n not in devices)
        if "return '';;" in cmd:
            unique = cmd.split("my $u = (")[1].split(" =~")[0].strip("'\"").lower()
            for name, definition in devices.items():
                if unique in definition.lower():
                    return name
            return ""
        return ""

    mocker.patch.object(engine_module.fhem, "sendCommandHash", side_effect=send)


@pytest.mark.asyncio
async def test_deleted_device_is_offered_again(engine, mocker):
    devices = {"Living_Room": "Living Room"}
    fhem_devices(mocker, devices)
    candidate, rule = cast_candidate(engine)
    await engine.found(candidate, rule)
    assert candidate["status"] == engine_module.STATUS_EXISTS
    assert candidate["device"] == "Living_Room"
    assert engine.open_candidates() == []

    # still there
    await engine.recheck()
    assert candidate["status"] == engine_module.STATUS_EXISTS

    # renamed in FHEM
    devices["Wohnzimmer"] = devices.pop("Living_Room")
    await engine.recheck()
    assert candidate["status"] == engine_module.STATUS_EXISTS
    assert candidate["device"] == "Wohnzimmer"

    # deleted: new again, in the list but without popup
    devices.clear()
    await engine.recheck()
    assert candidate["status"] == engine_module.STATUS_NEW
    assert candidate["deleted"] is True
    assert "device" not in candidate
    assert [c["id"] for c in engine.open_candidates()] == [candidate["id"]]
    assert engine._popup_task is None
    assert engine.frontends[0].changes == 1

    # created again
    mocker.patch.object(
        engine_module.fhem, "CommandDefine", mocker.AsyncMock(return_value="")
    )
    assert await engine.create({"NAME": "x"}, candidate["id"], "", {}) == ""
    assert candidate["status"] == engine_module.STATUS_CREATED
    assert "deleted" not in candidate
    devices[candidate["device"]] = "Living Room"
    await engine.recheck()
    assert candidate["status"] == engine_module.STATUS_CREATED

    # deleted again
    devices.clear()
    await engine.recheck()
    assert candidate["status"] == engine_module.STATUS_NEW


@pytest.mark.asyncio
async def test_deleted_ignored_device_stays_ignored(engine, mocker):
    devices = {"Living_Room": "Living Room"}
    fhem_devices(mocker, devices)
    candidate, rule = cast_candidate(engine)
    await engine.found(candidate, rule)
    engine.ignored.add(candidate["id"])
    devices.clear()
    await engine.recheck()
    assert candidate["status"] == engine_module.STATUS_IGNORED


@pytest.mark.asyncio
async def test_get_candidates_lists_all_but_checking(mocker):
    from fhempy.lib.autodiscovery.autodiscovery import autodiscovery
    from fhempy.lib.pkg_installer import check_and_install_dependencies

    await check_and_install_dependencies("autodiscovery")
    device = autodiscovery(logging.getLogger(__name__))
    device.engine = mocker.MagicMock()
    device.engine.recheck = mocker.AsyncMock()
    device.engine.alternative_to = lambda candidate: ""
    device.engine.candidates = {
        s: {"id": s, "status": s, "device": "d", "create": print}
        for s in ("new", "ignored", "exists", "created", "checking")
    }
    listed = json.loads(await device.get_candidates({}, {}))
    device.engine.recheck.assert_awaited_once()
    assert [c["id"] for c in listed] == ["new", "ignored", "exists", "created"]
    assert listed[2] == {"id": "exists", "status": "exists", "device": "d"}


@pytest.mark.asyncio
async def test_ignore_and_unignore(engine, fhem_mock):
    candidate, rule = cast_candidate(engine)
    engine.shown.add(candidate["id"])
    await engine.found(candidate, rule)
    await engine.ignore(candidate["id"])
    assert engine.open_candidates() == []
    assert candidate["id"] in engine.ignored
    await engine.unignore(candidate["id"])
    assert [c["id"] for c in engine.open_candidates()] == [candidate["id"]]


@pytest.mark.asyncio
async def test_create_quotes_define_arguments(engine, fhem_mock):
    candidate, rule = cast_candidate(engine)
    engine.shown.add(candidate["id"])
    await engine.found(candidate, rule)
    ret = await engine.create({"NAME": "x"}, candidate["id"], "", {})
    assert ret == ""
    assert fhem_mock[1] == ['Living_Room fhempy googlecast "Living Room"']
    assert candidate["status"] == engine_module.STATUS_CREATED
    # the popup links to the new device
    assert candidate["device"] == "Living_Room"


@pytest.mark.asyncio
async def test_get_device_of_created_candidate(mocker):
    from fhempy.lib.autodiscovery.autodiscovery import autodiscovery
    from fhempy.lib.pkg_installer import check_and_install_dependencies

    await check_and_install_dependencies("autodiscovery")
    device = autodiscovery(logging.getLogger(__name__))
    device.engine = mocker.MagicMock()
    device.engine.candidates = {"mqtt:x": {"device": "MQTT2_Lamp"}, "mqtt:y": {}}
    assert await device.get_device({}, {"id": "mqtt:x"}) == "MQTT2_Lamp"
    assert await device.get_device({}, {"id": "mqtt:y"}) == ""
    assert await device.get_device({}, {"id": "unknown"}) == ""


@pytest.mark.asyncio
async def test_get_device_of_added_resident_and_tag(mocker):
    from fhempy.lib.autodiscovery import residents
    from fhempy.lib.autodiscovery.autodiscovery import autodiscovery
    from fhempy.lib.pkg_installer import check_and_install_dependencies

    await check_and_install_dependencies("autodiscovery")
    device = autodiscovery(logging.getLogger(__name__))
    device.hash = {"NAME": "autodiscovery"}
    device.engine = mocker.MagicMock()
    device.engine.candidates = {}
    mocker.patch.object(
        residents, "create_resident", mocker.AsyncMock(return_value=("", "rr_Anna"))
    )
    mocker.patch.object(
        residents,
        "create_tag",
        mocker.AsyncMock(return_value=("", "presence_Keys")),
    )
    assert await device.set_addResident({}, {"person": "Anna", "mac": "x"}) == ""
    assert await device.set_addTag({}, {"title": "Keys", "address": "y"}) == ""
    # the dialogs link to the new devices
    assert await device.get_device({}, {"id": "resident"}) == "rr_Anna"
    assert await device.get_device({}, {"id": "tag"}) == "presence_Keys"


@pytest.mark.asyncio
async def test_create_requires_params(engine, fhem_mock):
    values = {"txt": {"sf": "1", "id": "AA:BB"}, "name": "Velux"}
    entry, rule = next(catalog.match_mdns(engine.catalog, "_hap._tcp.local.", values))
    candidate = catalog.candidate(entry, rule, values, "mdns")
    engine.shown.add(candidate["id"])
    await engine.found(candidate, rule)
    ret = await engine.create({"NAME": "x"}, candidate["id"], "", {})
    assert ret.startswith("Please fill in")
    ret = await engine.create({"NAME": "x"}, candidate["id"], "", {0: "123-45-678"})
    assert ret == ""
    assert fhem_mock[1] == ["Velux fhempy homekit AA:BB 123-45-678"]


@pytest.mark.asyncio
async def test_create_with_set_uses_existing_controller(engine, fhem_mock, mocker):
    commands = fhem_mock[0]

    async def send(hash, cmd):
        commands.append(cmd)
        if "FHEMPYTYPE} // '') eq" in cmd:
            return "matter_ctrl"
        return ""

    mocker.patch.object(engine_module.fhem, "sendCommandHash", side_effect=send)
    values = {"address": "AA:BB"}
    entry, rule = next(
        catalog.match_ble(
            engine.catalog,
            "",
            {},
            {"0000fff6-0000-1000-8000-00805f9b34fb"},
            -50,
        )
    )
    candidate = catalog.candidate(entry, rule, values, "ble")
    engine.shown.add(candidate["id"])
    await engine.found(candidate, rule)
    ret = await engine.create({"NAME": "x"}, candidate["id"], "", {0: "3497-011-2332"})
    assert ret == ""
    assert "set matter_ctrl pair_new_device 3497-011-2332" in commands[-1]
    assert fhem_mock[1] == []


@pytest.mark.asyncio
async def test_report_calls_create_callback(engine, fhem_mock):
    created = []

    async def create():
        created.append(True)
        return ""

    await engine.report("mqtt_ha_discovery", "0x1234", "Kitchen plug", "MQTT", create)
    candidate = engine.candidates["mqtt_ha_discovery:0x1234"]
    assert candidate["status"] == engine_module.STATUS_NEW
    assert await engine.create({"NAME": "x"}, candidate["id"], "", {}) == ""
    assert created == [True]


@pytest.mark.asyncio
async def test_not_running_ignores_found(engine, fhem_mock):
    engine.running = False
    candidate, rule = cast_candidate(engine)
    await engine.found(candidate, rule)
    assert engine.candidates == {}


def test_define_arg():
    assert define_arg("abc") == "abc"
    assert define_arg("Living Room") == '"Living Room"'
    assert define_arg('a"b') == '"a\\"b"'


@pytest.mark.asyncio
async def test_frontend_update_while_checking_if_device_exists(engine, mocker):
    # the frontend reads the candidates while FHEM answers the exists check
    started = asyncio.Event()
    answer = asyncio.Event()

    async def send(hash, cmd):
        if "return '';;" in cmd:
            started.set()
            await answer.wait()
            return ""
        return ""

    mocker.patch.object(engine_module.fhem, "sendCommandHash", side_effect=send)
    candidate, rule = cast_candidate(engine)
    engine.shown.add(candidate["id"])
    task = asyncio.create_task(engine.found(candidate, rule))
    await started.wait()
    assert engine.open_candidates() == []
    answer.set()
    await task
    assert [c["id"] for c in engine.open_candidates()] == [candidate["id"]]


@pytest.mark.asyncio
async def test_failed_exists_check_is_retried(engine, mocker):
    async def send(hash, cmd):
        raise ConnectionError("FHEM gone")

    mocker.patch.object(engine_module.fhem, "sendCommandHash", side_effect=send)
    candidate, rule = cast_candidate(engine)
    with pytest.raises(ConnectionError):
        await engine.found(candidate, rule)
    assert engine.candidates == {}


@pytest.mark.asyncio
async def test_detail_page_shows_bluez_command(mocker):
    from fhempy.lib.autodiscovery.autodiscovery import autodiscovery
    from fhempy.lib.pkg_installer import check_and_install_dependencies

    await check_and_install_dependencies("autodiscovery")
    from fhempy.lib.core import ble_scanner

    device = autodiscovery(logging.getLogger(__name__))
    device.engine = mocker.MagicMock()
    device.engine.ble_scanner.passive_problem = ""
    assert device.ble_warning_html() == ""
    device.engine.ble_scanner.passive_problem = "experimental"
    warning = device.ble_warning_html()
    assert "--experimental" in device.ble_warning()
    assert "Copy command" in warning
    assert "fhempy-experimental.conf" in warning
    assert html.escape(ble_scanner.EXPERIMENTAL_COMMAND) in warning
    device.engine.ble_scanner.passive_problem = "kernel"
    assert "Copy command" not in device.ble_warning_html()


@pytest.mark.asyncio
async def test_create_tag_returns_device_name(fhem_mock, mocker):
    from fhempy.lib.autodiscovery import residents

    mocker.patch.object(residents.fhem, "CommandAttr", mocker.AsyncMock())
    ret = await residents.create_tag({"NAME": "x"}, "Keys", "AA:BB")
    assert ret == ("", "presence_Keys")
    assert fhem_mock[1] == ["presence_Keys fhempy ble_presence AA:BB"]


# runs the exists command like BindingsIo: the command comes as JSON from
# fhempy (decoded in non-utf8 mode), DEF are UTF-8 bytes like in FHEM
_PERL_EXISTS_HARNESS = r"""
use strict; use warnings; use JSON;
our %defs = (
  cast1 => { FHEMPYTYPE => 'googlecast', DEF => "googlecast K\xc3\xbcche" },
  cast2 => { FHEMPYTYPE => 'googlecast', DEF => 'googlecast "Living Room"' },
  esp1 => { FHEMPYTYPE => 'esphome_device', DEF => 'esphome_device tv-plug.local:6054 k=' },
);
sub main::ReadingsVal { return "" }
%main::defs = %defs;
local $/; my $msg = JSON->new->allow_nonref->decode(<STDIN>);
my $ret = eval $msg->{command}; die $@ if $@;
print $ret;
"""


def _perl_exists(value, module="googlecast", word=False):
    import shutil
    import subprocess

    if shutil.which("perl") is None:
        pytest.skip("perl not installed")
    msg = json.dumps(
        {"command": engine_module.exists_cmd(module, value, word)},
        ensure_ascii=False,
    ).encode("utf-8")
    return subprocess.run(
        ["perl", "-e", _PERL_EXISTS_HARNESS],
        input=msg,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")


def test_exists_finds_device_with_umlaut_in_definition():
    assert _perl_exists("Küche") == "cast1"
    assert _perl_exists("KüCHE") == "cast1"


def test_exists_is_case_insensitive():
    assert _perl_exists("living room") == "cast2"
    assert _perl_exists("Bedroom") == ""


def test_exists_word_ignores_parts_of_names():
    assert _perl_exists("TV-plug.local", "esphome_device", word=True) == "esp1"
    assert _perl_exists("plug.local", "esphome_device") == "esp1"
    assert _perl_exists("plug.local", "esphome_device", word=True) == ""
    assert _perl_exists("tv-plug.loc", "esphome_device", word=True) == ""


@pytest.mark.asyncio
async def test_create_sends_result_with_device_to_the_dialog(mocker):
    """FHEM gets the reply of the set before the device exists, the dialog
    gets the name of the new device for the link from the event."""
    from fhempy.lib import fhem as fhem_module
    from fhempy.lib.autodiscovery import residents
    from fhempy.lib.autodiscovery.autodiscovery import autodiscovery
    from fhempy.lib.pkg_installer import check_and_install_dependencies

    await check_and_install_dependencies("autodiscovery")
    device = autodiscovery(logging.getLogger(__name__))
    device.hash = {"NAME": "autodiscovery"}
    device.engine = mocker.MagicMock()
    device.engine.candidates = {}

    async def create(hash, candidate_id, name, values):
        device.engine.candidates[candidate_id] = {"device": "Living_Room"}
        return ""

    device.engine.create = create
    device.engine.recreate = mocker.AsyncMock(return_value="MQTT device gone")
    run_js = mocker.patch.object(fhem_module, "FW_runJavascript", mocker.AsyncMock())
    mocker.patch.object(
        residents, "create_tag", mocker.AsyncMock(return_value=("", "presence_Keys"))
    )

    assert await device.set_create({}, {"id": "mdns:x"}) == ""
    js = run_js.call_args.args[1]
    assert js.startswith("if(window.fhempyDiscovery&&fhempyDiscovery.finished)")
    assert 'finished("autodiscovery","mdns:x",' in js
    assert '"device": "Living_Room"' in js and '"error": ""' in js

    # errors reach the dialog too, FHEM got an empty reply already
    assert await device.set_recreate({}, {"id": "mqtt:y"}) == "MQTT device gone"
    js = run_js.call_args.args[1]
    assert '"error": "MQTT device gone"' in js and '"device": ""' in js

    assert await device.set_addTag({}, {"title": "Keys", "address": "y"}) == ""
    assert '"tag",{"error": "", "device": "presence_Keys"}' in run_js.call_args.args[1]

    # an exception is reported and raised for the log
    device.engine.create = mocker.AsyncMock(side_effect=RuntimeError("boom"))
    with pytest.raises(RuntimeError):
        await device.set_create({}, {"id": "mdns:z"})
    assert '"error": "boom"' in run_js.call_args.args[1]


_PERL_BRIDGE_PORTS_HARNESS = r"""
use strict; use warnings; use JSON;
our %defs = (
  bridge1 => { FHEMPYTYPE => 'matter_bridge' },
  bridge2 => { FHEMPYTYPE => 'matter_bridge' },
  cast1 => { FHEMPYTYPE => 'googlecast' },
);
our %attr = (bridge2 => { port => '5560' });
sub main::AttrVal { my ($d, $a, $def) = @_; return $attr{$d}{$a} // $def }
%main::defs = %defs;
local $/; my $msg = JSON->new->allow_nonref->decode(<STDIN>);
my $ret = eval $msg->{command}; die $@ if $@;
print $ret;
"""


def test_bridge_ports_of_all_matter_bridges():
    import shutil
    import subprocess

    if shutil.which("perl") is None:
        pytest.skip("perl not installed")
    msg = json.dumps({"command": engine_module.bridge_ports_cmd()}).encode()
    out = subprocess.run(
        ["perl", "-e", _PERL_BRIDGE_PORTS_HARNESS],
        input=msg,
        capture_output=True,
        check=True,
    ).stdout.decode()
    assert sorted(out.split(",")) == ["5550", "5560"]


def test_is_local_address():
    assert engine_module.is_local_address("127.0.0.1")
    assert engine_module.is_local_address("::1")
    # TEST-NET-3, never an address of this computer
    assert not engine_module.is_local_address("203.0.113.7")
    assert not engine_module.is_local_address("no address")


def matter_values(discriminator, addresses, port=5550):
    return {
        "name": f"{discriminator:016X}",
        "host": "AABBCCDDEEFF",
        "ip": addresses[0],
        "addresses": addresses,
        "port": port,
        "type": "_matterc._udp.local.",
        "txt": {"CM": "2", "VP": "65521+32768", "D": str(discriminator)},
    }


async def found_matter(eng, mocker, values):
    info = mocker.MagicMock()
    info.async_request = mocker.AsyncMock(return_value=True)
    mocker.patch.object(engine_module, "AsyncServiceInfo", return_value=info)
    mocker.patch.object(engine_module, "mdns_values", return_value=values)
    eng._zeroconf = mocker.MagicMock()
    await eng.found_mdns("_matterc._udp.local.", values["name"])


@pytest.mark.asyncio
async def test_own_matter_bridge_is_never_offered(engine, mocker):
    async def send(hash, cmd):
        return "5550,5560" if "matter_bridge" in cmd else ""

    mocker.patch.object(engine_module.fhem, "sendCommandHash", side_effect=send)
    # every pairing mode opened by an app has a new random discriminator
    for discriminator in (1234, 3001):
        await found_matter(engine, mocker, matter_values(discriminator, ["127.0.0.1"]))
    assert engine.candidates == {}


@pytest.mark.asyncio
async def test_other_matter_devices_are_offered(engine, fhem_mock, mocker):
    # a Matter device on another computer, even on the same port
    await found_matter(engine, mocker, matter_values(1234, ["203.0.113.7"]))
    # a Matter device on this computer, but not on a port of a matter_bridge
    await found_matter(engine, mocker, matter_values(99, ["127.0.0.1"], port=5540))
    assert sorted(engine.candidates) == [
        "matter:65521+32768-1234",
        "matter:65521+32768-99",
    ]


@pytest.mark.asyncio
async def test_ble_monitor_device_named_after_its_model(engine, fhem_mock, mocker):
    """The suggested name comes from the model the BLE parser recognizes in
    the advertisement's data, not from a generic name."""
    from types import SimpleNamespace

    from fhempy.lib.pkg_installer import check_and_install_dependencies

    await check_and_install_dependencies("ble_monitor")
    mocker.patch.object(engine_module, "POPUP_DELAY", 0)
    await engine._load_describers()
    assert "ble_monitor" in engine._describers

    def adv(data):
        return SimpleNamespace(
            local_name="Govee_H5075_1234",
            service_uuids=[],
            service_data={},
            manufacturer_data={0xEC88: data},
            rssi=-50,
        )

    device = SimpleNamespace(address="aa:bb:cc:dd:ee:01", name="")
    # not the data of a known model yet: the sent name
    engine._ble_advertisement(device, adv(b"\x01\x02"))
    await asyncio.sleep(0.05)
    candidate = engine.candidates["ble_monitor:AA:BB:CC:DD:EE:01"]
    assert candidate["name"] == "Govee_H5075_1234"
    assert candidate["described"] is False
    # the model is recognized from a later advertisement
    govee = bytes([0x00, 0x03, 0x41, 0x2D, 0x64, 0x00])
    engine._ble_advertisement(device, adv(govee))
    await asyncio.sleep(0.05)
    assert candidate["name"] == catalog.device_name("Govee H5072/H5075", "")
    assert candidate["title"] == "Govee H5072/H5075"
    assert candidate["model"] == "Thermometer"
    assert candidate["described"] is True


def _ble_adv(local_name, manufacturer_data, rssi=-50):
    from types import SimpleNamespace

    return SimpleNamespace(
        local_name=local_name,
        service_uuids=[],
        service_data={},
        manufacturer_data=manufacturer_data,
        rssi=rssi,
    )


@pytest.mark.asyncio
async def test_ble_monitor_offers_every_device_its_parser_knows(
    engine, fhem_mock, mocker
):
    """Not only the few devices with an own matcher: every device the BLE
    parser recognizes from its data is offered, others are not."""
    from types import SimpleNamespace

    from fhempy.lib.pkg_installer import check_and_install_dependencies

    await check_and_install_dependencies("ble_monitor")
    mocker.patch.object(engine_module, "POPUP_DELAY", 0)
    await engine._load_describers()
    # ThermoPro TP357: 21.5 C, 45 %
    thermopro = SimpleNamespace(address="aa:bb:cc:dd:ee:02", name="")
    data = {0xD7C2: bytes([0x00, 0x2D, 0x22, 0x2C])}
    engine._ble_advertisement(thermopro, _ble_adv("TP357 (EE02)", data))
    # a device the parser doesn't know
    other = SimpleNamespace(address="aa:bb:cc:dd:ee:03", name="")
    engine._ble_advertisement(other, _ble_adv("Phone", {0x1234: b"\x01\x02\x03"}))
    await asyncio.sleep(0.05)
    candidate = engine.candidates["ble_monitor:AA:BB:CC:DD:EE:02"]
    assert candidate["name"] == "Thermopro_TP357"
    assert candidate["model"] == "Thermometer"
    assert "ble_monitor:AA:BB:CC:DD:EE:03" not in engine.candidates
    # the unknown device is checked again only after DESCRIBE_RETRY
    assert engine._may_describe("ble_monitor:AA:BB:CC:DD:EE:03") is False


@pytest.mark.asyncio
async def test_ble_monitor_steps_back_for_modules_with_own_rule(engine, fhem_mock):
    """A device another module has a rule for isn't offered by ble_monitor."""
    from types import SimpleNamespace

    from fhempy.lib.pkg_installer import check_and_install_dependencies

    await check_and_install_dependencies("ble_monitor")
    await engine._load_describers()
    device = SimpleNamespace(address="aa:bb:cc:dd:ee:04", name="")
    engine._ble_advertisement(device, _ble_adv("CHEFBBQ", {}))
    await asyncio.sleep(0.05)
    modules = {c["module"] for c in engine.candidates.values()}
    assert modules == {"chefbbq"}


# FHEM with an old BOSEST main device and two BOSEST speakers
_PERL_REPLACE_HARNESS = r"""
use strict; use warnings; use JSON;
our (%defs, %attr, %modules, @log);
%main::modules = (fhempy => { AttrFn => 'fhempy_Attr' });
%main::defs = (
  bosest => { TYPE => 'BOSEST', DEVICEID => '0' },
  kitchen => { TYPE => 'BOSEST', DEVICEID => 'A0B1C2D3E4F5', DEF => 'A0B1C2D3E4F5',
               READINGS => { mute => { VAL => 'on' } } },
  bath => { TYPE => 'BOSEST', DEVICEID => '112233445566' },
);
%main::attr = (
  kitchen => { room => 'Kitchen', userattr => 'myattr', myattr => 'x',
               channel_07 => 'Radio|stationurl|/v1/x|TUNEIN|', IODev => 'old' },
);
sub main::AttrVal { my ($d, $a, $def) = @_; return $main::attr{$d}{$a} // $def }
sub main::CommandDelete { my (undef, $d) = @_; push @log, "delete $d";
  delete $main::defs{$d}; delete $main::attr{$d}; return undef }
sub main::CommandDefine { my (undef, $d) = @_;
  my ($n, $t) = split / /, $d;
  # the attributes are there already when the module starts
  push @log, "define $d (" . join(',', sort keys %{$main::attr{$n}}) . ")";
  if ($t eq 'broken') { delete $main::attr{$n}; return 'no such module' }
  $main::defs{$n} = { TYPE => $t }; return undef }
sub main::CommandAttr { my (undef, $a) = @_;
  $a =~ s/^-silent //;
  my ($d, $k, $v) = split / /, $a, 3;
  my $asked = $main::modules{$main::defs{$d}{TYPE}}{AttrFn} ? ' asks module' : '';
  # like FHEM: only known attributes of the BOSEST main device
  return "unknown attribute $k" if ($d eq 'bosest' && !$main::known{$k});
  push @log, "attr $a$asked";
  $main::attr{$d}{$k} = $v; return undef }
sub main::addToDevAttrList { $main::known{$_[1]} = 1 }
sub main::CallFn { push @log, "$_[1] $_[0]"; return undef }
sub main::RemoveInternalTimer { push @log, "timers $_[0]{DEVICEID}" }
sub main::removeFromNtfyHash { }
sub main::setKeyValue { $main::kv{$_[0]} = $_[1]; return undef }
sub main::getKeyValue { return (undef, $main::kv{$_[0]}) }
sub main::toJSON { return JSON->new->canonical->allow_nonref->encode($_[0]) }
sub main::CommandDeleteAttr { my ($d, $k) = split / /, $_[1];
  push @log, "deleteattr $_[1]"; delete $main::attr{$d}{$k}; return undef }
local $/; my $msg = JSON->new->allow_nonref->decode(<STDIN>);
for my $cmd (@{$msg->{commands}}) {
  my $ret = eval $cmd; die $@ if $@; push @log, "ret $ret";
}
print join("\n", @log);
"""


def _perl_run(commands):
    import shutil
    import subprocess

    if shutil.which("perl") is None:
        pytest.skip("perl not installed")
    msg = json.dumps({"commands": commands}).encode("utf-8")
    return (
        subprocess.run(
            ["perl", "-e", _PERL_REPLACE_HARNESS],
            input=msg,
            capture_output=True,
            check=True,
        )
        .stdout.decode("utf-8")
        .splitlines()
    )


def test_switch_over_keeps_name_and_attributes():
    from fhempy.lib.bose_soundtouch import discovery

    legacy = {"type": "BOSEST", "internal": "DEVICEID", "value": "a0b1c2d3e4f5"}
    log = _perl_run(
        [
            engine_module.legacy_cmd(legacy),
            replace_cmd(
                "kitchen",
                "BOSEST",
                "fhempy bose_soundtouch A0B1C2D3E4F5",
                discovery.release_cmd(),
            ),
            discovery.replaced_cmd("kitchen", "A0B1C2D3E4F5"),
            "join(',', map { \"$_=$main::attr{kitchen}{$_}\" } "
            "sort keys %{$main::attr{kitchen}})",
            # the second speaker: afterwards the BOSEST main device is gone
            replace_cmd("bath", "BOSEST", "fhempy bose_soundtouch 112233445566"),
            discovery.replaced_cmd("bath", "112233445566"),
        ]
    )
    assert log[0] == "ret kitchen"
    assert log[1:4] == [
        "UndefFn kitchen",
        "timers A0B1C2D3E4F5",
        "define kitchen fhempy bose_soundtouch A0B1C2D3E4F5 "
        "(channel_07,myattr,room,userattr)",
    ]
    # no delete command: structure, readingsGroup and LightScene would drop it
    assert "delete kitchen" not in log
    # FHEM prepares e.g. userReadings in the attr command, fhempy isn't asked
    assert [line for line in log if line.startswith("attr kitchen")] == [
        "attr kitchen userattr myattr",
        "attr kitchen channel_07 Radio|stationurl|/v1/x|TUNEIN|",
        "attr kitchen myattr x",
        "attr kitchen room Kitchen",
    ]
    assert (
        "ret channel_07=Radio|stationurl|/v1/x|TUNEIN|,myattr=x,room=Kitchen,"
        "userattr=myattr"
    ) in log
    assert "attr bosest ignoreDeviceIDs A0B1C2D3E4F5" in log
    assert log[-2:] == ["delete bosest", "ret "]
    assert _perl_run(
        [replace_cmd("nothing", "BOSEST", "fhempy bose_soundtouch X")]
    ) == ["ret nothing is no BOSEST device (anymore)"]


def test_way_back_to_bosest():
    from fhempy.lib.bose_soundtouch import discovery, progress

    device_id, other = "A0B1C2D3E4F5", "112233445566"

    def switch(name, value):
        definition = f"fhempy bose_soundtouch {value}"
        return [
            replace_cmd(name, "BOSEST", definition),
            discovery.replaced_cmd(name, value),
        ]

    log = _perl_run(
        [
            *switch("kitchen", device_id),
            progress.origin_cmd(device_id),
            "$main::attr{kitchen}{local_cloud} = 'on'",
            progress.main_missing_cmd(),
            progress.back_cmd("kitchen", device_id),
            progress.origin_cmd(device_id),
            "join(',', sort keys %{$main::attr{kitchen}})",
            # the main device is gone after the last speaker, but remembered
            "$main::attr{bosest}{staticIPs} = '192.0.2.1'",
            "$main::defs{kitchen}{DEVICEID} = 0; delete $main::defs{kitchen}",
            *switch("bath", other),
            progress.main_missing_cmd(),
        ]
    )
    assert 'ret {"bosest":"yes","left":["bath"]}' in log
    assert "ret exists" in log
    # BOSEST doesn't take a speaker its main device ignores
    back = log.index("deleteattr bosest ignoreDeviceIDs")
    assert any(
        line.startswith(f"define kitchen BOSEST {device_id}") for line in log[back:]
    )
    assert 'ret {"bosest":"no","left":["bath"]}' in log
    assert "ret channel_07,myattr,room,userattr" in log
    assert log[-1] == 'ret {"attr":{"staticIPs":"192.0.2.1"},"name":"bosest"}'


def test_switch_over_keeps_readings_and_module_functions():
    log = _perl_run(
        [
            replace_cmd("kitchen", "BOSEST", "fhempy bose_soundtouch X"),
            "$main::defs{kitchen}{READINGS}{mute}{VAL}",
            "$main::modules{fhempy}{AttrFn}",
        ]
    )
    assert log[-2:] == ["ret on", "ret fhempy_Attr"]


def test_failed_switch_over_restores_the_old_device():
    log = _perl_run(
        [
            replace_cmd("kitchen", "BOSEST", "broken X"),
            "$main::defs{kitchen}{TYPE} . $main::defs{kitchen}{READINGS}{mute}{VAL}",
            "$main::attr{kitchen}{room} . $main::attr{kitchen}{IODev}",
        ]
    )
    assert "ret no such module" in log
    assert any(line.startswith("define kitchen BOSEST A0B1C2D3E4F5") for line in log)
    assert log[-2:] == ["ret BOSESTon", "ret Kitchenold"]


@pytest.mark.asyncio
async def test_old_module_device_is_offered_as_switch_over(engine, mocker):
    commands = []

    async def send(hash, cmd):
        commands.append(cmd)
        if "{TYPE} // '') ne $t" in cmd and "CommandDefine" not in cmd:
            return "kitchen"
        return ""

    mocker.patch.object(engine_module.fhem, "sendCommandHash", side_effect=send)
    entry = next(e for e in engine.catalog if e["module"] == "bose_soundtouch")
    rule = entry["rules"][0]
    values = {
        "ip": "1.2.3.4",
        "device_id": "A0B1C2D3E4F5",
        "title": "Kitchen",
        "model": "ST 10",
    }
    candidate = catalog.candidate(entry, rule, values, "search")
    await engine.found(candidate, rule)
    found = engine.candidates["bose_soundtouch:A0B1C2D3E4F5"]
    assert found["replaces"] == "kitchen" and found["name"] == "kitchen"
    # clicked in two browsers at the same time: only one device
    clicks = [engine.create({"NAME": "ad"}, found["id"], "", {}) for _ in range(2)]
    assert await asyncio.gather(*clicks) == ["", ""]
    assert len([c for c in commands if "kitchen_2" in c or "$def" in c]) == 1
    assert any(
        "CommandDefine(undef" in c and "fhempy bose_soundtouch A0B1C2D3E4F5" in c
        for c in commands
    )
    assert any("ignoreDeviceIDs" in c for c in commands)
    assert found["device"] == "kitchen" and found["status"] == "created"


@pytest.mark.asyncio
@pytest.mark.parametrize("by_click", [True, False])
async def test_switched_over_by_the_doctor(engine, mocker, by_click):
    """The offered switch over was done somewhere else: no second device."""
    commands = []
    in_fhem = {"legacy": "kitchen", "new": ""}

    async def send(hash, cmd):
        commands.append(cmd)
        if "{TYPE} // '') ne $t" in cmd and "CommandDefine" not in cmd:
            return in_fhem["legacy"]
        if "{FHEMPYTYPE} // '') ne $m" in cmd:
            return in_fhem["new"]
        return ""

    mocker.patch.object(engine_module.fhem, "sendCommandHash", side_effect=send)
    define = mocker.patch.object(engine_module.fhem, "CommandDefine")
    entry = next(e for e in engine.catalog if e["module"] == "bose_soundtouch")
    rule = entry["rules"][0]
    values = {"ip": "1.2.3.4", "device_id": "A0B1C2D3E4F5", "title": "Kitchen"}
    candidate = catalog.candidate(entry, rule, dict(values, model="ST"), "search")
    await engine.found(candidate, rule)
    found = engine.candidates["bose_soundtouch:A0B1C2D3E4F5"]
    await engine.recheck()
    assert found["status"] == "new" and found["replaces"] == "kitchen"
    in_fhem.update(legacy="", new="kitchen")
    if by_click:
        assert await engine.create({"NAME": "ad"}, found["id"], "", {}) == ""
    else:
        await engine.recheck()
    assert found["status"] == "exists" and found["device"] == "kitchen"
    assert "replaces" not in found
    define.assert_not_called()
    assert not any("CommandDefine" in c for c in commands)


@pytest.mark.asyncio
async def test_first_frontend_gets_state_right_away(mocker):
    """A new autodiscovery device must not keep the state of the module
    installation until the first device is found."""
    eng = Engine(logging.getLogger(__name__))
    start = mocker.patch.object(eng, "start", autospec=True)

    async def started():
        eng.running = True

    start.side_effect = started
    frontend = FakeFrontend()
    await eng.add_frontend(frontend)
    assert start.await_count == 1
    assert frontend.changes == 1
    second = FakeFrontend()
    await eng.add_frontend(second)
    assert start.await_count == 1
    assert second.changes == 1


@pytest.mark.asyncio
async def test_detail_page_shows_devices_and_never_waits_for_fhem(mocker):
    """FHEM answers nothing while it waits for the detail page"""
    from fhempy.lib.autodiscovery.autodiscovery import autodiscovery

    device = autodiscovery(logging.getLogger(__name__))
    device.hash = {"NAME": "fhempy_discovery", "FHEMPYTYPE": "autodiscovery"}
    device.engine = mocker.MagicMock()
    device.engine.ble_scanner = None
    device._language = "DE"
    mocker.patch.object(device, "create_async_task", lambda c: c.close())
    mocker.patch("fhempy.lib.fhem.AttrVal", lambda *args: asyncio.Event().wait())
    page = await asyncio.wait_for(
        device.FW_detailFn(device.hash, ["WEB", "fhempy_discovery", "", {}], {}), 2
    )
    assert 'id="fhempyDiscoveryPage"' in page
    assert (
        'fhempyDiscovery.page("fhempy_discovery","#fhempyDiscoveryPage","DE")' in page
    )
