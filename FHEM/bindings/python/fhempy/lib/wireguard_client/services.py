"""Services which can go through the VPN while the rest stays direct, e.g.
Austrian TV abroad. Each service has a few domains of its own (enough to
work), the domain list of the open project v2fly domain-list-community
(updated weekly, more complete) and, where a service uses fixed address
ranges, those ranges (they also work with encrypted DNS on the device)."""

import asyncio
import json
import os
import re
import time

V2FLY_URL = (
    "https://raw.githubusercontent.com/v2fly/domain-list-community/master/data/{}"
)
V2FLY_REFRESH = 7 * 24 * 3600
V2FLY_DEPTH = 4
DOMAIN = re.compile(
    r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"
)

# id: name, logo colour, countries (sorted first there), domains, v2fly
# lists, address ranges
SERVICES = {
    "orf": {
        "name": "ORF ON",
        "color": "#d6001c",
        "countries": ["AT"],
        "domains": ["orf.at", "ors.at", "apa.at", "orf.cdn.ors.at"],
    },
    "servustv": {
        "name": "ServusTV",
        "color": "#1d1d1b",
        "countries": ["AT"],
        "domains": ["servustv.com", "servus.com", "redbull.tv"],
    },
    "zdf": {
        "name": "ZDF",
        "color": "#fa7d19",
        "countries": ["DE", "AT"],
        "domains": ["zdf.de", "zdf.cloud", "zdfmediathek.de", "3sat.de", "phoenix.de"],
    },
    "ard": {
        "name": "ARD Mediathek",
        "color": "#003480",
        "countries": ["DE", "AT"],
        "domains": [
            "ard.de",
            "ardmediathek.de",
            "daserste.de",
            "tagesschau.de",
            "br.de",
            "wdr.de",
            "ndr.de",
            "swr.de",
            "mdr.de",
            "hr.de",
            "rbb-online.de",
            "sr.de",
            "radiobremen.de",
            "arte.tv",
        ],
    },
    "joyn": {
        "name": "Joyn",
        "color": "#0a0a32",
        "countries": ["DE", "AT"],
        "domains": ["joyn.de", "joyn.at", "joyn.net", "p7s1.io", "prosieben.de"],
    },
    "rtl": {
        "name": "RTL+",
        "color": "#e20613",
        "countries": ["DE"],
        "domains": ["rtl.de", "rtlplus.de", "plus.rtl.de", "rtl-plus.de", "tvnow.de"],
    },
    "netflix": {
        "name": "Netflix",
        "color": "#e50914",
        "domains": [
            "netflix.com",
            "netflix.net",
            "nflxvideo.net",
            "nflximg.net",
            "nflximg.com",
            "nflxext.com",
            "nflxso.net",
        ],
        "v2fly": ["netflix"],
        # Netflix Open Connect (AS2906)
        "networks": [
            "23.246.0.0/18",
            "37.77.184.0/21",
            "45.57.0.0/17",
            "64.120.128.0/17",
            "66.197.128.0/17",
            "108.175.32.0/20",
            "185.2.220.0/22",
            "185.9.188.0/22",
            "192.173.64.0/18",
            "198.38.96.0/19",
            "198.45.48.0/20",
            "208.75.76.0/22",
        ],
    },
    "disney": {
        "name": "Disney+",
        "color": "#113ccf",
        "domains": [
            "disneyplus.com",
            "disney-plus.net",
            "disneystreaming.com",
            "dssott.com",
            "bamgrid.com",
            "disney.com",
            "disney.io",
        ],
        "v2fly": ["disney"],
    },
    "prime": {
        "name": "Prime Video",
        "color": "#00a8e1",
        "domains": [
            "primevideo.com",
            "amazonvideo.com",
            "aiv-cdn.net",
            "aiv-delivery.net",
            "pv-cdn.net",
            "media-amazon.com",
        ],
        "v2fly": ["primevideo"],
    },
    "youtube": {
        "name": "YouTube",
        "color": "#ff0000",
        "domains": [
            "youtube.com",
            "youtu.be",
            "googlevideo.com",
            "ytimg.com",
            "youtube-nocookie.com",
            "youtubei.googleapis.com",
        ],
        "v2fly": ["youtube"],
    },
    "max": {
        "name": "Max (HBO)",
        "color": "#002be7",
        "domains": [
            "max.com",
            "hbomax.com",
            "hbo.com",
            "hbomaxcdn.com",
            "discomax.com",
        ],
        "v2fly": ["hbo"],
    },
    "paramount": {
        "name": "Paramount+",
        "color": "#0064ff",
        "domains": [
            "paramountplus.com",
            "cbsi.com",
            "cbsivideo.com",
            "pplusstatic.com",
            "cbsaavideo.com",
        ],
        "v2fly": ["paramount"],
    },
    "appletv": {
        "name": "Apple TV+",
        "color": "#000000",
        "domains": [
            "tv.apple.com",
            "play-edge.itunes.apple.com",
            "hls.itunes.apple.com",
        ],
    },
    "dazn": {
        "name": "DAZN",
        "color": "#0c161c",
        "domains": ["dazn.com", "dazn-api.com", "indazn.com", "daznedge.net"],
        "v2fly": ["dazn"],
    },
    "hulu": {
        "name": "Hulu",
        "color": "#1ce783",
        "domains": ["hulu.com", "hulustream.com", "huluim.com", "huluqa.com"],
        "v2fly": ["hulu"],
    },
    "bbc": {
        "name": "BBC iPlayer",
        "color": "#000000",
        "domains": ["bbc.co.uk", "bbci.co.uk", "bbc.com"],
        "v2fly": ["bbc"],
    },
    "spotify": {
        "name": "Spotify",
        "color": "#1db954",
        "domains": ["spotify.com", "scdn.co", "spotifycdn.com", "spotify.net"],
        "v2fly": ["spotify"],
    },
    "twitch": {
        "name": "Twitch",
        "color": "#9146ff",
        "domains": ["twitch.tv", "ttvnw.net", "jtvnw.net", "twitchcdn.net"],
        "v2fly": ["twitch"],
    },
    "crunchyroll": {
        "name": "Crunchyroll",
        "color": "#f47521",
        "domains": ["crunchyroll.com", "vrv.co"],
        "v2fly": ["crunchyroll"],
    },
    "steam": {
        "name": "Steam",
        "color": "#171a21",
        "domains": [
            "steampowered.com",
            "steamcommunity.com",
            "steamstatic.com",
            "steamcontent.com",
            "steamserver.net",
        ],
        "v2fly": ["steam"],
    },
    "telegram": {
        "name": "Telegram",
        "color": "#229ed9",
        "domains": ["telegram.org", "t.me", "telegram.me", "telesco.pe"],
        "v2fly": ["telegram"],
        "networks": [
            "91.108.4.0/22",
            "91.108.8.0/22",
            "91.108.12.0/22",
            "91.108.16.0/22",
            "91.108.56.0/22",
            "149.154.160.0/20",
        ],
    },
    "whatsapp": {
        "name": "WhatsApp",
        "color": "#25d366",
        "domains": ["whatsapp.com", "whatsapp.net"],
        "v2fly": ["whatsapp"],
    },
}

# one tap selects several services
PRESETS = {
    "austrian_tv": {
        "name": {"DE": "Österreichisches Fernsehen", "EN": "Austrian TV"},
        "services": ["orf", "servustv"],
    },
    "german_tv": {
        "name": {"DE": "Deutsches Fernsehen", "EN": "German TV"},
        "services": ["zdf", "ard", "joyn", "rtl"],
    },
    "us_streaming": {
        "name": {"DE": "US-Streaming", "EN": "US streaming"},
        "services": ["netflix", "disney", "prime", "max", "hulu", "paramount"],
    },
    "uk_tv": {
        "name": {"DE": "Britisches Fernsehen", "EN": "British TV"},
        "services": ["bbc"],
    },
}
# tiles shown first, by country of the user
TOP = {
    "AT": ["orf", "servustv", "netflix", "disney", "prime", "youtube", "zdf", "ard"],
    "DE": ["ard", "zdf", "joyn", "rtl", "netflix", "disney", "prime", "youtube"],
}
DEFAULT_TOP = ["netflix", "disney", "prime", "youtube", "max", "bbc", "spotify", "dazn"]
# a domain per service which the "test" looks up
TEST_DOMAIN = {sid: info["domains"][0] for sid, info in SERVICES.items()}


def ordered(country=None):
    """service ids, the most used ones of the country first"""
    top = TOP.get(str(country or "").upper(), DEFAULT_TOP)
    rest = sorted(
        (s for s in SERVICES if s not in top), key=lambda s: SERVICES[s]["name"].lower()
    )
    return list(top) + rest


def parse_ids(value):
    ids = [v.strip().lower() for v in str(value or "").replace(";", ",").split(",")]
    return [i for i in ids if i in SERVICES]


def parse_domains(value):
    """own domains of the user (e.g. example.com, https://www.example.com/x)"""
    result = []
    for part in re.split(r"[\s,;]+", str(value or "").lower()):
        part = re.sub(r"^[a-z]+://", "", part).split("/", 1)[0].split(":", 1)[0]
        part = part.strip(".")
        if part.startswith("*."):
            part = part[2:]
        if DOMAIN.match(part) and part not in result:
            result.append(part)
    return result


def parse_v2fly(text):
    """(domains, includes) of a list of domain-list-community. full: and
    domain: entries, no regexp/keyword, no entries only for China (@cn)"""
    domains, includes = [], []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        words = line.split()
        entry, attrs = words[0], words[1:]
        if "@cn" in attrs or "@ads" in attrs:
            continue
        if entry.startswith("include:"):
            includes.append(entry[len("include:") :])
            continue
        if entry.startswith(("regexp:", "keyword:")):
            continue
        entry = (
            entry.split(":", 1)[1] if entry.startswith(("full:", "domain:")) else entry
        )
        entry = entry.lower()
        if DOMAIN.match(entry) and entry not in domains:
            domains.append(entry)
    return domains, includes


class Catalog:
    """domain lists of the services, v2fly lists cached in directory"""

    def __init__(self, directory, logger):
        self.directory = directory
        self.logger = logger
        self.lists = {}

    def cache_file(self):
        return os.path.join(self.directory, "v2fly.json")

    def load(self):
        """blocking"""
        try:
            with open(self.cache_file(), encoding="utf-8") as f:
                self.lists = json.load(f)
        except (OSError, ValueError):
            self.lists = {}

    def save(self):
        """blocking"""
        os.makedirs(self.directory, exist_ok=True)
        tmp = self.cache_file() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.lists, f)
        os.replace(tmp, self.cache_file())

    def needs_update(self, ids):
        now = time.time()
        return [
            name
            for sid in ids
            for name in SERVICES[sid].get("v2fly", [])
            if now - self.lists.get(name, {}).get("time", 0) > V2FLY_REFRESH
        ]

    async def fetch(self, session, name, depth=0, seen=None):
        """domains of a list with its includes"""
        seen = seen if seen is not None else set()
        if name in seen or depth > V2FLY_DEPTH or not re.match(r"^[a-z0-9-!]+$", name):
            return []
        seen.add(name)
        async with asyncio.timeout(20):
            async with session.get(V2FLY_URL.format(name)) as resp:
                if resp.status != 200:
                    return []
                text = await resp.text()
        domains, includes = parse_v2fly(text)
        for include in includes:
            domains += await self.fetch(session, include, depth + 1, seen)
        return domains

    async def update(self, session, ids):
        """refreshes the lists of the selected services, True if changed"""
        changed = False
        for name in self.needs_update(ids):
            try:
                domains = await self.fetch(session, name)
            except Exception as err:  # noqa: BLE001 the built-in domains stay
                self.logger.info(f"Domain list {name} not updated: {err}")
                continue
            if domains:
                self.lists[name] = {"time": time.time(), "domains": domains}
                changed = True
        return changed

    def domains(self, ids, custom=()):
        result = []
        for sid in ids:
            info = SERVICES[sid]
            result += info["domains"]
            for name in info.get("v2fly", []):
                result += self.lists.get(name, {}).get("domains", [])
        result += list(custom)
        # a parent domain covers its subdomains in dnsmasq
        unique = sorted(set(result), key=lambda d: (d.count("."), d))
        covered = set()
        kept = []
        for domain in unique:
            parts = domain.split(".")
            if any(".".join(parts[i:]) in covered for i in range(1, len(parts) - 1)):
                continue
            covered.add(domain)
            kept.append(domain)
        return sorted(kept)

    @staticmethod
    def networks(ids):
        return [n for sid in ids for n in SERVICES[sid].get("networks", [])]


def dns_query(name, qid=0x4648):
    """DNS question for the A record of name"""
    header = qid.to_bytes(2, "big") + b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
    labels = b"".join(len(p).to_bytes(1, "big") + p.encode() for p in name.split("."))
    return header + labels + b"\x00\x00\x01\x00\x01"


def dns_answers(data):
    """IPv4 addresses of a DNS answer"""
    count = int.from_bytes(data[6:8], "big")
    pos = 12
    while data[pos] != 0:
        pos += data[pos] + 1
    pos += 5
    result = []
    for _ in range(count):
        if data[pos] & 0xC0 == 0xC0:
            pos += 2
        else:
            while data[pos] != 0:
                pos += data[pos] + 1
            pos += 1
        rtype = int.from_bytes(data[pos : pos + 2], "big")
        length = int.from_bytes(data[pos + 8 : pos + 10], "big")
        pos += 10
        if rtype == 1 and length == 4:
            result.append(".".join(str(b) for b in data[pos : pos + 4]))
        pos += length
    return result


async def resolve(name, server="127.0.0.1", timeout=3):
    """IPv4 addresses of name from the DNS server (dnsmasq of this
    computer, so that it puts them into the set)"""
    loop = asyncio.get_running_loop()
    answer = loop.create_future()

    class Protocol(asyncio.DatagramProtocol):
        def datagram_received(self, data, addr):
            if not answer.done():
                answer.set_result(data)

        def error_received(self, exc):
            if not answer.done():
                answer.set_exception(exc)

    transport, _ = await loop.create_datagram_endpoint(
        Protocol, remote_addr=(server, 53)
    )
    try:
        transport.sendto(dns_query(name))
        async with asyncio.timeout(timeout):
            return dns_answers(await answer)
    finally:
        transport.close()
