import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

logger = logging.getLogger(__name__)


@pytest.mark.asyncio
async def test_sensor_configured_after_every_connect(mocker):
    """the setup waited 30s for the first connection and stopped for good
    with an error if the sensor wasn't in range at the start"""
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("mitemp2")
    from fhempy.lib.mitemp2 import mitemp2 as mitemp2_module

    conn = mocker.Mock()
    conn.connect = mocker.AsyncMock()
    conn.write_gatt_char = mocker.AsyncMock()
    conn.disconnect = mocker.AsyncMock()
    mocker.patch.object(mitemp2_module.bluetoothle, "BluetoothLE", return_value=conn)

    device = mitemp2_module.mitemp2(logger)
    hash = {"NAME": "mi", "FHEMPYTYPE": "mitemp2"}
    await device.Define(hash, ["mi", "fhempy", "mitemp2", "AA:BB:CC:DD:EE:FF"], {})
    listener = conn.register_connection_established_listener.call_args[0][0]

    # every established connection configures the sensor again
    await listener()
    await listener()
    assert conn.write_gatt_char.await_count == 4
    assert conn.write_gatt_char.await_args_list[0].args == (0x0037, b"\x01\x00")

    # a failed write doesn't raise into the connection loop
    conn.write_gatt_char.side_effect = TimeoutError()
    await listener()

    await device.Undefine(hash)
