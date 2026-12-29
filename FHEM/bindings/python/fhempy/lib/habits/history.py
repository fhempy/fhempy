"""History of all readings of all devices as time series: every change is
stored once, the context of an observation (all values at that time) is
read back from it. This keeps every reading FHEM reports usable as context
without storing a snapshot of all of them for each observation.

The values which were valid at the time of an observation (pinned times)
are kept when a series is thinned out, only the changes in between are
dropped. So a reading which changes every minute (lux, power) is still
known for the observations of the last weeks."""

import array
import bisect
import sys

# changes kept per reading besides the ones valid at observation times
MAX_PER_SERIES = 400
# all values, hard limit: pinned values are dropped too above it
MAX_TOTAL = 300000
# age of discrete values ("door changed 3 minutes ago"), at most a week
MAX_AGE_MINUTES = 7 * 1440
AGE_SUFFIX = "@age"


def _shared(value):
    """most readings change between a few texts, one copy of each is enough"""
    return sys.intern(value) if type(value) is str else value


def _same(old, new):
    if isinstance(old, float) and isinstance(new, float):
        # measurements jitter: 2 % or 0.05 is no change
        return abs(new - old) <= max(abs(old) * 0.02, 0.05)
    return old == new


def _kept(times, pins, index):
    """True if the value at index is needed for a pinned time: it was valid
    then, or the value after it was (its age needs to know that it
    changed). pins are sorted, so one bisect is enough."""
    first = bisect.bisect_left(pins, times[index])
    if first >= len(pins):
        return False
    end = index + 2
    return end >= len(times) or pins[first] < times[end]


class History:
    def __init__(self, pinned=None):
        self.series = {}  # name -> (array of times, [values])
        self.total = 0
        # name -> name of its age, one text for all contexts
        self._age_names = {}
        # callable: sorted times whose values must be kept
        self.pinned = pinned or (lambda: ())
        # length of a series at which it is thinned out next
        self._limits = {}
        # changes not yet written to the database
        self.cleared = True
        self.inserted = []  # (name, time, value)

    def take_changes(self):
        """(cleared, inserted) since the last call, for the store. Dropped
        values aren't reported: the store gets a snapshot once a day."""
        changes = (self.cleared, self.inserted)
        self.cleared = False
        self.inserted = []
        return changes

    def snapshot(self):
        """copy of all series, sorted by name: [(name, times, values)]"""
        return [
            (name, times[:], values[:])
            for name, (times, values) in sorted(self.series.items())
        ]

    def _series(self, name):
        series = self.series.get(name)
        if series is None:
            series = self.series[name] = (array.array("d"), [])
            self._age_names[name] = name + AGE_SUFFIX
        return series

    def names(self):
        return list(self.series)

    def record(self, name, timestamp, value):
        times, values = self._series(name)
        if values and _same(values[-1], value):
            return
        # unique times per reading, they are the key in the store
        if times and timestamp <= times[-1]:
            timestamp = round(times[-1] + 0.001, 3)
        value = _shared(value)
        times.append(timestamp)
        values.append(value)
        self.inserted.append((name, timestamp, value))
        self.total += 1
        if len(times) > self._limits.get(name, MAX_PER_SERIES):
            step = MAX_PER_SERIES // 10
            self._drop(name, step, self.pinned())
            # many pinned values: thin out again after some more changes
            self._limits[name] = max(MAX_PER_SERIES, len(times) + step)
        if self.total > MAX_TOTAL:
            self._trim()

    def _drop(self, name, count, pins=()):
        """drops the oldest count values of a series which aren't pinned"""
        times, values = self.series[name]
        drop = []
        # only as far as needed: there are thousands of pinned times, checking
        # all of them for every thinned out series blocked the event loop
        for index in range(len(times) - 1):
            if len(drop) >= count:
                break
            if not pins or not _kept(times, pins, index):
                drop.append(index)
        if not drop:
            return 0
        dropped = set(drop)
        times[:] = array.array(
            "d", (t for i, t in enumerate(times) if i not in dropped)
        )
        values[:] = [v for i, v in enumerate(values) if i not in dropped]
        self.total -= len(drop)
        return len(drop)

    def _trim(self):
        """the readings with the most changes lose half of their values,
        first only values which aren't pinned, above the hard limit also
        the oldest pinned ones"""
        pins = self.pinned()
        busiest = sorted(self.series, key=lambda n: -len(self.series[n][0]))[:50]
        for name in busiest:
            self._drop(name, len(self.series[name][0]) // 2, pins)
        if self.total > MAX_TOTAL:
            for name in busiest:
                self._drop(name, len(self.series[name][0]) // 2)
        self._limits = {}

    def at(self, timestamp):
        """all values at that time, discrete ones also with their age in
        minutes"""
        features = {}
        for name, (times, values) in self.series.items():
            index = bisect.bisect_right(times, timestamp) - 1
            if index < 0:
                continue
            value = values[index]
            features[name] = value
            if isinstance(value, str) and index > 0:
                age = (timestamp - times[index]) / 60
                features[self._age_names[name]] = float(
                    min(round(age, 1), MAX_AGE_MINUTES)
                )
        return features

    def load_rows(self, rows):
        """rows (name, time, value) of the store, sorted by name and time"""
        self.series = {}
        self.total = 0
        self._limits = {}
        self._age_names = {}
        for name, timestamp, value in rows:
            times, values = self._series(name)
            times.append(timestamp)
            values.append(_shared(value))
            self.total += 1
        # values dropped since the last snapshot are still in the store
        pins = self.pinned()
        for name, (times, _) in self.series.items():
            surplus = len(times) - MAX_PER_SERIES
            if surplus > 0:
                self._drop(name, surplus, pins)
                self._limits[name] = max(
                    MAX_PER_SERIES, len(times) + MAX_PER_SERIES // 10
                )
        self.cleared = False
        self.inserted = []
