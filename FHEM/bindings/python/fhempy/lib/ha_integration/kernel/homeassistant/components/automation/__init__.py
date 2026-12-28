"""Automations are FHEM's job (notify, DOIF, ...)."""


def automations_with_entity(hass, entity_id):
    return []


async def async_setup(hass, config):
    return True
