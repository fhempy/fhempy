import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies


@pytest.mark.asyncio
async def test_only_changed_values_create_events(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("alphaesscloud")
    from fhempy.lib.alphaesscloud.alphaesscloud import alphaesscloud

    mock_fhem.readings.pop("testess", None)
    device = alphaesscloud(logging.getLogger(__name__))
    device.hash = {"NAME": "testess", "FHEMPYTYPE": "alphaesscloud"}
    always = mocker.patch("fhempy.lib.fhem.readingsBulkUpdate")

    await device.update_readings_from_itemlist({"ppv": 100, "detail": {"a": 1}})

    always.assert_not_called()
    assert mock_fhem.readings["testess"] == {"ppv": 100, "a": 1}
