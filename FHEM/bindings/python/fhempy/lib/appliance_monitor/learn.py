"""Learns the programs of a washing machine, dryer or dishwasher from the power
of its plug, without any setup.

Every finished program is kept as a power profile (average power per minute
and its pauses) and sorted into a learned program ("Program 2" = all runs
which look alike). A running program is compared with the learned runs by
dynamic time warping, which gives

- the program which runs and the time left,
- whether a drop of the power is a pause of the program or its end, so the
  end is reported within 30 seconds.

The comparison has a few parameters (how the power is compared, how much a
faster or slower program costs, how similar a run must be, ...). optimize()
replays the learned runs with many parameter sets (each run predicted only
from the runs before it, exactly like it ran live) and keeps the set with the
smallest error. It runs again after every new program and every
night, so the predictions get better with every program.

Pure Python without I/O, used by the module appliance_monitor and by the dashboard
(which uses ApplianceWatch only to find plugs of appliances nobody told it
about yet).
"""

import math
import time

APPLIANCES = ("washer", "dryer", "dishwasher")
# above this the appliance runs
APPLIANCE_RUN_W = 15
# a program heats or spins: more than a TV, a lamp or a router ever draws
APPLIANCE_PEAK_W = 300
APPLIANCE_MIN_MINUTES = 20
# below APPLIANCE_RUN_W this long: the program is done, used only while
# nothing is learned about a plug yet
APPLIANCE_DONE_MINUTES = 10
# the end is reported this long after the power dropped, when the learned
# programs say that the program ends here
APPLIANCE_QUICK_SECONDS = 30
# no power at all: the electronics of a washing machine draw a few W in
# every pause of a program, 0 W means it switched itself off. Without
# learned programs a washer is done this long after it reads 0 W.
APPLIANCE_OFF_W = 0.5
APPLIANCE_OFF_SECONDS = 60
# a pause the learned programs know may take this long at most
APPLIANCE_MAX_PAUSE = 90 * 60
# shorter dips below APPLIANCE_RUN_W are no pause
APPLIANCE_GAP_SECONDS = 30
# a program shows as running after this, a dryer turning its drum against
# creases or a kettle do not
APPLIANCE_CONFIRM_SECONDS = 180
APPLIANCE_BURST_SECONDS = 90
# power profiles: average power per APPLIANCE_BIN seconds
APPLIANCE_BIN = 60
# learned runs kept per plug. Above this the oldest run of the program with
# the most runs goes, so rarely used programs stay known.
APPLIANCE_RUNS = 60
# durations of the last programs used for "about 20 min left"
APPLIANCE_KEEP = 5
# only a hint for the suggestion, the user confirms
APPLIANCE_HINTS = {
    "washer": ("wasch", "washer", "washing", "laundry"),
    "dryer": ("trockn", "dryer", "tumble"),
    "dishwasher": ("spülm", "spuelm", "geschirr", "dishwasher", "dish"),
}

# parameters of the comparison, optimize() finds the best ones per plug
DEFAULT_PARAMS = {
    # the power is compared as W ** level: the difference of 2000 and 2100 W
    # matters less than of 0 and 100 W
    "level": 0.5,
    # cost of a minute faster or slower than the learned run
    "warp": 0.5,
    # mean difference per minute up to which a learned run is like the
    # running one, in units of the difference of 1800 and 2000 W
    "match": 1.3,
    # program: time left of the likeliest learned program, blend: of all
    # similar runs, auto: program when it is clear, otherwise blend
    "mode": "auto",
    # 0..1: a program which ran slower than the learned one so far (cold
    # water, a big load) also takes longer for the rest
    "speed": 0.5,
    # a learned pause may take this much longer before it is the end
    "pause": 1.3,
}
LEVELS = (0.5, 0.33)
WARPS = (0.25, 0.5, 1.0)
MATCHES = (0.9, 1.3, 1.9, 2.8)
MODES = ("auto", "program", "blend")
# mode auto: the likeliest program when it has this share of the weight,
# otherwise all similar runs (early in a program many programs look alike)
AUTO_SHARE = 0.7
SPEEDS = (0.0, 0.5, 1.0)
PAUSES = (1.2, 1.3, 1.6)
# runs compared with each other at most when optimizing (CPU of a Pi)
OPTIMIZE_TARGETS = 24
OPTIMIZE_REFS = 40
# minutes between two checks of the remaining time when optimizing
OPTIMIZE_STEP = 5
# a pause taken for the end costs this many minutes of error
FALSE_END_COST = 20
# a run belongs to a program when it is this much more alike than "match"
PROGRAM_SIMILAR = 1.6
# and its length differs by less than this share
PROGRAM_LENGTH = 0.25
# a saved running program is continued after a restart of fhempy when its
# last value is not older than this
RESUME_SECONDS = 15 * 60
# the power comes back this soon after an end which was not sure (no learned
# program ended there, only waited long enough): it was a pause, the end is
# taken back and the program continues, the learned run gets the pause
UNDO_SECONDS = 20 * 60
# a short burst of power up to APPLIANCE_MAX_PAUSE after such an end (e.g. a
# dishwasher pumps out after drying without power for an hour) belongs to the
# program: the learned run gets the pause and the burst, so the next run of
# this program waits for it


def appliance_guess(name):
    """washer/dryer/dishwasher from the name, None: no idea"""
    text = str(name or "").lower()
    for what, words in APPLIANCE_HINTS.items():
        if any(w in text for w in words):
            return what
    return None


def typical_seconds(durations):
    """median of the last programs, None: none yet"""
    values = sorted(d for d in durations or [] if isinstance(d, (int, float)) and d > 0)
    if not values:
        return None
    return int(values[len(values) // 2])


def clean_params(params):
    """DEFAULT_PARAMS with the valid values of params"""
    result = dict(DEFAULT_PARAMS)
    for key, value in (params or {}).items():
        if key not in result:
            continue
        if key == "mode":
            if value in MODES:
                result[key] = value
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            result[key] = float(value)
    return result


def level_of(power, exponent):
    return max(0.0, float(power)) ** exponent


def match_limit(params):
    """largest mean difference per minute of a similar run"""
    e = params["level"]
    return params["match"] * (2000**e - 1800**e)


def usable_runs(runs):
    """learned runs which look like a program: at least 3 minutes"""
    return [
        r for r in runs or [] if isinstance(r, dict) and len(r.get("bins") or []) >= 3
    ]


# --- dynamic time warping ---


def dtw_row(prev, i, q, ref, warp):
    """row i of the open end dynamic time warping of the running program
    against a learned one, within a band: (first column, costs). Each step
    which is not diagonal costs warp."""
    last = len(ref) - 1
    band = max(5, (i + 1) // 4)
    hi = min(last, i + band)
    lo = min(max(0, i - band), hi)
    costs = []
    for j in range(lo, hi + 1):
        if prev is None:
            best = 0.0 if j == 0 else math.inf
        else:
            plo, pcosts = prev
            best = math.inf
            if plo <= j < plo + len(pcosts):
                best = pcosts[j - plo] + warp
            if plo <= j - 1 < plo + len(pcosts):
                best = min(best, pcosts[j - 1 - plo])
        if costs:
            best = min(best, costs[-1] + warp)
        costs.append(abs(q - ref[j]) + best)
    return lo, costs


def row_match(row, fed):
    """(mean difference, column) of the best position in a row"""
    if not row or not row[1]:
        return None
    lo, costs = row
    j = min(range(len(costs)), key=costs.__getitem__)
    return costs[j] / fed, lo + j


def dtw_distance(a, b, warp):
    """mean difference per minute of two whole runs (closed end)"""
    if not a or not b:
        return math.inf
    row = None
    for i, q in enumerate(a):
        row = _full_row(row, i, q, b, warp, len(a))
    lo, costs = row
    last = len(b) - 1
    if not lo <= last < lo + len(costs):
        return math.inf
    return costs[last - lo] / max(len(a), len(b))


def _full_row(prev, i, q, ref, warp, length):
    """like dtw_row with a band around the diagonal of both lengths"""
    last = len(ref) - 1
    centre = round(i * last / max(1, length - 1))
    band = max(5, max(length, len(ref)) // 4)
    hi = min(last, centre + band)
    lo = min(max(0, centre - band), hi)
    costs = []
    for j in range(lo, hi + 1):
        if prev is None:
            best = 0.0 if j == 0 else math.inf
        else:
            plo, pcosts = prev
            best = math.inf
            if plo <= j < plo + len(pcosts):
                best = pcosts[j - plo] + warp
            if plo <= j - 1 < plo + len(pcosts):
                best = min(best, pcosts[j - 1 - plo])
        if costs:
            best = min(best, costs[-1] + warp)
        costs.append(abs(q - ref[j]) + best)
    return lo, costs


# --- from similar runs to a prediction ---


def choose(found, params):
    """found: (difference, run, position in s) of all learned runs ->
    the similar ones, best first: (run, position, weight 0..1)"""
    limit = match_limit(params)
    ordered = sorted(found, key=lambda f: f[0])
    found = [f for f in ordered if f[0] <= limit]
    if not found:
        # nothing really alike: the nearest run when it is not far off (a
        # program learned only once or twice varies more)
        if ordered and ordered[0][0] <= 2 * limit:
            return [(ordered[0][1], ordered[0][2], 1.0)]
        return []
    best = found[0][0]
    scale = max(limit / 3, best)
    result = []
    for distance, run, position in found[:8]:
        weight = math.exp(-(distance - best) / scale)
        if weight >= 0.2:
            result.append((run, position, weight))
    return result


def _weighted_median(pairs):
    pairs = sorted(pairs)
    total = sum(w for _, w in pairs)
    acc = 0.0
    for value, weight in pairs:
        acc += weight
        if acc >= total / 2:
            return value
    return pairs[-1][0]


def likeliest(chosen, params):
    """the runs of the likeliest program (all similar runs with mode blend
    or with mode auto while no program is clear)"""
    if params["mode"] == "blend" or not chosen:
        return chosen
    scores = {}
    for run, _, weight in chosen:
        key = run.get("program") or id(run)
        scores[key] = scores.get(key, 0.0) + weight
    best = max(scores, key=scores.get)
    if params["mode"] == "auto" and scores[best] < AUTO_SHARE * sum(scores.values()):
        return chosen
    return [c for c in chosen if (c[0].get("program") or id(c[0])) == best]


def time_left(chosen, ran, params):
    """seconds left of the running program after ran seconds, from the
    similar runs, None: none"""
    items = likeliest(chosen, params)
    if not items:
        return None
    left = _weighted_median([(max(0, r["seconds"] - p), w) for r, p, w in items])
    total = sum(w for _, _, w in items)
    position = sum(p * w for _, p, w in items) / total
    if params["speed"] and position >= 600 and ran > 0:
        ratio = min(1.33, max(0.75, ran / position))
        left *= ratio ** params["speed"]
    return left


def fallback_left(runs, ran):
    """time left from the typical length when no learned run is similar"""
    typical = typical_seconds([r.get("seconds") for r in runs])
    if typical is None:
        return None
    return max(0, typical - ran)


def pause_levels(runs):
    return [g[2] for r in runs for g in r.get("gaps", []) if len(g) > 2]


def below_pauses(runs, power):
    """less power than in every pause of the learned programs"""
    levels = pause_levels(runs)
    if not levels:
        return False
    lowest = min(levels)
    if lowest >= 1.0 and power < 0.6 * lowest:
        return True
    if power < APPLIANCE_OFF_W <= lowest:
        return True
    # the power after the end of the learned programs (standby) was always
    # well below every pause
    ends = [r["end_w"] for r in runs if isinstance(r.get("end_w"), (int, float))]
    if len(ends) >= 2 and max(ends) < 0.6 * lowest:
        return power <= max(ends) * 1.2 + 0.1
    return False


def first_wait(what, power):
    """seconds until done while nothing is learned about the plug"""
    if what == "dryer":
        # a dryer turns its drum all the time, there are no pauses
        return APPLIANCE_QUICK_SECONDS
    if what == "washer" and power < APPLIANCE_OFF_W:
        # switched off: a dishwasher may dry at well below 1 W
        return APPLIANCE_OFF_SECONDS
    return APPLIANCE_DONE_MINUTES * 60


def wait_after_drop(runs, chosen, power, what, params, ran=None, paused=0):
    """seconds after the power dropped until the program is done.
    runs: all learned runs, chosen: the similar ones (see choose), ran:
    seconds since the start of the running program, paused: seconds since
    the power dropped (the position in the learned runs moved on since)"""
    if not runs:
        return first_wait(what, power)
    if below_pauses(runs, power):
        # less than in any pause of the learned programs: off or standby
        return APPLIANCE_QUICK_SECONDS
    if not chosen:
        # a program not learned yet
        return APPLIANCE_DONE_MINUTES * 60
    total = sum(w for _, _, w in chosen)
    ending = 0.0
    pausing = 0.0
    pauses = []
    for run, position, weight in chosen:
        # where the power dropped
        position = max(0, position - paused)
        near = max(300, 0.1 * run["seconds"])
        here = [g[1] for g in run.get("gaps", []) if abs(g[0] - position) <= near]
        if here:
            pauses.extend(here)
            pausing += weight
        elif run["seconds"] - position <= max(180, 0.05 * run["seconds"]):
            # a run which ended here, unless the running program took much
            # longer so far (a longer program with the same end phase)
            if ran is None or ran <= 1.2 * run["seconds"] + 300:
                ending += weight
    if ending > total / 2 and ending > 2 * pausing:
        return APPLIANCE_QUICK_SECONDS
    if pauses:
        # the learned program pauses here
        return min(APPLIANCE_MAX_PAUSE, max(pauses) * params["pause"] + 60)
    # an unknown pause: as long as the longest learned one
    longest = [g[1] for r in runs for g in r.get("gaps", [])]
    return min(
        APPLIANCE_DONE_MINUTES * 60,
        max(60, 1.5 * max(longest) if longest else 60),
    )


# --- programs ---


def assign_program(runs, profile, params):
    """the learned program of a finished run: the program of the most alike
    run, a new program if none is alike enough"""
    levels = [level_of(b, params["level"]) for b in profile.get("bins") or []]
    limit = match_limit(params) * PROGRAM_SIMILAR
    best = None
    for run in usable_runs(runs):
        if run is profile or not run.get("program"):
            continue
        length = max(run["seconds"], profile["seconds"], 1)
        if abs(run["seconds"] - profile["seconds"]) / length > PROGRAM_LENGTH:
            continue
        ref = [level_of(b, params["level"]) for b in run["bins"]]
        distance = dtw_distance(levels, ref, params["warp"])
        if distance <= limit and (best is None or distance < best[0]):
            best = (distance, run["program"])
    if best is not None:
        return best[1]
    return max([r.get("program") or 0 for r in runs if isinstance(r, dict)] + [0]) + 1


def keep_runs(runs, limit=APPLIANCE_RUNS):
    """drops runs above limit: the oldest of the program with the most runs"""
    while len(runs) > limit:
        counts = {}
        for run in runs:
            key = run.get("program") if isinstance(run, dict) else None
            counts[key] = counts.get(key, 0) + 1
        most = max(counts.values())
        for index, run in enumerate(runs):
            key = run.get("program") if isinstance(run, dict) else None
            if counts[key] == most:
                del runs[index]
                break


def programs(runs):
    """{program: {"runs": n, "seconds": median length, "last": start}}"""
    result = {}
    for run in usable_runs(runs):
        key = run.get("program")
        if not key:
            continue
        entry = result.setdefault(key, {"runs": 0, "lengths": [], "last": 0})
        entry["runs"] += 1
        entry["lengths"].append(run["seconds"])
        entry["last"] = max(entry["last"], run.get("start", 0))
    for entry in result.values():
        entry["seconds"] = typical_seconds(entry.pop("lengths"))
    return result


# --- the running program ---


class ApplianceWatch:
    """follows the power of a plug: a program starts above APPLIANCE_RUN_W
    and ends when the power stays below it. Only programs of at least
    APPLIANCE_MIN_MINUTES with a peak of APPLIANCE_PEAK_W count, so a coffee
    machine, a kettle or a TV are no washing machine.

    Every program is learned as a power profile (average power per minute
    and its pauses). A running program is compared with the learned ones
    (dynamic time warping, a few additions per minute), which gives the
    remaining time of this program and tells a pause of the program from
    its end: when the learned programs end where the power drops, the end
    is reported APPLIANCE_QUICK_SECONDS later."""

    def __init__(self, what=None, runs=None, params=None):
        # washer, dryer, dishwasher or None: not known yet
        self.what = what
        # learned programs of this plug, oldest first, see profile()
        self.runs = runs if runs is not None else []
        self.params = clean_params(params)
        # last power and length of the last program
        self.power = 0
        self.seconds = 0
        self.ended = None
        # the last finished program
        self.profile = None
        # the last end, when it was not sure: (running program, learned run,
        # end), see UNDO_SECONDS
        self._undo = None
        # (learned run, end) of the last end which was not sure, a short
        # burst afterwards is added to the run
        self._tail = None
        self._reset()

    def _reset(self):
        self.start = None
        self.last_active = None
        self.peak = 0
        # time when the program is done if the power stays low
        self.deadline = None
        self.confirmed = False
        # average power per APPLIANCE_BIN seconds
        self.bins = []
        self._acc = 0.0
        self._time = None
        # pauses: [seconds after start, length, lowest power]
        self.gaps = []
        self._gap_start = None
        self._gap_min = None
        # dynamic time warping against the learned programs
        self._refs = []
        self._rows = []
        self._fed = 0
        # the remaining time told every OPTIMIZE_STEP minutes:
        # [minutes after start, minutes left]
        self.guesses = []
        # the end is sure when the power drops below its pauses or a learned
        # program ends here, otherwise it is only waited long enough
        self._sure = False

    def set_params(self, params):
        """new parameters (after optimize): the running program is compared
        again from its start"""
        self.params = clean_params(params)
        if self.start is not None:
            self._compare_again()

    @property
    def running(self):
        """a program runs, shown on the tablets"""
        return self.start is not None and self.confirmed

    @property
    def idle_since(self):
        """time since the power is below APPLIANCE_RUN_W in a running
        program (a pause or the end), None: it draws power"""
        if not self.running or self.power >= APPLIANCE_RUN_W:
            return None
        return self._gap_start

    def feed(self, power, now):
        """'start', 'done', 'short' (no program) or None"""
        if power is None:
            return None
        if self.start is not None:
            self._advance(now)
        before, self.power = self.power, power
        resumed = False
        if power >= APPLIANCE_RUN_W:
            if self.start is None:
                resumed = self._take_back(now)
                if not resumed:
                    self._begin(now)
            if self._gap_start is not None:
                if now - self._gap_start >= APPLIANCE_GAP_SECONDS:
                    self.gaps.append(
                        [
                            int(self._gap_start - self.start),
                            int(now - self._gap_start),
                            round(self._gap_min, 1),
                        ]
                    )
            self._gap_start = None
            self.deadline = None
            self.last_active = now
            self.peak = max(self.peak, power)
        elif self.start is not None:
            if before >= APPLIANCE_RUN_W or self._gap_start is None:
                # plugs report changes only: it ran until now
                self.last_active = now
                self._gap_start = now
                self._gap_min = power
            else:
                self._gap_min = min(self._gap_min, power)
            self._learn()
            # every new low value may tell more: decide again
            wait = self.done_wait(power)
            self.deadline = self.last_active + wait
            self._sure = wait <= APPLIANCE_QUICK_SECONDS or (
                power < APPLIANCE_OFF_W and wait <= APPLIANCE_OFF_SECONDS
            )
        if resumed:
            return "resume"
        return self.tick(now)

    def _take_back(self, now):
        """the power is back soon after an end which was not sure: the
        program continues (True)"""
        undo, self._undo = self._undo, None
        if undo is None:
            return False
        snap, profile, ended = undo
        if not 0 <= now - ended <= UNDO_SECONDS:
            return False
        if profile is not None:
            for index, run in enumerate(self.runs):
                if run is profile:
                    del self.runs[index]
                    break
        if not self.resume(snap, now, force=True):
            return False
        self._advance(now)
        return True

    def keep_end(self):
        """somebody was at the appliance after the end: it is sure"""
        self._undo = None
        self._tail = None

    def tick(self, now):
        """the same results as feed, without a new power value"""
        if self.start is None:
            return None
        if not self.confirmed and (
            self.last_active - self.start >= APPLIANCE_CONFIRM_SECONDS
            or (
                self.power >= APPLIANCE_RUN_W
                and now - self.start >= APPLIANCE_CONFIRM_SECONDS
            )
        ):
            self.confirmed = True
            return "start"
        if self.power >= APPLIANCE_RUN_W or self.deadline is None:
            return None
        if now < self.deadline:
            return None
        return self._finish()

    def next_check(self):
        """time when tick has something to tell without a new power value"""
        if self.start is None:
            return None
        times = []
        if not self.confirmed and self.power >= APPLIANCE_RUN_W:
            times.append(self.start + APPLIANCE_CONFIRM_SECONDS)
        if self.deadline is not None and self.power < APPLIANCE_RUN_W:
            times.append(self.deadline)
        return min(times) if times else None

    # --- the profile of the running program ---

    def _begin(self, now):
        self._reset()
        self.start = now
        self._time = now
        self._compare_again()

    def _compare_again(self):
        exponent = self.params["level"]
        self._refs = [
            (r, [level_of(b, exponent) for b in r["bins"]])
            for r in usable_runs(self.runs)
        ]
        self._rows = [None] * len(self._refs)
        self._fed = 0
        self._learn()

    def _advance(self, now):
        """the power stays the same until the next value"""
        t = self._time
        if t is None or now <= t:
            return
        while t < now:
            bin_end = self.start + (len(self.bins) + 1) * APPLIANCE_BIN
            step = min(now, bin_end) - t
            self._acc += self.power * step
            t += step
            if t >= bin_end:
                self.bins.append(int(round(self._acc / APPLIANCE_BIN)))
                self._acc = 0.0
        self._time = now
        self._learn()

    def _learn(self):
        """compare every new full minute with the learned programs: one row
        of the dynamic time warping per minute and learned program"""
        exponent = self.params["level"]
        warp = self.params["warp"]
        while self._fed < len(self.bins):
            i = self._fed
            q = level_of(self.bins[i], exponent)
            for k, (_, ref) in enumerate(self._refs):
                self._rows[k] = dtw_row(self._rows[k], i, q, ref, warp)
            self._fed += 1
            told = self.guesses and self.guesses[-1][0] >= self._fed
            if self._fed % OPTIMIZE_STEP == 0 and self.confirmed and not told:
                guess = self.predict(self.start + self._fed * APPLIANCE_BIN)
                if guess is not None:
                    self.guesses.append(
                        [self._fed, round((guess["end"] - guess["now"]) / 60)]
                    )

    def found(self):
        """(difference, run, position in s) of every learned run"""
        if self.start is None or not self._refs:
            return []
        partial = (self._time or self.start) - self.start - self._fed * APPLIANCE_BIN
        partial = max(0, partial)
        if self._fed == 0:
            return [(0.0, r, partial) for r, _ in self._refs]
        result = []
        for (run, _), row in zip(self._refs, self._rows):
            best = row_match(row, self._fed)
            if best is not None:
                result.append((best[0], run, (best[1] + 1) * APPLIANCE_BIN + partial))
        return result

    def matches(self):
        """learned programs like the running one, best first:
        (program, position in seconds, weight from 0 to 1)"""
        return choose(self.found(), self.params)

    def predict(self, now=None):
        """{'end': time, 'like': learned run, 'program': learned program} of
        the running program, None: nothing similar learned yet"""
        chosen = self.matches()
        if not chosen:
            return None
        now = self._time if now is None else now
        ran = (self._time or now) - self.start
        left = time_left(chosen, ran, self.params)
        # time since the last value: the program went on meanwhile
        left = max(0, left - max(0, now - (self._time or now)))
        items = likeliest(chosen, self.params)
        best = items[0][0]
        return {
            "now": now,
            "end": int(now + left),
            "ran": int(ran),
            "program": best.get("program"),
            "like": {"at": int(best.get("start", 0)), "seconds": int(best["seconds"])},
        }

    def done_wait(self, power):
        """seconds after the power dropped until the program is done"""
        runs = [r for r, _ in self._refs]
        chosen = self.matches() if runs else []
        now = self._time or self.start
        ran = now - self.start
        paused = now - self._gap_start if self._gap_start is not None else 0
        if ran is not None and paused:
            ran -= paused
        return wait_after_drop(
            runs, chosen, power, self.what, self.params, ran, max(0, paused)
        )

    def _finish(self):
        self._advance(self.last_active)
        seconds = _trim_tail(self.last_active - self.start, self.gaps)
        peak = self.peak
        bins = self.bins[: max(1, -(-int(seconds) // APPLIANCE_BIN))]
        profile = {
            "start": int(self.start),
            "seconds": int(seconds),
            "bins": bins,
            "gaps": [g for g in self.gaps if g[0] + g[1] <= seconds],
            # the power after the end: standby or off
            "end_w": round(self.power, 1),
        }
        if self.guesses:
            profile["guesses"] = [g for g in self.guesses if g[0] * 60 < seconds]
        ended = self.last_active
        snap = None if self._sure else self.snapshot()
        started = self.start
        self._reset()
        self._undo = None
        self.seconds = seconds
        # the last time with power: somebody at the appliance after this has
        # seen it is done
        self.ended = ended
        if seconds >= APPLIANCE_MIN_MINUTES * 60 and peak >= APPLIANCE_PEAK_W:
            profile["program"] = assign_program(self.runs, profile, self.params)
            self.profile = profile
            self.runs.append(profile)
            keep_runs(self.runs)
            if snap is not None:
                self._undo = (snap, profile, ended)
                self._tail = (profile, ended)
            else:
                self._tail = None
            return "done"
        self._add_tail(started, profile)
        return "short"

    def _add_tail(self, started, burst):
        """a short burst after an end which was not sure: part of the run"""
        tail, self._tail = self._tail, None
        if tail is None or self.what == "dryer":
            return
        run, ended = tail
        pause = started - ended
        if (
            pause > APPLIANCE_MAX_PAUSE
            or pause < 0
            or not any(r is run for r in self.runs)
        ):
            return
        low = run.get("end_w") or 0
        offset = ended - run["start"]
        filled = max(
            0, int((started - run["start"]) // APPLIANCE_BIN) - len(run["bins"])
        )
        run["bins"] = run["bins"] + [int(round(low))] * filled + burst["bins"]
        run["gaps"] = (
            run["gaps"]
            + [[int(offset), int(pause), round(low, 1)]]
            + [[g[0] + int(started - run["start"]), g[1], g[2]] for g in burst["gaps"]]
        )
        run["seconds"] = int(started - run["start"] + burst["seconds"])
        run["end_w"] = burst.get("end_w", low)
        run.pop("program", None)
        run["program"] = assign_program(self.runs, run, self.params)
        self.ended = started + burst["seconds"]
        self._tail = (run, self.ended)

    # --- across a restart of fhempy ---

    def snapshot(self):
        """the running program, None: none"""
        if self.start is None:
            return None
        return {
            "start": self.start,
            "time": self._time,
            "bins": list(self.bins),
            "acc": self._acc,
            "gaps": [list(g) for g in self.gaps],
            "gap_start": self._gap_start,
            "gap_min": self._gap_min,
            "peak": self.peak,
            "last_active": self.last_active,
            "confirmed": self.confirmed,
            "power": self.power,
            "guesses": [list(g) for g in self.guesses],
        }

    def resume(self, snap, now=None, force=False):
        """continues a program saved with snapshot, False: too old"""
        now = time.time() if now is None else now
        try:
            if not force and now - float(snap["time"]) > RESUME_SECONDS:
                return False
            self._reset()
            self.start = float(snap["start"])
            self._time = float(snap["time"])
            self.bins = [int(b) for b in snap["bins"]]
            self._acc = float(snap.get("acc") or 0)
            self.gaps = [list(g) for g in snap.get("gaps") or []]
            self._gap_start = snap.get("gap_start")
            self._gap_min = snap.get("gap_min")
            self.peak = float(snap.get("peak") or 0)
            self.last_active = float(snap.get("last_active") or self.start)
            self.confirmed = bool(snap.get("confirmed"))
            self.power = float(snap.get("power") or 0)
            self.guesses = [list(g) for g in snap.get("guesses") or []]
        except (KeyError, TypeError, ValueError):
            self._reset()
            return False
        self._compare_again()
        if self.power < APPLIANCE_RUN_W and self._gap_start is not None:
            self.deadline = self.last_active + self.done_wait(self.power)
        return True


def _trim_tail(seconds, gaps):
    """a dryer turns the drum for a few seconds every few minutes after the
    program against creases: two or more short bursts at the end are no part
    of the program"""
    bursts = []
    end = seconds
    for offset, length, *_ in reversed(gaps):
        gap_end = offset + length
        if gap_end > end:
            continue
        if end - gap_end > APPLIANCE_BURST_SECONDS:
            break
        bursts.append(offset)
        end = offset
    if len(bursts) >= 2:
        return end
    return seconds


# --- getting better: replay the learned runs ---


def _checkpoints(runs, targets, refs, exponent, warp):
    """replays every target run against the runs learned before it, like it
    ran live (forward validation, no look into the future): for each check
    (kind, seconds since start, value, found). kind "left": value = real
    time left, "pause": value = (length, power) of a pause which starts here,
    "end": value = power after the end."""
    levels = {
        i: [level_of(b, exponent) for b in runs[i]["bins"]]
        for i in set(targets) | set(refs)
    }
    result = []
    for t in targets:
        run = runs[t]
        query = levels[t]
        others = [r for r in refs if r < t][-OPTIMIZE_REFS:]
        if len(others) < 3:
            continue
        rows = [None] * len(others)
        pauses = {}
        for gap in run.get("gaps") or []:
            if len(gap) > 2 and gap[0] >= APPLIANCE_BIN:
                pauses.setdefault(int(gap[0] // APPLIANCE_BIN), gap)
        checks = []
        for i, q in enumerate(query):
            for k, r in enumerate(others):
                rows[k] = dtw_row(rows[k], i, q, levels[r], warp)
            fed = i + 1
            elapsed = fed * APPLIANCE_BIN
            kinds = []
            if fed % OPTIMIZE_STEP == 0 and elapsed < run["seconds"]:
                kinds.append(("left", run["seconds"] - elapsed))
            if fed in pauses:
                kinds.append(("pause", (pauses[fed][1], pauses[fed][2])))
            if fed == len(query):
                kinds.append(("end", run.get("end_w", 1.0)))
            if not kinds:
                continue
            found = []
            for k, r in enumerate(others):
                best = row_match(rows[k], fed)
                if best is not None:
                    found.append((best[0], runs[r], (best[1] + 1) * APPLIANCE_BIN))
            found.sort(key=lambda f: f[0])
            found = found[:12]
            for kind, value in kinds:
                checks.append((kind, elapsed, value, found))
        result.append(([runs[r] for r in others], checks))
    return result


def score(replayed, params, what=None):
    """error of the parameters on replayed runs: (cost, details)"""
    errors = []
    false_ends = 0
    delays = []
    for others, checks in replayed:
        for kind, elapsed, value, found in checks:
            chosen = choose(found, params)
            if kind == "left":
                left = time_left(chosen, elapsed, params)
                if left is None:
                    left = fallback_left(others, elapsed)
                if left is None:
                    left = 0
                errors.append(abs(left - value) / 60)
            elif kind == "pause":
                length, power = value
                wait = wait_after_drop(others, chosen, power, what, params, elapsed)
                if wait < length:
                    false_ends += 1
            else:
                power = value if isinstance(value, (int, float)) else 1.0
                wait = wait_after_drop(others, chosen, power, what, params, elapsed)
                delays.append(wait / 60)
    runs = max(1, len(replayed))
    mae = sum(errors) / len(errors) if errors else 0.0
    delay = sum(delays) / len(delays) if delays else 0.0
    cost = mae + FALSE_END_COST * false_ends / runs + 0.5 * delay
    return cost, {
        "mae": round(mae, 1),
        "false_ends": false_ends,
        "delay": round(delay, 1),
        "checks": len(errors),
    }


def optimize(runs, current=None, what=None, deadline=None):
    """finds the parameters which predict the learned runs best (each run
    from the runs before it). Returns {"params", "cost", "before", "default",
    "details", "runs"} or None with fewer than 4 learned runs.
    deadline: time.monotonic() after which it stops with the best so far.
    Takes a while (pure Python): run it in a thread."""
    usable = usable_runs(runs)
    if len(usable) < 4:
        return None
    current = clean_params(current)
    indexes = list(range(len(usable)))
    targets = indexes[3:][-OPTIMIZE_TARGETS:]
    refs = indexes[max(0, len(indexes) - OPTIMIZE_TARGETS - OPTIMIZE_REFS) :]
    best = None
    before = None
    default = None
    for exponent in LEVELS:
        for warp in WARPS:
            if deadline is not None and time.monotonic() > deadline and best:
                break
            replayed = _checkpoints(usable, targets, refs, exponent, warp)
            for match in MATCHES:
                for mode in MODES:
                    for speed in SPEEDS:
                        for pause in PAUSES:
                            params = {
                                "level": exponent,
                                "warp": warp,
                                "match": match,
                                "mode": mode,
                                "speed": speed,
                                "pause": pause,
                            }
                            cost, details = score(replayed, params, what)
                            if best is None or cost < best[0] - 1e-9:
                                best = (cost, params, details)
                            if params == current:
                                before = cost
                            if params == DEFAULT_PARAMS:
                                default = cost
    if before is None:
        before = _score_params(usable, targets, refs, current, what)
    if default is None:
        default = _score_params(usable, targets, refs, DEFAULT_PARAMS, what)
    cost, params, details = best
    return {
        "params": params,
        "cost": round(cost, 2),
        "before": round(before, 2),
        "default": round(default, 2),
        "details": details,
        "runs": len(usable),
    }


def _score_params(usable, targets, refs, params, what):
    replayed = _checkpoints(usable, targets, refs, params["level"], params["warp"])
    return score(replayed, params, what)[0]


def guess_error(run):
    """mean error in minutes of the remaining time told live during a run,
    None: nothing was told"""
    guesses = run.get("guesses") or []
    total = run.get("seconds") or 0
    errors = [abs(minute + left - total / 60) for minute, left in guesses]
    if not errors:
        return None
    return sum(errors) / len(errors)
