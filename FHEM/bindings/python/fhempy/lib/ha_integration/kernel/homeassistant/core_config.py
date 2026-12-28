"""Settings of the house: hass.config."""

import enum
import functools
import os
from urllib.parse import urlparse

import yarl

from .const import BASE_PLATFORMS, DEFAULT_RADIUS, UnitOfLength, __version__
from .util import dt as dt_util, location
from .util.hass_dict import HassKey
from .util.unit_system import METRIC_SYSTEM

CONF_CREDENTIAL = "credential"
CONF_ICE_SERVERS = "ice_servers"
DATA_CUSTOMIZE = HassKey("hass_customize")


def validate_stun_or_turn_url(value):
    url = str(value)
    if urlparse(url).scheme not in ("stun", "stuns", "turn", "turns"):
        raise ValueError("invalid url")
    return url


class ConfigSource(enum.StrEnum):
    """Source of core configuration."""

    DEFAULT = "default"
    DISCOVERED = "discovered"
    STORAGE = "storage"
    YAML = "yaml"


class _ComponentSet(set):
    """Set of loaded components, platforms as "light" and "wled.light"."""

    def __init__(self, top_level_components, all_components):
        super().__init__()
        self._top_level_components = top_level_components
        self._all_components = all_components

    def add(self, value):
        if "." not in value:
            self._top_level_components.add(value)
            self._all_components.add(value)
        else:
            platform, _, domain = value.partition(".")
            if domain in BASE_PLATFORMS:
                self._all_components.add(platform)
        super().add(value)

    def remove(self, value):
        if "." in value:
            raise ValueError("_ComponentSet does not support removing sub-components")
        self._top_level_components.remove(value)
        super().remove(value)

    def discard(self, value):
        raise NotImplementedError("_ComponentSet does not support discard, use remove")


class Config:
    """hass.config, the values come from FHEM's global device (see host.py)."""

    def __init__(self, hass, config_dir):
        self.hass = hass
        self.latitude = 0
        self.longitude = 0
        self.elevation = 0
        self.radius = DEFAULT_RADIUS
        self.debug = False
        self.location_name = "FHEM"
        self.time_zone = "UTC"
        self.units = METRIC_SYSTEM
        self.internal_url = None
        self.external_url = None
        self.currency = "EUR"
        self.country = None
        self.language = "en"
        self.config_source = ConfigSource.DEFAULT
        self.skip_pip = True
        self.skip_pip_packages = []
        self.top_level_components = set()
        self.all_components = set()
        self.components = _ComponentSet(self.top_level_components, self.all_components)
        self.api = None
        self.config_dir = config_dir
        self.allowlist_external_dirs = set()
        self.allowlist_external_urls = set()
        self.media_dirs = {}
        self.recovery_mode = False
        self.legacy_templates = False
        self.safe_mode = False

    @functools.cached_property
    def webrtc(self):
        """Only cameras need it, the library comes with them"""
        from webrtc_models import RTCConfiguration

        return RTCConfiguration()

    def async_initialize(self):
        """Nothing to load."""

    def distance(self, lat, lon):
        return self.units.length(
            location.distance(self.latitude, self.longitude, lat, lon),
            UnitOfLength.METERS,
        )

    def path(self, *path):
        return os.path.join(self.config_dir, *path)

    def cache_path(self, *path):
        return self.path(".cache", *path)

    def is_allowed_external_url(self, url):
        parsed_url = f"{yarl.URL(url)!s}/"
        return any(
            parsed_url.startswith(allowed) for allowed in self.allowlist_external_urls
        )

    def is_allowed_path(self, path):
        """No directory is released for access from outside."""
        return False

    def as_dict(self):
        return {
            "components": list(self.components),
            "config_dir": self.config_dir,
            "country": self.country,
            "currency": self.currency,
            "elevation": self.elevation,
            "language": self.language,
            "latitude": self.latitude,
            "location_name": self.location_name,
            "longitude": self.longitude,
            "radius": self.radius,
            "time_zone": self.time_zone,
            "unit_system": self.units.as_dict(),
            "version": __version__,
        }

    async def async_set_time_zone(self, time_zone_str):
        time_zone = await dt_util.async_get_time_zone(time_zone_str)
        if time_zone is None:
            raise ValueError(f"Received invalid time zone {time_zone_str}")
        self.time_zone = time_zone_str
        dt_util.set_default_time_zone(time_zone)
