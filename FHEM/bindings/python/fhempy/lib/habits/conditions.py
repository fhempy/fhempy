"""Learns the condition under which a habit holds, like a small decision
tree: the split of a context value (lux, temperature, weather, presence,
dark, weekend, time of day, ...) with the highest information gain about
"would the automation have been right" is taken, up to MAX_DEPTH splits.

Observations are (outcome, features): outcome 1 is a hit, 0 a miss,
features maps feature names to floats (numeric) or strings."""

from . import stats

MAX_DEPTH = 2
# a split must explain at least this much of the outcome (bits)
MIN_GAIN = 0.1
# features missing in more observations are not used
MIN_PRESENT = 0.6
MIN_EXPLAINED = 2
# values linked with the outcome ("linked values" of get candidates): only
# from this many observations on and when chance can't explain the link
MIN_DEPENDENCY_OBSERVATIONS = 10
DEPENDENCY_P_VALUE = 0.05
# built-in features, they are easier to understand and preferred on ties
BUILTIN = ("@dark", "@weekend", "@time")


def matches(condition, features):
    """True if the condition holds for features, a missing value never
    holds"""
    value = features.get(condition["f"])
    if value is None:
        return False
    op = condition["op"]
    target = condition["v"]
    if op in ("<=", ">"):
        if not isinstance(value, (int, float)):
            return False
        return value <= target if op == "<=" else value > target
    if op == "==":
        return str(value) == str(target)
    return str(value) != str(target)


def matches_all(conditions, features):
    return all(matches(c, features) for c in conditions)


def _numeric(values):
    return all(isinstance(v, (int, float)) for v, _ in values)


def _round_threshold(value, low, high):
    """a readable threshold between low and high (20 and 300 give 160, 21.4
    and 21.9 give 21.6)"""
    gap = high - low
    middle = (low + high) / 2
    for step in (100, 50, 10, 5, 1, 0.5, 0.1, 0.01):
        if step < gap:
            rounded = round(middle / step) * step
            if low <= rounded < high:
                return round(rounded, 2)
    return round(value, 3)


def _numeric_split(name, values, pos_all, n_all):
    """best threshold of a numeric value, one sweep over the sorted values;
    only the best one gets a candidate (with a readable threshold), the
    others are compared by their score alone"""
    present = sorted(values, key=lambda item: item[0])
    n_present = len(present)
    pos_present = sum(y for _, y in present)
    if present[0][0] == present[-1][0]:
        return None
    spread = present[-1][0] - present[0][0]
    bonus = 0.5 if name in BUILTIN else 0.0
    entropy = stats.entropy
    total = entropy(pos_all, n_all)
    best = None  # (score, index, op, pos_in, n_in)
    pos_below = 0
    for index in range(n_present - 1):
        low = present[index][0]
        pos_below += present[index][1]
        high = present[index + 1][0]
        if high == low:
            continue
        n_below = index + 1
        robust = (high - low) / spread + bonus
        for op, pos_in, n_in in (
            ("<=", pos_below, n_below),
            (">", pos_present - pos_below, n_present - n_below),
        ):
            # like stats.information_gain, inlined: this runs for every
            # threshold of every value
            if op == "<=" or n_present < n_all:
                n_out = n_all - n_in
                rest = (n_in / n_all) * entropy(pos_in, n_in) + (
                    n_out / n_all
                ) * entropy(pos_all - pos_in, n_out)
                gain = round(max(0.0, total - rest), 6)
            # else: without missing values both sides have the same gain
            if best is not None and gain < best[0][0]:
                continue
            score = (gain, round(pos_in / n_in, 6), robust)
            if best is None or score > best[0]:
                best = (score, index, op, pos_in, n_in)
    _, index, op, pos_in, n_in = best
    low, high = present[index][0], present[index + 1][0]
    return {
        "f": name,
        "op": op,
        "v": _round_threshold((low + high) / 2, low, high),
        "gain": stats.information_gain(pos_in, n_in, pos_all, n_all),
        "rate": pos_in / n_in,
        "hits": pos_in,
        "n": n_in,
        # wide gaps between hits and misses are robust
        "robust": (high - low) / spread,
    }


def _categorical_split(name, values, pos_all, n_all):
    counts = {}
    for v, y in values:
        item = counts.setdefault(str(v), [0, 0])
        item[0] += y
        item[1] += 1
    n_values = len(values)
    pos_values = sum(y for _, y in values)
    best = None
    for value in sorted(counts):
        pos_value, n_value = counts[value]
        for op, pos_in, n_in in (
            ("==", pos_value, n_value),
            ("!=", pos_values - pos_value, n_values - n_value),
        ):
            gain = stats.information_gain(pos_in, n_in, pos_all, n_all)
            candidate = {
                "f": name,
                "op": op,
                "v": value,
                "gain": gain,
                "rate": pos_in / n_in if n_in else 0.0,
                "hits": pos_in,
                "n": n_in,
                # "is dark" reads better than "is not bright"
                "robust": 1.0 if op == "==" else 0.9,
            }
            if best is None or _better(candidate, best):
                best = candidate
    return best


def _score(candidate):
    bonus = 0.5 if candidate["f"] in BUILTIN else 0.0
    return (
        round(candidate["gain"], 6),
        round(candidate["rate"], 6),
        candidate["robust"] + bonus,
    )


def _better(a, b):
    return _score(a) > _score(b)


def feature_splits(observations, excluded=()):
    """best split of each feature, ranked by information gain"""
    n_all = len(observations)
    pos_all = sum(y for y, _ in observations)
    if n_all == 0:
        return []
    names = {}
    for _, features in observations:
        for name in features:
            names[name] = names.get(name, 0) + 1
    splits = []
    for name, count in names.items():
        if count < MIN_PRESENT * n_all or any(name.startswith(e) for e in excluded):
            continue
        values = [
            (features[name], y)
            for y, features in observations
            if features.get(name) is not None
        ]
        if _numeric(values):
            split = _numeric_split(name, values, pos_all, n_all)
        else:
            split = _categorical_split(name, values, pos_all, n_all)
        if split is not None:
            splits.append(split)
    splits.sort(key=_score, reverse=True)
    return splits


def dependencies(observations, excluded=(), limit=8):
    """how strongly each context value is linked with the outcome: the
    information gain of its best split relative to the uncertainty of the
    outcome (uncertainty coefficient 0..1)"""
    n_all = len(observations)
    pos_all = sum(y for y, _ in observations)
    total = stats.entropy(pos_all, n_all)
    if total <= 0 or n_all < MIN_DEPENDENCY_OBSERVATIONS:
        # with a few observations nearly every value separates them
        return []
    if min(pos_all, n_all - pos_all) < MIN_EXPLAINED:
        return []
    splits = feature_splits(observations, excluded)
    result = []
    for split in splits[:limit]:
        strength = split["gain"] / total
        if strength <= 0:
            continue
        # thousands of values are tested: only a link which chance can't
        # explain for any of them (Bonferroni)
        side = _side(split, pos_all, n_all)
        p_value = stats.binomial_tail(side[0], side[1], side[2]) * len(splits)
        if p_value <= DEPENDENCY_P_VALUE:
            result.append(dict(split, strength=round(strength, 3)))
    return result


def _side(split, pos_all, n_all):
    """(hits, observations, expected rate) of the side of a split which
    has more hits than expected, or of the other side for fewer"""
    rate = pos_all / n_all
    if split["rate"] >= rate:
        return split["hits"], split["n"], rate
    # fewer hits: the misses on this side are the surprise
    return split["n"] - split["hits"], split["n"], 1 - rate


def learn(observations, excluded=(), min_hits=3, splits=None):
    """conditions (list of {f, op, v}) under which the outcomes are hits,
    [] if none is needed or none separates hits and misses well; splits:
    feature_splits of all observations if already known"""
    conditions = []
    subset = list(observations)
    for depth in range(MAX_DEPTH):
        hits = sum(y for y, _ in subset)
        # nothing a condition could explain: no need to look at all values
        if len(subset) - hits < MIN_EXPLAINED or hits < min_hits:
            break
        if depth or splits is None:
            splits = feature_splits(subset, excluded)
        if not splits:
            break
        best = splits[0]
        rate = hits / len(subset)
        if best["gain"] < MIN_GAIN or best["hits"] < min_hits or best["rate"] <= rate:
            break
        # a single miss is noise (the hit rate covers it), a condition has to
        # explain at least MIN_EXPLAINED misses
        misses_explained = (len(subset) - hits) - (best["n"] - best["hits"])
        if misses_explained < MIN_EXPLAINED:
            break
        condition = {"f": best["f"], "op": best["op"], "v": best["v"]}
        conditions.append(condition)
        subset = [(y, f) for y, f in subset if matches(condition, f)]
    return conditions
