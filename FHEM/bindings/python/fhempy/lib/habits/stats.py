"""Statistics of the habits learner: entropy, information gain (mutual
information of a split and the outcome), Wilson score interval, binomial
test against chance and circular means of times of day."""

import math


def entropy(positive, total):
    """Shannon entropy in bits of a binary outcome"""
    if total <= 0 or positive <= 0 or positive >= total:
        return 0.0
    p = positive / total
    return -(p * math.log2(p) + (1 - p) * math.log2(1 - p))


def information_gain(pos_in, n_in, pos_all, n_all):
    """mutual information (bits) between "condition holds" and the outcome,
    pos_in of n_in observations where the condition holds are hits"""
    if n_all <= 0:
        return 0.0
    n_out = n_all - n_in
    pos_out = pos_all - pos_in
    rest = (n_in / n_all) * entropy(pos_in, n_in) + (n_out / n_all) * entropy(
        pos_out, n_out
    )
    return max(0.0, entropy(pos_all, n_all) - rest)


def wilson(hits, total, z=1.96):
    """Wilson score interval (low, high) of the hit rate"""
    if total <= 0:
        return 0.0, 1.0
    p = hits / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def binomial_tail(hits, total, p0):
    """P(X >= hits) for X ~ Binomial(total, p0): probability that chance
    alone produces at least this many hits"""
    if hits <= 0:
        return 1.0
    if hits > total:
        return 0.0
    p0 = min(max(p0, 0.0), 1.0)
    tail = 0.0
    for k in range(hits, total + 1):
        tail += math.comb(total, k) * p0**k * (1 - p0) ** (total - k)
    return min(1.0, tail)


def chance(rate_per_second, window):
    """probability of at least one action of a Poisson process with this
    rate within window seconds"""
    return 1 - math.exp(-max(rate_per_second, 0.0) * max(window, 0.0))


def circular_mean_minutes(minutes):
    """mean of times of day (minutes since midnight), 23:50 and 00:10 give
    00:00 and not 12:00"""
    if not minutes:
        return 0
    angles = [m / 1440 * 2 * math.pi for m in minutes]
    s = sum(math.sin(a) for a in angles)
    c = sum(math.cos(a) for a in angles)
    mean = math.atan2(s, c) / (2 * math.pi) * 1440
    return int(round(mean)) % 1440


def minutes_apart(a, b):
    diff = abs(a - b) % 1440
    return min(diff, 1440 - diff)


def median(values):
    values = sorted(values)
    if not values:
        return None
    mid = len(values) // 2
    if len(values) % 2:
        return values[mid]
    return (values[mid - 1] + values[mid]) / 2
