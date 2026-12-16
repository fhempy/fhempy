"""Basic setup of a fresh OpenWrt (what you do in LuCI right after
flashing): root password, name, time zone, Wi-Fi name and password, Wi-Fi
country. Everything as normal UCI settings."""

import html
import os
import re

from . import uci
from .router import RouterError


HOSTNAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
ZONE = re.compile(r"^[A-Za-z_]+(/[A-Za-z0-9_+-]+){0,2}$")
COUNTRY = re.compile(r"^[A-Z]{2}$")
ZONEINFO = "/usr/share/zoneinfo"


def local_zone():
    """time zone name of this computer, e.g. Europe/Vienna"""
    try:
        with open("/etc/timezone", encoding="ascii") as f:
            zone = f.read().strip()
            if ZONE.match(zone):
                return zone
    except OSError:
        pass
    try:
        target = os.path.realpath("/etc/localtime")
    except OSError:
        return None
    marker = "zoneinfo/"
    if marker in target:
        zone = target.split(marker, 1)[1]
        if ZONE.match(zone):
            return zone
    return None


def posix_tz(zone, base=ZONEINFO):
    """POSIX TZ string of a zone (OpenWrt option timezone), from the footer
    of the TZif file, e.g. CET-1CEST,M3.5.0,M10.5.0/3"""
    if not zone or not ZONE.match(zone):
        return None
    try:
        with open(os.path.join(base, zone), "rb") as f:
            data = f.read()
    except OSError:
        return None
    if not data.startswith(b"TZif"):
        return None
    footer = data.rstrip(b"\n").rsplit(b"\n", 1)[-1].decode("ascii", "ignore")
    return footer if footer and "\0" not in footer else None


def zone_country(zone, base=ZONEINFO):
    """country of a zone from zone.tab, e.g. AT for Europe/Vienna"""
    try:
        with open(os.path.join(base, "zone.tab"), encoding="utf-8") as f:
            for line in f:
                fields = line.split("\t")
                if len(fields) >= 3 and fields[2].strip() == zone:
                    return fields[0]
    except OSError:
        pass
    return None


def system_section(state):
    for name, section in state.get("system", {}).items():
        if section.get(".type") == "system":
            return name, section
    return None, {}


def main_wifi(state):
    """{radio: (iface section name, section)} of the normal Wi-Fi of every
    radio (LuCI's default_radioN), not fhempy's extra Wi-Fis"""
    result = {}
    wireless = state.get("wireless", {})
    for name, section in wireless.items():
        if section.get(".type") != "wifi-iface" or name.startswith("fh"):
            continue
        if section.get("mode", "ap") != "ap":
            continue
        radio = section.get("device")
        if radio and (radio not in result or name.startswith("default_")):
            result[radio] = (name, section)
    return result


def setup_batch(state, hostname, zone, tz, country, ssid, ssid_5g, key):
    batch = uci.Batch()
    system, _ = system_section(state)
    if system and hostname:
        batch.option("system", system, "hostname", hostname)
    if system and zone and tz:
        batch.option("system", system, "zonename", zone)
        batch.option("system", system, "timezone", tz)
    wifi = main_wifi(state)
    for radio, section in state.get("wireless", {}).items():
        if section.get(".type") != "wifi-device":
            continue
        if country:
            batch.option("wireless", radio, "country", country)
        if ssid or key:
            batch.option("wireless", radio, "disabled", False)
        name = ssid_5g if ssid_5g and section.get("band") in ("5g", "6g") else ssid
        if radio in wifi:
            iface = wifi[radio][0]
        elif ssid and key:
            iface = f"fh_main_{radio}"
            batch.section(
                "wireless", iface, "wifi-iface", device=radio, mode="ap", network="lan"
            )
        else:
            continue
        if name:
            batch.option("wireless", iface, "ssid", name)
            batch.option("wireless", iface, "disabled", False)
        if key:
            batch.option("wireless", iface, "encryption", "psk2")
            batch.option("wireless", iface, "key", key)
    return batch


class SetupMixin:
    SETS = {
        "router_setup": {
            "argsh": [
                "root_password",
                "hostname",
                "timezone",
                "country",
                "ssid",
                "ssid_5g",
                "wifi_password",
            ],
            "help": "Basic setup of the router, everything optional: "
            "root_password (also for LuCI), hostname, timezone (e.g. "
            "Europe/Vienna, default: the one of this computer), country "
            "(Wi-Fi rules, e.g. AT), ssid and wifi_password of the Wi-Fi "
            "(ssid_5g: other name for 5 GHz). Switches the Wi-Fi on.",
        },
    }
    HTML = ["basics_html"]

    async def set_router_setup(self, hash, params):
        await self.ensure_state()
        hostname = str(params.get("hostname") or "").strip()
        if hostname and not HOSTNAME.match(hostname):
            return "Name of the router: letters, digits and -, no spaces"
        zone = str(params.get("timezone") or "").strip()
        tz = None
        if zone:
            tz = posix_tz(zone)
            if not tz:
                return f"Unknown time zone {zone}, e.g. Europe/Vienna"
        country = str(params.get("country") or "").strip().upper()
        if country and not COUNTRY.match(country):
            return "Country: two letters, e.g. AT or DE"
        ssid = str(params.get("ssid") or "")
        ssid_5g = str(params.get("ssid_5g") or "")
        key = str(params.get("wifi_password") or "")
        for name in (ssid, ssid_5g):
            if name and not 1 <= len(name.encode()) <= 32:
                return "The Wi-Fi name needs 1 to 32 characters"
        if key and not 8 <= len(key) <= 63:
            return "The Wi-Fi password needs 8 to 63 characters"
        if (ssid or key) and not country:
            country = self.router_country() or zone_country(zone or local_zone() or "")
        password = str(params.get("root_password") or "")
        if password and len(password) < 8:
            return "The root password needs at least 8 characters"
        try:
            batch = setup_batch(
                self.uci, hostname, zone, tz, country, ssid, ssid_5g, key
            )
            await self.apply(batch)
            if password:
                await self.router.check(
                    "passwd root >/dev/null", stdin=f"{password}\n{password}\n"
                )
        except (RouterError, uci.UciError) as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    def router_country(self):
        for section in self.uci.get("wireless", {}).values():
            if section.get(".type") == "wifi-device" and section.get("country"):
                return section["country"]
        return None

    def basics_html(self):
        name = self.js_name()
        _, system = system_section(self.uci)
        wifi = main_wifi(self.uci)
        radios = {
            radio: section
            for radio, section in self.uci.get("wireless", {}).items()
            if section.get(".type") == "wifi-device"
        }
        ssid = next((s.get("ssid", "") for _, s in wifi.values()), "")
        ssid_5g = next(
            (
                s.get("ssid", "")
                for radio, (_, s) in wifi.items()
                if radios.get(radio, {}).get("band") in ("5g", "6g")
            ),
            "",
        )
        zone = system.get("zonename") or local_zone() or ""
        country = self.router_country() or zone_country(zone) or ""
        wifi_off = not wifi or all(
            s.get("disabled") == "1" or radios.get(r, {}).get("disabled") == "1"
            for r, (_, s) in wifi.items()
        )
        rows = "".join(
            f"<li>{html.escape(radio)} ({html.escape(radios[radio].get('band', ''))}): "
            f"<b>{html.escape(s.get('ssid', ''))}</b>"
            f"{' (off)' if s.get('disabled') == '1' or radios.get(radio, {}).get('disabled') == '1' else ''}"
            "</li>"
            for radio, (_, s) in wifi.items()
        )
        return (
            "<details class='owCard'" + (" open" if wifi_off else "") + ">"
            "<summary><b>Basic setup</b> ("
            f"{html.escape(system.get('hostname') or 'OpenWrt')}, "
            f"{html.escape(system.get('zonename') or 'no time zone')})</summary>"
            "<p>What you set in LuCI after flashing. Empty fields stay as they are. "
            "Changing the Wi-Fi disconnects the devices in it for a moment.</p>"
            f"<ul>{rows or '<li>No Wi-Fi set up</li>'}</ul>"
            "<form onsubmit='return owForm(this," + name + ',"router_setup")\'>'
            f"<label>Name of the router<input name='hostname' value='"
            f"{html.escape(system.get('hostname') or '')}'></label>"
            f"<label>Time zone<input name='timezone' value='{html.escape(zone)}' "
            "placeholder='Europe/Vienna'></label>"
            f"<label>Country (Wi-Fi rules)<input name='country' value='"
            f"{html.escape(country)}' maxlength='2'></label>"
            f"<label>Wi-Fi name<input name='ssid' value='{html.escape(ssid)}' "
            "maxlength='32'></label>"
            f"<label>Wi-Fi name 5 GHz (empty: the same)<input name='ssid_5g' value='"
            f"{html.escape(ssid_5g if ssid_5g != ssid else '')}' maxlength='32'></label>"
            "<label>Wi-Fi password (empty: unchanged)<input name='wifi_password' "
            "type='password' minlength='8' maxlength='63' autocomplete='new-password'>"
            "</label><label>New root password for the router and LuCI (empty: "
            "unchanged)<input name='root_password' type='password' minlength='8' "
            "autocomplete='new-password'></label><button type='submit'>Save</button>"
            "</form></details>"
        )
