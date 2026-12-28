"""Answers of a get for the page of a module which can take seconds.

FHEM is frozen while it waits for a get and gives up after 3 s, the page gets
an empty answer then. So the answer is built in the background: the get waits
a moment for it, answers {"pending": true} otherwise and the page
(www/fhempy/page_api.js) asks again until it is ready.
"""

import asyncio
import json
import time

from .. import utils

# the get waits this long for the answer (s), FHEM is frozen meanwhile
WAIT = 0.3
# an answer nobody fetched is built again after this time (s)
MAX_AGE = 10
PENDING = json.dumps({"pending": True})


class PageAnswers:
    """one per device, module: the FhemModule which owns the tasks"""

    def __init__(self, module):
        self._module = module
        self._tasks = {}
        self._finished = {}

    async def get(self, key, build, wait=None):
        """answer (str) of the async function build, or PENDING. key: the get
        and its parameters, the same question shares one build"""
        self._drop_old()
        task = self._tasks.get(key)
        if task is None:
            task = self._tasks[key] = asyncio.create_task(build())
            # cancelled on Undefine
            self._module.track_async_task(task)
            task.add_done_callback(lambda done: self._done(key))
        # neither cancels the build on timeout nor raises its error
        await asyncio.wait({task}, timeout=WAIT if wait is None else wait)
        if not task.done():
            return PENDING
        if self._tasks.get(key) is task:
            del self._tasks[key]
            self._finished.pop(key, None)
        if task.cancelled():
            return PENDING
        if task.exception() is not None:
            self._module.logger.error(
                f"Failed to answer get {key}", exc_info=task.exception()
            )
            return json.dumps({"error": utils.describe_exception(task.exception())})
        return task.result()

    def _done(self, key):
        self._finished[key] = time.monotonic()

    def _drop_old(self):
        now = time.monotonic()
        for key, finished in list(self._finished.items()):
            if now - finished > MAX_AGE:
                del self._finished[key]
                self._tasks.pop(key, None)
