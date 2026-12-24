import threading
import time

import pytest

pexpect = pytest.importorskip("pexpect")
pytest.importorskip("pygatt")

from fhempy.lib.nespresso_ble import nespresso  # noqa: E402  (patches pygatt)
from pygatt.backends.gatttool.gatttool import GATTToolReceiver  # noqa: E402


def test_receiver_is_patched():
    assert GATTToolReceiver.run is nespresso._receiver_run


def test_receiver_sees_notifications_and_ends_with_gatttool():
    """gatttool output is still parsed and its exit stops the reader."""
    con = pexpect.spawn("cat", encoding="utf-8")
    alive = threading.Event()
    alive.set()
    receiver = GATTToolReceiver(con, alive)
    seen = []
    receiver.register_callback("notification", lambda event: seen.append(event))
    receiver.start()
    con.sendline("Notification handle = 0x0010 value: 01 02 \r")
    for _ in range(50):
        if seen:
            break
        time.sleep(0.05)
    assert seen
    con.sendeof()
    receiver.join(5)
    assert not receiver.is_alive()
    assert receiver.is_set("disconnected")
