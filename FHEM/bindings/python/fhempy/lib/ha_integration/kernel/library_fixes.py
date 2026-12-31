"""Works around errors in the libraries of single integrations"""

import functools
import logging

LOG = logging.getLogger("ha_host")

# country -> country calling code, where Roborock has customers
CALLING_CODES = {
    **{"AE": "971", "AR": "54", "AT": "43", "AU": "61", "BA": "387", "BE": "32"},
    **{"BG": "359", "BR": "55", "CA": "1", "CH": "41", "CL": "56", "CN": "86"},
    **{"CO": "57", "CY": "357", "CZ": "420", "DE": "49", "DK": "45", "EE": "372"},
    **{"EG": "20", "ES": "34", "FI": "358", "FR": "33", "GB": "44", "GR": "30"},
    **{"HK": "852", "HR": "385", "HU": "36", "ID": "62", "IE": "353", "IL": "972"},
    **{"IN": "91", "IS": "354", "IT": "39", "JP": "81", "KR": "82", "KZ": "7"},
    **{"LI": "423", "LT": "370", "LU": "352", "LV": "371", "MC": "377", "MD": "373"},
    **{"ME": "382", "MK": "389", "MT": "356", "MX": "52", "MY": "60", "NL": "31"},
    **{"NO": "47", "NZ": "64", "PH": "63", "PL": "48", "PT": "351", "RO": "40"},
    **{"RS": "381", "RU": "7", "SA": "966", "SE": "46", "SG": "65", "SI": "386"},
    **{"SK": "421", "TH": "66", "TR": "90", "TW": "886", "UA": "380", "US": "1"},
    **{"VN": "84", "ZA": "27"},
}


def complete_country(country, code, home):
    """(country, calling code) of an account which lacks one of them. home: the
    country of the house, for codes of several countries or if both are missing"""
    if not country:
        found = [name for name, number in CALLING_CODES.items() if number == str(code)]
        country = home if not code or home in found else next(iter(found), None)
    return country, code or CALLING_CODES.get(country)


def roborock(hass):
    """Some accounts have no country or calling code. The library then uses the old
    login, which Roborock refuses with "User agreement must be accepted
    again" (3006): only the new one sends the version of the agreement."""
    from roborock.web_api import RoborockApiClient

    original = RoborockApiClient._get_iot_login_info

    @functools.wraps(original)
    async def login_info(self):
        info = await original(self)
        if not info.country or not info.country_code:
            info.country, info.country_code = complete_country(
                info.country, info.country_code, hass.config.country
            )
        return info

    RoborockApiClient._get_iot_login_info = login_info


FIXES = {"roborock": roborock}
_done = set()


def apply(domain, hass):
    """Before the setup, the library is loaded"""
    if domain not in FIXES or domain in _done:
        return
    _done.add(domain)
    try:
        FIXES[domain](hass)
    except (ImportError, AttributeError) as err:
        # a newer library, probably without the error
        LOG.warning("%s was not corrected: %s", domain, err)
