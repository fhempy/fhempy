"""One connection per ESPHome device for all fhempy modules.

An ESP accepts only a few API connections and each one costs its memory.
esphome_device, esphome_ble_proxy and infrared may use the same ESP, so they
share one connection (like the shared Bluetooth scan of core/ble_scanner):

    self._esp = esphome_api.subscribe(
        self.logger, host, port, key,
        on_connect=self._on_connect,            # async (Session)
        on_disconnect=self._on_disconnect,      # async (expected: bool)
        on_connect_error=self._on_connect_error # async (exc)
    )
    ...
    await self._esp.close()

The connection is opened with the first subscriber and closed with the last.
A module which subscribes while the ESP is connected gets on_connect right
away. An error in one module doesn't affect the others.

Needs aioesphomeapi (requirement of the modules, not of fhempy), so only these
modules import this file. They have to run in the same process, see "worker"
in their manifest.json.
"""

import asyncio
import ipaddress
from dataclasses import dataclass, field

from aioesphomeapi import APIClient, ReconnectLogic
from aioesphomeapi.core import (
    InvalidAuthAPIError,
    InvalidEncryptionKeyAPIError,
    RequiresEncryptionAPIError,
)

from .. import fhem
from .zeroconf import zeroconf

DEFAULT_PORT = 6053
# connected, but the ESP didn't tell what it is: try again after (s)
SESSION_RETRY = 10

# (host, port, key) -> Connection
_connections = {}


def _is_ip(text):
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


def parse_host(text):
    """'esp.local:6053' -> ('esp.local', 6053)"""
    host, sep, port = text.rpartition(":")
    if sep and port.isdigit() and "]" not in port:
        return host.strip("[]"), int(port)
    return text, DEFAULT_PORT


def encryption_key(args, argsh):
    """The encryption key from the define arguments, None without.

    FHEM's parseParams() treats every word containing "=" as key=value, so a
    Base64 key with padding ("...xyz=") arrives in argsh as {"...xyz": ""}.
    Join it back to the original string.
    """
    if len(args) > 4:
        return args[4].strip("'\"") or None
    if argsh:
        name, value = next(iter(argsh.items()))
        return f"{name}={value}".strip("'\"")
    return None


def valid_define(args, argsh):
    """define <name> fhempy <module> <host>[:port] [encryption_key]"""
    if len(args) == 5:
        return not argsh
    return len(args) == 4 and len(argsh) <= 1


def error_state(exc):
    """state reading for a failed connection"""
    if isinstance(exc, RequiresEncryptionAPIError):
        return "encryption key required"
    if isinstance(exc, (InvalidEncryptionKeyAPIError, InvalidAuthAPIError)):
        return "wrong encryption key"
    return "disconnected"


@dataclass
class Session:
    """What the ESP told after connecting"""

    client: APIClient
    info: object
    entities: list = field(default_factory=list)
    services: list = field(default_factory=list)


class Subscription:
    """One module which uses the connection"""

    def __init__(self, connection, on_connect, on_disconnect, on_connect_error):
        self.connection = connection
        self.on_connect = on_connect
        self.on_disconnect = on_disconnect
        self.on_connect_error = on_connect_error
        self.closed = False
        # on_connect was called for the current session
        self.connected = False

    @property
    def session(self):
        """Session while connected, otherwise None"""
        return None if self.closed else self.connection.session

    async def close(self):
        if self.closed:
            return
        self.closed = True
        await self.connection.remove(self)


class Connection:
    def __init__(self, logger, key):
        self.logger = logger
        self.key = key
        self.host, self.port, self.noise_psk = key
        self.session = None
        self.subscriptions = []
        self._client = None
        self._reconnect = None
        self._stopped = False
        self._retry = None
        self._tasks = set()
        # connect/disconnect callbacks one after another
        self._lock = asyncio.Lock()

    def start(self):
        self._create_task(self._start())

    def _create_task(self, coro):
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._task_done)

    def _task_done(self, task):
        self._tasks.discard(task)
        if not task.cancelled() and task.exception() is not None:
            self.logger.error(
                f"ESPHome connection to {self.host} failed", exc_info=task.exception()
            )

    async def _start(self):
        azc = zeroconf.get_instance(self.logger).get_async_zeroconf()
        self._client = APIClient(
            self.host,
            self.port,
            "",
            client_info="fhempy",
            zeroconf_instance=azc,
            noise_psk=self.noise_psk,
        )
        name = self.host.removesuffix(".local")
        self._reconnect = ReconnectLogic(
            client=self._client,
            on_connect=self._on_connect,
            on_disconnect=self._on_disconnect,
            on_connect_error=self._on_connect_error,
            zeroconf_instance=azc,
            name=None if _is_ip(name) else name,
        )
        await self._reconnect.start()

    # --- subscribers ----------------------------------------------------------

    def add(self, subscription):
        self.subscriptions.append(subscription)
        if self.session is not None:
            self._create_task(self._late_connect(subscription))

    async def _late_connect(self, subscription):
        async with self._lock:
            await self._connect_one(subscription)

    async def _connect_one(self, subscription):
        if subscription.closed or subscription.connected or self.session is None:
            return
        subscription.connected = True
        await self._call(subscription.on_connect, self.session)

    async def remove(self, subscription):
        if subscription in self.subscriptions:
            self.subscriptions.remove(subscription)
        if not self.subscriptions:
            await self._stop()

    async def _stop(self):
        self._stopped = True
        # a module which subscribes from now on gets a new connection
        if _connections.get(self.key) is self:
            del _connections[self.key]
        self.session = None
        if self._retry is not None:
            self._retry.cancel()
        for task in list(self._tasks):
            if task is not asyncio.current_task():
                task.cancel()
        reconnect, self._reconnect = self._reconnect, None
        client, self._client = self._client, None
        if reconnect is not None:
            await reconnect.stop()
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                self.logger.debug("Failed to disconnect", exc_info=True)

    async def _call(self, callback, *args):
        try:
            await callback(*args)
        except Exception:
            self.logger.exception(f"Failed to handle the connection to {self.host}")

    # --- ReconnectLogic ---------------------------------------------------------

    async def _on_connect(self):
        client = self._client
        if client is None:
            return
        try:
            info = await client.device_info()
            entities, services = await client.list_entities_services()
        except Exception as exc:
            await self._on_connect_error(exc)
            if not self._stopped:
                self._retry = asyncio.get_running_loop().call_later(
                    SESSION_RETRY, client.force_disconnect
                )
            return
        async with self._lock:
            if self._stopped:
                return
            self.session = Session(client, info, entities, services)
            for subscription in list(self.subscriptions):
                await self._connect_one(subscription)

    async def _on_disconnect(self, expected_disconnect):
        self.session = None
        async with self._lock:
            for subscription in list(self.subscriptions):
                subscription.connected = False
                await self._call(subscription.on_disconnect, expected_disconnect)

    async def _on_connect_error(self, exc):
        for subscription in list(self.subscriptions):
            await self._call(subscription.on_connect_error, exc)


def subscribe(
    logger, host, port, key, *, on_connect, on_disconnect, on_connect_error
) -> Subscription:
    """Uses the shared connection to the ESP, opens it if needed."""
    connection_key = (host.lower().rstrip("."), port, key or None)
    connection = _connections.get(connection_key)
    if connection is None:
        connection = _connections[connection_key] = Connection(logger, connection_key)
        connection.start()
    subscription = Subscription(connection, on_connect, on_disconnect, on_connect_error)
    connection.add(subscription)
    return subscription


async def report_error(module, errors, host, exc):
    """on_connect_error of the modules: state reading and log"""
    await fhem.readingsSingleUpdateIfChanged(module.hash, "state", error_state(exc), 1)
    errors.failed(f"Connection to {host} failed", exc=exc, traceback=False)
