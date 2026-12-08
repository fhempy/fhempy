"""core/connection.py: the reading connection with the same values for all
modules, set by notify.login_* and utils.ErrorLogger"""

import asyncio
import logging

import pytest

from fhempy.lib import utils
from fhempy.lib.core import connection, notify
from tests.utils import mock_fhem


def readings(name):
    return mock_fhem.readings.get(name, {})


@pytest.fixture
def fhem(mocker):
    mock_fhem.mock_module(mocker)
    yield
    connection._status.clear()


@pytest.mark.asyncio
async def test_states(fhem):
    hash = {"NAME": "plug1"}
    await connection.connecting(hash)
    assert readings("plug1")["connection"] == "connecting"
    await connection.offline(hash, "Timeout")
    assert readings("plug1")["connection"] == "offline"
    assert readings("plug1")["connection_error"] == "Timeout"
    await connection.online(hash)
    assert readings("plug1")["connection"] == "online"
    # the text stays, its time tells when it happened
    assert readings("plug1")["connection_error"] == "Timeout"
    with pytest.raises(ValueError):
        await connection.update(hash, "maybe")


@pytest.mark.asyncio
async def test_login_stays_a_login_problem(fhem, mocker):
    failed = mocker.patch.object(notify, "login_failed", mocker.AsyncMock())
    ok = mocker.patch.object(notify, "login_ok", mocker.AsyncMock())
    hash = {"NAME": "car"}
    await connection.auth_error(hash, "Volvo")
    assert readings("car")["connection"] == "auth_error"
    failed.assert_awaited_once()
    # a timeout meanwhile doesn't hide that the user has to log in
    await connection.offline(hash, "Timeout")
    assert readings("car")["connection"] == "auth_error"
    await connection.online(hash)
    assert readings("car")["connection"] == "online"
    ok.assert_awaited_once()


@pytest.mark.asyncio
async def test_notify_login_helpers_set_the_reading(fhem, mocker):
    mocker.patch.object(notify, "_send", mocker.AsyncMock(return_value=""))
    hash = {"NAME": "ring1"}
    await notify.login_failed(hash, "Ring")
    assert readings("ring1")["connection"] == "auth_error"
    assert "Ring" in readings("ring1")["connection_error"]
    await notify.login_ok(hash)
    assert readings("ring1")["connection"] == "online"


@pytest.mark.asyncio
async def test_error_logger_sets_online_and_offline_once(fhem, mocker):
    update = mocker.spy(connection, "update")
    errors = utils.ErrorLogger(logging.getLogger("conn"))
    errors.track_connection({"NAME": "inverter"})
    for _ in range(5):
        try:
            raise ConnectionRefusedError("refused")
        except Exception:
            errors.failed("Failed to read data")
        await asyncio.sleep(0)
    await asyncio.sleep(0.05)
    assert readings("inverter")["connection"] == "offline"
    assert "refused" in readings("inverter")["connection_error"]
    for _ in range(5):
        errors.success()
        await asyncio.sleep(0)
    await asyncio.sleep(0.05)
    assert readings("inverter")["connection"] == "online"
    # one write per change, not per attempt
    assert update.call_count == 2


@pytest.mark.asyncio
async def test_error_logger_without_connection_writes_nothing(fhem):
    errors = utils.ErrorLogger(logging.getLogger("conn"), {"NAME": "other"})
    try:
        raise ConnectionRefusedError("refused")
    except Exception:
        errors.failed("Failed")
    await asyncio.sleep(0.05)
    assert "connection" not in readings("other")
