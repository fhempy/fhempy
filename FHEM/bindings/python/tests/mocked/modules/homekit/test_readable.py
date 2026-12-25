import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

HAP = "-0000-1000-8000-0026BB765291"
INFO = "0000003E" + HAP
OUTLET = "00000047" + HAP
LOCK = "00000045" + HAP
COVERING = "0000008C" + HAP
THERMOSTAT = "0000004A" + HAP
CONTACT = "00000080" + HAP

NAME = "00000023" + HAP
ON = "00000025" + HAP
LOCK_CURRENT = "0000001D" + HAP
LOCK_TARGET = "0000001E" + HAP
POS_CURRENT = "0000006D" + HAP
POS_TARGET = "0000007C" + HAP
TEMP_CURRENT = "00000011" + HAP
TEMP_TARGET = "00000035" + HAP
HC_TARGET = "00000033" + HAP
CONTACT_STATE = "0000006A" + HAP
EVE_WATT = "E863F10D-079E-48FF-8F27-9C2605A29F52"


def _char(iid, ctype, fmt, value, perms=("pr", "pw", "ev"), **extra):
    char = {
        "iid": iid,
        "type": ctype,
        "format": fmt,
        "perms": list(perms),
        "value": value,
    }
    char.update(extra)
    return char


def _accessories(*services, aid=2, name="Power Strip"):
    from aiohomekit.model import Accessories

    info = {
        "iid": 1,
        "type": INFO,
        "characteristics": [_char(2, NAME, "string", name, perms=("pr",))],
    }
    return Accessories.from_list([{"aid": aid, "services": [info, *services]}])


def _outlet(iid, name, on):
    return {
        "iid": iid,
        "type": OUTLET,
        "characteristics": [
            _char(iid + 1, NAME, "string", name, perms=("pr",)),
            _char(iid + 2, ON, "bool", on),
        ],
    }


def _lock(iid):
    return {
        "iid": iid,
        "type": LOCK,
        "characteristics": [
            _char(iid + 1, LOCK_CURRENT, "uint8", 1, perms=("pr", "ev")),
            _char(iid + 2, LOCK_TARGET, "uint8", 1),
        ],
    }


async def _device(mocker, name, accessories, style=None, checked=True):
    from fhempy.lib import fhem_pythonbinding
    from fhempy.lib.homekit.homekit import homekit

    mock_fhem.readings.pop(name, None)
    mock_fhem.attributes.pop(name, None)
    if style:
        mock_fhem.attributes[name] = {"reading_style": style}
    if checked:
        mock_fhem.readings[name] = {".reading_style_checked": "1"}

    gw = homekit(logging.getLogger(__name__))
    gw.pairing = MagicMock()
    gw.pairing.pairing_data = {}
    gw.pairing.accessories = accessories
    gw.pairing.get_primary_name = AsyncMock(return_value="Bridge")
    gw.pairing.put_characteristics = AsyncMock(return_value={})
    gw.ready.set()
    mocker.patch.object(fhem_pythonbinding, "getFhemPyDeviceByName", return_value=gw)

    dev = homekit(logging.getLogger(__name__))
    testhash = {"NAME": name, "FHEMPYTYPE": "homekit"}
    mocker.patch.object(dev, "update_readings_from_homekit", AsyncMock())
    await dev.Define(testhash, [name, "fhempy", "homekit", "gw", "2"], {})
    for _ in range(20):
        await asyncio.sleep(0)
    await dev.update_readings()
    return dev, gw.pairing


async def _set(dev, *args):
    ret = await dev.Set(dev.hash, [dev.hash["NAME"], *args], {})
    for _ in range(10):
        await asyncio.sleep(0)
    return ret


@pytest.mark.asyncio
async def test_readable_names_values_and_commands(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("homekit")

    accessories = _accessories(
        _outlet(10, "Outlet 1", True),
        _outlet(20, "Outlet 2", False),
        _lock(30),
        {
            "iid": 40,
            "type": OUTLET,
            "characteristics": [
                _char(41, EVE_WATT, "float", 12.5, perms=("pr", "ev")),
            ],
        },
    )
    dev, pairing = await _device(mocker, "hkreadable", accessories, "readable")
    readings = mock_fhem.readings["hkreadable"]

    # the same characteristic in two services: service name in front
    assert readings["outlet_1_on"] == "on"
    assert readings["outlet_2_on"] == "off"
    assert "on" not in readings
    # enum values as text, vendor characteristics readable
    assert readings["lock_current_state"] == "locked"
    assert readings["power"] == 12.5
    assert readings["name"] == "Power Strip"
    # main function: first outlet
    assert readings["state"] == "on"

    # set commands of the service types, the first service gets the plain name
    for cmd in ("on", "off", "toggle", "outlet_2_on", "lock", "unlock"):
        assert cmd in dev.set_config, cmd
    assert "options" not in dev.set_config["on"]

    await _set(dev, "off")
    pairing.put_characteristics.assert_awaited_with([(2, 12, False)])
    assert mock_fhem.readings["hkreadable"]["state"] == "off"
    await _set(dev, "toggle")
    pairing.put_characteristics.assert_awaited_with([(2, 12, True)])
    await _set(dev, "unlock")
    pairing.put_characteristics.assert_awaited_with([(2, 32, 0)])
    # enum characteristics take the text
    await _set(dev, "lock_target_state", "locked")
    pairing.put_characteristics.assert_awaited_with([(2, 32, 1)])
    ret = await _set(dev, "lock_target_state", "open")
    assert "unlocked,locked" in ret

    attrs = mock_fhem.command_attr
    assert "hkreadable genericDeviceType outlet" in attrs
    assert "hkreadable alias Power Strip" in attrs
    assert "hkreadable webCmd on:off" in attrs


@pytest.mark.asyncio
async def test_existing_device_keeps_classic_readings(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("homekit")

    accessories = _accessories(_outlet(10, "Outlet 1", True), _lock(30))
    # device of an older fhempy: no attribute, no marker
    dev, pairing = await _device(mocker, "hkclassic", accessories, checked=False)
    readings = mock_fhem.readings["hkclassic"]

    assert "hkclassic reading_style classic" in mock_fhem.command_attr
    assert readings[".reading_style_checked"] == "1"
    assert readings["on"] is True
    assert readings["lock_current_state"] == 1
    assert readings["state"] == "ready"

    # set dev on on|off of older versions, set dev on/off/toggle too
    await _set(dev, "on", "off")
    pairing.put_characteristics.assert_awaited_with([(2, 12, False)])
    await _set(dev, "on")
    pairing.put_characteristics.assert_awaited_with([(2, 12, True)])
    await _set(dev, "off")
    pairing.put_characteristics.assert_awaited_with([(2, 12, False)])
    await _set(dev, "lock_target_state", "0")
    pairing.put_characteristics.assert_awaited_with([(2, 32, 0)])
    # classic devices don't get new attributes
    assert not any(a.startswith("hkclassic webCmd") for a in mock_fhem.command_attr)

    # switching the attribute renames the readings
    mock_fhem.attributes["hkclassic"] = {"reading_style": "readable"}
    await dev.Attr(
        {"NAME": "hkclassic"}, ["set", "hkclassic", "reading_style", "readable"], {}
    )
    assert mock_fhem.readings["hkclassic"]["lock_current_state"] == "locked"
    assert "options" not in dev.set_config["on"]


@pytest.mark.asyncio
async def test_cover_and_thermostat_commands(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("homekit")

    accessories = _accessories(
        {
            "iid": 10,
            "type": COVERING,
            "characteristics": [
                _char(11, POS_CURRENT, "uint8", 40, perms=("pr", "ev")),
                _char(12, POS_TARGET, "uint8", 40, minValue=0, maxValue=100),
            ],
        },
        {
            "iid": 20,
            "type": THERMOSTAT,
            "characteristics": [
                _char(21, TEMP_CURRENT, "float", 21.5, perms=("pr", "ev")),
                _char(
                    22, TEMP_TARGET, "float", 21, minValue=10, maxValue=30, minStep=0.5
                ),
                _char(23, HC_TARGET, "uint8", 1, **{"valid-values": [0, 1, 3]}),
            ],
        },
        name="Livingroom",
    )
    dev, pairing = await _device(mocker, "hkcover", accessories, "readable")
    readings = mock_fhem.readings["hkcover"]
    assert readings["state"] == "40 %"
    assert readings["target_heating_cooling_state"] == "heat"
    assert dev.set_config["target_heating_cooling_state"]["options"] == "off,heat,auto"

    await _set(dev, "open")
    pairing.put_characteristics.assert_awaited_with([(2, 12, 100)])
    await _set(dev, "close")
    pairing.put_characteristics.assert_awaited_with([(2, 12, 0)])
    # no hold characteristic: stop at the current position
    await _set(dev, "stop")
    pairing.put_characteristics.assert_awaited_with([(2, 12, 40)])
    await _set(dev, "desired-temp", "22.5")
    pairing.put_characteristics.assert_awaited_with([(2, 22, 22.5)])
    await _set(dev, "target_heating_cooling_state", "auto")
    pairing.put_characteristics.assert_awaited_with([(2, 23, 3)])
    assert "hkcover genericDeviceType blind" in mock_fhem.command_attr


@pytest.mark.asyncio
async def test_gateway_names_new_devices_after_accessory(mocker):
    import json

    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("homekit")
    from fhempy.lib.homekit.homekit import homekit

    pairing_data = {"AccessoryPairingID": "0E:45:82:43:53:A0", "AccessoryIP": "x"}
    mock_fhem.readings.pop("testhkgwnames", None)
    mock_fhem.attributes["testhkgwnames"] = {"pairing_data": json.dumps(pairing_data)}
    # a device with this name exists already
    mock_fhem.internals["hk_Kitchen_Lamp"] = {"NAME": "hk_Kitchen_Lamp"}
    accessories = _accessories(_outlet(10, "Lamp", True), aid=2, name="Kitchen Lamp")
    pairing = MagicMock()
    pairing.pairing_data = pairing_data
    pairing.connection.ensure_connection = AsyncMock()
    pairing.get_primary_name = AsyncMock(return_value="Bridge")
    pairing.list_accessories_and_characteristics = AsyncMock(
        return_value=accessories.serialize()
    )
    controller = MagicMock()
    controller.load_pairing.return_value = pairing
    mocker.patch.object(homekit, "get_controller", AsyncMock(return_value=controller))
    mock_fhem.command_define.clear()

    gw = homekit(logging.getLogger(__name__))
    testhash = {"NAME": "testhkgwnames", "FHEMPYTYPE": "homekit"}
    args = ["testhkgwnames", "fhempy", "homekit", "0E:45:82:43:53:A0", "123-45-678"]
    await gw.Define(testhash, args, {})
    await asyncio.wait_for(gw.ready.wait(), 5)

    assert mock_fhem.command_define == [
        "hk_Kitchen_Lamp_2 fhempy homekit testhkgwnames 2"
    ]
    assert "hk_Kitchen_Lamp_2 reading_style readable" in mock_fhem.command_attr
    mock_fhem.internals.pop("hk_Kitchen_Lamp", None)
    mock_fhem.attributes.pop("testhkgwnames", None)


@pytest.mark.asyncio
async def test_define_without_id_lists_devices_and_pairs(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("homekit")
    from aiohomekit.model.categories import Categories

    from fhempy.lib.homekit import homekit as homekit_module
    from fhempy.lib.homekit.homekit import homekit

    def discovery(hkid, name, paired):
        d = MagicMock()
        d.paired = paired
        d.description.id = hkid
        d.description.name = name
        d.description.model = "Eve Door"
        d.description.category = Categories.SENSOR
        return d

    found = [
        discovery("AA:BB:CC:DD:EE:01", "Eve Door 1", False),
        discovery("AA:BB:CC:DD:EE:02", "Paired Lamp", True),
    ]

    async def async_discover():
        for d in found:
            yield d

    controller = MagicMock()
    controller.async_discover = async_discover
    mocker.patch.object(homekit, "get_controller", AsyncMock(return_value=controller))
    mocker.patch.object(homekit, "start_ble", AsyncMock())
    mocker.patch.object(homekit_module, "DISCOVERY_INTERVAL", 0)
    setup = mocker.patch.object(homekit, "setup_gateway_device", AsyncMock())

    name = "testhkfind"
    mock_fhem.readings.pop(name, None)
    mock_fhem.attributes.pop(name, None)
    dev = homekit(logging.getLogger(__name__))
    testhash = {"NAME": name, "FHEMPYTYPE": "homekit"}
    await dev.Define(testhash, [name, "fhempy", "homekit"], {})
    for _ in range(10):
        await asyncio.sleep(0)

    readings = mock_fhem.readings[name]
    assert readings["found_devices"] == 1
    assert readings["found"] == "Eve Door 1 (Eve Door)"
    # only one device: chosen already
    assert readings["selected_device"] == "Eve_Door_1_AABBCCDDEE01"
    assert dev.set_config["device"]["options"] == "Eve_Door_1_AABBCCDDEE01"

    ret = await dev.Set(dev.hash, [name, "pair", "12345678"], {})
    assert ret == ""
    for _ in range(5):
        await asyncio.sleep(0)
    setup.assert_awaited_with("AA:BB:CC:DD:EE:01", "123-45-678")
    assert dev.hash["HOMEKIT_ID"] == "AA:BB:CC:DD:EE:01"
    await dev.Undefine(dev.hash)


@pytest.mark.asyncio
async def test_define_without_id_uses_pairing_data(mocker):
    import json

    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("homekit")
    from fhempy.lib.homekit.homekit import homekit

    name = "testhkpaired"
    pairing_data = {"AccessoryPairingID": "AA:BB:CC:DD:EE:03", "AccessoryIP": "x"}
    mock_fhem.attributes[name] = {"pairing_data": json.dumps(pairing_data)}
    setup = mocker.patch.object(homekit, "setup_gateway_device", AsyncMock())
    discover = mocker.patch.object(homekit, "discover_devices", AsyncMock())

    dev = homekit(logging.getLogger(__name__))
    testhash = {"NAME": name, "FHEMPYTYPE": "homekit"}
    await dev.Define(testhash, [name, "fhempy", "homekit"], {})
    await asyncio.sleep(0)
    setup.assert_awaited_once_with("AA:BB:CC:DD:EE:03", None)
    discover.assert_not_called()
    assert testhash["HOMEKIT_ID"] == "AA:BB:CC:DD:EE:03"
    mock_fhem.attributes.pop(name, None)
