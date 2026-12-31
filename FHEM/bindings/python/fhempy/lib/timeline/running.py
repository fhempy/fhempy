"""The running timelines, for modules which read their databases themselves
(doif_editor, habits)."""

import time
import weakref

# other modules see events at most this late (s)
MAX_AGE = 60

_running = weakref.WeakSet()


def add(timeline):
    _running.add(timeline)


def remove(timeline):
    _running.discard(timeline)


async def flush():
    """writes the events which the timelines still keep in memory"""
    # a copy: timelines may start or stop during the flush
    for timeline in _running.copy():
        if time.monotonic() - timeline.flushed >= MAX_AGE:
            await timeline.flush()
