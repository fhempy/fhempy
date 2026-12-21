"""The devices in the network of the router (clients) and their presence.

One command on the router (STATUS_SCRIPT) gives everything at once: DHCP
leases, the neighbour table (ARP), the Wi-Fi stations of every access point
(hostapd via ubus), the WireGuard interfaces, the networks of the router and
its system information. Wi-Fi connects and disconnects also come right away
as events (logread -f, hostapd AP-STA-CONNECTED / AP-STA-DISCONNECTED)."""

import ipaddress
import json
import re
import time

from . import adblock, ddns, extras, power, sqm

MAC = re.compile(r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$")
MARK = "##fhempy "
STATUS_SCRIPT = r"""
echo '##fhempy leases'; cat /tmp/dhcp.leases 2>/dev/null
echo '##fhempy neigh'; ip -4 neigh show 2>/dev/null
for o in $(ubus list 'hostapd.*' 2>/dev/null); do
  echo "##fhempy wifi $o"; ubus call "$o" get_clients 2>/dev/null
done
echo '##fhempy wg'; wg show all dump 2>/dev/null
echo '##fhempy addr'; ip -4 -o addr show 2>/dev/null
echo '##fhempy wan'; ubus call network.interface.wan status 2>/dev/null
echo '##fhempy board'; ubus call system board 2>/dev/null
echo '##fhempy uptime'; cat /proc/uptime
echo '##fhempy uci'; uci -X show network 2>/dev/null; uci -X show firewall 2>/dev/null
uci -X show dhcp 2>/dev/null; uci -X show wireless 2>/dev/null; uci -X show ddns 2>/dev/null
uci -X show system 2>/dev/null; uci -X show wireguard_server 2>/dev/null
uci -X show dropbear 2>/dev/null; uci -X show uhttpd 2>/dev/null
uci -X show parental_control 2>/dev/null; uci -X show adblock 2>/dev/null
uci -X show simple-adblock 2>/dev/null; uci -X show adguardhome 2>/dev/null
uci -X show sqm 2>/dev/null; uci -X show etherwake 2>/dev/null
uci -X show wifi_schedule 2>/dev/null
echo '##fhempy dnsmasq'; pidof dnsmasq >/dev/null && echo running
echo '##fhempy nlbw'; if command -v nlbw >/dev/null; then
  nlbw -c json -g mac 2>/dev/null || echo stopped; else echo missing; fi
echo '##fhempy cron'; cat /etc/crontabs/root 2>/dev/null
""" + (
    adblock.STATUS
    + "\n"
    + ddns.STATUS
    + "\n"
    + power.STATUS
    + "\n"
    + sqm.STATUS
    + "\n"
    + extras.STATUS
    + """
echo '##fhempy end'
"""
)
# hostapd events: phy0-ap0: AP-STA-CONNECTED aa:bb:cc:dd:ee:ff auth_alg=open
EVENT_COMMAND = "logread -f -e AP-STA-"
EVENT = re.compile(r"(?:(\S+): )?AP-STA-(CONNECTED|DISCONNECTED) ([0-9a-fA-F:]{17})")
# neighbour states which mean the device answered recently
ALIVE_STATES = {"REACHABLE", "DELAY", "PROBE", "PERMANENT"}


def split_sections(text):
    """{section: text}, wifi sections as "wifi hostapd.wlan0" """
    sections = {}
    current = None
    lines = []
    for line in text.splitlines():
        if line.startswith(MARK):
            if current is not None:
                sections[current] = "\n".join(lines)
            current = line[len(MARK) :].strip()
            lines = []
        elif current is not None:
            lines.append(line)
    if current is not None and current != "end":
        sections[current] = "\n".join(lines)
    return sections


def normal_mac(value):
    mac = str(value or "").strip().lower().replace("-", ":")
    return mac if MAC.match(mac) else None


def parse_leases(text):
    """{mac: {"ip", "name"}} of /tmp/dhcp.leases"""
    result = {}
    for line in text.splitlines():
        words = line.split()
        if len(words) >= 4 and normal_mac(words[1]):
            name = words[3] if words[3] != "*" else ""
            result[normal_mac(words[1])] = {"ip": words[2], "name": name}
    return result


def parse_neigh(text):
    """{mac: {"ip", "dev", "state"}} of ip -4 neigh show"""
    result = {}
    for line in text.splitlines():
        words = line.split()
        if "lladdr" not in words or "dev" not in words:
            continue
        mac = normal_mac(words[words.index("lladdr") + 1])
        if not mac:
            continue
        state = words[-1] if words[-1].isupper() else ""
        old = result.get(mac)
        # a device with several addresses: the alive one counts
        if old and old["state"] in ALIVE_STATES and state not in ALIVE_STATES:
            continue
        result[mac] = {
            "ip": words[0],
            "dev": words[words.index("dev") + 1],
            "state": state,
        }
    return result


def band(freq):
    try:
        freq = int(freq)
    except (TypeError, ValueError):
        return "Wi-Fi"
    if freq >= 5925:
        return "Wi-Fi 6 GHz"
    if freq >= 4900:
        return "Wi-Fi 5 GHz"
    return "Wi-Fi 2.4 GHz"


def parse_wifi(sections):
    """{mac: {"ap", "band", "signal", "connected"}} of all access points"""
    result = {}
    for key, text in sections.items():
        if not key.startswith("wifi "):
            continue
        ap = key.split(" ", 1)[1].removeprefix("hostapd.")
        try:
            data = json.loads(text or "{}")
        except ValueError:
            continue
        for mac, info in (data.get("clients") or {}).items():
            mac = normal_mac(mac)
            if not mac or not isinstance(info, dict):
                continue
            result[mac] = {
                "ap": ap,
                "band": band(data.get("freq")),
                "signal": info.get("signal"),
                "connected": info.get("connected_time"),
            }
    return result


def parse_hosts(state):
    """{mac: name} of the static leases (uci dhcp host)"""
    result = {}
    for section in state.get("dhcp", {}).values():
        if section.get(".type") != "host" or not section.get("name"):
            continue
        macs = section.get("mac") or []
        if isinstance(macs, str):
            macs = macs.split()
        for mac in macs:
            if normal_mac(mac):
                result[normal_mac(mac)] = section["name"]
    return result


def parse_json(text):
    try:
        return json.loads(text or "{}")
    except ValueError:
        return {}


def parse_addresses(text):
    """[(dev, IPv4Interface)] of ip -4 -o addr show"""
    result = []
    for line in text.splitlines():
        words = line.split()
        if len(words) > 3 and "inet" in words:
            try:
                iface = ipaddress.IPv4Interface(words[words.index("inet") + 1])
            except ValueError:
                continue
            result.append((words[1].split("@")[0], iface))
    return result


def merge(leases, neigh, wifi, hosts, lan_devs):
    """{mac: client} of everything the router knows"""
    clients = {}
    for mac in set(leases) | set(neigh) | set(wifi):
        info = neigh.get(mac, {})
        if mac not in wifi and mac not in leases and info.get("dev") not in lan_devs:
            # neighbours on the WAN side (upstream router) aren't clients
            continue
        lease = leases.get(mac, {})
        client = {
            "mac": mac,
            "ip": info.get("ip") or lease.get("ip") or "",
            "name": hosts.get(mac) or lease.get("name") or "",
            "state": info.get("state", ""),
        }
        if mac in wifi:
            client.update(wifi[mac])
            client["connection"] = wifi[mac]["band"]
            client["online"] = True
        else:
            client["connection"] = "LAN" if info else ""
            client["online"] = info.get("state") in ALIVE_STATES
        clients[mac] = client
    return clients


def safe_name(text):
    """name usable in a reading name"""
    name = re.sub(r"[^A-Za-z0-9_]+", "_", str(text or "")).strip("_")
    return name[:30]


def parse_presence_attr(value):
    """{mac: alias} of attr presence: aa:bb:..=Phone, 11:22:..=Tablet"""
    result = {}
    for part in re.split(r"[,;\n]+", str(value or "")):
        part = part.strip()
        if not part:
            continue
        mac, _, alias = part.partition("=")
        mac = normal_mac(mac)
        if mac:
            result[mac] = safe_name(alias) or mac.replace(":", "")
    return result


def format_presence_attr(watched):
    return ",".join(f"{mac}={alias}" for mac, alias in watched.items())


class Presence:
    """present right away, absent only after absent_after seconds without
    any sign (Wi-Fi station, alive neighbour entry, ping answer)"""

    def __init__(self):
        self.last_seen = {}
        self.wifi = set()

    def seen(self, mac, when=None):
        self.last_seen[mac] = when or time.time()

    def wifi_event(self, mac, connected):
        if connected:
            self.wifi.add(mac)
            self.seen(mac)
        else:
            self.wifi.discard(mac)

    def update(self, clients, pinged=()):
        now = time.time()
        self.wifi = {mac for mac, c in clients.items() if c.get("band")}
        for mac, client in clients.items():
            if client.get("online") or client.get("ip") in pinged:
                self.last_seen[mac] = now

    def present(self, mac, absent_after):
        if mac in self.wifi:
            return True
        return time.time() - self.last_seen.get(mac, 0) < absent_after
