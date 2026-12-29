#!/usr/bin/env python3
"""Creates ha_integration's catalog.json: every integration of Home Assistant
which has a setup dialog, and if fhempy's kernel can run it. And discovery.json: how
the devices of those which can run are recognized in the network.

Needed for a new version of Home Assistant (HA_VERSION in installer.py):

    tools/ha_catalog.py <homeassistant wheel>

With names of integrations behind the wheel it only shows what they miss.

It has to run with Home Assistant's Python and the libraries of the kernel,
e.g. .fhempy/ha/venv/bin/python. Each integration is imported on the kernel. Its
libraries are not needed for this, missing ones are replaced by stand-ins.
"""

import collections
import importlib
import importlib.abc
import importlib.machinery
import json
import logging
import pathlib
import re
import sys
import tempfile
import types
import warnings
import zipfile

MODULE = (
    pathlib.Path(__file__).resolve().parents[1]
    / "FHEM/bindings/python/fhempy/lib/ha_integration"
)
KERNEL = MODULE / "kernel"
CATALOG = MODULE / "catalog.json"
DISCOVERY = MODULE / "discovery.json"
PREFIX = "homeassistant.components."

# needs.py also runs as a script, without the package of fhempy
sys.path.append(str(MODULE))
needs = importlib.import_module("needs")
sys.path.remove(str(MODULE))

# These integrations only receive Bluetooth advertisements, the kernel can't
# connect to devices. A few connect in addition, e.g. for the battery of some
# sensors, and work without it. A new version of Home Assistant may have more of
# them: look for "connectable": false in the manifest.
BLUETOOTH_RECEIVERS = {
    "aranet",
    "bluemaestro",
    "bthome",
    "chef_iq",
    "govee_ble",
    "ibeacon",
    "inkbird",
    "kegtron",
    "leaone",
    "moat",
    "mopeka",
    "private_ble_device",
    "qingping",
    "rapt_ble",
    "ruuvitag_ble",
    "sensirion_ble",
    "sensorpro",
    "sensorpush",
    "thermobeacon",
    "thermopro",
    "tilt_ble",
    "victron_ble",
    "xiaomi_ble",
}
# These get their events in another way, too. The web address of Home Assistant
# they prefer doesn't exist here, they notice it and go on.
WEB_OPTIONAL = {"motioneye", "onvif", "reolink"}
ALLOWED = {"bluetooth": BLUETOOTH_RECEIVERS, "web": WEB_OPTIONAL}
# their library is a photo album, not the recordings of the cameras
PHOTOS = {"synology_dsm"}
# How devices are recognized (manifest). usb, mqtt: not used by autodiscovery.
DISCOVERY_SOURCES = ("zeroconf", "ssdp", "dhcp", "homekit", "bluetooth")
# Also sent by many other devices. Home Assistant starts the integration to find out
# if it is the right one, fhempy would have to install it first.
VAGUE = {
    # every iPhone and Mac
    "apple_tv": (
        "_companion-link._tcp.local.",
        "_airport._tcp.local.",
        "_sleep-proxy._udp.local.",
        "_touch-able._tcp.local.",
        "_hscp._tcp.local.",
    ),
    # standard services of scales
    "bthome": (
        "0000181c-0000-1000-8000-00805f9b34fb",
        "0000181e-0000-1000-8000-00805f9b34fb",
    ),
    # every beacon of the neighbours
    "ibeacon": (76,),
    # used by devices without a number of their own
    "kegtron": (65535,),
    # everything of Xiaomi and Tuya, and all scales
    "xiaomi_ble": (
        "0000181b-0000-1000-8000-00805f9b34fb",
        "0000181d-0000-1000-8000-00805f9b34fb",
        "0000fd50-0000-1000-8000-00805f9b34fb",
        "0000fe95-0000-1000-8000-00805f9b34fb",
    ),
}


# --- stand-ins for libraries which are not installed ----------------------------


class StandInType(type):
    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        value = stand_in(name)
        setattr(cls, name, value)
        return value

    def __call__(cls, *args, **kwargs):
        if "_stand_in" in cls.__dict__:
            # a decorator returns what it decorates
            if len(args) == 1 and callable(args[0]) and not kwargs:
                return args[0]
            return type.__call__(cls)
        return type.__call__(cls, *args, **kwargs)

    def __iter__(cls):
        return iter(())

    def __len__(cls):
        return 0

    def __contains__(cls, item):
        return False

    def __getitem__(cls, key):
        return stand_in("Item")

    def __or__(cls, other):
        return object

    __ror__ = __or__


class StandIn(metaclass=StandInType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return stand_in(name)

    def __call__(self, *args, **kwargs):
        return args[0] if len(args) == 1 and callable(args[0]) else self

    def __iter__(self):
        return iter(())


def stand_in(name):
    if re.search("[A-Z].*(Err|Exc|Timeout|Fail|Unauth|Invalid|Denied|Expired)", name):
        return type(name, (Exception,), {})
    return StandInType(name, (StandIn,), {"_stand_in": True})


class StandInModule(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        value = stand_in(name)
        setattr(self, name, value)
        return value


class Libraries(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Asked last, for modules nobody else found"""

    def find_spec(self, name, path, target=None):
        top = name.split(".")[0]
        if top == "homeassistant" or top in sys.stdlib_module_names:
            return None
        return importlib.machinery.ModuleSpec(name, self, is_package=True)

    def create_module(self, spec):
        module = StandInModule(spec.name)
        module.__path__ = []
        return module

    def exec_module(self, module):
        """It is empty"""


# --- integrations ---------------------------------------------------------------


class Components(needs.Components):
    def __init__(self, root, platforms):
        super().__init__(self._read, platforms)
        self.root = root

    def _read(self, path):
        file = self.root / path
        return file.read_text("utf-8") if file.is_file() else None

    def reason(self, domain):
        """Why it can't run, None if it can"""
        manifest = self.manifest(domain)
        if manifest.get("integration_type") in needs.OTHER_TYPES:
            return "helper"
        platforms = [
            name
            for name in self.platforms
            if (self.root / domain / f"{name}.py").is_file()
        ]
        if not platforms:
            return "nothing"
        used, missing = self.needs(domain)
        parts = {*used, *self.dependencies(domain)}
        for part in sorted(parts & set(needs.BLOCKED)):
            if domain not in ALLOWED.get(needs.BLOCKED[part], ()):
                return needs.BLOCKED[part]
        if missing:
            logging.error("%s needs %s", domain, ", ".join(sorted(missing)))
            return "part"
        for name in ("", ".config_flow", *(f".{platform}" for platform in platforms)):
            try:
                importlib.import_module(PREFIX + domain + name)
            except ImportError as err:
                # a part of Home Assistant the kernel doesn't have
                if "homeassistant" in str(err):
                    logging.error("%s: %s", domain, err)
                    return "part"
            except Exception:  # noqa: BLE001
                # a stand-in was not good enough
                logging.debug("%s%s", domain, name, exc_info=True)
        return None

    def has_recordings(self, domain):
        """media.py lists and plays the recordings of its cameras"""
        folder = self.root / domain
        return domain not in PHOTOS and all(
            (folder / f"{n}.py").is_file() for n in ("camera", "media_source")
        )

    def entry(self, domain, tested):
        """for catalog.json"""
        info = {"title": self.manifest(domain)["name"]}
        if reason := self.reason(domain):
            return {**info, "blocked": reason}
        if used := self.needs(domain)[0]:
            info["needs"] = used
        recordings = self.has_recordings(domain)
        if recordings or self.uses_ffmpeg(domain):
            info["ffmpeg"] = True
        if recordings:
            info["recordings"] = True
        if domain in tested:
            info["tested"] = True
        return info


def discovery(domain, manifest):
    """for discovery.json, empty if its devices can't be found"""
    vague = VAGUE.get(domain, ())
    found = {}
    for source in DISCOVERY_SOURCES:
        matchers = manifest.get(source, [])
        if source == "homekit":
            matchers = matchers.get("models", []) if matchers else []
        else:
            matchers = [m if isinstance(m, dict) else {"type": m} for m in matchers]
            matchers = [
                {k: v for k, v in m.items() if k != "connectable"}
                for m in matchers
                # devices the integration knows already
                if "registered_devices" not in m and not set(vague) & _values(m)
            ]
        if matchers:
            found[source] = matchers
    if found and manifest.get("single_config_entry"):
        found["single"] = True
    return found


def _values(matcher):
    return {value for value in matcher.values() if isinstance(value, (str, int))}


def write_lines(path, entries):
    """JSON with a line for each integration"""
    lines = (
        f"  {json.dumps(d)}: {json.dumps(i, ensure_ascii=False)}"
        for d, i in entries.items()
    )
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n", "utf-8")


def write_discovery(components, catalog):
    found = {
        domain: discovery(domain, components.manifest(domain))
        for domain, info in catalog.items()
        if "blocked" not in info
    }
    found = {domain: matchers for domain, matchers in found.items() if matchers}
    write_lines(DISCOVERY, found)
    print(len(found), "can be found in the network")


def hide_yaml_integrations(components):
    """The kernel decides which parts exist, not the wheel"""
    for path in list(components.root.glob("*/manifest.json")):
        domain = path.parent.name
        if (
            not components.manifest(domain).get("config_flow")
            and domain not in components.available | needs.USED
        ):
            path.parent.rename(components.root / f"_{domain}")


def main(wheel, *domains):
    old = json.loads(CATALOG.read_text("utf-8"))
    tested = {domain for domain, info in old.items() if info.get("tested")}
    warnings.simplefilter("ignore")
    if not domains:
        logging.disable(logging.ERROR)
    platforms = re.findall(
        r'"(\w+)"',
        re.search(
            r"^ENTITY_PLATFORMS = \((.+?)^\)",
            (MODULE / "installer.py").read_text("utf-8"),
            re.MULTILINE | re.DOTALL,
        )[1],
    )
    with tempfile.TemporaryDirectory() as folder:
        with zipfile.ZipFile(wheel) as archive:
            archive.extractall(
                folder,
                [n for n in archive.namelist() if n.endswith((".py", ".json"))],
            )
        root = pathlib.Path(folder) / "homeassistant/components"
        components = Components(root, platforms)
        hide_yaml_integrations(components)
        sys.path[:0] = [str(KERNEL)]
        sys.path.append(folder)
        importlib.import_module("homeassistant.config_entries")
        sys.meta_path.append(Libraries())
        catalog = {}
        for path in sorted(root.glob("[a-z]*/manifest.json")):
            domain = path.parent.name
            if (
                components.manifest(domain).get("config_flow")
                and domain not in components.available
                and (not domains or domain in domains)
            ):
                catalog[domain] = components.entry(domain, tested)
        if domains:
            print(json.dumps(catalog, indent=2))
            return
        write_lines(CATALOG, catalog)
        write_discovery(components, catalog)
    count = collections.Counter(i.get("blocked", "ok") for i in catalog.values())
    print(len(catalog), dict(count))


if __name__ == "__main__":
    main(*sys.argv[1:])
