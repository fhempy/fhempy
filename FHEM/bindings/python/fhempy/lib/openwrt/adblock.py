"""Ad and tracker blocker of the router: whichever is there is used, in
this order: AdGuard Home (built into GL.iNet firmware, config adguardhome),
adblock (OpenWrt package, LuCI app), simple-adblock and adblock-lean.
fhempy switches it on and off the same way its own web interface does and
shows its numbers; the lists and settings stay in LuCI / the GL.iNet
interface. Without any blocker fhempy can install adblock."""

import json
import re
import shlex

from . import ui, uci
from .packages import install_script
from .router import RouterError

INSTALL = install_script("adblock", optional=("luci-app-adblock",))
SERVICES = ("adguardhome", "AdGuardHome", "adblock", "simple-adblock", "adblock-lean")
# per service: "@@ <name> <enabled 0/1> <running 0/1>", then its numbers
STATUS = r"""echo '##fhempy adblock'
for s in adguardhome AdGuardHome adblock simple-adblock adblock-lean; do
  [ -x /etc/init.d/$s ] || continue
  e=0; /etc/init.d/$s enabled && e=1
  r=0; ubus call service list "{\"name\":\"$s\"}" 2>/dev/null | grep -q '"running": true' && r=1
  echo "@@ $s $e $r"
  case $s in
    adblock) cat /var/run/adb_runtime.json /tmp/adb_runtime.json 2>/dev/null | head -c 4000;;
    adguardhome|AdGuardHome)
      p=$(uci -q get adguardhome.config.port || echo 3000)
      wget -q -T 2 -O- "http://127.0.0.1:$p/control/stats" 2>/dev/null | head -c 4000;;
  esac
  echo
done"""
LABELS = {
    "adguardhome": "AdGuard Home",
    "AdGuardHome": "AdGuard Home",
    "adblock": "adblock",
    "simple-adblock": "simple-adblock",
    "adblock-lean": "adblock-lean",
}


def parse_status(text):
    """{service: {"enabled", "running", "stats": {...}}} in the order found"""
    result = {}
    current = None
    for line in (text or "").splitlines():
        match = re.match(r"^@@ (\S+) ([01]) ([01])$", line)
        if match:
            current = match.group(1)
            result[current] = {
                "enabled": match.group(2) == "1",
                "running": match.group(3) == "1",
                "raw": "",
            }
        elif current:
            result[current]["raw"] += line + "\n"
    for name, entry in result.items():
        entry["stats"] = stats_of(name, entry.pop("raw"))
    return result


def stats_of(service, raw):
    """{"blocked_domains", "queries", "blocked", "last_run"} as far as known"""
    raw = raw.strip()
    stats = {}
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        data = {}
    if service == "adblock":
        # adblock 4.x: {"adblock_status": ..., "blocked_domains": "123", ...}
        data = data.get("data", data) if isinstance(data, dict) else {}
        number = re.sub(r"\D", "", str(data.get("blocked_domains") or ""))
        if number:
            stats["blocked_domains"] = int(number)
        if data.get("last_run"):
            stats["last_run"] = str(data["last_run"])
    elif isinstance(data, dict) and "num_dns_queries" in data:
        stats["queries"] = int(data.get("num_dns_queries") or 0)
        stats["blocked"] = int(data.get("num_blocked_filtering") or 0)
    return stats


# the option the web interface switches; the init script stays enabled for
# boot (GL.iNet AdGuard Home), so the option is what counts when it is there
OPTIONS = {
    "adguardhome": ("adguardhome", "enabled"),
    "AdGuardHome": ("adguardhome", "enabled"),
    "adblock": ("adblock", "adb_enabled"),
    "simple-adblock": ("simple-adblock", "enabled"),
}


def apply_options(found, state):
    """enabled as LuCI / the GL.iNet interface shows it"""
    for name, entry in found.items():
        config, option = OPTIONS.get(name, (None, None))
        for section in state.get(config, {}).values() if config else ():
            if option in section:
                entry["enabled"] = str(section[option]) in ("1", "on", "true", "yes")
                break
    return found


def pick(found):
    """the blocker in use: the one which is on, else the first found"""
    for name, entry in found.items():
        if entry["enabled"] or entry["running"]:
            return name
    return next(iter(found), None)


def switch_commands(service, on, state):
    """(uci batch, shell command) which switch a blocker on or off"""
    batch = uci.Batch()
    init = f"/etc/init.d/{shlex.quote(service)}"
    if service == "adblock":
        section = first_section(state, "adblock", "adblock") or "global"
        batch.option("adblock", section, "adb_enabled", on)
    elif service == "simple-adblock":
        section = first_section(state, "simple-adblock", "simple-adblock") or "config"
        batch.option("simple-adblock", section, "enabled", on)
    elif service in ("adguardhome", "AdGuardHome") and "adguardhome" in state:
        section = first_section(state, "adguardhome", "adguardhome") or "config"
        batch.option("adguardhome", section, "enabled", on)
    if on:
        command = f"{init} enable; {init} restart"
    elif batch.lines:
        # the option says off; the service stays enabled like in LuCI/GL.iNet
        command = f"{init} stop"
    else:
        command = f"{init} stop; {init} disable"
    return batch, command


def first_section(state, config, kind):
    sections = state.get(config, {})
    for name, section in sections.items():
        if section.get(".type") == kind:
            return name
    return next(iter(sections), None)


class AdblockMixin:
    SETS = {
        "adblock": {
            "args": ["state"],
            "options": "on,off",
            "help": "Switch the ad and tracker blocker of the router on or off "
            "(AdGuard Home, adblock, simple-adblock or adblock-lean, whichever "
            "is there).",
        },
        "adblock_install": {
            "help": "Install the adblock package on the router (lists in LuCI)."
        },
    }
    HTML = ["adblock_html"]
    AFTER_UPDATE = ["adblock_readings"]

    def adblock_found(self):
        return apply_options(parse_status(self.sections.get("adblock")), self.uci)

    async def adblock_readings(self):
        found = self.adblock_found()
        service = pick(found)
        if not service:
            await self.set_readings(adblock="none")
            return
        entry = found[service]
        readings = {
            "adblock": "on" if entry["enabled"] else "off",
            "adblock_service": LABELS.get(service, service),
        }
        stats = entry["stats"]
        if "blocked_domains" in stats:
            readings["adblock_blocked_domains"] = stats["blocked_domains"]
        if "queries" in stats:
            readings["adblock_queries"] = stats["queries"]
            readings["adblock_blocked"] = stats["blocked"]
        await self.set_readings(**readings)

    async def set_adblock(self, hash, params):
        await self.ensure_state()
        found = self.adblock_found()
        service = pick(found)
        if not service:
            return "No ad blocker on the router: set adblock_install"
        on = params.get("state") == "on"
        batch, command = switch_commands(service, on, self.uci)
        try:
            if batch.lines:
                await self.apply(batch)
            await self.router.check(command, limit=180)
        except (RouterError, uci.UciError) as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    async def set_adblock_install(self, hash, params):
        try:
            await self.router.check(INSTALL, limit=600)
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    def adblock_html(self):
        name = self.js_name()
        found = self.adblock_found()
        service = pick(found)
        if not service:
            # offered in "More functions" (System)
            return ""
        entry = found[service]
        stats = entry["stats"]
        parts = []
        if "blocked_domains" in stats:
            parts.append(
                f"{stats['blocked_domains']:,} domains blocked".replace(",", ".")
            )
        if "queries" in stats:
            share = (
                f" ({100 * stats['blocked'] / stats['queries']:.0f} %)"
                if stats["queries"]
                else ""
            )
            parts.append(
                f"{stats['blocked']:,} of {stats['queries']:,} requests blocked".replace(
                    ",", "."
                )
                + share
            )
        if entry["enabled"] and not entry["running"] and service != "adblock-lean":
            parts.append("enabled but not running")
        others = [LABELS.get(s, s) for s in found if s != service]
        return ui.card(
            "shield",
            "Ad blocker",
            ui.meta(
                ui.esc(LABELS.get(service, service)),
                *parts,
                ("also installed: " + ", ".join(others)) if others else "",
            ),
            side=ui.switch(
                entry["enabled"],
                f'owSwitch(this,{name},"adblock on","adblock off",true)',
                "Ad blocker on/off",
            ),
            wide=True,
        )
