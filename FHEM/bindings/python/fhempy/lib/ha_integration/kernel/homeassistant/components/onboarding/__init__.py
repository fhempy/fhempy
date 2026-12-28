"""First steps after the installation of Home Assistant."""


def async_is_onboarded(hass):
    """Integrations ask the user for a confirmation then."""
    return True


def async_is_user_onboarded(hass):
    return True


async def async_setup(hass, config):
    return True
