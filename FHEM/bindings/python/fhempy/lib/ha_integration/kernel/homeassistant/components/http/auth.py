"""Signed links to Home Assistant's web server, which doesn't exist here."""


def async_sign_path(hass, path, expiration, **kwargs):
    return path
