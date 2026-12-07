"""tuya_spec_* attributes which are empty or invalid don't break Define."""

import logging

import pytest
from fhempy.lib.pkg_installer import check_and_install_dependencies
from tests.utils import mock_fhem


@pytest.mark.asyncio
async def test_empty_or_invalid_spec_attributes(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya")
    from fhempy.lib.tuya import tuya as tuya_module

    device = tuya_module.tuya(logging.getLogger(__name__))
    # FHEM answers "" while the connection closes
    assert device._parse_spec("tuya_spec_functions", "") == []
    assert device._parse_spec("tuya_spec_functions", "[]") == []
    assert device._parse_spec("tuya_spec_status", "[{'code': 'switch'") == []
    assert device._parse_spec("tuya_spec_status", "{'code': 'x'}") == []
    spec = "[{'code': 'switch_1', 'type': 'Boolean', 'values': '{}'}]"
    assert device._parse_spec("tuya_spec_status", spec) == [
        {"code": "switch_1", "type": "Boolean", "values": "{}"}
    ]
