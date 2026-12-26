import logging
import threading

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies


async def make_device(mocker):
    await check_and_install_dependencies("warema")
    from fhempy.lib.warema import warema as module

    mock_fhem.mock_module(mocker)
    device = module.warema(logging.getLogger("test"))
    device.hash = {"NAME": "shade"}
    device._warema_channel = 1
    return module, device


@pytest.mark.asyncio
async def test_set_before_the_gateway_answered(mocker):
    module, device = await make_device(mocker)
    for name in ("set_up", "set_down", "set_status"):
        assert await getattr(device, name)(device.hash, {}) == module.NOT_CONNECTED
    assert (
        await device.set_position(device.hash, {"position": "50"})
        == module.NOT_CONNECTED
    )


@pytest.mark.asyncio
async def test_move_runs_outside_the_event_loop(mocker):
    module, device = await make_device(mocker)
    threads = []

    class Shade:
        def set_shade_position(self, position):
            threads.append(threading.current_thread())
            self.position = position

        def get_shade_state(self, force=False):
            threads.append(threading.current_thread())
            return (self.position, False, None)

    device._warema_shades = {1: Shade()}
    assert await device.set_down(device.hash, {}) is None
    assert threads and threading.main_thread() not in threads
    assert device._warema_position == 100
    assert mock_fhem.readings["shade"]["state"] == "closed"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("position", "state"), [(0, "open"), (100, "closed"), (40, 40)]
)
async def test_state_after_the_start(mocker, position, state):
    """the first state was "0" or "100" instead of open or closed"""
    _, device = await make_device(mocker)
    mock_fhem.readings.pop("shade", None)
    mocker.patch.object(
        device, "_connect", return_value=({}, "Kitchen", (position, False, None))
    )
    always = mocker.patch("fhempy.lib.fhem.readingsBulkUpdate")

    await device.connect()

    always.assert_not_called()
    readings = mock_fhem.readings["shade"]
    assert readings["state"] == state
    assert readings["position"] == position
    assert readings["room"] == "Kitchen"
