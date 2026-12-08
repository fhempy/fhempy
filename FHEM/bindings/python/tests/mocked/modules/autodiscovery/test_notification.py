import logging

import pytest

from fhempy.lib.core import notify


@pytest.mark.asyncio
async def test_found_devices_in_notification_center(mocker):
    from fhempy.lib.pkg_installer import check_and_install_dependencies

    await check_and_install_dependencies("autodiscovery")
    from fhempy.lib.autodiscovery.autodiscovery import autodiscovery

    device = autodiscovery(logging.getLogger(__name__))
    device.hash = {"NAME": "fhempy_discovery"}
    other = autodiscovery(logging.getLogger(__name__))
    other.hash = {"NAME": "second"}
    device.engine = other.engine = mocker.MagicMock()
    device.engine.frontends = [device, other]
    found = [
        {"id": "cast:1", "title": "Living room speaker", "first_seen": 1},
        {"id": "ble:2", "title": "Bluetooth tag", "first_seen": 2},
    ]
    device.engine.open_candidates.side_effect = lambda: list(found)
    sent = []

    async def listener(command):
        sent.append(command)

    notify.register(listener)
    try:
        from fhempy.lib.notifications.notifications import decode

        await device.update_notification()
        name, _, data = sent[-1].partition(" ")
        item = decode(data)
        assert name == "publish" and item["key"] == "fhempy_discovery:found"
        assert item["title"]["DE"] == "2 neue Geräte gefunden"
        assert item["message"] == "Living room speaker, Bluetooth tag"
        assert item["actions"][0]["url"] == "?detail=fhempy_discovery#found"
        revision = item["revision"]

        # only one autodiscovery device publishes
        await other.update_notification()
        assert len(sent) == 1

        # a device which is gone again is no news: same revision
        found.pop()
        await device.update_notification()
        item = decode(sent[-1].partition(" ")[2])
        assert item["revision"] == revision
        assert item["title"]["EN"] == "1 new device found"

        # a new one is
        found.append({"id": "cast:3", "title": "Kitchen", "first_seen": 3})
        await device.update_notification()
        assert decode(sent[-1].partition(" ")[2])["revision"] != revision

        found.clear()
        await device.update_notification()
        assert sent[-1].startswith("withdraw ")
    finally:
        notify.unregister(listener)
