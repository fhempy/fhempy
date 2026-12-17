"""Basic setup of a fresh OpenWrt (what you do in LuCI right after
flashing): root password, name, time zone, Wi-Fi name and password, Wi-Fi
country. Everything as normal UCI settings."""

import asyncio
import html
import ipaddress
import os
import re
import socket

from . import ui, uci, vpn
from .router import RouterError
from .uci import as_list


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


def main_key(state):
    """the password of the normal Wi-Fi if all radios share one, else None"""
    keys_ = {s.get("key") or "" for _, s in main_wifi(state).values()}
    return keys_.pop() if len(keys_) == 1 else None


def is_guest_network(state, network):
    """a network whose devices can't reach the home network but the
    internet: a guest Wi-Fi, whatever it is called"""
    from .vpn import has_forwarding, zone_of

    zone = zone_of(state, network)
    lan = zone_of(state, "lan") or "lan"
    wan = zone_of(state, "wan") or "wan"
    if not zone or zone in (lan, wan):
        return False
    return has_forwarding(state, zone, wan) and not has_forwarding(state, zone, lan)


def wifi_networks(state):
    """every Wi-Fi of the router as it is set up (LuCI and fhempy)"""
    radios = {
        name: section
        for name, section in state.get("wireless", {}).items()
        if section.get(".type") == "wifi-device"
    }
    result = []
    for name, section in state.get("wireless", {}).items():
        if section.get(".type") != "wifi-iface":
            continue
        radio = radios.get(section.get("device"), {})
        networks = as_list(section.get("network"))
        result.append(
            {
                "section": name,
                "ssid": section.get("ssid", ""),
                "key": section.get("key") or "",
                "encryption": section.get("encryption") or "none",
                "mode": section.get("mode", "ap"),
                "radio": section.get("device", ""),
                "band": radio.get("band") or radio.get("hwmode") or "",
                "network": networks[0] if networks else "",
                "on": section.get("disabled") != "1" and radio.get("disabled") != "1",
                "own": name.startswith("fh"),
                "guest": any(is_guest_network(state, n) for n in networks),
            }
        )
    return result


BANDS = {"2g": "2.4 GHz", "5g": "5 GHz", "6g": "6 GHz", "60g": "60 GHz"}
ENCRYPTIONS = {
    "none": "open",
    "owe": "open (encrypted)",
    "psk": "WPA",
    "psk2": "WPA2",
    "psk-mixed": "WPA/WPA2",
    "sae": "WPA3",
    "sae-mixed": "WPA2/WPA3",
}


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
    SETS["network_setup"] = {
        "argsh": [
            "mode",
            "lan_proto",
            "lan_ip",
            "lan_netmask",
            "lan_gateway",
            "wan_proto",
            "wan_user",
            "wan_password",
            "wan_ip",
            "wan_netmask",
            "wan_gateway",
            "wan_dns",
            "dhcp",
            "dhcp_start",
            "dhcp_limit",
            "dhcp_leasetime",
        ],
        "help": "Network of the router. mode=router: it provides the internet "
        "(WAN dhcp, pppoe with wan_user/wan_password or static), firewall and "
        "DHCP for the home network. mode=ap: access point / client behind a "
        "main router, which gives out addresses and the internet (own DHCP "
        "off). lan_ip: address of the router (lan_proto=dhcp: from the main "
        "router). dhcp=on|off, dhcp_start, dhcp_limit, dhcp_leasetime. The "
        "router restores the old settings after 3 minutes if fhempy can't "
        "reach it anymore.",
    }
    HTML = ["wifi_html", "wifi_setup_html", "basics_html", "network_html"]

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
        if key and key == main_key(self.uci):
            # the form shows the current password: unchanged, nothing to do
            key = ""
        for name in (ssid, ssid_5g):
            if name and not 1 <= len(name.encode()) <= 32:
                return "The Wi-Fi name needs 1 to 32 characters"
        if key and not 8 <= len(key) <= 63:
            return "The Wi-Fi password needs 8 to 63 characters"
        if (ssid or ssid_5g or key) and not vpn.radios(self.uci):
            return "The router has no Wi-Fi"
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

    async def set_network_setup(self, hash, params):
        await self.ensure_state()
        params = {k: str(v) for k, v in params.items() if v not in (None, "")}
        try:
            batch = network_batch(self.uci, params)
        except (ValueError, uci.UciError) as err:
            return str(err)
        if not batch:
            return None
        old_host = self.config.get("host")
        new_host = old_host
        lan_ip = lan_address(self.uci)
        if (
            params.get("lan_ip")
            and params.get("lan_proto") != "dhcp"
            and old_host == lan_ip
        ):
            new_host = params["lan_ip"]
        mac = None
        if params.get("lan_proto") == "dhcp" and old_host == lan_ip:
            # the main router gives it an address: found again by its MAC
            mac = await asyncio.to_thread(arp_mac, old_host)
            if not mac:
                return (
                    "fhempy doesn't know the MAC address of the router, give it "
                    "a fixed address (lan_ip=...)"
                )
        try:
            await self.router.check(
                "sh -c " + shlex_quote(NETWORK_APPLY_SCRIPT), stdin=batch.text()
            )
        except RouterError as err:
            return f"Failed: {err}"
        self.create_async_task(self.reconnect_after_network(old_host, new_host, mac))
        return (
            "Saved, the router applies it now. fhempy connects again"
            + (f" at {new_host}" if new_host != old_host else "")
            + ", otherwise the router restores the old settings after 3 minutes."
        )

    async def reconnect_after_network(self, old_host, new_host, mac):
        await self.set_readings(setup="network changed, connecting again")
        await asyncio.sleep(RECONNECT_FIRST_WAIT)
        deadline = asyncio.get_running_loop().time() + RECONNECT_SECONDS
        while asyncio.get_running_loop().time() < deadline:
            host = new_host
            if mac:
                host = await asyncio.to_thread(find_by_mac, mac, old_host) or old_host
            self.router.configure(
                host,
                int(self.config.get("port") or 22),
                self.config.get("user") or "root",
            )
            try:
                await self.router.check(CONFIRM_COMMAND)
            except RouterError:
                await asyncio.sleep(RECONNECT_RETRY_WAIT)
                continue
            self.config["host"] = host
            await self.save_config()
            await self.set_readings(setup=f"network changed, connected at {host}")
            self.reconnect_now()
            return
        self.router.configure(
            old_host,
            int(self.config.get("port") or 22),
            self.config.get("user") or "root",
        )
        await self.set_readings(
            setup="router not reachable after the change, it restores the old "
            "network settings"
        )

    def network_html(self):
        name = self.js_name()
        mode = network_mode(self.uci)
        lan = lan_interface(self.uci)
        wan = self.uci.get("network", {}).get("wan", {})
        dhcp = self.uci.get("dhcp", {}).get("lan", {})

        def field(label, key, value="", kind="text", extra=""):
            return ui.field(
                label,
                f"<input name='{key}' type='{kind}' value='"
                f"{html.escape(str(value or ''))}'{extra}>",
            )

        def choose(key, options, current, change=True):
            return ui.select(
                key, options, current, " onchange='owNetMode(this)'" if change else ""
            )

        dhcp_on = dhcp.get("ignore") != "1"
        fields = (
            "<fieldset><div class='owGrid'>"
            + ui.field(
                "The router ...",
                choose(
                    "mode",
                    [
                        (MODE_ROUTER, "provides the internet (WAN, firewall, DHCP)"),
                        (MODE_AP, "is behind a main router (access point / client)"),
                    ],
                    mode,
                ),
                wide=True,
            )
            + "</div></fieldset><fieldset><legend>Home network (LAN)</legend>"
            "<div class='owGrid'>"
            + ui.field(
                "Address of the router",
                choose(
                    "lan_proto",
                    [("static", "fixed"), ("dhcp", "from the main router (DHCP)")],
                    lan.get("proto", "static"),
                ),
            )
            + field("Address", "lan_ip", lan_address(self.uci))
            + field("Netmask", "lan_netmask", lan.get("netmask") or "255.255.255.0")
            + "<div class='owAp'>"
            + field("Main router (gateway)", "lan_gateway", lan.get("gateway"))
            + "</div></div></fieldset><fieldset class='owRouter'><legend>Internet "
            "(WAN)</legend><div class='owGrid'>"
            + ui.field(
                "Connection",
                choose(
                    "wan_proto",
                    [
                        ("dhcp", "automatic (DHCP, e.g. behind a modem)"),
                        ("pppoe", "PPPoE (user and password of the provider)"),
                        ("static", "fixed address"),
                    ],
                    wan.get("proto"),
                ),
            )
            + "<div class='owPppoe'>"
            + field("User", "wan_user", wan.get("username"))
            + "</div><div class='owPppoe'>"
            + field(
                "Password",
                "wan_password",
                wan.get("password"),
                "password",
                " autocomplete='new-password'",
            )
            + "</div><div class='owWanStatic'>"
            + field("Address", "wan_ip", wan.get("ipaddr"))
            + "</div><div class='owWanStatic'>"
            + field("Netmask", "wan_netmask", wan.get("netmask") or "255.255.255.0")
            + "</div><div class='owWanStatic'>"
            + field("Gateway", "wan_gateway", wan.get("gateway"))
            + "</div><div class='owWanStatic'>"
            + field("DNS servers", "wan_dns", " ".join(as_list(wan.get("dns"))))
            + "</div></div></fieldset><fieldset class='owRouter'><legend>DHCP "
            "(addresses for the devices)</legend><div class='owGrid'>"
            + ui.field(
                "DHCP server",
                choose(
                    "dhcp",
                    [("on", "on"), ("off", "off")],
                    "on" if dhcp_on else "off",
                    False,
                ),
            )
            + field(
                "First address (100 = .100)",
                "dhcp_start",
                dhcp.get("start") or 100,
                "number",
            )
            + field(
                "Number of addresses", "dhcp_limit", dhcp.get("limit") or 150, "number"
            )
            + field("Lease time", "dhcp_leasetime", dhcp.get("leasetime") or "12h")
            + "</div></fieldset>"
        )
        body = (
            ui.form(
                name,
                "network_setup",
                fields,
                "Save",
                note="A wrong setting can cut the router off: if fhempy can't "
                "reach it afterwards, the router restores the old settings after "
                "3 minutes.",
                cls="owNet",
            ).replace("<div class='owGrid'><fieldset>", "<div><fieldset>", 1)
            + "<script>document.querySelectorAll('form.owNet select').forEach("
            "function(s){owNetMode(s);});</script>"
        )
        return ui.fold(
            "network",
            "Internet and home network",
            ("Router" if mode == MODE_ROUTER else "Access point / client")
            + " · "
            + html.escape(lan_address(self.uci) or "address from DHCP"),
            body,
        )

    def router_country(self):
        for section in self.uci.get("wireless", {}).values():
            if section.get(".type") == "wifi-device" and section.get("country"):
                return section["country"]
        return None

    def wifi_rows(self, networks):
        from .openwrt import qr_image, wifi_qr_text

        rows = []
        for wifi in networks:
            badges = []
            if wifi["guest"]:
                badges.append(ui.badge("guest", "accent"))
            if wifi["mode"] != "ap":
                badges.append(ui.badge(html.escape(wifi["mode"])))
            encryption = ENCRYPTIONS.get(wifi["encryption"], wifi["encryption"])
            sub = ui.meta(
                html.escape(BANDS.get(wifi["band"], wifi["band"])),
                html.escape(encryption),
                "network " + html.escape(wifi["network"]) if wifi["network"] else "",
                ("Password " + ui.secret(wifi["key"])) if wifi["key"] else "",
            )
            key = "wifi-" + wifi["section"]
            side = extra = ""
            if wifi["mode"] == "ap" and wifi["ssid"]:
                side = ui.reveal(key, "QR code")
                extra = ui.hidden(
                    key,
                    "<div class='owQr'>"
                    + qr_image(wifi_qr_text(wifi["ssid"], wifi["key"]))
                    + "</div>",
                )
            rows.append(
                ui.row(
                    "on" if wifi["on"] else "off",
                    html.escape(wifi["ssid"] or wifi["section"]) + "".join(badges),
                    sub,
                    side,
                    extra=extra,
                )
            )
        return "".join(rows)

    def wifi_html(self):
        networks = wifi_networks(self.uci)
        on = sum(1 for w in networks if w["on"])
        body = (
            "<div class='owList'>" + self.wifi_rows(networks) + "</div>"
            if networks
            else "<div class='owEmpty'>No Wi-Fi set up</div>"
        )
        return ui.card(
            "wifi",
            "Wi-Fi networks",
            f"{on} of {len(networks)} on · as set up on the router",
            body=body,
            wide=True,
        )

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
        wifi_fields = ""
        if radios:
            wifi_fields = ui.field(
                "Wi-Fi name", ui.text_input("ssid", ssid, extra=" maxlength='32'")
            )
            if any(r.get("band") in ("5g", "6g") for r in radios.values()):
                wifi_fields += ui.field(
                    "Wi-Fi name 5 GHz",
                    ui.text_input(
                        "ssid_5g",
                        ssid_5g if ssid_5g != ssid else "",
                        "empty: the same",
                        " maxlength='32'",
                    ),
                )
            wifi_fields += ui.field(
                "Wi-Fi password",
                "<input name='wifi_password' type='password' minlength='8' "
                "maxlength='63' autocomplete='new-password' "
                f"value='{html.escape(main_key(self.uci) or '')}' "
                "placeholder='empty: unchanged'>",
            )
        system_fields = (
            ui.field(
                "Name of the router",
                ui.text_input("hostname", system.get("hostname") or ""),
            )
            + ui.field("Time zone", ui.text_input("timezone", zone, "Europe/Vienna"))
            + ui.field(
                "New root password (router and LuCI)",
                "<input name='root_password' type='password' minlength='8' "
                "autocomplete='new-password' placeholder='empty: unchanged'>",
            )
        )
        self._wifi_setup = (
            ui.fold(
                "wifi",
                "Wi-Fi name and password",
                ui.meta(
                    html.escape(ssid or ""),
                    "Wi-Fi off" if wifi_off else "",
                ),
                ui.form(
                    name,
                    "router_setup",
                    ui.field(
                        "Country (Wi-Fi rules)",
                        ui.text_input("country", country, extra=" maxlength='2'"),
                    )
                    + wifi_fields,
                    "Save",
                    note="The normal Wi-Fi of every radio. Empty fields stay as "
                    "they are. Changing the Wi-Fi disconnects its devices for a "
                    "moment.",
                ),
                opened=wifi_off,
            )
            if radios
            else ""
        )
        return ui.fold(
            "gear",
            "Router",
            ui.meta(
                html.escape(system.get("hostname") or "OpenWrt"),
                html.escape(system.get("zonename") or "no time zone"),
            ),
            ui.form(
                name,
                "router_setup",
                system_fields,
                "Save",
                note="Name, time zone and password, as in LuCI after flashing. "
                "Empty fields stay as they are.",
            ),
        )

    def wifi_setup_html(self):
        """the Wi-Fi part of the basic setup, shown in the Wi-Fi area"""
        self.basics_html()
        return self._wifi_setup


# --- network: router or access point, LAN address, internet, DHCP ---

MODE_ROUTER = "router"
MODE_AP = "ap"
WAN_PROTOS = ("dhcp", "pppoe", "static")
ROLLBACK_SECONDS = 180
RECONNECT_SECONDS = 150
DHCP_KEYS = ("dhcp_start", "dhcp_limit", "dhcp_leasetime")
RECONNECT_FIRST_WAIT = 8
RECONNECT_RETRY_WAIT = 5
# the network settings change: the router restores the old ones after
# ROLLBACK_SECONDS unless fhempy reaches it at its new address (like LuCI)
NETWORK_APPLY_SCRIPT = f"""set -e
rm -rf /tmp/fhempy-rollback; mkdir -p /tmp/fhempy-rollback
cp /etc/config/network /etc/config/dhcp /etc/config/firewall /tmp/fhempy-rollback/
uci batch
uci commit
( sleep 2; reload_config; sleep {ROLLBACK_SECONDS}
  if [ -d /tmp/fhempy-rollback ]; then
    cp /tmp/fhempy-rollback/* /etc/config/; rm -rf /tmp/fhempy-rollback; reload_config
  fi ) >/dev/null 2>&1 </dev/null &
"""
CONFIRM_COMMAND = "rm -rf /tmp/fhempy-rollback"


def ipv4(value, what):
    try:
        return str(ipaddress.IPv4Address(str(value).strip()))
    except ValueError:
        raise ValueError(f"{what}: invalid address {value}") from None


def lan_interface(state):
    return state.get("network", {}).get("lan", {})


def network_mode(state):
    lan = lan_interface(state)
    dhcp = state.get("dhcp", {}).get("lan", {})
    if lan.get("proto") == "dhcp" or (
        dhcp.get("ignore") == "1"
        and state.get("network", {}).get("wan", {}).get("auto") == "0"
    ):
        return MODE_AP
    return MODE_ROUTER


def lan_address(state):
    lan = lan_interface(state)
    ip = as_list(lan.get("ipaddr"))
    return ip[0].split("/")[0] if ip else ""


def network_batch(state, params):
    """UCI changes of the network form, ValueError with a readable reason"""
    batch = uci.Batch()
    network = state.get("network", {})
    mode = params.get("mode") or network_mode(state)
    if mode not in (MODE_ROUTER, MODE_AP):
        raise ValueError("mode: router or ap")
    lan_proto = params.get("lan_proto") or (
        "static" if params.get("lan_ip") or mode == MODE_ROUTER else None
    )
    if mode == MODE_ROUTER and lan_proto == "dhcp":
        raise ValueError("A router needs a fixed address in its own network")
    if lan_proto == "static":
        ip = ipv4(params.get("lan_ip") or lan_address(state), "Address of the router")
        if not ipaddress.IPv4Address(ip).is_private:
            raise ValueError(f"{ip} is not an address of a home network")
        batch.option("network", "lan", "proto", "static")
        batch.option("network", "lan", "ipaddr", ip)
        batch.option(
            "network", "lan", "netmask", params.get("lan_netmask") or "255.255.255.0"
        )
        if mode == MODE_AP:
            gateway = ipv4(params.get("lan_gateway") or "", "Gateway (main router)")
            batch.option("network", "lan", "gateway", gateway)
            batch.option("network", "lan", "dns", [gateway])
        else:
            for option in ("gateway", "dns"):
                if option in network.get("lan", {}):
                    batch.delete("network", "lan", option)
    elif lan_proto == "dhcp":
        batch.option("network", "lan", "proto", "dhcp")
        for option in ("ipaddr", "netmask", "gateway", "dns"):
            if option in network.get("lan", {}):
                batch.delete("network", "lan", option)
    elif lan_proto:
        raise ValueError("lan_proto: static or dhcp")
    if mode == MODE_AP:
        if any(params.get(key) for key in DHCP_KEYS) and params.get("dhcp") != "off":
            raise ValueError(
                "In access point mode the main router gives out the addresses"
            )
        # the main router gives out addresses and the internet
        if "lan" in state.get("dhcp", {}):
            batch.option("dhcp", "lan", "ignore", True)
            batch.option("dhcp", "lan", "dhcpv6", "disabled")
            batch.option("dhcp", "lan", "ra", "disabled")
        for wan in ("wan", "wan6"):
            if wan in network:
                batch.option("network", wan, "auto", False)
        return batch
    for wan in ("wan", "wan6"):
        if network.get(wan, {}).get("auto") == "0":
            batch.delete("network", wan, "auto")
    wan_batch(batch, network, params)
    dhcp_batch(batch, state, params)
    return batch


def wan_batch(batch, network, params):
    proto = params.get("wan_proto")
    if not proto:
        return
    if proto not in WAN_PROTOS:
        raise ValueError("wan_proto: dhcp, pppoe or static")
    if "wan" not in network:
        raise ValueError("The router has no WAN interface")
    old = network["wan"]
    batch.option("network", "wan", "proto", proto)
    for option in ("username", "password", "ipaddr", "netmask", "gateway", "dns"):
        if option in old:
            batch.delete("network", "wan", option)
    if proto == "pppoe":
        if not params.get("wan_user") or not params.get("wan_password"):
            raise ValueError("PPPoE needs user and password of your provider")
        batch.option("network", "wan", "username", params["wan_user"])
        batch.option("network", "wan", "password", params["wan_password"])
    elif proto == "static":
        batch.option(
            "network", "wan", "ipaddr", ipv4(params.get("wan_ip") or "", "WAN address")
        )
        batch.option(
            "network", "wan", "netmask", params.get("wan_netmask") or "255.255.255.0"
        )
        gateway = ipv4(params.get("wan_gateway") or "", "WAN gateway")
        batch.option("network", "wan", "gateway", gateway)
        dns = [
            ipv4(d, "DNS")
            for d in re.split(r"[\s,;]+", params.get("wan_dns") or "")
            if d
        ]
        batch.option("network", "wan", "dns", dns or [gateway])


def dhcp_batch(batch, state, params):
    current = state.get("dhcp", {}).get("lan")
    dhcp = params.get("dhcp")
    if dhcp not in (None, "", "on", "off"):
        raise ValueError("dhcp: on or off")
    if current is None:
        if dhcp != "on":
            return
        batch.section("dhcp", "lan", "dhcp", interface="lan")
        current = {}
    if dhcp == "off":
        batch.option("dhcp", "lan", "ignore", True)
        return
    switch_on = dhcp == "on" or (
        params.get("mode") == MODE_ROUTER and current.get("ignore") == "1"
    )
    if switch_on:
        if "ignore" in current:
            batch.delete("dhcp", "lan", "ignore")
        for option in ("dhcpv6", "ra"):
            if current.get(option) == "disabled":
                batch.option("dhcp", "lan", option, "server")
    for key, option in (("dhcp_start", "start"), ("dhcp_limit", "limit")):
        if params.get(key):
            try:
                value = int(params[key])
            except ValueError:
                raise ValueError(f"{key}: a number") from None
            if not 1 <= value <= 250:
                raise ValueError(f"{key}: 1 to 250")
            batch.option("dhcp", "lan", option, value)
    if params.get("dhcp_leasetime"):
        lease = str(params["dhcp_leasetime"]).strip().lower()
        if not re.match(r"^\d{1,4}[mhd]$", lease):
            raise ValueError("dhcp_leasetime: e.g. 12h, 30m or 1d")
        batch.option("dhcp", "lan", "leasetime", lease)


def shlex_quote(text):
    import shlex

    return shlex.quote(text)


def arp_mac(ip, path="/proc/net/arp"):
    """MAC address of ip in the ARP table of this computer"""
    try:
        with open(path, encoding="ascii") as f:
            for line in f.readlines()[1:]:
                fields = line.split()
                if (
                    len(fields) >= 4
                    and fields[0] == ip
                    and fields[3] != "00:00:00:00:00:00"
                ):
                    return fields[3].lower()
    except OSError:
        pass
    return None


def find_by_mac(mac, near, path="/proc/net/arp"):
    """address of a MAC in the /24 network around near: a UDP packet to
    every address makes this computer ask for their MAC (ARP), no root
    needed"""
    try:
        net = ipaddress.IPv4Network(f"{near}/24", strict=False)
    except ValueError:
        return None
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        for host in net.hosts():
            try:
                sock.sendto(b"", (str(host), 9))
            except OSError:
                continue
    import time

    time.sleep(2)
    try:
        with open(path, encoding="ascii") as f:
            for line in f.readlines()[1:]:
                fields = line.split()
                if len(fields) >= 4 and fields[3].lower() == mac:
                    return fields[0]
    except OSError:
        pass
    return None
