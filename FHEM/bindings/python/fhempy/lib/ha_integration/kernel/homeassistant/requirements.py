"""The libraries are installed by fhempy (installer.py) before the start."""

from .exceptions import HomeAssistantError
from .loader import async_get_integration


class RequirementsNotFound(HomeAssistantError):
    """Requirements of an integration are missing."""

    def __init__(self, domain, requirements):
        super().__init__(f"Requirements for {domain} not found: {requirements}.")
        self.domain = domain
        self.requirements = requirements


async def async_get_integration_with_requirements(hass, domain):
    return await async_get_integration(hass, domain)


async def async_process_requirements(hass, name, requirements, is_built_in=True):
    """Nothing to do."""


async def async_load_installed_versions(hass, requirements):
    """Nothing to do."""
