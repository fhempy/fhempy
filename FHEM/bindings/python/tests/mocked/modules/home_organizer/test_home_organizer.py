import asyncio
import base64
import json
import logging

import pytest
from tests.utils import mock_fhem
from tests.utils import catalog_fake

from fhempy.lib import fhem
from fhempy.lib.dashboard import model as dashboard_model
from fhempy.lib.home_organizer import classify, live
from fhempy.lib.home_organizer.home_organizer import home_organizer, overview, stem

logger = logging.getLogger(__name__)


def dev(name, room, type_="MQTT2_DEVICE", sets="on off", readings=None, **extra):
    info = {
        "NAME": name,
        "TYPE": type_,
        "FHEMPYTYPE": extra.pop("fhempytype", ""),
        "alias": extra.pop("alias", ""),
        "room": room,
        "sets": sets,
        "readings": readings if readings is not None else {"state": "on"},
        "attrs": {"genericDeviceType": extra.pop("gdt", "light")},
    }
    return info


def devices():
    items = [
        dev("ku_Decke", "Küche,Zigbee"),
        dev("ku_Spot", "Küche,Zigbee"),
        dev("wz_Lampe", "Wohnzimmer,Zigbee,MQTT2_DEVICE"),
        dev("Stehlampe", "Wohnzimmer,MQTT2_DEVICE"),
        dev("Lampe_Anna", "Anna"),
        dev("Licht_Anna", "Anna"),
        dev("bad_Licht", "Zigbee"),
        dev("HM_1A2B3C_Sw_01", "Flur"),
        dev("HM_1A2B3C_Sw_02", "Homematic"),
        dev("Steckdose1", "Favoriten", alias="Steckdose Garage"),
        dev("wz_Lampe2", "Favoriten,Wohnzimmer"),
        dev("ku_Radio", "Favoriten,Küche"),
        dev("Licht_Garten", "Garten,Favoriten"),
        dev("Rule1", "Regeln", type_="DOIF"),
        dev("Log1", "Regeln", type_="FileLog"),
        dev("Klingel", "Haustür"),
        dev("WEB", "", type_="FHEMWEB"),
        dev("tablets", "fhempy", type_="fhempy", fhempytype="dashboard"),
        dev("Lonely", ""),
        dev("Var1", "", type_="dummy", sets="", gdt="", readings={"state": "5"}),
    ]
    return {i["NAME"]: i for i in items}


def kinds(classes):
    return {r: c["kind"] for r, c in classes.items()}


def test_by_name():
    assert classify.by_name("Küche") == ("real", "name")
    assert classify.by_name("Kinderzimmer_Anna") == ("real", "name")
    assert classify.by_name("OG Bad") == ("real", "name")
    assert classify.by_name("1.OG") == ("real", "name")
    assert classify.by_name("Zigbee") == ("technical", "name")
    assert classify.by_name("Zigbee2MQTT") == ("technical", "name")
    assert classify.by_name("Batterien") == ("technical", "name")
    assert classify.by_name("Unsorted") == ("technical", "system")
    assert classify.by_name("MQTT2_DEVICE", {"MQTT2_DEVICE"}) == ("technical", "module")
    # short words only as whole words
    assert classify.by_name("Landhaus") == (None, "")
    assert classify.by_name("Halloween") == (None, "")
    assert classify.by_name("Technikraum") == ("real", "name")
    assert classify.by_name("Anna") == (None, "")


def test_classify():
    classes = classify.classify(devices(), {})
    result = kinds(classes)
    assert result["Küche"] == "real" and result["Wohnzimmer"] == "real"
    assert result["Zigbee"] == "technical" and result["MQTT2_DEVICE"] == "technical"
    assert result["Homematic"] == "technical"
    assert result["Regeln"] == "technical" and classes["Regeln"]["reason"] == "logic"
    assert result["fhempy"] == "technical"
    # nothing in the name, its own devices: a room (to be checked)
    assert result["Anna"] == "real" and classes["Anna"]["reason"] == "guess"
    assert not classes["Anna"]["sure"]
    assert result["Haustür"] == "real"
    # nothing in the name, devices are in real rooms too: a group
    assert (
        result["Favoriten"] == "technical"
        and classes["Favoriten"]["reason"] == "overlap"
    )
    # the user decides
    classes = classify.classify(devices(), {"Anna": "technical", "Favoriten": "real"})
    assert kinds(classes)["Anna"] == "technical"
    assert classes["Favoriten"]["reason"] == "user" and classes["Favoriten"]["sure"]


def test_moved_and_renamed():
    infos = devices()
    classes = classify.classify(infos, {})
    info = infos["wz_Lampe"]
    assert classify.moved(info, classes, "Küche") == "Küche,Zigbee,MQTT2_DEVICE"
    assert classify.moved(info, classes, "") == "Zigbee,MQTT2_DEVICE"
    assert classify.moved(infos["Lonely"], classes, "Bad") == "Bad"
    assert (
        classify.renamed(info, "Wohnzimmer", "Living") == "Living,Zigbee,MQTT2_DEVICE"
    )
    assert classify.clean_room("Bad, OG") is None
    assert classify.clean_room(" Bad ") == "Bad"


def test_overview():
    infos = devices()
    classes = classify.classify(infos, {})
    data = overview(infos, classes)
    rooms = {r["name"]: r for r in data["rooms"]}
    assert "Zigbee" not in rooms and "Küche" in rooms
    assert [d["id"] for d in rooms["Küche"]["devices"]] == [
        "ku_Decke",
        "ku_Radio",
        "ku_Spot",
    ]
    unassigned = {d["id"]: d for d in data["unassigned"]}
    # logic, dummies and tools need no room
    assert set(unassigned) == {
        "bad_Licht",
        "HM_1A2B3C_Sw_02",
        "Lonely",
        "Steckdose1",
    }
    assert unassigned["HM_1A2B3C_Sw_02"]["suggestion"] == "Flur"
    assert unassigned["HM_1A2B3C_Sw_02"]["why"] == "sibling"
    assert unassigned["bad_Licht"]["groups"] == ["Zigbee"]
    assert unassigned["Lonely"]["suggestion"] == ""
    assert stem("HM_1A2B3C_Sw_01") == "HM_1A2B3C_Sw"


def test_dashboard_hides_technical_rooms():
    try:
        dashboard_model.set_technical_rooms(["Zigbee", "Favoriten"])
        info = {"room": "Favoriten,Küche,Zigbee,hidden"}
        assert dashboard_model.rooms_of(info) == ["Küche"]
        assert dashboard_model.clean_room("Zigbee") is None
    finally:
        dashboard_model.set_technical_rooms([])
    assert dashboard_model.rooms_of({"room": "Zigbee"}) == ["Zigbee"]


class FakeFhem:
    def __init__(self):
        self.devices = devices()
        self.commands = []

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if catalog_fake.is_catalog(cmd):
            return catalog_fake.answer(cmd, self.devices)
        if "gateways =>" in cmd:
            return json.dumps({"devices": self.devices, "gateways": []})
        if cmd.startswith("CommandAttr"):
            args = cmd[cmd.index("'") + 1 : cmd.rindex("'")]
            name, _, value = args.partition(" room ")
            self.devices[name]["room"] = value
            return ""
        if cmd.startswith("CommandDeleteAttr"):
            name = cmd.split("'")[1].split(" ")[0]
            self.devices[name]["room"] = ""
            return ""
        if cmd.startswith("my %w = "):
            return json.dumps(
                {n: d["readings"] for n, d in self.devices.items() if f"'{n}'" in cmd}
            )
        if "AttrVal('global', 'language'" in cmd:
            return "DE"
        return ""


def token(data):
    return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")


@pytest.mark.asyncio
async def test_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("rooms", None)
    mock_fhem.attributes["rooms"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    module = home_organizer(logger)
    hash = {"NAME": "rooms", "FHEMPYTYPE": "home_organizer"}
    await module.Define(hash, ["rooms", "fhempy", "home_organizer"], {})
    for _ in range(100):
        if "technical_rooms" in mock_fhem.readings["rooms"]:
            break
        await asyncio.sleep(0.05)
    readings = mock_fhem.readings["rooms"]
    assert "Zigbee" in readings["technical_rooms"].split(",")
    assert "Küche" in readings["rooms"].split(",")
    assert readings["unassigned"] == 4
    menu = [c for c in fake.commands if "home_organizer_menu.js" in c][-1]
    assert "tech=Favoriten%2CHomematic%2CMQTT2_DEVICE" in menu and "lang=DE" in menu
    assert any("set $d refresh" in c for c in fake.commands)

    # page: move a device, technical rooms stay
    answer = json.loads(
        await module.set_apply(
            hash,
            {
                "data": token(
                    {"ops": [{"op": "move", "device": "bad_Licht", "room": "Bad"}]}
                )
            },
        )
    )
    assert answer["errors"] == []
    assert fake.devices["bad_Licht"]["room"] == "Bad,Zigbee"
    assert "Bad" in [r["name"] for r in answer["rooms"]]
    # into a technical group: refused
    answer = json.loads(
        await module.set_apply(
            hash,
            {
                "data": token(
                    {"ops": [{"op": "move", "device": "Lonely", "room": "Zigbee"}]}
                )
            },
        )
    )
    assert "technical group" in answer["errors"][0]

    # decisions are kept
    await module.set_room_kind(hash, {"room": "Anna", "kind": "technical"})
    assert "Anna" in mock_fhem.readings["rooms"]["technical_rooms"].split(",")
    stored = json.loads(
        (tmp_path / ".fhempy" / "home_organizer" / "rooms.json").read_text()
    )
    assert stored["decisions"]["Anna"] == "technical"
    assert "unknown room" in await module.set_room_kind(
        hash, {"room": "Nope", "kind": "real"}
    )

    # an empty new room, then removed again
    answer = json.loads(
        await module.set_apply(
            hash,
            {
                "data": token(
                    {"ops": [{"op": "kind", "room": "Keller", "kind": "real"}]}
                )
            },
        )
    )
    assert any(r["name"] == "Keller" and not r["devices"] for r in answer["rooms"])
    answer = json.loads(
        await module.set_apply(
            hash,
            {
                "data": token(
                    {"ops": [{"op": "kind", "room": "Keller", "kind": "auto"}]}
                )
            },
        )
    )
    assert not any(r["name"] == "Keller" for r in answer["rooms"])

    # rename
    await module.set_apply(
        hash,
        {
            "data": token(
                {"ops": [{"op": "rename", "from": "Wohnzimmer", "to": "Living"}]}
            )
        },
    )
    assert fake.devices["wz_Lampe"]["room"] == "Living,Zigbee,MQTT2_DEVICE"

    # suggestions
    result = await module.set_accept_suggestions(hash, {})
    assert result == "1 devices moved"
    assert fake.devices["HM_1A2B3C_Sw_02"]["room"] == "Flur,Homematic"

    await module.set_move(hash, {"device": "Lonely", "room": "Garten"})
    assert fake.devices["Lonely"]["room"] == "Garten"
    await module.set_move(hash, {"device": "Lonely", "room": ""})
    assert fake.devices["Lonely"]["room"] == ""

    # many devices at once, one unknown device doesn't stop the others
    async def apply(rid, *ops):
        data = token({"rid": rid, "ops": list(ops)})
        return json.loads(await module.set_apply(hash, {"data": data}))

    before = fake.devices["ku_Spot"]["room"]
    answer = await apply(
        "r1", {"op": "move", "devices": ["Lonely", "nope", "ku_Spot"], "room": "Loft"}
    )
    assert answer["errors"] == ["unknown device nope"]
    assert fake.devices["Lonely"]["room"] == "Loft"
    assert fake.devices["ku_Spot"]["room"] == "Loft,Zigbee"
    assert "Loft" in [r["name"] for r in answer["rooms"]]

    # needs no room: listed separately, kept, and not counted
    without = mock_fhem.readings["rooms"]["unassigned"]
    await module.set_needs_room(hash, {"device": "bad_Licht", "needed": "no"})
    await module.set_move(hash, {"device": "Lonely", "room": ""})
    await module.set_needs_room(hash, {"device": "Lonely", "needed": "no"})
    assert mock_fhem.readings["rooms"]["unassigned"] == without
    stored = json.loads(
        (tmp_path / ".fhempy" / "home_organizer" / "rooms.json").read_text()
    )
    assert "Lonely" in stored["no_room"]
    assert "Lonely" in [d["id"] for d in (await apply("r2"))["no_room"]]

    # technical groups: added to the others, rooms of the home are refused
    lonely = {"device": "Lonely", "member": "add", "group": "Car stuff"}
    was = fake.devices["Lonely"].get("room") or ""
    assert await module.set_group(hash, lonely) == ""
    assert "Car stuff" in fake.devices["Lonely"]["room"].split(",")
    assert module.decisions["Car stuff"] == "technical"
    assert "Lonely" in [d["id"] for d in (await apply("g1"))["no_room"]]
    assert "is a room" in await module.set_group(hash, {**lonely, "group": "Garten"})
    assert "unknown" in await module.set_group(hash, {**lonely, "device": "nope"})
    answer = await apply(
        "g2",
        {"op": "group", "devices": ["Lonely"], "room": "Car stuff", "member": False},
    )
    assert answer["errors"] == []
    assert (fake.devices["Lonely"].get("room") or "") == was
    await apply("g3", {"op": "undo", "rid": "g2"})
    assert "Car stuff" in fake.devices["Lonely"]["room"]
    await module.set_group(hash, {**lonely, "member": "remove"})

    # current values and identify
    values = json.loads(await module.get_values(hash, {}))["values"]
    assert values["ku_Decke"] == {"on": True} and "Rule1" not in values
    only = json.loads(await module.get_values(hash, {"devices": "ku_Decke,nope"}))
    assert only == {"values": {"ku_Decke": {"on": True}}}
    mocker.patch.object(live, "identify_commands", lambda info: [("off", 0), ("on", 0)])
    answer = json.loads(
        await module.set_apply(hash, {"data": token({"identify": "ku_Decke"})})
    )
    assert answer == {"ok": True}
    await asyncio.sleep(0.05)
    sent = [c for c in fake.commands if c.startswith("CommandSet(")]
    assert sent == [f"CommandSet(undef, 'ku_Decke {c}')" for c in ("off", "on")]
    assert "unknown device" in await module.set_identify(hash, {"device": "nope"})

    # undo: the last changes one by one, then the one of the page by its name
    for _ in range(5):
        assert await module.set_undo(hash, {}) == ""
    assert fake.devices["Lonely"]["room"] == "Loft"
    fake.devices["Lonely"]["room"] = "Keller"
    answer = await apply("r3", {"op": "undo", "rid": "r1"})
    assert answer["errors"] == [] and answer["no_room"] == []
    # changed somewhere else since then: stays
    assert fake.devices["ku_Spot"]["room"] == before
    answer = await apply("r4", {"op": "undo", "rid": "r1"})
    assert answer["errors"] == ["nothing to undo"]

    await module.Undefine(hash)
    assert "delete $data{FWEXT}" in fake.commands[-1]


def test_dummy_lamp_shown_in_room():
    """a dummy which stands for a device is shown in its room, a helper
    dummy without kind is still logic"""
    infos = devices()
    infos["Dummy_Lamp"] = dev("Dummy_Lamp", "Küche", type_="dummy")
    infos["Dummy_Lamp"]["HOME"] = True
    infos["Flag"] = dev("Flag", "Küche", type_="dummy")
    classes = classify.classify(infos, {})
    rooms = {r["name"]: r for r in overview(infos, classes)["rooms"]}
    ids = [d["id"] for d in rooms["Küche"]["devices"]]
    assert "Dummy_Lamp" in ids and "Flag" not in ids
    infos["Dummy_Lamp"]["room"] = ""
    unassigned = [d["id"] for d in overview(infos, classes)["unassigned"]]
    assert "Dummy_Lamp" in unassigned and "Flag" not in unassigned


def test_move_out_of_unsorted():
    infos = {"L": dev("L", "Unsorted,Zigbee"), "K": dev("K", "Küche")}
    classes = classify.classify(infos, {})
    assert classify.moved(infos["L"], classes, "Küche") == "Küche,Zigbee"


def test_suggestions_learn_from_rooms():
    infos = {
        i["NAME"]: i
        for i in [
            dev("d1", "Kinderzimmer", alias="Lampe Anna"),
            dev("d2", "Kinderzimmer", alias="Rollo Anna"),
            dev("d3", "Büro", alias="Lampe Paul"),
            dev("tuya_1", "Flur", alias="Nachtlicht"),
            # a word two devices of one room share, one device is not enough
            dev("n1", "Zigbee", alias="Radio Anna"),
            dev("n2", "Zigbee", alias="Radio Paul"),
            # the same device in another module
            dev("local_1", "Zigbee", alias="Nachtlicht"),
            # says what it is, not where
            dev("n3", "Zigbee", alias="Lampe"),
        ]
    }
    classes = classify.classify(infos, {})
    data = overview(infos, classes, no_room={"n3"})
    found = {d["id"]: (d["suggestion"], d["why"]) for d in data["unassigned"]}
    assert found == {
        "n1": ("Kinderzimmer", "word"),
        "n2": ("", ""),
        "local_1": ("Flur", "same"),
    }
    assert [d["id"] for d in data["no_room"]] == ["n3"]
    # the word is in two rooms: no place
    infos["d3"]["alias"] = "Lampe Anna 2"
    data = overview(infos, classes)
    assert not any(d["why"] == "word" for d in data["unassigned"])


def test_live_values():
    def values(sets="", gdt="", name="x", **readings):
        return live.values(dev(name, "", sets=sets, gdt=gdt, readings=readings))

    assert values(gdt="temperature", temperature="8.2", humidity="71") == {
        "temperature": 8.2,
        "humidity": 71,
    }
    assert values("on off", "switch", state="on", power="12.5") == {
        "on": True,
        "power": 12.5,
    }
    assert values(gdt="contact", contact="true") == {"closed": True}
    # nothing known: the words of the device, not the ones of FHEM
    assert values(state="ready") == {"text": "ready"}
    assert values(state="Initialized") == {}


def test_identify():
    def commands(sets, state="off", gdt="light", name="x", type_="MQTT2_DEVICE"):
        info = dev(name, "", type_, sets, {"state": state}, gdt=gdt)
        return [c for c, _ in live.identify_commands(info)]

    # back into the state from before, a lamp blinks twice
    assert commands("on off") == ["on", "off", "on", "off"]
    assert commands("on off", "on") == ["off", "on", "off", "on"]
    assert commands("on off", "on", "switch") == ["off", "on"]
    # own commands win
    assert commands("on off identify:noArg") == ["identify"]
    assert commands("on off effect:blink,breathe") == ["effect blink"]
    # unknown state, doors, dummies: nothing is switched
    assert commands("on off", "set_on", "switch") == []
    assert commands("on off", gdt="switch", name="Garagentor") == []
    assert commands("on off", type_="dummy") == []
    ask = dev("x", "", sets="on off", gdt="switch")
    assert live.identify_mode(ask) == live.ASK
