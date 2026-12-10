import asyncio

import pytest

from fhempy.lib.pkg_installer import check_and_install_dependencies


async def make_client():
    await check_and_install_dependencies("nefit")
    from fhempy.lib.nefit.nefit_core import NefitCore

    client = NefitCore("123456789", "abcdefghijklmnop", "secret")
    sent = []
    client.xmppclient.send_raw = sent.append
    return client, sent


@pytest.mark.asyncio
async def test_get_sends_literal_carriage_returns():
    client, sent = await make_client()
    client.get("/ecus/rrc/uiStatus")
    assert len(sent) == 1
    assert 'to="rrcgateway_123456789@wa2-mz36-qrmzh6.bosch.de"' in sent[0]
    assert (
        "<body>GET /ecus/rrc/uiStatus HTTP/1.1&#13;\nUser-Agent: NefitEasy&#13;\n"
        "&#13;\n</body>"
    ) in sent[0]
    assert "&amp;" not in sent[0]


@pytest.mark.asyncio
async def test_put_value_is_encrypted():
    client, sent = await make_client()
    client.put_value("/heatingCircuits/hc1/usermode", "manual")
    body = sent[0].split("<body>")[1].split("</body>")[0]
    encrypted = body.split("\n")[-1]
    assert client.encryption.decrypt(encrypted) == '{"value":"manual"}'


@pytest.mark.asyncio
async def test_received_message_is_decrypted():
    client, _ = await make_client()
    received = []

    async def callback(data):
        received.append(data)

    client.message_callback = callback
    encrypted = client.encryption.encrypt('{"value":21.5}').decode()
    msg = client.xmppclient.make_message(
        mto=client.jid,
        mbody="HTTP/1.0 200 OK\nContent-Type: application/json\n" + encrypted,
        mtype="chat",
    )
    await client.raw_message_callback(msg, "message")
    assert received == [{"value": 21.5}]


@pytest.mark.asyncio
async def test_wrong_password_calls_failed_auth_handler():
    client, _ = await make_client()
    from fhempy.lib.nefit.nefit_core import NefitCore

    other = NefitCore("123456789", "abcdefghijklmnop", "other password")
    failed = []

    async def failed_auth(event):
        failed.append(event)

    client.failed_auth_handler = failed_auth
    msg = client.xmppclient.make_message(
        mto=client.jid,
        mbody="HTTP/1.0 200 OK\n" + other.encryption.encrypt('{"value":"x"}').decode(),
        mtype="chat",
    )
    await client.raw_message_callback(msg, "message")
    await asyncio.sleep(0)
    assert failed == ["auth_error_password"]
