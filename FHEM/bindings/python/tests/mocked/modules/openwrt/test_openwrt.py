import asyncio
import base64
import json
import logging
import re
import shlex
import time

import pytest
import pytest_asyncio
from tests.utils import mock_fhem

from fhempy.lib import fhem_pythonbinding
from fhempy.lib.pkg_installer import check_and_install_dependencies
from fhempy.lib.wireguard import keys

logger = logging.getLogger(__name__)

NAME = "router"
PHONE = "aa:bb:cc:dd:ee:01"
TV = "aa:bb:cc:dd:ee:02"
SERVER_KEY = keys.private_key()


def readings():
    return mock_fhem.readings.get(NAME, {})


async def wait_for(condition, timeout=5):
    for _ in range(int(timeout * 50)):
        if condition():
            return
        await asyncio.sleep(0.02)
    raise AssertionError(f"condition not reached, readings: {readings()}")


def base_uci():
    return {
        "network": {
            "lan": {
                ".type": "interface",
                "proto": "static",
                "ipaddr": "192.168.1.1",
                "netmask": "255.255.255.0",
            },
            "wan": {".type": "interface", "proto": "dhcp"},
            "wan6": {".type": "interface", "proto": "dhcpv6"},
        },
        "firewall": {
            "cfg01": {".type": "zone", "name": "lan", "network": ["lan"]},
            "cfg02": {".type": "zone", "name": "wan", "network": ["wan", "wan6"]},
            "cfg03": {".type": "forwarding", "src": "lan", "dest": "wan"},
        },
        "dhcp": {
            "cfg01411c": {".type": "dnsmasq", "domainneeded": "1"},
            "lan": {
                ".type": "dhcp",
                "interface": "lan",
                "start": "100",
                "limit": "150",
                "leasetime": "12h",
                "dhcpv6": "server",
                "ra": "server",
            },
            "cfg04": {
                ".type": "host",
                "name": "Living_TV",
                "mac": TV,
                "ip": "192.168.1.60",
            },
        },
        "wireless": {
            "radio0": {".type": "wifi-device", "band": "2g", "disabled": "1"},
            "radio1": {".type": "wifi-device", "band": "5g", "disabled": "1"},
            "default_radio0": {
                ".type": "wifi-iface",
                "device": "radio0",
                "mode": "ap",
                "ssid": "OpenWrt",
                "encryption": "none",
                "network": "lan",
            },
            "default_radio1": {
                ".type": "wifi-iface",
                "device": "radio1",
                "mode": "ap",
                "ssid": "OpenWrt",
                "encryption": "none",
                "network": "lan",
            },
        },
        "system": {"cfg01e48a": {".type": "system", "hostname": "OpenWrt"}},
        "ddns": {},
        "dropbear": {"main": {".type": "dropbear", "Port": "22", "Interface": "lan"}},
        "uhttpd": {
            "main": {
                ".type": "uhttpd",
                "listen_http": ["0.0.0.0:80", "[::]:80"],
                "listen_https": ["0.0.0.0:443", "[::]:443"],
            }
        },
    }


def render_uci(state):
    lines = []
    for config, sections in state.items():
        for name, section in sections.items():
            lines.append(f"{config}.{name}={section['.type']}")
            for option, value in section.items():
                if option == ".type":
                    continue
                values = value if isinstance(value, list) else [value]
                quoted = " ".join("'" + v.replace("'", "'\\''") + "'" for v in values)
                lines.append(f"{config}.{name}.{option}={quoted}")
    return "\n".join(lines)


def apply_batch(state, text):
    for line in text.splitlines():
        if not line.strip():
            continue
        verb, rest = line.split(" ", 1)
        path, _, raw = rest.partition("=")
        parts = path.split(".")
        value = shlex.split(raw)[0] if raw else None
        config = state.setdefault(parts[0], {})
        if verb == "delete":
            if len(parts) == 2:
                config.pop(parts[1], None)
            else:
                config.get(parts[1], {}).pop(parts[2], None)
        elif verb == "set" and len(parts) == 2:
            config[parts[1]] = {".type": value}
        elif verb == "set":
            config[parts[1]][parts[2]] = value
        elif verb == "reorder":
            # like uci: take the section out, insert it at this index
            items = list(config.items())
            entry = next(i for i in items if i[0] == parts[1])
            items.remove(entry)
            items.insert(int(raw), entry)
            config.clear()
            config.update(items)
        elif verb == "add_list":
            old = config[parts[1]].get(parts[2])
            old = [] if old is None else old if isinstance(old, list) else [old]
            config[parts[1]][parts[2]] = old + [value]
        else:
            raise AssertionError(f"unknown uci line {line}")


class FakeRouter:
    def __init__(self, logger, name):
        self.uci = base_uci()
        self.wan_address = "81.200.10.9"
        self.dnsmasq = True
        self.commands = []
        self.batches = []
        self.handshakes = {}
        self.counters = {}
        self.stations = {PHONE: -55}
        self.neigh_state = "STALE"
        self.pinged = set()
        self.nftset = True
        self.events = asyncio.Queue()
        self.has_wg = True
        self.nlbw = None
        self.adblock = ""
        self.ddnsrun = "missing"
        self.check_out = ""
        self.uploaded = None
        self.cron = ""
        self.internet = True
        self.sqm = False
        self.etherwake = False
        self.tools = set()

    def configure(self, host, port=22, user="root"):
        self.host = host

    def has_key(self):
        return True

    def drop(self):
        pass

    async def close(self):
        pass

    async def install_key(self, password, log=None):
        return True

    def wg_dump(self):
        lines = []
        for iface, section in self.uci["network"].items():
            if section.get("proto") != "wireguard" or section.get("disabled") == "1":
                continue
            lines.append(f"{iface}\tPRIV\tPUB\t{section.get('listen_port', '0')}\toff")
            for peer in self.uci["network"].values():
                if peer[".type"] != f"wireguard_{iface}":
                    continue
                key = peer["public_key"]
                hs = self.handshakes.get(key, 0)
                rx, tx = self.counters.get(key, (2500000, 900000))
                lines.append(
                    f"{iface}\t{key}\t(none)\t198.51.100.7:4500\t10.0.0.2/32\t"
                    f"{hs}\t{rx}\t{tx}\t25"
                )
        for iface, section in self.uci["network"].items():
            if section.get("proto") != "wgserver":
                continue
            lines.append(f"{iface}\tPRIV\tPUB\t51820\toff")
            for peer in self.uci.get("wireguard_server", {}).values():
                if peer[".type"] != "peers" or peer.get("enabled") == "0":
                    continue
                key = peer["public_key"]
                hs = self.handshakes.get(key, 0)
                lines.append(
                    f"{iface}\t{key}\t(none)\t198.51.100.7:4500\t10.1.0.2/32\t"
                    f"{hs}\t2500000\t900000\t25"
                )
        return "\n".join(lines)

    def status(self):
        wifi = json.dumps(
            {
                "freq": 5180,
                "clients": {
                    mac: {"signal": signal, "connected_time": 60}
                    for mac, signal in self.stations.items()
                },
            }
        )
        return "\n".join(
            [
                "##fhempy leases",
                f"1700000000 {PHONE} 192.168.1.50 phone-anna 01:aa",
                f"1700000000 {TV} 192.168.1.60 * 01:bb",
                "##fhempy neigh",
                f"192.168.1.50 dev br-lan lladdr {PHONE} REACHABLE",
                f"192.168.1.60 dev br-lan lladdr {TV} {self.neigh_state}",
                "100.70.0.1 dev wan lladdr 11:22:33:44:55:66 REACHABLE",
                "##fhempy wifi hostapd.phy1-ap0",
                wifi,
                "##fhempy wg",
                self.wg_dump(),
                "##fhempy addr",
                "1: lo    inet 127.0.0.1/8 scope host lo",
                "4: br-lan    inet 192.168.1.1/24 brd 192.168.1.255 scope global br-lan",
                f"5: wan    inet {self.wan_address}/24 scope global wan",
                "##fhempy wan",
                json.dumps(
                    {
                        "l3_device": "wan",
                        "ipv4-address": [{"address": self.wan_address}],
                    }
                ),
                "##fhempy board",
                json.dumps(
                    {
                        "model": "Test Router",
                        "release": {"description": "OpenWrt 24.10.4"},
                    }
                ),
                "##fhempy uptime",
                "1000.0 900.0",
                "##fhempy dnsmasq",
                "running" if self.dnsmasq else "",
                "##fhempy nlbw",
                "missing" if self.nlbw is None else self.nlbw_json(),
                "##fhempy adblock",
                self.adblock,
                "##fhempy ddnsrun",
                self.ddnsrun,
                "##fhempy cron",
                self.cron,
                "##fhempy internet",
                "ok" if self.internet else "",
                "##fhempy sqm",
                "installed" if self.sqm else "",
                "##fhempy tools",
                "\n".join(
                    sorted(self.tools | ({"etherwake"} if self.etherwake else set()))
                ),
                "/dev/ubi0_1   20000   5000   14336  26% /overlay",
                "##fhempy uci",
                render_uci(self.uci),
                "##fhempy end",
            ]
        )

    def nlbw_json(self):
        return json.dumps(
            {
                "columns": ["mac", "conns", "rx_bytes", "rx_pkts", "tx_bytes"],
                "data": [[m, 1, rx, 1, tx] for m, (rx, tx) in self.nlbw.items()],
            }
        )

    async def run(self, command, stdin=None, limit=60):
        from fhempy.lib.openwrt import clients, vpn

        self.commands.append(command)
        if command == clients.STATUS_SCRIPT:
            return 0, self.status()
        if "fhempy-rollback" in command and stdin:
            self.batches.append(stdin)
            apply_batch(self.uci, stdin)
            return 0, ""
        from fhempy.lib.openwrt import updates

        if command == updates.CHECK:
            return 0, self.check_out
        if command == vpn.APPLY_COMMAND:
            self.batches.append(stdin)
            apply_batch(self.uci, stdin)
            return 0, ""
        if command == vpn.DUMP_COMMAND:
            return 0, self.wg_dump()
        if command == vpn.HAS_WG_COMMAND:
            return (0 if self.has_wg else 1), ""
        if command == vpn.HAS_NFTSET_COMMAND:
            return (0 if self.nftset else 1), ""
        from fhempy.lib.openwrt import wol

        if "etherwake -D" in command and not self.etherwake:
            return wol.MISSING, ""
        if command == wol.INSTALL:
            self.etherwake = True
            return 0, ""
        if command.startswith("f=/etc/crontabs/root"):
            import shlex

            words = shlex.split(command)
            mark = words[words.index("-vF") + 1]
            text = words[words.index("%s") + 1]
            kept = [x for x in self.cron.splitlines() if mark not in x]
            self.cron = "\n".join(kept + text.splitlines())
            return 0, ""
        if command.startswith("for ip in"):
            return 0, "\n".join(ip for ip in self.pinged if ip in command)
        return 0, ""

    async def run_bytes(self, command, stdin=None, limit=60):
        from fhempy.lib.openwrt import backup

        self.commands.append(command)
        if command == backup.CREATE:
            return 0, b"\x1f\x8b" + b"archive"
        if command == backup.RESTORE:
            self.uploaded = stdin
        return 0, b""

    async def check(self, command, stdin=None, limit=60):
        status, out = await self.run(command, stdin, limit)
        assert status == 0
        return out

    async def follow(self, command, on_line):
        while True:
            on_line(await self.events.get())


@pytest_asyncio.fixture
async def module(mocker, tmp_path, monkeypatch):
    await check_and_install_dependencies("openwrt")
    from fhempy.lib.openwrt import openwrt

    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes.pop(NAME, None)
    monkeypatch.chdir(tmp_path)
    mocker.patch.object(openwrt, "Router", FakeRouter)
    mocker.patch.object(openwrt.wgnetwork, "local_ip", lambda: "192.168.1.20")

    async def public_ip(session):
        return "198.51.100.20"

    mocker.patch.object(openwrt.wgnetwork, "public_ip", public_ip)

    async def delete_attr(hash, deldef):
        return ""

    mocker.patch("fhempy.lib.fhem.CommandDeleteAttr", delete_attr)

    async def fhem_command(hash, cmd):
        return "8083,8095"

    mocker.patch("fhempy.lib.fhem.sendCommandHash", fhem_command)

    published = []

    async def publish(hash, key, title, message="", **fields):
        published.append(key)

    async def withdraw(hash, key):
        if key in published:
            published.remove(key)

    mocker.patch.object(openwrt.notify, "publish", publish)
    mocker.patch.object(openwrt.notify, "withdraw", withdraw)
    mocker.patch.dict(fhem_pythonbinding.loadedModuleInstances, {}, clear=True)
    mod = openwrt.openwrt(logger)
    mod.published = published
    # no daily update check in the background (test_updates starts it)
    mod._updates_running = True
    mod._backup_running = True
    await mod.Define(
        {"NAME": NAME, "FHEMPYTYPE": "openwrt"},
        ["router", "fhempy", "openwrt", "192.168.1.1"],
        {},
    )
    await wait_for(lambda: readings().get("model") == "Test Router")
    yield mod
    await mod.Undefine(mod.hash)


@pytest.mark.asyncio
async def test_clients_and_status(module):
    assert readings()["firmware"] == "OpenWrt 24.10.4"
    assert readings()["wan_ip"] == "81.200.10.9"
    assert readings()["clients"] == 1
    assert readings()["clients_wifi"] == 1
    assert readings()["vpn_server"] == "off"
    phone = module.clients[PHONE]
    assert phone["name"] == "phone-anna" and phone["connection"] == "Wi-Fi 5 GHz"
    assert module.clients[TV]["name"] == "Living_TV"
    # the upstream router on the WAN side is no client
    assert "11:22:33:44:55:66" not in module.clients
    page = module.detail_html()
    assert "Devices in the network" in page and "Switch VPN server on" in page
    # offline devices folded away, actions in the "..." menu
    assert "Show 1 offline devices" in page and "class='owMenu'" in page
    assert json.loads(await module.get_clients(module.hash, {}))


@pytest.mark.asyncio
async def test_presence_events(module):
    module._attr_absent_after = 0.2
    assert await module.set_presence_add(module.hash, {"device": "phone-anna"}) is None
    assert (
        await module.set_presence_add(
            module.hash, {"device": "192.168.1.60", "name": "TV"}
        )
        is None
    )
    assert module._attr_presence == f"{PHONE}=phone_anna,{TV}=TV"
    assert readings()["presence_phone_anna"] == "present"
    assert readings()["presence_phone_anna_via"] == "Wi-Fi 5 GHz"
    # the TV is stale and doesn't answer the ping: absent
    module.presence.last_seen.pop(TV, None)
    await module.update()
    assert readings()["presence_TV"] == "absent"
    module.router.pinged = {"192.168.1.60"}
    await module.update()
    assert readings()["presence_TV"] == "present"
    # Wi-Fi disconnect as event: absent after absent_after
    module.router.stations = {}
    module.router.events.put_nowait(
        f"Mon Dec 16 daemon.info hostapd: phy1-ap0: AP-STA-DISCONNECTED {PHONE}"
    )
    module.router.neigh_state = "STALE"
    module.presence.last_seen[PHONE] = time.time()
    await wait_for(lambda: PHONE not in module.presence.wifi)
    await wait_for(lambda: readings()["presence_phone_anna"] == "absent")
    module.router.events.put_nowait(
        f"daemon.info hostapd: phy1-ap0: AP-STA-CONNECTED {PHONE} auth_alg=open"
    )
    await wait_for(lambda: readings()["presence_phone_anna"] == "present")
    assert await module.set_presence_remove(module.hash, {"name": "TV"}) is None
    assert module._attr_presence == f"{PHONE}=phone_anna"


@pytest.mark.asyncio
async def test_vpn_server_and_clients(module):
    assert await module.set_vpn_server_on(module.hash, {}) is None
    net = module.router.uci["network"]
    assert net["fhempyvpn"]["proto"] == "wireguard"
    assert net["fhempyvpn"]["listen_port"] == "51820"
    assert net["fhempyvpn"]["addresses"] == ["10.99.7.1/24"]
    fw = module.router.uci["firewall"]
    assert fw["fhempyvpn"]["name"] == "fhempyvpn"
    assert fw["fhempyvpn_port"]["dest_port"] == "51820"
    assert fw["fhempyvpn_port"]["src"] == "wan"
    assert readings()["vpn_server"] == "running"

    page = await module.set_vpn_add_client(module.hash, {"name": "Phone"})
    assert page.startswith("<html>") and "data:image/png;base64" in page
    peer = net["fhempyvpn_p_Phone"]
    assert peer[".type"] == "wireguard_fhempyvpn"
    assert peer["description"] == "Phone"
    assert peer["allowed_ips"] == ["10.99.7.2/32"]
    # LuCI shows QR code and configuration with the private key of the peer
    assert keys.public_key(peer["private_key"]) == peer["public_key"]
    conf = await module.get_client_config(module.hash, {"name": "Phone"})
    assert "Address = 10.99.7.2/32" in conf
    assert "Endpoint = 81.200.10.9:51820" in conf
    assert "AllowedIPs = 10.99.7.0/24, 192.168.1.0/24" in conf
    assert "DNS =" not in conf

    module.router.handshakes[peer["public_key"]] = int(time.time())
    await module.update()
    assert readings()["vpn_Phone_state"] == "connected"
    assert readings()["vpn_Phone_received_mb"] == 2.5
    assert readings()["vpn_connected"] == "Phone"
    assert "VPN 1 of 1" in readings()["state"]

    assert "exists already" in await module.set_vpn_add_client(
        module.hash, {"name": "Phone"}
    )
    assert "Name:" in await module.set_vpn_add_client(module.hash, {"name": "a b"})

    # internet only, then internet + FHEM, then everything again
    await module.set_vpn_add_client(
        module.hash, {"name": "Guest", "access": "internet"}
    )
    assert fw["fh_fhempyvpn_Guest_home"]["dest_ip"] == [
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "100.64.0.0/10",
        "169.254.0.0/16",
    ]
    assert fw["fh_fhempyvpn_Guest_home"]["src_ip"] == "10.99.7.3"
    assert fw["fh_fhempyvpn_Guest_dns"]["dest_port"] == "53"
    conf = await module.get_client_config(module.hash, {"name": "Guest"})
    assert "AllowedIPs = 0.0.0.0/0, ::/0" in conf and "DNS = 192.168.1.1" in conf
    assert module.server()["peers"]["Guest"]["access"] == "internet"
    await module.set_vpn_access(module.hash, {"name": "Guest", "access": "fhem"})
    assert fw["fh_fhempyvpn_Guest_fhem"]["dest_ip"] == "192.168.1.20"
    assert fw["fh_fhempyvpn_Guest_fhem"]["dest_port"] == "8083 8095"
    assert module.server()["peers"]["Guest"]["access"] == "fhem"
    await module.set_vpn_access(module.hash, {"name": "Guest", "access": "all"})
    assert not [n for n in fw if n.startswith("fh_fhempyvpn_Guest")]

    # a peer added in LuCI (anonymous section, no private key) is listed too
    module.router.uci["network"]["cfg99"] = {
        ".type": "wireguard_fhempyvpn",
        "description": "Laptop",
        "public_key": keys.public_key(keys.private_key()),
        "allowed_ips": "10.99.7.9/32",
    }
    await module.update()
    assert readings()["vpn_Laptop_state"] == "disconnected"
    assert "Set up elsewhere" in module.detail_html()
    await module.set_vpn_add_client(module.hash, {"name": "Tablet"})
    assert net["fhempyvpn_p_Tablet"]["allowed_ips"] == ["10.99.7.4/32"]

    await module.set_vpn_remove_client(module.hash, {"name": "Phone"})
    assert "fhempyvpn_p_Phone" not in net
    assert "vpn_Phone_state" not in readings()
    await module.set_vpn_server_off(module.hash, {})
    assert net["fhempyvpn"]["disabled"] == "1"
    assert readings()["vpn_server"] == "stopped"
    # switching on again keeps everything set up in LuCI
    net["fhempyvpn"]["listen_port"] = "51999"
    await module.set_vpn_server_on(module.hash, {})
    assert "disabled" not in net["fhempyvpn"]
    assert net["fhempyvpn"]["listen_port"] == "51999"


@pytest.mark.asyncio
async def test_vpn_live_traffic(module):
    await module.set_vpn_server_on(module.hash, {})
    await module.set_vpn_add_client(module.hash, {"name": "Phone"})
    await module.set_vpn_add_client(module.hash, {"name": "Tablet"})
    net = module.router.uci["network"]
    phone = net["fhempyvpn_p_Phone"]["public_key"]
    tablet = net["fhempyvpn_p_Tablet"]["public_key"]
    module.router.handshakes[phone] = int(time.time())
    module.router.counters[phone] = (1000000, 2000000)
    await module.update()

    # live counters for the page: only connected devices
    module.dump_time -= 10
    first = json.loads(await module.get_traffic(module.hash, {}))
    assert first["clients"] == {"fhempyvpn/Phone": {"down": 2000000, "up": 1000000}}
    # within TRAFFIC_CACHE the router is not asked again
    commands = len(module.router.commands)
    await module.get_traffic(module.hash, {})
    assert len(module.router.commands) == commands

    # readings: speed since the last update, download = sent by the router,
    # the live counters of the page don't change it
    module.speed_time -= 10
    module.router.counters[phone] = (1125000, 3250000)
    await module.update()
    # about 10 s since the last answer (a slow test machine adds a bit)
    assert 900 <= readings()["vpn_Phone_down_kbit"] <= 1000
    assert 90 <= readings()["vpn_Phone_up_kbit"] <= 100
    assert readings()["vpn_Tablet_down_kbit"] == 0
    assert readings()["vpn_down_kbit"] == readings()["vpn_Phone_down_kbit"]
    assert readings()["vpn_up_kbit"] == readings()["vpn_Phone_up_kbit"]

    # counters start again (interface restarted): no negative speed
    module.speed_time -= 10
    module.router.counters[phone] = (0, 0)
    await module.update()
    assert readings()["vpn_Phone_down_kbit"] == 0

    # disconnected: speed 0, not in the live counters
    module.router.handshakes[phone] = int(time.time()) - 1000
    module.router.counters[tablet] = (5, 5)
    module.speed_time -= 10
    module.router.counters[phone] = (9000000, 9000000)
    await module.update()
    assert readings()["vpn_Phone_down_kbit"] == 0
    assert readings()["vpn_down_kbit"] == 0
    module.dump_time -= 10
    assert json.loads(await module.get_traffic(module.hash, {}))["clients"] == {}

    page = module.detail_html()
    assert "data-client='fhempyvpn/Phone'" in page and "owTotalDown" in page
    assert '"get " + "router" + " traffic"' in page

    await module.set_vpn_remove_client(module.hash, {"name": "Phone"})
    assert "vpn_Phone_down_kbit" not in readings()


@pytest.mark.asyncio
async def test_site(module, mocker):
    await module.set_vpn_server_on(module.hash, {})
    assert "overlaps" in await module.set_vpn_add_client(
        module.hash, {"name": "Holiday", "network": "192.168.1.0/24"}
    )
    await module.set_vpn_add_client(
        module.hash, {"name": "Holiday", "network": "192.168.2.34"}
    )
    peer = module.router.uci["network"]["fhempyvpn_p_Holiday"]
    assert peer["allowed_ips"] == ["10.99.7.2/32", "192.168.2.0/24"]
    assert peer["route_allowed_ips"] == "1"
    conf = await module.get_client_config(module.hash, {"name": "Holiday"})
    assert "AllowedIPs = 10.99.7.0/24, 192.168.1.0/24" in conf
    assert "MASQUERADE" in conf
    await module.set_vpn_add_client(module.hash, {"name": "Phone"})
    conf = await module.get_client_config(module.hash, {"name": "Phone"})
    assert "AllowedIPs = 10.99.7.0/24, 192.168.1.0/24, 192.168.2.0/24" in conf


@pytest.mark.asyncio
async def test_add_site_via_ssh(module, mocker):
    from fhempy.lib.openwrt import openwrt

    await module.set_vpn_server_on(module.hash, {})

    class Conn:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    async def connect(host, user, password, port, log):
        assert (host, user, password, port) == ("192.168.1.77", "pi", "pw", 22)
        return Conn()

    async def site_info(conn, log):
        return {"network": "192.168.5.0/24", "ip": "192.168.5.10", "dev": "eth0"}

    configs = []

    async def setup_site(conn, user, password, config, log):
        configs.append(config)
        return "started"

    mocker.patch.object(openwrt.remote, "connect", connect)
    mocker.patch.object(openwrt.remote, "site_info", site_info)
    mocker.patch.object(openwrt.remote, "setup_site", setup_site)
    await module.set_vpn_add_site(
        module.hash,
        {"name": "Holiday", "host": "192.168.1.77", "user": "pi", "password": "pw"},
    )
    await wait_for(lambda: readings().get("Holiday_setup") == "done")
    assert "PrivateKey" in configs[0] and "pw" not in readings()["setup_log"]
    peer = module.router.uci["network"]["fhempyvpn_p_Holiday"]
    assert peer["allowed_ips"] == ["10.99.7.2/32", "192.168.5.0/24"]


def tunnel_conf(allowed="0.0.0.0/0, ::/0"):
    text = (
        "[Interface]\n"
        f"PrivateKey = {keys.private_key()}\n"
        "Address = 10.8.0.5/24\n"
        "DNS = 10.8.0.1\n\n[Peer]\n"
        f"PublicKey = {keys.public_key(SERVER_KEY)}\n"
        "Endpoint = holiday.example.com:51820\n"
        f"AllowedIPs = {allowed}\n"
    )
    return base64.b64encode(text.encode()).decode()


@pytest.mark.asyncio
async def test_tunnel_import_and_policy(module):
    error = await module.set_tunnel_import(
        module.hash,
        {
            "name": "holiday",
            "config": tunnel_conf("10.8.0.0/24, 192.168.2.0/24, 192.168.1.0/24"),
        },
    )
    assert "Left out" in error and "192.168.1.0/24" in error
    net = module.router.uci["network"]
    fw = module.router.uci["firewall"]
    assert net["wg_holiday"]["proto"] == "wireguard"
    assert net["wg_holiday"]["addresses"] == ["10.8.0.5/24"]
    assert net["wg_holiday_server"]["endpoint_host"] == "holiday.example.com"
    assert net["wg_holiday_server"]["route_allowed_ips"] == "0"
    assert fw["wg_holiday"]["masq"] == "1"
    assert fw["wg_holiday_lan"]["dest"] == "wg_holiday"
    assert net["fh_wg_holiday_net1"]["target"] == "10.8.0.0/24"
    assert net["fh_wg_holiday_net2"]["target"] == "192.168.2.0/24"
    assert "fh_wg_holiday_net3" not in net
    assert readings()["tunnel_wg_holiday_state"] == "disconnected"

    key = net["wg_holiday_server"]["public_key"]
    module.router.handshakes[key] = int(time.time())
    await module.update()
    assert readings()["tunnel_wg_holiday_state"] == "connected"
    assert "tunnels 1 of 1" in readings()["state"]

    await module.set_tunnel_traffic(
        module.hash, {"tunnel": "wg_holiday", "traffic": "all"}
    )
    assert net["fh_wg_holiday_all1"]["target"] == "0.0.0.0/1"
    assert net["fh_wg_holiday_all2"]["target"] == "128.0.0.0/1"

    await module.set_tunnel_devices(
        module.hash, {"tunnel": "wg_holiday", "devices": "192.168.1.60"}
    )
    assert net["fh_wg_holiday_default"]["table"] == "51901"
    assert net["fh_wg_holiday_local"]["suppress_prefixlength"] == "0"
    assert net["fh_wg_holiday_dev1"]["src"] == "192.168.1.60/32"
    assert net["fh_wg_holiday_dev1"]["lookup"] == "51901"
    assert "Invalid" in await module.set_tunnel_devices(
        module.hash, {"tunnel": "wg_holiday", "devices": "x"}
    )

    await module.set_tunnel_services(
        module.hash,
        {"tunnel": "wg_holiday", "services": "orf,netflix", "domains": "example.com"},
    )
    dhcp = module.router.uci["dhcp"]
    assert "orf.at" in dhcp["fh_wg_holiday_set"]["domain"]
    assert "example.com" in dhcp["fh_wg_holiday_set"]["domain"]
    assert fw["fh_wg_holiday_set"]["entry"][0] == "23.246.0.0/18"
    assert fw["fh_wg_holiday_mark"]["set_mark"] == "0xf10000/0xff0000"
    assert net["fh_wg_holiday_mark"]["mark"] == "0xf10000/0xff0000"
    module.router.nftset = False
    assert "dnsmasq-full" in await module.set_tunnel_services(
        module.hash, {"tunnel": "wg_holiday", "services": "orf"}
    )
    await module.set_tunnel_services(
        module.hash, {"tunnel": "wg_holiday", "services": "none", "domains": "none"}
    )
    assert "fh_wg_holiday_set" not in dhcp and "fh_wg_holiday_mark" not in net

    await module.set_tunnel_share(module.hash, {"tunnel": "wg_holiday", "share": "on"})
    assert fw["fh_wg_holiday_in"]["src"] == "wg_holiday"

    await module.set_tunnel_disconnect(module.hash, {"tunnel": "wg_holiday"})
    assert net["wg_holiday"]["disabled"] == "1"
    assert readings()["tunnel_wg_holiday_state"] == "off"
    await module.set_tunnel_connect(module.hash, {"tunnel": "wg_holiday"})
    assert "disabled" not in net["wg_holiday"]
    assert "ifup wg_holiday" in module.router.commands

    await module.set_tunnel_remove(module.hash, {"tunnel": "wg_holiday"})
    assert not [n for n in net if "holiday" in n]
    assert not [n for n in fw if "holiday" in n]
    assert "tunnel_wg_holiday_state" not in readings()


@pytest.mark.asyncio
async def test_existing_tunnel_watchdog(module, mocker):
    from fhempy.lib.openwrt import openwrt

    # a tunnel set up in LuCI
    module.router.uci["network"]["wg0"] = {
        ".type": "interface",
        "proto": "wireguard",
        "private_key": keys.private_key(),
        "addresses": "10.6.0.2/24",
    }
    module.router.uci["network"]["cfg50"] = {
        ".type": "wireguard_wg0",
        "description": "Office",
        "public_key": keys.public_key(SERVER_KEY),
        "endpoint_host": "office.example.com",
        "allowed_ips": "10.6.0.0/24",
        "route_allowed_ips": "1",
    }
    module.router.uci["firewall"]["cfg51"] = {
        ".type": "zone",
        "name": "vpn",
        "network": ["wg0"],
    }
    mocker.patch.object(openwrt, "TUNNEL_DEAD", 0)
    mocker.patch.object(openwrt, "NOTIFY_AFTER", 0)
    await module.update()
    assert module.tunnels()["wg0"]["name"] == "Office"
    await module.update()
    assert "ifup wg0" in module.router.commands
    assert module.published == ["tunnel_wg0"]
    module.router.handshakes[keys.public_key(SERVER_KEY)] = int(time.time())
    mocker.patch.object(openwrt, "TUNNEL_DEAD", 180)
    await module.update()
    assert module.published == []

    # devices through it: only fhempy's own sections, LuCI's stay as they are
    await module.set_tunnel_devices(
        module.hash, {"tunnel": "wg0", "devices": "192.168.1.60"}
    )
    net = module.router.uci["network"]
    assert net["fh_wg0_dev1"]["src"] == "192.168.1.60/32"
    assert net["cfg50"]["route_allowed_ips"] == "1"
    assert module.router.uci["firewall"]["fh_wg0_lan"]["dest"] == "vpn"
    assert "Only for tunnels fhempy set up" in await module.set_tunnel_traffic(
        module.hash, {"tunnel": "wg0", "traffic": "all"}
    )
    await module.set_tunnel_remove(module.hash, {"tunnel": "wg0"})
    assert "wg0" in net and "cfg50" in net and "fh_wg0_dev1" not in net


@pytest.mark.asyncio
async def test_hotspot_through_tunnel(module):
    await module.set_tunnel_import(
        module.hash, {"name": "holiday", "config": tunnel_conf()}
    )
    result = await module.set_hotspot_on(
        module.hash, {"ssid": "Holiday TV", "via": "wg_holiday"}
    )
    assert result is None
    uci = module.router.uci
    assert uci["wireless"]["fhhs"]["ssid"] == "Holiday TV"
    assert uci["wireless"]["fhhs"]["device"] == "radio0"
    assert len(uci["wireless"]["fhhs"]["key"]) == 12
    assert uci["network"]["fhhs"]["ipaddr"] == "10.43.0.1"
    assert uci["dhcp"]["fhhs"]["interface"] == "fhhs"
    assert uci["firewall"]["fhhs_out"]["dest"] == "wg_holiday"
    assert uci["network"]["fh_wg_holiday_wifi"]["in"] == "fhhs"
    assert uci["network"]["fh_wg_holiday_default"]["table"] == "51901"
    page = module.detail_html()
    assert "Holiday TV" in page and "Delete Wi-Fi" in page
    assert "change it first" in await module.set_tunnel_remove(
        module.hash, {"tunnel": "wg_holiday"}
    )
    # the password changed in LuCI is shown
    uci["wireless"]["fhhs"]["key"] = "changed-in-luci"
    await module.update()
    assert "changed-in-luci" in module.detail_html()

    await module.set_hotspot_via(module.hash, {"via": ""})
    assert uci["firewall"]["fhhs_out"]["dest"] == "wan"
    assert "fh_wg_holiday_wifi" not in uci["network"]
    await module.set_hotspot_off(module.hash, {})
    assert not [n for c in uci.values() for n in c if n.startswith("fhhs")]


@pytest.mark.asyncio
async def test_install_wireguard_when_missing(module):
    from fhempy.lib.openwrt import vpn

    module.router.has_wg = False
    await module.ensure_wireguard()
    assert any("kmod-wireguard" in c for c in module.router.commands)
    assert vpn.INSTALL_WG_SCRIPT.count("network restart") == 1


def test_uci_parse_and_quote():
    from fhempy.lib.openwrt import uci

    state = uci.parse_show(
        "network.lan=interface\nnetwork.lan.ipaddr='192.168.1.1'\n"
        "network.lan.dns='1.1.1.1' '9.9.9.9'\n"
        "wireless.fhhs.key='it'\\''s'\n"
    )
    assert state["network"]["lan"]["dns"] == ["1.1.1.1", "9.9.9.9"]
    assert state["wireless"]["fhhs"]["key"] == "it's"
    batch = uci.Batch().section("wireless", "fhhs", "wifi-iface", key="it's")
    assert "set wireless.fhhs.key='it'\\''s'" in batch.text()
    with pytest.raises(uci.UciError):
        uci.Batch().option("network", "bad name", "x", "1")
    with pytest.raises(uci.UciError):
        uci.quote("a\nb")


def test_wifi_qr_and_events():
    from fhempy.lib.openwrt import clients, openwrt

    assert openwrt.wifi_qr_text("My;Net", "pa:ss") == r"WIFI:T:WPA;S:My\;Net;P:pa\:ss;;"
    match = clients.EVENT.search(
        "Tue Dec 16 07:00:00 2026 daemon.info hostapd: phy0-ap0: "
        "AP-STA-CONNECTED AA:BB:CC:DD:EE:01 auth_alg=open"
    )
    assert match.group(2) == "CONNECTED" and match.group(3) == "AA:BB:CC:DD:EE:01"
    assert clients.parse_presence_attr("aa-bb-cc-dd-ee-01=My Phone,bad=x") == {
        "aa:bb:cc:dd:ee:01": "My_Phone"
    }


@pytest.mark.asyncio
async def test_tunnel_import_without_padding(module):
    config = tunnel_conf().rstrip("=")
    assert (
        await module.set_tunnel_import(module.hash, {"name": "x1", "config": config})
        is None
    )
    assert "wg_x1" in module.router.uci["network"]
    assert "a-z" in await module.set_tunnel_import(
        module.hash, {"name": "Bad-Name", "config": config}
    )


@pytest.mark.asyncio
async def test_tunnel_from_qr_photo(module):
    import io

    import segno

    text = base64.b64decode(tunnel_conf()).decode()
    buffer = io.BytesIO()
    segno.make(text, error="l").save(buffer, kind="png", scale=6)
    image = base64.b64encode(buffer.getvalue()).decode().rstrip("=")
    answer = await module.set_tunnel_qr(module.hash, {"image": image})
    assert answer == "CONF:" + text
    buffer = io.BytesIO()
    segno.make("hello", error="l").save(buffer, kind="png", scale=6)
    image = base64.b64encode(buffer.getvalue()).decode()
    assert "not a WireGuard configuration" in await module.set_tunnel_qr(
        module.hash, {"image": image}
    )
    assert (await module.set_tunnel_qr(module.hash, {"image": "bm9wZQ"})).startswith(
        "ERROR"
    )
    page = module.detail_html()
    assert "owQr(this" in page and "owImportForm" in page and "owPasteHooked" in page


@pytest.mark.asyncio
async def test_router_setup(module, tmp_path):
    from fhempy.lib.openwrt import basics

    page = module.detail_html()
    # Wi-Fi of a fresh OpenWrt is off: the card is open
    assert "<details class='owCard owWide owFold' open><summary>" in page
    assert "<h4>Router</h4>" in page
    assert "Failed" not in str(
        await module.set_router_setup(
            module.hash,
            {
                "hostname": "home-router",
                "timezone": "Europe/Vienna",
                "ssid": "Home",
                "ssid_5g": "Home5",
                "wifi_password": "secret123",
                "root_password": "newpassword",
            },
        )
    )
    uci = module.router.uci
    system = uci["system"]["cfg01e48a"]
    assert system["hostname"] == "home-router"
    assert system["zonename"] == "Europe/Vienna"
    assert system["timezone"].startswith("CET-1CEST")
    assert uci["wireless"]["radio0"]["disabled"] == "0"
    assert uci["wireless"]["radio0"]["country"] == "AT"
    assert uci["wireless"]["default_radio0"]["ssid"] == "Home"
    assert uci["wireless"]["default_radio1"]["ssid"] == "Home5"
    assert uci["wireless"]["default_radio1"]["key"] == "secret123"
    assert uci["wireless"]["default_radio1"]["encryption"] == "psk2"
    assert "passwd root >/dev/null" in module.router.commands
    assert "Unknown time zone" in await module.set_router_setup(
        module.hash, {"timezone": "Mars/Base"}
    )
    assert "8 to 63" in await module.set_router_setup(
        module.hash, {"wifi_password": "short"}
    )
    assert "letters" in await module.set_router_setup(
        module.hash, {"hostname": "my router"}
    )
    assert basics.posix_tz("../etc/passwd") is None


@pytest.mark.asyncio
async def test_guest_wifi(module):
    from fhempy.lib.openwrt import guest

    assert "Schedule" in await module.set_guest_wifi_on(
        module.hash, {"schedule": "8-22"}
    )
    assert (
        await module.set_guest_wifi_on(
            module.hash, {"ssid": "Guests", "schedule": "08:00-22:30"}
        )
        is None
    )
    uci = module.router.uci
    assert uci["wireless"]["fhguest_radio0"]["ssid"] == "Guests"
    assert uci["wireless"]["fhguest_radio1"]["isolate"] == "1"
    assert uci["wireless"]["fhguest_radio1"]["network"] == "fhguest"
    assert uci["network"]["fhguest"]["ipaddr"] == "10.45.0.1"
    assert uci["firewall"]["fhguest"]["input"] == "REJECT"
    assert uci["firewall"]["fhguest_wan"]["dest"] == "wan"
    cron = [c for c in module.router.commands if guest.CRON_MARK in c][-1]
    assert "0 8 * * * uci set wireless.fhguest_radio0.disabled=0" in cron
    assert "30 22 * * *" in cron
    assert readings()["guest_wifi"] == "on"
    lines = guest.cron_lines(["fhguest_radio0"], ((8, 0), (22, 30)))
    assert guest.schedule_of("\n".join(lines)) == "08:00-22:30"
    assert "Guest Wi-Fi" in module.detail_html()
    await module.set_guest_wifi_off(module.hash, {})
    assert uci["wireless"]["fhguest_radio0"]["disabled"] == "1"
    assert readings()["guest_wifi"] == "off"
    await module.set_guest_wifi_on(module.hash, {})
    assert uci["wireless"]["fhguest_radio0"]["disabled"] == "0"
    await module.set_guest_wifi_remove(module.hash, {})
    assert not [n for c in uci.values() for n in c if n.startswith("fhguest")]
    assert readings()["guest_wifi"] == "none"


@pytest.mark.asyncio
async def test_network_setup(module, mocker):
    from fhempy.lib.openwrt import basics

    mocker.patch.object(basics, "RECONNECT_FIRST_WAIT", 0)
    mocker.patch.object(basics, "RECONNECT_RETRY_WAIT", 0)
    uci = module.router.uci
    # router with PPPoE and DHCP range
    assert "PPPoE needs" in await module.set_network_setup(
        module.hash, {"mode": "router", "wan_proto": "pppoe"}
    )
    answer = await module.set_network_setup(
        module.hash,
        {
            "mode": "router",
            "wan_proto": "pppoe",
            "wan_user": "user@isp",
            "wan_password": "pw",
            "dhcp_start": "50",
            "dhcp_limit": "100",
            "dhcp_leasetime": "1d",
        },
    )
    assert answer.startswith("Saved")
    assert uci["network"]["wan"]["proto"] == "pppoe"
    assert uci["network"]["wan"]["username"] == "user@isp"
    assert uci["dhcp"]["lan"]["start"] == "50"
    assert uci["dhcp"]["lan"]["leasetime"] == "1d"
    await wait_for(lambda: "connected at 192.168.1.1" in readings().get("setup", ""))
    assert "rm -rf /tmp/fhempy-rollback" in module.router.commands
    # new address: fhempy follows it
    await module.set_network_setup(module.hash, {"lan_ip": "192.168.8.1"})
    assert uci["network"]["lan"]["ipaddr"] == "192.168.8.1"
    await wait_for(lambda: module.config["host"] == "192.168.8.1")
    # access point behind a main router: no own DHCP, no WAN
    assert "Gateway" in await module.set_network_setup(
        module.hash, {"mode": "ap", "lan_ip": "192.168.8.2"}
    )
    await module.set_network_setup(
        module.hash,
        {"mode": "ap", "lan_ip": "192.168.8.2", "lan_gateway": "192.168.8.254"},
    )
    assert uci["network"]["lan"]["gateway"] == "192.168.8.254"
    assert uci["dhcp"]["lan"]["ignore"] == "1"
    assert uci["dhcp"]["lan"]["ra"] == "disabled"
    assert uci["network"]["wan"]["auto"] == "0"
    await module.update()
    assert basics.network_mode(uci) == "ap"
    assert "access point / client" in module.detail_html()
    # back to router: DHCP and WAN on again
    await module.set_network_setup(
        module.hash, {"mode": "router", "lan_ip": "192.168.8.1"}
    )
    assert "ignore" not in uci["dhcp"]["lan"]
    assert uci["dhcp"]["lan"]["ra"] == "server"
    assert "auto" not in uci["network"]["wan"]
    assert "gateway" not in uci["network"]["lan"]
    await module.update()
    assert "fixed address" in await module.set_network_setup(
        module.hash, {"mode": "router", "lan_proto": "dhcp"}
    )
    assert "1 to 250" in await module.set_network_setup(
        module.hash, {"dhcp_start": "999"}
    )
    assert "on or off" in await module.set_network_setup(module.hash, {"dhcp": "x"})
    # DHCP options make no sense for an access point
    await module.set_network_setup(
        module.hash,
        {"mode": "ap", "lan_ip": "192.168.8.2", "lan_gateway": "192.168.8.254"},
    )
    await module.update()
    assert "main router gives out" in await module.set_network_setup(
        module.hash, {"dhcp_limit": "20"}
    )


@pytest.mark.asyncio
async def test_static_ip(module):
    from fhempy.lib.openwrt import hosts

    uci = module.router.uci
    del uci["dhcp"]["cfg04"]  # the TV's lease from LuCI, back below
    await module.update()
    assert "Fixed IP" in module.detail_html()
    # keeps its current address
    assert await module.set_static_ip(module.hash, {"device": "phone-anna"}) is None
    section = uci["dhcp"][hosts.host_section(PHONE)]
    assert section["ip"] == "192.168.1.50" and section["name"] == "phone-anna"
    assert section["mac"] == PHONE
    page = module.detail_html()
    assert "owBadge-accent'>fixed IP<" in page and "Release IP (192.168.1.50)" in page
    # address already used / outside the network / router
    assert "fixed address of phone-anna" in await module.set_static_ip(
        module.hash, {"device": TV, "ip": "192.168.1.50"}
    )
    assert "not in the home network" in await module.set_static_ip(
        module.hash, {"device": TV, "ip": "10.0.0.5"}
    )
    assert "address of the router" in await module.set_static_ip(
        module.hash, {"device": TV, "ip": "192.168.1.1"}
    )
    uci["dhcp"][hosts.host_section(PHONE)]["ip"] = "192.168.1.51"
    await module.update()
    assert "used by phone-anna right now" in await module.set_static_ip(
        module.hash, {"device": TV, "ip": "192.168.1.50"}
    )
    # another address: device gets it on reconnect
    answer = await module.set_static_ip(
        module.hash, {"device": TV, "ip": "192.168.1.70", "name": "Living room TV"}
    )
    assert "gets 192.168.1.70 when it connects again" in answer
    assert uci["dhcp"][hosts.host_section(TV)]["name"] == "Living-room-TV"
    # a static lease made in LuCI is left alone
    uci["dhcp"]["luci_tv"] = {".type": "host", "mac": TV, "ip": "192.168.1.61"}
    del uci["dhcp"][hosts.host_section(TV)]
    await module.update()
    assert "set in LuCI" in await module.set_static_ip(module.hash, {"device": TV})
    assert "remove it there" in await module.set_static_ip_remove(
        module.hash, {"device": TV}
    )
    assert "fixed IP (LuCI)" in module.detail_html()
    # release
    assert (
        await module.set_static_ip_remove(module.hash, {"device": "phone-anna"}) is None
    )
    assert hosts.host_section(PHONE) not in uci["dhcp"]
    assert "has no fixed address" in await module.set_static_ip_remove(
        module.hash, {"device": PHONE}
    )


@pytest.mark.asyncio
async def test_port_forward(module):
    from fhempy.lib.openwrt import forwards, hosts

    uci = module.router.uci
    await module.update()
    assert "Port forwards" in module.detail_html()
    answer = await module.set_port_forward(
        module.hash, {"device": "phone-anna", "port": "8443", "to_port": "443"}
    )
    assert answer == "Reachable from the internet at port 8443 (81.200.10.9)"
    fwd = uci["firewall"]["fh_fwd_phone_anna_8443"]
    assert fwd["target"] == "DNAT" and fwd["src"] == "wan" and fwd["dest"] == "lan"
    assert fwd["src_dport"] == "8443" and fwd["dest_port"] == "443"
    assert fwd["dest_ip"] == "192.168.1.50" and fwd["proto"] == ["tcp", "udp"]
    # the device got a fixed address for it
    assert uci["dhcp"][hosts.host_section(PHONE)]["ip"] == "192.168.1.50"
    assert readings()["port_forwards"] == 1
    assert "phone-anna:443" in module.detail_html()
    # port taken, VPN port, wrong values
    assert "forwarded to 192.168.1.50 already" in await module.set_port_forward(
        module.hash, {"device": TV, "port": "8440-8450", "proto": "tcp"}
    )
    uci["firewall"]["luci_game"] = {
        ".type": "redirect",
        "name": "Game",
        "src": "wan",
        "dest": "lan",
        "proto": ["udp"],
        "src_dport": "3074",
        "dest_ip": "192.168.1.60",
    }
    await module.set_vpn_server_on(module.hash, {})
    await module.update()
    port = module.server()["port"]
    assert f"used by the VPN" in await module.set_port_forward(
        module.hash, {"device": TV, "port": str(port), "proto": "udp"}
    )
    assert "a port" in await module.set_port_forward(
        module.hash, {"device": TV, "port": "abc"}
    )
    assert "same size" in await module.set_port_forward(
        module.hash, {"device": TV, "port": "100-110", "to_port": "200"}
    )
    assert "Game" in await module.set_port_forward(
        module.hash, {"device": TV, "port": "3074", "proto": "udp"}
    )
    # TCP on the same port is fine, LuCI forwards are left alone
    assert "Reachable" in await module.set_port_forward(
        module.hash, {"device": TV, "port": "3074", "proto": "tcp", "name": "web"}
    )
    assert uci["firewall"]["fh_fwd_web"]["proto"] == ["tcp"]
    assert "remove it there" in await module.set_port_forward_remove(
        module.hash, {"name": "luci_game"}
    )
    assert len(forwards.forwards(uci)) == 3
    assert await module.set_port_forward_remove(module.hash, {"name": "web"}) is None
    assert "fh_fwd_web" not in uci["firewall"] and "luci_game" in uci["firewall"]
    # access point: forwards belong on the main router
    await module.set_network_setup(
        module.hash,
        {"mode": "ap", "lan_ip": "192.168.1.2", "lan_gateway": "192.168.1.254"},
    )
    await module.update()
    assert "main router" in await module.set_port_forward(
        module.hash, {"device": TV, "port": "80"}
    )
    assert "Port forwards" not in module.detail_html()


@pytest.mark.asyncio
async def test_new_devices(module, mocker):
    from fhempy.lib.openwrt import newdevices

    mocker.patch.object(newdevices, "WIFI_SETTLE", 0)
    uci = module.router.uci
    # first start: what is there now is known, no notification
    assert sorted(module.config["known_devices"]) == sorted([PHONE, TV])
    assert not [k for k in module.published if k.startswith("new_")]
    new = "aa:bb:cc:dd:ee:99"
    module.router.stations[new] = -60
    module.router.events.put_nowait(
        f"Mon Dec 16 10:00:00 2026 daemon.info hostapd: phy1-ap0: AP-STA-CONNECTED {new}"
    )
    await wait_for(lambda: "new_aabbccddee99" in module.published)
    # the count follows the notification (after the state file is saved)
    await wait_for(lambda: readings().get("new_devices") == 1)
    assert readings()["last_new_device"] == f"? {new}"
    page = module.detail_html()
    assert ">new</span>" in page and f"device_known {new}" in page
    # only once
    await module.update()
    assert module.published.count("new_aabbccddee99") == 1
    # known
    assert await module.set_device_known(module.hash, {"device": new}) is None
    assert "new_aabbccddee99" not in module.published
    assert new in module.config["known_devices"]
    assert readings()["new_devices"] == 0
    # block and allow again
    assert await module.set_device_block(module.hash, {"device": new}) is None
    rule = uci["firewall"][newdevices.block_section(new)]
    assert rule["src_mac"] == [new] and rule["target"] == "REJECT"
    assert rule["dest"] == "*" and rule["src"] == "lan"
    assert "dest" not in uci["firewall"][newdevices.block_section(new) + "_in"]
    assert ">blocked</span>" in module.detail_html()
    assert await module.set_device_unblock(module.hash, {"device": new}) is None
    assert not [n for n in uci["firewall"] if n.startswith("fh_block")]
    assert "not blocked" in await module.set_device_unblock(
        module.hash, {"device": new}
    )
    # notifications off: reading only
    module._attr_new_device_notifications = "off"
    other = "aa:bb:cc:dd:ee:98"
    module.router.stations[other] = -60
    await module.update()
    assert readings()["new_devices"] == 1
    assert "new_aabbccddee98" not in module.published


@pytest.mark.asyncio
async def test_delete_starts_fresh(module, tmp_path, monkeypatch):
    """FHEM delete: key off the router, key and state file gone, a new
    device asks for the setup again (restart/defmod keep everything)"""
    from fhempy.lib.openwrt import openwrt, router

    await module.save_config()
    key = tmp_path / router.key_path(NAME)
    key.write_text("KEY")
    state = tmp_path / module.state_file()
    assert state.exists()
    await module.Undefine(module.hash)
    assert state.exists() and key.exists()

    removed = []

    async def remove_key(self):
        removed.append(self.host)

    monkeypatch.setattr(FakeRouter, "remove_key", remove_key, raising=False)
    monkeypatch.setattr(FakeRouter, "has_key", lambda self: key.exists())
    await openwrt.openwrt.Delete(module.hash)
    await wait_for(lambda: not state.exists() and not key.exists())
    assert removed == ["192.168.1.1"]


@pytest.mark.asyncio
async def test_existing_settings_are_read(module):
    """what was set up before (LuCI) shows up: VPN server, guest Wi-Fi,
    Wi-Fi passwords, PPPoE login"""
    uci = module.router.uci
    uci["network"]["wg0"] = {
        ".type": "interface",
        "proto": "wireguard",
        "private_key": keys.private_key(),
        "listen_port": "51821",
        "addresses": ["10.7.0.1/24"],
    }
    uci["network"]["wgpeer_tablet"] = {
        ".type": "wireguard_wg0",
        "description": "Tablet",
        "public_key": keys.public_key(keys.private_key()),
        "allowed_ips": ["10.7.0.2/32"],
    }
    uci["network"]["guest"] = {
        ".type": "interface",
        "proto": "static",
        "ipaddr": "192.168.3.1",
        "netmask": "255.255.255.0",
    }
    uci["firewall"]["guestzone"] = {
        ".type": "zone",
        "name": "guest",
        "network": ["guest"],
        "input": "REJECT",
    }
    uci["firewall"]["guestfwd"] = {
        ".type": "forwarding",
        "src": "guest",
        "dest": "wan",
    }
    uci["wireless"]["wifinet2"] = {
        ".type": "wifi-iface",
        "device": "radio0",
        "mode": "ap",
        "ssid": "Visitors",
        "encryption": "sae",
        "key": "visit-1234",
        "network": "guest",
    }
    for name in ("default_radio0", "default_radio1"):
        uci["wireless"][name].update(encryption="sae", key="home-secret")
    uci["network"]["wan"].update(proto="pppoe", username="me", password="isp-pw")
    await module.update()

    assert module.server_interface() == "wg0"
    assert readings()["vpn_server"] == "running" or readings()["vpn_server"]
    assert "Tablet" in module.server()["peers"]
    page = module.detail_html()
    assert "Switch VPN server on" not in page and "Tablet" in page
    # Wi-Fi networks incl. the guest Wi-Fi of LuCI, with password
    assert "Wi-Fi networks" in page and "Visitors" in page
    assert "visit-1234" in page and "WPA3" in page
    assert "owBadge-accent'>guest<" in page
    # the guest card shows it instead of offering a new one
    assert "set up in LuCI, change it there" in page
    # forms are filled with what the router has
    assert "value='home-secret'" in page and "value='isp-pw'" in page
    # the unchanged password is not written again (keeps WPA3)
    module.router.batches.clear()
    assert (
        await module.set_router_setup(
            module.hash, {"hostname": "Gateway", "wifi_password": "home-secret"}
        )
        is None
    )
    batch = "\n".join(module.router.batches)
    assert "hostname='Gateway'" in batch and "key=" not in batch
    assert uci["wireless"]["default_radio0"]["encryption"] == "sae"


@pytest.mark.asyncio
async def test_firmware_vpn_server_is_shown(module):
    """routers whose own firmware runs a WireGuard server (proto wgserver,
    config wireguard_server): shown as running with its devices, changed
    only in the router's web interface"""
    uci = module.router.uci
    uci["network"]["wgserver"] = {
        ".type": "interface",
        "proto": "wgserver",
        "config": "main_server",
    }
    laptop = keys.private_key()
    uci["wireguard_server"] = {
        "main_server": {
            ".type": "servers",
            "address_v4": "10.1.0.1/24",
            "port": "51820",
            "private_key": keys.private_key(),
            "enable": "1",
        },
        "peer_2001": {
            ".type": "peers",
            "name": "Laptop",
            "client_ip": "10.1.0.2/32",
            "private_key": laptop,
            "public_key": keys.public_key(laptop),
        },
        "peer_2002": {
            ".type": "peers",
            "name": "Phone",
            "client_ip": "10.1.0.3/24",
            "public_key": keys.public_key(keys.private_key()),
            "deprecated": "0",
        },
        "peer_2003": {
            ".type": "peers",
            "name": "Old",
            "client_ip": "10.1.0.4/24",
            "public_key": keys.public_key(keys.private_key()),
            "enabled": "0",
        },
    }
    module.router.handshakes[keys.public_key(laptop)] = int(time.time())
    await module.update()

    assert module.server_interface() == "wgserver"
    server = module.server()
    assert server["port"] == "51820" and server["network"] == "10.1.0.0/24"
    assert set(server["peers"]) == {"Laptop", "Phone"}
    page = module.detail_html()
    assert "Switch VPN server on" not in page
    assert "Laptop" in page and "Phone" in page
    assert "1 of 2 connected" in page
    assert "router's web interface" in page
    assert "vpn_add_client" not in page and "vpn_remove_client" not in page
    # the QR code of a device with a known key works
    assert "[Peer]" in module.client_config("Laptop")
    # fhempy does not change it
    module.router.batches.clear()
    for command, params in (
        (module.set_vpn_server_off, {}),
        (module.set_vpn_add_client, {"name": "Tablet"}),
        (module.set_vpn_remove_client, {"name": "Laptop"}),
    ):
        assert "web interface" in await command(module.hash, params)
    assert not module.router.batches

    uci["wireguard_server"]["main_server"]["enable"] = "0"
    await module.update()
    page = module.detail_html()
    assert "switched off" in page and "Switch VPN server on" not in page


@pytest.mark.asyncio
async def test_no_wifi_without_radio(module):
    """a router without Wi-Fi chip (e.g. x86) shows no Wi-Fi settings"""
    page = module.detail_html()
    assert "Own Wi-Fi" in page and "Guest Wi-Fi" in page
    assert "Wi-Fi networks" in page and "name='wifi_password'" in page
    module.router.uci["wireless"] = {}
    await module.update()
    page = module.detail_html()
    for text in (
        "Own Wi-Fi",
        "Guest Wi-Fi",
        "Wi-Fi networks",
        "name='ssid'",
        "name='wifi_password'",
        "name='country'",
        "Wi-Fi off",
    ):
        assert text not in page, text
    assert "<h4>Router</h4>" in page and "name='hostname'" in page
    assert (
        await module.set_router_setup(module.hash, {"ssid": "Home"})
        == "The router has no Wi-Fi"
    )


@pytest.mark.asyncio
async def test_wan_problem_names_the_real_cause(module):
    """a private WAN address means another router in front, not carrier
    grade NAT; only 100.64.0.0/10 is carrier grade NAT"""
    await module.set_vpn_server_on(module.hash, {})
    assert module.problem() is None
    assert module.endpoint() == "81.200.10.9"

    module.router.wan_address = "192.168.86.23"
    await module.update()
    problem = module.problem()
    assert "behind another router" in problem and "198.51.100.20" in problem
    assert "UDP port 51820" in problem and "192.168.86.23" in problem
    assert "carrier grade" not in problem
    # QR codes get the address the internet sees
    assert module.endpoint() == "198.51.100.20"
    assert readings()["problem"] == problem

    module.router.wan_address = "100.70.1.2"
    await module.update()
    assert "carrier grade NAT" in module.problem()


@pytest.mark.asyncio
async def test_page_has_areas(module):
    """the page is split in tabs: devices, VPN, Wi-Fi, security, network, system;
    every part sits in its area"""
    page = module.detail_html()
    tabs = re.findall(r"data-tab='(\w+)'", page)
    assert tabs == ["devices", "vpn", "wifi", "security", "network", "system"]

    def panel(key):
        start = page.index(f"data-panel='{key}'")
        end = page.find("data-panel=", start + 1)
        return page[start : end if end > 0 else None]

    assert "Devices in the network" in panel("devices")
    assert "VPN server" in panel("vpn") and "VPN connections" in panel("vpn")
    assert "Guest Wi-Fi" in panel("wifi") and "Own Wi-Fi" in panel("wifi")
    assert "Port forwards" in panel("network")
    assert "Traffic rules" in panel("security") and "Parental control" in panel(
        "security"
    )
    assert "Access from the WAN side" in panel("security")
    assert "Internet and home network" in panel("network")
    assert "<h4>Router</h4>" in panel("system") and "Wi-Fi name and password" in panel(
        "wifi"
    )
    # the hero chips open their area
    assert 'owTab(this.closest(".owRoot"),"devices")' in page

    module.router.uci["wireless"] = {}
    await module.update()
    page = module.detail_html()
    assert "data-tab='wifi'" not in page


@pytest.mark.asyncio
async def test_wan_access(module):
    """LuCI and SSH from the network in front of the router and from
    single addresses: one firewall rule, dropbear answers on WAN"""
    page = module.detail_html()
    assert "Access from the WAN side" in page
    # public internet address: no "home" network in front
    assert "home: the router is not behind" in await module.set_wan_access(
        module.hash, {"sources": "home"}
    )
    module.router.wan_address = "192.168.86.23"
    await module.update()
    assert module.home_network() == "192.168.86.0/24"
    assert "not an IPv4" in await module.set_wan_access(
        module.hash, {"sources": "home,nonsense"}
    )
    module.router.batches.clear()
    assert (
        await module.set_wan_access(module.hash, {"sources": "home, 81.200.10.7"})
        is None
    )
    batch = "\n".join(module.router.batches)
    assert "set firewall.fh_wan_access=rule" in batch
    assert "add_list firewall.fh_wan_access.src_ip='192.168.86.0/24'" in batch
    assert "add_list firewall.fh_wan_access.src_ip='81.200.10.7'" in batch
    assert "dest_port='80 443 22'" in batch
    assert "delete dropbear.main.Interface" in batch
    rule = module.router.uci["firewall"]["fh_wan_access"]
    assert rule["src"] == "wan" and rule["target"] == "ACCEPT"
    page = module.detail_html()
    assert "LuCI and SSH" in page and "home network (192.168.86.0/24)" in page
    assert "value='home, 81.200.10.7'" in page

    module.router.batches.clear()
    await module.set_wan_access(module.hash, {"sources": "home", "services": "luci"})
    assert "dest_port='80 443'" in "\n".join(module.router.batches)
    assert "LuCI only" in module.detail_html()

    assert await module.set_wan_access_off(module.hash, {}) is None
    assert "fh_wan_access" not in module.router.uci["firewall"]


@pytest.mark.asyncio
async def test_lan_dhcp_dns(module):
    """DHCP and DNS for the home network: card in the network area, one
    switch, address range form; dnsmasq is started when it doesn't run"""
    page = module.detail_html()
    assert "DHCP and DNS" in page and "192.168.1.100 to 192.168.1.249" in page
    uci = module.router.uci
    uci["dhcp"]["lan"]["ignore"] = "1"
    uci["dhcp"]["cfg01411c"]["port"] = "0"
    module.router.dnsmasq = False
    await module.update()
    module.router.batches.clear()
    module.router.commands.clear()
    assert (
        await module.set_lan_dhcp_dns(
            module.hash, {"state": "on", "start": "50", "limit": "100"}
        )
        is None
    )
    batch = "\n".join(module.router.batches)
    assert "delete dhcp.lan.ignore" in batch
    assert "delete dhcp.cfg01411c.port" in batch
    assert "set dhcp.lan.start='50'" in batch
    assert any("dnsmasq restart" in c for c in module.router.commands)
    module.router.dnsmasq = True
    await module.update()
    page = module.detail_html()
    assert "192.168.1.50 to 192.168.1.149" in page
    assert "the devices ask the router 192.168.1.1" in page

    assert await module.set_lan_dhcp_dns(module.hash, {"state": "off"}) is None
    assert uci["dhcp"]["lan"]["ignore"] == "1"
    assert uci["dhcp"]["cfg01411c"].get("port") != "0"
    assert "limit: 1 to 250" in await module.set_lan_dhcp_dns(
        module.hash, {"state": "on", "limit": "999"}
    )


@pytest.mark.asyncio
async def test_dns_through_tunnel(module):
    """every DNS lookup through the VPN: dnsmasq asks only the VPN's DNS
    server, routed through the tunnel, port 53 of the LAN goes to the
    router; off restores what dnsmasq had before"""
    uci = module.router.uci
    dnsmasq = uci["dhcp"]["cfg01411c"]
    dnsmasq["server"] = ["/fritz.box/192.168.178.1"]
    await module.update()
    assert (
        await module.set_tunnel_import(
            module.hash, {"name": "holiday", "config": tunnel_conf()}
        )
        is None
    )
    assert module.config["tunnels"]["wg_holiday"]["dns_servers"] == ["10.8.0.1"]
    assert "All DNS lookups of the home network" in module.detail_html()
    assert (
        await module.set_tunnel_dns(
            module.hash, {"tunnel": "wg_holiday", "state": "on"}
        )
        is None
    )
    net, fw = uci["network"], uci["firewall"]
    assert net["fh_wg_holiday_dns1"] == {
        ".type": "route",
        "interface": "wg_holiday",
        "target": "10.8.0.1",
    }
    redirect = fw["fh_wg_holiday_dns"]
    assert redirect["src"] == "lan" and redirect["src_dport"] == "53"
    assert redirect["target"] == "DNAT" and "dest_ip" not in redirect
    assert dnsmasq["noresolv"] == "1" and dnsmasq["server"] == ["10.8.0.1"]
    assert "all DNS through it" in module.detail_html()

    # changing another setting keeps it
    await module.set_tunnel_share(module.hash, {"tunnel": "wg_holiday", "share": "on"})
    assert "fh_wg_holiday_dns1" in net and dnsmasq["server"] == ["10.8.0.1"]

    assert (
        await module.set_tunnel_dns(
            module.hash, {"tunnel": "wg_holiday", "state": "off"}
        )
        is None
    )
    assert "fh_wg_holiday_dns1" not in net and "fh_wg_holiday_dns" not in fw
    assert "noresolv" not in dnsmasq
    assert dnsmasq["server"] == ["/fritz.box/192.168.178.1"]

    # removing the tunnel restores dnsmasq too
    await module.set_tunnel_dns(
        module.hash, {"tunnel": "wg_holiday", "state": "on", "dns": "10.8.0.53"}
    )
    assert dnsmasq["server"] == ["10.8.0.53"]
    assert await module.set_tunnel_remove(module.hash, {"tunnel": "wg_holiday"}) is None
    assert dnsmasq["server"] == ["/fritz.box/192.168.178.1"]
    assert "noresolv" not in dnsmasq


@pytest.mark.asyncio
async def test_traffic_rules(module):
    """all rules of the router are shown and can be switched, own rules
    with device and time plan are added and removed"""
    fw = module.router.uci["firewall"]
    fw["cfg0c"] = {
        ".type": "rule",
        "name": "Allow-Ping",
        "src": "wan",
        "proto": ["icmp"],
        "target": "ACCEPT",
    }
    await module.update()
    page = module.detail_html()
    assert "Traffic rules" in page and "Allow-Ping" in page
    assert readings()["traffic_rules"] == 1
    # a rule of the router can be switched off and on again
    assert await module.set_rule_off(module.hash, {"name": "Allow-Ping"}) is None
    assert fw["cfg0c"]["enabled"] == "0"
    assert await module.set_rule_on(module.hash, {"name": "cfg0c"}) is None
    assert "enabled" not in fw["cfg0c"]
    assert "not made by fhempy" in await module.set_rule_remove(
        module.hash, {"name": "Allow-Ping"}
    )
    # own rule: device, ports, time plan
    assert (
        await module.set_rule_add(
            module.hash,
            {
                "name": "nogames",
                "device": "phone-anna",
                "dest": "wan",
                "proto": "both",
                "port": "3074",
                "time": "22:00-06:00",
                "weekdays": "mon,tue",
            },
        )
        is None
    )
    rule = fw["fh_rule_nogames"]
    assert rule["src"] == "lan" and rule["dest"] == "wan"
    assert rule["src_mac"] == [PHONE] and rule["proto"] == ["tcp", "udp"]
    assert rule["dest_port"] == "3074" and rule["target"] == "REJECT"
    assert rule["start_time"] == "22:00:00" and rule["stop_time"] == "06:00:00"
    assert rule["weekdays"] == "Mon Tue"
    page = module.detail_html()
    assert "fhempy nogames" in page and "Mon Tue 22:00-06:00" in page
    assert "Unknown zone" in await module.set_rule_add(
        module.hash, {"name": "x", "src": "nowhere"}
    )
    assert "time:" in await module.set_rule_add(
        module.hash, {"name": "x", "time": "late"}
    )
    assert await module.set_rule_remove(module.hash, {"name": "nogames"}) is None
    assert "fh_rule_nogames" not in fw


def rule_order(fw):
    return [name for name, s in fw.items() if s.get(".type") == "rule"]


@pytest.mark.asyncio
async def test_traffic_rules_order(module):
    """rules are shown in the order of the router as a table and can be
    moved, zones and forwardings in between keep their place"""
    fw = module.router.uci["firewall"]
    fw["cfg0c"] = {".type": "rule", "name": "Allow-Ping", "src": "wan"}
    fw["cfg0d"] = {".type": "forwarding", "src": "lan", "dest": "wan"}
    fw["cfg0e"] = {".type": "rule", "name": "Allow-DHCP", "src": "wan"}
    for name in ("a", "b"):
        assert await module.set_rule_add(module.hash, {"name": name}) is None
    assert (
        await module.set_rule_add(
            module.hash, {"name": "c", "device": "phone-anna", "dest_ip": "1.2.3.4"}
        )
        is None
    )
    start = rule_order(fw)
    assert start[-3:] == ["fh_rule_a", "fh_rule_b", "fh_rule_c"]
    page = module.detail_html()
    assert "owRuleHead" in page and "data-label='Source'" in page
    assert "phone-anna" in page and "1.2.3.4" in page
    assert page.index("Allow-Ping") < page.index("Allow-DHCP") < page.index("fhempy a")
    assert "rule_move" in page and "owRuleDrag" in page

    move = module.set_rule_move
    assert await move(module.hash, {"name": "c", "position": "top"}) is None
    assert rule_order(fw)[0] == "fh_rule_c"
    assert await move(module.hash, {"name": "c", "position": "down"}) is None
    assert rule_order(fw)[:2] == [start[0], "fh_rule_c"]
    assert await move(module.hash, {"name": "Allow-Ping", "position": "bottom"}) is None
    assert rule_order(fw)[-1] == "cfg0c"
    assert await move(module.hash, {"name": "a", "position": "up"}) is None
    order = rule_order(fw)
    assert order.index("fh_rule_a") < order.index("cfg0e")
    # place as a number (drag and drop)
    assert await move(module.hash, {"name": "cfg0c", "position": "2"}) is None
    assert rule_order(fw)[1] == "cfg0c"
    # already there: nothing is sent
    module.router.batches.clear()
    assert await move(module.hash, {"name": "cfg0c", "position": "2"}) is None
    assert not module.router.batches
    assert "position:" in await move(module.hash, {"name": "a", "position": "99"})
    assert "Unknown" in await move(module.hash, {"name": "zz", "position": "up"})
    # forwarding and zones are not touched by the moves
    assert fw["cfg0d"][".type"] == "forwarding"
    # changing a rule again keeps its place
    before = rule_order(fw)
    assert (
        await module.set_rule_add(module.hash, {"name": "c", "target": "DROP"}) is None
    )
    assert rule_order(fw) == before and fw["fh_rule_c"]["target"] == "DROP"


@pytest.mark.asyncio
async def test_parental_control(module):
    """pause a device, block it at times, show the router's own parental
    control groups (GL.iNet)"""
    module.router.uci["parental_control"] = {
        "kids": {".type": "group", "name": "Kinder", "macs": [TV], "enable": "1"}
    }
    await module.update()
    fw = module.router.uci["firewall"]
    page = module.detail_html()
    assert "Parental control" in page and "Kinder" in page
    assert "parental control (router)" in page
    assert (
        await module.set_internet_pause(module.hash, {"device": "phone-anna"}) is None
    )
    rule = fw["fh_pause_aabbccddee01"]
    assert rule["src_mac"] == [PHONE] and rule["target"] == "REJECT"
    assert rule["dest"] == "wan"
    assert readings()["internet_aabbccddee01"] == "paused"
    page = module.detail_html()
    assert "internet paused" in page and "Resume internet" in page
    assert await module.set_internet_resume(module.hash, {"device": PHONE}) is None
    assert "fh_pause_aabbccddee01" not in fw
    assert (
        await module.set_internet_times(
            module.hash,
            {"device": "phone-anna", "blocked": "20:00-07:00", "weekdays": "sun,mon"},
        )
        is None
    )
    rule = fw["fh_times_aabbccddee01"]
    assert rule["start_time"] == "20:00:00" and rule["stop_time"] == "07:00:00"
    assert rule["weekdays"] == "Sun Mon"
    assert readings()["internet_aabbccddee01"] == "times Sun Mon 20:00-07:00"
    assert "Unknown device" in await module.set_internet_pause(
        module.hash, {"device": "nobody"}
    )
    assert (
        await module.set_internet_times(
            module.hash, {"device": "phone-anna", "blocked": "none"}
        )
        is None
    )
    assert "fh_times_aabbccddee01" not in fw
    assert readings()["internet_aabbccddee01"] == "free"


@pytest.mark.asyncio
async def test_data_usage(module, mocker):
    """nlbwmon is offered when missing, usage per device is counted into
    today and this month from the counters of nlbwmon"""
    from fhempy.lib.openwrt import usage

    await module.update()
    page = module.detail_html()
    assert ">Data usage<" not in page and "usage_install" in page
    assert await module.set_usage_install(module.hash, {}) is None
    assert usage.INSTALL in module.router.commands
    # nlbwmon has history: it is not counted as today
    module.router.nlbw = {PHONE: (5 * usage.MB, 1 * usage.MB)}
    await module.update()
    assert readings()["usage_day_mb"] == 0
    module.router.nlbw = {PHONE: (25 * usage.MB, 3 * usage.MB), TV: (2 * usage.MB, 0)}
    await module.update()
    r = readings()
    assert r["usage_aabbccddee01_day_mb"] == 22.0
    assert r["usage_aabbccddee02_month_mb"] == 2.0
    assert r["usage_day_mb"] == 24.0
    # a new period of nlbwmon starts again at 0
    module.router.nlbw = {PHONE: (1 * usage.MB, 0), TV: (2 * usage.MB, 0)}
    await module.update()
    assert readings()["usage_aabbccddee01_month_mb"] == 23.0
    page = module.detail_html()
    assert "Data usage" in page and "phone-anna" in page and "23.0 MB" in page
    assert module.config["usage"]["since"]


def test_usage_new_day():
    from fhempy.lib.openwrt import usage

    store = {"last": {PHONE: [100, 0]}}
    usage.add_usage(store, {PHONE: (300, 0)}, now=1766000000)
    assert store["day"][PHONE] == [200, 0]
    assert usage.add_usage(store, {PHONE: (400, 0)}, now=1766000000 + 86400)
    assert store["day"][PHONE] == [100, 0] and store["month"][PHONE] == [300, 0]
    assert usage.parse_nlbw("missing") == ("missing", {})
    assert usage.human(1500000000) == "1.5 GB"


@pytest.mark.asyncio
async def test_adblock(module):
    """the blocker that is there is shown and switched, GL.iNet's AdGuard Home
    first; without one adblock is offered"""
    from fhempy.lib.openwrt import adblock

    await module.update()
    page = module.detail_html()
    assert (
        "Ad blocker" in page
        and "adblock_install" in page
        and "owSwitch" not in (page.split("Ad blocker")[0][-300:])
    )
    assert readings()["adblock"] == "none"
    assert "adblock_install" in await module.set_adblock(module.hash, {"state": "on"})
    assert await module.set_adblock_install(module.hash, {}) is None
    assert adblock.INSTALL in module.router.commands
    # adblock package, switched off in LuCI
    module.router.uci["adblock"] = {"global": {".type": "adblock", "adb_enabled": "0"}}
    module.router.adblock = "@@ adblock 0 0\n" + json.dumps(
        {"data": {"adblock_status": "disabled", "blocked_domains": "152 340"}}
    )
    await module.update()
    r = readings()
    assert r["adblock"] == "off" and r["adblock_blocked_domains"] == 152340
    assert "152.340 domains blocked" in module.detail_html()
    assert await module.set_adblock(module.hash, {"state": "on"}) is None
    assert module.router.uci["adblock"]["global"]["adb_enabled"] == "1"
    assert "/etc/init.d/adblock enable; /etc/init.d/adblock restart" in (
        module.router.commands
    )
    # GL.iNet: AdGuard Home is on and has numbers
    module.router.uci["adguardhome"] = {
        "config": {".type": "adguardhome", "enabled": "1", "port": "3000"}
    }
    module.router.adblock = (
        "@@ adguardhome 1 1\n"
        + json.dumps({"num_dns_queries": 2000, "num_blocked_filtering": 300})
        + "\n@@ adblock 0 0\n"
    )
    await module.update()
    r = readings()
    assert r["adblock"] == "on" and r["adblock_service"] == "AdGuard Home"
    assert r["adblock_blocked"] == 300 and r["adblock_queries"] == 2000
    page = module.detail_html()
    assert "300 of 2.000 requests blocked (15 %)" in page
    assert "also installed: adblock" in page
    assert await module.set_adblock(module.hash, {"state": "off"}) is None
    assert module.router.uci["adguardhome"]["config"]["enabled"] == "0"
    assert "/etc/init.d/adguardhome stop" in module.router.commands
    # GL.iNet switched off in its interface: init script stays enabled
    module.router.adblock = "@@ adguardhome 1 0\n\n"
    await module.update()
    assert readings()["adblock"] == "off"
    page = module.detail_html()
    assert "not running" not in page and "owCard owWide" in page


@pytest.mark.asyncio
async def test_ddns(module):
    """DDNS entries of LuCI/GL.iNet are shown with their address, own entries
    are added and removed, any entry can be switched"""
    from fhempy.lib.openwrt import ddns

    token = "".join(["duck", "dns", "-", "key"])

    await module.update()
    assert "ddns_install" in module.detail_html()
    assert "ddns_install" in await module.set_ddns_add(
        module.hash,
        {"name": "home", "domain": "x.duckdns.org", "service": "duckdns.org"},
    )
    assert await module.set_ddns_install(module.hash, {}) is None
    assert ddns.INSTALL in module.router.commands
    module.router.uci["ddns"] = {
        "glddns": {
            ".type": "service",
            "enabled": "1",
            "service_name": "glddns",
            "domain": "abc123.glddns.com",
        }
    }
    module.router.ddnsrun = "glddns 81.200.10.9"
    await module.update()
    page = module.detail_html()
    assert "abc123.glddns.com" in page and "registered 81.200.10.9" in page
    assert "GL.iNet" in page
    assert readings()["ddns_glddns"] == "81.200.10.9"
    assert module.endpoint() == "abc123.glddns.com"
    assert "not made by fhempy" in await module.set_ddns_remove(
        module.hash, {"name": "glddns"}
    )
    assert await module.set_ddns_off(module.hash, {"name": "glddns"}) is None
    assert module.router.uci["ddns"]["glddns"]["enabled"] == "0"
    assert readings()["ddns_glddns"] == "off"
    assert (
        await module.set_ddns_add(
            module.hash,
            {
                "name": "home",
                "service": "duckdns.org",
                "domain": "myhome.duckdns.org",
                "password": token,
            },
        )
        is None
    )
    own = module.router.uci["ddns"]["fh_ddns_home"]
    assert own["lookup_host"] == "myhome.duckdns.org" and own["username"] == "NA"
    assert own["password"] == token and own["enabled"] == "1"
    assert ddns.RESTART in module.router.commands
    assert readings()["ddns_fh_ddns_home"] == "waiting"
    assert "name:" in await module.set_ddns_add(module.hash, {"name": "Bad Name"})
    assert await module.set_ddns_remove(module.hash, {"name": "home"}) is None
    assert "fh_ddns_home" not in module.router.uci["ddns"]


OPKG_CHECK = """@@glversion
@@latest
{"stable_version": "24.10.5", "oldstable_version": "23.05.6"}
@@owut
yes
@@packages
luci-app-adblock - 1.0-r1 - 1.1-r1
kmod-wireguard - 6.6.1-1 - 6.6.2-1
"""


@pytest.mark.asyncio
async def test_updates(module):
    """package and firmware updates are found, packages updated without kernel
    modules, firmware with owut; GL.iNet firmware only in its interface"""
    from fhempy.lib.openwrt import updates

    module.router.check_out = OPKG_CHECK
    module._updates_running = False
    await module.update()
    await wait_for(lambda: "updates_packages" in readings())
    r = readings()
    assert r["updates_packages"] == 2 and r["firmware_update"] == "24.10.5"
    page = module.detail_html()
    assert "OpenWrt 24.10.5 is available" in page and "Update 1 packages" in page
    assert "comes with a firmware update" in page
    assert await module.set_updates_install(module.hash, {"packages": "all"}) is None
    assert any("opkg upgrade luci-app-adblock;" in c for c in module.router.commands)
    assert "No update for a;reboot" in await module.set_updates_install(
        module.hash, {"packages": "a;reboot"}
    )
    assert "owut_install" in module.detail_html()
    assert "owut is not installed" in await module.set_firmware_upgrade(module.hash, {})
    assert await module.set_owut_install(module.hash, {}) is None
    assert updates.INSTALL_OWUT in module.router.commands
    module.router.tools.add("owut")
    await module.update()
    assert "Upgrade firmware" in module.detail_html()
    assert await module.set_firmware_upgrade(module.hash, {}) is None
    assert updates.OWUT_UPGRADE in module.router.commands
    assert readings()["firmware_update"] == "installing"
    # GL.iNet
    module.router.check_out = (
        "@@glversion\n4.7.4\n@@latest\n{}\n@@owut\n@@packages\n"
        "apk-tools-2.14-r1 x86 {apk} (GPL) [upgradable from: apk-tools-2.12-r1]\n"
    )
    assert await module.set_updates_check(module.hash, {}) is None
    assert module.config["updates"]["packages"] == [("apk-tools", "2.12-r1", "2.14-r1")]
    assert readings()["firmware_version"] == "4.7.4"
    assert "GL.iNet interface" in await module.set_firmware_upgrade(module.hash, {})
    assert "GL.iNet firmware 4.7.4" in module.detail_html()


@pytest.mark.asyncio
async def test_backup(module, mocker):
    """backups are made automatically and by hand, kept, restored, deleted"""
    from fhempy.lib.openwrt import backup

    module._backup_running = False
    await module.update()
    await wait_for(lambda: readings().get("backup_count"))
    files = module.backups()
    assert len(files) == 1 and readings()["backup_count"] == 1
    # the next one comes after backup_interval days
    await module.update()
    await asyncio.sleep(0.05)
    assert len(module.backups()) == 1
    mocker.patch.object(backup.time, "strftime", lambda f, *a: "20991231-120000")
    assert await module.set_backup(module.hash, {}) is None
    files = module.backups()
    assert len(files) == 2 and files[0][0] == "router-20991231-120000.tar.gz"
    page = module.detail_html()
    assert "Backup now" in page and "router-20991231-120000.tar.gz" in page
    assert "Unknown backup" in await module.set_backup_restore(
        module.hash, {"file": "../../etc/passwd"}
    )
    assert (
        await module.set_backup_restore(
            module.hash, {"file": "router-20991231-120000.tar.gz"}
        )
        is None
    )
    assert module.router.uploaded == b"\x1f\x8barchive"
    assert backup.RESTORE in module.router.commands
    assert (
        await module.set_backup_delete(
            module.hash, {"file": "router-20991231-120000.tar.gz"}
        )
        is None
    )
    assert len(module.backups()) == 1


@pytest.mark.asyncio
async def test_reboot_and_internet(module):
    """internet/WAN readings, restart now and on a schedule, restarts planned
    elsewhere are shown"""
    from fhempy.lib.openwrt import power

    module.router.cron = "0 5 * * 0 reboot\n# 0 3 * * * reboot"
    await module.update()
    r = readings()
    assert r["internet"] == "ok" and r["wan_state"] == "up"
    assert r["router_uptime"] == "0h 16min" and r["reboot_schedule"] == "none"
    page = module.detail_html()
    assert "Internet reachable" in page and "Restart Sun 05:00" in page
    module.router.internet = False
    await module.update()
    assert readings()["internet"] == "down"
    assert "not reachable" in module.detail_html()
    assert (
        await module.set_reboot_schedule(
            module.hash, {"time": "4:30", "weekdays": "sat,sun"}
        )
        is None
    )
    assert "30 4 * * 6,0 sleep 70" in module.router.cron
    assert "0 5 * * 0 reboot" in module.router.cron
    await module.update()
    assert readings()["reboot_schedule"] == "Sat Sun 04:30"
    assert "time:" in await module.set_reboot_schedule(module.hash, {"time": "late"})
    assert await module.set_reboot_schedule(module.hash, {"time": "off"}) is None
    assert power.CRON_MARK not in module.router.cron
    assert await module.set_reboot(module.hash, {}) is None
    assert power.REBOOT in module.router.commands


@pytest.mark.asyncio
async def test_sqm(module):
    """SQM queues of LuCI are read and switched; without one fhempy makes one
    for the WAN port"""
    from fhempy.lib.openwrt import sqm

    await module.update()
    assert "sqm_install" in module.detail_html()
    assert readings()["sqm"] == "missing"
    assert "sqm_install" in await module.set_sqm(module.hash, {"state": "on"})
    assert await module.set_sqm_install(module.hash, {}) is None
    assert sqm.INSTALL in module.router.commands
    module.router.sqm = True
    await module.update()
    assert "download=" in await module.set_sqm(module.hash, {"state": "on"})
    assert "Mbit" in await module.set_sqm(
        module.hash, {"state": "on", "download": "fast", "upload": "1"}
    )
    assert (
        await module.set_sqm(
            module.hash, {"state": "on", "download": "90", "upload": "36,5"}
        )
        is None
    )
    own = module.router.uci["sqm"]["fh_sqm"]
    assert own["interface"] == "wan" and own["qdisc"] == "cake"
    assert own["download"] == "90000" and own["upload"] == "36500"
    assert sqm.RESTART in module.router.commands
    r = readings()
    assert r["sqm"] == "on" and r["sqm_upload_mbit"] == 36.5
    # a queue from LuCI is used instead
    module.router.uci["sqm"] = {
        "eth1": {
            ".type": "queue",
            "enabled": "0",
            "interface": "eth1",
            "download": "50000",
            "upload": "10000",
            "qdisc": "cake",
        }
    }
    await module.update()
    page = module.detail_html()
    assert "↓ 50 Mbit/s" in page and readings()["sqm"] == "off"
    assert await module.set_sqm(module.hash, {"state": "on"}) is None
    assert module.router.uci["sqm"]["eth1"]["enabled"] == "1"
    assert "fh_sqm" not in module.router.uci["sqm"]
    assert await module.set_sqm(module.hash, {"state": "off"}) is None
    assert module.router.uci["sqm"]["eth1"]["enabled"] == "0"


@pytest.mark.asyncio
async def test_wake_on_lan(module):
    """offline devices get Wake up in their menu, etherwake is installed when
    missing, targets of LuCI's Wake on LAN are shown"""
    from fhempy.lib.openwrt import wol

    await module.update()
    assert not module.clients[TV].get("online")
    page = module.detail_html()
    # without etherwake: no menu item, offered in More functions
    assert f"wake {TV}" not in page and "wol_install" in page
    assert "wol_install" in await module.set_wake(module.hash, {"device": TV})
    assert await module.set_wol_install(module.hash, {}) is None
    assert wol.INSTALL in module.router.commands
    page = module.detail_html()
    assert f"wake {TV}" in page and f"wake {PHONE}" not in page
    assert "wol_install" not in page
    assert await module.set_wake(module.hash, {"device": TV}) is None
    assert wol.wake_command("br-lan", TV) in module.router.commands
    assert readings()["wake_last"]
    module.router.uci["etherwake"] = {
        "cfg01": {".type": "target", "name": "NAS", "mac": "AA:BB:CC:DD:EE:09"}
    }
    await module.update()
    assert "Wake-on-LAN" in module.detail_html()
    assert await module.set_wake(module.hash, {"device": "nas"}) is None
    assert wol.wake_command("br-lan", "aa:bb:cc:dd:ee:09") in module.router.commands
    assert "Unknown device" in await module.set_wake(module.hash, {"device": "x"})


@pytest.mark.asyncio
async def test_wifi_schedule(module):
    """times for the normal Wi-Fi by cron, guest Wi-Fis untouched, schedules
    of the wifischedule package and the crontab are shown"""
    from fhempy.lib.openwrt import wifitime

    module.router.uci["wifi_schedule"] = {
        "global": {".type": "global", "enabled": "1"},
        "Kids": {
            ".type": "entry",
            "enabled": "1",
            "daysofweek": "Monday Friday",
            "starttime": "07:00",
            "stoptime": "21:00",
        },
    }
    module.router.cron = "0 1 * * * wifi down"
    await module.update()
    page = module.detail_html()
    assert (
        "Wi-Fi times" in page and "Wifi Schedule Kids: Mon Fri on 07:00-21:00" in page
    )
    assert "0 1 * * * wifi down" in page
    assert readings()["wifi_schedule"] == "none"
    ifaces = wifitime.main_ifaces(module.uci)
    assert ifaces and not any(i.startswith("fh") for i in ifaces)
    assert (
        await module.set_wifi_schedule(
            module.hash, {"on": "06:30-23:00", "weekdays": "mon,tue"}
        )
        is None
    )
    assert "30 6 * * 1,2 uci set wireless." in module.router.cron
    assert "0 23 * * 1,2" in module.router.cron
    assert "0 1 * * * wifi down" in module.router.cron
    assert readings()["wifi_schedule"] == "Mon Tue 06:30-23:00"
    assert "on:" in await module.set_wifi_schedule(module.hash, {"on": "late"})
    # removed while the Wi-Fi is off: it comes back on
    module.router.uci["wireless"][ifaces[0]]["disabled"] = "1"
    await module.update()
    assert await module.set_wifi_schedule(module.hash, {"on": "none"}) is None
    assert wifitime.CRON_MARK not in module.router.cron
    assert any(
        c.startswith(f"uci set wireless.{ifaces[0]}.disabled=0")
        for c in module.router.commands
    )


@pytest.mark.asyncio
async def test_more_functions(module):
    """functions without their package are not shown as cards, only listed
    in More functions with package and free flash; nothing is installed
    without a click"""
    await module.update()
    page = module.detail_html()
    assert "More functions" in page and "free flash 14.0 MB" in page
    for command in ("usage_install", "adblock_install", "ddns_install", "sqm_install"):
        assert command in page
    assert "sqm on" not in page
    assert not any("install" in c for c in module.router.commands if "opkg" in c)
    # all there: the card is gone
    r = module.router
    r.nlbw, r.sqm, r.ddnsrun, r.etherwake = {}, True, "", True
    r.tools.add("owut")
    r.adblock = "@@ adblock 1 1\n"
    await module.update()
    assert "More functions" not in module.detail_html()


@pytest.mark.asyncio
async def test_parallel_saves(module, tmp_path):
    """background tasks (reconnect, usage, updates, ...) save the state at the
    same time: no save may take another one's temporary file away and the
    newest state must win"""
    import asyncio
    import json

    async def save(i):
        module.config["counter"] = i
        await module.save_config()

    await asyncio.gather(*(save(i) for i in range(30)))
    state = tmp_path / module.state_file()
    assert json.loads(state.read_text())["counter"] == 29
    assert not list(state.parent.glob("*.tmp"))
