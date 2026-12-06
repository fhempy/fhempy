"""RSSI of classic Bluetooth devices without pybluez' hci_send_req."""

import struct

from fhempy.lib.bt_presence import hci_rssi

MAC = "AA:BB:CC:DD:EE:FF"


def complete_event(rssi, status=0, opcode=hci_rssi.OPCODE_READ_RSSI):
    params = struct.pack("<BHBHb", 1, opcode, status, 0x002A, rssi)
    return bytes([hci_rssi.HCI_EVENT_PKT, hci_rssi.EVT_CMD_COMPLETE, len(params)]) + (
        params
    )


def test_bdaddr_is_little_endian():
    assert hci_rssi.bdaddr(MAC) == bytes.fromhex("FFEEDDCCBBAA")
    assert len(hci_rssi.conn_info_request(MAC)) == 24


def test_command_packet():
    assert hci_rssi.read_rssi_command(0x002A) == bytes.fromhex("0105140" + "22a00")


def test_negative_rssi_and_bytes_above_0x7f():
    # pybluez failed on byte 0xfc (-4) with UnicodeDecodeError
    assert hci_rssi.parse_event(complete_event(-4)) == (True, -4)
    assert hci_rssi.parse_event(complete_event(0)) == (True, 0)


def test_errors_and_other_events():
    assert hci_rssi.parse_event(complete_event(-4, status=2)) == (True, None)
    assert hci_rssi.parse_event(complete_event(-4, opcode=0x0C03)) == (False, None)
    assert hci_rssi.parse_event(b"\x04\x05\x04\x00\x2a\x00\x13") == (False, None)
    status = bytes.fromhex("040f0402010514")
    assert hci_rssi.parse_event(status) == (True, None)


class FakeSocket:
    def __init__(self, family, type_, proto):
        self.proto = proto
        self.sent = []
        self.closed = False
        self.bound = None

    def settimeout(self, timeout):
        pass

    def connect_ex(self, addr):
        return 111

    def bind(self, addr):
        self.bound = addr

    def fileno(self):
        return 99

    def setsockopt(self, *args):
        pass

    def send(self, data):
        self.sent.append(data)

    def recv(self, size):
        return complete_event(-60)

    def close(self):
        self.closed = True


def test_request_rssi(monkeypatch):
    sockets = []

    def factory(*args):
        sockets.append(FakeSocket(*args))
        return sockets[-1]

    def ioctl(fd, request, buf, mutate):
        assert request == hci_rssi.HCIGETCONNINFO
        struct.pack_into("<H", buf, 8, 0x002A)

    monkeypatch.setattr(hci_rssi.fcntl, "ioctl", ioctl)
    monkeypatch.setattr(hci_rssi.select, "select", lambda r, w, x, t: (r, [], []))
    assert hci_rssi.request_rssi(MAC, sock_factory=factory) == -60
    l2cap, hci = sockets
    assert l2cap.proto == hci_rssi.BTPROTO_L2CAP and hci.proto == hci_rssi.BTPROTO_HCI
    assert hci.bound == (0,)
    assert hci.sent == [hci_rssi.read_rssi_command(0x002A)]
    assert l2cap.closed and hci.closed


def test_device_not_connected(monkeypatch):
    sockets = []

    def factory(*args):
        sockets.append(FakeSocket(*args))
        return sockets[-1]

    def ioctl(fd, request, buf, mutate):
        raise OSError(107, "Transport endpoint is not connected")

    monkeypatch.setattr(hci_rssi.fcntl, "ioctl", ioctl)
    assert hci_rssi.request_rssi(MAC, sock_factory=factory) is None
    assert all(s.closed for s in sockets)


def test_event_filter_has_kernel_size():
    assert len(hci_rssi.event_filter()) == 16
