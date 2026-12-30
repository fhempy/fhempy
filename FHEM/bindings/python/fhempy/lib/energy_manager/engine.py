"""Decides which device runs when. No FHEM access and no clock of its own,
so a whole day can be simulated in the tests.

Two layers: build_plans() looks up to 24 h ahead (forecast, prices,
deadlines) and is repeated all the time with the newest values. Engine.step()
switches by the power measured right now and by the plan.

Powers in W, grid positive: bought, battery positive: charging.
"""

import dataclasses
import math

from . import prices as price_tools
from .prices import SLOT

SUN, DAILY, HINT = "sun", "daily", "hint"
MODES = (SUN, DAILY, HINT)
AUTO, ADVICE, OFF = "auto", "advice", "off"
VOLT = 230
HORIZON = 96  # quarter hours
# the power of a device nobody measured yet
DEFAULT_POWER = 1000
# the measured surplus is averaged over about this time (s)
SMOOTH = 60
# the meter needs some time to see that a device was switched (s)
METER_DELAY = 20
# surplus must be there (missing) this long before a device is switched (s)
ON_DELAY = 120
OFF_DELAY = 300
# values of the meter older than this don't count (s)
STALE = 1800
# a running device below this share of its power for this long needs nothing
# at the moment (boiler hot, car full)
IDLE_SHARE = 0.1
IDLE_TIME = 300
# the power level of a wallbox or heating rod is changed at most this often (s)
LEVEL_INTERVAL = 30
# a switch command is repeated after this time without a reaction (s)
CONFIRM_TIME = 90
MAX_TRIES = 3
RETRY_TIME = 900
# somebody switched by hand: the manager keeps its hands off this long (s)
MANUAL_TIME = 7200
# one start costs as much as running this long at the average price (h):
# avoids switching on and off for a tenth of a cent
START_COST = 0.15


@dataclasses.dataclass
class Settings:
    """how a device is used, the user edits it on the page"""

    id: str
    name: str
    device: str = ""
    mode: str = SUN
    power: float = 0  # 0: measured by fhempy
    hours: float = 0  # per day (daily, hint)
    kwh: float = 0  # instead of hours
    until: str = ""
    block: bool = False  # without interruption
    extra: bool = True  # more than the goal while the sun is enough
    min_on: float = 10
    min_off: float = 5
    sun_share: float = 100
    price_max: float = 0  # ct/kWh, 0: off
    on_cmd: str = "on"
    off_cmd: str = "off"
    level_cmd: str = ""
    level_unit: str = "A3"
    level_min: float = 6
    level_max: float = 16
    only_if: str = ""
    done_if: str = ""
    notify: bool = False
    enabled: bool = True

    LIMITS = {
        "power": (0, 100000),
        "hours": (0, 24),
        "kwh": (0, 500),
        "min_on": (0, 720),
        "min_off": (0, 720),
        "sun_share": (10, 100),
        "price_max": (0, 300),
        "level_min": (0, 100000),
        "level_max": (0, 100000),
    }

    @classmethod
    def load(cls, data):
        """from the file or the page, wrong values become the default"""
        names = {f.name: f for f in dataclasses.fields(cls)}
        values = {}
        for key, value in data.items():
            field = names.get(key)
            if field is None:
                continue
            if key in cls.LIMITS:
                default = field.default
                value = price_tools.number(value, default, *cls.LIMITS[key])
            elif isinstance(field.default, bool):
                value = str(value).lower() in ("1", "true", "on", "yes")
            else:
                value = " ".join(str(value).split())
            values[key] = value
        result = cls(**values)
        if result.mode not in MODES:
            result.mode = SUN
        if result.until and price_tools.clock_minutes(result.until) is None:
            result.until = ""
        if result.level_unit not in ("A1", "A3", "W", "%"):
            result.level_unit = "A3"
        if result.level_max < result.level_min:
            result.level_max = result.level_min
        return result

    def dump(self):
        return dataclasses.asdict(self)


class Consumer:
    """a device and what happens with it right now"""

    def __init__(self, settings, state=None):
        self.settings = settings
        state = state or {}
        # measured, from the events
        self.on = None
        self.measured = None
        self.allowed = True
        self.reached = False
        # what the manager did
        self.owned = bool(state.get("owned"))
        self.changed = float(state.get("changed") or 0)
        # W before the last switch or change of the level, and when it was
        # last change of the power by a command or by hand
        self.stepped = 0.0
        self.expected = None
        self.sent = 0.0
        self.tries = 0
        self.level = None
        self.level_sent = 0.0
        self.hold = state.get("hold") or None
        # goal of the day
        self.cycle = float(state.get("cycle") or 0)
        self.ran = float(state.get("ran") or 0)
        self.energy = float(state.get("energy") or 0)
        self.learned = float(state.get("learned") or 0)
        self.good_since = None
        self.bad_since = None
        self.idle_since = None
        self.plan = []
        self.reason = ("start", {})
        self.unreachable = False

    def dump(self):
        return {
            "owned": self.owned,
            "changed": round(self.changed),
            "hold": self.hold,
            "cycle": round(self.cycle),
            "ran": round(self.ran),
            "energy": round(self.energy, 3),
            "learned": round(self.learned),
        }

    # --- power ---

    @property
    def variable(self):
        return bool(self.settings.level_cmd)

    def watts_of(self, level):
        unit = self.settings.level_unit
        if unit == "W":
            return level
        if unit == "%":
            return level / 100 * (self.settings.power or self.learned or DEFAULT_POWER)
        return level * VOLT * (3 if unit == "A3" else 1)

    def level_for(self, watt):
        """highest level which needs at most watt, within the limits"""
        s = self.settings
        per_unit = self.watts_of(1)
        level = math.floor(watt / per_unit + 1e-6) if per_unit > 0 else s.level_min
        return int(min(max(level, s.level_min), s.level_max))

    @property
    def nominal(self):
        """W while it runs (at full power)"""
        if self.variable:
            return self.watts_of(self.settings.level_max)
        return self.settings.power or self.learned or DEFAULT_POWER

    @property
    def smallest(self):
        if self.variable:
            return self.watts_of(self.settings.level_min)
        return self.nominal

    @property
    def idle(self):
        return self.idle_since is not None

    @property
    def power(self):
        """W it needs right now"""
        if not self.on:
            return 0.0
        if self.measured is not None:
            return max(0.0, self.measured)
        if self.variable and self.level is not None:
            return self.watts_of(self.level)
        return self.nominal

    def settling(self, ts):
        """is the last step too new for the meter value of ts?"""
        return ts < self.stepped + METER_DELAY

    # --- goal of the day ---

    def deadline(self, now):
        minutes = price_tools.clock_minutes(self.settings.until)
        return price_tools.next_clock(now, minutes or 0)

    def goal_seconds(self):
        s = self.settings
        if s.kwh > 0:
            left = max(0.0, s.kwh - self.energy)
            return self.ran + left * 1000 / max(self.nominal, 1) * 3600
        return s.hours * 3600

    def missing(self):
        """seconds which are still to run today"""
        if self.settings.mode == SUN or self.reached:
            return 0.0
        return max(0.0, self.goal_seconds() - self.ran)

    def new_cycle(self, now):
        end = self.deadline(now)
        if self.cycle != end:
            if self.cycle and self.cycle <= now or not self.cycle:
                self.ran = self.energy = 0.0
            self.cycle = end
            return True
        return False


@dataclasses.dataclass
class Values:
    """the measured values of the house"""

    solar: float | None = None
    grid: float | None = None
    load: float | None = None
    battery: float | None = None
    soc: float | None = None
    # when grid (or what it is calculated from) was measured
    time: float = 0

    def complete(self):
        """calculates what isn't measured from the rest"""
        battery = self.battery
        if battery is None and None not in (self.solar, self.grid, self.load):
            if self.soc is not None:
                battery = self.solar + self.grid - self.load
        grid, load = self.grid, self.load
        if grid is None and self.solar is not None and load is not None:
            grid = load - self.solar + (battery or 0)
        if load is None and grid is not None:
            load = max(0.0, (self.solar or 0) + grid - (battery or 0))
        return Values(self.solar, grid, load, battery, self.soc, self.time)


@dataclasses.dataclass
class Options:
    # the battery is charged first up to this level (%), above it the devices
    battery_first: float = 80
    battery_kwh: float = 0
    # W which always stay for the grid
    reserve: float = 0
    # W the house may buy at most for the devices, 0: no limit
    max_grid: float = 0


@dataclasses.dataclass
class Action:
    consumer: Consumer
    on: bool | None = None
    level: int | None = None


# --- planning ---


def cheapest_slots(costs, count, start_cost, running=False, block=False):
    """indexes of the count cheapest quarter hours, every start costs extra.
    block: all in a row."""
    total = len(costs)
    count = min(count, total)
    if count <= 0:
        return []
    if count == total:
        return list(range(total))
    if block:
        best, best_cost = 0, math.inf
        cost = sum(costs[:count])
        for first in range(total - count + 1):
            if first:
                cost += costs[first + count - 1] - costs[first - 1]
            if cost < best_cost - 1e-9:
                best, best_cost = first, cost
        return list(range(best, best + count))
    # best[on][n]: lowest cost with n used slots, the last one on or off
    off = [0.0] + [math.inf] * count
    on = [math.inf] * (count + 1)
    if running:
        on[0] = 0.0
    trace = []
    for cost in costs:
        new_off, new_on = off[:], [math.inf] * (count + 1)
        from_on = [False] * (count + 1)
        stay = [False] * (count + 1)
        for n in range(count + 1):
            if on[n] < new_off[n]:
                new_off[n] = on[n]
                from_on[n] = True
            if n:
                keep, start = on[n - 1], off[n - 1] + start_cost
                stay[n] = keep <= start
                new_on[n] = min(keep, start) + cost
        trace.append((from_on, stay))
        off, on = new_off, new_on
    result, n = [], count
    state_on = on[count] < off[count]
    for index in range(total - 1, -1, -1):
        from_on, stay = trace[index]
        if state_on:
            result.append(index)
            state_on = stay[n]
            n -= 1
        else:
            state_on = from_on[n]
    return sorted(result)


def slot_cost(power, sun, price, feed_in):
    """€ for a quarter of an hour"""
    free = min(power, max(sun, 0.0))
    return ((power - free) * price + free * feed_in) / 1000 * SLOT / 3600


def to_ranges(start, indexes):
    """[(from, to)] of quarter hours"""
    ranges = []
    for index in indexes:
        begin = start + index * SLOT
        if ranges and ranges[-1][1] == begin:
            ranges[-1][1] = begin + SLOT
        else:
            ranges.append([begin, begin + SLOT])
    return ranges


def surplus_forecast(solar, base, now, options, soc, live=None):
    """W left for the devices in each quarter hour. solar: forecast or None,
    base: expected need of the house, live: surplus measured right now"""
    if solar is None:
        result = [0.0] * len(base)
    else:
        result = [max(0.0, s - b) for s, b in zip(solar, base)]
    if options.battery_kwh and soc is not None and soc < options.battery_first:
        missing = (options.battery_first - soc) / 100 * options.battery_kwh * 1000
        for index, watt in enumerate(result):
            used = min(watt, missing * 3600 / SLOT)
            result[index] = watt - used
            missing -= used * SLOT / 3600
            if missing <= 0:
                break
    if live is not None:
        # clouds which the forecast doesn't know: the next hour is a mix
        live = max(0.0, live)
        for index, weight in enumerate((1.0, 0.75, 0.5, 0.25)):
            if index < len(result):
                result[index] = live * weight + result[index] * (1 - weight)
    return result


def plan_one(item, surplus, prices, feed_in, start):
    """plan of one device: {"slots": [...], "sun": share, "cost": €}.
    Takes what it uses from surplus. item: see plan_input()"""
    power = item["power"]
    average = sum(prices) / len(prices) if prices else 0
    if item["mode"] == SUN:
        need = item["smallest"] * item["sun_share"]
        slots = [i for i, watt in enumerate(surplus) if watt >= need > 0]
        for index in slots:
            surplus[index] -= min(surplus[index], power)
        return {"slots": to_ranges(start, slots), "sun": 1.0, "cost": 0.0}
    limit = max(0, min(len(surplus), item["limit"]))
    count = min(limit, math.ceil(item["missing"] / SLOT - 1e-6))
    costs = [
        slot_cost(power, surplus[i], prices[i], feed_in) + i * 1e-7
        for i in range(limit)
    ]
    if item["block"] and item["running"] and item["started"]:
        # don't interrupt what already runs
        slots = list(range(count))
    else:
        slots = cheapest_slots(
            costs,
            count,
            START_COST * power / 1000 * average,
            item["running"],
            item["block"],
        )
    used = sum(min(power, surplus[i]) for i in slots)
    result = {
        "slots": to_ranges(start, slots),
        "sun": used / (power * len(slots)) if slots and power else 0.0,
        "cost": sum(costs[i] for i in slots),
        "forced": count > 0 and count >= limit - 1,
    }
    for index in slots:
        surplus[index] -= min(surplus[index], power)
    return result


def plan_input(consumer, now):
    """what plan_one() needs, plain data for the thread"""
    s = consumer.settings
    end = consumer.deadline(now)
    if s.mode == HINT and not s.until:
        end = now + HORIZON * SLOT
    return {
        "id": s.id,
        "mode": s.mode,
        "power": consumer.nominal,
        "smallest": consumer.smallest,
        "sun_share": s.sun_share / 100,
        "missing": consumer.goal_seconds() if s.mode == HINT else consumer.missing(),
        "limit": int((end - price_tools.slot_start(now)) // SLOT),
        "block": s.block or s.mode == HINT,
        "running": bool(consumer.on),
        "started": consumer.owned and consumer.ran > 0,
        "active": s.enabled and consumer.allowed and not paused(consumer, now),
    }


def paused(consumer, now):
    hold = consumer.hold
    return bool(hold and hold["kind"] == "pause" and hold["until"] > now)


def build_plans(items, surplus, prices, feed_in, start):
    """{id: plan} in the order of the devices, the first one gets the sun
    first. Hints only look, they don't take anything away."""
    plans = {}
    for item in items:
        if not item["active"]:
            plans[item["id"]] = {"slots": [], "sun": 0.0, "cost": 0.0}
            continue
        left = surplus[:] if item["mode"] == HINT else surplus
        plans[item["id"]] = plan_one(item, left, prices, feed_in, start)
    return plans


# --- right now ---


class Engine:
    def __init__(self, options=None):
        self.options = options or Options()
        self.consumers = []
        self.budget = None
        self._budget_time = 0.0
        # W the battery takes while there is still something left for the grid
        self._battery_rate = None

    def get(self, key):
        for consumer in self.consumers:
            if key in (consumer.settings.id, consumer.settings.device):
                return consumer
        return None

    def update_budget(self, values, now):
        """W the devices may use together: what goes to the grid plus what
        they already use. Averaged, a cloud or a kettle isn't a reason to
        switch."""
        if values.grid is None or now - values.time > STALE:
            self.budget = None
            return None
        if (
            self.budget is not None
            and now - self._budget_time < SMOOTH
            and any(c.settling(values.time) for c in self.consumers)
        ):
            # the meter and the device report a step at different times,
            # together they would be wrong
            return self.budget
        surplus = -values.grid - self.options.reserve
        if values.battery is not None:
            if values.battery < 0:
                surplus += values.battery
            elif values.soc is None or values.soc >= self.options.battery_first:
                if values.soc is not None:
                    surplus += values.battery
            else:
                if values.grid < -100:
                    self._battery_rate = values.battery
                if self._battery_rate is not None:
                    # the devices took it away from the battery
                    surplus -= max(0.0, self._battery_rate - values.battery)
        running = sum(c.power for c in self.consumers if self.controls(c))
        budget = surplus + running
        if self.budget is None or now - self._budget_time > SMOOTH * 5:
            self.budget = budget
        else:
            weight = 1 - math.exp(-max(0.0, now - self._budget_time) / SMOOTH)
            self.budget += (budget - self.budget) * weight
        self._budget_time = now
        return self.budget

    @staticmethod
    def controls(consumer):
        """is it on because of the manager? What somebody switched on by hand
        belongs to the house"""
        return bool(consumer.on and consumer.owned)

    def step(self, now, price, mode=AUTO):
        """[Action] for this moment"""
        left = self.budget
        actions = []
        for consumer in self.consumers:
            if consumer.settings.mode == HINT:
                self._hint(consumer, now)
                continue
            self._measure(consumer, now)
            want, code, info = self._want(consumer, now, left, price)
            want, code, info = self._settle(consumer, now, want, code, info, left)
            consumer.reason = (code, info)
            level = None
            if (
                want
                and left is not None
                and (self.controls(consumer) or not consumer.on)
            ):
                used, level = self._use(consumer, left, code)
                left -= used
            elif want and consumer.variable:
                level = int(consumer.settings.level_max)
            if mode != AUTO:
                continue
            action = self._action(consumer, now, want, level)
            if action is not None:
                actions.append(action)
        return actions

    @staticmethod
    def _hint(consumer, now):
        plan = consumer.plan
        if not plan:
            consumer.reason = ("nothing", {})
        elif plan[0][0] <= now:
            consumer.reason = ("hint_now", {})
        else:
            consumer.reason = ("hint", {"at": plan[0][0]})

    @staticmethod
    def _measure(consumer, now):
        """learns the power, notices that it doesn't need anything"""
        if not consumer.on or consumer.measured is None:
            consumer.idle_since = None
            return
        if consumer.measured >= max(15, consumer.nominal * IDLE_SHARE):
            consumer.idle_since = None
            if not consumer.variable and now - consumer.changed > 60:
                old = consumer.learned
                consumer.learned = (
                    old + (consumer.measured - old) * 0.02 if old else consumer.measured
                )
        elif not consumer.settings.power and not consumer.learned:
            # a small device: 10 % of the assumed 1000 W says nothing
            if now - consumer.changed > 60 and consumer.measured > 1:
                consumer.learned = consumer.measured
        elif consumer.idle_since is None and now - consumer.changed > IDLE_TIME:
            consumer.idle_since = now

    def _use(self, consumer, left, code):
        """(W it takes from the budget, power level)"""
        if consumer.variable:
            if code in ("sun", "sun_wait", "min_on"):
                level = consumer.level_for(left)
            else:
                level = int(consumer.settings.level_max)
            watt = consumer.watts_of(level)
            if consumer.idle:
                watt = consumer.power
            return watt, level
        if consumer.idle:
            return consumer.power, None
        return consumer.nominal, None

    def _want(self, consumer, now, left, price):
        """what would be right, without the delays: (on, reason, details)"""
        s = consumer.settings
        hold = consumer.hold
        if hold and hold["until"] <= now:
            hold = consumer.hold = None
        if not s.enabled:
            return False, "disabled", {}
        if hold and hold["kind"] == "manual":
            return bool(consumer.on), "manual", {"until": hold["until"]}
        if hold and hold["kind"] == "pause":
            return False, "paused", {"until": hold["until"]}
        if hold and hold["kind"] == "run":
            return True, "started", {"until": hold["until"]}
        if not consumer.allowed:
            return False, "not_allowed", {}
        if consumer.reached:
            return False, "reached", {}
        if s.mode == DAILY and consumer.missing() <= 0 and not s.extra:
            return False, "done", {}
        sun = self._sun(consumer, now, left)
        if sun:
            return True, sun, {"watt": left}
        if s.price_max and price is not None and price * 100 <= s.price_max:
            return self._limited(consumer, left, "price", {"ct": price * 100})
        if s.mode == DAILY:
            if consumer.missing() <= 0:
                return False, "done", {}
            for start, end in consumer.plan:
                if start <= now < end:
                    return self._limited(consumer, left, "plan", {"until": end})
        if consumer.good_since is not None:
            return False, "soon", {}
        if s.mode == DAILY:
            upcoming = [start for start, _ in consumer.plan if start > now]
            if upcoming:
                return False, "waiting", {"at": upcoming[0]}
        if left is None:
            return False, "no_values", {}
        return (
            False,
            "no_sun",
            {
                "watt": max(0.0, left),
                "need": consumer.smallest * s.sun_share / 100,
            },
        )

    def _limited(self, consumer, left, code, info):
        """only if the house doesn't buy too much then"""
        limit = self.options.max_grid
        if limit and left is not None:
            buys = consumer.nominal - left
            if consumer.variable:
                buys = consumer.smallest - left
            if buys > limit:
                return False, "limit", {}
        return True, code, info

    def _sun(self, consumer, now, left):
        """ "sun", "sun_wait" (short of sun, but not for long) or None"""
        if left is None:
            consumer.good_since = consumer.bad_since = None
            return None
        need = consumer.smallest * consumer.settings.sun_share / 100
        running = self.controls(consumer)
        if consumer.idle and running:
            # hot or full: it takes almost nothing, but may start again
            need = consumer.power
        enough = left >= need * (0.95 if running else 1.05)
        if enough:
            consumer.bad_since = None
            if consumer.good_since is None:
                consumer.good_since = now
            if running or now - consumer.good_since >= ON_DELAY:
                return "sun"
            return None
        consumer.good_since = None
        if running and consumer.reason[0] in ("sun", "sun_wait"):
            if consumer.bad_since is None:
                consumer.bad_since = now
            if now - consumer.bad_since < OFF_DELAY:
                return "sun_wait"
        consumer.bad_since = None
        return None

    @staticmethod
    def _settle(consumer, now, want, code, info, left):
        """shortest time on and off, both don't count for the user"""
        s = consumer.settings
        if code in ("manual", "paused", "started", "disabled", "reached"):
            return want, code, info
        since = now - consumer.changed
        if consumer.on and consumer.owned and not want:
            if since < s.min_on * 60 and code != "not_allowed":
                end = consumer.changed + s.min_on * 60
                return True, "min_on", {"until": end}
        if not consumer.on and want and consumer.changed:
            if since < s.min_off * 60:
                end = consumer.changed + s.min_off * 60
                return False, "min_off", {"at": end}
        return want, code, info

    def _action(self, consumer, now, want, level):
        if consumer.hold and consumer.hold["kind"] == "manual":
            return None
        if want and not consumer.on:
            return self._switch(consumer, now, True, level)
        if not want and consumer.on:
            # on, but not by the manager: only the user switches it off
            if not consumer.owned and consumer.reason[0] != "paused":
                consumer.reason = ("foreign", {})
                return None
            return self._switch(consumer, now, False, None)
        if want and consumer.on:
            if consumer.reason[0] == "started" or not consumer.owned:
                consumer.owned = True
            if (
                consumer.variable
                and level is not None
                and level != consumer.level
                and now - consumer.level_sent >= LEVEL_INTERVAL
            ):
                consumer.stepped = now
                consumer.level, consumer.level_sent = level, now
                return Action(consumer, level=level)
        return None

    @staticmethod
    def _switch(consumer, now, on, level):
        if consumer.expected == on:
            wait = CONFIRM_TIME if consumer.tries < MAX_TRIES else RETRY_TIME
            if now - consumer.sent < wait:
                return None
            if consumer.tries >= MAX_TRIES:
                consumer.unreachable = True
        else:
            consumer.tries = 0
        consumer.expected = on
        consumer.sent = now
        consumer.tries += 1
        if level is not None:
            consumer.level, consumer.level_sent = level, now
        return Action(consumer, on=on, level=level)

    def switched(self, consumer, on, now):
        """the device reports on or off. Returns "manual" if somebody else
        switched it."""
        old = consumer.on
        if on == old or on is None:
            if on is not None and consumer.expected == on:
                consumer.expected = None
            return None
        if old is not None:
            consumer.stepped = now
        consumer.on = on
        if consumer.expected == on:
            consumer.expected = None
            consumer.tries = 0
            consumer.unreachable = False
            consumer.changed = now
            consumer.owned = on
            return "own"
        if old is None:
            # first value after the start: owned is from the file
            if not on:
                consumer.owned = False
            return None
        consumer.changed = now
        consumer.owned = False
        consumer.expected = None
        consumer.unreachable = False
        consumer.hold = {"kind": "manual", "until": now + MANUAL_TIME}
        return "manual"

    def account(self, seconds, values):
        """adds the time and energy of the devices. Returns [(consumer, kWh,
        kWh of it from the sun)]"""
        running = [c for c in self.consumers if c.on and c.settings.mode != HINT]
        for consumer in running:
            consumer.ran += seconds
            consumer.energy += consumer.power / 1000 * seconds / 3600
        own = [c for c in running if self.controls(c)]
        bought = max(0.0, values.grid) if values.grid is not None else None
        result = []
        # the last in the list is the first which runs with bought power
        for consumer in reversed(own):
            watt = consumer.power
            if bought is None:
                from_grid = watt
            else:
                from_grid = min(watt, bought)
                bought -= from_grid
            hours = seconds / 3600000
            result.append((consumer, watt * hours, (watt - from_grid) * hours))
        return result
