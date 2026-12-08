import asyncio

import pytest
import pytest_asyncio
from aiohttp import web

from fhempy.lib.pkg_installer import check_and_install_dependencies


@pytest_asyncio.fixture
async def gateway_module():
    # pyit600 is installed with the module, not with fhempy
    await check_and_install_dependencies("pyit600")
    from fhempy.lib.pyit600 import pyit600  # noqa: F401 - installs the compat
    from pyit600 import gateway

    return gateway


@pytest.mark.asyncio
async def test_timeout_works_with_and_without_async(gateway_module):
    timeout = gateway_module.async_timeout.timeout
    with timeout(1):
        await asyncio.sleep(0)
    with pytest.raises(asyncio.TimeoutError):
        with timeout(0.05):
            await asyncio.sleep(1)
    with pytest.raises(asyncio.TimeoutError):
        async with timeout(0.05):
            await asyncio.sleep(1)
    # a cancel from outside stays a cancel
    task = asyncio.create_task(_sleep_in_timeout(timeout))
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def _sleep_in_timeout(timeout):
    with timeout(5):
        await asyncio.sleep(1)


@pytest.mark.asyncio
async def test_gateway_request_times_out_instead_of_type_error(
    gateway_module, unused_tcp_port
):
    """async-timeout 5 broke every request of pyit600 0.5.1 with
    "'Timeout' object does not support the context manager protocol"."""

    gateways = []

    async def read(request):
        data = gateways[0]._encryptor.encrypt('{"status": "success", "id": []}')
        return web.Response(body=data)

    app = web.Application()
    app.router.add_post("/deviceid/read", read)
    app.router.add_post("/deviceid/slow", lambda r: asyncio.sleep(2))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", unused_tcp_port)
    await site.start()
    try:
        async with gateway_module.IT600Gateway(
            "001E5E0000000000",
            "127.0.0.1",
            port=unused_tcp_port,
            request_timeout=0.2,
        ) as gw:
            gateways.append(gw)
            # a normal request works inside the timeout
            assert await gw._make_encrypted_request("read", {}) == {
                "status": "success",
                "id": [],
            }
            # a gateway that doesn't answer times out
            with pytest.raises(Exception) as err:
                await gw._make_encrypted_request("slow", {})
        assert isinstance(err.value.__cause__, asyncio.TimeoutError)
    finally:
        await runner.cleanup()
