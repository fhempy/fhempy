"""Functions that need a package the router doesn't have yet. Their cards
only appear once the package is there; until then they are listed in one
card "More functions" (System) with what they do, which package they need
and the free flash space, and are installed only with a click there."""

from . import adblock, ddns, sqm, ui, updates, usage, wol
from .router import RouterError

TOOLS = ("etherwake", "ether-wake", "owut")
STATUS = (
    "echo '##fhempy tools'; for t in etherwake ether-wake owut; do "
    "command -v $t >/dev/null && echo $t; done; "
    "df -k /overlay 2>/dev/null | tail -n 1"
)


def parse_tools(text):
    """({tool names}, free flash in kB or None)"""
    tools, free = set(), None
    for line in (text or "").splitlines():
        words = line.split()
        if len(words) == 1 and words[0] in TOOLS:
            tools.add(words[0])
        elif len(words) >= 4 and words[3].isdigit():
            free = int(words[3])
    return tools, free


class ExtrasMixin:
    SETS = {
        "wol_install": {"help": "Install etherwake (Wake-on-LAN) on the router."},
        "owut_install": {
            "help": "Install owut (firmware upgrades that keep packages and "
            "settings) on the router."
        },
    }
    HTML = ["extras_html"]

    def router_tools(self):
        return parse_tools(self.sections.get("tools"))

    def has_tool(self, *names):
        tools, _ = self.router_tools()
        return any(n in tools for n in names)

    def has_wol(self):
        return self.has_tool("etherwake", "ether-wake")

    def owut_possible(self):
        """owut exists from OpenWrt 24.10 on, never for GL.iNet firmware"""
        version = updates.version_key(self.firmware_version())
        return not self.is_glinet() and bool(version) and version[0] >= 24

    async def install_package(self, command):
        try:
            await self.router.check(command, limit=600)
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    async def set_wol_install(self, hash, params):
        return await self.install_package(wol.INSTALL)

    async def set_owut_install(self, hash, params):
        if not self.owut_possible():
            return "owut needs OpenWrt 24.10 or newer (not on GL.iNet firmware)"
        return await self.install_package(updates.INSTALL_OWUT)

    def missing_functions(self):
        """[(title, what it does, package, set command)]"""
        missing = []
        if self.usage_state()[0] == "missing":
            missing.append(
                (
                    "Data usage per device",
                    "today and this month for every device, as readings",
                    "nlbwmon + luci-app-nlbwmon",
                    "usage_install",
                )
            )
        if not adblock.pick(self.adblock_found()):
            missing.append(
                (
                    "Ad blocker",
                    "blocks ads and trackers for all devices; lists in LuCI",
                    "adblock + luci-app-adblock",
                    "adblock_install",
                )
            )
        if self.ddns_run()[0] == "missing" and not self.uci.get("ddns"):
            missing.append(
                (
                    "Dynamic DNS",
                    "a name for your internet address that stays the same",
                    "ddns-scripts + luci-app-ddns",
                    "ddns_install",
                )
            )
        if not self.sqm_installed() and not sqm.queues(self.uci):
            missing.append(
                (
                    "Smart queue (SQM)",
                    "no lag in video calls and games while someone downloads",
                    "sqm-scripts + luci-app-sqm",
                    "sqm_install",
                )
            )
        if not self.has_wol():
            missing.append(
                (
                    "Wake-on-LAN",
                    "wake computers of the network from the device list",
                    "etherwake + luci-app-wol",
                    "wol_install",
                )
            )
        if not self.has_tool("owut") and self.owut_possible():
            missing.append(
                (
                    "Firmware upgrade",
                    "new OpenWrt versions with your packages and settings",
                    "owut + luci-app-attendedsysupgrade",
                    "owut_install",
                )
            )
        return missing

    def extras_html(self):
        missing = self.missing_functions()
        if not missing:
            return ""
        name = self.js_name()
        _, free = self.router_tools()
        rows = [
            ui.row(
                "off",
                ui.esc(title),
                ui.meta(ui.esc(what), "packages " + f"<code>{ui.esc(package)}</code>"),
                ui.button(
                    "Install",
                    f'owCmd({name},"{command}",true)',
                    title=f"opkg/apk {package}",
                ),
            )
            for title, what, package, command in missing
        ]
        note = (
            "The LuCI page of each function is installed too, so everything stays "
            "editable in LuCI. Installing needs internet on the router"
            + (f" · free flash {free / 1024:.1f} MB" if free is not None else "")
            + ". Nothing is installed without a click here."
        )
        return ui.card(
            "gear",
            "More functions",
            f"{len(missing)} more need a package on the router",
            body="<div class='owList'>"
            + "".join(rows)
            + f"</div><p class='owNote'>{note}</p>",
        )
