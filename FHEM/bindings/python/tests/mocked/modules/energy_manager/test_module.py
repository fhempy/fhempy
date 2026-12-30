"""The module with a fake FHEM: events in, set commands and readings out."""

import base64
import json
import logging
import time
import types

import pytest
import pytest_asyncio
from tests.utils import catalog_fake, mock_fhem

from fhempy.lib import fhem
from fhempy.lib.core import notify
from fhempy.lib.energy_manager import engine, forecast
from fhempy.lib.energy_manager import energy_manager as em

logger = logging.getLogger(__name__)
NAME = "energie"
HASH = {"NAME": NAME, "FHEMPYTYPE": "energy_manager"}


def devices():
    return {
        "inverter": {
            "TYPE": "fhempy",
            "FHEMPYTYPE": "goodwe",
            "readings": {
                "pv_power": "3000",
                "grid_power": "-2500",
                "load_power": "500",
            },
        },
        "Boiler": {
            "TYPE": "MQTT2_DEVICE",
            "sets": "on off",
            "readings": {"state": "off", "power": "0"},
            "attrs": {"alias": "Warmwasser", "room": "Keller"},
        },
        "Lampe": {"TYPE": "HUEDevice", "sets": "on off", "readings": {"state": "on"}},
        "Auto": {"TYPE": "dummy", "readings": {"soc": "50"}},
    }


class FakeFhem:
    def __init__(self):
        self.devices = devices()
        self.sets = []
        self.react = True
        self.prices = {}

    async def send(self, hash, code):
        if catalog_fake.is_catalog(code):
            return catalog_fake.answer(code, self.devices)
        if "CommandSet(undef, '" in code:
            command = code.split("'")[1]
            self.sets.append(command)
            device, value = command.split(" ", 1)
            if self.react and value in ("on", "off"):
                await self.event(device, "state", value)
            return ""
        if "(today|tomorrow)" in code:
            return json.dumps(self.prices)
        if "'global', 'language'" in code:
            return "DE"
        if "latitude" in code:
            return "48.2,16.4"
        return ""

    async def event(self, device, reading, value):
        self.devices[device]["readings"][reading] = value
        text = value if reading == "state" else f"{reading}: {value}"
        await fhem.dispatch_event(device, text)


class Clock:
    """time.time() of the module"""

    def __init__(self):
        self.now = time.mktime((2026, 6, 10, 11, 0, 5, 0, 0, -1))

    def time(self):
        return self.now


@pytest_asyncio.fixture
async def manager(mocker, monkeypatch, tmp_path):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    monkeypatch.chdir(tmp_path)
    fake = FakeFhem()
    clock = Clock()

    async def nothing(*args, **kwargs):
        return None

    async def json_answer(self, url, params):
        hour = int(clock.now // 3600 * 3600)
        if "price" in url:
            return {"unix_seconds": [hour], "price": [100]}
        return {"hourly": {"time": [hour + 3600], "shortwave_radiation": [500]}}

    monkeypatch.setattr(fhem, "sendCommandHash", fake.send)
    monkeypatch.setattr(fhem, "setEventDevices", nothing)
    monkeypatch.setattr(fhem, "setDefaultAttrs", nothing)
    monkeypatch.setattr(em.energy_manager, "get_json", json_answer)
    monkeypatch.setattr(em, "time", clock_module(clock))
    # the test looks when it wants
    monkeypatch.setattr(em.energy_manager, "request_evaluation", lambda self: None)
    notify._pending.clear()
    device = em.energy_manager(logger)
    device.fake, device.clock = fake, clock
    await device.Define(HASH, [NAME, "fhempy", "energy_manager"], {})
    for _ in range(200):
        await em.asyncio.sleep(0.01)
        if device._last and device.radiation:
            break
    yield device
    await device.Undefine(HASH)
    fhem.event_listeners.clear()


def clock_module(clock):
    return types.SimpleNamespace(time=clock.time, localtime=time.localtime)


async def run(device, minutes, step=15):
    for _ in range(int(minutes * 60 / step)):
        device.clock.now += step
        grid = device.fake.devices["inverter"]["readings"]["grid_power"]
        await device.fake.event("inverter", "grid_power", grid)
        await device.evaluate()


async def page(device, action, **data):
    text = json.dumps({"action": action, "rid": "r1", **data})
    token = base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")
    assert await device.Set(HASH, [NAME, "apply", token], {}) == ""
    answer = json.loads(await device.Get(HASH, [NAME, "reply", "r1"], {}))
    return answer


def readings():
    return mock_fhem.readings[NAME]


@pytest.mark.asyncio
async def test_finds_the_house_and_tells_the_state(manager):
    status = manager.status()
    assert {r: s["reading"] for r, s in status["sources"].items()} == {
        "solar": "pv_power",
        "grid": "grid_power",
        "load": "load_power",
    }
    assert status["values"]["grid"] == -2500
    await manager.publish(manager.clock.now)
    assert readings()["state"] == "2,5 kW Überschuss"
    assert manager.radiation
    choices = json.loads(await manager.build_choices())
    assert [d["device"] for d in choices["devices"]] == ["Boiler", "Lampe"]
    assert choices["sources"]["grid"][0]["reading"] == "grid_power"
    assert "fhempyEnergy" in manager.get_page(HASH, {})


@pytest.mark.asyncio
async def test_boiler_runs_with_sun_and_stops_without(manager):
    answer = await page(
        manager, "add", settings={"device": "Boiler", "mode": "sun", "power": 2000}
    )
    device = answer["status"]["devices"][0]
    assert (device["id"], device["name"]) == ("Warmwasser", "Warmwasser")
    await run(manager, 3)
    fake = manager.fake
    assert fake.sets == ["Boiler on"]
    await fake.event("Boiler", "power", "2000")
    await fake.event("inverter", "grid_power", "-500")
    await run(manager, 30)
    assert fake.sets == ["Boiler on"]
    assert readings()["running"] == "Warmwasser"
    assert readings()["Warmwasser_state"] == "running"
    assert readings()["Warmwasser_reason"] == "Läuft mit Sonnenstrom"
    assert readings()["energy_today"] == pytest.approx(1.0, abs=0.1)
    assert readings()["saved_today"] == pytest.approx(0.3, abs=0.05)
    # the sun is gone
    await fake.event("inverter", "grid_power", "1500")
    await run(manager, 3)
    assert fake.sets == ["Boiler on"]
    await run(manager, 5)
    assert fake.sets == ["Boiler on", "Boiler off"]
    diary = manager.status()["diary"]
    assert [d["on"] for d in diary] == [False, True]
    assert "Sonnenstrom" in diary[1]["text"]


@pytest.mark.asyncio
async def test_switched_by_hand_run_pause_and_off(manager):
    assert await manager.Set(HASH, [NAME, "add", "Boiler", "sun"], {}) is None
    await run(manager, 3)
    fake = manager.fake
    assert fake.sets == ["Boiler on"]
    await fake.event("Boiler", "state", "off")
    await run(manager, 10)
    assert fake.sets == ["Boiler on"]
    text = manager.status()["devices"][0]["text"]
    assert text.startswith("Von Hand geschaltet")
    await manager.Set(HASH, [NAME, "run", "Boiler", "1"], {})
    assert fake.sets == ["Boiler on", "Boiler on"]
    await manager.Set(HASH, [NAME, "pause", "Boiler"], {})
    assert fake.sets[-1] == "Boiler off" and len(fake.sets) == 3
    await manager.Set(HASH, [NAME, "resume", "Boiler"], {})
    await run(manager, 10)
    assert fake.sets[-1] == "Boiler on"
    # nothing stays on without the manager
    await manager.Set(HASH, [NAME, "mode", "off"], {})
    assert fake.sets[-1] == "Boiler off"
    assert readings()["state"] == "Ausgeschaltet"
    count = len(fake.sets)
    await run(manager, 10)
    assert len(fake.sets) == count


@pytest.mark.asyncio
async def test_change_order_and_remove(manager):
    await page(manager, "add", settings={"device": "Boiler"})
    await page(manager, "add", settings={"name": "Wäsche", "mode": "hint"})
    ids = [c.settings.id for c in manager.engine.consumers]
    assert ids == ["Warmwasser", "Waesche"]
    assert manager.engine.get("Waesche").settings.hours == 2
    await page(manager, "order", ids=ids[::-1])
    assert manager.engine.consumers[0].settings.id == "Waesche"
    assert await manager.Set(HASH, [NAME, "change", "Boiler", "hours", "3"], {}) is None
    assert manager.engine.get("Boiler").settings.hours == 3
    answer = await manager.Set(HASH, [NAME, "change", "Boiler", "foo", "3"], {})
    assert answer.startswith("Unknown option")
    wrong = {"id": "Boiler", "settings": {"only_if": "rubbish"}}
    assert "condition" in (await page(manager, "edit", **wrong))["error"]
    assert (
        "already"
        in (await page(manager, "add", settings={"device": "Boiler"}))["error"]
    )
    assert (
        "not exist" in (await page(manager, "add", settings={"device": "x"}))["error"]
    )
    await page(manager, "remove", id="Warmwasser")
    assert manager.engine.get("Boiler") is None
    assert "Warmwasser_state" not in readings()


@pytest.mark.asyncio
async def test_house_settings_and_restart(manager):
    answer = await page(
        manager,
        "house",
        sources={
            "grid": {"device": "inverter", "reading": "grid_power", "invert": True},
            "load": {},
        },
        price={"kind": "market", "zone": "AT", "surcharge": "15,5", "vat": 20}
        | {"feed_in": "8"},
        options={"battery_first": 50},
        place="48.1,16.3",
    )
    status = answer["status"]
    assert status["values"]["grid"] == 2500 and "load" not in status["sources"]
    assert status["place"] or manager.config["location"]["latitude"] == 48.1
    assert manager.engine.options.battery_first == 50
    await manager.update_market()
    assert manager.prices.at(manager.clock.now) == pytest.approx(0.275)
    assert manager.prices.feed_in == 0.08
    await page(manager, "add", settings={"device": "Boiler", "done_if": "Auto:soc>=80"})
    manager.engine.get("Boiler").ran = 1234
    await manager.save()
    again = em.energy_manager(logger)
    again.load(em.read_file(manager.path_of(NAME), logger))
    assert again.config == manager.config
    assert again.engine.get("Boiler").settings.done_if == "Auto:soc>=80"
    assert again.engine.get("Boiler").ran == 1234
    # Auto is only in a condition, it is read too
    assert "Auto" in manager.infos
    await manager.fake.event("Auto", "soc", "81")
    await run(manager, 1)
    assert manager.engine.get("Boiler").reached
    await em.energy_manager.Delete(HASH)
    assert em.read_file(manager.path_of(NAME), logger) == {}


@pytest.mark.asyncio
async def test_no_answer_of_a_device_becomes_a_notification(manager):
    manager.fake.react = False
    await page(manager, "add", settings={"device": "Boiler", "power": 1000})
    await run(manager, 25)
    assert manager.fake.sets == ["Boiler on"] * 4
    assert manager.status()["devices"][0]["state"] == "problem"
    assert notify.pending()[f"{NAME}:unreachable_Warmwasser"]["level"] == "warning"
    await manager.fake.event("Boiler", "state", "on")
    await run(manager, 1)
    assert notify.pending()[f"{NAME}:unreachable_Warmwasser"] is None


@pytest.mark.asyncio
async def test_best_time_and_renamed_device(manager):
    answer = json.loads(await manager.Get(HASH, [NAME, "best", "2", "1000"], {}))
    assert answer["start"].startswith("2026-06-1") and answer["cost"] >= 0
    assert "07:00" in await manager.Get(HASH, [NAME, "best", "2", "1000", "x"], {})
    await page(manager, "add", settings={"device": "Boiler", "only_if": "Boiler:a=1"})
    manager.handle_global("global", "state", "RENAMED Boiler Speicher")
    settings = manager.engine.consumers[0].settings
    assert (settings.device, settings.only_if) == ("Speicher", "Speicher:a=1")


@pytest.mark.asyncio
async def test_learns_from_the_timeline(manager, monkeypatch):
    now = int(manager.clock.now // 3600 * 3600)

    class Timeline:
        async def hourly_values(self, keys, start, end):
            rows = [(now - h * 3600, 2000 * 5, 5, 2000, 2000) for h in range(1, 49)]
            return {keys[0]: {"carry": None, "rows": rows}}

    monkeypatch.setattr(
        em.energy_manager, "timeline_device", staticmethod(lambda: Timeline())
    )
    manager.solar = forecast.SolarModel()
    manager.radiation = {now - h * 3600: 500.0 for h in range(1, 49)}
    await manager.learn_from_timeline(Timeline())
    assert manager.solar.learned
    assert manager.solar.predict(now, 250) == pytest.approx(1000, rel=0.01)


@pytest.mark.asyncio
async def test_advice_mode_and_level(manager):
    manager.fake.devices["Box"] = {
        "TYPE": "dummy",
        "sets": "on off current:slider,6,1,16",
        "readings": {"state": "off"},
    }
    await manager.Set(HASH, [NAME, "mode", "advice"], {})
    em.catalog.get().invalidate()
    await page(
        manager,
        "add",
        settings={"device": "Box", "level_cmd": "current", "level_unit": "A1"},
    )
    await run(manager, 5)
    assert manager.fake.sets == []
    view = manager.status()["devices"][0]
    assert view["state"] == "advice" and view["text"].startswith("Würde jetzt laufen")
    await manager.Set(HASH, [NAME, "mode", "auto"], {})
    # 2500 W on one phase
    assert manager.fake.sets == ["Box current 10", "Box on"]
    assert manager.engine.get("Box").power == 10 * engine.VOLT


@pytest.mark.asyncio
async def test_prices_of_a_device(manager):
    today = "2026-06-10"
    manager.fake.devices["tib"] = {
        "TYPE": "fhempy",
        "FHEMPYTYPE": "tibber",
        "readings": {"current_price_total": "0.25"},
    }
    manager.fake.prices = {
        f"today_{h:02d}00": [str(0.1 + h / 100), today + " 00:05:00"] for h in range(24)
    }
    em.catalog.get().invalidate()
    await manager.reload()
    # Tibber is there and nothing was entered: it is used
    assert manager.config["price"]["kind"] == "device"
    assert len(manager.prices.known) == 24
    assert manager.status()["values"]["price"] == pytest.approx(0.21)


@pytest.mark.asyncio
async def test_values_are_read_again_after_a_change(manager):
    # the shared list of devices has the values of some minutes ago
    manager.fake.devices["Boiler"]["readings"]["state"] = "on"
    manager.fake.devices["inverter"]["readings"]["grid_power"] = "700"
    await page(manager, "add", settings={"device": "Boiler", "mode": "sun"})
    assert manager.values.grid == 700
    assert manager.engine.consumers[0].on is True
