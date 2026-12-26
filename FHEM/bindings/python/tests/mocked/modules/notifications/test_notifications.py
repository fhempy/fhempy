import asyncio
import json
import logging
import time

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.core import notify
from fhempy.lib.notifications import notifications as notifications_module
from fhempy.lib.notifications.notifications import decode, notifications

logger = logging.getLogger(__name__)


class FakeFhem:
    def __init__(self):
        self.commands = []
        self.js = []

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if "AttrVal('global', 'language'" in cmd:
            return "DE"
        return ""

    async def js_run(self, hash, js, detail=None):
        self.js.append(js)


async def setup(mocker, tmp_path, monkeypatch, attrs=None):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("notes", None)
    mock_fhem.attributes["notes"] = attrs or {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "FW_runJavascript", fake.js_run)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    notify._pending.clear()
    module = notifications(logger)
    hash = {"NAME": "notes", "FHEMPYTYPE": "notifications"}
    await module.Define(hash, ["notes", "fhempy", "notifications"], {})
    await module.start()
    return module, hash, fake


def z2m_item(version="2.7.0"):
    return notify.build(
        {"NAME": "z2m"},
        "update",
        {"DE": f"Zigbee2MQTT {version} verfügbar", "EN": f"Zigbee2MQTT {version}"},
        "Installiert: 2.6.3",
        details="## Fixes\n- one",
        url="https://example.org/release",
        revision=version,
        actions=[
            notify.action({"DE": "Aktualisieren", "EN": "Update"}, "set z2m update")
        ],
    )


@pytest.mark.asyncio
async def test_publish_dismiss_snooze(mocker, tmp_path, monkeypatch):
    module, hash, fake = await setup(mocker, tmp_path, monkeypatch)
    try:
        assert any(
            "FWEXT" in c and "notifications.js?dev=notes&lang=DE" in c
            for c in fake.commands
        )
        assert await module.set_publish(hash, {"data": notify.encode(z2m_item())}) == ""
        readings = mock_fhem.readings["notes"]
        assert readings["count"] == 1
        assert readings["state"] == "1 Benachrichtigung"
        assert readings["new"] == "z2m:update"
        assert "fhempyNotifications.changed" in fake.js[-1]

        data = json.loads(module.get_list(hash, {}))
        item = data["open"][0]
        assert item["title"] == "Zigbee2MQTT 2.7.0 verfügbar"
        assert item["actions"] == [{"label": "Aktualisieren", "url": ""}]

        # same again: no new event
        mock_fhem.readings["notes"]["new"] = "-"
        await module.set_publish(hash, {"data": json.dumps(z2m_item())})
        assert mock_fhem.readings["notes"]["new"] == "-"

        # dismissed until the next version
        assert await module.set_dismiss(hash, {"key": "z2m:update"}) == ""
        assert mock_fhem.readings["notes"]["count"] == 0
        await module.set_publish(hash, {"data": notify.encode(z2m_item())})
        assert mock_fhem.readings["notes"]["count"] == 0
        await module.set_publish(hash, {"data": notify.encode(z2m_item("2.8.0"))})
        assert mock_fhem.readings["notes"]["count"] == 1

        # snooze and wake up again
        assert await module.set_snooze(hash, {"key": "z2m:update", "time": "2d"})
        await module.set_snooze(hash, {"key": "z2m:update", "time": "1h"})
        assert mock_fhem.readings["notes"]["count"] == 0
        assert module._wake_task is not None
        data = json.loads(module.get_list(hash, {}))
        assert data["later"][0]["state"] == "snoozed"
        module.items["z2m:update"]["snoozed_until"] = int(time.time()) - 1
        await module.changed()
        assert mock_fhem.readings["notes"]["count"] == 1

        # stored on disk
        stored = json.loads(
            (tmp_path / ".fhempy" / "notifications" / "notes.json").read_text()
        )
        assert "z2m:update" in stored["items"]

        # withdraw by key
        await module.set_withdraw(hash, {"key": "z2m:update"})
        assert mock_fhem.readings["notes"]["count"] == 0
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_run_button_and_push(mocker, tmp_path, monkeypatch):
    module, hash, fake = await setup(
        mocker, tmp_path, monkeypatch, {"push": "phone", "push_level": "info"}
    )
    try:
        module._attr_push = "phone"
        await module.set_publish(hash, {"data": notify.encode(z2m_item())})
        push = [c for c in fake.commands if "phone message" in c]
        assert push and 'action="Aktualisieren:set notes run z2m:update 1"' in push[0]
        assert 'title="Zigbee2MQTT 2.7.0 verfügbar"' in push[0]

        assert await module.set_run(hash, {"key": "z2m:update", "button": "1"}) == ""
        assert any(
            "set z2m update" in c and "AnalyzeCommandChain" in c for c in fake.commands
        )
        assert (
            await module.set_run(hash, {"key": "z2m:update", "button": "5"})
            == "Unknown button"
        )
        assert await module.set_run(hash, {"key": "nope", "button": "1"})

        # warnings only: info is not sent
        module._attr_push_level = "warning"
        fake.commands.clear()
        await module.set_publish(hash, {"data": notify.encode(z2m_item("3.0.0"))})
        assert not [c for c in fake.commands if "phone message" in c]
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_notify_api_in_process(mocker, tmp_path, monkeypatch):
    module, hash, fake = await setup(mocker, tmp_path, monkeypatch)
    try:
        producer = {"NAME": "z2m"}
        await notify.publish(producer, "update", "Update", revision="1")
        await notify.publish(producer, "ota:lamp", "Firmware", level="warning")
        assert mock_fhem.readings["notes"]["count"] == 2
        assert mock_fhem.readings["notes"]["level"] == "warning"
        await notify.withdraw(producer, "update")
        assert list(module.items) == ["z2m:ota:lamp"]
        await notify.withdraw_all(producer)
        assert module.items == {}
        # deleting the device removes its notifications
        await notify.publish(producer, "update", "Update", revision="2")
        await module.handle_global("global", "global", "DELETED z2mother")
        assert "z2m:update" in module.items
        await module.handle_global("global", "global", "DELETED z2m")
        assert module.items == {}
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_pending_handed_over_and_fhem_fallback(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    notify._pending.clear()
    sent = []

    async def send(hash, cmd):
        sent.append(cmd)
        return ""

    mocker.patch.object(fhem, "sendCommandHash", send)
    # no notification device in this process: through FHEM
    await notify.publish({"NAME": "z2m"}, "update", "Update", revision="1")
    await notify.drained()
    assert "FHEMPYTYPE" in sent[0] and "publish " in sent[0]
    module, hash, fake = await setup_keep_pending(mocker, tmp_path, monkeypatch)
    try:
        assert "z2m:update" in module.items
    finally:
        await module.Undefine(hash)


async def setup_keep_pending(mocker, tmp_path, monkeypatch):
    pending = dict(notify._pending)
    result = await setup(mocker, tmp_path, monkeypatch)
    module = result[0]
    notify._pending.update(pending)
    await module.adopt_pending()
    return result


@pytest.mark.asyncio
async def test_login_helpers(mocker, tmp_path, monkeypatch):
    module, hash, fake = await setup(mocker, tmp_path, monkeypatch)
    try:
        cloud = {"NAME": "cloud"}
        await notify.login_failed(cloud, "Tuya", "set cloud login")
        item = module.items["cloud:login"]
        assert item["level"] == "warning"
        assert item["title"]["DE"] == "Anmeldung bei Tuya abgelaufen (cloud)"
        assert item["actions"][0]["cmd"] == "set cloud login"
        await notify.login_ok(cloud)
        assert "cloud:login" not in module.items
        withdraw = mocker.spy(module, "withdraw")
        await notify.login_ok(cloud)
        withdraw.assert_not_called()
        await notify.login_failed({"NAME": "car"}, "Volvo")
        assert module.items["car:login"]["actions"][0]["url"] == "?detail=car"
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
async def test_link_button(mocker, tmp_path, monkeypatch):
    module, hash, fake = await setup(mocker, tmp_path, monkeypatch)
    try:
        module._attr_push = "phone"
        await notify.publish(
            {"NAME": "disc"},
            "new",
            "2 new devices",
            actions=[notify.link("Set up", "?detail=disc#found")],
        )
        data = json.loads(module.get_list(hash, {}))
        assert data["open"][0]["actions"][0]["url"] == "?detail=disc#found"
        assert await module.set_run(hash, {"key": "disc:new", "button": "1"})
        push = [c for c in fake.commands if "phone message" in c][0]
        assert 'url="?detail=disc#found"' in push and "action=" not in push
    finally:
        await module.Undefine(hash)


def test_decode_and_validation():
    assert decode('{"a":1}') == {"a": 1}
    assert decode(notify.encode({"a": "ü"})) == {"a": "ü"}
    with pytest.raises(ValueError):
        decode("no json!")
    with pytest.raises(ValueError):
        notifications_module.clean_item({"key": "a b", "title": "x"}, 0)
    with pytest.raises(ValueError):
        notifications_module.clean_item(
            {"key": "a", "title": "x", "url": "javascript:1"}, 0
        )
    with pytest.raises(ValueError):
        notifications_module.clean_item({"key": "a", "title": "x", "level": "x"}, 0)
    item = notifications_module.clean_item(
        {"key": "a", "title": "x", "actions": [{"cmd": "set a on"}] * 5}, 0
    )
    assert len(item["actions"]) == 3


@pytest.mark.asyncio
async def test_no_fhem_round_trip_while_the_device_starts(
    mocker, tmp_path, monkeypatch
):
    """A module of the same process publishing while the notification device
    is still being defined must not send a set through FHEM: it blocked FHEM
    and failed with "Command not available" at startup."""
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    notify._pending.clear()
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "FW_runJavascript", fake.js_run)

    async def event_devices(hash, devices):
        # the device is in the middle of its Define: another module of this
        # process publishes now
        await notify.publish({"NAME": "z2m"}, "update", "Update", revision="1")
        await notify.withdraw({"NAME": "doc"}, "errors")
        return True

    mocker.patch.object(fhem, "setEventDevices", event_devices)
    mock_fhem.attributes["notes"] = {}
    module = notifications(logger)
    hash = {"NAME": "notes", "FHEMPYTYPE": "notifications"}
    await module.Define(hash, ["notes", "fhempy", "notifications"], {})
    try:
        await module.start()
        assert not [c for c in fake.commands if "FHEMPYTYPE" in c]
        assert "z2m:update" in module.items
    finally:
        await module.Undefine(hash)
    # deleted device: through FHEM again (e.g. to a device in a worker)
    fake.commands.clear()
    await notify.publish({"NAME": "z2m"}, "update", "Update", revision="2")
    await notify.drained()
    assert any("FHEMPYTYPE" in c for c in fake.commands)


@pytest.mark.asyncio
async def test_fhem_round_trip_waits_after_the_start(mocker, monkeypatch):
    """Right after the start a notification device of this process may still
    come: commands wait, and are dropped if it registers meanwhile."""
    notify._pending.clear()
    sent = []

    async def send(hash, cmd):
        sent.append(cmd)
        return ""

    mocker.patch.object(fhem, "sendCommandHash", send)
    monkeypatch.setattr(notify, "STARTUP_WAIT", 0.2)
    await notify.withdraw({"NAME": "core"}, "update")
    await asyncio.sleep(0.05)
    assert sent == []
    listener = mocker.AsyncMock()
    notify.register(listener)
    try:
        await notify.drained()
        assert sent == []
        assert notify.pending()["core:update"] is None
    finally:
        notify.unregister(listener)
    # later commands go out right away
    await notify.withdraw({"NAME": "core"}, "update")
    await notify.drained()
    assert len(sent) == 1


@pytest.mark.asyncio
async def test_resolved_removes_a_notification_from_before_a_restart(
    mocker, tmp_path, monkeypatch
):
    module, hash, fake = await setup(mocker, tmp_path, monkeypatch)
    producer = {"NAME": "vpn"}
    try:
        await notify.publish(producer, "down", "VPN down")
        await notify.publish(producer, "warning_1", "Storm")
        await notify.publish(producer, "warning_2", "Rain")
        # restart of fhempy: nothing known about what was published
        notify._pending.clear()
        await notify.resolved(producer, "down")
        assert "vpn:down" not in module.items
        # every further call is for free
        withdraw = mocker.spy(module, "withdraw")
        await notify.resolved(producer, "down")
        withdraw.assert_not_called()
        # keys which aren't known any more
        await notify.withdraw_others(producer, "warning_", ["warning_2"])
        assert list(module.items) == ["vpn:warning_2"]
    finally:
        await module.Undefine(hash)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "event, gone",
    [
        ("RENAMED z2m zigbee", True),
        ("ATTR z2m disable 1", True),
        ("ATTR z2m disable 0", False),
        ("ATTR z2m room Zigbee", False),
        ("MODIFIED z2m", False),
    ],
)
async def test_renamed_and_disabled_devices(mocker, tmp_path, monkeypatch, event, gone):
    module, hash, fake = await setup(mocker, tmp_path, monkeypatch)
    try:
        await notify.publish({"NAME": "z2m"}, "update", "Update", revision="1")
        await module.handle_global("global", "global", event)
        assert ("z2m:update" not in module.items) == gone
        assert (notify.pending()["z2m:update"] is None) == gone
    finally:
        await module.Undefine(hash)
