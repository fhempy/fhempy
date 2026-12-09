"""generic.FhemModule.poll(): one poll/reconnect loop for all modules."""

import asyncio
import logging

import pytest
from fhempy.lib import generic, utils
from fhempy.lib.core import reconnect

from ..utils import mock_fhem


class FakeErrors(utils.ErrorLogger):
    """records the waits instead of sleeping"""

    def __init__(self, logger):
        super().__init__(logger)
        self.waits = []
        self.go = asyncio.Event()

    async def wait(self, interval, key=None, maximum=None):
        self.waits.append(round(self.retry_delay(interval, key, maximum)))
        self.go.clear()
        await self.go.wait()


async def step(errors, count=1):
    for _ in range(count):
        await asyncio.sleep(0.01)
        errors.go.set()
        await asyncio.sleep(0.01)


@pytest.mark.asyncio
async def test_poll_backs_off_and_logs_once(mocker, caplog):
    mock_fhem.mock_module(mocker)
    mocker.patch.object(utils._jitter, "uniform", lambda a, b: 1.0)
    logger = logging.getLogger("poll_backoff")
    module = generic.FhemModule(logger)
    module.hash = {"NAME": "poll_backoff"}
    errors = FakeErrors(logger)
    results = [ConnectionRefusedError("refused")] * 4 + [None]

    async def update():
        result = results.pop(0) if results else None
        if result is not None:
            raise result

    caplog.set_level(logging.DEBUG, logger="poll_backoff")
    task = module.poll(update, 300, errors=errors)
    await step(errors, 5)
    assert errors.waits == [30, 60, 120, 240, 300, 300]
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "not reachable" in warnings[0].getMessage()
    assert any(r.getMessage().startswith("Works again") for r in caplog.records)
    task.cancel()
    await module.Undefine(module.hash)


@pytest.mark.asyncio
async def test_poll_interval_function_and_stop(mocker):
    mock_fhem.mock_module(mocker)
    module = generic.FhemModule(logging.getLogger("poll_stop"))
    module.hash = {"NAME": "poll_stop"}
    errors = FakeErrors(module.logger)
    interval = [60]
    calls = []

    async def update():
        calls.append(1)

    task = module.poll(update, lambda: interval[0], errors=errors)
    await step(errors)
    assert errors.waits[0] == 60
    interval[0] = 0
    await step(errors)
    await asyncio.sleep(0.01)
    assert task.done()
    assert len(calls) == 3


@pytest.mark.asyncio
async def test_reconnect_now_and_ble_advertisement(mocker):
    mock_fhem.mock_module(mocker)
    scanner = mocker.Mock()
    mocker.patch.object(
        reconnect.BleAdvertisementWatch, "_shared_scanner", return_value=scanner
    )
    module = generic.FhemModule(logging.getLogger("poll_ble"))
    module.hash = {"NAME": "poll_ble"}
    calls = []
    fail = [True]

    async def update():
        calls.append(1)
        if fail[0]:
            raise TimeoutError("not in range")

    module.reconnect_on_ble_advertisement("aa:bb:cc:dd:ee:ff")
    task = module.poll(update, 300)
    await asyncio.sleep(0.05)
    assert calls == [1]
    # only watched while it fails
    scanner.add_callback.assert_called_once()
    callback = scanner.add_callback.call_args[0][0]

    callback(mocker.Mock(address="11:22:33:44:55:66"), None)
    await asyncio.sleep(0.05)
    assert calls == [1]

    fail[0] = False
    callback(mocker.Mock(address="AA:BB:CC:DD:EE:FF"), None)
    await asyncio.sleep(0.05)
    assert calls == [1, 1]
    # works again: no longer watched
    scanner.remove_callback.assert_called_once_with(callback)

    # a user command reached the device: poll now
    module.reconnect_now()
    await asyncio.sleep(0.05)
    assert len(calls) == 3

    await module.Undefine(module.hash)
    await asyncio.sleep(0.01)
    assert task.cancelled()
