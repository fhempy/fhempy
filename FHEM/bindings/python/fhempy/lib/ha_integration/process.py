"""The process one integration of Home Assistant runs in (kernel/ha_host.py).

An own process because every integration needs its own versions of its
libraries, and Home Assistant a newer Python than fhempy.
"""

import asyncio
import functools
import json
import os
import subprocess

from .. import utils
from ..core import child_process
from . import installer

# setups and calls of clouds take their time
REQUEST_TIMEOUT = 120
STOP_TIMEOUT = 20


class RequestError(Exception):
    """The integration refused, the text is for the user."""


class HostProcess:
    """Starts the integration again if it crashes. Events (dict) of the
    integration go to on_event(event), on_down() is called when it stopped."""

    def __init__(self, logger, domain, settings, language, on_event, on_down):
        self.logger = logger
        self.domain = domain
        self.settings = settings
        self.language = language
        self._on_event = on_event
        self._on_down = on_down
        self._proc = None
        self._pending = {}
        self._last_id = 0
        self._backoff = child_process.RestartBackoff()
        self._stopping = False

    def command(self):
        kernel = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kernel")
        return [
            installer.python_path(self.domain),
            os.path.join(kernel, "ha_host.py"),
            "--src",
            installer.src_dir(),
            "--config",
            os.path.join(installer.domain_dir(self.domain), "config"),
            "--domain",
            self.domain,
            "--language",
            self.language,
            "--settings",
            json.dumps(self.settings),
        ]

    async def run(self):
        """until stop() or cancelled"""
        while not self._stopping:
            await self._run_once()
            if self._stopping:
                return
            await self._on_down()
            delay = self._backoff.next_delay()
            self.logger.error(f"{self.domain} stopped, restart in {delay}s")
            await asyncio.sleep(delay)

    async def _run_once(self):
        path = child_process.log_path(f"ha_{self.domain}")
        log = await utils.run_blocking(functools.partial(self._open_log, path))
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH",)}
        env["PYTHONUNBUFFERED"] = "1"
        try:
            self._proc = await child_process.start_async(
                self.command(),
                output_log=child_process.OutputLog(path, self.logger, capture=False),
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=log,
            )
        finally:
            log.close()
        self._backoff.started()
        try:
            await self._read(self._proc)
        finally:
            for future in self._pending.values():
                if not future.done():
                    future.set_exception(RequestError(f"{self.domain} stopped"))
            self._pending.clear()
            await child_process.stop(self._proc, timeout=STOP_TIMEOUT)

    @staticmethod
    def _open_log(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # a new file for every start, the last one is kept
        if os.path.exists(path):
            os.replace(path, path + ".1")
        return open(path, "ab")

    async def _read(self, proc):
        reader = asyncio.StreamReader(limit=16 * 1024 * 1024)
        transport, _ = await asyncio.get_running_loop().connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(reader), proc.stdout
        )
        try:
            while line := await reader.readline():
                message = json.loads(line)
                if "event" not in message:
                    self._answer(message)
                    continue
                try:
                    await self._on_event(message)
                except Exception:
                    self.logger.exception(f"Failed to handle {message['event']}")
        finally:
            transport.close()

    def _answer(self, message):
        future = self._pending.pop(message["id"], None)
        if future is None or future.done():
            return
        if "error" in message:
            future.set_exception(RequestError(message["error"]))
        else:
            future.set_result(message.get("result"))

    async def request(self, cmd, **params):
        proc = self._proc
        if proc is None or proc.poll() is not None:
            raise RequestError(f"{self.domain} is not running")
        self._last_id += 1
        request = {"id": self._last_id, "cmd": cmd, **params}
        future = asyncio.get_running_loop().create_future()
        self._pending[self._last_id] = future
        line = (json.dumps(request) + "\n").encode()
        try:
            await utils.run_blocking(functools.partial(self._write, proc, line))
            return await asyncio.wait_for(future, REQUEST_TIMEOUT)
        except asyncio.TimeoutError:
            raise RequestError(f"{self.domain} didn't answer") from None
        except OSError:
            raise RequestError(f"{self.domain} is not running") from None
        finally:
            self._pending.pop(request["id"], None)

    @staticmethod
    def _write(proc, line):
        proc.stdin.write(line)
        proc.stdin.flush()

    async def stop(self):
        self._stopping = True
        if self._proc is not None:
            await child_process.stop(self._proc, timeout=STOP_TIMEOUT)
