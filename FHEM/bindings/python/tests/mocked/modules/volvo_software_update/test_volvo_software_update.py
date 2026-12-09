import functools
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

NAME = "testvolvoupdate"
PAGE = (
    "<html><body><section><p>intro</p></section>"
    "<section><h2>Software update 2.14</h2><p>new maps</p></section>"
    "<section><h2>Software update 2.13</h2></section></body></html>"
)


@pytest.mark.asyncio
async def test_release_page_parsed_outside_the_event_loop(mocker):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    await check_and_install_dependencies("volvo_software_update")
    from fhempy.lib.volvo_software_update import volvo_software_update as mod

    blocking = []
    run_blocking = mod.utils.run_blocking

    async def spy(function):
        assert isinstance(function, functools.partial)
        blocking.append(function.func)
        return await run_blocking(function)

    mocker.patch.object(mod.utils, "run_blocking", spy)
    device = mod.volvo_software_update(logging.getLogger(__name__))
    device.hash = {"NAME": NAME}
    await device.handle_response(PAGE)

    assert blocking == [mod.parse_release]
    readings = mock_fhem.readings[NAME]
    assert readings["latest_release"] == "2.14"
    assert readings["state"] == "Version 2.14"
    assert "new maps" in readings["latest_release_notes"]
    assert "latest_update" in readings


def test_page_without_release():
    from fhempy.lib.volvo_software_update import volvo_software_update as mod

    assert mod.parse_release("<html><section>nothing</section></html>") is None
