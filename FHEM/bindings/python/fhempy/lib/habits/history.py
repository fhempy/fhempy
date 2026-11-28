"""History of all readings of all devices as time series: every change is
stored once, the context of an observation (all values at that time) is
read back from it. This keeps every reading FHEM reports usable as context
without storing a snapshot of all of them for each observation."""

import bisect

# changes kept per reading, older observations lose this value then
MAX_PER_SERIES = 400
MAX_TOTAL = 300000
# age of discrete values ("door changed 3 minutes ago"), at most a week
MAX_AGE_MINUTES = 7 * 1440
AGE_SUFFIX = "@age"


def _same(old, new):
    if isinstance(old, float) and isinstance(new, float):
        # measurements jitter: 2 % or 0.05 is no change
        return abs(new - old) <= max(abs(old) * 0.02, 0.05)
    return old == new


class History:
    def __init__(self):
        self.series = {}  # name -> ([times], [values])
        self.total = 0

    def record(self, name, timestamp, value):
        times, values = self.series.setdefault(name, ([], []))
        if values and _same(values[-1], value):
            return
        if times and timestamp < times[-1]:
            timestamp = times[-1]
        times.append(timestamp)
        values.append(value)
        self.total += 1
        if len(times) > MAX_PER_SERIES:
            drop = MAX_PER_SERIES // 10
            del times[:drop]
            del values[:drop]
            self.total -= drop
        if self.total > MAX_TOTAL:
            self._trim()

    def _trim(self):
        """the readings with the most changes lose their oldest ones"""
        for name in sorted(self.series, key=lambda n: -len(self.series[n][0]))[:50]:
            times, values = self.series[name]
            drop = len(times) // 2
            del times[:drop]
            del values[:drop]
            self.total -= drop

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
                features[name + AGE_SUFFIX] = float(min(round(age, 1), MAX_AGE_MINUTES))
        return features

    def to_json(self):
        return {name: [times, values] for name, (times, values) in self.series.items()}

    def load(self, data):
        self.series = {}
        self.total = 0
        for name, item in (data or {}).items():
            try:
                times, values = list(item[0]), list(item[1])
            except (TypeError, IndexError):
                continue
            if len(times) != len(values):
                continue
            self.series[name] = (times, values)
            self.total += len(times)
