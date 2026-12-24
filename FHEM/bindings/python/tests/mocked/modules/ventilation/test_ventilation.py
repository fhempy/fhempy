import asyncio
import contextlib
import json
import logging
import time

import pytest
from tests.utils import mock_fhem

from fhempy.lib.core import notify
from fhempy.lib.ventilation import advice, discover
from fhempy.lib.ventilation import ventilation as vent

logger = logging.getLogger(__name__)

NAME = "lueften"


def stamp(seconds_ago):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - seconds_ago))


def devices():
    return {
        "bath_sensor": {
            "TYPE": "MQTT2_DEVICE",
            "room": "Bad",
            "readings": {"temperature": "22.0", "humidity": "72"},
            "times": {},
        },
        "bath_window": {
            "TYPE": "MQTT2_DEVICE",
            "room": "Bad",
            "readings": {"contact": "true"},
            "times": {"contact": stamp(3600)},
        },
        "kitchen_sensor": {
            "TYPE": "MQTT2_DEVICE",
            "room": "Küche",
            "readings": {"temperature": "21.0", "humidity": "50", "co2": "650"},
            "times": {},
        },
        "kitchen_window": {
            "TYPE": "CUL_HM",
            "room": "Küche",
            "alias": "Küchenfenster",
            "readings": {"state": "closed", "contact": "closed"},
            "times": {"contact": stamp(3600)},
        },
        "front_door": {
            "TYPE": "MQTT2_DEVICE",
            "room": "Flur",
            "generic": "door",
            "readings": {"contact": "false"},
            "times": {"contact": stamp(7200)},
        },
        "thermostat": {
            "TYPE": "CUL_HM",
            "room": "Wohnzimmer",
            "sets": "desired-temp:slider,5,0.5,30",
            "readings": {"measured-temp": "21.0", "desired-temp": "21.0"},
            "times": {},
        },
        "wetter": {
            "TYPE": "fhempy",
            "FHEMPYTYPE": "openmeteo_weather",
            "room": "Wetter",
            "readings": {"cur_temperature": "3.0", "cur_humidity": "90"},
            "times": {},
        },
    }


class FakeFhem:
    def __init__(self):
        self.devices = devices()

    async def send(self, hash, code):
        if "my %r; my $re" in code:
            return json.dumps(self.devices)
        if "AttrVal('global', 'language'" in code:
            return "DE"
        return ""


async def set_event_devices(hash, devices):
    return True


async def set_default_attrs(hash, attrs):
    return None


@contextlib.asynccontextmanager
async def defined(mocker, attrs=None):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = dict(attrs or {})
    fake = FakeFhem()
    mocker.patch("fhempy.lib.fhem.sendCommandHash", fake.send)
    mocker.patch("fhempy.lib.fhem.setEventDevices", set_event_devices)
    mocker.patch("fhempy.lib.fhem.setDefaultAttrs", set_default_attrs)
    mod = vent.ventilation(logger)
    mod.fake = fake
    await mod.Define({"NAME": NAME, "FHEMPYTYPE": "ventilation"}, [], {})
    for _ in range(200):
        if mod.rooms:
            break
        await asyncio.sleep(0.01)
    try:
        yield mod
    finally:
        await mod.Undefine(mod.hash)
        mock_fhem.attributes.pop(NAME, None)


def readings():
    return mock_fhem.readings.get(NAME, {})


# --- physics and advice ---


def test_absolute_humidity_and_dew_point():
    # 20 °C at 50 % holds about 8.6 g/m³, dew point about 9.3 °C
    assert advice.absolute_humidity(20, 50) == pytest.approx(8.6, abs=0.1)
    assert advice.dew_point(20, 50) == pytest.approx(9.3, abs=0.1)
    # cold air at 90 % is much drier than warm room air at 60 %
    assert advice.absolute_humidity(0, 90) < advice.absolute_humidity(21, 60) / 2
    absolute = advice.absolute_humidity(5, 80)
    assert advice.relative_humidity(5, absolute) == pytest.approx(80)
    assert advice.absolute_humidity(None, 50) is None


def test_room_advice():
    settings = advice.Settings()
    winter = {"temperature": 2.0, "humidity": 90.0}
    muggy = {"temperature": 24.0, "humidity": 85.0}
    damp = {"temperature": 22.0, "humidity": 70.0}
    assert advice.room_advice(damp, winter, settings) == ("ventilate", "humidity")
    assert advice.room_advice(damp, winter, settings, window_open=True) == (
        "airing",
        "humidity",
    )
    assert advice.room_advice(damp, muggy, settings) == (
        "dont_ventilate",
        "humid_outside",
    )
    # stale air: airing even with humid air outside
    stale = dict(damp, co2=1500.0)
    assert advice.room_advice(stale, muggy, settings) == ("ventilate", "co2")
    fine = {"temperature": 21.0, "humidity": 50.0}
    assert advice.room_advice(fine, winter, settings) == ("ok", "")
    # hysteresis: 58 % keeps the advice, 56 % ends it
    almost = {"temperature": 22.0, "humidity": 58.0}
    assert advice.room_advice(almost, winter, settings, ("ventilate", "humidity")) == (
        "ventilate",
        "humidity",
    )
    assert advice.room_advice(almost, winter, settings) == ("ok", "")
    # hot room: cool down with cooler air, keep closed when hotter outside
    hot = {"temperature": 27.0, "humidity": 45.0}
    evening = {"temperature": 19.0, "humidity": 60.0}
    assert advice.room_advice(hot, evening, settings) == ("ventilate", "cooling")
    noon = {"temperature": 32.0, "humidity": 30.0}
    assert advice.room_advice(hot, noon, settings) == ("keep_closed", "hot_outside")
    assert advice.room_advice({}, winter, settings) == ("unknown", "")
    # no values outside: humidity inside is enough
    assert advice.room_advice(damp, {}, settings) == ("ventilate", "humidity")


def test_window_limit():
    assert advice.window_limit(-5) == 5
    assert advice.window_limit(3) == 10
    assert advice.window_limit(14) == 20
    assert advice.window_limit(22) is None
    assert advice.window_limit(22, "30") == 30
    assert advice.window_limit(-5, "0") is None


def test_discover_by_readings_not_names():
    infos = devices()
    found = discover.discover(infos, own_name=NAME)
    assert found["outdoor"] == "wetter"
    rooms = found["rooms"]
    assert rooms["Bad"] == {"sensors": ["bath_sensor"], "windows": ["bath_window"]}
    assert rooms["Küche"]["windows"] == ["kitchen_window"]
    # doors only when listed, thermostats without humidity are no sensors
    assert "Flur" not in rooms and "Wohnzimmer" not in rooms
    found = discover.discover(infos, windows=["front_door"])
    assert found["rooms"]["Flur"]["windows"] == ["front_door"]
    # z2m: contact true = closed
    assert discover.window_open(infos["bath_window"]) is False
    assert discover.window_open({"readings": {"contact": "false"}}) is True
    assert discover.window_open({"readings": {"state": "tilted"}}) is True


def test_outdoor_suggestion_needs_confirmation():
    infos = devices()
    del infos["wetter"]
    infos["garden"] = {
        "TYPE": "MQTT2_DEVICE",
        "room": "Garten",
        "readings": {"temperature": "4.0", "humidity": "85"},
    }
    found = discover.discover(infos)
    assert found["outdoor"] is None
    assert discover.suggest_outdoor(infos, found) == "garden"
    found = discover.discover(infos, outdoor="garden")
    assert found["outdoor"] == "garden" and "Garten" not in found["rooms"]


# --- module ---


@pytest.mark.asyncio
async def test_readings_and_room_advice(mocker):
    async with defined(mocker) as mod:
        r = readings()
        assert r["Bad_advice"] == "ventilate"
        assert r["Bad_reason"] == "humidity"
        assert r["Bad_humidity"] == "72"
        assert r["Bad_text"].startswith("Lüften lohnt sich")
        assert r["Kueche_advice"] == "ok"
        assert r["Kueche_co2"] == "650"
        assert r["outdoor_device"] == "wetter"
        assert r["ventilate"] == "Bad"
        assert r["state"] == "Lüften: Bad"
        data = json.loads(await mod.get_advice(mod.hash, {}))
        assert data["outdoor"]["temperature"] == 3.0
        assert [room["room"] for room in data["rooms"]] == ["Bad", "Küche"]
        assert "Bad" in mod.render()


@pytest.mark.asyncio
async def test_airing_then_notification_after_delay(mocker):
    async with defined(mocker, {"notify_delay": "0"}) as mod:
        await mod.evaluate()
        item = notify.pending()[f"{NAME}:ventilate_Bad"]
        assert item["title"]["DE"] == "Bad: Lüften lohnt sich"
        assert "g/m³" in item["message"]["EN"]
        # the window is opened: airing, the message goes away
        mod.handle_event("bath_window", "contact", "false")
        await asyncio.sleep(1.3)
        assert readings()["Bad_advice"] == "airing"
        assert notify.pending()[f"{NAME}:ventilate_Bad"] is None


@pytest.mark.asyncio
async def test_window_open_too_long(mocker):
    async with defined(mocker, {"notify": "windows"}) as mod:
        mod.handle_event("kitchen_window", "contact", "open")
        await asyncio.sleep(1.3)
        assert readings()["windows_open"] == "kitchen_window"
        assert readings()["Kueche_windows_open"] == "1"
        assert notify.pending().get(f"{NAME}:window_kitchen_window") is None
        # 3 °C outside: 10 minutes
        assert mod.window_limit() == 10
        mod.windows["kitchen_window"]["since"] -= 11 * 60
        await mod.evaluate()
        item = notify.pending()[f"{NAME}:window_kitchen_window"]
        assert item["level"] == "warning"
        assert item["title"]["DE"] == "Küchenfenster seit 11 min offen"
        assert readings()["windows_open_too_long"] == "kitchen_window"
        assert "Zu lange offen: Küchenfenster" in readings()["state"]
        # notify windows: no airing messages
        assert notify.pending().get(f"{NAME}:ventilate_Bad") is None
        mod.handle_event("kitchen_window", "contact", "closed")
        await asyncio.sleep(1.3)
        assert notify.pending()[f"{NAME}:window_kitchen_window"] is None
        assert readings()["windows_open_too_long"] == "none"


@pytest.mark.asyncio
async def test_timer_wakes_up_at_the_limit(mocker):
    async with defined(mocker) as mod:
        mod.handle_event("kitchen_window", "contact", "open")
        await asyncio.sleep(1.3)
        now = time.time()
        wakeup = mod.next_wakeup(now)
        since = mod.windows["kitchen_window"]["since"]
        # bath advice since define (10 min delay) and the window (10 min)
        assert wakeup == pytest.approx(min(since + 600, mod.rooms["Bad"].since + 600))
        assert mod._timer_handle is not None


@pytest.mark.asyncio
async def test_rescan_removes_old_rooms(mocker):
    async with defined(mocker) as mod:
        assert "Bad" in mod.rooms
        del mod.fake.devices["bath_sensor"]
        del mod.fake.devices["bath_window"]
        deleted = []

        async def delete_reading(hash, spec):
            deleted.append(spec)

        mocker.patch("fhempy.lib.fhem.CommandDeleteReading", delete_reading)
        await mod.set_rescan(mod.hash, {})
        assert "Bad" not in mod.rooms
        assert deleted == [f"{NAME} Bad_.*"]
