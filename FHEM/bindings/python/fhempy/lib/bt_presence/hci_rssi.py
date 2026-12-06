"""RSSI of a connected classic Bluetooth device via the Linux HCI socket.

Replaces bt_proximity: it uses pybluez' hci_send_req, which returns the
answer as str on Python 3 (UnicodeDecodeError for bytes >= 0x80, otherwise
"'str' object has no attribute 'to_bytes'"). Only the socket module of
Python is needed here, raw bytes stay bytes.
"""

import fcntl
import select
import socket
import struct
import time

# Linux values, Python without Bluetooth support lacks the constants
AF_BLUETOOTH = getattr(socket, "AF_BLUETOOTH", 31)
BTPROTO_L2CAP = getattr(socket, "BTPROTO_L2CAP", 0)
BTPROTO_HCI = getattr(socket, "BTPROTO_HCI", 1)
ACL_LINK = 0x01
# _IOR('H', 213, int)
HCIGETCONNINFO = 0x800448D5
SOL_HCI = 0
HCI_FILTER = 2
HCI_COMMAND_PKT = 0x01
HCI_EVENT_PKT = 0x04
EVT_CMD_COMPLETE = 0x0E
EVT_CMD_STATUS = 0x0F
# OGF_STATUS_PARAM 0x05, OCF_READ_RSSI 0x0005
OPCODE_READ_RSSI = (0x05 << 10) | 0x0005
# PSM 1 (SDP) is open on every device, the connection creates the ACL link
PSM_SDP = 1


def bdaddr(mac):
    """MAC string to bdaddr_t (little endian)"""
    raw = bytes.fromhex(mac.replace(":", "").replace("-", ""))
    if len(raw) != 6:
        raise ValueError(f"Invalid Bluetooth address: {mac}")
    return raw[::-1]


def conn_info_request(mac):
    """struct hci_conn_info_req with room for one struct hci_conn_info"""
    return bytearray(bdaddr(mac) + bytes([ACL_LINK]) + bytes(17))


def connection_handle(buf):
    """handle of struct hci_conn_info within the answer of HCIGETCONNINFO"""
    return struct.unpack_from("<H", buf, 8)[0]


def read_rssi_command(handle):
    return struct.pack("<BHBH", HCI_COMMAND_PKT, OPCODE_READ_RSSI, 2, handle)


def event_filter():
    """struct hci_ufilter: only command complete/status events of READ_RSSI"""
    events = (1 << EVT_CMD_COMPLETE) | (1 << EVT_CMD_STATUS)
    # 16 bytes incl. padding, newer kernels reject shorter values
    return struct.pack("<IIIHxx", 1 << HCI_EVENT_PKT, events, 0, OPCODE_READ_RSSI)


def parse_event(data):
    """RSSI from a command complete event of READ_RSSI.

    Returns (done, rssi): done is False for other events, rssi is None if
    the controller reports an error (e.g. no connection)."""
    if len(data) < 3 or data[0] != HCI_EVENT_PKT:
        return False, None
    event = data[1]
    if event == EVT_CMD_STATUS and len(data) >= 7:
        status = data[3]
        opcode = struct.unpack_from("<H", data, 5)[0]
        if opcode == OPCODE_READ_RSSI and status != 0:
            return True, None
        return False, None
    if event != EVT_CMD_COMPLETE or len(data) < 7:
        return False, None
    opcode = struct.unpack_from("<H", data, 4)[0]
    if opcode != OPCODE_READ_RSSI:
        return False, None
    if data[6] != 0 or len(data) < 10:
        return True, None
    return True, struct.unpack_from("b", data, 9)[0]


def request_rssi(mac, dev_id=0, timeout=10, sock_factory=socket.socket):
    """RSSI of mac (connects to it first), None if it isn't reachable.

    Blocking, call it via utils.run_blocking."""
    l2cap = sock_factory(AF_BLUETOOTH, socket.SOCK_SEQPACKET, BTPROTO_L2CAP)
    hci = None
    try:
        l2cap.settimeout(timeout)
        # the result doesn't matter (e.g. refused by the device), only the
        # ACL link counts, HCIGETCONNINFO fails without it
        l2cap.connect_ex((mac, PSM_SDP))
        hci = sock_factory(AF_BLUETOOTH, socket.SOCK_RAW, BTPROTO_HCI)
        hci.bind((dev_id,))
        buf = conn_info_request(mac)
        try:
            fcntl.ioctl(hci.fileno(), HCIGETCONNINFO, buf, True)
        except OSError:
            # no ACL connection (anymore)
            return None
        hci.setsockopt(SOL_HCI, HCI_FILTER, event_filter())
        hci.send(read_rssi_command(connection_handle(buf)))
        deadline = time.monotonic() + 2
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            readable, _, _ = select.select([hci], [], [], remaining)
            if not readable:
                return None
            done, rssi = parse_event(hci.recv(260))
            if done:
                return rssi
    finally:
        if hci is not None:
            hci.close()
        l2cap.close()
