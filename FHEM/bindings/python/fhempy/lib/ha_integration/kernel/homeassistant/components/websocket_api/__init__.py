"""Commands of Home Assistant's frontend, there is none."""

import probatio

from homeassistant.core import callback

from . import connection
from .connection import ActiveConnection

ERR_HOME_ASSISTANT_ERROR = "home_assistant_error"
ERR_INVALID_FORMAT = "invalid_format"
ERR_NOT_ALLOWED = "not_allowed"
ERR_NOT_FOUND = "not_found"
ERR_NOT_SUPPORTED = "not_supported"
ERR_UNKNOWN_COMMAND = "unknown_command"
ERR_UNKNOWN_ERROR = "unknown_error"

BASE_COMMAND_MESSAGE_SCHEMA = probatio.Schema({}, extra=probatio.ALLOW_EXTRA)

__all__ = ["ActiveConnection", "connection"]


@callback
def async_register_command(hass, command_or_handler, handler=None, schema=None):
    """Nobody can call it."""


def websocket_command(schema):
    return lambda func: func


def async_response(func):
    return func


def require_admin(func):
    return func


def error_message(iden, code, message, **kwargs):
    return {"id": iden, "success": False, "error": {"code": code, "message": message}}


def result_message(iden, result=None):
    return {"id": iden, "success": True, "result": result}


def event_message(iden, event):
    return {"id": iden, "event": event}


async def async_setup(hass, config):
    return True
