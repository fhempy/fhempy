"""Usage statistics, fhempy never sends any."""

from dataclasses import dataclass, field


@dataclass
class AnalyticsInput:
    """Devices and entities of an integration."""

    device_ids: list = field(default_factory=list)
    entity_ids: list = field(default_factory=list)


@dataclass
class AnalyticsModifications:
    """What an integration wants to leave out."""

    remove: bool = False
    devices: dict | None = None
    entities: dict | None = None


async def async_setup(hass, config):
    return True
