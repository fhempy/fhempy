"""Sunrise and sunset triggers, FHEM has its own (SUNRISE_EL)."""


def get_astral_event_next(hass, event, utc_point_in_time=None, offset=None):
    raise NotImplementedError("fhempy doesn't support sun events, use FHEM's")


def get_astral_event_date(hass, event, date=None):
    raise NotImplementedError("fhempy doesn't support sun events, use FHEM's")


def is_up(hass, utc_point_in_time=None):
    """Only used for the symbol of the weather"""
    return True
