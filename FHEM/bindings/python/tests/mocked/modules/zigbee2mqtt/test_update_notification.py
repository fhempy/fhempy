import json
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.core import notify
from fhempy.lib.pkg_installer import check_and_install_dependencies

RELEASE = {
    "tag_name": "2.7.0",
    "body": "## New devices\r\n- **54** new devices\r\n" + "x" * 6000,
    "html_url": "https://github.com/Koenkk/zigbee2mqtt/releases/tag/2.7.0",
}


async def create_device(mocker, tmp_path, installed="2.6.3"):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("zigbee2mqtt")
    from fhempy.lib.zigbee2mqtt import zigbee2mqtt as z2m_module

    mock_fhem.readings.pop("z2m", None)
    device = z2m_module.zigbee2mqtt(logging.getLogger(__name__))
    device.hash = {"NAME": "z2m", "FHEMPYTYPE": "zigbee2mqtt"}
    folder = tmp_path / ".fhempy/zigbee2mqtt"
    folder.mkdir(parents=True)
    (folder / "package.json").write_text(json.dumps({"version": installed}))
    notify._pending.clear()
    published = []

    async def listener(command):
        published.append(command)

    notify.register(listener)
    return z2m_module, device, published, listener


def decode(command):
    from fhempy.lib.notifications.notifications import decode as notif_decode

    name, _, data = command.partition(" ")
    return name, notif_decode(data)


def test_versions_and_release_notes():
    from fhempy.lib.zigbee2mqtt import zigbee2mqtt as z2m_module

    assert z2m_module.newer("2.7.0", "2.6.3")
    assert z2m_module.newer("v2.10.0", "2.9.9")
    assert not z2m_module.newer("2.6.3", "2.6.3")
    assert not z2m_module.newer("", "2.6.3")
    notes = z2m_module.release_notes(RELEASE["body"])
    assert "\r" not in notes and len(notes) <= z2m_module.MAX_RELEASE_NOTES + 4


@pytest.mark.asyncio
async def test_new_version_publishes_notification(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    z2m_module, device, published, listener = await create_device(mocker, tmp_path)
    try:
        get = mocker.patch.object(
            z2m_module.utils,
            "http_get",
            mocker.AsyncMock(return_value=json.dumps(RELEASE).encode()),
        )
        assert await device.set_check_update(device.hash, {}) == ""
        assert get.call_args[0][0] == z2m_module.RELEASE_URL
        readings = mock_fhem.readings["z2m"]
        assert readings["update_available"] == "yes"
        assert readings["latest_version"] == "2.7.0"
        name, item = decode(published[-1])
        assert name == "publish"
        assert item["key"] == "z2m:update"
        assert item["title"]["DE"] == "Zigbee2MQTT 2.7.0 verfügbar"
        assert "2.6.3" in item["message"]["EN"]
        assert item["revision"] == "2.7.0"
        assert item["actions"][0]["cmd"] == "set z2m update"
        assert item["url"] == RELEASE["html_url"]
        assert item["details"].startswith("## New devices")

        # installed now: withdrawn
        (tmp_path / ".fhempy/zigbee2mqtt/package.json").write_text(
            json.dumps({"version": "2.7.0"})
        )
        await device.check_update()
        assert decode(published[-1]) == ("withdraw", {"key": "z2m:update"})
        assert mock_fhem.readings["z2m"]["update_available"] == "no"
    finally:
        notify.unregister(listener)


@pytest.mark.asyncio
async def test_check_without_network(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    z2m_module, device, published, listener = await create_device(mocker, tmp_path)
    try:
        mocker.patch.object(
            z2m_module.utils, "http_get", mocker.AsyncMock(side_effect=OSError("x"))
        )
        assert await device.set_check_update(device.hash, {})
        assert published == []
    finally:
        notify.unregister(listener)


@pytest.mark.asyncio
async def test_update_shows_progress_and_failure(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    z2m_module, device, published, listener = await create_device(mocker, tmp_path)
    try:
        mocker.patch.object(fhem, "ReadingsVal", mocker.AsyncMock(return_value="2.7.0"))
        mocker.patch.object(device, "_update_z2m", mocker.AsyncMock(return_value=False))
        await device.update_z2m()
        name, item = decode(published[-1])
        assert item["level"] == "error"
        assert item["actions"][0]["cmd"] == "set z2m update"

        published.clear()
        await device.notify_update_running()
        assert decode(published[-1])[1]["progress"] is True

        # success: checks again (new version installed -> withdrawn)
        mocker.patch.object(device, "_update_z2m", mocker.AsyncMock(return_value=True))
        check = mocker.patch.object(device, "check_update", mocker.AsyncMock())
        await device.update_z2m()
        check.assert_awaited_once()
    finally:
        notify.unregister(listener)
