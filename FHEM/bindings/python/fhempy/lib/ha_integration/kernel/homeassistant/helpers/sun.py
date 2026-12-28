"""Sunrise and sunset triggers, FHEM has its own (SUNRISE_EL)."""


def get_astral_event_next(hass, event, utc_point_in_time=None, offset=None):
    raise NotImplementedError("fhempy doesn't support sun events, use FHEM's")
