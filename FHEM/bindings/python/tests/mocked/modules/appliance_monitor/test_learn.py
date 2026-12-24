import random

from fhempy.lib.appliance_monitor import learn

MINUTE = 60
# a 40 °C program: water, heating, washing, a pause, rinsing, spinning
PROGRAM_SHORT = [
    (5, 8),
    (10, 2000),
    (15, 120),
    (4, 3),
    (20, 150),
    (3, 4),
    (15, 150),
    (3, 500),
]
# a 60 °C program: longer heating, a longer pause in the middle
PROGRAM_LONG = [
    (5, 8),
    (25, 2100),
    (30, 130),
    (6, 3),
    (40, 140),
    (10, 600),
    (4, 3),
    (6, 700),
]
# a dishwasher: dries an hour without power, then pumps out
DISHWASHER = [
    (8, 45),
    (14, 2000),
    (40, 45),
    (12, 2000),
    (8, 45),
    (55, 1.2),
    (2, 30),
]


def run_program(watch, program, start, scale=1.0, wobble=0, every=20, until=None):
    """feeds a program, every seconds a value; returns the time of its end"""
    t = start
    n = 0
    for minutes, power in program:
        end = t + int(minutes * MINUTE * scale)
        while t < end:
            if until is not None and t >= until:
                return t
            n += 1
            # some noise on the motor and heater
            value = power + (wobble * (n % 3 - 1) if power > 20 else 0)
            watch.feed(value, t)
            t += every
    return t


def finish(watch, end, power=1.0):
    """the power drops: seconds until done"""
    assert watch.feed(power, end) is None
    t = end
    while watch.start is not None:
        t += 1
        result = watch.tick(t)
        if result is not None:
            assert result == "done"
            return t - end
        assert t - end < 4 * 3600
    return None


def learned_washer():
    watch = learn.ApplianceWatch("washer", [])
    t = 0
    for program, scale in (
        (PROGRAM_SHORT, 1.0),
        (PROGRAM_LONG, 1.0),
        (PROGRAM_SHORT, 0.97),
        (PROGRAM_LONG, 1.03),
    ):
        end = run_program(watch, program, t, scale, wobble=100)
        finish(watch, end)
        t = end + 7200
    return watch, t


def test_first_program_waits():
    watch = learn.ApplianceWatch("washer", [])
    end = run_program(watch, PROGRAM_SHORT, 0)
    # nothing learned: the pauses of a washer are unknown
    assert finish(watch, end) == learn.APPLIANCE_DONE_MINUTES * 60
    run = watch.runs[0]
    # the start: above APPLIANCE_RUN_W, after taking in water
    assert run["seconds"] == 70 * MINUTE
    assert run["program"] == 1
    # both pauses are learned, with their power
    assert [(g[0] // MINUTE, g[1] // MINUTE, g[2]) for g in run["gaps"]] == [
        (25, 4, 3),
        (49, 3, 4),
    ]


def test_switched_off_first_program():
    # nothing learned, but 0 W: the washer switched itself off
    watch = learn.ApplianceWatch("washer", [])
    end = run_program(watch, PROGRAM_SHORT, 0)
    assert watch.feed(1, end) is None
    assert watch.idle_since == end and watch.running
    # counted from the drop of the power, not from the 0 W value
    assert finish(watch, end + 30, power=0) == learn.APPLIANCE_OFF_SECONDS - 30
    assert watch.idle_since is None
    # a dishwasher may dry at well below 1 W: it waits
    watch = learn.ApplianceWatch("dishwasher", [])
    end = run_program(watch, PROGRAM_SHORT, 0)
    assert finish(watch, end, power=0) == learn.APPLIANCE_DONE_MINUTES * 60


def test_switched_off_learned():
    watch, t = learned_washer()
    # an unknown program, but less power than in every learned pause
    end = run_program(watch, [(5, 8), (50, 2300)], t)
    assert finish(watch, end, power=0) == learn.APPLIANCE_QUICK_SECONDS


def test_end_within_30_seconds():
    watch, t = learned_washer()
    assert len(watch.runs) == 4
    for program in (PROGRAM_SHORT, PROGRAM_LONG):
        end = run_program(watch, program, t, 1.02, wobble=80)
        assert finish(watch, end) <= learn.APPLIANCE_QUICK_SECONDS + 1
        t = end + 7200
    assert len(watch.runs) == 6


def test_programs_are_told_apart():
    watch, _ = learned_washer()
    assert [r["program"] for r in watch.runs] == [1, 2, 1, 2]
    found = learn.programs(watch.runs)
    assert found[1]["runs"] == 2 and abs(found[1]["seconds"] - 70 * MINUTE) < 180
    assert found[2]["runs"] == 2


def test_pause_is_no_end():
    watch, t = learned_washer()
    # the long program pauses 6 minutes after 60 minutes at 3 W
    pause = t + 60 * MINUTE
    run_program(watch, PROGRAM_LONG, t, until=pause)
    assert watch.feed(3, pause) is None
    assert watch.deadline - pause > 6 * MINUTE
    # values during the pause don't shorten the wait
    for s in range(20, 5 * MINUTE, 20):
        assert watch.feed(3, pause + s) is None
    assert watch.deadline - pause > 6 * MINUTE
    assert watch.tick(pause + 5 * MINUTE) is None
    assert watch.running


def test_predicts_the_program():
    watch, t = learned_washer()
    for program, total, number in ((PROGRAM_SHORT, 75, 1), (PROGRAM_LONG, 126, 2)):
        run_program(watch, program, t, until=t + 40 * MINUTE)
        guess = watch.predict(t + 40 * MINUTE)
        # after 40 minutes the program is clear: a few minutes off at most
        assert abs(guess["end"] - (t + total * MINUTE)) <= 6 * MINUTE
        assert abs(guess["like"]["seconds"] - total * MINUTE) <= 5 * MINUTE
        assert guess["program"] == number
        end = run_program(watch, program, t)
        finish(watch, end)
        t = end + 7200
    # the time left told every few minutes is kept with the run
    assert watch.runs[-1]["guesses"]
    assert learn.guess_error(watch.runs[-1]) < 6


def test_new_program_waits():
    watch, t = learned_washer()
    # a program not learned yet: a long heater only
    end = run_program(watch, [(5, 8), (50, 2300)], t)
    assert watch.predict(end) is None
    assert watch.feed(3, end) is None
    assert watch.deadline == end + learn.APPLIANCE_DONE_MINUTES * 60


def test_dryer():
    watch = learn.ApplianceWatch("dryer", [])
    # a dryer: no pauses, ends quickly even without learned programs
    end = run_program(watch, [(60, 700), (10, 250)], 0)
    assert finish(watch, end, power=2) == learn.APPLIANCE_QUICK_SECONDS
    # turning the drum against creases afterwards is no program
    t = end + 60
    for _ in range(5):
        assert watch.feed(200, t) is None
        assert watch.feed(2, t + 20) is None
        assert not watch.running
        assert watch.tick(watch.next_check()) == "short"
        t += 3 * MINUTE
    assert watch.start is None and len(watch.runs) == 1
    assert watch.runs[0]["seconds"] == 70 * MINUTE


def test_trims_creases():
    # waited long (nothing learned): drum bursts after the end are cut off
    watch = learn.ApplianceWatch(None, [])
    end = run_program(watch, [(60, 700)], 0)
    t = end
    for _ in range(3):
        watch.feed(2, t)
        watch.feed(200, t + 3 * MINUTE)
        t += 3 * MINUTE + 20
    assert finish(watch, t, power=2) == learn.APPLIANCE_DONE_MINUTES * 60
    assert watch.runs[0]["seconds"] == 60 * MINUTE


def test_end_taken_back_when_the_power_returns():
    # the first run of a program with a long pause: the end was only waited
    # for, the power comes back -> it was a pause
    watch = learn.ApplianceWatch("washer", [])
    end = run_program(watch, [(5, 8), (30, 2000)], 0)
    assert finish(watch, end, power=3) == learn.APPLIANCE_DONE_MINUTES * 60
    assert len(watch.runs) == 1
    back = end + 12 * MINUTE
    assert watch.feed(500, back) == "resume"
    assert watch.running and watch.start == 5 * MINUTE
    assert watch.runs == []
    end = run_program(watch, [(20, 500)], back)
    finish(watch, end, power=3)
    run = watch.runs[0]
    # one run with the pause in the middle
    assert run["seconds"] == end - 5 * MINUTE
    assert [g[1] for g in run["gaps"]] == [12 * MINUTE]


def test_no_take_back_after_a_sure_end_or_when_emptied():
    watch, t = learned_washer()
    end = run_program(watch, PROGRAM_SHORT, t)
    finish(watch, end)
    # the learned program ended here: a new start is a new program
    assert watch.feed(2000, end + 5 * MINUTE) is None
    assert watch.start == end + 5 * MINUTE
    watch = learn.ApplianceWatch("washer", [])
    end = run_program(watch, [(5, 8), (30, 2000)], 0)
    finish(watch, end, power=3)
    watch.keep_end()
    assert watch.feed(500, end + 12 * MINUTE) is None
    assert len(watch.runs) == 1


def test_dishwasher_learns_the_pump_after_drying():
    watch = learn.ApplianceWatch("dishwasher", [])
    t = 0
    total = sum(m for m, _ in DISHWASHER) * MINUTE
    end = run_program(watch, DISHWASHER, t)
    # the first run: done 10 minutes into drying, the pump is a short burst
    assert watch.feed(0.3, end) is None
    t2 = end
    while watch.start is not None:
        t2 += 5
        watch.tick(t2)
    assert len(watch.runs) == 1
    # ... which the run gets: it is as long as the whole program
    assert abs(watch.runs[0]["seconds"] - total) <= MINUTE
    t = t2 + 7200
    for _ in range(2):
        end = run_program(watch, DISHWASHER, t)
        # drying is a learned pause now: done only after the pump, quickly
        assert finish(watch, end, power=0.3) <= learn.APPLIANCE_QUICK_SECONDS + 1
        assert abs(watch.runs[-1]["seconds"] - total) <= MINUTE
        t = end + 7200


def test_snapshot_and_resume():
    watch, t = learned_washer()
    run_program(watch, PROGRAM_LONG, t, until=t + 50 * MINUTE)
    snap = watch.snapshot()
    guess = watch.predict(t + 50 * MINUTE)
    again = learn.ApplianceWatch("washer", watch.runs)
    assert again.resume(snap, now=t + 52 * MINUTE)
    assert again.running and again.bins == watch.bins
    assert again.predict(t + 50 * MINUTE)["end"] == guess["end"]
    # too old: a new program
    assert not learn.ApplianceWatch("washer", []).resume(snap, now=t + 3 * 3600)


def test_keep_runs_keeps_rare_programs():
    runs = [{"program": 1, "bins": [1, 2, 3], "seconds": 1}] * 5 + [
        {"program": 2, "bins": [1, 2, 3], "seconds": 1}
    ]
    runs = [dict(r) for r in runs]
    learn.keep_runs(runs, limit=4)
    assert [r["program"] for r in runs] == [1, 1, 1, 2]


def test_params_are_cleaned():
    params = learn.clean_params({"warp": 1, "mode": "x", "nonsense": 3, "speed": True})
    assert params["warp"] == 1.0
    assert params["mode"] == learn.DEFAULT_PARAMS["mode"]
    assert params["speed"] == learn.DEFAULT_PARAMS["speed"]
    assert "nonsense" not in params


def varied_runs(count, seed=3):
    """runs of two programs whose heating takes longer or shorter"""
    rng = random.Random(seed)
    watch = learn.ApplianceWatch("washer", [])
    t = 0
    for i in range(count):
        program = PROGRAM_SHORT if i % 3 else PROGRAM_LONG
        heat = rng.uniform(0.7, 1.4)
        program = [(m * heat if w >= 2000 else m, w) for m, w in program]
        end = run_program(watch, program, t, rng.uniform(0.95, 1.05), wobble=60)
        finish(watch, end)
        t = end + 7200
    return watch


def test_optimize_finds_better_parameters():
    watch = varied_runs(10)
    assert learn.optimize(watch.runs[:3]) is None
    result = learn.optimize(watch.runs, watch.params, "washer")
    assert result["runs"] == 10
    assert result["cost"] <= result["before"]
    assert result["cost"] <= result["default"]
    assert set(result["params"]) == set(learn.DEFAULT_PARAMS)
    assert result["details"]["false_ends"] == 0
    watch.set_params(result["params"])
    assert watch.params == learn.clean_params(result["params"])
