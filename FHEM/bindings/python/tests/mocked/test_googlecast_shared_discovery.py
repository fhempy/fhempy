from types import SimpleNamespace
from unittest.mock import Mock

import pytest

pytest.importorskip("pychromecast")

from fhempy.lib.googlecast import googlecast as gc  # noqa: E402


class FakeBrowser:
    created = []

    def __init__(self, listener, zconf):
        self.listener = listener
        self.devices = {}
        self.started = False
        self._zc_browser = Mock()
        self.host_browser = Mock()
        FakeBrowser.created.append(self)

    def start_discovery(self):
        self.started = True

    def appear(self, uuid, name):
        self.devices[uuid] = SimpleNamespace(friendly_name=name)
        self.listener.add_cast(uuid, "service")


@pytest.fixture
def fake(monkeypatch):
    FakeBrowser.created = []
    monkeypatch.setattr(gc.pychromecast.discovery, "CastBrowser", FakeBrowser)
    monkeypatch.setattr(
        gc.pychromecast,
        "get_chromecast_from_cast_info",
        lambda info, zconf, **kw: SimpleNamespace(name=info.friendly_name),
    )
    monkeypatch.setattr(gc.SharedDiscovery, "_instance", None)
    yield
    gc.SharedDiscovery._instance = None


def test_one_browser_for_all_devices(fake):
    found = {"kitchen": [], "living": []}
    gc.SharedDiscovery.subscribe(None, 1, "Kitchen", found["kitchen"].append)
    gc.SharedDiscovery.subscribe(None, 2, "Living Room ", found["living"].append)
    assert len(FakeBrowser.created) == 1
    browser = FakeBrowser.created[0]
    assert browser.started
    browser.appear("u1", "kitchen")
    browser.appear("u2", "Living Room")
    browser.appear("u3", "Bedroom")
    assert [c.name for c in found["kitchen"]] == ["kitchen"]
    assert [c.name for c in found["living"]] == ["Living Room"]
    # seen again (e.g. update): no second Chromecast object
    browser.listener.add_cast("u1", "service")
    assert len(found["kitchen"]) == 1


def test_late_subscriber_gets_known_device(fake):
    gc.SharedDiscovery.subscribe(None, 1, "Kitchen", lambda cast: None)
    browser = FakeBrowser.created[0]
    browser.appear("u2", "Bath")
    found = []
    gc.SharedDiscovery.subscribe(None, 2, "bath", found.append)
    assert [c.name for c in found] == ["Bath"]


def test_redefine_finds_device_again_and_last_stops(fake):
    found = []
    gc.SharedDiscovery.subscribe(None, 1, "Kitchen", found.append)
    browser = FakeBrowser.created[0]
    browser.appear("u1", "Kitchen")
    gc.SharedDiscovery.subscribe(None, 1, "Kitchen", found.append)
    assert len(found) == 2
    gc.SharedDiscovery.subscribe(None, 2, "Bath", lambda cast: None)
    gc.SharedDiscovery.unsubscribe(1)
    browser.host_browser.stop.set.assert_not_called()
    gc.SharedDiscovery.unsubscribe(2)
    browser.host_browser.stop.set.assert_called_once()
    assert gc.SharedDiscovery._instance is None
    gc.SharedDiscovery.subscribe(None, 3, "Bath", lambda cast: None)
    assert len(FakeBrowser.created) == 2


def test_host_polling_is_rare():
    assert gc.pychromecast.discovery.HOSTLISTENER_CYCLE_TIME == gc.HOST_POLL_INTERVAL
    assert gc.HOST_POLL_INTERVAL >= 300
