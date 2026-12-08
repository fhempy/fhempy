import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.core import notify
from fhempy.lib.pkg_installer import check_and_install_dependencies


@pytest.mark.asyncio
async def test_expired_login_in_notification_center(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("ring")
    from fhempy.lib.ring.ring import ring

    device = ring(logging.getLogger(__name__))
    device.hash = {"NAME": "doorbell", "FHEMPYTYPE": "ring"}
    sent = []

    async def listener(command):
        sent.append(command.split(" ")[0])

    notify._pending.clear()
    notify.register(listener)
    try:
        await device.login_expired()
        assert mock_fhem.readings["doorbell"]["state"].startswith("Login expired")
        item = notify.pending()["doorbell:login"]
        assert item["level"] == "warning"
        assert item["actions"][0]["url"] == "?detail=doorbell"
        await notify.login_ok(device.hash)
        assert sent == ["publish", "withdraw"]
    finally:
        notify.unregister(listener)
