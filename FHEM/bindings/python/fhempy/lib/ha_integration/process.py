"""The process the integrations of Home Assistant run in (kernel/ha_host.py).

An own process because Home Assistant needs a newer Python than fhempy. All
integrations share it: Python, the libraries and Home Assistant's core are
several times bigger than an integration itself.
"""

import asyncio
import contextlib
import functools
import json
import logging
import os
import subprocess

from .. import utils
from ..core import child_process
from ..json_utils import json_loads
from . import bluetooth, installer

# setups and calls of clouds take their time
REQUEST_TIMEOUT = 120
STOP_TIMEOUT = 20
START_TIMEOUT = 300


class RequestError(Exception):
    """The integration refused, the text is for the user."""


class HostProcess:
    """Runs while at least one integration needs it, and starts again if it
    crashes."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.integrations = {}
        self.settings = {}
        self._task = None
        # a new process must not start before the last one saved everything
        self._lock = asyncio.Lock()
        self._proc = None
        self._ready = False
        self._renew = False
        self._wake = asyncio.Event()
        self._pending = {}
        self._last_id = 0
        # integrations the process loaded, it keeps their code
        self.loaded = set()
        self._backoff = child_process.RestartBackoff()
        self.bluetooth = bluetooth.Feed(self._send_bluetooth)

    def command(self):
        kernel = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kernel")
        return [
            installer.python_path(),
            os.path.join(kernel, "ha_host.py"),
            "--src",
            installer.src_dir(),
            "--config",
            installer.config_dir(),
            "--settings",
            json.dumps(self.settings),
        ]

    # --- integrations -----------------------------------------------------------

    async def add(self, integration):
        async with self._lock:
            self.integrations[integration.domain] = integration
            if self._task is None:
                self.settings = integration.settings
                self._task = asyncio.create_task(self._run())
                return
        if self._ready:
            await self._start(integration)
        else:
            # after a crash the user doesn't have to wait
            self._wake.set()

    async def _start(self, integration):
        if installer.uses_bluetooth(integration.domain):
            self.bluetooth.start()
        self.loaded.add(integration.domain)
        try:
            await self.request(
                integration.domain,
                "start",
                wait=START_TIMEOUT,
                language=integration.language,
            )
        except RequestError as err:
            integration.logger.error(f"{integration.domain} did not start: {err}")
            await integration.on_event(
                {"event": "ready", "ok": False, "reason": str(err)}
            )

    async def discard(self, integration):
        """The process ends with its last integration"""
        if self.integrations.get(integration.domain) is not integration:
            return
        del self.integrations[integration.domain]
        if not any(map(installer.uses_bluetooth, self.integrations)):
            await self.bluetooth.stop()
        async with self._lock:
            if not self.integrations:
                await self._stop()
                return
        if self._ready:
            try:
                await self.request(integration.domain, "stop", wait=STOP_TIMEOUT)
            except RequestError as err:
                self.logger.error(f"{integration.domain} did not stop: {err}")
                await self.renew()

    async def forget(self, domain):
        """Removes the logins, returns True if the process runs"""
        if not self._ready:
            return False
        try:
            await self.request(domain, "forget")
        except RequestError as err:
            self.logger.error(f"Failed to remove the login of {domain}: {err}")
        return True

    async def renew(self):
        """Starts the process again, e.g. because libraries changed"""
        if self._proc is not None:
            self._renew = True
            await child_process.stop(self._proc, timeout=STOP_TIMEOUT)

    # --- process ------------------------------------------------------------------

    async def _stop(self):
        task, self._task = self._task, None
        if task is None:
            return
        # after a crash it waits for the next start
        task.cancel()
        await asyncio.wait({task})

    async def _run(self):
        while True:
            self._renew = False
            try:
                await self._run_once()
            except Exception:
                self.logger.exception("Failed to run Home Assistant's integrations")
            for integration in list(self.integrations.values()):
                await integration.on_down()
            if self._renew:
                continue
            delay = self._backoff.next_delay()
            self.logger.error(
                f"Home Assistant's integrations stopped, restart in {delay}s"
            )
            self._wake.clear()
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self._wake.wait(), delay)

    async def _run_once(self):
        path = child_process.log_path("ha_integration")
        log = await utils.run_blocking(functools.partial(self._open_log, path))
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH",)}
        env["PYTHONUNBUFFERED"] = "1"
        try:
            self._proc = await child_process.start_async(
                self.command(),
                output_log=child_process.OutputLog(path, self.logger, capture=False),
                module="ha_integration",
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=log,
            )
        finally:
            log.close()
        self._backoff.started()
        self.loaded.clear()
        try:
            await self._read(self._proc)
        finally:
            self._ready = False
            await self.bluetooth.stop()
            proc, self._proc = self._proc, None
            for future in self._pending.values():
                if not future.done():
                    future.set_exception(RequestError("The integration stopped"))
            self._pending.clear()
            await child_process.stop(proc, timeout=STOP_TIMEOUT)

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
        starts = set()
        try:
            while line := await reader.readline():
                message = json_loads(line)
                if "event" not in message:
                    self._answer(message)
                elif message["event"] == "started":
                    self._ready = True
                    for integration in self.integrations.values():
                        starts.add(asyncio.create_task(self._start(integration)))
                else:
                    await self._on_event(message)
        finally:
            for task in starts:
                task.cancel()
            transport.close()

    async def _on_event(self, message):
        integration = self.integrations.get(message.pop("integration"))
        if integration is None:
            return
        try:
            await integration.on_event(message)
        except Exception:
            integration.logger.exception(f"Failed to handle {message['event']}")

    # --- requests -------------------------------------------------------------------

    def _answer(self, message):
        future = self._pending.pop(message["id"], None)
        if future is None or future.done():
            return
        if "error" in message:
            future.set_exception(RequestError(message["error"]))
        else:
            future.set_result(message.get("result"))

    async def request(self, integration, cmd, wait=REQUEST_TIMEOUT, **params):
        proc = self._proc
        if proc is None or not self._ready:
            raise RequestError(f"{integration} is not running")
        self._last_id += 1
        number = self._last_id
        future = asyncio.get_running_loop().create_future()
        self._pending[number] = future
        request = {"id": number, "integration": integration, "cmd": cmd, **params}
        line = (json.dumps(request) + "\n").encode()
        try:
            await utils.run_blocking(functools.partial(self._write, proc, line))
            return await asyncio.wait_for(future, wait)
        except asyncio.TimeoutError:
            raise RequestError(f"{integration} didn't answer") from None
        except OSError:
            raise RequestError(f"{integration} is not running") from None
        finally:
            self._pending.pop(number, None)

    async def _send_bluetooth(self, advertisements):
        # not if the process just stopped
        with contextlib.suppress(RequestError):
            await self.request(None, "bluetooth", advertisements=advertisements)

    @staticmethod
    def _write(proc, line):
        proc.stdin.write(line)
        proc.stdin.flush()


host = HostProcess()


class Integration:
    """One integration in the process. Its events (dict) go to on_event(event),
    on_down() is called when the process stopped."""

    def __init__(self, logger, domain, settings, language, on_event, on_down):
        self.logger = logger
        self.domain = domain
        self.settings = settings
        self.language = language
        self.on_event = on_event
        self.on_down = on_down
        self._stopped = asyncio.Event()

    async def run(self):
        """until stop()"""
        await host.add(self)
        await self._stopped.wait()

    async def request(self, cmd, **params):
        return await host.request(self.domain, cmd, **params)

    async def stop(self):
        self._stopped.set()
        await host.discard(self)
