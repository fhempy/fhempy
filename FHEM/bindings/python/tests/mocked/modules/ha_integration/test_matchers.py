import pytest

from fhempy.lib.ha_integration import found, installer
from fhempy.lib.ha_integration.matchers import Matchers


@pytest.fixture(scope="module")
def matchers():
    return Matchers()


def test_only_integrations_which_can_run(matchers):
    assert len(matchers._entries) > 200
    assert all(installer.is_offered(domain) for domain in matchers._entries)


def test_zeroconf(matchers):
    http = "_http._tcp.local."
    assert matchers.zeroconf("_wled._tcp.local.", "x._wled._tcp.local.", {}) == ["wled"]
    assert matchers.zeroconf(http, f"BSB-LAN 1.{http}", {}) == ["bsblan"]
    assert matchers.zeroconf(http, f"nas.{http}", {"vendor": "Synology"}) == [
        "synology_dsm"
    ]
    assert matchers.zeroconf(http, f"nas.{http}", {"vendor": None}) == []
    assert "_wled._tcp.local." in matchers.mdns_types()


def test_phones_and_computers_are_no_apple_tv(matchers):
    kind = "_companion-link._tcp.local."
    assert matchers.zeroconf(kind, f"iPhone.{kind}", {}) == []
    kind = "_airplay._tcp.local."
    assert matchers.zeroconf(kind, f"TV.{kind}", {"model": "AppleTV14,1"}) == [
        "apple_tv"
    ]


def test_homekit(matchers):
    kind = "_hap._tcp.local."
    assert matchers.homekit(kind, {"md": "BSB002"}) == ["hue"]
    assert matchers.homekit(kind, {"md": "LIFX A19 US"}) == []
    assert matchers.homekit(kind, {"md": "Socket 1"}) == ["wemo"]
    assert matchers.homekit(kind, {"md": "YLDP13YL"}) == ["yeelight"]
    assert matchers.homekit("_wled._tcp.local.", {"md": "BSB002"}) == []


def test_ssdp(matchers):
    zone = "urn:schemas-upnp-org:device:ZonePlayer:1"
    assert matchers.ssdp({"st": zone}) == ["sonos"]
    tv = {
        "st": "urn:schemas-sony-com:service:ScalarWebAPI:1",
        "manufacturer": "Sony Corporation",
    }
    assert matchers.ssdp(tv) == ["braviatv", "songpal"]
    assert matchers.ssdp({**tv, "manufacturer": "Other"}) == []


def test_dhcp(matchers):
    assert matchers.dhcp("ec71db123456", "") == ["reolink"]
    assert matchers.dhcp("0cae7d000000", "Ring-1234") == ["ring"]
    # both are needed
    assert matchers.dhcp("0cae7d000000", "other") == []


def test_bluetooth(matchers):
    service = "0000fcd2-0000-1000-8000-00805f9b34fb"
    assert matchers.bluetooth("", [], [service], {}) == ["bthome"]
    assert matchers.bluetooth("", [], [], {1177: b"\x05"}) == ["ruuvitag_ble"]
    # the start of the data has to fit
    assert matchers.bluetooth("", [], [], {737: b"\x10\x00"}) == ["victron_ble"]
    assert matchers.bluetooth("", [], [], {737: b"\x11\x00"}) == []
    # an iBeacon of the neighbours
    assert matchers.bluetooth("", [], [], {76: b"\x02\x15"}) == []


@pytest.mark.parametrize(
    ("reason", "known"),
    [
        (None, False),
        ("already_configured", True),
        ("single_instance_allowed", True),
        ("already_in_progress", False),
        ("cannot_connect", False),
    ],
)
def test_is_known(reason, known):
    assert found.is_known(reason) is known
