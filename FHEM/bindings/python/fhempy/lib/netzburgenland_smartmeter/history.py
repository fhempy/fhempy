"""Periods and steps of the stored values: which part of the past has to be
loaded from the portal, and the values of a time range for the chart."""

from datetime import date, datetime, timedelta

from . import api

# the portal corrects and completes values for some days
SETTLED = 14 * 86400
# a period which isn't settled or had no values is asked for again after
RETRY_OPEN = 3600
RETRY_EMPTY = 7 * 86400
QUARTER = 900
# quarter hours of the day with the change to summer time
FEWEST_QUARTERS = 92
# no smart meters before
FIRST_YEAR = 2010
# values of one answer
MAX_VALUES = 4000
SECONDS = {"quarter": QUARTER, "day": 86400, "month": 28 * 86400}


def stamp(day):
    """local midnight in Unix seconds"""
    return int(api.local_midnight(day).timestamp())


def day_of(seconds):
    return datetime.fromtimestamp(seconds, api.TZ).date()


def next_month(day):
    return (day.replace(day=1) + timedelta(days=32)).replace(day=1)


def begin_of(step, moment):
    """start of the day or month of a moment"""
    day = day_of(moment)
    return stamp(day if step == "day" else day.replace(day=1))


def end_of(step, start):
    """end of the value which begins at start (Unix seconds)"""
    if step == "quarter":
        return start + QUARTER
    day = day_of(start)
    return stamp(day + timedelta(days=1) if step == "day" else next_month(day))


def periods(step, start, end, polled_from):
    """[(first day, day after)] to load for start..end: weeks of quarter
    hours, years of days and months, so the next step back is there already.
    Everything since polled_from comes with the regular update."""
    result = []
    day = max(day_of(start), date(FIRST_YEAR, 1, 1))
    last = min(day_of(end - 1), polled_from - timedelta(days=1))
    while day <= last:
        if step == "quarter":
            first = day - timedelta(days=day.weekday())
            after = first + timedelta(days=7)
        else:
            first, after = date(day.year, 1, 1), date(day.year + 1, 1, 1)
        result.append((first, after))
        day = after
    return result


def is_settled(loaded, after, now):
    """nothing new to expect for a period which ended before the day after"""
    if loaded is None:
        return False
    at, count = loaded
    if not count:
        return now - at < RETRY_EMPTY
    return at >= stamp(after) + SETTLED or now - at < RETRY_OPEN


def is_complete(values, first, after):
    """all quarter hours are stored, e.g. from the regular updates"""
    counts = {}
    for start in values:
        day = day_of(start)
        counts[day] = counts.get(day, 0) + 1
    return all(
        counts.get(first + timedelta(days=n), 0) >= FEWEST_QUARTERS
        for n in range((after - first).days)
    )


def _sums(values, key):
    sums = {}
    for start, kwh in values.items():
        begin = stamp(key(day_of(start)))
        sums[begin] = sums.get(begin, 0.0) + kwh
    return sums


def read(store, point, flow, step, start, end):
    """{start: kWh}. Days and months the portal doesn't deliver (yet), like
    today, are the sum of their quarter hours or days."""
    if step == "quarter":
        return store.values(point, flow, step, start, end)
    # whole days and months, a part of one would have a wrong sum
    start, end = begin_of(step, start), end_of(step, begin_of(step, end - 1))
    if step == "day":
        parts = store.values(point, flow, "quarter", start, end)
        result = _sums(parts, lambda day: day)
    else:
        parts = read(store, point, flow, "day", start, end)
        result = _sums(parts, lambda day: day.replace(day=1))
    result.update(store.values(point, flow, step, start, end))
    return dict(sorted(result.items()))


def answer(store, point, flow, step, start, end):
    """answer of get history without errors, see core/chart.py"""
    newest = store.last(point, flow, "quarter"), store.last(point, flow, "day")
    ends = [
        end_of(kind, value)
        for kind, value in zip(("quarter", "day"), newest)
        if value is not None
    ]
    values = read(store, point, flow, step, start, end)
    return {
        "values": [[s, end_of(step, s), round(v, 4)] for s, v in values.items()],
        "last": max(ends) if ends else None,
    }
