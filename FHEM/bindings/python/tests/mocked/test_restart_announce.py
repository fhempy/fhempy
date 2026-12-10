"""fhempy tells FHEM that it restarts, so BindingsIo doesn't wait for
functions of its devices (they would only time out and log errors)."""

import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from fhempy.lib import fhem, fhem_pythonbinding


@pytest.fixture
def binding(monkeypatch):
    monkeypatch.setattr(fhem_pythonbinding, "stop_event", asyncio.Event())
    monkeypatch.setattr(fhem_pythonbinding, "exit_code", 0)
    monkeypatch.setattr(fhem_pythonbinding, "worker_group", None)
    monkeypatch.setattr(fhem_pythonbinding.loop_watchdog, "shutting_down", lambda: None)
    connection = AsyncMock()
    monkeypatch.setattr(fhem, "wsconnection", connection)
    monkeypatch.setattr(fhem, "readingsSingleUpdate", AsyncMock())
    pb = fhem_pythonbinding.fhempy(AsyncMock())
    order = []
    connection.send.side_effect = lambda msg: order.append(json.loads(msg)["msgtype"])

    async def undefine():
        order.append("undefine")

    monkeypatch.setattr(pb, "undefine_everywhere", undefine)
    monkeypatch.setattr(pb, "_stop", lambda: order.append("stop"))
    return pb, order


@pytest.mark.asyncio
async def test_restart_is_announced_before_devices_are_undefined(binding):
    pb, order = binding
    await pb.restart({"NAME": "peer"})
    assert order == ["stopping", "undefine", "stop"]


@pytest.mark.asyncio
async def test_shutdown_is_announced(binding):
    pb, order = binding
    await pb.shutdown()
    assert order == ["stopping", "undefine", "stop"]


@pytest.mark.asyncio
async def test_worker_doesnt_announce(binding, monkeypatch):
    pb, order = binding
    monkeypatch.setattr(fhem_pythonbinding, "worker_group", "group")
    await pb.restart({"NAME": "peer"})
    assert order == ["undefine", "stop"]


@pytest.mark.asyncio
async def test_lost_connection_doesnt_stop_the_restart(binding, monkeypatch):
    pb, order = binding
    fhem.wsconnection.send.side_effect = ConnectionError("gone")
    await pb.restart({"NAME": "peer"})
    assert order == ["undefine", "stop"]


@pytest.mark.asyncio
async def test_not_connected(binding, monkeypatch):
    pb, order = binding
    monkeypatch.setattr(fhem, "wsconnection", None)
    await pb.restart({"NAME": "peer"})
    assert order == ["undefine", "stop"]
