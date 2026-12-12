import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies


@pytest.mark.asyncio
async def test_expired_login_asks_for_relogin(mocker, caplog):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_smartlife")
    from tuya_sharing.exceptions import ApiRequestException

    from fhempy.lib.tuya_smartlife import tuya_smartlife_setup as tss

    mock_fhem.readings.pop("testsmartlife", None)
    fhemdev = mocker.Mock()
    fhemdev.usercode = "123"
    fhemdev.hash = {"NAME": "testsmartlife"}
    setup = tss.tuya_smartlife_setup(logging.getLogger(__name__), fhemdev)
    setup.terminal_id = "t"
    setup.endpoint = "https://example.invalid"
    setup.token_info = {}
    manager = mocker.patch.object(tss, "Manager")
    manager.return_value.update_device_cache.side_effect = ApiRequestException(
        error_code=-9999999, error_message="sign invalid"
    )

    from fhempy.lib.core import notify

    notify._pending.clear()
    listener = mocker.AsyncMock()
    notify.register(listener)
    try:
        await setup.connect_to_smartlife()
    finally:
        notify.unregister(listener)

    assert not setup.ready
    assert "relogin" in mock_fhem.readings["testsmartlife"]["state"]
    assert not [r for r in caplog.records if r.exc_info]
    # the notification center shows it with a button to the device page
    item = notify.pending()["testsmartlife:login"]
    assert item["level"] == "warning"
    assert item["actions"][0]["url"] == "?detail=testsmartlife"


def _qr_setup(mocker, tss):
    mock_fhem.readings.pop("testsmartlife", None)
    mocker.patch("fhempy.lib.fhem.CommandDeleteAttr", mocker.AsyncMock())
    mocker.patch.object(tss, "QR_POLL_INTERVAL", 0)
    fhemdev = mocker.Mock()
    fhemdev.usercode = "123"
    fhemdev.hash = {"NAME": "testsmartlife"}
    setup = tss.tuya_smartlife_setup(logging.getLogger(__name__), fhemdev)
    setup.login_control = mocker.Mock()
    setup.login_control.qr_code.return_value = {
        "success": True,
        "result": {"qrcode": "abc"},
    }
    return setup, fhemdev


@pytest.mark.asyncio
async def test_qr_scan_connects_automatically(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_smartlife")
    from fhempy.lib.tuya_smartlife import tuya_smartlife_setup as tss

    setup, fhemdev = _qr_setup(mocker, tss)
    shown = []

    def login_result(token, client_id, usercode):
        shown.append(mock_fhem.readings["testsmartlife"].get("login_qr_code", ""))
        if len(shown) < 3:
            # not scanned yet
            return False, {"success": False, "msg": "pending"}
        return True, {
            "t": 1,
            "uid": "u",
            "expire_time": 7200,
            "access_token": "a",
            "refresh_token": "r",
            "terminal_id": "term",
            "endpoint": "https://example.invalid",
        }

    setup.login_control.login_result.side_effect = login_result

    await setup.login()

    assert "<svg" in shown[0]
    readings = mock_fhem.readings["testsmartlife"]
    assert "login_qr_code" not in readings
    assert readings["terminal_id"] == "term"
    assert '"refresh_token": "r"' in readings["token_info"]
    assert readings["state"] == "login successful, connecting"
    fhemdev.create_async_task.assert_called_once()
    fhemdev.create_async_task.call_args.args[0].close()


@pytest.mark.asyncio
async def test_expired_qr_code_is_replaced(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_smartlife")
    from fhempy.lib.tuya_smartlife import tuya_smartlife_setup as tss

    setup, fhemdev = _qr_setup(mocker, tss)
    mocker.patch.object(tss, "QR_CODE_VALID", 0.01)
    mocker.patch.object(tss, "QR_MAX_CODES", 2)
    setup.login_control.login_result.return_value = (False, {"success": False})

    await setup.login()

    assert setup.login_control.qr_code.call_count == 2
    assert "relogin" in mock_fhem.readings["testsmartlife"]["state"]
    fhemdev.create_async_task.assert_not_called()


@pytest.mark.asyncio
async def test_wrong_user_code_is_shown(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_smartlife")
    from fhempy.lib.tuya_smartlife import tuya_smartlife_setup as tss

    setup, fhemdev = _qr_setup(mocker, tss)
    setup.login_control.qr_code.return_value = {
        "success": False,
        "msg": "user code invalid",
    }

    await setup.login()

    state = mock_fhem.readings["testsmartlife"]["state"]
    assert "user code invalid" in state
    assert "User Code" in state
    setup.login_control.login_result.assert_not_called()


@pytest.mark.asyncio
async def test_undefine_stops_cloud_mqtt(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_smartlife")
    from fhempy.lib.tuya_smartlife import tuya_smartlife_setup as tss

    mock_fhem.readings.pop("testsmartlife", None)
    fhemdev = mocker.Mock()
    fhemdev.hash = {"NAME": "testsmartlife"}
    setup = tss.tuya_smartlife_setup(logging.getLogger(__name__), fhemdev)
    setup.terminal_id = "t"
    setup.endpoint = "https://example.invalid"
    setup.token_info = {}
    mocker.patch.object(setup, "_init_devices", mocker.AsyncMock())
    manager = mocker.patch.object(tss, "Manager").return_value
    manager.mq = None
    manager.device_map = {}
    mq = mocker.Mock()

    def refresh_mq():
        manager.mq = mq

    manager.refresh_mq.side_effect = refresh_mq

    await setup.connect_to_smartlife()
    assert setup.ready
    mq.stop.assert_not_called()

    await setup.Undefine(fhemdev.hash)

    mq.stop.assert_called_once()
    assert not setup.ready
    # a second Undefine (shutdown after delete) does nothing
    await setup.Undefine(fhemdev.hash)
    mq.stop.assert_called_once()


@pytest.mark.asyncio
async def test_mqtt_started_after_delete_is_stopped(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_smartlife")
    from fhempy.lib.tuya_smartlife import tuya_smartlife_setup as tss

    fhemdev = mocker.Mock()
    fhemdev.hash = {"NAME": "testsmartlife"}
    setup = tss.tuya_smartlife_setup(logging.getLogger(__name__), fhemdev)
    setup.device_manager = manager = mocker.Mock()
    manager.mq = None
    mq = mocker.Mock()

    def refresh_mq():
        # Undefine arrives while the thread starts the MQTT connection
        setup._closed = True
        manager.mq = mq

    manager.refresh_mq.side_effect = refresh_mq

    setup._start_mq()

    mq.stop.assert_called_once()
    assert manager.mq is None


def _connected_setup(mocker, tss, device_map, name="testsmartlife"):
    mock_fhem.readings.pop(name, None)
    fhemdev = mocker.Mock()
    fhemdev.hash = {"NAME": name}
    setup = tss.tuya_smartlife_setup(logging.getLogger(__name__), fhemdev)
    setup.terminal_id = "t"
    setup.endpoint = "https://example.invalid"
    setup.token_info = {}
    mocker.patch.object(setup, "_init_devices", mocker.AsyncMock())
    manager = mocker.Mock()
    manager.mq = None
    manager.device_map = device_map
    mocker.patch.object(tss, "Manager", return_value=manager)
    return setup, manager


def _cloud_device(device_id):
    from types import SimpleNamespace

    return SimpleNamespace(id=device_id, name=device_id, set_up=False, status={})


@pytest.mark.asyncio
async def test_all_devices_subscribed_when_mqtt_starts(mocker):
    # issue 1307: devices which registered after the MQTT start never got
    # updates, it hit random devices after each restart
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_smartlife")
    from fhempy.lib.tuya_smartlife import tuya_smartlife_setup as tss

    devices = {i: _cloud_device(i) for i in ("a", "b", "c")}
    setup, manager = _connected_setup(mocker, tss, devices)
    subscribed = []

    def refresh_mq():
        subscribed.extend(d.id for d in devices.values() if d.set_up)
        manager.mq = mocker.Mock(device=[], client=None)

    manager.refresh_mq.side_effect = refresh_mq

    await setup.connect_to_smartlife()

    assert sorted(subscribed) == ["a", "b", "c"]


@pytest.mark.asyncio
async def test_device_registered_after_mqtt_start_is_subscribed(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_smartlife")
    from fhempy.lib.tuya_smartlife import tuya_smartlife_setup as tss

    known, late, offline = _cloud_device("a"), _cloud_device("b"), _cloud_device("c")
    fhemdev = mocker.Mock()
    fhemdev.hash = {"NAME": "testsmartlife"}
    setup = tss.tuya_smartlife_setup(logging.getLogger(__name__), fhemdev)
    setup.device_manager = manager = mocker.Mock()
    manager.device_map = {"a": known, "b": late, "c": offline}
    manager.mq = mq = mocker.Mock(device=[known], client=mocker.Mock())
    # like SharingMQ.subscribe_device
    mq.subscribe_device.side_effect = lambda dev_id, dev: mq.device.append(dev)

    setup.register_tuya_device(mocker.Mock(id="a"))
    mq.subscribe_device.assert_not_called()

    child = mocker.Mock(id="b")
    setup.register_tuya_device(child)
    setup.register_tuya_device(child)
    mq.subscribe_device.assert_called_once_with("b", late)
    assert setup.tuya_devices.count(child) == 1
    assert late.set_up

    # not connected yet: on_connect subscribes the device list
    mq.client = None
    setup.register_tuya_device(mocker.Mock(id="c"))
    assert offline in mq.device
    mq.subscribe_device.assert_called_once()

    # unknown ids are ignored
    setup.subscribe_device("x")


@pytest.mark.asyncio
async def test_devices_follow_a_new_setup_instance(mocker):
    # defmod/disable of the setup device creates a new instance, relogin a
    # new device manager: the FHEM devices must get updates again
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("tuya_smartlife")
    from fhempy.lib import fhem_pythonbinding as fpb
    from fhempy.lib.tuya_smartlife import tuya_smartlife_device as tsd
    from fhempy.lib.tuya_smartlife import tuya_smartlife_setup as tss

    old_setup = mocker.Mock()
    child_fhemdev = mocker.Mock()
    child_fhemdev.hash = {"NAME": "tuya_smartlife_a"}
    child = tsd.tuya_smartlife_device(logging.getLogger(__name__), child_fhemdev)
    child._t_setupdev = "testsmartlife"
    child._t_deviceid = "a"
    child.tuyaiot = old_setup
    child.device = _cloud_device("a")
    child.update = mocker.AsyncMock()
    child_fhemdev.device = child
    waiting = tsd.tuya_smartlife_device(logging.getLogger(__name__), mocker.Mock())
    waiting._t_setupdev = "testsmartlife"
    waiting._t_deviceid = "b"
    waiting.tuyaiot = None
    other = tsd.tuya_smartlife_device(logging.getLogger(__name__), mocker.Mock())
    other._t_setupdev = "othersetup"
    other._t_deviceid = "a"
    other.tuyaiot = old_setup
    other.device = None
    mocker.patch.dict(
        fpb.loadedModuleInstances,
        {
            "tuya_smartlife_a": child_fhemdev,
            "tuya_smartlife_b": mocker.Mock(device=waiting),
            "other": mocker.Mock(device=other),
            "plain": mocker.Mock(spec=[]),
        },
    )

    new_device = _cloud_device("a")
    setup, manager = _connected_setup(mocker, tss, {"a": new_device})
    manager.refresh_mq.side_effect = lambda: None

    await setup.connect_to_smartlife()

    old_setup.unregister_tuya_device.assert_called_once_with(child)
    assert child.tuyaiot is setup
    assert child.device is new_device
    assert setup.tuya_devices == [child]
    assert waiting.tuyaiot is None
    assert other.tuyaiot is old_setup
