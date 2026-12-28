import asyncio
import errno
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
import pytest_asyncio
import websockets
from fhempy.lib import fhem, fhem_pythonbinding as fpb


@pytest_asyncio.fixture
async def quiet_binding(monkeypatch):
    """pybinding without the startup work of a real FHEM connection."""
    monkeypatch.setattr(fpb, "zc_info", None)
    monkeypatch.setattr(fpb, "exit_code", 0)
    monkeypatch.setattr(fpb.worker_groups, "workers_disabled", lambda: True)
    monkeypatch.setattr(fpb, "activate_internal_modules", AsyncMock())
    monkeypatch.setattr(fpb, "stop_orphans", AsyncMock())
    monkeypatch.setattr(fpb.fhem, "send_version", AsyncMock())
    monkeypatch.setattr(fpb.fhem, "detect_capabilities", AsyncMock())
    monkeypatch.setattr(fpb.fhem, "send_latest_release", AsyncMock())
    monkeypatch.setattr(fpb.fhem_modules, "install", AsyncMock())
    monkeypatch.setattr(fpb.memory, "trim_periodically", AsyncMock())
    loop = asyncio.get_running_loop()
    monkeypatch.setattr(loop, "add_signal_handler", Mock())
    stop = asyncio.Event()
    monkeypatch.setattr(fpb, "stop_event", stop)
    old_connection = fhem.wsconnection
    yield stop
    fhem.wsconnection = old_connection


@pytest.mark.asyncio
async def test_fhem_restart_is_a_warning_without_traceback(
    quiet_binding, monkeypatch, caplog
):
    async def lost(pb, websocket):
        raise websockets.exceptions.ConnectionClosedError(None, None)

    monkeypatch.setattr(fpb, "read_messages", lost)
    websocket = SimpleNamespace(remote_address=("192.0.2.5", 1234))

    with caplog.at_level(logging.INFO):
        await fpb.pybinding(websocket)

    assert quiet_binding.is_set()
    assert fpb.exit_code == 1
    lost_logs = [r for r in caplog.records if "Connection to FHEM lost" in r.message]
    assert len(lost_logs) == 1
    assert lost_logs[0].levelno == logging.WARNING
    assert not any(r.levelno >= logging.ERROR for r in caplog.records)
    assert not any(r.exc_info for r in caplog.records)


class FakeServer:
    def __init__(self, errors):
        self.errors = errors
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        error = self.errors.pop(0) if self.errors else None
        server = self

        class Context:
            async def __aenter__(self):
                if error is not None:
                    raise error
                return server

            async def __aexit__(self, *exc):
                return False

        return Context()


@pytest.mark.asyncio
async def test_bind_address_not_yet_available_is_retried(monkeypatch, caplog):
    stop = asyncio.Event()
    stop.set()
    monkeypatch.setattr(fpb, "stop_event", stop)
    server = FakeServer(
        [OSError(errno.EADDRNOTAVAIL, "Cannot assign requested address")] * 2
    )
    monkeypatch.setattr(fpb.websockets.asyncio.server, "serve", server)
    sleeps = []

    async def no_sleep(delay):
        sleeps.append(delay)

    monkeypatch.setattr(fpb.asyncio, "sleep", no_sleep)

    with caplog.at_level(logging.INFO):
        await fpb.serve_fhem("192.0.2.10", 15733)

    assert server.calls == 3
    assert len(sleeps) == 2
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "isn't available yet" in warnings[0].message
    assert any("available now" in r.message for r in caplog.records)


@pytest.mark.asyncio
async def test_port_in_use_is_named(monkeypatch, caplog):
    server = FakeServer([OSError(errno.EADDRINUSE, "Address already in use")])
    monkeypatch.setattr(fpb.websockets.asyncio.server, "serve", server)

    await fpb.serve_fhem("0.0.0.0", 15733)

    assert server.calls == 1
    assert "Port 15733 is already in use" in caplog.text


@pytest.mark.asyncio
async def test_other_listen_error_is_not_another_instance(monkeypatch, caplog):
    server = FakeServer([OSError(errno.EACCES, "Permission denied")])
    monkeypatch.setattr(fpb.websockets.asyncio.server, "serve", server)

    await fpb.serve_fhem("0.0.0.0", 80)

    assert "Can't listen on 0.0.0.0:80" in caplog.text
    assert "another fhempy" not in caplog.text


@pytest.mark.asyncio
async def test_peer_without_network_is_advertised_once_online(monkeypatch):
    registered = []

    async def register(local_ip, port):
        registered.append(local_ip)

    addresses = ["127.0.1.1", "127.0.1.1", "192.0.2.7"]
    monkeypatch.setattr(fpb.utils, "get_local_ip", lambda: addresses.pop(0))
    monkeypatch.setattr(fpb, "_register_advertisement", register)
    monkeypatch.setattr(fpb, "fhem_connected", asyncio.Event())
    monkeypatch.setattr(fpb, "ADVERTISE_RETRY_DELAY", 0)

    await fpb.advertise_fhempy(None, 15733)
    # not advertised with the loopback address
    assert registered == []
    await asyncio.wait_for(fpb._advertise_task, 1)

    assert registered == ["192.0.2.7"]


@pytest.mark.asyncio
async def test_no_advertisement_after_fhem_connected(monkeypatch):
    register = AsyncMock()
    monkeypatch.setattr(fpb.utils, "get_local_ip", lambda: "127.0.1.1")
    monkeypatch.setattr(fpb, "_register_advertisement", register)
    monkeypatch.setattr(fpb, "fhem_connected", asyncio.Event())
    monkeypatch.setattr(fpb, "ADVERTISE_RETRY_DELAY", 0)

    await fpb.advertise_fhempy(None, 15733)
    fpb.fhem_connected.set()
    await asyncio.wait_for(fpb._advertise_task, 1)

    register.assert_not_awaited()
