"""utils.is_connection_error with libraries which are (partially) loaded."""

import sys
import types

from fhempy.lib import utils


def test_partially_imported_library_is_ignored(monkeypatch):
    # another thread imports aiohttp right now, ClientError doesn't exist yet
    monkeypatch.setitem(sys.modules, "aiohttp", types.ModuleType("aiohttp"))
    assert utils.is_connection_error(ValueError("x")) is False


def test_errors_of_loaded_libraries(monkeypatch):
    httpx = types.ModuleType("httpx")

    class TransportError(Exception):
        pass

    httpx.TransportError = TransportError
    monkeypatch.setitem(sys.modules, "httpx", httpx)
    assert utils.is_connection_error(TransportError()) is True
    assert utils.is_connection_error(TimeoutError()) is True
    assert utils.is_connection_error(KeyError("x")) is False
