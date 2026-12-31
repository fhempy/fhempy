import hashlib
import html
import json
import logging
import time

from .. import fhem, generic
from ..core import notify
from . import residents, zigbee_settings
from .engine import STATUS_CHECKING, Engine

USAGE = "Usage: define fhempy_discovery fhempy autodiscovery"
MAX_PARAMS = 6
# "warning" of the Material Symbols by Google, Apache License 2.0
WARNING_ICON = (
    '<svg viewBox="0 -960 960 960" width="20" height="20" aria-hidden="true" '
    'style="fill:currentColor;vertical-align:-4px;margin-right:6px"><path d="'
    "M92-120q-9 0-15.5-4T66-135q-4-7-4.5-14.5T66-165l388-670q5-8 11.5-11.5T"
    "480-850q8 0 14.5 3.5T506-835l388 670q5 8 4.5 15.5T894-135q-4 7-10.5 11"
    "t-15.5 4H92Zm52-60h672L480-760 144-180Zm361.5-65.5Q514-254 514-267t-8."
    "5-21.5Q497-297 484-297t-21.5 8.5Q454-280 454-267t8.5 21.5Q471-237 484-"
    "237t21.5-8.5Zm0-111Q514-365 514-378v-164q0-13-8.5-21.5T484-572q-13 0-2"
    "1.5 8.5T454-542v164q0 13 8.5 21.5T484-348q13 0 21.5-8.5ZM480-470Z"
    '"/></svg>'
)
ZIGBEE_PAIRING_SET = {
    "args": ["mode"],
    "options": "on,off",
    "params": {"mode": {"default": "on"}},
    "help": "Zigbee2MQTT lets new Zigbee devices join for 254s (on, default) or "
    "stops it (off). Only available while Zigbee2MQTT is running.",
}

ZIGBEE_SETTINGS_SET = {
    "args": ["bridge", "settings"],
    "help": "Changes settings of a running Zigbee2MQTT and restarts it if "
    "needed: &lt;bridge from get zigbee&gt; "
    "availability:on,homeassistant:on,log_level:info,mqtt_log:warning,"
    "last_seen:disable,elapsed:off (one or more).",
}


def js_value(value):
    return json.dumps(value, ensure_ascii=False).replace("<", generic._JS_ESCAPED_LT)


class autodiscovery(generic.FhemModule):
    """Finds devices in the network and via Bluetooth and offers to create
    them in a popup. All autodiscovery devices of a fhempy share one engine."""

    def __init__(self, logger):
        super().__init__(logger)
        self.engine = None
        self._notified_ids = set()
        self._notify_revision = ""
        self._attr_popup = 1
        self._attr_ble = "continuous"
        self._attr_ble_interval = 300
        self._attr_notify = ""
        self._attr_home_assistant = 1
        self._attr_mqtt = "auto"
        self._attr_mqtt_username = ""
        self._attr_mqtt_password = ""
        self._search = {}
        # devices created by the resident and tag dialogs, for the link
        self._created = {}
        # set commands, zigbeePairing only while a Zigbee2MQTT is running
        self._set_config = {}
        self._zigbee_running = None
        self._language = "EN"

    @staticmethod
    def validate_define(args, argsh):
        if len(args) != 3 or argsh:
            return USAGE
        return None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        error = self.validate_define(args, argsh)
        if error:
            return error
        await super().Define(hash, args, argsh)
        await self.set_attr_config(
            {
                "popup": {
                    "default": 1,
                    "format": "int",
                    "options": "0,1",
                    "help": "Show a popup on all open FHEMWEB pages when a new "
                    "device is found (default 1).",
                },
                "ble": {
                    "default": "continuous",
                    "options": "continuous,interval,off",
                    "help": "Bluetooth scan: continuous (default, pauses while "
                    "modules connect), interval (10s every ble_interval seconds) "
                    "or off.",
                },
                "ble_interval": {
                    "default": 300,
                    "format": "int",
                    "help": "Seconds between two Bluetooth scans with ble interval "
                    "(default 300). The scan falls back to it for an hour after "
                    "the Bluetooth adapter had to be reset.",
                },
                "notify": {
                    "default": "",
                    "help": "Name of a push device, new devices are also sent "
                    "to the phones.",
                },
                "home_assistant": {
                    "default": 1,
                    "format": "int",
                    "options": "0,1",
                    "help": "Also suggest integrations of Home Assistant for found "
                    "devices (default 1).",
                },
                "mqtt": {
                    "default": "auto",
                    "help": "MQTT broker for Home Assistant MQTT discovery: auto "
                    "(default: broker on this computer, brokers announced via "
                    "mDNS and of mqtt_ha_discovery), off or host[:port].",
                },
                "mqtt_username": {
                    "default": "",
                    "help": "Username of the MQTT broker, if needed.",
                },
                "mqtt_password": {
                    "default": "",
                    "help": "Password of the MQTT broker, if needed.",
                },
            }
        )
        self._set_config = {
            "scan": {"help": "Search for devices right now."},
            "create": {
                "args": ["id"],
                "argsh": ["name"] + [f"p{i}" for i in range(MAX_PARAMS)],
                "help": "Creates a found device: create &lt;id&gt; "
                "[name=&lt;device name&gt;] [p0=&lt;value&gt;...]",
            },
            "createAll": {"help": "Creates all found devices which need no input."},
            "recreate": {
                "args": ["id"],
                "help": "Sets up a device in FHEM again like a new one "
                "(readings, commands, state), the name stays.",
            },
            "recreateAll": {
                "help": "Sets up all MQTT devices in FHEM again like new "
                "ones, the names stay."
            },
            "ignore": {"args": ["id"], "help": "Don't offer this device again."},
            "unignore": {
                "args": ["id"],
                "help": "Offer an ignored device again.",
            },
            "searchPhones": {
                "help": "Searches the phones in the network, see Add resident."
            },
            "searchBluetooth": {"help": "Searches visible Bluetooth phones for 20s."},
            "searchTag": {
                "help": "Searches the Bluetooth tag held next to the "
                "Raspberry Pi for 15s."
            },
            "addResident": {
                "argsh": ["person", "mac", "bt"],
                "help": "addResident person=&lt;name&gt; [mac=&lt;MAC&gt;] "
                "[bt=&lt;Bluetooth address&gt;]: creates a ROOMMATE "
                "with the phone in the network and via Bluetooth.",
            },
            "addTag": {
                "argsh": ["title", "address"],
                "help": "addTag title=&lt;name&gt; address=&lt;address&gt;: "
                "presence of a Bluetooth tag.",
            },
        }
        await self.set_set_config(self._set_config)
        await self.set_get_config(
            {
                "candidates": {"help": "Found devices as JSON."},
                "device": {
                    "args": ["id"],
                    "help": "Name of the FHEM device created for a found device "
                    "(id), or the last added resident or tag.",
                },
                "zigbee": {
                    "help": "Zigbee2MQTT as JSON: running, pairing and its end "
                    "(epoch seconds), settings of each bridge."
                },
                "search": {
                    "args": ["kind"],
                    "help": "Result of searchPhones, searchBluetooth or searchTag "
                    "as JSON.",
                },
            }
        )
        await self.set_icon("rc_SEARCH")
        await self.update_language()
        self.engine = Engine.get_instance(self.logger)
        self._zigbee_running = None
        await self.engine.add_frontend(self)
        await self.zigbee_changed()

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await super().Undefine(hash)
        if self.engine is not None:
            await self.engine.remove_frontend(self)

    # --- used by the engine ---

    def ble_mode(self):
        return self._attr_ble

    def ble_interval(self):
        return self._attr_ble_interval

    def popup_enabled(self):
        return self._attr_popup == 1

    def home_assistant_enabled(self):
        return self._attr_home_assistant == 1

    def mqtt_settings(self):
        return (self._attr_mqtt, self._attr_mqtt_username, self._attr_mqtt_password)

    async def candidates_changed(self):
        self.engine.forget_old()
        count = len(self.engine.open_candidates())
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(
                self.hash,
                "state",
                {0: "no new devices", 1: "1 new device"}.get(
                    count, f"{count} new devices"
                ),
            )
            await fhem.readingsBulkUpdateIfChanged(self.hash, "new_devices", count)
            ble = self.engine.ble_state
            scanner = self.engine.ble_scanner
            if scanner is not None and scanner.scanning:
                ble += f" ({scanner.scanning})"
            await fhem.readingsBulkUpdateIfChanged(self.hash, "bluetooth", ble)
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "bluetooth_warning", self.ble_warning() or "none"
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)
        await self.update_notification()

    async def update_notification(self):
        """found devices in the notification center (one autodiscovery
        device publishes for all)"""
        if self.engine is None or self.engine.frontends[:1] != [self]:
            return
        found = sorted(
            self.engine.open_candidates(), key=lambda c: c.get("first_seen", 0)
        )
        if not found:
            self._notified_ids = set()
            await notify.withdraw(self.hash, "found")
            return
        ids = {c["id"] for c in found}
        # a device which is gone again (Bluetooth) is no news, a new one is
        if not ids <= self._notified_ids or not self._notify_revision:
            self._notified_ids = ids
            self._notify_revision = hashlib.sha256(
                "\n".join(sorted(ids)).encode()
            ).hexdigest()[:12]
        count = len(found)
        names = ", ".join(str(c.get("title") or c.get("name")) for c in found[:5])
        if count > 5:
            names += f" (+{count - 5})"
        await notify.publish(
            self.hash,
            "found",
            {
                "DE": "1 neues Gerät gefunden"
                if count == 1
                else f"{count} neue Geräte gefunden",
                "EN": "1 new device found"
                if count == 1
                else f"{count} new devices found",
            },
            names,
            revision=self._notify_revision,
            actions=[
                notify.link(
                    {"DE": "Einrichten", "EN": "Set up"},
                    f"?detail={self.hash['NAME']}#found",
                )
            ],
        )

    async def zigbee_changed(self):
        """Readings of Zigbee2MQTT, set zigbeePairing only while it runs"""
        status = self.engine.mqtt.zigbee_status()
        if status["running"] != self._zigbee_running:
            self._zigbee_running = status["running"]
            config = dict(self._set_config)
            if status["running"]:
                config["zigbeePairing"] = ZIGBEE_PAIRING_SET
                config["zigbeeSettings"] = ZIGBEE_SETTINGS_SET
            await self.set_set_config(config)
        if not status["running"]:
            pairing = "unavailable"
        elif status["pairing"]:
            pairing = "on"
        else:
            pairing = "off"
        settings = self.engine.mqtt.zigbee_settings()
        until = ""
        if status["pairing"] and status["until"]:
            until = time.strftime("%H:%M:%S", time.localtime(status["until"]))
        await fhem.readingsBeginUpdate(self.hash)
        try:
            await fhem.readingsBulkUpdateIfChanged(
                self.hash,
                "zigbee2mqtt",
                "running" if status["running"] else "not running",
            )
            await fhem.readingsBulkUpdateIfChanged(self.hash, "zigbee_pairing", pairing)
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "zigbee_pairing_until", until or "-"
            )
            # for the doctor module, before zigbee_settings which has the event
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, ".zigbee_settings", json.dumps(settings, sort_keys=True)
            )
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, "zigbee_settings", settings_text(settings)
            )
        finally:
            await fhem.readingsEndUpdate(self.hash, 1)

    def ble_warning(self):
        """Text if the Bluetooth scan can't run passively, '' otherwise"""
        scanner = self.engine.ble_scanner if self.engine else None
        problem = scanner.passive_problem if scanner is not None else ""
        if not problem:
            return ""
        # bleak is a requirement of this module, imported only when needed
        from ..core import ble_scanner

        if problem == ble_scanner.PASSIVE_NEEDS_EXPERIMENTAL:
            return (
                "BlueZ runs without --experimental, Bluetooth is scanned actively. "
                "That disturbs WiFi and connected Bluetooth devices more."
            )
        if problem == ble_scanner.PASSIVE_NEEDS_KERNEL:
            return (
                "Linux kernel older than 5.10, Bluetooth is scanned actively. "
                "Update the operating system to scan passively."
            )
        return ""

    def ble_warning_html(self):
        warning = self.ble_warning()
        if not warning:
            return ""
        box = (
            '<div style="margin:0 0 16px;padding:12px 14px;border-radius:16px;'
            'background:rgba(224,160,0,0.16)">'
            f"<b>{WARNING_ICON}{html.escape(warning)}</b>"
        )
        from ..core import ble_scanner

        if self.engine.ble_scanner.passive_problem != (
            ble_scanner.PASSIVE_NEEDS_EXPERIMENTAL
        ):
            return box + "</div>"
        command = ble_scanner.EXPERIMENTAL_COMMAND
        copy = (
            "var t=document.getElementById('fhempyBlueZCmd');t.select();"
            "if(navigator.clipboard){navigator.clipboard.writeText(t.value)}"
            "else{document.execCommand('copy')}"
            "this.innerText='Copied';return false;"
        )
        return (
            box + "<div style='margin:6px 0'>Run this once in a terminal of the "
            "Raspberry Pi, it starts BlueZ with --experimental, also after a "
            "reboot. fhempy switches to the passive scan within an hour, or right "
            "away after a restart of fhempy.</div>"
            '<textarea id="fhempyBlueZCmd" readonly rows="4" '
            'style="width:100%;box-sizing:border-box;font-family:monospace;'
            'font-size:12px">'
            f"{html.escape(command)}</textarea>"
            f'<a href="#" onclick="{html.escape(copy)}" style="display:inline-block;'
            "margin-top:6px;padding:8px 16px;border-radius:18px;"
            'background:var(--md-primary,#2F6FB3);text-decoration:none">'
            '<span style="color:var(--md-on-primary,#fff);font-weight:600">'
            "Copy command</span></a></div>"
        )

    def popup_javascript(self, function, *args):
        params = ",".join(js_value(arg) for arg in (self.hash["NAME"], *args))
        return (
            'jQuery.getScript(FW_root+"/fhempy/discovery.js",'
            f"function(){{fhempyDiscovery.{function}({params})}})"
        )

    async def show_popup(self, candidates):
        await fhem.FW_runJavascript(
            self.hash, self.popup_javascript("popup", public(candidates))
        )

    async def notify_phone(self, candidates):
        if not self._attr_notify:
            return
        names = ", ".join(f"{c['title']} ({c['kind']})" for c in candidates)
        url = f"?detail={self.hash['NAME']}"
        command = (
            f'set {self._attr_notify} message title="New device found" '
            f"url={url} {names}"
        )
        await fhem.sendCommandHash(self.hash, f"fhem({fhem.perlString(command)}, 1)")

    # --- attributes ---

    async def set_attr_ble(self, hash):
        if self.engine is not None and self.engine.running:
            await self.engine.update_ble()

    async def set_attr_ble_interval(self, hash):
        await self.set_attr_ble(hash)

    async def set_attr_home_assistant(self, hash):
        if self.engine is not None and self.engine.running:
            await self.engine.update_home_assistant()

    async def set_attr_mqtt(self, hash):
        if self.engine is not None and self.engine.running:
            self.engine.update_mqtt()

    async def set_attr_mqtt_username(self, hash):
        await self.set_attr_mqtt(hash)

    async def set_attr_mqtt_password(self, hash):
        await self.set_attr_mqtt(hash)

    # --- set ---

    async def set_scan(self, hash, params):
        self.create_async_task(self.engine.search_all(now=True))

    def _candidate_device(self, candidate_id):
        return (self.engine.candidates.get(candidate_id) or {}).get("device", "")

    async def _report(self, key, coro, device):
        """FHEM gets the reply of a set after a few ms already, the device is
        created in the background. The open dialog learns the result (error
        or name of the created device for the link) from this event."""
        try:
            ret = await coro
        except Exception as exc:
            await self._finished(key, str(exc) or exc.__class__.__name__, "")
            raise
        await self._finished(key, str(ret) if ret else "", "" if ret else device())
        return ret

    async def _finished(self, key, error, device):
        result = {"error": error, "device": device or ""}
        params = ",".join(js_value(v) for v in (self.hash["NAME"], key, result))
        try:
            await fhem.FW_runJavascript(
                self.hash,
                "if(window.fhempyDiscovery&&fhempyDiscovery.finished)"
                f"fhempyDiscovery.finished({params})",
            )
        except Exception:
            self.logger.exception("Couldn't send the result to FHEMWEB")

    async def set_create(self, hash, params):
        values = {}
        for i in range(MAX_PARAMS):
            if params.get(f"p{i}"):
                values[i] = str(params[f"p{i}"])
        return await self._report(
            params["id"],
            self.engine.create(self.hash, params["id"], params.get("name", ""), values),
            lambda: self._candidate_device(params["id"]),
        )

    async def set_createAll(self, hash, params):
        errors = []
        for candidate in self.engine.open_candidates():
            if candidate["params"] or candidate["action"] != "define":
                continue
            # a switch over from an old module only on its own button
            if candidate.get("replaces"):
                continue
            ret = await self.engine.create(self.hash, candidate["id"], "", {})
            if ret:
                errors.append(f"{candidate['title']}: {ret}")
        return "\n".join(errors)

    async def set_recreate(self, hash, params):
        return await self._report(
            params["id"],
            self.engine.recreate(params["id"]),
            lambda: self._candidate_device(params["id"]),
        )

    async def set_recreateAll(self, hash, params):
        errors = []
        for candidate in self.engine.recreatable():
            ret = await self.engine.recreate(candidate["id"])
            if ret:
                errors.append(f"{candidate['title']}: {ret}")
        return "\n".join(errors)

    async def set_zigbeePairing(self, hash, params):
        """Zigbee2MQTT lets new devices join for 254s (on) or stops (off),
        they show up as new devices"""
        return await self.engine.mqtt.permit_join(params["mode"] != "off")

    async def set_zigbeeSettings(self, hash, params):
        """The answer of Zigbee2MQTT can take longer than FHEM waits for a
        set, an error is also in the reading zigbee_settings_error"""
        try:
            wanted = zigbee_settings.parse(params["settings"])
        except ValueError as error:
            return str(error)
        await self._zigbee_settings_error("-")
        error = await self.engine.mqtt.change_zigbee_settings(params["bridge"], wanted)
        if error:
            await self._zigbee_settings_error(error)
        return error

    async def _zigbee_settings_error(self, text):
        await fhem.readingsSingleUpdate(self.hash, "zigbee_settings_error", text, 1)

    async def set_ignore(self, hash, params):
        await self.engine.ignore(params["id"])

    async def set_unignore(self, hash, params):
        await self.engine.unignore(params["id"])

    def _start_search(self, kind, coro):
        previous = self._search.get(kind)
        if previous and previous.get("task") and not previous["task"].done():
            coro.close()
            return
        entry = {"state": "searching", "result": None}
        self._search[kind] = entry

        async def run():
            try:
                entry["result"] = await coro
                entry["state"] = "done"
            except Exception as exc:
                self.logger.exception(f"{kind} search failed")
                entry["state"] = "failed"
                entry["error"] = str(exc) or exc.__class__.__name__

        entry["task"] = self.create_async_task(run())

    async def set_searchPhones(self, hash, params):
        self._start_search("phones", residents.find_phones(self.hash, self.logger))

    async def set_searchBluetooth(self, hash, params):
        self._start_search(
            "bluetooth",
            residents.find_bluetooth_phones(
                self.hash, self.logger, self.engine.ble_scanner
            ),
        )

    async def set_searchTag(self, hash, params):
        scanner = self.engine.ble_scanner
        if scanner is None:
            return "Bluetooth scan is off or not available (attribute ble)"
        self._start_search("tag", residents.find_tag(self.hash, scanner))

    async def set_addResident(self, hash, params):
        async def add():
            error, name = await residents.create_resident(
                self.hash,
                params.get("person", ""),
                params.get("mac", ""),
                params.get("bt", ""),
            )
            self._created["resident"] = name
            return error

        return await self._report(
            "resident", add(), lambda: self._created.get("resident", "")
        )

    async def set_addTag(self, hash, params):
        if not params.get("address"):
            return "address missing"

        async def add():
            error, name = await residents.create_tag(
                self.hash, params.get("title") or "tag", params["address"]
            )
            self._created["tag"] = name
            return error

        return await self._report("tag", add(), lambda: self._created.get("tag", ""))

    # --- get ---

    async def get_candidates(self, hash, params):
        """New devices, devices in FHEM and ignored devices; deleted devices
        are new again."""
        await self.engine.recheck()
        listed = [
            c for c in self.engine.candidates.values() if c["status"] != STATUS_CHECKING
        ]
        return json.dumps(
            public(listed, self.engine.alternative_to), ensure_ascii=False
        )

    async def get_device(self, hash, params):
        """Name of the created device: candidate id, resident or tag"""
        candidate = self.engine.candidates.get(params["id"]) or {}
        return candidate.get("device") or self._created.get(params["id"], "")

    async def get_zigbee(self, hash, params):
        mqtt = self.engine.mqtt
        return json.dumps({**mqtt.zigbee_status(), "bridges": mqtt.zigbee_settings()})

    async def get_search(self, hash, params):
        entry = self._search.get(params["kind"])
        if entry is None:
            return json.dumps({"state": "idle"})
        return json.dumps(
            {
                "state": entry["state"],
                "result": entry.get("result"),
                "error": entry.get("error", ""),
            },
            ensure_ascii=False,
        )

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        # without the engine (Define not finished) there is nothing to show
        page = ""
        if self.engine:
            page = self.page_html()
            # FHEM waits for this page and answers nothing meanwhile: a changed
            # language counts from the next visit
            self.create_async_task(self.update_language())
        return self.ble_warning_html() + page + str(detail)

    async def update_language(self):
        self._language = await fhem.AttrVal("global", "language", "EN")

    def page_html(self):
        """Found devices, Zigbee pairing, residents and tags, drawn by the
        browser in the language of FHEM"""
        script = self.popup_javascript("page", "#fhempyDiscoveryPage", self._language)
        return (
            '<div id="fhempyDiscoveryPage" class="fhempyDiscovery fdPage"></div>'
            f"<script>{script}</script>"
        )


def settings_text(bridges):
    """'availability on, log_level info ...' for the reading"""
    texts = [
        (f"{bridge['base']}: " if len(bridges) > 1 else "")
        + ", ".join(f"{name} {value}" for name, value in bridge["settings"].items())
        for bridge in bridges.values()
    ]
    return "; ".join(texts) or "-"


def public(candidates, alternative_to=None):
    """The values of the candidates the browser needs. alternative_to: what is
    better for the same device"""
    keys = (
        "id",
        "module",
        "title",
        "model",
        "kind",
        "name",
        "ip",
        "action",
        "params",
        "hint",
        "logo",
        "icon",
        "prefill",
        "status",
        "source",
        "device",
        "deleted",
        "can_recreate",
        "replaces",
        "setup_page",
        "ha",
        "tested",
    )
    result = []
    for c in candidates:
        values = {k: c[k] for k in keys if k in c}
        if callable(c.get("details")):
            values["details"] = _details(c)
        better = alternative_to(c) if alternative_to else ""
        if better:
            values["alternative_to"] = better
        result.append(values)
    return result


def _details(candidate):
    """The device itself is offered even if its details fail"""
    try:
        return candidate["details"]()
    except Exception:
        logging.getLogger(__name__).exception(
            f"Failed to get the details of {candidate.get('id')}"
        )
        return {}
