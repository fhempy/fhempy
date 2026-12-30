"""The decisions without FHEM: prices, forecast, plans and whole simulated
days."""

import datetime
import math

import pytest

from fhempy.lib.energy_manager import discover, engine, forecast, prices, texts
from fhempy.lib.energy_manager.engine import Consumer, Engine, Options, Settings, Values

DAY = datetime.datetime(2026, 6, 10).timestamp()


def at(hour, minute=0, day=0):
    return DAY + day * 86400 + hour * 3600 + minute * 60


# --- prices ---


def test_fixed_price_with_cheaper_night():
    book = prices.Prices(
        {"kind": "fixed", "price": 0.3, "night_price": 0.2}
        | {"night_from": "22:00", "night_to": "06:00"}
    )
    assert book.at(at(12)) == 0.3
    assert book.at(at(23)) == book.at(at(3)) == 0.2
    assert book.varies()
    assert book.average(at(12)) == pytest.approx((16 * 0.3 + 8 * 0.2) / 24)
    assert not prices.Prices({"kind": "fixed", "price": 0.3}).varies()


def test_prices_of_the_readings_after_midnight():
    """tomorrow_* of yesterday are the prices of today until the device
    writes new ones"""
    today = datetime.date(2026, 6, 10)
    old = {f"today_{h:02d}00": ("0.10", "2026-06-09 00:00:10") for h in range(24)}
    new = {f"tomorrow_{h:02d}00": ("0.20", "2026-06-09 13:10:00") for h in range(24)}
    known = prices.from_readings(old | new, today)
    assert known[at(0)] == known[at(23)] == 0.2 and len(known) == 24
    # in the afternoon both days are known, prices in ct are recognised
    now = {f"today_{h:02d}00": ("30", "2026-06-10 00:20:00") for h in range(24)}
    new = {f"tomorrow_{h:02d}00": ("0.20", "2026-06-10 13:10:00") for h in range(24)}
    known = prices.from_readings(now | new, today)
    assert known[at(5)] == 0.3 and known[at(5, day=1)] == 0.2 and len(known) == 48


def test_market_price_and_unknown_hours():
    data = {"unix_seconds": [int(at(0)), int(at(0, 15))], "price": [100.0, None]}
    known = prices.from_market(data, 20, 15)
    assert known == {int(at(0)): 0.27}
    book = prices.Prices({"kind": "market"})
    book.set_known({at(h): 0.1 + h / 100 for h in range(24)})
    values, sure = book.slots(at(22), 12)
    assert values[0] == pytest.approx(0.32) and values[4] == pytest.approx(0.33)
    # tomorrow isn't published yet: the average of today
    assert sure == [True] * 8 + [False] * 4
    assert values[-1] == pytest.approx(0.215)


# --- forecast ---


def sun(ts, peak=8000):
    hour = (ts - DAY) % 86400 / 3600
    return max(0.0, math.sin((hour - 5) / 16 * math.pi)) * peak if 5 < hour < 21 else 0


def test_solar_forecast_learns_the_system():
    model = forecast.SolarModel()
    assert model.slots(at(8), 4, {}) is None
    # nothing learned, but the size is known
    radiation = {int(at(h)): sun(at(h, 30), 800) for h in range(48)}
    assert model.slots(at(12), 1, radiation, kwp=10)[0] == pytest.approx(6200, rel=0.05)
    for hour in range(24):
        model.learn(at(hour), sun(at(hour, 30)), radiation[int(at(hour))])
    assert model.learned
    tomorrow = model.slots(
        at(12, day=1),
        4,
        radiation | {int(at(h, day=1)): sun(at(h, 30), 400) for h in range(24)},
    )
    # half the radiation, half the power
    assert tomorrow[2] == pytest.approx(sun(at(12, 30)) / 2, rel=0.05)
    again = forecast.SolarModel(model.dump())
    assert again.day_kwh(datetime.date(2026, 6, 10), radiation) == pytest.approx(
        model.day_kwh(datetime.date(2026, 6, 10), radiation), abs=0.2
    )


def test_open_meteo_values_are_of_the_hour_before():
    data = {"hourly": {"time": [7200, 10800], "shortwave_radiation": [100, None]}}
    assert forecast.parse(data) == {3600: 100.0}


# --- planning ---


def test_cheapest_slots():
    costs = [5, 1, 5, 1, 1, 5]
    assert engine.cheapest_slots(costs, 3, 0) == [1, 3, 4]
    # a second start is more expensive than one bad slot
    assert engine.cheapest_slots(costs, 3, 10) in ([1, 2, 3], [2, 3, 4])
    assert engine.cheapest_slots(costs, 3, 0, block=True) in ([1, 2, 3], [2, 3, 4])
    # it already runs: going on costs no start
    assert engine.cheapest_slots([2, 1.5, 1], 1, 1.2, running=True) == [0]
    assert engine.cheapest_slots(costs, 9, 0) == [0, 1, 2, 3, 4, 5]
    assert engine.cheapest_slots(costs, 0, 0) == []


def test_plan_prefers_sun_and_shares_it():
    pool = Consumer(Settings("pool", "Pool", mode="daily", power=1000, hours=2))
    boiler = Consumer(Settings("boiler", "Boiler", mode="daily", power=2000, hours=1))
    for consumer in (pool, boiler):
        consumer.new_cycle(at(6))
    surplus = [0.0] * 96
    for index in range(24, 32):  # 12:00-14:00
        surplus[index] = 1000.0
    for index in range(32, 36):  # 14:00-15:00
        surplus[index] = 2000.0
    items = [engine.plan_input(c, at(6)) for c in (boiler, pool)]
    plans = engine.build_plans(items, surplus, [0.3] * 96, 0.08, at(6))
    assert plans["boiler"]["slots"] == [[at(14), at(15)]]
    assert plans["pool"]["slots"] == [[at(12), at(14)]]
    assert plans["pool"]["sun"] == 1


def test_hint_does_not_take_the_sun_away():
    washer = Consumer(Settings("w", "W", mode="hint", power=1000, hours=2))
    pool = Consumer(Settings("p", "P", mode="daily", power=1000, hours=2))
    pool.new_cycle(at(6))
    surplus = [0.0] * 24 + [1000.0] * 8 + [0.0] * 64
    items = [engine.plan_input(c, at(6)) for c in (washer, pool)]
    plans = engine.build_plans(items, surplus, [0.3] * 96, 0, at(6))
    assert plans["w"]["slots"] == plans["p"]["slots"] == [[at(12), at(14)]]


def test_battery_gets_the_first_sun_of_the_forecast():
    solar, base = [2000.0] * 8, [1000.0] * 8
    options = Options(battery_first=80, battery_kwh=5)
    # 10 % of 5 kWh are missing: half an hour with 1 kW
    left = engine.surplus_forecast(solar, base, 0, options, 70)
    assert left == [0, 0, 1000, 1000, 1000, 1000, 1000, 1000]
    assert engine.surplus_forecast(solar, base, 0, options, 90) == [1000.0] * 8


# --- values ---


def test_missing_values_are_calculated():
    assert Values(solar=3000, load=1000).complete().grid == -2000
    assert Values(solar=3000, grid=-500, load=500, soc=50).complete().battery == 2000
    assert Values(solar=3000, grid=-500, battery=2000).complete().load == 500
    assert Values(solar=3000).complete().grid is None


def test_unit_is_never_guessed_too_early():
    unit = discover.Unit()
    assert unit.watt("2.4") is None
    assert unit.watt("0") == 0
    assert unit.watt("350") == 350
    assert unit.watt("2.4") == 2.4
    assert discover.Unit().watt("2.4 kW") == 2400
    unit = discover.Unit()
    for value in range(40):
        result = unit.watt(f"{value / 10 + 0.05:.2f}")
    assert result == pytest.approx(3950)


# --- whole days ---


class House:
    """a simulated home: solar, base load, battery and the devices"""

    def __init__(self, consumers, options=None, book=None, cloud=None, battery=0):
        self.engine = Engine(options)
        self.engine.consumers = consumers
        self.book = book or prices.Prices({"price": 0.3, "feed_in": 0.08})
        self.cloud = cloud or (lambda ts: 1.0)
        self.capacity, self.soc = battery, 20.0
        self.bought = self.sold = self.device_bought = 0.0
        self.switches = {c.settings.id: [] for c in consumers}
        self.real = {c.settings.id: c.settings.power for c in consumers}
        self.full = {}
        self.solar = lambda ts: sun(ts) * self.cloud(ts)

    def power(self, consumer):
        if not consumer.on:
            return 0
        if consumer.settings.id in self.full:
            if consumer.energy >= self.full[consumer.settings.id]:
                return 0
        if consumer.variable:
            return consumer.watts_of(consumer.level)
        return self.real[consumer.settings.id]

    def run(self, start, end, step=30, forecast_factor=1.0):
        now, planned = start, 0
        while now < end:
            for consumer in self.engine.consumers:
                if consumer.on is None:
                    self.engine.switched(consumer, False, now)
                consumer.new_cycle(now)
                consumer.measured = float(self.power(consumer))
            solar = self.solar(now)
            devices = sum(self.power(c) for c in self.engine.consumers)
            left = solar - 400 - devices
            charge = 0.0
            if self.capacity:
                if left > 0 and self.soc < 100:
                    charge = min(left, 3000)
                elif left < 0 and self.soc > 10:
                    charge = max(left, -3000)
                self.soc += charge * step / 3600 / self.capacity / 10
            grid = charge - left
            self.bought += max(0, grid) * step / 3600000
            self.sold += max(0, -grid) * step / 3600000
            self.device_bought += min(max(0, grid), devices) * step / 3600000
            values = Values(solar=solar, grid=grid, time=now)
            if self.capacity:
                values.battery, values.soc = charge, self.soc
            values = values.complete()
            self.engine.account(step, values)
            self.engine.update_budget(values, now)
            if now - planned >= 300:
                planned = now
                begin = prices.slot_start(now)
                expected = [
                    sun(begin + (i + 0.5) * 900) * forecast_factor for i in range(96)
                ]
                surplus = engine.surplus_forecast(
                    expected,
                    [400.0] * 96,
                    now,
                    self.engine.options,
                    values.soc,
                    self.engine.budget,
                )
                items = [engine.plan_input(c, now) for c in self.engine.consumers]
                price, _ = self.book.slots(now, 96)
                plans = engine.build_plans(
                    items, surplus, price, self.book.feed_in, begin
                )
                for consumer in self.engine.consumers:
                    consumer.plan = plans[consumer.settings.id]["slots"]
            for action in self.engine.step(now, self.book.at(now)):
                if action.on is not None:
                    self.engine.switched(action.consumer, action.on, now)
                    self.switches[action.consumer.settings.id].append((now, action.on))
            now += step


def test_a_sunny_day_uses_the_sun_and_switches_rarely():
    boiler = Consumer(Settings("boiler", "Boiler", power=3000))
    pool = Consumer(
        Settings("pool", "Pool", mode="daily", power=1000, hours=5, until="20:00")
    )
    house = House([boiler, pool])
    house.run(at(0), at(20))
    # one long run each, bought is next to nothing
    assert len(house.switches["boiler"]) == 2
    assert len(house.switches["pool"]) <= 5
    assert pool.ran >= 5 * 3600 - 60
    assert house.device_bought < 0.5
    assert boiler.energy > 20


def test_clouds_do_not_make_it_flap():
    # ten minutes of sun, ten of clouds
    boiler = Consumer(Settings("boiler", "Boiler", power=3000))
    house = House([boiler], cloud=lambda ts: 1.0 if ts % 1200 < 600 else 0.15)
    house.run(at(0), at(23))
    starts = [t for t, on in house.switches["boiler"] if on]
    assert all(b - a >= 900 for a, b in zip(starts, starts[1:]))


def test_goal_is_reached_without_any_sun():
    """the forecast promises sun, but it stays cloudy"""
    pool = Consumer(
        Settings("pool", "Pool", mode="daily", power=1000, hours=4, until="18:00")
    )
    house = House([pool], cloud=lambda ts: 0.05)
    house.run(at(0), at(18) - 30)
    assert pool.ran >= 4 * 3600 - 120
    assert pool.ran <= 4 * 3600 + 900


def test_car_charges_in_the_cheap_hours_of_the_night():
    book = prices.Prices({"kind": "device"})
    book.set_known({at(h): 0.15 if h % 24 in (2, 3, 4) else 0.35 for h in range(48)})
    car = Consumer(
        Settings(
            "car", "Car", mode="daily", power=11000, kwh=22, until="07:00", extra=False
        )
    )
    house = House([car], book=book)
    house.run(at(18), at(31))
    on = [t for t, on in house.switches["car"] if on]
    off = [t for t, on in house.switches["car"] if not on]
    assert len(on) == len(off) == 1
    assert at(26) <= on[0] and off[0] <= at(29)
    assert (off[0] - on[0]) == pytest.approx(7200, abs=120)


def test_wallbox_follows_the_sun():
    car = Consumer(
        Settings("car", "Car", level_cmd="current", level_unit="A3", min_on=5)
    )
    house = House([car])
    house.run(at(0), at(13))
    # 8000 W - 400 W: 11 A on three phases
    assert car.on and car.level in (10, 11)
    assert house.device_bought < 0.7
    house.run(at(13), at(22))
    assert not car.on


def test_battery_first_then_the_devices():
    boiler = Consumer(Settings("boiler", "Boiler", power=2500))
    house = House([boiler], Options(battery_first=80, battery_kwh=10), battery=10)
    house.run(at(0), at(22))
    first = house.switches["boiler"][0][0]
    assert first > at(8)
    alone = House([Consumer(Settings("b", "B", power=1))], battery=10)
    alone.run(at(0), at(12))
    house = House(
        [Consumer(Settings("boiler", "Boiler", power=2500))],
        Options(battery_first=80),
        battery=10,
    )
    house.run(at(0), at(12))
    # the boiler doesn't take much away from the battery
    assert house.soc > min(alone.soc, 80) - 8


def test_priority_and_full_car():
    """the car is full: the pool may use the sun"""
    car = Consumer(Settings("car", "Car", power=5000))
    pool = Consumer(Settings("pool", "Pool", power=3000))
    house = House([car, pool])
    house.full = {"car": 5}
    house.run(at(9), at(10))
    assert car.on and not pool.on
    house.run(at(10), at(12))
    assert car.idle and pool.on


def test_somebody_switches_by_hand():
    boiler = Consumer(Settings("boiler", "Boiler", power=2000))
    house = House([boiler])
    house.run(at(8), at(10))
    assert boiler.on and boiler.owned
    assert house.engine.switched(boiler, False, at(10)) == "manual"
    house.run(at(10), at(12) - 60)
    assert not boiler.on and boiler.reason[0] == "manual"
    house.run(at(12) - 60, at(12, 10))
    assert boiler.on
    # switched on by hand at night: the manager doesn't switch it off
    house.run(at(12, 10), at(22))
    assert not boiler.on
    house.engine.switched(boiler, True, at(22))
    house.run(at(22), at(25))
    assert boiler.on and boiler.reason[0] == "foreign"


def test_device_which_does_not_react_and_limits():
    consumer = Consumer(Settings("c", "C", power=1000))
    manager = Engine()
    manager.consumers = [consumer]
    manager.switched(consumer, False, 0)
    sent = []
    for now in range(1000, 1000 + 1400, 10):
        manager.update_budget(Values(grid=-3000, time=now), now)
        if manager.step(now, 0.3):
            sent.append(now)
    assert len(sent) == 4 and consumer.unreachable
    # old values of the meter: nothing is switched any more
    assert manager.update_budget(Values(grid=-3000, time=0), 5000) is None
    # the fuse of the house
    manager = Engine(Options(max_grid=5000))
    car = Consumer(Settings("car", "Car", power=11000, price_max=20))
    manager.consumers = [car]
    manager.switched(car, False, 0)
    manager.update_budget(Values(grid=500, time=1000), 1000)
    assert manager.step(1000, 0.1) == [] and car.reason[0] == "limit"
    manager.options.max_grid = 12000
    assert manager.step(1000, 0.1)[0].on is True


def test_advice_only_tells():
    consumer = Consumer(Settings("c", "C", power=1000))
    manager = Engine()
    manager.consumers = [consumer]
    manager.switched(consumer, False, 0)
    for now in range(1000, 1400, 10):
        manager.update_budget(Values(grid=-3000, time=now), now)
        assert manager.step(now, 0.3, engine.ADVICE) == []
    assert consumer.reason[0] == "sun"


def test_settings_of_the_page_are_checked():
    settings = Settings.load(
        {"id": "a", "name": "A  B", "hours": "2,5", "mode": "x", "until": "25:00"}
        | {"block": "1", "sun_share": 500, "unknown": 1}
    )
    assert settings.hours == 2.5 and settings.mode == "sun" and settings.until == ""
    assert settings.block is True and settings.sun_share == 100
    assert settings.name == "A B"
    assert Settings.load(settings.dump()) == settings


# --- finding devices ---


def info(name, type_="MQTT2_DEVICE", sets="on off", readings=None, **more):
    return {
        "NAME": name,
        "TYPE": type_,
        "FHEMPYTYPE": more.pop("fhempy", ""),
        "sets": sets,
        "readings": readings or {},
        "attrs": more,
    }


def test_sources_are_found():
    infos = {
        i["NAME"]: i
        for i in (
            info(
                "wr",
                "fhempy",
                "",
                {"pv_power": "3000", "grid_power": "-500"}
                | {"load_power": "2500", "battery_soc": "50"},
                fhempy="goodwe",
            ),
            info("tib", "fhempy", "", {"current_price_total": "0.3"}, fhempy="tibber"),
            info("sml", readings={"Power_curr": "250", "Total_in": "123"}),
            info("plug", readings={"state": "on", "power": "12"}),
        )
    }
    found = discover.automatic(infos)
    assert {k: v["reading"] for k, v in found.items()} == {
        "solar": "pv_power",
        "grid": "grid_power",
        "load": "load_power",
        "soc": "battery_soc",
        "price": "current_price_total",
    }
    assert found["grid"]["unit"] == "W"
    names = [c["reading"] for c in discover.candidates("grid", infos)]
    assert names[0] == "grid_power" and "Power_curr" in names
    assert "Total_in" not in names


def test_consumers_and_their_commands():
    infos = {
        i["NAME"]: i
        for i in (
            info("Deckenlampe", readings={"state": "on"}),
            info(
                "Boiler", readings={"state": "OFF", "ENERGY_Power": "0"}, sets="ON OFF"
            ),
            info(
                "zap",
                "fhempy",
                "charge_mode:Fast,Eco,Eco+,Stopped",
                {"charge_mode": "Eco+", "plug_status": "x"},
                fhempy="zappi",
            ),
            info("box", sets="on off current:slider,6,1,32", alias="Wallbox"),
            info("sensor", sets="", readings={"temperature": "20"}),
        )
    }
    found = {c["device"]: c for c in discover.consumers(infos)}
    assert set(found) == {"Deckenlampe", "Boiler", "zap", "box"}
    assert found["Deckenlampe"]["score"] < 0 < found["Boiler"]["score"]
    assert found["Boiler"]["on_cmd"] == "ON"
    assert found["zap"]["on_cmd"] == "charge_mode Fast"
    assert found["zap"]["off_cmd"] == "charge_mode Stopped"
    assert found["box"]["level_cmd"] == "current" and found["box"]["level_max"] == 32
    zappi = Settings("z", "Z", on_cmd="charge_mode Fast", off_cmd="charge_mode Stopped")
    assert discover.is_on(infos["zap"], zappi) is None
    infos["zap"]["readings"]["charge_mode"] = "Stopped"
    assert discover.is_on(infos["zap"], zappi) is False
    assert discover.is_on(infos["Deckenlampe"], Settings("a", "a")) is True


def test_conditions():
    infos = {"Car": {"readings": {"soc": "79 %", "plug": "In"}}}
    check = discover.check_condition
    assert check("Car:soc>=80", infos) is False
    assert check("Car:soc<80", infos) is True
    assert check("Car:plug=in", infos) is True
    assert check("Car:plug!=in", infos) is False
    assert check("Car:other=1", infos) is None and check("nonsense", infos) is None


def test_every_text_exists_in_both_languages():
    values = {"at": DAY, "until": DAY, "watt": 1500, "need": 200, "ct": 12.3}
    for code in texts.REASONS:
        german = texts.reason(code, values, DAY, "DE")
        english = texts.reason(code, values, DAY, "EN")
        assert german and english and "{" not in german + english
    assert "1,5 kW" in texts.reason("no_sun", values, DAY, "DE")


def test_a_step_which_the_device_reports_later_does_not_disturb_the_surplus():
    heater = Consumer(Settings(id="h", name="h", device="h", mode="sun"))
    manager = Engine()
    manager.consumers.append(heater)
    heater.on, heater.owned, heater.measured = False, False, 0.0
    manager.update_budget(Values(grid=-6000, time=1000), 1000)
    heater.expected = True
    manager.switched(heater, True, 1010)
    # the meter sees 5 kW more, the device still reports 0 W
    assert manager.update_budget(Values(grid=-1000, time=1015), 1015) == 6000
    heater.measured = 5000.0
    assert manager.update_budget(Values(grid=-1000, time=1040), 1040) == 6000
