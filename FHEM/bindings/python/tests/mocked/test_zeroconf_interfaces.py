from types import SimpleNamespace

from zeroconf import InterfaceChoice

from fhempy.lib.core import zeroconf as zc

FLAGS = {
    "lo": 0x9,  # UP, LOOPBACK
    "eth0": 0x1003,  # UP, BROADCAST, MULTICAST
    "wgfhempy": 0x91,  # UP, POINTOPOINT, NOARP (WireGuard)
    "tun0": 0x10D1,  # UP, POINTOPOINT, NOARP, MULTICAST
}


def _adapter(name, *ips):
    return SimpleNamespace(
        name=name,
        ips=[SimpleNamespace(ip=ip, is_IPv4=isinstance(ip, str)) for ip in ips],
    )


def _patch(monkeypatch, adapters):
    monkeypatch.setattr(zc.ifaddr, "get_adapters", lambda: adapters)
    monkeypatch.setattr(zc, "_interface_flags", lambda n: FLAGS.get(n.split(":")[0]))


def test_tunnel_interfaces_are_skipped(monkeypatch):
    _patch(
        monkeypatch,
        [
            _adapter("lo", "127.0.0.1"),
            _adapter("eth0", "192.0.2.10", ("fe80::1", 0, 2)),
            _adapter("eth0:1", "192.0.2.11"),
            _adapter("wgfhempy", "10.0.0.1"),
            _adapter("tun0", "100.64.0.1"),
        ],
    )
    assert zc.mdns_interfaces() == ["127.0.0.1", "192.0.2.10", "192.0.2.11"]


def test_unknown_flags_keep_interface(monkeypatch):
    _patch(monkeypatch, [_adapter("en0", "192.0.2.10")])
    assert zc.mdns_interfaces() == ["192.0.2.10"]


def test_falls_back_to_all(monkeypatch):
    _patch(monkeypatch, [_adapter("wgfhempy", "10.0.0.1")])
    assert zc.mdns_interfaces() is InterfaceChoice.All


def test_skip_interface_flags():
    assert zc._skip_interface(0x91)
    assert zc._skip_interface(0x10D1)
    assert zc._skip_interface(0x3)  # no multicast
    assert not zc._skip_interface(0x1003)
    assert not zc._skip_interface(0x9)
    assert not zc._skip_interface(None)
