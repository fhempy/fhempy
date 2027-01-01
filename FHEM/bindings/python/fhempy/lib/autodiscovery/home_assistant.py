"""Suggests integrations of Home Assistant for the devices found (ha_integration).

The integrations' manifests tell how their devices are recognized: mDNS, HomeKit, SSDP
and Bluetooth come from the scans of the engine. "dhcp" (MAC and name of a computer)
comes from the neighbour table and the DNS of the router, once an hour.

Modules of fhempy go first: the integration is only an alternative if fhempy found the
same device (address) for one of them, or a device in FHEM has the address already.

The integration itself decides if it needs a device once it is installed: it knows its
own devices, and learns their new address this way.
"""

import asyncio
import functools
import json
import logging
import os
import time
from urllib.parse import urlsplit, urlunsplit

from async_upnp_client.description_cache import DescriptionCache

from .. import fhem, utils
from ..arp_presence.arp_presence import Host
from ..core.ssdp import ssdp
from ..ha_integration import found, installer
from ..ha_integration.matchers import Matchers
from . import network
from .catalog import DEFAULT_MIN_RSSI, device_name

MODULE = "ha_integration"
# The searches need some time to find everything. Waiting shows it all at once, and
# modules of fhempy were found by then.
SETTLE_TIME = 45
NETWORK_INTERVAL = 3600
# time for the answers to the packets of network.probe
PROBE_WAIT = 3
HOSTNAME_TIMEOUT = 5
PARALLEL_HOSTNAMES = 5
# an integration starts, or is installed for the first time
START_WAIT = 300
START_CHECK = 2
MAX_ADVERTISEMENTS = 5000
# look at a Bluetooth device again after (s), it is still there then
ADVERTISEMENT_INTERVAL = 600

# These find a function many different devices have. The integration isn't the same
# except the ones named here.
FUNCTIONS = {
    "dlna_dmr": ("dlna_dmr",),
    "googlecast": ("cast",),
    "spotify": (),
}
# The same for integrations: only an alternative if there is a better one
GENERAL = ("dlna_dmr", "ipp", "upnp")
# modules without a search of their own -> what fills their installer
OWN_MODULES = {
    "prusalink": lambda ip: {0: urlunsplit(("http", ip, "", "", ""))},
    "ring": lambda ip: {},
}
# devices in FHEM which only have the address of another one
NO_DEVICES = (
    "BindingsIo|DOIF|FHEMWEB|MQTT2_CLIENT|MQTT2_SERVER|PRESENCE2?|THRESHOLD|allowed|"
    "arp_presence|at|autodiscovery|ble_presence|bt_presence|dummy|ha_integration|"
    "notify|readingsGroup|sequence|structure|telnet|watchdog|weblink"
)

logger = logging.getLogger(__name__)


class NotSuitable(Exception):
    """The integration says that the device isn't one of its devices"""


def hub_cmd(domain):
    """Perl code which returns the FHEM device of the integration or one of its
    devices, both have the setup dialog on their page. '' if there is none"""
    pattern = fhem.perlString(rf"(^|\s){MODULE}\s+{domain}(\s+[^\s/]+)?\s*$")
    return (
        f"my $p = {pattern};; my @d = sort "
        "{ length($main::defs{$a}{DEF}) <=> length($main::defs{$b}{DEF}) || $a cmp $b }"
        " grep { "
        f"($main::defs{{$_}}{{FHEMPYTYPE}} // '') eq '{MODULE}' && "
        "($main::defs{$_}{DEF} // '') =~ m/$p/ } keys %main::defs;; "
        "$d[0] // ''"
    )


def users_cmd(addresses):
    """Perl code which returns a line "<address> <device>" for each device in FHEM
    with one of the addresses in its definition"""
    values = ", ".join(fhem.perlString(a.lower()) for a in addresses)
    return (
        f"my @v = ({values});; my @r;; "
        "foreach my $d (sort keys %main::defs) { "
        "my $h = $main::defs{$d};; "
        "my $t = $h->{FHEMPYTYPE} // $h->{TYPE} // '';; "
        f"next if ($t =~ m/^({NO_DEVICES})$/);; "
        "my $def = ($h->{DEF} // '') =~ tr/A-Z/a-z/r;; "
        "foreach my $v (@v) { "
        'push(@r, "$v $d") if ($def =~ m/(?<![\\w.-])\\Q$v\\E(?![\\w.-])/);; '
        '} } join("\\n", @r)'
    )


def plain_mac(mac):
    return mac.replace(":", "").lower()


class HomeAssistant:
    def __init__(self, engine):
        self.engine = engine
        self.matchers = None
        self.enabled = False
        self._tasks = set()
        self._settled = 0
        self._last_network = None
        self._descriptions = None
        # what was handled already
        self._services = {}
        self._seen = set()
        # what a Bluetooth device sends -> when it was handled
        self._advertisements = {}
        # ip -> MAC, (MAC, ip) -> name
        self._macs = {}
        self._hostnames = {}
        # id of a candidate the integration refused -> its address
        self._refused = {}
        # devices it couldn't reach: [arguments of _found]
        self._unreachable = []

    # --- start and stop ---

    async def start(self):
        if self.matchers is None:
            self.matchers = await utils.run_blocking(functools.partial(Matchers))
        self.enabled = True
        self._settled = time.monotonic() + SETTLE_TIME
        self._last_network = None
        ssdp.getInstance(self.engine.logger).add_header_listener(self.found_headers)

    def stop(self):
        self.enabled = False
        ssdp.getInstance(self.engine.logger).remove_header_listener(self.found_headers)
        for task in self._tasks:
            task.cancel()
        for known in (
            self._services,
            self._seen,
            self._advertisements,
            self._macs,
            self._refused,
            self._unreachable,
        ):
            known.clear()

    def mdns_types(self):
        return self.matchers.mdns_types() if self.enabled else set()

    def _run(self, coro):
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._finished)

    def _finished(self, task):
        self._tasks.discard(task)
        if not task.cancelled() and task.exception():
            logger.error("Failed to suggest an integration", exc_info=task.exception())

    # --- what the searches found ---

    def found_service(self, service_type, values):
        """mDNS, values: see mdns_values of the engine"""
        if not self.enabled or not values["ip"]:
            return
        name = f"{values['name']}.{service_type}"
        # the same service is reported again and again
        state = (values["ip"], values["port"], tuple(sorted(values["txt"].items())))
        if self._services.get(name) == state:
            return
        self._services[name] = state
        addresses = [values["ip"], *values["addresses"]]
        data = {
            "addresses": list(dict.fromkeys(a.split("%")[0] for a in addresses)),
            "port": values["port"],
            "hostname": f"{values['host']}.local.",
            "type": service_type,
            "name": name,
            "properties": values["txt"],
        }
        matches = [
            (domain, "zeroconf")
            for domain in self.matchers.zeroconf(service_type, name, values["txt"])
        ] + [
            (domain, "homekit")
            for domain in self.matchers.homekit(service_type, values["txt"])
        ]
        for domain, source in matches:
            self._run(
                self._found(
                    domain, source, data, values["name"], ip=values["ip"], unique=name
                )
            )

    def found_headers(self, headers):
        """SSDP, headers: lower case"""
        location = headers.get("location")
        if not self.enabled or not location or not headers.get("usn"):
            return
        key = (headers["usn"], location)
        if key not in self._seen:
            self._seen.add(key)
            self._run(self._found_ssdp(headers, location))

    async def _found_ssdp(self, headers, location):
        ip = urlsplit(location).hostname or ""
        if not ip or ":" in ip:
            return
        if self._descriptions is None:
            searcher = ssdp.getInstance(self.engine.logger)
            self._descriptions = DescriptionCache(searcher.requester)
        description = await self._descriptions.async_get_description_dict(location)
        upnp = {key: value for key, value in dict(description or {}).items() if value}
        for domain in self.matchers.ssdp({**headers, **upnp}):
            data = {"headers": headers, "upnp": upnp}
            title = str(upnp.get("friendlyName", ""))
            unique = headers["usn"].split("::")[0]
            await self._found(domain, "ssdp", data, title, ip=ip, unique=unique)

    def found_advertisement(self, device, advertisement):
        """Bluetooth, called for every advertisement"""
        if not self.enabled or (advertisement.rssi or 0) < DEFAULT_MIN_RSSI:
            return
        name = advertisement.local_name or device.name or ""
        manufacturer_data = advertisement.manufacturer_data or {}
        service_data = advertisement.service_data or {}
        # the values change, but not what the device is
        key = (
            device.address,
            name,
            tuple(service_data),
            tuple((k, bytes(v[:5])) for k, v in manufacturer_data.items()),
        )
        now = time.monotonic()
        last = self._advertisements.get(key)
        if last is not None and now - last < ADVERTISEMENT_INTERVAL:
            return
        if len(self._advertisements) > MAX_ADVERTISEMENTS:
            self._advertisements.clear()
        self._advertisements[key] = now
        for domain in self.matchers.bluetooth(
            name,
            [uuid.lower() for uuid in advertisement.service_uuids or ()],
            [uuid.lower() for uuid in service_data],
            manufacturer_data,
        ):
            address = device.address.upper()
            self._run(
                self._found(
                    domain, "bluetooth", {"address": address}, name, address=address
                )
            )

    async def search(self, now=False):
        """What nobody tells: runs with the search() of the modules"""
        if not self.enabled:
            return
        last = self._last_network
        if now or last is None or time.monotonic() - last > NETWORK_INTERVAL:
            self._last_network = time.monotonic()
            again, self._unreachable = self._unreachable, []
            for args in again:
                self._run(self._found(**args))
            await self._search_network()
        await self._find_users(self._candidates())

    async def _search_network(self):
        networks = await utils.run_blocking(functools.partial(network.local_networks))
        await utils.run_blocking(functools.partial(network.probe, networks))
        await asyncio.sleep(PROBE_WAIT)
        neighbours = await self._read_macs()
        limit = asyncio.Semaphore(PARALLEL_HOSTNAMES)
        await asyncio.gather(*(self._found_host(host, limit) for host in neighbours))

    async def _read_macs(self):
        """[{"ip", "mac"}] of the neighbour table"""
        try:
            table = await utils.run_blocking(functools.partial(Host.find_with_netlink))
        except OSError as err:
            logger.debug("No neighbour table: %s", err)
            return []
        neighbours = list(network.known_neighbours(table).values())
        self._macs.update({host["ip"]: host["mac"] for host in neighbours})
        return neighbours

    async def _found_host(self, host, limit):
        ip, mac = host["ip"], plain_mac(host["mac"])
        name = self._hostnames.get((mac, ip))
        if name is None:
            async with limit:
                try:
                    name = await asyncio.wait_for(
                        utils.run_blocking(functools.partial(network.hostname_of, ip)),
                        HOSTNAME_TIMEOUT,
                    )
                except asyncio.TimeoutError:
                    name = ""
            self._hostnames[mac, ip] = name
        data = {"ip": ip, "hostname": name.lower(), "macaddress": mac}
        for domain in self.matchers.dhcp(mac, name):
            # waits until the integration has started
            self._run(self._found(domain, "dhcp", data, name, ip=ip))

    # --- candidates ---

    def _candidates(self):
        return [c for c in self.engine.candidates.values() if c.get("ha")]

    async def _mac(self, ip):
        """The MAC stays the same if the router gives the device a new address, and is
        the same for everything a device announces"""
        if ip and ip not in self._macs:
            await utils.run_blocking(functools.partial(network.wake, ip))
            await asyncio.sleep(1)
            await self._read_macs()
        return self._macs.get(ip, "")

    async def _found(self, domain, source, data, title, ip="", address="", unique=""):
        args = {
            "domain": domain,
            "source": source,
            "data": data,
            "title": title,
            "ip": ip,
            "address": address,
            "unique": unique,
        }
        await asyncio.sleep(max(0, self._settled - time.monotonic()))
        mac = await self._mac(ip)
        if not self.enabled or not self.engine.running:
            return
        if self.matchers.is_single(domain):
            unique = domain
        else:
            unique = plain_mac(address or mac) or unique or ip
        number = f"{MODULE}:{domain}:{unique}"
        if self._refused.get(number) == (ip or address):
            return
        known = self.engine.candidates.get(number)
        if known is not None:
            await self._found_again(known, source, data, ip)
            return
        integration = installer.catalog()[domain]
        candidate = {
            "id": number,
            "module": MODULE,
            "ha": domain,
            "tested": bool(integration.get("tested")),
            "unique": unique,
            "title": title or integration["title"],
            "model": integration["title"],
            "kind": "Home Assistant",
            "name": device_name(integration["title"], domain),
            "ip": ip,
            "address": address,
            "mac": mac,
            "source": "ble" if address else source,
            "found": (source, data),
            "action": "callback",
            "define": [],
            "params": [],
            "hint": "",
            "exists": "",
            # the addresses of neighbours' Bluetooth devices come and go
            "popup": not address,
        }
        candidate["check"] = functools.partial(self._check, candidate)
        candidate["create"] = functools.partial(self._create, candidate)
        await self._find_users([candidate])
        await self._offer_own_module(domain, ip)
        await self._offer(candidate, args)

    async def _offer(self, candidate, args):
        """args: of _found(), to try again later"""
        domain = candidate["ha"]
        try:
            await self.engine.found(candidate, {})
        except NotSuitable as reason:
            logger.debug("%s doesn't fit to %s: %s", domain, candidate["title"], reason)
            if "connect" in str(reason):
                self._unreachable.append(args)
            else:
                self._refused[candidate["id"]] = args["ip"] or args["address"]
        except Exception as err:
            logger.debug("%s didn't answer: %s", domain, err)
            self._unreachable.append(args)

    async def _found_again(self, candidate, source, data, ip):
        candidate["last_seen"] = time.time()
        # the name of the computer is the least one can know
        if source != "dhcp" or candidate["found"][0] == "dhcp":
            candidate["found"] = (source, data)
        if ip == candidate["ip"]:
            return
        candidate["ip"] = ip
        hub = self._hub(candidate)
        if hub is None:
            return
        try:
            await self._ask(hub, candidate)
        except Exception as err:
            # e.g. the device still starts, recheck() asks again
            logger.debug("%s didn't take the new address: %s", hub.name, err)

    async def _offer_own_module(self, domain, ip):
        """e.g. the module of fhempy for Ring, it doesn't search itself"""
        if domain not in OWN_MODULES:
            return
        tile = await utils.run_blocking(functools.partial(_installer_tile, domain))
        await self.engine.found(
            {
                "id": f"{domain}:{ip}",
                "module": domain,
                "unique": ip,
                "title": tile["title"],
                "model": "",
                "kind": tile["title"],
                "name": tile["name"],
                "ip": ip,
                "source": "dhcp",
                "action": "installer",
                "define": [],
                "params": [],
                "hint": "",
                "exists": "",
                "prefill": OWN_MODULES[domain](ip),
                "logo": tile["logo"],
            },
            # any device of the module
            {"single": True},
        )

    async def _find_users(self, candidates):
        """Devices in FHEM with the same address, of whatever module"""
        addresses = {a: c for c in candidates for a in _addresses(c)}
        if not addresses:
            return
        answer = await fhem.sendCommandHash(self.engine.hash, users_cmd(addresses))
        lines = (line.partition(" ") for line in str(answer or "").splitlines())
        users = {value: name for value, _, name in lines if name}
        for candidate in candidates:
            candidate["used_by"] = next(
                (users[a.lower()] for a in _addresses(candidate) if a.lower() in users),
                "",
            )

    def alternative_to(self, candidate):
        """What fits better to the same device: a device in FHEM or what fhempy found
        for its own modules. '' if there is nothing."""
        domain = candidate.get("ha")
        if not domain:
            return ""
        if candidate.get("used_by"):
            return candidate["used_by"]
        for other in self.engine.candidates.values():
            if other is candidate or not _is_same(candidate, other):
                continue
            if _is_better(other, domain):
                name = other["model"] if other.get("ha") else other["kind"]
                return other.get("device") or name
        return ""

    # --- the integration ---

    @staticmethod
    def _hub(candidate):
        """The integration if it runs in this fhempy and answers"""
        hub = found.hubs.get(candidate["ha"])
        return hub if hub is not None and hub.ready else None

    async def _in_fhem(self, domain):
        answer = await fhem.sendCommandHash(self.engine.hash, hub_cmd(domain))
        return str(answer or "").strip()

    async def _check(self, candidate):
        """Called by the engine: name of the device in FHEM or ''"""
        name = await self._in_fhem(candidate["ha"])
        if not name or candidate.get("device"):
            return name
        end = time.monotonic() + START_WAIT
        while (hub := self._hub(candidate)) is None:
            if time.monotonic() > end:
                # e.g. on another fhempy (peer), recheck() asks it later
                return name
            await asyncio.sleep(START_CHECK)
        return await self._ask(hub, candidate)

    async def _ask(self, hub, candidate):
        """Name of the integration's device in FHEM if it has the found device"""
        entries = hub.entry_ids()
        source, data = candidate["found"]
        reason = await hub.refuses(source, data)
        candidate["asked"] = entries
        if not reason or reason == "already_in_progress":
            return ""
        if not found.is_known(reason):
            raise NotSuitable(reason)
        return hub.name

    async def recheck(self):
        """The user set up or removed something in an integration. Returns True if a
        candidate changed."""
        changed = False
        for candidate in self._candidates():
            hub = self._hub(candidate)
            if hub is None or candidate["status"] not in ("new", "exists", "created"):
                continue
            if candidate.get("asked") == hub.entry_ids():
                continue
            try:
                name = await self._ask(hub, candidate)
            except NotSuitable:
                self.engine.candidates.pop(candidate["id"], None)
                changed = True
                continue
            except Exception as err:
                logger.debug("%s didn't answer: %s", hub.name, err)
                continue
            changed |= self.engine.set_exists(candidate, name)
        return changed

    async def _create(self, candidate):
        """The device of the integration, its page goes on with the setup dialog.
        Returns an error or ''"""
        domain, fhem_hash = candidate["ha"], self.engine.hash
        found.choose(domain, candidate["id"], candidate["title"], *candidate["found"])
        name = await self._in_fhem(domain)
        if not name:
            name = await self.engine.free_name(fhem_hash, candidate["name"])
            error = await fhem.CommandDefine(
                fhem_hash, f"{name} fhempy {MODULE} {domain}"
            )
            if error:
                found.done(domain, candidate["id"])
                return error
        hub = self._hub(candidate)
        # recheck() asks when the user has finished the dialog
        candidate["asked"] = hub.entry_ids() if hub else set()
        candidate["device"] = name
        return ""


def _installer_tile(module):
    path = os.path.join(utils.get_fhempy_root(), module, "manifest.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)["installer"]


def _is_better(other, domain):
    """than the integration, for the same device"""
    if other.get("ha"):
        return domain in GENERAL and other["ha"] not in GENERAL
    return domain in FUNCTIONS.get(other["module"], (domain,))


def _addresses(candidate):
    values = (candidate["ip"], candidate["address"], candidate["mac"])
    return [value for value in values if value]


def _is_same(candidate, other):
    if candidate["ip"]:
        return candidate["ip"] == other.get("ip")
    return candidate["address"] in (other.get("address"), str(other["unique"]).upper())
