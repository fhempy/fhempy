"""Spreads the requests of all local Tuya devices over the update interval.

All devices start together, so with the same interval they all answered in the
same moment: FHEM had to handle the values of every device at once, a load peak
every few seconds which keeps the clock of a Raspberry Pi at its maximum.
"""

# the golden ratio puts each further device into the largest gap of the
# devices before, no matter how many there are
_GOLDEN_RATIO = 0.6180339887498949

_slots = set()


def acquire():
    """the lowest free slot"""
    slot = 0
    while slot in _slots:
        slot += 1
    _slots.add(slot)
    return slot


def release(slot):
    _slots.discard(slot)


def next_time(slot, interval, now):
    """the next time (after now) at which the device of this slot is asked"""
    phase = (slot * _GOLDEN_RATIO) % 1 * interval
    due = now - (now - phase) % interval + interval
    return due if due > now else due + interval
