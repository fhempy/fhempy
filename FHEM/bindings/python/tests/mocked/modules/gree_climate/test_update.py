import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies


async def setup_device(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("gree_climate")

    from greeclimate.cipher import CipherV1
    from greeclimate.air_conditioner import AirConditionerDevice
    from greeclimate.deviceinfo import DeviceInfo

    from fhempy.lib.gree_climate.gree_climate import gree_climate

    gree = AirConditionerDevice(DeviceInfo("192.0.2.10", 7000, "aabbccddeeff", "testac"))
    gree.device_cipher = CipherV1(b"0123456789abcdef")
    gree.send = AsyncMock()
    # simulate a bound session, greeclimate >= 3.5 ignores packets otherwise
    gree._transport = MagicMock()
    gree._transport.get_extra_info.return_value = ("192.0.2.10", 7000)
    gree.ready.set()

    testhash = {"NAME": "testac", "FHEMPYTYPE": "gree_climate"}
    mock_fhem.readings.pop("testac", None)
    device = gree_climate(logging.getLogger(__name__))
    mocker.patch.object(device, "scan_devices", AsyncMock(return_value=gree))
    await device.Define(testhash, ["testac", "fhempy", "gree_climate", "testac"], {})
    await asyncio.sleep(0.5)
    return device, testhash, gree


def state_packet(**props):
    return {"pack": {"t": "dat", "cols": list(props), "dat": list(props.values())}}


@pytest.mark.asyncio
async def test_state_update(mocker):
    device, testhash, gree = await setup_device(mocker)

    # update_state only sends the request, the answer arrives as a packet
    assert gree.send.await_count >= 1
    gree.packet_received(
        state_packet(
            Pow=1, Mod=1, SetTem=22, TemRec=0, TemUn=0, WdSpd=0, SwingLfRig=0, SwUpDn=0
        ),
        ("192.0.2.10", 7000),
    )
    await asyncio.sleep(0.5)

    readings = mock_fhem.readings["testac"]
    assert readings["state"] == "on"
    assert readings["mode"] == "Cool"
    assert readings["desiredTemp"] == 22
    assert readings["fan_speed"] == "Auto"


@pytest.mark.asyncio
async def test_set_mode(mocker):
    device, testhash, gree = await setup_device(mocker)

    await device.Set(testhash, ["testac", "mode", "Heat"], {})
    await asyncio.sleep(0.5)

    sent = gree.send.await_args.args[0]
    assert "Mod" in sent["pack"]["opt"] if "pack" in sent else True
    assert gree.power is True
    assert gree.mode == 4


@pytest.mark.asyncio
async def test_set_desired_temp(mocker):
    device, testhash, gree = await setup_device(mocker)

    # no status answer yet: the unit of the device is unknown
    ret = await device.Set(testhash, ["testac", "desiredTemp", "22"], {})
    assert "not known yet" in ret

    gree.packet_received(
        state_packet(
            Pow=1, Mod=1, SetTem=20, TemRec=0, TemUn=0, WdSpd=0, SwingLfRig=0, SwUpDn=0
        ),
        ("192.0.2.10", 7000),
    )
    await asyncio.sleep(0.2)
    assert not await device.Set(testhash, ["testac", "desiredTemp", "22"], {})
    await asyncio.sleep(0.2)
    assert gree.target_temperature == 22


@pytest.mark.asyncio
async def test_set_while_not_found(mocker):
    # sets crashed with AttributeError while the device was not found
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("gree_climate")
    from fhempy.lib.gree_climate.gree_climate import gree_climate

    testhash = {"NAME": "testac", "FHEMPYTYPE": "gree_climate"}
    device = gree_climate(logging.getLogger(__name__))
    mocker.patch.object(device, "scan_devices", AsyncMock(return_value=None))
    mocker.patch.object(device, "update_loop", AsyncMock())
    await device.Define(testhash, ["testac", "fhempy", "gree_climate", "testac"], {})

    for cmd in (["on"], ["mode", "Cool"], ["desiredTemp", "22"]):
        ret = await device.Set(testhash, ["testac"] + cmd, {})
        assert "Air conditioner not found yet" in ret
    assert "on:noArg" in await device.Set(testhash, ["testac", "?"], {})
