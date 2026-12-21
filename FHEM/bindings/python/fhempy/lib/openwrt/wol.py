"""Wake-on-LAN: the router sends the magic packet into the home network
(etherwake, the tool of LuCI's Wake on LAN page; without it the function
is offered in "More functions").
Devices of the list get "Wake up" in their menu while they are offline;
targets saved in /etc/config/etherwake are shown too."""

import shlex

from . import clients as cl
from . import ui
from .packages import install_script
from .router import RouterError

INSTALL = install_script("etherwake", optional=("luci-app-wol",))
MISSING = 127


def wake_command(iface, mac):
    i, m = shlex.quote(iface), shlex.quote(mac)
    return (
        f"if command -v etherwake >/dev/null; then etherwake -D -i {i} {m}; "
        f"elif command -v ether-wake >/dev/null; then ether-wake -i {i} {m}; "
        f"else exit {MISSING}; fi"
    )


def targets(state):
    """[(name, mac)] of /etc/config/etherwake"""
    result = []
    for name, opts in state.get("etherwake", {}).items():
        mac = cl.normal_mac(opts.get("mac"))
        if opts.get(".type") == "target" and mac:
            result.append((opts.get("name") or name, mac))
    return result


class WolMixin:
    SETS = {
        "wake": {
            "args": ["device"],
            "help": "Wake a device up with Wake-on-LAN (MAC, IP or name of the "
            "list; the device must allow it in its BIOS/network settings).",
        },
    }
    HTML = ["wol_html"]
    CLIENT_BUTTONS = ["wol_buttons"]

    def wol_interface(self, client):
        dev = (client or {}).get("dev")
        lan = self.lan_devices()
        if dev and dev in lan:
            return dev
        if "br-lan" in lan or not lan:
            return "br-lan"
        return sorted(lan)[0]

    async def set_wake(self, hash, params):
        await self.ensure_state()
        text = str(params.get("device") or "").strip()
        mac, client = self.find_client(text)
        if not mac:
            for name, target in targets(self.uci):
                if text.lower() == name.lower():
                    mac, client = target, {}
        if not mac:
            return f"Unknown device {text}: MAC, IP or name of the list"
        command = wake_command(self.wol_interface(client), mac)
        try:
            status, out = await self.router.run(command)
            if status == MISSING:
                return "etherwake is not installed: set wol_install (More functions)"
            if status != 0:
                lines = [x for x in out.splitlines() if x.strip()]
                raise RouterError(lines[-1] if lines else f"exit code {status}")
        except RouterError as err:
            return f"Failed: {err}"
        await self.set_readings(wake_last=client.get("name") or mac)
        return None

    def wol_buttons(self, client):
        if client.get("online") or client.get("band") or not self.has_wol():
            # phones and laptops in the Wi-Fi don't wake up this way
            return {}
        name = self.js_name()
        return {
            "menu": [
                ui.item(
                    "Wake up (Wake-on-LAN)",
                    f'owCmd({name},"wake {client["mac"]}")',
                )
            ]
        }

    def wol_html(self):
        found = targets(self.uci)
        if not found:
            return ""
        name = self.js_name()
        rows = [
            ui.row(
                "on" if (self.clients.get(mac) or {}).get("online") else "off",
                ui.esc(label),
                f"<span class='owMac'>{ui.esc(mac)}</span>",
                ui.button("Wake up", f'owCmd({name},"wake {mac}")'),
            )
            for label, mac in found
        ]
        return ui.card(
            "devices",
            "Wake-on-LAN",
            "devices saved in LuCI → Services → Wake on LAN",
            body="<div class='owList'>" + "".join(rows) + "</div>",
        )
