"""Local Tuya devices reconnect when they broadcast again instead of
retrying every minute while they are offline."""

import asyncio
import json
import logging

import pytest
from fhempy.lib.pkg_installer import check_and_install_dependencies
from tests.utils import mock_fhem


def package(info):
    from fhempy.lib.tuya import discovery

    payload = json.dumps(info).encode()
    return discovery.PREFIX + bytes(16) + payload + bytes(8)


@pytest.mark.asyncio
async def test_listener_reports_device_only_when_it_shows_up_again(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya")
    from fhempy.lib.tuya import broadcast

    clock = [1000.0]
    mocker.patch.object(broadcast, "_now", lambda: clock[0])
    listener = broadcast.BroadcastListener()
    start = mocker.patch.object(listener, "_start", mocker.AsyncMock())
    seen = []
    await listener.watch("dev1", seen.append)
    start.assert_awaited_once()

    protocol = broadcast._Protocol(listener)
    protocol.datagram_received(package({"gwId": "other", "ip": "1.2.3.5"}), ("x", 1))
    protocol.datagram_received(package({"gwId": "dev1", "ip": "1.2.3.4"}), ("x", 1))
    assert seen == ["1.2.3.4"]
    # broadcasts every few seconds: no new reconnect for each of them
    for _ in range(10):
        clock[0] += 5
        protocol.datagram_received(package({"gwId": "dev1", "ip": "1.2.3.4"}), ("x", 1))
    assert seen == ["1.2.3.4"]
    # new IP: right away
    protocol.datagram_received(package({"gwId": "dev1", "ip": "1.2.3.9"}), ("x", 1))
    assert seen == ["1.2.3.4", "1.2.3.9"]
    # back after a silence
    clock[0] += broadcast.SILENCE + 1
    protocol.datagram_received(package({"gwId": "dev1", "ip": "1.2.3.9"}), ("x", 1))
    assert len(seen) == 3

    stop = mocker.patch.object(listener, "_stop")
    listener.unwatch("dev1", seen.append)
    stop.assert_called_once()


@pytest.mark.asyncio
async def test_offline_device_connects_when_it_broadcasts(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya")
    from fhempy.lib.tuya import broadcast, tuya

    listener = broadcast.BroadcastListener()
    mocker.patch.object(listener, "_start", mocker.AsyncMock())
    mocker.patch.object(broadcast, "listener", lambda: listener)

    device = tuya.tuya(logging.getLogger("tuya_broadcast_test"))
    device.hash = {"NAME": "tuya_broadcast_test"}
    device.tt_did = "dev1"
    device.tt_ip = "1.2.3.4"
    attempts = []

    def open_device():
        attempts.append(device.tt_ip)
        if len(attempts) < 2:
            raise ConnectionError("Network Error: Unable to Connect")
        raise asyncio.CancelledError()

    device._open_device = open_device
    task = asyncio.ensure_future(device.setup_connection())
    for _ in range(50):
        if listener._callbacks:
            break
        await asyncio.sleep(0.01)
    assert attempts == ["1.2.3.4"]
    assert "dev1" in listener._callbacks
    await asyncio.sleep(0.05)
    # backoff: no second attempt yet
    assert attempts == ["1.2.3.4"]

    # the device is back with a new IP
    listener.received({"gwId": "dev1", "ip": "1.2.3.7"}, "1.2.3.7")
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 2)
    assert attempts == ["1.2.3.4", "1.2.3.7"]
    assert not listener._callbacks
