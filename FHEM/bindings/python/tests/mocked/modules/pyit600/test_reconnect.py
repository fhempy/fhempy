import asyncio
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

NAME = "testsalus"


async def create_module(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("pyit600")
    from fhempy.lib.pyit600 import pyit600 as module

    mock_fhem.readings.pop(NAME, None)
    dev = module.pyit600(logging.getLogger(__name__))
    dev.hash = {"NAME": NAME}
    dev.host = "192.0.2.1"
    dev.euid = "0000000000000000"
    dev.debug = 0
    sleeps = []

    async def no_sleep(delay):
        sleeps.append(delay)

    mocker.patch.object(module.asyncio, "sleep", no_sleep)
    return dev, module, sleeps


def gateway(mocker, connect_error=None):
    gw = mocker.MagicMock()
    gw.__aenter__ = mocker.AsyncMock(return_value=gw)
    gw.__aexit__ = mocker.AsyncMock(return_value=False)
    gw.connect = mocker.AsyncMock(side_effect=connect_error)
    gw.poll_status = mocker.AsyncMock()
    return gw


@pytest.mark.asyncio
async def test_connects_again_after_connection_error(mocker):
    dev, module, sleeps = await create_module(mocker)
    from pyit600.exceptions import IT600ConnectionError

    offline = gateway(mocker, IT600ConnectionError("gateway not reachable"))
    online = gateway(mocker)
    mocker.patch.object(module, "IT600Gateway", side_effect=[offline, online])
    mocker.patch.object(dev, "prepare_set_commands", mocker.AsyncMock())
    # ends the test once the second attempt polls
    mocker.patch.object(
        dev, "update_readings", mocker.AsyncMock(side_effect=asyncio.CancelledError)
    )

    with pytest.raises(asyncio.CancelledError):
        await dev.start_login()

    assert len(sleeps) == 1
    assert mock_fhem.readings[NAME]["state"] == "Connection error, retrying"
    # every attempt uses its own gateway, the closed session isn't reused
    offline.__aexit__.assert_awaited_once()
    online.connect.assert_awaited_once()


@pytest.mark.asyncio
async def test_wrong_euid_is_not_retried(mocker):
    dev, module, sleeps = await create_module(mocker)
    from pyit600.exceptions import IT600AuthenticationError

    mocker.patch.object(
        module,
        "IT600Gateway",
        return_value=gateway(mocker, IT600AuthenticationError("wrong euid")),
    )

    await dev.start_login()

    assert sleeps == []
    assert mock_fhem.readings[NAME]["state"] == "Authentication error"
