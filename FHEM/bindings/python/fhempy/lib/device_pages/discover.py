"""Finds the web pages of the home: addresses FHEM knows from its devices, and
computers of the home network which answer on the usual ports of web pages."""

import asyncio
import errno
import html
import ipaddress
import re
import socket

import ifaddr

from .. import fhem, utils
from . import store

FIRST_PORTS = (80, 443)
# only asked on computers which are there
MORE_PORTS = (
    81,  # cameras, Nginx Proxy Manager
    1880,  # Node-RED
    3000,  # Grafana
    5000,  # Synology
    5001,
    6052,  # ESPHome
    8006,  # Proxmox
    8080,
    8081,
    8096,  # Jellyfin
    8123,  # Home Assistant
    8443,
    8581,  # Homebridge
    8888,
    9000,
    9090,
    10000,  # Webmin
    32400,  # Plex
)
# usually with https
HTTPS_PORTS = (443, 5001, 8006, 8443, 10000)
# networks of containers and tunnels, there are no devices
SKIP_ADAPTERS = ("docker", "br-", "veth", "virbr", "tailscale", "wg", "tun", "zt")
MODULE_NAMES = {"esphome": "ESPHome", "zigbee2mqtt": "Zigbee2MQTT"}
MAX_PREFIX = 24
CONNECT_TIMEOUT = 1
PARALLEL = 100
PAGE_TIMEOUT = 8
PARALLEL_PAGES = 12
MAX_REDIRECTS = 5
MAX_HEAD = 64 * 1024
# connections of devices like a router, which lists the addresses of others
MAX_ADDRESSES = 3
_TITLE = re.compile(r"<title[^<>]*>(.*?)</title", re.I | re.S)
_META = re.compile(r"<meta\s[^<>]*>", re.I)
_REFRESH_URL = re.compile(r"""\burl\s*=\s*["']?([^"'<> ]+)""", re.I)
_REALM = re.compile(r"""realm\s*=\s*"([^"]*)""", re.I)
# titles which don't tell what it is
_NO_NAME = re.compile(
    r"^(|home|index|index\.html?|login|log ?in|anmeldung|anmelden|welcome|main|"
    r"document|untitled|web ?interface|web ?ui|status|redirect.*|loading.*|"
    r"\d{3} .*|.*(restricted|protected|authori[sz]ation|forbidden|unauthorized|not found|error).*)$",
    re.I,
)

# [device, alias, room, weight, address, fhempy module]: weight 4 page of a
# fhempy module (core/web_ui.py), 3 link of a weblink, 2 definition or internal,
# 1 reading
_DEVICES = r"""
my (@r, %ports);
foreach my $n (sort { ($defs{$a}{NR} // 0) <=> ($defs{$b}{NR} // 0) } keys %defs) {
  my $h = $defs{$n};
  next if (!$h || !$h->{TYPE} || $h->{TEMPORARY});
  if ($h->{TYPE} eq 'FHEMWEB') { $ports{$h->{PORT}} = 1 if ($h->{PORT}); next; }
  next if ($h->{TYPE} =~ /^(BindingsIo|telnet|allowed|notify|DOIF|at|watchdog|FileLog|DbLog|SVG|Global|eventTypes|autocreate|MQTT2_SERVER|dummy|structure|readingsGroup)$/);
  my @v;
  foreach my $k (keys %$h) {
    my $v = $h->{$k};
    push @v, [$k eq 'LINK' ? 3 : 2, $v] if (defined($v) && !ref($v) && $k =~ /^[A-Za-z]/ && $k !~ /^(CFGFN|STATE|NAME)$/);
  }
  my $rd = $h->{READINGS} || {};
  foreach my $k (keys %$rd) {
    if ($k eq 'web_ui' && $h->{FHEMPYTYPE}) {
      push @r, [$n, AttrVal($n, 'alias', ''), AttrVal($n, 'room', ''), 4, $rd->{$k}{VAL}, $h->{FHEMPYTYPE}] if (($rd->{$k}{VAL} // '') =~ m{^https?://[\w.\-]+:\d+/\S*$});
      next;
    }
    push @v, [1, $rd->{$k}{VAL}] if ($k =~ /(^|_|\b)(ip|ip_?addr(ess)?|host|url|web_?ui|config_?url)$/i || $k =~ /IPAddress/);
  }
  my %seen;
  foreach my $e (@v) {
    my ($w, $v) = @$e;
    next if (!defined($v) || length($v) > 2000);
    while ($v =~ m{((?:https?://[\w.\-]+|(?<![\w.])(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))(?:\.\d{1,3}){2,3}(?![\w.]))(?::\d{1,5})?)}g) {
      push @r, [$n, AttrVal($n, 'alias', ''), AttrVal($n, 'room', ''), $w, $1, $h->{FHEMPYTYPE} // ''] if (!$seen{"$w $1"}++);
    }
  }
}
to_json({ devices => \@r, ports => [map { int($_) } grep { /^\d+$/ } keys %ports] })
"""


def devices_cmd():
    return _DEVICES.strip()


def is_home_address(host):
    """no loopback, no internet"""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "." not in host or host.endswith(
            (".local", ".lan", ".home", ".fritz.box", ".home.arpa", ".internal")
        )
    return ip.is_private and not (ip.is_loopback or ip.is_link_local)


def _per_device(rows):
    """{name: device with "at": {weight: [(scheme, host, port)]}}"""
    per_device = {}
    for name, alias, room, weight, address, module in rows:
        scheme, _, rest = address.rpartition("://")
        rest, _, path = rest.partition("/")
        host, _, port = rest.partition(":")
        if not is_home_address(host) or (port and int(port) > 65535):
            continue
        entry = per_device.setdefault(
            name, {"alias": alias, "room": room, "module": module, "at": {}}
        )
        entry["path"] = "/" + path
        entry["at"].setdefault(int(weight), []).append(
            (scheme or None, host, int(port) if port else None)
        )
    return per_device


def known_devices(rows):
    """{host: device} and the set of (scheme or None, host, port or None) from
    the answer of devices_cmd"""
    hosts = {}
    addresses = set()
    for name, entry in _per_device(rows).items():
        device = {
            "name": name,
            **{k: entry[k] for k in ("alias", "room", "module", "path")},
        }
        for weight, found in entry["at"].items():
            # a router or a presence module knows the addresses of others
            if weight < 3 and len({host for _, host, _ in found}) > MAX_ADDRESSES:
                continue
            addresses.update(found)
            for _, host, port in found:
                # a weblink may lead to one port of a computer with many
                key = (host, port) if weight >= 3 else (host, None)
                if key not in hosts or weight > hosts[key]["weight"]:
                    hosts[key] = {"weight": weight, **device}
    return hosts, addresses


def module_of(device):
    """fhempy module whose own page this is"""
    return device.get("module", "") if device.get("weight") == 4 else ""


def module_pages(devices, addresses):
    """pages fhempy modules tell the address of, also while they still start"""
    schemes = {(host, port): scheme for scheme, host, port in addresses if scheme}
    return [
        {
            "url": store.split_url(f"{schemes.get(at, 'http')}://{at[0]}:{at[1]}")[0],
            "path": device["path"],
            "name": MODULE_NAMES.get(device["module"], device["module"]),
            "device": device["name"],
            "alias": device["alias"],
            "room": device["room"],
            "module": device["module"],
        }
        for at, device in devices.items()
        if module_of(device)
    ]


def add_device(page, devices, names):
    """name and FHEM device of a page which was found"""
    host = store.host_of(page["url"])
    device = devices.get((host, store.urlsplit(page["url"]).port)) or {}
    if not device and page["first"]:
        # the main page of a computer is the one of the device in FHEM
        device = devices.get((host, None)) or {}
    module = module_of(device)
    page["name"] = MODULE_NAMES.get(module) or page_name(
        page["title"], names[host], host
    )
    for field, key in (("device", "name"), ("alias", "alias"), ("room", "room")):
        page[field] = device.get(key, "")
    page["module"] = module
    if module:
        page["path"] = device["path"]


def own_addresses():
    """all addresses of this computer"""
    return {
        ip.ip
        for adapter in ifaddr.get_adapters()
        for ip in adapter.ips
        if isinstance(ip.ip, str)
    }


def networks():
    """IPv4 networks of the home, at most 254 addresses each"""
    found = {}
    for adapter in ifaddr.get_adapters():
        if str(adapter.name).startswith(SKIP_ADAPTERS):
            continue
        for address in adapter.ips:
            if not isinstance(address.ip, str):
                continue
            ip = ipaddress.ip_address(address.ip)
            if ip.is_loopback or ip.is_link_local or not ip.is_private:
                continue
            prefix = max(address.network_prefix, MAX_PREFIX)
            network = ipaddress.ip_network(f"{ip}/{prefix}", strict=False)
            found[network] = True
    return list(found)


async def is_open(host, port):
    """True: open, False: the computer is there, None: no answer"""
    loop = asyncio.get_running_loop()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setblocking(False)
        try:
            async with asyncio.timeout(CONNECT_TIMEOUT):
                await loop.sock_connect(sock, (host, port))
            return True
        except TimeoutError:
            return None
        except OSError as err:
            return False if err.errno == errno.ECONNREFUSED else None


async def scan(hosts, ports):
    """{(host, port): answer of is_open} of all combinations"""
    results = {}
    queue = iter([(h, p) for p in ports for h in hosts])

    async def work():
        for host, port in queue:
            results[(host, port)] = await is_open(host, port)

    await asyncio.gather(*(work() for _ in range(PARALLEL)))
    return results


async def open_ports(hosts):
    """[(host, port)] with something which may be a web page"""
    first = await scan(hosts, FIRST_PORTS)
    there = sorted({host for (host, _), answer in first.items() if answer is not None})
    more = await scan(there, MORE_PORTS)
    return [key for key, answer in {**first, **more}.items() if answer]


async def read_page(client, url):
    """{"url", "path", "title"} of a web page for people, None if there is none.
    Redirects within the same computer are followed, the path stays the first one:
    where a page leads to may depend on the login."""
    origin, first = store.split_url(url)
    path = first
    host = store.host_of(origin)
    for _ in range(MAX_REDIRECTS):
        async with (
            asyncio.timeout(PAGE_TIMEOUT),
            client.get(
                origin + path,
                allow_redirects=False,
                headers={"Accept": "text/html,*/*;q=0.8"},
            ) as answer,
        ):
            title, target = await _read_answer(answer)
            if target is None:
                if title is None:
                    return None
                return {"url": origin, "path": first, "title": title}
            joined = str(answer.url.join(type(answer.url)(target)))
        origin, path = store.split_url(joined)
        if store.host_of(origin) != host:
            # a page which only sends to another computer
            return None
    return None


async def _read_answer(answer):
    """title and target of a redirect, both None if it is no page for people"""
    if "X-FHEM-csrfToken" in answer.headers:
        return None, None
    target = answer.headers.get("Location")
    if answer.status in (301, 302, 303, 307, 308) and target:
        return None, target
    if answer.status == 401 and "WWW-Authenticate" in answer.headers:
        realm = _REALM.search(answer.headers["WWW-Authenticate"])
        title = realm[1][:80] if realm else ""
        return (None if "fhem" in title.lower() else title), None
    body = await _read_start(answer.content)
    if answer.status >= 500 or not _is_page(
        answer.headers.get("Content-Type", ""), body
    ):
        return None, None
    target = _refresh(body)
    if target:
        return None, target
    # 404 of a server without start page
    if answer.status >= 400 and answer.status not in (401, 403):
        return None, None
    return _title(body), None


def _refresh(body):
    """target of <meta http-equiv="refresh" content="0; url=...">"""
    for meta in _META.findall(body):
        if "refresh" in meta.lower() and "http-equiv" in meta.lower():
            target = _REFRESH_URL.search(meta)
            if target:
                return html.unescape(target[1])
    return None


async def _read_start(content):
    data = bytearray()
    async for chunk in content.iter_any():
        data += chunk
        if len(data) > MAX_HEAD:
            break
    return bytes(data).decode("utf-8", "replace")


def _is_page(kind, body):
    if kind and "html" not in kind.lower():
        return False
    return bool(re.search(r"<(!doctype html|html|head|body|title|script)", body, re.I))


def _title(body):
    match = _TITLE.search(body)
    if not match:
        return ""
    text = " ".join(html.unescape(match[1]).split())
    return text[:80]


def page_name(title, hostname, host):
    if not _NO_NAME.match(title):
        return title
    return hostname or host


def hostname_of(host):
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return host.split(".")[0]
    try:
        name = socket.gethostbyaddr(host)[0].split(".")[0]
    except OSError:
        return ""
    return "" if name.isdigit() else name


class Search:
    """One search. progress(text) is called for each step"""

    def __init__(self, hash, logger, network=True):
        self.hash = hash
        self.logger = logger
        self.network = network

    async def ask_fhem(self):
        import json

        answer = await fhem.sendCommandHash(self.hash, devices_cmd())
        try:
            data = json.loads(answer)
            return known_devices(data["devices"]), set(data["ports"])
        except (TypeError, ValueError, KeyError) as err:
            raise RuntimeError("FHEM did not answer") from err

    async def known(self):
        """pages of fhempy modules"""
        (devices, addresses), _ = await self.ask_fhem()
        return module_pages(devices, addresses)

    async def run(self):
        """list of pages {"url", "path", "title", "name", "device", "alias",
        "room"}"""
        from functools import partial

        (devices, addresses), fhem_ports = await self.ask_fhem()
        own = await utils.run_blocking(partial(own_addresses))
        urls = {}
        for scheme, host, port in addresses:
            if port:
                # https is tried if the port doesn't speak http
                urls[(host, port)] = scheme
        hosts = {host for _, host, _ in addresses}
        if self.network:
            for network in await utils.run_blocking(partial(networks)):
                hosts.update(str(ip) for ip in network.hosts())
        for key in await open_ports(sorted(hosts)):
            urls.setdefault(key, None)
        targets = [
            (host, port, scheme)
            for (host, port), scheme in urls.items()
            if not (host in own and port in fhem_ports)
        ]
        pages = await self.read_pages(targets)
        names = {}
        for host in {store.host_of(p["url"]) for p in pages}:
            names[host] = await utils.run_blocking(partial(hostname_of, host))
        for page in pages:
            add_device(page, devices, names)
        return pages

    async def read_pages(self, targets):
        aiohttp = await utils.import_module("aiohttp")

        # ports of the standard first, they win if pages are the same
        order = {port: i for i, port in enumerate(FIRST_PORTS)}
        targets = sorted(targets, key=lambda t: (t[0], order.get(t[1], 99), t[1]))
        limit = asyncio.Semaphore(PARALLEL_PAGES)
        async with aiohttp.ClientSession(
            # certificates of devices in the home network are self-signed
            connector=aiohttp.TCPConnector(ssl=False, limit=0),  # NOSONAR
            cookie_jar=aiohttp.CookieJar(unsafe=True),
        ) as client:

            async def read(host, port, scheme):
                for kind in _schemes(port, scheme):
                    try:
                        async with limit:
                            page = await read_page(client, f"{kind}://{host}:{port}")
                    except (aiohttp.ClientError, OSError, ValueError):
                        continue
                    if page:
                        return page
                return None

            found = await asyncio.gather(*(read(*t) for t in targets))
        return _without_doubles(found)


def _schemes(port, scheme):
    """in the order to try them"""
    if scheme:
        return [scheme]
    if port in HTTPS_PORTS:
        return ["https", "http"]
    return ["http", "https"]


def _without_doubles(found):
    """the same page on http and https or on a second port only once"""
    pages = {}
    titles = set()
    for page in found:
        if page is None or page["url"] in pages:
            continue
        host = store.host_of(page["url"])
        if page["title"] and (host, page["title"]) in titles:
            continue
        titles.add((host, page["title"]))
        page["first"] = not any(store.host_of(url) == host for url in pages)
        pages[page["url"]] = page
    return list(pages.values())
