"""HTTP sessions of the integrations.

Without the mDNS resolver of Home Assistant, which needs its zeroconf
component: names are resolved by the system.
"""

import socket
import sys
from ipaddress import ip_address
from types import MappingProxyType

import aiohttp
from aiohttp import hdrs
from homeassistant import config_entries
from homeassistant.const import EVENT_HOMEASSISTANT_CLOSE, __version__
from homeassistant.core import callback
from homeassistant.util import ssl as ssl_util
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.json import json_loads
from multidict import CIMultiDict
from yarl import URL

from .frame import warn_use
from .json import json_dumps

DATA_CONNECTOR = HassKey("aiohttp_connector")
DATA_CLIENTSESSION = HassKey("aiohttp_clientsession")

SERVER_SOFTWARE = (
    f"fhempy HomeAssistant/{__version__} "
    f"aiohttp/{aiohttp.__version__} Python/{sys.version_info[0]}.{sys.version_info[1]}"
)
WARN_CLOSE_MSG = "closes the Home Assistant aiohttp session"

MAXIMUM_CONNECTIONS = 4096
MAXIMUM_CONNECTIONS_PER_HOST = 100
# some servers send headers which are too long for aiohttp's default
MAXIMUM_HEADER_SIZE = 65536


class SSRFRedirectError(aiohttp.ClientError):
    """A server redirected to an address of this machine."""


async def _is_local(host, connector):
    if not host:
        return False
    name = host.strip().removesuffix(".")
    if name == "localhost" or name.endswith(".localhost"):
        return True
    try:
        addresses = [ip_address(name)]
    except ValueError:
        try:
            results = await connector.async_resolve_host(host)
        except (OSError, aiohttp.ClientError):
            return False
        addresses = [ip_address(result["host"]) for result in results]
    return any(ip.is_loopback or ip.is_unspecified for ip in addresses)


async def _no_redirect_to_localhost(request, handler):
    """Like Home Assistant: other hosts can't redirect to this machine."""
    resp = await handler(request)
    if not 300 <= resp.status < 400:
        return resp
    target = URL(resp.headers.get(hdrs.LOCATION, ""))
    connector = request.session.connector
    if (
        not target.is_absolute()
        or target.scheme not in connector.allowed_protocol_schema_set
        or await _is_local(request.url.host, connector)
    ):
        return resp
    if await _is_local(target.host, connector):
        resp.close()
        raise SSRFRedirectError(
            f"Redirect from {request.url.host} to {target.host} is not allowed"
        )
    return resp


class HassClientResponse(aiohttp.ClientResponse):
    """aiohttp.ClientResponse with a json method that uses json_loads by default."""

    async def json(self, *args, loads=json_loads, **kwargs):
        return await super().json(*args, loads=loads, **kwargs)


class HomeAssistantTCPConnector(aiohttp.TCPConnector):
    """Connector shared by all sessions with the same settings."""

    _cleanup_closed_period = 60.0

    async def async_resolve_host(self, host):
        return await self._resolve_host(host, 0)


@callback
def async_get_clientsession(
    hass,
    verify_ssl=True,
    family=socket.AF_UNSPEC,
    ssl_cipher=ssl_util.SSLCipherList.PYTHON_DEFAULT,
):
    """The shared session."""
    key = (verify_ssl, family, ssl_cipher)
    sessions = hass.data.setdefault(DATA_CLIENTSESSION, {})
    if key not in sessions:
        sessions[key] = session = _create_session(hass, *key)
        hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_CLOSE, callback(lambda event: session.detach())
        )
    return sessions[key]


@callback
def async_create_clientsession(
    hass,
    verify_ssl=True,
    auto_cleanup=True,
    family=socket.AF_UNSPEC,
    ssl_cipher=ssl_util.SSLCipherList.PYTHON_DEFAULT,
    **kwargs,
):
    """An own session, e.g. for cookies."""
    session = _create_session(hass, verify_ssl, family, ssl_cipher, **kwargs)
    if auto_cleanup:
        unsub = hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_CLOSE, callback(lambda event: session.detach())
        )
        if config_entry := config_entries.current_entry.get():
            config_entry.async_on_unload(unsub)
            config_entry.async_on_unload(session.detach)
    return session


def _create_session(hass, verify_ssl, family, ssl_cipher, **kwargs):
    kwargs.setdefault("max_line_size", MAXIMUM_HEADER_SIZE)
    kwargs.setdefault("max_field_size", MAXIMUM_HEADER_SIZE)
    session = aiohttp.ClientSession(
        connector=_get_connector(hass, verify_ssl, family, ssl_cipher),
        json_serialize=json_dumps,
        response_class=HassClientResponse,
        middlewares=(_no_redirect_to_localhost, *kwargs.pop("middlewares", ())),
        **kwargs,
    )
    headers = CIMultiDict(session.headers)
    headers[hdrs.USER_AGENT] = SERVER_SOFTWARE
    session._default_headers = MappingProxyType(headers)
    session.close = warn_use(session.close, WARN_CLOSE_MSG)
    return session


def _get_connector(hass, verify_ssl, family, ssl_cipher):
    key = (verify_ssl, family, ssl_cipher)
    connectors = hass.data.setdefault(DATA_CONNECTOR, {})
    if key not in connectors:
        context = (
            ssl_util.client_context if verify_ssl else ssl_util.client_context_no_verify
        )
        connectors[key] = connector = HomeAssistantTCPConnector(
            family=family,
            ssl=context(ssl_cipher, ssl_util.SSL_ALPN_HTTP11),
            limit=MAXIMUM_CONNECTIONS,
            limit_per_host=MAXIMUM_CONNECTIONS_PER_HOST,
        )

        async def close(event):
            await connector.close()

        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_CLOSE, close)
    return connectors[key]


async def async_aiohttp_proxy_web(hass, request, web_coro, **kwargs):
    """Passes a video on to a browser, there is no web server."""


async def async_aiohttp_proxy_stream(hass, request, stream, content_type, **kwargs):
    """Passes a video on to a browser, there is no web server."""
