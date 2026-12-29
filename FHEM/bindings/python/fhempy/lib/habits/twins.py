"""The same device twice in FHEM, e.g. a motion sensor through zigbee2mqtt
and through a second integration, or a lamp in MQTT2 and in a dummy that
mirrors it. Without merging, every habit is learned twice and an action at
one of them shows up as a second action at the other one.

Twins are recognised by behaviour, not by names: their readings change to
the same value at the same time, nearly always. Two lamps of a group change
together too, but a set command to one of them doesn't switch the other one.
So for devices FHEM can switch, a twin also needs evidence that a set command
to one device made the other one change."""

import collections
import sys

# changes of twins arrive within this time
TWIN_SECONDS = 1.5
# changes together before readings count as twins
MIN_TOGETHER = 10
# share of the changes of both readings which came together
MIN_SHARE = 0.9
# twins which later change apart more often are no twins
SPLIT_SHARE = 0.8
# set command to one device, the other one followed without one
MIN_ECHOES = 2
# pairs which are counted: any two readings which had the same value at the same
# time are one, with many readings there were more and more of them. Above this
# number the half whose readings mostly change apart is dropped.
MAX_PAIRS = 10000


def _norm(value):
    return str(value).split(" ")[0].strip().lower()


class Twins:
    def __init__(self):
        self.changes = collections.Counter()  # feature -> changes
        self.together = collections.Counter()  # (feature, feature) -> count
        self.echoes = collections.Counter()  # (device, device) -> count
        # device -> set commands which the other twin followed
        self.commanded = collections.Counter()
        self.twins = {}  # feature -> feature of the device which stays
        self.devices = {}  # device -> device which stays
        self.recent = collections.deque()  # (time, feature, device, value)

    # --- persistence ---

    def to_json(self):
        return {
            "changes": list(self.changes.items()),
            "together": [[list(k), v] for k, v in self.together.items()],
            "echoes": [[list(k), v] for k, v in self.echoes.items()],
            "commanded": list(self.commanded.items()),
            "twins": self.twins,
            "devices": self.devices,
        }

    def load(self, data):
        if not data:
            return
        self.changes = collections.Counter(dict(data.get("changes", [])))
        self.together = collections.Counter(
            {tuple(map(sys.intern, k)): v for k, v in data.get("together", [])}
        )
        self.echoes = collections.Counter(
            {tuple(k): v for k, v in data.get("echoes", [])}
        )
        self.commanded = collections.Counter(dict(data.get("commanded", [])))
        self.twins = dict(data.get("twins", {}))
        self.devices = dict(data.get("devices", {}))
        self._limit_pairs()

    # --- learning ---

    def twin_of(self, feature):
        """the feature which stays if feature is the second of twins"""
        return self.twins.get(feature)

    def device(self, device):
        return self.devices.get(device, device)

    def observe(self, timestamp, device, reading, value, set_at=None, actuator=None):
        """a reading changed; set_at(device) -> time of the last set command
        of a device, actuator(device) -> True if FHEM can switch it.
        Returns the pairs which just became twins."""
        # many pairs name the same reading: one text for all
        feature = sys.intern(f"{device}:{reading}")
        norm = _norm(value)
        while self.recent and timestamp - self.recent[0][0] > TWIN_SECONDS:
            self.recent.popleft()
        self.changes[feature] += 1
        new = []
        seen = set()
        for _, other, other_device, other_value in self.recent:
            if other_device == device or other_value != norm or other in seen:
                continue
            seen.add(other)
            pair = tuple(sorted((feature, other)))
            self.together[pair] += 1
            if set_at is not None:
                self._echo(timestamp, device, other_device, set_at)
            if pair[0] not in self.twins and pair[1] not in self.twins:
                if self._qualifies(pair, actuator):
                    new.append(self._merge(pair, actuator))
        self.recent.append((timestamp, feature, device, norm))
        self._check(feature)
        self._limit_pairs()
        return new

    def _limit_pairs(self):
        if len(self.together) <= MAX_PAIRS:
            return
        # twins and what the user split (negative count) stay
        keep = {tuple(sorted(pair)) for pair in self.twins.items()}

        def share(entry):
            pair, count = entry
            if count < 0 or pair in keep:
                return 2
            return count / max(1, *(self.changes[f] for f in pair))

        best = sorted(self.together.items(), key=share, reverse=True)
        self.together = collections.Counter(dict(best[: MAX_PAIRS // 2]))

    def _check(self, feature):
        """twins which change apart more and more often were no twins, e.g.
        a door and a window opened together the first days"""
        goes = feature if feature in self.twins else None
        if goes is None:
            goes = next((g for g, s in self.twins.items() if s == feature), None)
        if goes is None:
            return
        pair = tuple(sorted((goes, self.twins[goes])))
        count = self.together[pair]
        if any(count < SPLIT_SHARE * self.changes[f] for f in pair):
            self._unmerge(goes)

    def _echo(self, timestamp, device, other_device, set_at):
        """one of the two got a set command just before and the other one
        followed without one: a set command to one switches both"""

        def commanded(a, b):
            set_a, set_b = set_at(a), set_at(b)
            return (
                set_a is not None
                and timestamp - set_a <= TWIN_SECONDS + 3
                and (set_b is None or set_b < set_a - 1)
            )

        for a, b in ((device, other_device), (other_device, device)):
            if commanded(a, b):
                self.echoes[tuple(sorted((a, b)))] += 1
                self.commanded[a] += 1
                return

    def _qualifies(self, pair, actuator):
        count = self.together[pair]
        if count < MIN_TOGETHER:
            return False
        if any(count < MIN_SHARE * self.changes[f] for f in pair):
            return False
        devices = [f.split(":", 1)[0] for f in pair]
        if actuator is not None and any(actuator(d) for d in devices):
            return self.echoes[tuple(sorted(devices))] >= MIN_ECHOES
        return True

    def _merge(self, pair, actuator):
        """the device FHEM can switch stays, of two the one which gets the set
        commands, otherwise the one which changed more often (the other one
        may lose changes)"""

        def score(feature):
            dev = feature.split(":", 1)[0]
            switchable = 1 if actuator is not None and actuator(dev) else 0
            return (
                switchable,
                self.commanded[dev] if switchable else 0,
                self.changes[feature],
                feature == pair[0],
            )

        stays, goes = sorted(pair, key=score, reverse=True)
        self.twins[goes] = stays
        self.devices.setdefault(goes.split(":", 1)[0], stays.split(":", 1)[0])
        return stays, goes

    def _unmerge(self, goes):
        stays = self.twins.pop(goes)
        device = goes.split(":", 1)[0]
        if not any(f.split(":", 1)[0] == device for f in self.twins):
            self.devices.pop(device, None)
        return tuple(sorted((goes, stays)))

    def split(self, feature):
        """the user says they aren't the same device (feature: either of
        the two)"""
        goes = feature if feature in self.twins else None
        if goes is None:
            goes = next((g for g, s in self.twins.items() if s == feature), None)
        if goes is None:
            return False
        pair = self._unmerge(goes)
        # learn it again from scratch only with a lot more evidence
        self.together[pair] = -10 * MIN_TOGETHER
        return True
