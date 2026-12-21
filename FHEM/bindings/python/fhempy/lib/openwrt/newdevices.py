"""New devices: a notification when a device the router has never seen joins
the network, with the buttons Known and Block. Blocked devices get no
internet and can't reach anything at home (firewall rules with their MAC
address, LuCI Network > Firewall > Traffic Rules)."""

import asyncio

from ..core import notify
from . import ui, uci
from .hosts import host_section
from .router import RouterError

BLOCK_PREFIX = "fh_block"
WIFI_SETTLE = 10


def block_section(mac):
    return host_section(mac).replace("fh_host", BLOCK_PREFIX)


def blocked(state):
    """{mac} of the devices blocked by fhempy"""
    result = set()
    for name, section in state.get("firewall", {}).items():
        if section.get(".type") == "rule" and name.startswith(BLOCK_PREFIX + "_"):
            for mac in uci.as_list(section.get("src_mac")):
                result.add(str(mac).lower())
    return result


def block_batch(mac, label, zone):
    batch = uci.Batch()
    common = {"src": zone, "src_mac": [mac], "proto": "all", "target": "REJECT"}
    # to the internet and other networks
    batch.section(
        "firewall",
        block_section(mac),
        "rule",
        name=f"fhempy block {label}",
        dest="*",
        **common,
    )
    # to the router itself (LuCI, DNS)
    batch.section(
        "firewall",
        block_section(mac) + "_in",
        "rule",
        name=f"fhempy block {label} (router)",
        **common,
    )
    return batch


def unblock_batch(state, mac):
    batch = uci.Batch()
    batch.delete_prefix(state, "firewall", block_section(mac))
    return batch


class NewDevicesMixin:
    ATTRS = {
        "new_device_notifications": {
            "default": "on",
            "options": "on,off",
            "help": "Notification when a device joins the network that the "
            "router has never seen before.",
        },
    }
    SETS = {
        "device_known": {
            "args": ["device"],
            "help": "A new device is fine: no more notification.",
        },
        "device_block": {
            "args": ["device"],
            "help": "Block a device: no internet, no access to anything at home.",
        },
        "device_unblock": {
            "args": ["device"],
            "help": "Allow a blocked device again.",
        },
    }
    AFTER_UPDATE = ["check_new_devices"]
    ON_WIFI_CONNECT = ["new_device_on_wifi"]
    CLIENT_BUTTONS = ["new_device_buttons"]

    async def check_new_devices(self):
        known = self.config.get("known_devices")
        if known is None:
            # first start: everything there now is known
            self.config["known_devices"] = sorted(self.clients)
            self.config["new_devices"] = []
            await self.save_config()
            return
        new = self.config.setdefault("new_devices", [])
        added = [
            mac
            for mac, client in self.clients.items()
            if client.get("online") and mac not in known and mac not in new
        ]
        for mac in added:
            new.append(mac)
            client = self.clients[mac]
            await self.set_readings(
                last_new_device=f"{client.get('name') or '?'} {mac}"
            )
            if self._attr_new_device_notifications == "on":
                await self.notify_new_device(mac, client)
        if added:
            await self.save_config()
        await self.set_readings(new_devices=len(new))

    async def new_device_on_wifi(self, mac):
        known = self.config.get("known_devices")
        if known is None or mac in known or mac in self.config.get("new_devices", []):
            return
        # name and address come with DHCP a moment later
        await asyncio.sleep(WIFI_SETTLE)
        try:
            await self.refresh()
        except RouterError:
            return
        await self.check_new_devices()

    async def notify_new_device(self, mac, client):
        name = self.hash["NAME"]
        device = client.get("name") or mac
        how = client.get("connection") or "?"
        await notify.publish(
            self.hash,
            "new_" + mac.replace(":", ""),
            {
                "DE": f"Neues Gerät im Netzwerk: {device}",
                "EN": f"New device in the network: {device}",
            },
            message={
                "DE": f"{mac}, Adresse {client.get('ip') or '?'}, über {how}. "
                "Kennst du es?",
                "EN": f"{mac}, address {client.get('ip') or '?'}, via {how}. "
                "Do you know it?",
            },
            level="warning",
            revision=mac,
            actions=[
                notify.action(
                    {"DE": "Bekannt", "EN": "Known"}, f"set {name} device_known {mac}"
                ),
                notify.action(
                    {"DE": "Sperren", "EN": "Block"}, f"set {name} device_block {mac}"
                ),
            ],
        )

    def device_mac(self, device):
        mac, _ = self.find_client(device)
        return mac

    async def mark_known(self, mac):
        known = self.config.get("known_devices") or []
        if mac not in known:
            known.append(mac)
        self.config["known_devices"] = known
        new = self.config.get("new_devices") or []
        if mac in new:
            new.remove(mac)
        self.config["new_devices"] = new
        await self.save_config()
        await notify.withdraw(self.hash, "new_" + mac.replace(":", ""))
        await self.set_readings(new_devices=len(new))

    async def set_device_known(self, hash, params):
        mac = self.device_mac(params.get("device"))
        if not mac:
            return f"Unknown device {params.get('device')}"
        await self.mark_known(mac)
        return None

    async def set_device_block(self, hash, params):
        await self.ensure_state()
        mac = self.device_mac(params.get("device"))
        if not mac:
            return f"Unknown device {params.get('device')}"
        client = self.clients.get(mac, {})
        label = client.get("name") or mac
        try:
            await self.apply(block_batch(mac, label, self.zones()["lan"]))
        except RouterError as err:
            return f"Failed: {err}"
        await self.mark_known(mac)
        await self.refresh()
        return None

    async def set_device_unblock(self, hash, params):
        await self.ensure_state()
        mac = self.device_mac(params.get("device"))
        if not mac or mac not in blocked(self.uci):
            return f"{params.get('device')} is not blocked"
        try:
            await self.apply(unblock_batch(self.uci, mac))
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    def new_device_buttons(self, client):
        name = self.js_name()
        mac = client["mac"]
        if mac in blocked(self.uci):
            return {
                "badge": ui.badge("blocked", "bad"),
                "action": ui.button("Allow", f'owCmd({name},"device_unblock {mac}")'),
            }
        block = ui.item(
            "Block (no network)",
            f'owCmd({name},"device_block {mac}",true)',
            danger=True,
        )
        if mac in (self.config.get("new_devices") or []):
            return {
                "badge": ui.badge("new", "warn"),
                "action": ui.button(
                    "Known", f'owCmd({name},"device_known {mac}")', "primary"
                ),
                "menu": [block],
            }
        return {"menu": [block]} if client.get("online") else {}
