"""configuration.yaml: there is none, all integrations use config entries."""

from dataclasses import dataclass, field

YAML_CONFIG_FILE = "configuration.yaml"


@dataclass
class IntegrationConfigInfo:
    """Result of processing the YAML config of an integration."""

    config: dict | None
    exception_info_list: list = field(default_factory=list)


async def async_hass_config_yaml(hass):
    return {}


async def async_process_component_config(
    hass, config, integration, component=None, **kwargs
):
    if integration.domain == "zone":
        # only the home, from the location of FHEM
        config = {**config, "zone": []}
    return IntegrationConfigInfo(config)


async def async_process_component_and_handle_errors(
    hass, config, integration, raise_on_failure=False
):
    return config


def async_handle_component_errors(
    hass, integration_config_info, integration, raise_on_failure=False
):
    """There is no YAML which could be wrong."""


def async_log_schema_error(exc, domain, config, hass, link=None):
    """There is no YAML which could be wrong."""


def load_yaml_config_file(config_path, secrets=None):
    """known_devices.yaml of the old device trackers"""
    raise FileNotFoundError(config_path)


def async_drop_config_annotations(integration_config_info, integration):
    return integration_config_info.config


def config_per_platform(config, domain):
    """No platforms configured in YAML."""
    return iter(())


def extract_platform_integrations(config, domains):
    return {}


def extract_domain_configs(config, domain):
    return []


def config_without_domain(config, domain):
    return {key: value for key, value in config.items() if key != domain}
