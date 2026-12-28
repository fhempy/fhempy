import asyncio
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies

HUB_SERIAL = "11111111"
ZAPPI_SERIAL = "22222222"

ZAPPI_DATA = {
    "sno": int(ZAPPI_SERIAL),
    "fwv": "3560S3.142",
    "zmo": 3,
    "sta": 1,
    "pst": "A",
    "ectt1": "Grid",
    "ectp1": 100,
    "ectt2": "Generation",
    "ectp2": 200,
    "ectt3": "None",
    "ectp3": 0,
}


def mock_api(requests):
    async def get(self, url, data=None, oauth=False):
        requests.append(url)
        if url == "/cgi-jstatus-*":
            return [
                {"eddi": []},
                {"zappi": [ZAPPI_DATA]},
                {"harvi": []},
                {"asn": "s18.myenergi.net", "fwv": "3401S3.077"},
            ]
        if url == f"/cgi-jstatus-Z{ZAPPI_SERIAL}":
            return {"zappi": [ZAPPI_DATA]}
        # myenergi answers requests for unknown zappi serials without zappi key
        return {"status": "-14"}

    return get


async def define_device(mocker, serial, api_get):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("zappi")
    mocker.patch("pymyenergi.connection.Connection.get", api_get)
    from fhempy.lib.zappi.zappi import zappi

    mock_fhem.readings.pop("testzappi", None)
    testhash = {"NAME": "testzappi", "FHEMPYTYPE": "zappi"}
    device = zappi(logging.getLogger(__name__))
    # avoid starting the endless update loop
    mocker.patch.object(device, "update_zappi_data", mocker.AsyncMock())
    # run setup_connection in the test instead of a background task
    mocker.patch.object(device, "create_async_task", lambda coro: coro.close())
    await device.Define(
        testhash, ["testzappi", "fhempy", "zappi", serial, "apikey"], {}
    )
    await device.setup_connection()
    return device


@pytest.mark.asyncio
async def test_zappi_v1_with_external_hub(mocker):
    requests = []
    device = await define_device(mocker, HUB_SERIAL, mock_api(requests))

    assert device.zappi_box.serial_number == int(ZAPPI_SERIAL)
    assert f"/cgi-jstatus-Z{ZAPPI_SERIAL}" in requests
    assert f"/cgi-jstatus-Z{HUB_SERIAL}" not in requests
    assert mock_fhem.readings["testzappi"]["zappi_serial"] == int(ZAPPI_SERIAL)
    assert mock_fhem.readings["testzappi"]["state"] == "connected"


@pytest.mark.asyncio
async def test_zappi_v2_serial(mocker):
    requests = []
    device = await define_device(mocker, ZAPPI_SERIAL, mock_api(requests))

    assert device.zappi_box.serial_number == int(ZAPPI_SERIAL)
    assert mock_fhem.readings["testzappi"]["state"] == "connected"


@pytest.mark.asyncio
async def test_no_zappi_found(mocker):
    async def get(self, url, data=None, oauth=False):
        return [{"eddi": []}, {"asn": "s18.myenergi.net"}]

    device = await define_device(mocker, HUB_SERIAL, get)

    assert device.zappi_box is None
    assert mock_fhem.readings["testzappi"]["state"] == "no zappi found"


@pytest.mark.asyncio
async def test_set_without_zappi(mocker):
    # sets crashed with AttributeError while no zappi was connected
    async def get_without_zappi(self, url, data=None, oauth=False):
        return [{"zappi": []}]

    device = await define_device(mocker, HUB_SERIAL, get_without_zappi)
    testhash = device.hash

    assert device.zappi_box is None
    for cmd in (["charge_mode", "Eco"], ["green_energy_ratio", "50"]):
        ret = await device.Set(testhash, ["testzappi"] + cmd, {})
        assert "Not connected to the zappi yet" in ret


@pytest.mark.asyncio
async def test_set_request_failed(mocker):
    device = await define_device(mocker, ZAPPI_SERIAL, mock_api([]))
    mocker.patch.object(
        device.zappi_box,
        "set_charge_mode",
        mocker.AsyncMock(side_effect=TimeoutError()),
    )

    ret = await device.Set(device.hash, ["testzappi", "charge_mode", "Eco"], {})

    assert ret == "Request to myenergi failed: TimeoutError"


@pytest.mark.asyncio
async def test_certificates_loaded_once_outside_the_event_loop(mocker):
    """pymyenergi opens a new httpx client per request: each one loaded all
    CA certificates on the event loop (about a second on a Raspberry Pi)."""
    import threading

    import httpx

    await check_and_install_dependencies("zappi")
    from pymyenergi import connection as myenergi_connection

    from fhempy.lib.zappi import zappi as zappi_module

    mocker.patch.object(myenergi_connection, "httpx", httpx)
    threads = []
    original = httpx.create_ssl_context

    def create(*args, **kwargs):
        threads.append(threading.current_thread())
        return original(*args, **kwargs)

    mocker.patch.object(httpx, "create_ssl_context", create)
    await zappi_module.share_ssl_context()
    await zappi_module.share_ssl_context()
    assert len(threads) == 1 and threads[0] is not threading.main_thread()

    shared = myenergi_connection.httpx._ssl_context
    async with myenergi_connection.httpx.AsyncClient() as client:
        assert isinstance(client, httpx.AsyncClient)
        assert client._transport._pool._ssl_context is shared
    assert myenergi_connection.httpx.DigestAuth is httpx.DigestAuth


@pytest.mark.asyncio
async def test_update_writes_changes_and_energy_of_today(mocker):
    """energy_today was 0 all the time, nothing asked for the energy. All
    readings created an event every minute."""
    requests = []
    api = mock_api(requests)

    async def get(self, url, data=None, oauth=False):
        if url.startswith("/cgi-jdayhour-"):
            requests.append(url)
            # joules: 2 kWh from the grid, 1 kWh green
            return {f"U{ZAPPI_SERIAL}": [{"h1b": 7200000}, {"h1d": 3600000}]}
        return await api(self, url, data, oauth)

    device = await define_device(mocker, HUB_SERIAL, get)
    always = mocker.patch("fhempy.lib.fhem.readingsBulkUpdate")
    rounds = mocker.AsyncMock(side_effect=[None, None, asyncio.CancelledError])
    mocker.patch.object(device._errors, "wait", rounds)
    with pytest.raises(asyncio.CancelledError):
        await type(device).update_zappi_data(device)

    always.assert_not_called()
    readings = mock_fhem.readings["testzappi"]
    assert readings["energy_today"] == 3.0
    assert readings["green_energy_total"] == 1.0
    assert readings["power_ct1"] == 100
    # the energy isn't read each time
    assert sum(url.startswith("/cgi-jdayhour-") for url in requests) == 1
