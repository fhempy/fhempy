"""Which integration of Home Assistant belongs to a device in the network or nearby.

discovery.json (tools/ha_catalog.py) has what the integrations' manifests tell about
their devices. Only integrations which can run in fhempy are in it."""

import fnmatch
import functools
import json
import os
import re

FILE = os.path.join(os.path.dirname(__file__), "discovery.json")
HOMEKIT_TYPES = ("_hap._tcp.local.", "_hap._udp.local.")


@functools.lru_cache(maxsize=2048)
def _pattern(text):
    return re.compile(fnmatch.translate(text))


def _fits(value, pattern):
    return _pattern(pattern).match(value) is not None


class Matchers:
    """The functions return the names of the integrations"""

    def __init__(self, path=FILE):
        with open(path, encoding="utf-8") as f:
            self._entries = json.load(f)
        # mDNS type -> [(integration, matcher)]
        self._zeroconf = {}
        for domain, matcher in self._all("zeroconf"):
            self._zeroconf.setdefault(matcher["type"], []).append((domain, matcher))
        self._ssdp = list(self._all("ssdp"))
        self._dhcp = list(self._all("dhcp"))
        self._bluetooth = list(self._all("bluetooth"))
        self._homekit = {model: domain for domain, model in self._all("homekit")}

    def _all(self, source):
        for domain, entry in self._entries.items():
            for matcher in entry.get(source, ()):
                yield domain, matcher

    def is_single(self, domain):
        """The integration can only be set up once"""
        return self._entries[domain].get("single", False)

    def mdns_types(self):
        return {*self._zeroconf, *HOMEKIT_TYPES}

    def zeroconf(self, service_type, name, properties):
        """name: with the type, e.g. wled-kitchen._http._tcp.local."""
        properties = {k: str(v or "").lower() for k, v in properties.items()}
        return _unique(
            domain
            for domain, matcher in self._zeroconf.get(service_type, ())
            if ("name" not in matcher or _fits(name.lower(), matcher["name"]))
            and all(
                key in properties and _fits(properties[key], pattern)
                for key, pattern in matcher.get("properties", {}).items()
            )
        )

    def homekit(self, service_type, properties):
        model = str(properties.get("md") or properties.get("MD") or "")
        if service_type not in HOMEKIT_TYPES or not model:
            return []
        for name in (model, model.split(" ")[0], model.split("-")[0]):
            if name in self._homekit:
                return [self._homekit[name]]
        return [d for m, d in self._homekit.items() if "*" in m and _fits(model, m)][:1]

    def ssdp(self, info):
        """info: headers (lower case) and the values of the description"""
        return _unique(
            domain
            for domain, matcher in self._ssdp
            if all(info.get(key) == value for key, value in matcher.items())
        )

    def dhcp(self, mac, hostname):
        """mac: 12 digits. Returns also the ones which only need the name"""
        mac, hostname = mac.upper(), hostname.lower()
        return _unique(
            domain
            for domain, matcher in self._dhcp
            if _fits(mac, matcher.get("macaddress", "*"))
            and _fits(hostname, matcher.get("hostname", "*"))
        )

    def bluetooth(self, name, uuids, service_data, manufacturer_data):
        """uuids, service_data: the numbers in lower case,
        manufacturer_data: {number: bytes}"""
        return _unique(
            domain
            for domain, matcher in self._bluetooth
            if _fits(name, matcher.get("local_name", "*"))
            and matcher.get("service_uuid") in (None, *uuids)
            and matcher.get("service_data_uuid") in (None, *service_data)
            and _manufacturer_fits(matcher, manufacturer_data)
        )


def _manufacturer_fits(matcher, manufacturer_data):
    if "manufacturer_id" not in matcher:
        return True
    data = manufacturer_data.get(matcher["manufacturer_id"])
    start = bytes(matcher.get("manufacturer_data_start", ()))
    return data is not None and bytes(data).startswith(start)


def _unique(domains):
    return list(dict.fromkeys(domains))
