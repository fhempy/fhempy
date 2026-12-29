import asyncio
import base64
import json
import logging

import pytest
from tests.utils import mock_fhem
from tests.utils import catalog_fake

from fhempy.lib import fhem
from fhempy.lib.search import engine
from fhempy.lib.search.search import HIDDEN_ROOMS, build_catalog, search

logger = logging.getLogger(__name__)

DEVICES = {
    "wz_Lampe": {
        "TYPE": "MQTT2_DEVICE",
        "alias": "Stehlampe",
        "room": "Wohnzimmer,MQTT2",
        "readings": ["state", "brightness"],
        "sets": "on:noArg off:noArg toggle:noArg pct:slider,0,1,100",
        "gets": "",
        "attrs": "alias room devStateIcon",
    },
    "ku_Licht": {
        "TYPE": "HUEDevice",
        "alias": "Küche Decke",
        "room": "Küche",
        "readings": ["state", "pct"],
        "sets": "on off pct:slider,0,1,100",
        "gets": "",
        "attrs": "alias room",
        "genericDeviceType": "light",
    },
    "ku_Spot": {
        "TYPE": "HUEDevice",
        "alias": "Küche Spots",
        "room": "Küche",
        "readings": ["state"],
        "sets": "on off",
        "gets": "",
        "attrs": "alias room",
        "genericDeviceType": "light",
    },
    "Rollo_Bad": {
        "TYPE": "ZWave",
        "room": "Bad",
        "readings": ["state", "position"],
        "sets": "open close stop pct:slider,0,1,100",
        "gets": "config",
        "attrs": "alias",
    },
    "WEB": {"TYPE": "FHEMWEB"},
}


def catalog():
    return build_catalog(DEVICES)


def find(query, lang="DE"):
    return engine.search(catalog(), query, lang, HIDDEN_ROOMS)


def test_catalog():
    cat = catalog()
    assert [d["name"] for d in cat["devices"]] == [
        "ku_Licht",
        "ku_Spot",
        "Rollo_Bad",
        "wz_Lampe",
    ]
    assert cat["rooms"] == {"Bad": 1, "Küche": 2, "MQTT2": 1, "Wohnzimmer": 1}
    assert "HUEDevice" in cat["types"]
    lamp = cat["devices"][3]
    assert lamp["sets"][3] == {"cmd": "pct", "options": "slider,0,1,100"}
    assert lamp["attrs"] == ["alias", "room", "devStateIcon"]


def test_match_umlauts_and_word_starts():
    assert engine.match("kueche", "Küche") == 100
    assert engine.match("decke", "Küche Decke") == 75
    assert engine.match("lampe", "wz_LampeDecke") == 75
    assert engine.match("xyz", "Küche") == 0


def test_spoken_command():
    first = find("Küche Decke an")[0]
    assert first["kind"] == "action"
    assert first["go"] == {"cmd": "set ku_Licht on"}
    # the lights of a room at once
    first = find("Licht Küche aus")[0]
    assert first["go"] == {"cmd": "set ku_Licht,ku_Spot off"}
    first = find("Rollo Bad 50%")[0]
    assert first["go"] == {"cmd": "set Rollo_Bad pct 50"}
    first = find("Bad zu")[0]
    assert first["go"] == {"cmd": "set Rollo_Bad close"}


def test_devices_rooms_pages():
    results = find("Wohn")
    assert results[0]["kind"] == "room"
    assert results[0]["go"] == {"url": "?room=Wohnzimmer"}
    assert any(r.get("device") == "wz_Lampe" for r in results)
    assert find("stehlampe")[0]["go"] == {"url": "?detail=wz_Lampe"}
    assert find("event", "EN")[0]["title"] == "Event monitor"
    # technical rooms are not shown as room of a device
    lamp = next(r for r in find("stehlampe") if r["kind"] == "device")
    assert lamp["sub"].startswith("Wohnzimmer")


def test_readings_and_help():
    first = find("wz_Lampe:bri")[0]
    assert first["kind"] == "reading" and first["title"] == "wz_Lampe:brightness"
    assert any(r["kind"] == "reading" for r in find("brightness"))
    help_ = [r for r in find("HUEDevice") if r["kind"] == "help"]
    assert help_[0]["go"] == {"url": "/docs/commandref_DE.html#HUEDevice"}


def test_fhem_commands_complete():
    results = find("set ")
    assert results[0]["kind"] == "complete"
    assert {r["go"]["fill"] for r in results if r["kind"] == "complete"} >= {
        "set ku_Licht ",
        "set wz_Lampe ",
    }
    results = find("set ku_L")
    assert results[0]["go"] == {"fill": "set ku_Licht "}
    results = find("set ku_Licht ")
    assert [r["title"] for r in results if r["kind"] == "complete"] == [
        "on",
        "off",
        "pct",
    ]
    results = find("set wz_Lampe toggle")
    assert results[0] == {
        "kind": "command",
        "title": "set wz_Lampe toggle",
        "sub": "Befehl ausführen",
        "go": {"cmd": "set wz_Lampe toggle"},
        "score": 200,
    }
    assert find("attr wz_Lampe dev")[0]["go"] == {"fill": "attr wz_Lampe devStateIcon "}
    assert find("get Rollo_Bad ")[0]["go"] == {"fill": "get Rollo_Bad config "}
    assert find("list")[0]["kind"] == "command"


def completions(query):
    return [r["go"]["fill"] for r in find(query) if r["kind"] == "complete"]


def test_set_commands_by_alias():
    # the alias is what people know, FHEM needs the name
    assert completions("set Stehlampe ")[:3] == [
        "set wz_Lampe on ",
        "set wz_Lampe off ",
        "set wz_Lampe toggle ",
    ]
    assert completions("set stehlampe t")[0] == "set wz_Lampe toggle "
    run = [r for r in find("set Stehlampe toggle") if r["kind"] == "command"][0]
    assert run["go"] == {"cmd": "set wz_Lampe toggle"}
    assert find("set Stehlampe toggle")[0]["kind"] == "command"


def test_set_commands_without_space():
    # a complete device name shows its commands without typing a space
    assert find("set ku_Licht")[0]["kind"] == "complete"
    fills = completions("set ku_Licht")
    assert "set ku_Licht on " in fills and "set ku_Licht pct " in fills
    # an alias with several words
    assert "set ku_Licht pct " in completions("set Küche Decke ")
    assert completions("set Küche Decke p") == ["set ku_Licht pct "]


def test_set_values():
    assert completions("set Rollo_Bad pct")[:5] == [
        "set Rollo_Bad pct 0",
        "set Rollo_Bad pct 25",
        "set Rollo_Bad pct 50",
        "set Rollo_Bad pct 75",
        "set Rollo_Bad pct 100",
    ]
    assert completions("set Rollo_Bad pct 5")[0] == "set Rollo_Bad pct 50"
    # a complete value: Enter runs it
    assert find("set Rollo_Bad pct 50")[0]["kind"] == "command"
    assert find("set Rollo_Bad pct")[0]["kind"] == "complete"


def test_option_values_of_widgets():
    values = engine._option_values
    assert values("select,eco,comfort") == ["eco", "comfort"]
    assert values("eco,comfort") == ["eco", "comfort"]
    assert values("uzsuToggle,off,on") == ["off", "on"]
    assert values("multiple-strict,a,b") == ["a", "b"]
    assert values("selectnumbers,0,1,3,0,lin") == ["0", "1", "2", "3"]
    assert values("slider,10,0.5,12") == ["10", "10.5", "11", "11.5", "12"]
    assert values("knob,min:0,max:100,step:25") == ["0", "25", "50", "75", "100"]
    assert values("slider,0,1,1000") == ["0", "250", "500", "750", "1000"]
    for none in ("noArg", "textField", "textField-long", "colorpicker,RGB", "time", ""):
        assert values(none) == []


def test_widget_override():
    devices = {
        "plug": {
            "TYPE": "fhempy",
            "sets": "on off countdown",
            "widgetOverride": "countdown:select,0,60,3600 missing:select,a",
        }
    }
    sets = build_catalog(devices)["devices"][0]["sets"]
    assert sets == [
        {"cmd": "on", "options": ""},
        {"cmd": "off", "options": ""},
        {"cmd": "countdown", "options": "select,0,60,3600"},
    ]


def test_empty():
    assert find("") == []
    assert find("   ") == []


class FakeFhem:
    def __init__(self):
        self.commands = []
        self.lookup = {}

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if catalog_fake.is_catalog(cmd):
            return catalog_fake.answer(cmd, DEVICES)
        if "foreach my $w" in cmd:
            return json.dumps(self.lookup)
        if "getAllSets" in cmd:
            return json.dumps(DEVICES)
        if "ReadingsVal($d, 'state'" in cmd:
            return json.dumps({"ku_Licht": "on"})
        if "AttrVal('global', 'language'" in cmd:
            return "DE"
        return "ok"


def token_of(text, **extra):
    data = json.dumps(dict(q=text, **extra)).encode()
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


@pytest.mark.asyncio
async def test_module(mocker):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("search", None)
    mock_fhem.attributes["search"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    events = mocker.patch.object(
        fhem, "setEventDevices", mocker.AsyncMock(return_value=True)
    )
    module = search(logger)
    hash = {"NAME": "search", "FHEMPYTYPE": "search"}
    await module.Define(hash, ["search", "fhempy", "search"], {})
    for _ in range(100):
        if mock_fhem.readings["search"].get("state") == "ready":
            break
        await asyncio.sleep(0.05)
    assert mock_fhem.readings["search"]["devices"] == 4
    assert events.call_args[0][1] == ["global"]
    assert any(
        "/fhempy/search.js?search=search&lang=DE" in c and "FWEXT" in c
        for c in fake.commands
    )

    token = base64.urlsafe_b64encode(json.dumps({"q": "küche decke"}).encode())
    answer = json.loads(
        await module.get_query(hash, {"data": token.decode().rstrip("=")})
    )
    assert answer["lang"] == "DE"
    first = answer["results"][0]
    assert first["device"] == "ku_Licht" and first["state"] == "on"
    assert "error" in json.loads(await module.get_query(hash, {"data": "a=b"}))
    # a long command runs as a whole, never only its beginning
    line = "attr wz_Lampe comment " + "x" * 400 + "; { 1 }"
    token = base64.urlsafe_b64encode(json.dumps({"q": line}).encode())
    answer = json.loads(
        await module.get_query(hash, {"data": token.decode().rstrip("=")})
    )
    assert [r["go"] for r in answer["results"]] == [{"cmd": line}]

    # typing a word: language and states are not asked with every key
    def asked(what):
        return sum(what in c for c in fake.commands)

    states, langs = asked("ReadingsVal($d, 'state'"), asked("'language'")
    for text in ("k", "kü", "küc", "küche"):
        await module.get_query(hash, {"data": token_of(text)})
    assert asked("'language'") == langs
    assert asked("ReadingsVal($d, 'state'") <= states + 1
    # after a command the box asks for fresh states
    before = asked("ReadingsVal($d, 'state'")
    answer = json.loads(
        await module.get_query(hash, {"data": token_of("küche", fresh=1)})
    )
    assert asked("ReadingsVal($d, 'state'") == before + 1
    assert any(r.get("state") == "on" for r in answer["results"])

    # a change in FHEM builds the list again
    count = sum("getAllSets" in c for c in fake.commands)
    mocker.patch("fhempy.lib.search.search.REBUILD_DELAY", 0)
    await fhem.dispatch_event("global", "DEFINED newdev")
    await fhem.dispatch_event("global", "ATTR wz_Lampe room Bad")
    await asyncio.sleep(0.1)
    reads = [c for c in fake.commands if "getAllSets" in c][count:]
    assert len(reads) == 1
    # only the changed devices are read again, not all
    assert "foreach my $d ('newdev','wz_Lampe')" in reads[0]

    await module.Undefine(hash)
    assert any("delete $data{FWEXT}" in c for c in fake.commands)


@pytest.mark.asyncio
async def test_catalog_is_built_outside_the_event_loop(mocker):
    """Building the list of many devices blocked the event loop (and FHEM)
    for about a second on a Raspberry Pi."""
    import threading

    from fhempy.lib.search import search as search_module

    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("search", None)
    mock_fhem.attributes["search"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    threads = []
    original = search_module.build_catalog

    def build(devices):
        threads.append(threading.current_thread())
        return original(devices)

    mocker.patch.object(search_module, "build_catalog", build)
    module = search(logger)
    hash = {"NAME": "search", "FHEMPYTYPE": "search"}
    await module.Define(hash, ["search", "fhempy", "search"], {})
    for _ in range(100):
        if mock_fhem.readings["search"].get("state") == "ready":
            break
        await asyncio.sleep(0.05)
    assert mock_fhem.readings["search"]["devices"] == 4
    assert threads and threading.main_thread() not in threads
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_device_is_read_when_the_list_misses_it(mocker):
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    module = search(logger)
    module.hash = {"NAME": "search"}
    module.refresh = mocker.Mock()
    devices = dict(DEVICES)
    # set commands were not ready when the list was read
    devices["plug"] = {"TYPE": "fhempy", "alias": "Garage", "sets": ""}
    cat = build_catalog(devices)
    fake.lookup = {
        "plug": dict(
            devices["plug"],
            sets="on off countdown",
            widgetOverride="countdown:select,0,60",
        )
    }
    cat = await module.with_command_device(cat, "set Garage ")
    assert [r["go"].get("fill") for r in engine.search(cat, "set Garage ", "DE")][
        :3
    ] == [
        "set plug on ",
        "set plug off ",
        "set plug countdown ",
    ]
    assert [
        r["go"].get("fill") for r in engine.search(cat, "set Garage countdown", "DE")
    ][:2] == ["set plug countdown 0", "set plug countdown 60"]
    assert not module.refresh.called
    # a device which is not in the list at all, asked once in a while
    fake.lookup = {"new": {"TYPE": "dummy", "sets": "on off"}}
    cat = await module.with_command_device(cat, "set new ")
    assert module.refresh.called
    assert engine.resolve_device(cat, "new")["sets"][0]["cmd"] == "on"
    lookups = sum("foreach my $w" in c for c in fake.commands)
    await module.with_command_device(cat, "set nothing ")
    await module.with_command_device(cat, "set nothing ")
    assert sum("foreach my $w" in c for c in fake.commands) == lookups + 1


def test_all_lights_temperature_pages_and_readings():
    devices = dict(DEVICES)
    devices["hz_Bad"] = {
        "TYPE": "CUL_HM",
        "room": "Bad",
        "readings": ["state", "measured-temp", "batteryLevel"],
        "sets": "desired-temp:slider,5,0.5,30",
        "gets": "",
        "attrs": "alias",
        "genericDeviceType": "thermostat",
    }
    devices["rooms"] = {"TYPE": "fhempy", "FHEMPYTYPE": "home_organizer"}
    cat = build_catalog(devices)
    first = engine.search(cat, "alle Lichter aus", "DE")[0]
    assert first["go"]["cmd"] == "set ku_Licht,ku_Spot,wz_Lampe off"
    assert first["title"].startswith("Alle: 3 Geräte")
    first = engine.search(cat, "Heizung Bad 21,5", "DE")[0]
    assert first["go"]["cmd"] == "set hz_Bad desired-temp 21.5"
    first = engine.search(cat, "Räume", "DE")[0]
    assert first["title"] == "Räume einrichten"
    titles = [r["title"] for r in engine.search(cat, "batterie", "DE")]
    assert "hz_Bad: batteryLevel" in titles
    # a long text isn't a fuzzy hit of a short word
    assert all(
        r["title"] != "Konfiguration speichern"
        for r in engine.search(cat, "küche", "DE")
    )
    assert [
        r["sub"] for r in engine.search(cat, "Bad", "DE") if r["kind"] == "room"
    ] == ["2 Geräte"]


@pytest.mark.asyncio
async def test_devices_reading_only_sent_when_count_changes(mocker):
    """Every rebuild sent a 'devices' event, even with the same count. On a
    busy FHEM each event runs all notify listeners, so it costs CPU."""
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("search", None)
    mock_fhem.attributes["search"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    module = search(logger)
    hash = {"NAME": "search", "FHEMPYTYPE": "search"}
    await module.Define(hash, ["search", "fhempy", "search"], {})
    for _ in range(100):
        if mock_fhem.readings["search"].get("state") == "ready":
            break
        await asyncio.sleep(0.05)
    update = mocker.patch.object(fhem, "readingsSingleUpdate", mocker.AsyncMock())
    await module.build()
    await module.build()
    assert not any(c.args[1] == "devices" for c in update.call_args_list)

    module._devices_count = 3
    await module.build()
    assert [c.args[1:3] for c in update.call_args_list] == [("devices", 4)]
    await module.Undefine(hash)


def big_catalog(count=600):
    rooms = ["Küche", "Wohnzimmer", "Bad", "Büro", "Technik", "MQTT2"]
    devices = {}
    for i in range(count):
        name = f"{['wz', 'ku', 'bad'][i % 3]}_{['Lampe', 'Rollo', 'Sensor'][i % 3]}{i}"
        devices[name] = {
            "TYPE": ["MQTT2_DEVICE", "dummy", "HUEDevice"][i % 3],
            "alias": f"Gerät {i}" if i % 2 else "",
            "room": ",".join(rooms[i % 6 : i % 6 + 2]),
            "readings": ["state", "temperature", "battery", f"r{i % 7}"],
            "sets": "on:noArg off:noArg pct:slider,0,1,100 desired-temp:4,21",
            "gets": "",
            "attrs": "room alias",
        }
    return build_catalog(devices)


def test_same_results_with_kept_plain_forms():
    """plain forms, set lists and reading names are kept between queries:
    the second search of a text gives the same as the first"""
    cat = big_catalog()
    for text in (
        "ku",
        "küche",
        "lampe bad",
        "temperature",
        "batt",
        "bad 21",
        "alle lichter aus",
        "Gerät 1",
        "wz_Lampe0:",
        "technik",
    ):
        first = engine.search(cat, text, "DE", HIDDEN_ROOMS)
        assert engine.search(cat, text, "DE", HIDDEN_ROOMS) == first
    # a new catalog is not answered from the old one
    renamed = big_catalog(3)
    assert {r.get("device") for r in engine.search(renamed, "lampe", "DE")} <= {
        d["name"] for d in renamed["devices"]
    } | {None}


def test_reading_names_in_catalog_order():
    cat = big_catalog(30)
    found = engine.reading_name_results(cat, "battery", True)
    assert len(found) == 8
    names = [d["name"] for d in cat["devices"]]
    assert [names.index(r["device"]) for r in found] == sorted(
        names.index(r["device"]) for r in found
    )


def test_hidden_rooms_do_not_match():
    cat = big_catalog(12)

    def devices(hidden):
        found = engine.search(cat, "technik", "DE", hidden)
        return [r for r in found if r["kind"] == "device"]

    assert devices(HIDDEN_ROOMS)
    assert not devices(HIDDEN_ROOMS | {"technik"})


def test_search_is_fast():
    """every key of the search box asks: a big installation must not wait"""
    import time

    cat = big_catalog(900)
    engine.search(cat, "warm up", "DE", HIDDEN_ROOMS)
    start = time.perf_counter()
    for text in ("k", "kü", "küc", "küch", "küche", "küche l", "küche licht an"):
        engine.search(cat, text, "DE", HIDDEN_ROOMS)
    # was ~40 ms per key on a fast PC (0.3 s on a Pi), now ~2 ms
    assert (time.perf_counter() - start) / 7 < 0.02


def test_old_catalogs_are_not_kept():
    """what the search keeps per device goes away with its catalog"""
    import gc
    import weakref

    class Mark(str):
        pass

    marks = []
    for number in range(3):
        name = Mark(f"wz_Lampe{number}")
        marks.append(weakref.ref(name))
        cat = build_catalog(
            {name: {"TYPE": "dummy", "sets": "on off", "readings": ["state"]}}
        )
        del name
        assert engine.search(cat, "lampe", "DE")
    gc.collect()
    assert [mark() is None for mark in marks] == [True, True, False]


def test_devices_share_equal_lists():
    first, second, third, other = big_catalog(4)["devices"][:4]
    assert first["attrs"] is second["attrs"]
    assert first["sets"] is second["sets"]
    lists = {id(d["readings"]) for d in (first, second, third, other)}
    assert len(lists) == 4
