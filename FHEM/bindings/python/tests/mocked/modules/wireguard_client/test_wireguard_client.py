import asyncio
import base64
import json
import re
import logging
import time

import pytest
import pytest_asyncio
from tests.utils import mock_fhem

from fhempy.lib.core import notify
from fhempy.lib.pkg_installer import check_and_install_dependencies
from fhempy.lib.wireguard import helper, keys
from fhempy.lib.wireguard_client import conf, services, wireguard_client

logger = logging.getLogger(__name__)

NAME = "vpn_site"
LOCAL = ["192.168.1.0/24"]
SERVER_KEY = keys.public_key(keys.private_key())
CLIENT_KEY = keys.private_key()
PSK = keys.preshared_key()


def fritzbox_conf(allowed="192.168.178.0/24, 0.0.0.0/0", extra=""):
    return (
        "[Interface]\n"
        f"PrivateKey = {CLIENT_KEY}\n"
        "Address = 192.168.178.201/24\n"
        "DNS = 192.168.178.1, fritz.box\n"
        f"{extra}"
        "\n[Peer]\n"
        f"PublicKey = {SERVER_KEY}\n"
        f"PresharedKey = {PSK}\n"
        f"AllowedIPs = {allowed}\n"
        "Endpoint = abc123.myfritz.net:58211\n"
        "PersistentKeepalive = 25\n"
    )


def readings():
    return mock_fhem.readings.get(NAME, {})


async def wait_for(condition, timeout=10):
    for _ in range(int(timeout * 50)):
        if condition():
            return
        await asyncio.sleep(0.02)
    raise AssertionError(f"condition not reached, readings: {readings()}")


def b64(text):
    return base64.b64encode(text.encode()).decode()


# --- configuration parser ---


def test_parse_fritzbox_conf():
    parsed = conf.parse(fritzbox_conf())
    assert parsed["private_key"] == CLIENT_KEY
    assert parsed["addresses"] == ["192.168.178.201/24"]
    # search domain fritz.box is not a DNS server
    assert parsed["dns"] == ["192.168.178.1"]
    assert parsed["peer"]["host"] == "abc123.myfritz.net"
    assert parsed["peer"]["port"] == 58211
    assert parsed["peer"]["preshared_key"] == PSK
    assert conf.wants_all_traffic(parsed)
    assert conf.remote_networks(parsed) == ["192.168.178.0/24"]
    # base64 like the device page sends it
    assert conf.parse(b64(fritzbox_conf())) == parsed


def test_parse_only_default_route_uses_address_network():
    parsed = conf.parse(fritzbox_conf(allowed="0.0.0.0/0, ::/0"))
    assert conf.remote_networks(parsed) == ["192.168.178.0/24"]
    assert conf.remote_networks(parsed, "10.1.0.0/16, 10.2.0.5/24") == [
        "10.1.0.0/16",
        "10.2.0.0/24",
    ]


def test_parse_ignores_commands_and_ipv6_endpoint():
    text = fritzbox_conf(
        extra="PostUp = rm -rf /\nTable = off\nListenPort = 51820\n"
    ).replace("abc123.myfritz.net:58211", "[2001:db8::1]:51820")
    parsed = conf.parse(text)
    assert sorted(parsed["ignored"]) == ["listenport", "postup", "table"]
    assert parsed["peer"]["host"] == "2001:db8::1"
    # keepalive missing: default
    parsed = conf.parse(text.replace("PersistentKeepalive = 25\n", ""))
    assert parsed["peer"]["keepalive"] == conf.DEFAULT_KEEPALIVE


@pytest.mark.parametrize(
    "text, error",
    [
        ("", "empty"),
        ("hello world", "not a WireGuard"),
        ("[Interface]\nPrivateKey = abc\n", "no \\[Peer\\]"),
        (fritzbox_conf().replace(CLIENT_KEY, "abc"), "PrivateKey"),
        (
            fritzbox_conf().replace("Endpoint = abc123.myfritz.net:58211\n", ""),
            "Endpoint",
        ),
        (fritzbox_conf() + "\n[Peer]\nPublicKey = " + SERVER_KEY + "\n", "several"),
        (fritzbox_conf().replace("myfritz.net:58211", "myfritz.net:0"), "port"),
        (fritzbox_conf().replace("abc123.myfritz.net", "a;b"), "Invalid address"),
        (
            fritzbox_conf().replace("Address = 192.168.178.201/24", "Address = x"),
            "address",
        ),
    ],
)
def test_parse_errors(text, error):
    with pytest.raises(conf.ConfError, match=error):
        conf.parse(text)


def test_overlaps():
    assert conf.overlaps(["192.168.1.0/24", "10.0.0.0/24"], LOCAL) == [
        ("192.168.1.0/24", "192.168.1.0/24")
    ]
    assert conf.overlaps(["fd00::/64"], LOCAL) == []


def test_interface_name():
    assert wireguard_client.interface_name("vpn_Ferienhaus-2") == "wgcvpnferienhau"
    assert wireguard_client.interface_name("___") == "wgc0"
    assert helper.CLIENT_INTERFACE.match(wireguard_client.interface_name("x" * 40))


# --- root helper ---


def helper_input(**changes):
    data = {
        "interface": "wgcsite",
        "private_key": CLIENT_KEY,
        "addresses": ["10.99.7.3/32"],
        "dns": ["192.168.178.1"],
        "share_network": True,
        "remote_networks": ["192.168.178.0/24"],
        "peer": {
            "public_key": SERVER_KEY,
            "preshared_key": PSK,
            "host": "home.example.com",
            "port": 51820,
            "allowed_ips": ["192.168.178.0/24", "10.99.7.0/24"],
            "keepalive": 25,
        },
    }
    data.update(changes)
    return data


def test_helper_render():
    config = helper.client_check_config(helper_input())
    text = helper.client_render(config, "eth0", resolvconf=True)
    assert "Address = 10.99.7.3/32" in text
    assert "DNS = 192.168.178.1" in text
    assert "Endpoint = home.example.com:51820" in text
    assert "AllowedIPs = 192.168.178.0/24, 10.99.7.0/24" in text
    assert "PostUp = iptables -t nat -I POSTROUTING -o %i -j MASQUERADE" in text
    assert (
        "PostUp = iptables -t nat -I POSTROUTING -s 192.168.178.0/24 -o eth0 "
        "-j MASQUERADE" in text
    )
    assert "PostDown = iptables -D FORWARD -i %i -j ACCEPT" in text
    # without resolvconf wg-quick would fail with DNS
    assert "DNS =" not in helper.client_render(config, "eth0", resolvconf=False)
    plain = helper.client_render(
        helper.client_check_config(helper_input(share_network=False))
    )
    assert "PostUp" not in plain
    v6 = helper_input()
    v6["peer"]["host"] = "2001:db8::1"
    assert "Endpoint = [2001:db8::1]:51820" in helper.client_render(
        helper.client_check_config(v6)
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"interface": "wgfhempy"},
        {"interface": "wgc../../x"},
        {"private_key": "bad"},
        {"addresses": []},
        {"addresses": ["10.0.0.1/24\nPostUp = id"]},
        {"dns": ["1.1.1.1; id"]},
        {"share_network": "yes"},
        {"mtu": 10},
        {"peer": {**helper_input()["peer"], "host": "x.example.com\nPostUp=id"}},
        {"peer": {**helper_input()["peer"], "port": 0}},
        {"peer": {**helper_input()["peer"], "allowed_ips": []}},
        {"peer": {**helper_input()["peer"], "allowed_ips": ["0.0.0.0/0 x"]}},
    ],
)
def test_helper_rejects(changes):
    with pytest.raises(helper.Invalid):
        helper.client_check_config(helper_input(**changes))


def test_helper_commands_check_interface():
    with pytest.raises(helper.Invalid):
        helper.client_config_path("wgfhempy")
    assert helper.client_config_path("wgcsite") == "/etc/wireguard/wgcsite.conf"


# --- module ---


class FakeHelper:
    """sudo fhempy-wireguard-client"""

    def __init__(self):
        self.applied = []
        self.running = False
        self.handshake = 0
        self.calls = []
        self.connects = 0
        self.fail_apply = None
        self.version = str(helper.HELPER_VERSION)
        self.export = fritzbox_conf()
        self.other = []
        self.other_running = {"wg0": True}
        self.tunnels = [
            {"name": "wg0", "endpoint": "home.example.com:51820", "running": True},
            {"name": "wg1", "endpoint": "other.example.com:51820", "running": True},
        ]
        self.vpn_addresses = set()
        self.hotspot = None
        self.delays = []
        self.powers = []
        self.wifi = {
            "interface": "wlan0",
            "free": True,
            "reason": "",
            "hotspots": [{"kind": "networkmanager", "name": "MyAP", "ssid": "Old AP"}],
        }

    async def run(self, args, stdin=None, limit=120):
        args = [str(a) for a in args]
        self.calls.append(args)
        if helper.INSTALL_PATH not in args:
            return 127, "program not found"
        cmd = args[args.index(helper.INSTALL_PATH) + 1 :]
        if cmd == ["version"]:
            return 0, f"{self.version}\n"
        if cmd == ["client-apply"]:
            if self.fail_apply:
                return 1, self.fail_apply
            self.applied.append(helper.client_check_config(json.loads(stdin)))
            self.running = True
            return 0, ""
        if cmd[0] == "client-status" and not helper.CLIENT_INTERFACE.match(cmd[1]):
            if not self.other_running.get(cmd[1]):
                return 3, "not running"
            return 0, (
                f"PRIV\tPUB\t0\toff\n{SERVER_KEY}\t{PSK}\t198.51.100.4:58211\t"
                f"192.168.178.0/24\t{self.handshake}\t4200000\t1300000\t25\n"
            )
        if cmd[0] == "client-status":
            if not self.running:
                return 3, "not running"
            return 0, (
                f"PRIV\tPUB\t0\toff\n{SERVER_KEY}\t{PSK}\t198.51.100.4:58211\t"
                f"192.168.178.0/24\t{self.handshake}\t4200000\t1300000\t25\n"
            )
        if cmd == ["client-list"]:
            return 0, json.dumps(self.tunnels)
        if cmd[0] == "client-export":
            if cmd[1] != "wg0":
                return 1, f"no tunnel {cmd[1]}"
            return 0, self.export
        if cmd[0] in (
            "client-stop-other",
            "client-start-other",
            "client-restart-other",
            "client-restore",
        ):
            self.other.append(cmd)
            self.other_running[cmd[1]] = cmd[0] != "client-stop-other"
            return 0, ""
        if cmd == ["client-wifi"]:
            return 0, json.dumps(self.wifi)
        if cmd == ["client-hotspot-up"]:
            self.hotspot = json.loads(stdin)
            return 0, ""
        if cmd[0] == "client-hotspot-delay":
            self.delays.append(cmd[1:])
            return 0, ""
        if cmd[0] == "client-hotspot-power":
            self.powers.append(cmd[1:])
            return 0, ""
        if cmd == ["client-hotspot-down"]:
            self.hotspot = None
            return 0, ""
        if cmd[0] == "client-check":
            ok = cmd[2] in self.vpn_addresses
            return 0, json.dumps({"in_set": ok, "routed": ok})
        if cmd[0] == "client-connect":
            self.connects += 1
            self.running = True
            return 0, ""
        if cmd[0] in ("client-disconnect", "client-remove"):
            self.running = False
            return 0, ""
        return 1, "unknown"


@pytest_asyncio.fixture
async def module(mocker, tmp_path, monkeypatch):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes.pop(NAME, None)
    monkeypatch.chdir(tmp_path)
    fake = FakeHelper()
    installed = tmp_path / "fhempy-wireguard"
    installed.write_text("")
    mocker.patch.object(helper, "INSTALL_PATH", str(installed))
    # tunnels set up by hand which fhempy can take over
    etc = tmp_path / "etc-wireguard"
    etc.mkdir()
    (etc / "wg0.conf").write_text(fritzbox_conf())
    mocker.patch.object(helper, "CONFIG_DIR", str(etc))
    mocker.patch.object(wireguard_client, "run_command", fake.run)
    mocker.patch.object(wireguard_client, "is_root", lambda: False)
    mocker.patch.object(wireguard_client, "tool", lambda name: "/usr/bin/" + name)
    mocker.patch.object(wireguard_client, "local_networks", lambda exclude: LOCAL)
    mocker.patch.object(wireguard_client, "SETUP_INTERVAL", 0.02)
    published = []

    async def publish(hash, key, title, message="", **fields):
        published.append((key, title))

    async def withdraw(hash, key):
        published.append(("withdraw", key))

    mocker.patch.object(notify, "publish", publish)
    mocker.patch.object(notify, "withdraw", withdraw)
    # no downloads of the v2fly domain lists
    mocker.patch.object(
        services.Catalog, "update", mocker.AsyncMock(return_value=False)
    )
    mod = wireguard_client.wireguard_client(logger)
    mod.fake = fake
    mod.published = published
    await mod.Define({"NAME": NAME, "FHEMPYTYPE": "wireguard_client"}, [], {})
    await wait_for(lambda: mod.helper_problem == "")
    yield mod
    await mod.Undefine(mod.hash)


@pytest.mark.asyncio
async def test_waits_for_configuration(module):
    # a tunnel set up by hand was found
    await wait_for(lambda: readings().get("state", "").startswith("found wg0"))
    page = module.detail_html()
    assert "Connect to a VPN server" in page and "BarcodeDetector" in page
    assert "Import a configuration" in await module.set_connect(module.hash, {})
    assert "not a WireGuard" in await module.set_import(module.hash, {"config": "x"})


@pytest.mark.asyncio
async def test_import_and_connect(module):
    module.fake.handshake = int(time.time())
    assert await module.set_import(module.hash, {"config": b64(fritzbox_conf())}) == ""
    applied = module.fake.applied[-1]
    assert applied["interface"] == "wgcvpnsite"
    # split tunnel: only the remote network, no DNS of the other side
    assert applied["peer"]["allowed_ips"] == ["192.168.178.0/24"]
    assert applied["dns"] == []
    assert applied["share_network"] is False
    assert applied["peer"]["host"] == "abc123.myfritz.net"
    await wait_for(lambda: readings().get("state") == "connected")
    assert readings()["received_mb"] == 4.2
    assert readings()["server"] == "abc123.myfritz.net:58211"
    assert readings()["remote_networks"] == "192.168.178.0/24"
    assert readings()["problem"] == "none"
    page = module.detail_html()
    assert "would send all traffic" in page
    assert "Import another configuration" in page
    shown = await module.get_config(module.hash, {})
    assert CLIENT_KEY not in shown and "(hidden)" in shown
    # the key file is private
    path = module.state_file()
    import os
    import stat

    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


@pytest.mark.asyncio
async def test_full_tunnel_and_share(module, mocker):
    await module.set_import(module.hash, {"config": b64(fritzbox_conf())})
    module._attr_traffic = "all"
    module.set_attr_traffic(module.hash)
    await wait_for(
        lambda: module.fake.applied[-1]["peer"]["allowed_ips"] == ["0.0.0.0/0"]
    )
    assert module.fake.applied[-1]["dns"] == ["192.168.178.1"]
    module._attr_traffic = "remote"
    module._attr_share_network = "on"
    module.set_attr_share_network(module.hash)
    await wait_for(lambda: module.fake.applied[-1]["share_network"])
    assert module.fake.applied[-1]["remote_networks"] == ["192.168.178.0/24"]
    assert "static route" in module.detail_html()


@pytest.mark.asyncio
async def test_overlapping_network_left_out(module):
    text = fritzbox_conf(allowed="192.168.1.0/24, 10.99.7.0/24").replace(
        "192.168.178.201/24", "10.99.7.3/32"
    )
    await module.set_import(module.hash, {"config": text})
    assert module.fake.applied[-1]["peer"]["allowed_ips"] == ["10.99.7.0/24"]
    assert "same as the local network 192.168.1.0/24" in readings()["problem"]
    assert "same as the local network" in module.detail_html()


@pytest.mark.asyncio
async def test_reconnects_dead_tunnel_and_notifies(module, mocker):
    mocker.patch.object(wireguard_client, "CONNECT_GRACE", 0)
    mocker.patch.object(wireguard_client, "NOTIFY_AFTER", 0)
    module.fake.handshake = int(time.time()) - 600
    await module.set_import(module.hash, {"config": fritzbox_conf()})
    await wait_for(lambda: module.fake.connects >= 1)
    await wait_for(lambda: readings().get("state") == "no connection, retrying")
    await wait_for(lambda: module.published and module.published[0][0] == "down")
    assert module.connection_errors.is_failing_any()
    # the server answers again
    module.fake.handshake = int(time.time())
    await module.set_reconnect(module.hash, {})
    await wait_for(lambda: readings().get("state") == "connected")
    await wait_for(lambda: ("withdraw", "down") in module.published)


@pytest.mark.asyncio
async def test_disconnect_connect_remove(module):
    module.fake.handshake = int(time.time())
    await module.set_import(module.hash, {"config": fritzbox_conf()})
    assert await module.set_disconnect(module.hash, {}) == ""
    assert readings()["state"] == "disconnected"
    assert ["client-disconnect", "wgcvpnsite"] == module.fake.calls[-1][-2:]
    assert not module.fake.running
    assert "Connect</button>" in module.detail_html()
    applied = len(module.fake.applied)
    assert await module.set_connect(module.hash, {}) == ""
    assert len(module.fake.applied) == applied + 1
    await wait_for(lambda: readings().get("state") == "connected")
    assert await module.set_remove(module.hash, {}) == ""
    assert ["client-remove", "wgcvpnsite"] in [c[-2:] for c in module.fake.calls]
    assert module.config == {}


@pytest.mark.asyncio
async def test_apply_error(module):
    module.fake.fail_apply = "wg-quick: resolving abc123.myfritz.net failed"
    error = await module.set_import(module.hash, {"config": fritzbox_conf()})
    assert "resolving" in error
    assert readings()["state"].startswith("error:")


@pytest.mark.asyncio
async def test_keeps_config_after_restart(module):
    await module.set_import(module.hash, {"config": fritzbox_conf()})
    await module.Undefine(module.hash)
    mod = wireguard_client.wireguard_client(logger)
    await mod.Define({"NAME": NAME, "FHEMPYTYPE": "wireguard_client"}, [], {})
    await wait_for(lambda: mod.config)
    assert mod.config["peer"]["public_key"] == SERVER_KEY
    await mod.Undefine(mod.hash)


@pytest.mark.asyncio
async def test_adopt_uses_tunnel_as_it_is(module):
    await wait_for(lambda: module.found)
    assert readings()["state"].startswith("found wg0, wg1")
    page = module.detail_html()
    assert "VPN connections on this computer" in page and "adopt wg0" in page
    assert "no tunnel wg9" in await module.set_adopt(module.hash, {"name": "wg9"})
    module.fake.handshake = int(time.time())
    assert await module.set_adopt(module.hash, {"name": "wg0"}) == ""
    # kept running, not stopped, nothing written
    assert module.fake.other == [["client-start-other", "wg0"]]
    assert module.fake.applied == []
    assert module.config["external"] == "wg0" and module.interface == "wg0"
    await wait_for(lambda: readings().get("state") == "connected")
    assert readings()["routed"] == "192.168.178.0/24, 0.0.0.0/0"
    page = module.detail_html()
    assert "used as it is" in page and "Let fhempy manage it" in page
    assert "Only some services" not in page
    assert "set manage first" in await module.set_route(module.hash, {"what": "all"})
    assert "set manage first" in await module.set_hotspot(module.hash, {})
    assert "/etc/wireguard/wg0.conf" in await module.get_config(module.hash, {})
    assert "already" in await module.set_adopt(module.hash, {"name": "wg0"})
    # reconnect restarts it, disconnect stops it
    await module.set_reconnect(module.hash, {})
    assert module.fake.other[-1] == ["client-restart-other", "wg0"]
    assert await module.set_disconnect(module.hash, {}) == ""
    assert module.fake.other[-1] == ["client-stop-other", "wg0"]
    assert await module.set_connect(module.hash, {}) == ""
    assert module.fake.other[-1] == ["client-start-other", "wg0"]
    # remove: fhempy forgets it, the tunnel stays
    assert await module.set_remove(module.hash, {}) == ""
    assert module.fake.other[-1] == ["client-start-other", "wg0"]
    assert module.config == {}


@pytest.mark.asyncio
async def test_manage_takes_tunnel_over(module):
    await wait_for(lambda: module.found)
    assert await module.set_adopt(module.hash, {"name": "wg0"}) == ""
    assert await module.set_manage(module.hash, {}) == ""
    assert module.fake.other[-1] == ["client-stop-other", "wg0"]
    assert module.config["adopted"] == "wg0" and not module.external
    # no second tunnel: fhempy writes wg0 itself now
    assert module.interface == "wg0"
    assert module.fake.applied[-1]["interface"] == "wg0"
    assert module.fake.applied[-1]["peer"]["host"] == "abc123.myfritz.net"
    assert "already" in await module.set_manage(module.hash, {})


@pytest.mark.asyncio
async def test_manage_not_adopted_again_meanwhile(module):
    """the startup (after the setup) looks for running tunnels while manage
    has emptied the config: it must not adopt the old tunnel again"""
    await wait_for(lambda: module.found)
    assert await module.set_adopt(module.hash, {"name": "wg0"}) == ""
    module.found = [{"name": "wg0", "running": True}]
    run_helper = module.run_helper

    async def racing(*cmd, **kw):
        if cmd[0] == "client-stop-other":
            await module.adopt_found()
        return await run_helper(*cmd, **kw)

    module.run_helper = racing
    assert await module.set_manage(module.hash, {}) == ""
    assert module.interface == "wg0" and not module.external
    assert module.fake.applied[-1]["interface"] == "wg0"
    assert not module.managing


@pytest.mark.asyncio
async def test_notes_can_be_hidden(module):
    await module.set_import(
        module.hash, {"config": fritzbox_conf(extra="Table = off\n")}
    )
    page = module.detail_html()
    assert "would send all traffic" in page and "Not taken over" in page
    keys = re.findall(r"dismiss ([0-9a-f]{12})", page)
    assert len(keys) == 2
    for key in keys:
        assert await module.set_dismiss(module.hash, {"note": key}) == ""
    page = module.detail_html()
    assert "would send all traffic" not in page and "Not taken over" not in page
    assert "unknown" in await module.set_dismiss(module.hash, {"note": "x; y"})
    # a new configuration shows them again
    await module.set_import(
        module.hash, {"config": fritzbox_conf(extra="Table = off\n")}
    )
    assert "would send all traffic" in module.detail_html()
    # only when just the remote network goes through the VPN
    module._attr_traffic = "devices"
    assert "would send all traffic" not in module.detail_html()


def site_conf():
    """a site of the fhempy module wireguard with internet of its devices
    through home (Table = off, routes and rules in PostUp)"""
    return (
        f"[Interface]\nPrivateKey = {CLIENT_KEY}\nAddress = 10.99.7.2/32\n"
        "Table = off\n"
        "PostUp = sysctl -q -w net.ipv4.ip_forward=1\n"
        "PostUp = ip route add 10.99.7.0/24 dev %i\n"
        "PostUp = ip route add  192.168.50.0/24 dev %i\n"
        "PostUp = ip route add default dev %i table 51821\n"
        "PostUp = ip rule add iif eth0 table 51821 priority 101\n"
        "PostDown = ip rule del iif eth0 table 51821 priority 101\n"
        f"\n[Peer]\nPublicKey = {SERVER_KEY}\nAllowedIPs = 0.0.0.0/0\n"
        "Endpoint = home.example.com:51820\n"
    )


def test_parse_routes_of_postup():
    config = conf.parse(site_conf())
    assert config["routes"] == ["10.99.7.0/24", "192.168.50.0/24"]
    assert config["device_rules"] == {"all": True, "addresses": []}
    assert conf.remote_networks(config) == ["10.99.7.0/24", "192.168.50.0/24"]
    plain = conf.parse(fritzbox_conf())
    assert plain["routes"] == [] and "device_rules" not in plain


@pytest.mark.asyncio
async def test_manage_site_with_routes_in_postup(module):
    """the routes of the PostUp commands are the networks there: managing
    works without attr remote_networks"""
    await wait_for(lambda: module.found)
    module.fake.export = site_conf()
    assert await module.set_adopt(module.hash, {"name": "wg0"}) == ""
    page = module.detail_html()
    assert "fhempy keeps this" in page
    assert "Not taken over" not in page
    assert await module.set_manage(module.hash, {}) == ""
    applied = module.fake.applied[-1]
    # via_home: the internet of the devices goes through the VPN
    assert module._attr_traffic == "devices"
    assert applied["devices"] == {"addresses": []}
    assert applied["peer"]["allowed_ips"] == ["0.0.0.0/0"]
    assert applied["remote_networks"] == ["10.99.7.0/24", "192.168.50.0/24"]
    assert not module.external
    page = module.detail_html()
    assert "Devices of this network" in page
    # handed over on purpose: no notes about the old configuration
    assert "Not taken over" not in page and "would send all" not in page


def test_parse_single_devices_of_postup():
    text = site_conf().replace("iif eth0", "from 192.168.2.50")
    assert conf.parse(text)["device_rules"] == {
        "all": False,
        "addresses": ["192.168.2.50"],
    }


def test_helper_devices_render():
    data = helper_input(
        share_network=False,
        devices={"addresses": ["192.168.2.50"]},
        peer={**helper_input()["peer"], "allowed_ips": ["0.0.0.0/0"]},
    )
    config = helper.client_check_config(data)
    nft = helper.client_nft(config)
    assert "ip saddr { 192.168.2.50 } ip daddr != {" in nft
    text = helper.client_render(config, "eth0")
    assert "Table = off" in text and "rp_filter=2" in text
    assert "POSTROUTING -o %i -j MASQUERADE" in text
    # not shared: the other side gets only answers, no NAT into this network
    assert "FORWARD -i %i -m conntrack --ctstate RELATED,ESTABLISHED" in text
    assert "-o eth0 -j MASQUERADE" not in text.replace("! --src-type", "")
    everyone = helper.client_check_config({**data, "devices": {"addresses": []}})
    assert "ip saddr" not in helper.client_nft(everyone)
    with pytest.raises(helper.Invalid):
        helper.client_check_config({**data, "devices": {"addresses": ["1.2.3.4; x"]}})
    with pytest.raises(helper.Invalid):
        helper.client_check_config(
            {**data, "peer": {**data["peer"], "allowed_ips": ["10.0.0.0/8"]}}
        )


@pytest.mark.asyncio
async def test_traffic_devices(module):
    await module.set_import(module.hash, {"config": fritzbox_conf()})
    assert await module.set_route(module.hash, {"what": "devices"}) == ""
    module._attr_traffic = "devices"
    module._attr_devices = "192.168.1.50, x"
    await module.apply()
    assert module.fake.applied[-1]["devices"] == {"addresses": ["192.168.1.50"]}
    page = module.detail_html()
    assert "Devices of this network" in page and "Only these devices" in page


@pytest.mark.asyncio
async def test_manage_error_stays_on_page(module):
    await wait_for(lambda: module.found)
    module.fake.export = fritzbox_conf(allowed="0.0.0.0/0").replace("/24", "/32")
    assert await module.set_adopt(module.hash, {"name": "wg0"}) == ""
    error = await module.set_manage(module.hash, {})
    assert "no remote network" in error
    assert "Managing it did not work" in module.detail_html()
    assert module.external == "wg0"


@pytest.mark.asyncio
async def test_manage_fails_restores_old_tunnel(module):
    await wait_for(lambda: module.found)
    assert await module.set_adopt(module.hash, {"name": "wg0"}) == ""
    module.fake.fail_apply = "wg-quick failed"
    error = await module.set_manage(module.hash, {})
    assert "wg0 runs again" in error
    assert [c[0] for c in module.fake.other[-2:]] == [
        "client-stop-other",
        "client-restore",
    ]
    assert module.config["external"] == "wg0"
    module.fake.export = "[Interface]\n"
    assert "can't be used" in await module.set_manage(module.hash, {})


@pytest.mark.asyncio
async def test_running_tunnel_is_used_by_itself(module):
    """define on a computer with one running connection (e.g. a site set
    up by the wireguard module): it is simply used further"""
    await module.Undefine(module.hash)
    module.fake.tunnels = module.fake.tunnels[:1]
    module.fake.handshake = int(time.time())
    mod = wireguard_client.wireguard_client(logger)
    await mod.Define({"NAME": NAME, "FHEMPYTYPE": "wireguard_client"}, [], {})
    await wait_for(lambda: mod.config.get("external") == "wg0")
    await wait_for(lambda: readings().get("state") == "connected")
    assert module.fake.other == [["client-start-other", "wg0"]]
    assert module.fake.applied == []
    await mod.Undefine(mod.hash)


def test_helper_finds_tunnels_set_up_by_hand(tmp_path, mocker, capsys):
    mocker.patch.object(helper, "CONFIG_DIR", str(tmp_path))
    mocker.patch.object(helper, "output", lambda args: (1, ""))
    client = "[Interface]\nPrivateKey = x\n[Peer]\nEndpoint = vpn.example.com:51820\n"
    (tmp_path / "wg0.conf").write_text(client)
    (tmp_path / "wg1.conf").write_text("[Interface]\nListenPort = 1\n[Peer]\n")
    (tmp_path / "wgcsite.conf").write_text(client)
    (tmp_path / "evil.conf").symlink_to(tmp_path / "wg0.conf")
    helper.client_cmd_list()
    assert json.loads(capsys.readouterr().out) == [
        {"name": "wg0", "endpoint": "vpn.example.com:51820", "running": False}
    ]
    helper.client_cmd_export("wg0")
    assert capsys.readouterr().out == client
    # wgfhempy: the server of the wireguard module here is no connection
    (tmp_path / "wgfhempy.conf").write_text("[Interface]\nListenPort = 51820\n[Peer]\n")
    for name in ("wg1", "evil", "../wg0", "wgfhempy", "wgcsite"):
        with pytest.raises((helper.Invalid, SystemExit)):
            helper.client_cmd_export(name)
    with pytest.raises(helper.Invalid):
        helper.any_tunnel("wgfhempy")
    assert helper.any_tunnel("wgcsite") == "wgcsite"
    assert helper.any_tunnel("wg0") == "wg0"


def test_helper_finds_site_set_up_by_wireguard_module(tmp_path, mocker, capsys):
    """add_site of the wireguard module sets up wgfhempy as a connection to
    the server: it can be used"""
    mocker.patch.object(helper, "CONFIG_DIR", str(tmp_path))
    mocker.patch.object(helper, "output", lambda args: (0, ""))
    site = "[Interface]\nPrivateKey = x\n[Peer]\nEndpoint = home.example.com:51820\n"
    (tmp_path / "wgfhempy.conf").write_text(site)
    helper.client_cmd_list()
    assert json.loads(capsys.readouterr().out) == [
        {"name": "wgfhempy", "endpoint": "home.example.com:51820", "running": True}
    ]
    helper.client_cmd_export("wgfhempy")
    assert capsys.readouterr().out == site


@pytest.mark.asyncio
async def test_outdated_helper(module):
    """the helper of the VPN server before version 3 has no client-*
    commands: setup again"""
    module.fake.version = "2"
    assert not await module.check_helper()
    assert module.helper_problem == "helper is outdated"
    assert "One-time setup needed" in module.detail_html()


@pytest.mark.asyncio
async def test_setup_needed(mocker, tmp_path, monkeypatch):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    monkeypatch.chdir(tmp_path)
    fake = FakeHelper()
    missing = tmp_path / "fhempy-wireguard"
    mocker.patch.object(helper, "INSTALL_PATH", str(missing))
    mocker.patch.object(wireguard_client, "run_command", fake.run)
    mocker.patch.object(wireguard_client, "is_root", lambda: False)
    mocker.patch.object(wireguard_client, "tool", lambda name: "/usr/bin/" + name)
    mocker.patch.object(wireguard_client, "local_networks", lambda exclude: LOCAL)
    mocker.patch.object(wireguard_client, "SETUP_INTERVAL", 0.02)
    mod = wireguard_client.wireguard_client(logger)
    await mod.Define({"NAME": NAME, "FHEMPYTYPE": "wireguard_client"}, [], {})
    await wait_for(lambda: readings().get("setup_problem") == "helper not installed")
    assert "helper.py install" in mod.detail_html()
    assert await mod.set_import(mod.hash, {"config": fritzbox_conf()}) == ""
    assert readings()["state"].startswith("setup needed")
    # the user ran the command: fhempy continues by itself
    missing.write_text("")
    await wait_for(lambda: fake.applied)
    await wait_for(lambda: "setup_problem" not in readings())
    await mod.Undefine(mod.hash)


# --- only some services through the VPN ---


def test_helper_services_render(tmp_path):
    data = helper_input(
        share_network=False,
        services={
            "domains": ["orf.at", "Netflix.com."],
            "networks": ["45.57.0.0/17"],
        },
    )
    data["peer"]["allowed_ips"] = ["0.0.0.0/0"]
    config = helper.client_check_config(data)
    assert config["services"]["domains"] == ["orf.at", "netflix.com"]
    text = helper.client_render(config, "eth0")
    table = helper.client_table("wgcsite")
    assert 51900 <= table < 51990
    assert "Table = off" in text
    # before the main table (32766), else its default route wins
    priority = helper.client_rule_priority("wgcsite")
    assert 5000 <= priority < 32766
    assert (
        f"PostUp = ip rule add fwmark {table} table {table} priority {priority}" in text
    )
    assert (
        f"PostDown = ip rule del fwmark {table} table {table} priority {priority}"
        in (text)
    )
    assert f"PostUp = ip route add default dev %i table {table}" in text
    assert "PostUp = ip route add 192.168.178.0/24 dev %i" in text
    assert "PostUp = nft -f /etc/wireguard/wgcsite.nft" in text
    assert "PostDown = nft delete table inet fhempy_wgcsite" in text
    assert "send_redirects=0" in text
    assert "--src-type LOCAL -j MASQUERADE" in text
    nft = helper.client_nft(config)
    assert "elements = { 45.57.0.0/17 }" in nft
    assert f"ip daddr @svc4 meta mark set {hex(table)}" in nft
    dns = helper.client_dnsmasq(config)
    assert "nftset=/orf.at/netflix.com/4#inet#fhempy_wgcsite#svc4" in dns


@pytest.mark.parametrize(
    "services_data",
    [
        {"domains": ["bad domain"]},
        {"domains": ["x.com\nserver=1.2.3.4"]},
        {"domains": [], "networks": []},
        {"networks": ["192.168.0.0/16"]},
        {"networks": ["0.0.0.0/0"]},
        "netflix",
    ],
)
def test_helper_services_rejects(services_data):
    data = helper_input(services=services_data)
    data["peer"]["allowed_ips"] = ["0.0.0.0/0"]
    with pytest.raises(helper.Invalid):
        helper.client_check_config(data)


def test_helper_services_need_full_allowed_ips():
    with pytest.raises(helper.Invalid, match="0.0.0.0/0"):
        helper.client_check_config(helper_input(services={"domains": ["orf.at"]}))


def test_v2fly_and_catalog(tmp_path):
    domains, includes = services.parse_v2fly(
        "# comment\nnetflix.com\nfull:www.nflx.net\ndomain:nflxvideo.net @ads\n"
        "regexp:^x$\nkeyword:nflx\ninclude:netflix-ext\nnetflix.cn @cn\n"
    )
    assert domains == ["netflix.com", "www.nflx.net"]
    assert includes == ["netflix-ext"]
    catalog = services.Catalog(str(tmp_path), logger)
    catalog.lists = {
        "netflix": {"time": time.time(), "domains": ["a.netflix.com", "x.io"]}
    }
    result = catalog.domains(["netflix"], ["example.com"])
    # subdomains of a listed domain are covered by it
    assert "a.netflix.com" not in result and "netflix.com" in result
    assert "x.io" in result and "example.com" in result
    assert catalog.needs_update(["netflix", "disney"]) == ["disney"]
    catalog.save()
    other = services.Catalog(str(tmp_path), logger)
    other.load()
    assert other.lists == catalog.lists
    assert services.parse_domains("https://www.Example.com/x, *.foo.org bad") == [
        "www.example.com",
        "foo.org",
    ]
    assert services.ordered("AT")[:2] == ["orf", "servustv"]
    assert set(services.ordered()) == set(services.SERVICES)


def test_dns_message():
    query = services.dns_query("orf.at")
    answer = (
        query[:2]
        + b"\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00"
        + query[12:]
        + b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04\xc2\xe8\x68\x8c"
    )
    assert services.dns_answers(answer) == ["194.232.104.140"]


@pytest.mark.asyncio
async def test_only_some_services(module, mocker):
    await module.set_import(module.hash, {"config": fritzbox_conf()})
    module._attr_traffic = "services"
    module.set_attr_traffic(module.hash)
    await wait_for(lambda: "no service selected" in readings().get("problem", ""))
    assert "Only some services" in module.detail_html()
    module._attr_services = "orf,netflix"
    module.set_attr_services(module.hash)
    await wait_for(lambda: module.fake.applied[-1].get("services"))
    applied = module.fake.applied[-1]
    assert applied["peer"]["allowed_ips"] == ["0.0.0.0/0"]
    assert "orf.at" in applied["services"]["domains"]
    assert "45.57.0.0/17" in applied["services"]["networks"]
    # the network of the other side still goes through the tunnel
    assert applied["remote_networks"] == ["192.168.178.0/24"]
    assert applied["dns"] == []
    page = module.detail_html()
    assert "ORF ON" in page and "wgcSvc wgcOn" in page and "Test now" in page

    async def resolve(domain, server="127.0.0.1", seconds=3):
        return {"orf.at": ["194.232.104.140"], "netflix.com": ["3.3.3.3"]}[domain]

    mocker.patch.object(services, "resolve", resolve)
    module.fake.vpn_addresses = {"194.232.104.140"}
    assert await module.set_test(module.hash, {}) == "Not through the VPN: netflix"
    assert module.test_results == {"orf": True, "netflix": False}
    assert "✅" in module.detail_html()
    assert "Unknown service" in await module.set_services(module.hash, {"ids": "foo"})


# --- own Wi-Fi for the VPN ---


def test_helper_hotspot_render():
    data = helper_input(
        share_network=False, hotspot={"interface": "wlan0", "all": True}
    )
    data["peer"]["allowed_ips"] = ["0.0.0.0/0"]
    config = helper.client_check_config(data)
    text = helper.client_render(config, "eth0")
    assert "Table = off" in text and "ip rule add fwmark" in text
    nft = helper.client_nft(config)
    assert 'iifname "wlan0" fib daddr type != local ip daddr != { 10.0.0.0/8' in nft
    # not everything: no policy routing needed, only the remote networks
    data = helper_input(hotspot={"interface": "wlan0", "all": False})
    assert "Table = off" not in helper.client_render(helper.client_check_config(data))
    for bad in ({"interface": "wgcx", "all": True}, {"interface": "a b"}, "wlan0"):
        with pytest.raises(helper.Invalid):
            helper.client_check_config(helper_input(hotspot=bad))
    with pytest.raises(helper.Invalid, match="0.0.0.0/0"):
        helper.client_check_config(
            helper_input(hotspot={"interface": "wlan0", "all": True})
        )


def test_helper_hotspot_up_checks_input(mocker, capsys):
    mocker.patch.object(helper, "wifi_interfaces", lambda: ["wlan0"])
    calls = []

    def output(args):
        calls.append(args)
        return 0, ""

    mocker.patch.object(helper, "output", output)
    mocker.patch.object(helper, "run", lambda args, **kw: None)
    mocker.patch.object(helper.shutil, "which", lambda *a, **kw: "/usr/bin/nmcli")
    import io

    for data, error in (
        ({"interface": "wlan1", "ssid": "x", "password": "12345678"}, "not found"),
        ({"interface": "wlan0", "ssid": "", "password": "12345678"}, "name"),
        ({"interface": "wlan0", "ssid": "x" * 33, "password": "12345678"}, "name"),
        ({"interface": "wlan0", "ssid": "x\ny", "password": "12345678"}, "name"),
        ({"interface": "wlan0", "ssid": "TV", "password": "short"}, "password"),
    ):
        with pytest.raises(SystemExit, match=error):
            helper.client_cmd_hotspot_up(io.StringIO(json.dumps(data)))
    data = {"interface": "wlan0", "ssid": "TV VPN", "password": "abcd-efgh-jkmn"}
    assert helper.client_cmd_hotspot_up(io.StringIO(json.dumps(data))) == 0
    add = calls[0]
    assert add[:3] == ["nmcli", "connection", "add"]
    assert add[add.index("ssid") + 1] == "TV VPN"
    assert add[add.index("ipv4.method") + 1] == "shared"


@pytest.mark.asyncio
async def test_own_hotspot(module):
    await check_and_install_dependencies("wireguard_client")
    await module.set_import(module.hash, {"config": fritzbox_conf()})
    await wait_for(lambda: module.wifi.get("free"))
    page = module.detail_html()
    assert "Create Wi-Fi" in page and "Old AP" in page
    assert await module.set_hotspot(module.hash, {"ssid": "TV-VPN"}) == ""
    assert module.fake.hotspot["ssid"] == "TV-VPN"
    password = module.fake.hotspot["password"]
    assert len(password) == 14
    applied = module.fake.applied[-1]
    assert applied["hotspot"] == {"interface": "wlan0", "all": True}
    assert applied["peer"]["allowed_ips"] == ["0.0.0.0/0"]
    assert applied["remote_networks"] == ["192.168.178.0/24"]
    page = module.detail_html()
    assert "TV-VPN" in page and password in page and "data:image/png" in page
    # like the rest (remote network only)
    module._attr_hotspot_traffic = "same"
    module.set_attr_hotspot_traffic(module.hash)
    await wait_for(lambda: not module.fake.applied[-1]["hotspot"]["all"])
    assert module.fake.applied[-1]["peer"]["allowed_ips"] == ["192.168.178.0/24"]
    assert await module.set_hotspot_off(module.hash, {}) == ""
    assert module.fake.hotspot is None
    assert module.fake.applied[-1]["hotspot"] is None


@pytest.mark.asyncio
async def test_hotspot_wifi_in_use_and_adopt(module):
    await module.set_import(module.hash, {"config": fritzbox_conf()})
    module.fake.wifi["free"] = False
    module.fake.wifi["reason"] = "Wi-Fi is the connection of this computer"
    await module.check_wifi()
    assert "can't be a hotspot" in await module.set_hotspot(module.hash, {})
    assert "can't be a hotspot" in module.detail_html()
    assert "No hotspot" in await module.set_hotspot_adopt(module.hash, {"name": "x"})
    assert await module.set_hotspot_adopt(module.hash, {"name": "MyAP"}) == ""
    assert module.config["hotspot"]["adopted"] == "MyAP"
    assert module.fake.applied[-1]["hotspot"] == {"interface": "wlan0", "all": True}
    # not created by fhempy: switching off only stops the VPN routing
    assert await module.set_hotspot_off(module.hash, {}) == ""
    assert module.fake.hotspot is None and "hotspot-down" not in str(module.fake.calls)


@pytest.mark.asyncio
async def test_hotspot_delayed_start(module):
    await module.set_import(module.hash, {"config": fritzbox_conf()})
    module._attr_hotspot_delay = "5"
    assert await module.set_hotspot(module.hash, {"ssid": "TV"}) == ""
    assert module.fake.delays == [["300", "fhempy-hotspot"]]
    page = module.detail_html()
    assert "Start the Wi-Fi when the computer starts" in page
    assert "<option value='5' selected>5 minutes later" in page
    module._attr_hotspot_delay = "x"
    assert await module.apply_hotspot_delay() == ""
    assert module.fake.delays[-1] == ["0", "fhempy-hotspot"]
    await module.set_hotspot_off(module.hash, {})
    # adopted hotspot of NetworkManager: delay too, back to normal when off
    module._attr_hotspot_delay = "2"
    assert await module.set_hotspot_adopt(module.hash, {"name": "MyAP"}) == ""
    assert module.fake.delays[-1] == ["120", "MyAP"]
    await module.set_hotspot_off(module.hash, {})
    assert module.fake.delays[-1] == ["0", "MyAP"]


@pytest.mark.asyncio
async def test_hotspot_power(module):
    await module.set_import(module.hash, {"config": fritzbox_conf()})
    assert await module.set_hotspot(module.hash, {"ssid": "TV"}) == ""
    assert module.fake.powers == []  # high = maximum, nothing to do
    page = module.detail_html()
    assert "<option value='high' selected>high (maximum)" in page
    module._attr_hotspot_power = "low"
    assert await module.apply_hotspot_power() == ""
    assert module.fake.powers[-1] == ["low", "fhempy-hotspot"]
    await module.set_hotspot_off(module.hash, {})
    module._attr_hotspot_power = "minimum"
    assert await module.set_hotspot_adopt(module.hash, {"name": "MyAP"}) == ""
    assert module.fake.powers[-1] == ["minimum", "MyAP"]
    await module.set_hotspot_off(module.hash, {})
    assert module.fake.powers[-1] == ["high", "MyAP"]


def test_helper_hotspot_power(tmp_path, mocker):
    mocker.patch.object(helper, "NM_DISPATCHER_DIR", str(tmp_path))
    mocker.patch.object(helper, "client_nm_mode", lambda name: "ap")
    mocker.patch.object(helper.shutil, "which", lambda *a, **kw: "/usr/sbin/iw")
    mocker.patch.object(helper, "wifi_interfaces", lambda: ["wlan0"])
    commands = []

    def output(args):
        commands.append(args)
        if args[-2:] == ["connection", "show"]:
            return 0, "fhempy-hotspot:802-11-wireless\n"
        if "GENERAL.DEVICES" in args:
            return 0, "wlan0\n"
        return 0, ""

    mocker.patch.object(helper, "output", output)
    script = tmp_path / "90-fhempy-hotspot-power"
    assert helper.client_cmd_hotspot_power("medium") == 0
    assert "set txpower fixed 1500" in script.read_text()
    assert oct(script.stat().st_mode & 0o777) == "0o700"
    assert ["/usr/sbin/iw", "dev", "wlan0", "set", "txpower", "fixed", "1500"] in (
        commands
    )
    assert helper.client_cmd_hotspot_power("high") == 0
    assert not script.exists()
    assert ["/usr/sbin/iw", "dev", "wlan0", "set", "txpower", "auto"] in commands
    for bad in ("auto", "-x", "max"):
        with pytest.raises(helper.Invalid):
            helper.client_cmd_hotspot_power(bad)


def test_helper_hotspot_delay(tmp_path, mocker):
    mocker.patch.object(helper, "HOTSPOT_UNIT_DIR", str(tmp_path))
    mocker.patch.object(helper, "has_systemd", lambda: True)
    mocker.patch.object(helper, "client_nm_mode", lambda name: "ap")
    commands = []
    listing = (
        "fhempy-hotspot:802-11-wireless\n-x:802-11-wireless\nhome:802-3-ethernet\n"
    )

    def output(args):
        commands.append(args)
        return 0, listing if args[-2:] == ["connection", "show"] else ""

    mocker.patch.object(helper, "output", output)
    mocker.patch.object(helper, "run", lambda args, **kw: commands.append(args))
    assert helper.client_cmd_hotspot_delay("300") == 0
    timer = (tmp_path / "fhempy-hotspot.timer").read_text()
    assert "OnBootSec=300s" in timer
    service = (tmp_path / "fhempy-hotspot.service").read_text()
    assert "connection up fhempy-hotspot" in service
    assert [
        "nmcli",
        "connection",
        "modify",
        "fhempy-hotspot",
        "autoconnect",
        "no",
    ] in commands
    assert helper.client_cmd_hotspot_delay("0") == 0
    assert not (tmp_path / "fhempy-hotspot.timer").exists()
    assert [
        "nmcli",
        "connection",
        "modify",
        "fhempy-hotspot",
        "autoconnect",
        "yes",
    ] in commands
    for bad in (
        ("-1",),
        ("5x",),
        ("999999",),
        ("10", "bad name"),
        ("10", "-x"),
        ("10", "home"),
        ("10", "MyAP"),
    ):
        with pytest.raises(helper.Invalid):
            helper.client_cmd_hotspot_delay(*bad)


def test_helper_takes_tunnel_over_under_its_name(tmp_path, mocker):
    """a taken over tunnel (e.g. wgfhempy of a site) keeps its name, its own
    file comes back when fhempy lets it go"""
    mocker.patch.object(helper, "CONFIG_DIR", str(tmp_path))
    site = tmp_path / "wgfhempy.conf"
    site.write_text(fritzbox_conf())
    (tmp_path / "wg9.conf").write_text("[Interface]\nListenPort = 51820\n")
    assert helper.client_check_interface("wgfhempy") == "wgfhempy"
    for bad in ("wg9", "nothere", "-x", "../etc"):
        with pytest.raises(helper.Invalid):
            helper.client_check_interface(bad)
    started = []
    mocker.patch.object(helper, "client_stop", lambda name: 0)
    mocker.patch.object(
        helper, "client_start", lambda name, restart: started.append(name) or 0
    )
    helper.client_keep_original("wgfhempy", str(site))
    backup = tmp_path / "wgfhempy.conf.before-fhempy"
    assert backup.read_text() == fritzbox_conf()
    site.write_text(helper.CLIENT_MARKER + "\n[Peer]\nEndpoint = a.b:1\n")
    # fhempy's own file is no original
    helper.client_keep_original("wgfhempy", str(site))
    assert backup.read_text() == fritzbox_conf()
    assert helper.client_interfaces() == ["wgfhempy"]
    assert helper.client_cmd_remove("wgfhempy") == 0
    assert site.read_text() == fritzbox_conf() and not backup.exists()
    assert started == ["wgfhempy"]
    # fhempy's own tunnel is deleted
    own = tmp_path / "wgcvpn.conf"
    own.write_text(helper.CLIENT_MARKER)
    assert helper.client_cmd_remove("wgcvpn") == 0
    assert not own.exists()


# --- QR code photo read by fhempy ---


def blurred_photo(text):
    """a slightly blurred, low contrast photo of a QR code on a screen"""
    import io

    import segno
    from PIL import Image, ImageEnhance, ImageFilter

    buffer = io.BytesIO()
    segno.make(text, error="l").save(buffer, kind="png", scale=4, border=4)
    buffer.seek(0)
    code = Image.open(buffer).convert("L")
    code = code.resize((code.width * 5, code.height * 5), Image.Resampling.BILINEAR)
    code = code.rotate(8, expand=True, fillcolor=200)
    photo = Image.new("L", (4000, 3000), 120)
    photo.paste(code, (1200, 600))
    photo = photo.filter(ImageFilter.GaussianBlur(10))
    photo = ImageEnhance.Contrast(photo).enhance(0.6)
    out = io.BytesIO()
    photo.convert("RGB").save(out, format="JPEG", quality=92)
    return out.getvalue()


@pytest.mark.asyncio
async def test_qr_reader_reads_blurred_photo():
    import zxingcpp

    from fhempy.lib.wireguard import qr_reader

    await check_and_install_dependencies(qr_reader.DEPENDENCIES)
    text = fritzbox_conf()
    raw = await asyncio.to_thread(blurred_photo, text)
    from PIL import Image
    import io

    # a plain read finds nothing, the sharpened copies do
    plain = await asyncio.to_thread(zxingcpp.read_barcodes, Image.open(io.BytesIO(raw)))
    assert not plain
    assert await asyncio.to_thread(qr_reader.read_qr, raw) == text


@pytest.mark.asyncio
async def test_import_from_qr_photo(module):
    raw = await asyncio.to_thread(blurred_photo, fritzbox_conf())
    image = base64.b64encode(raw).decode().rstrip("=")
    answer = await module.set_read_qr(module.hash, {"image": image})
    assert answer == "CONF:" + fritzbox_conf()
    import io

    import segno

    buffer = io.BytesIO()
    segno.make("hello", error="l").save(buffer, kind="png", scale=6)
    image = base64.b64encode(buffer.getvalue()).decode()
    answer = await module.set_read_qr(module.hash, {"image": image})
    assert "not a WireGuard configuration" in answer
    buffer = io.BytesIO()
    from PIL import Image

    Image.new("RGB", (200, 200), "white").save(buffer, format="PNG")
    image = base64.b64encode(buffer.getvalue()).decode()
    assert "No QR code found" in await module.set_read_qr(module.hash, {"image": image})
    assert (await module.set_read_qr(module.hash, {"image": "bm9wZQ"})).startswith(
        "ERROR"
    )
    assert (await module.set_read_qr(module.hash, {"image": "!!"})) == (
        "ERROR: not an image"
    )
    page = module.detail_html()
    assert "wgcQr(this" in page and "data-dev=" in page
