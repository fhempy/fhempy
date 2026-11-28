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
    present = sorted(values, key=lambda item: item[0])
    distinct = sorted({v for v, _ in present})
    if len(distinct) < 2:
        return None
    spread = distinct[-1] - distinct[0] or 1.0
    best = None
    for low, high in zip(distinct, distinct[1:]):
        threshold = _round_threshold((low + high) / 2, low, high)
        below = [y for v, y in present if v <= threshold]
        above = [y for v, y in present if v > threshold]
        for op, side in (("<=", below), (">", above)):
            n_in = len(side)
            pos_in = sum(side)
            gain = stats.information_gain(pos_in, n_in, pos_all, n_all)
            rate = pos_in / n_in if n_in else 0.0
            candidate = {
                "f": name,
                "op": op,
                "v": threshold,
                "gain": gain,
                "rate": rate,
                "hits": pos_in,
                "n": n_in,
                # wide gaps between hits and misses are robust
                "robust": (high - low) / spread,
            }
            if best is None or _better(candidate, best):
                best = candidate
    return best


def _categorical_split(name, values, pos_all, n_all):
    best = None
    for value in sorted({str(v) for v, _ in values}):
        inside = [y for v, y in values if str(v) == value]
        outside = [y for v, y in values if str(v) != value]
        for op, side in (("==", inside), ("!=", outside)):
            n_in = len(side)
            pos_in = sum(side)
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
    if total <= 0:
        return []
    result = []
    for split in feature_splits(observations, excluded)[:limit]:
        strength = split["gain"] / total
        if strength > 0:
            result.append(dict(split, strength=round(strength, 3)))
    return result


def learn(observations, excluded=(), min_hits=3):
    """conditions (list of {f, op, v}) under which the outcomes are hits,
    [] if none is needed or none separates hits and misses well"""
    conditions = []
    subset = list(observations)
    for _ in range(MAX_DEPTH):
        hits = sum(y for y, _ in subset)
        if hits == len(subset) or hits < min_hits:
            break
        splits = feature_splits(subset, excluded)
        if not splits:
            break
        best = splits[0]
        rate = hits / len(subset)
        if best["gain"] < MIN_GAIN or best["hits"] < min_hits or best["rate"] <= rate:
            break
        condition = {"f": best["f"], "op": best["op"], "v": best["v"]}
        conditions.append(condition)
        subset = [(y, f) for y, f in subset if matches(condition, f)]
    return conditions
