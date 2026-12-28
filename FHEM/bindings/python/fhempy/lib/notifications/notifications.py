"""Notification center: technical notifications with buttons in one place.

Other modules hand notifications over with core/notify.py (e.g. a new
Zigbee2MQTT version with release notes and an Update button). FHEMWEB shows
a bell with the number of open notifications on every page (FWEXT script
www/fhempy/notifications.js) and the list on the detail page. Changes reach
the open pages right away (FW_runJavascript over the existing longpoll),
nothing polls. Phones get a push message only if attr push names a push
device (opt-in).

set commands: publish/withdraw (used by modules, JSON as text or urlsafe
base64), dismiss, snooze, run (button), undismiss_all, clear.
"""

import asyncio
import base64
import binascii
import functools
import json
import os
import re
import time

from .. import fhem, generic, utils
from ..core import notify

FWEXT_KEY = "/fhempy_notifications"
LEVELS = notify.LEVELS
MAX_ITEMS = 200
MAX_TEXT = 300
MAX_DETAILS = 6000
MAX_ACTIONS = 3
SNOOZE_OPTIONS = {"1h": 3600, "4h": 4 * 3600, "1d": 86400, "1w": 7 * 86400}
STATE = {
    "DE": ("keine Benachrichtigungen", "1 Benachrichtigung", "{} Benachrichtigungen"),
    "EN": ("no notifications", "1 notification", "{} notifications"),
}


def decode(text):
    """JSON as text or urlsafe base64"""
    text = str(text or "").strip()
    if text.startswith("{"):
        data = json.loads(text)
    else:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", text):
            raise ValueError("expected JSON or base64")
        try:
            raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
            data = json.loads(raw.decode("utf-8"))
        except (binascii.Error, UnicodeDecodeError) as exc:
            raise ValueError(f"invalid data: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    return data


def dumps(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def text_value(value, limit):
    """str or {"DE": .., "EN": ..}, cut to limit"""
    if isinstance(value, dict):
        return {
            str(k).upper()[:2]: str(v)[:limit]
            for k, v in value.items()
            if isinstance(v, (str, int, float))
        }
    return str(value if value is not None else "")[:limit]


def translate(value, lang):
    if isinstance(value, dict):
        return value.get(lang) or value.get("EN") or next(iter(value.values()), "")
    return value


def check_url(url):
    """https://..., /path or ?detail=... (FHEMWEB)"""
    url = str(url or "")[:500]
    if url and not re.match(r"^(https?://|/|\?)", url):
        raise ValueError("url must start with https://, / or ?")
    return url


def clean_action(entry):
    """button: label with FHEM command (cmd) or page (url)"""
    if not isinstance(entry, dict) or not (entry.get("cmd") or entry.get("url")):
        raise ValueError("an action needs label and cmd or url")
    if entry.get("cmd"):
        label = text_value(entry.get("label") or entry["cmd"], 40)
        return {"label": label, "cmd": str(entry["cmd"])[:500]}
    label = text_value(entry.get("label") or "Open", 40)
    return {"label": label, "url": check_url(entry["url"])}


def clean_item(data, now):
    """checked notification from publish"""
    key = str(data.get("key") or "").strip()
    if not key or len(key) > 200 or not re.fullmatch(r"[^\s]+", key):
        raise ValueError("key missing or invalid (no spaces)")
    title = text_value(data.get("title"), MAX_TEXT)
    if not title:
        raise ValueError("title missing")
    level = data.get("level") or "info"
    if level not in LEVELS:
        raise ValueError(f"level must be one of {', '.join(LEVELS)}")
    url = check_url(data.get("url"))
    actions = [clean_action(e) for e in list(data.get("actions") or [])[:MAX_ACTIONS]]
    return {
        "key": key,
        "source": str(data.get("source") or key.split(":", 1)[0])[:100],
        "title": title,
        "message": text_value(data.get("message"), MAX_TEXT * 2),
        "details": text_value(data.get("details"), MAX_DETAILS),
        "url": url,
        "level": level,
        "revision": str(data.get("revision") or "")[:100],
        "actions": actions,
        "progress": bool(data.get("progress")),
        "created": now,
        "updated": now,
    }


class notifications(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.items = {}
        # key -> revision the user dismissed
        self.dismissed = {}
        self._wake_task = None
        self._wake_at = None
        self._stopping = False
        self._lang = "EN"

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        notify.expect(self)
        try:
            await self._define(hash, args, argsh)
        except BaseException:
            # pending() goes through FHEM again, e.g. to a device in a worker
            notify.unregister(self.handle_command, self)
            raise

    async def _define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)
        await self.set_set_config(
            {
                "publish": {
                    "args": ["data"],
                    "text": True,
                    "help": "Creates or updates a notification (used by "
                    'modules): JSON like {"key":"heating:filter","title":'
                    '"Change the filter","level":"warning","actions":'
                    '[{"label":"Done","cmd":"set heating filter_changed"}]}',
                },
                "withdraw": {
                    "args": ["key"],
                    "help": "Removes a notification (key, or JSON from modules).",
                },
                "dismiss": {
                    "args": ["key"],
                    "help": "Hides a notification. It comes back when the module "
                    "reports something new (e.g. the next version).",
                },
                "snooze": {
                    "args": ["key", "time"],
                    "help": "Hides a notification for a while: 1h, 4h, 1d or 1w.",
                },
                "run": {
                    "args": ["key", "button"],
                    "help": "Runs the command of a button (1 = first button).",
                },
                "undismiss_all": {"help": "Shows all dismissed notifications again."},
                "clear": {"help": "Removes all notifications."},
            }
        )
        await self.set_get_config(
            {
                "list": {"args": [], "help": "All notifications as JSON."},
                "page": {"args": [], "help": "The page (used by FHEMWEB)."},
            }
        )
        await self.set_attr_config(
            {
                "bell": {
                    "default": "1",
                    "options": "0,1",
                    "help": "1: FHEMWEB shows the bell with the number of open "
                    "notifications on every page.",
                },
                "push": {
                    "default": "",
                    "help": "Name of a push device: new notifications are also "
                    "sent to the phones (with buttons). Empty: only FHEMWEB.",
                },
                "push_level": {
                    "default": "info",
                    "options": "info,warning,error",
                    "help": "Lowest level which is sent to the phones.",
                },
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language, default from attr global language.",
                },
            }
        )
        await self.set_icon("message_attention")
        await utils.run_blocking(functools.partial(self.load))
        fhem.register_event_listener("global", self.handle_global)
        await fhem.setEventDevices(self.hash, ["global"])
        notify.register(self.handle_command, self)
        await self.adopt_pending()
        self.create_async_task(self.start())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        notify.unregister(self.handle_command, self)
        fhem.unregister_event_listener("global", self.handle_global)
        await self.setup_bell(False)
        await super().Undefine(hash)

    async def start(self):
        self._lang = await self.language()
        await self.setup_bell(str(self._attr_bell) == "1")
        await self.changed()

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        name = json.dumps(self.hash["NAME"]).replace("<", generic._JS_ESCAPED_LT)
        return (
            '<div id="fhempyNotifications"></div><script>'
            'jQuery.getScript(FW_root+"/fhempy/notifications.js",'
            f"function(){{fhempyNotifications.page({name})}})</script>"
        )

    def get_page(self, hash, params):
        return self.page()

    # --- storage ------------------------------------------------------------

    def data_path(self):
        return os.path.join(
            os.getcwd(), ".fhempy", "notifications", f"{self.hash['NAME']}.json"
        )

    def load(self):
        try:
            with open(self.data_path(), encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            return
        except (OSError, ValueError):
            self.logger.exception("Failed to read notifications")
            return
        if not isinstance(data, dict):
            return
        self.items = {
            k: v
            for k, v in (data.get("items") or {}).items()
            if isinstance(v, dict) and v.get("key") == k
        }
        self.dismissed = {
            str(k): str(v) for k, v in (data.get("dismissed") or {}).items()
        }

    def _write(self, text):
        path = self.data_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(tmp, path)

    async def save(self):
        text = dumps({"items": self.items, "dismissed": self.dismissed})
        try:
            await utils.run_blocking(functools.partial(self._write, text))
        except OSError:
            self.logger.exception("Failed to save notifications")

    # --- language and FHEMWEB -----------------------------------------------

    async def language(self):
        lang = str(getattr(self, "_attr_language", "") or "")
        if not lang:
            cmd = "AttrVal('global', 'language', 'EN')"
            lang = str(await fhem.sendCommandHash(self.hash, cmd) or "")
        return "DE" if lang.upper() == "DE" else "EN"

    async def set_attr_language(self, hash):
        if not self._stopping and hasattr(self, "hash"):
            self._lang = await self.language()
            await self.setup_bell(str(self._attr_bell) == "1")
            await self.changed(notify_pages=False)

    async def set_attr_bell(self, hash):
        if not self._stopping and hasattr(self, "hash"):
            await self.setup_bell(str(self._attr_bell) == "1")

    async def handle_global(self, device, reading, value):
        event, _, rest = str(value).partition(" ")
        words = rest.split(" ")
        # notifications of a deleted device are gone with it, a renamed one
        # publishes under its new name (the buttons have the old one)
        if (
            (event == "DELETED" and rest and len(words) == 1)
            or (event == "RENAMED" and len(words) == 2)
            or (event == "ATTR" and words[1:] == ["disable", "1"])
        ):
            notify.forget(words[0])
            await self.withdraw({"prefix": words[0] + ":"})
        elif event in ("ATTR", "DELETEATTR") and rest.startswith("global language"):
            await self.set_attr_language(self.hash)

    async def setup_bell(self, enable):
        """FHEMWEB loads the bell script on every page (FWEXT)"""
        key = fhem.perlString(FWEXT_KEY)
        if enable:
            script = fhem.perlString(
                "/fhempy/notifications.js?dev="
                + self.hash["NAME"]
                + "&lang="
                + self._lang
            )
            cmd = f"$data{{FWEXT}}{{{key}}}{{SCRIPT}} = {script}; 'ok'"
        else:
            cmd = f"delete $data{{FWEXT}}{{{key}}}; 'ok'"
        await fhem.sendCommandHash(self.hash, cmd)

    # --- notifications ------------------------------------------------------

    def is_open(self, item, now=None):
        now = now or time.time()
        if self.dismissed.get(item["key"]) == item.get("revision", ""):
            return False
        return float(item.get("snoozed_until") or 0) <= now

    def open_items(self):
        now = time.time()
        return [i for i in self.items.values() if self.is_open(i, now)]

    def view(self, item, lang):
        now = time.time()
        state = "open"
        if self.dismissed.get(item["key"]) == item.get("revision", ""):
            state = "dismissed"
        elif float(item.get("snoozed_until") or 0) > now:
            state = "snoozed"
        return {
            "key": item["key"],
            "source": item.get("source", ""),
            "title": translate(item["title"], lang),
            "message": translate(item.get("message", ""), lang),
            "details": translate(item.get("details", ""), lang),
            "url": item.get("url", ""),
            "level": item.get("level", "info"),
            "progress": bool(item.get("progress")),
            "actions": [
                {"label": translate(a["label"], lang), "url": a.get("url", "")}
                for a in item.get("actions", [])
            ],
            "created": item.get("created", 0),
            "updated": item.get("updated", 0),
            "snoozed_until": item.get("snoozed_until") or 0,
            "last_action": item.get("last_action"),
            "state": state,
        }

    def ordered(self, items):
        rank = {"error": 0, "warning": 1, "info": 2}
        return sorted(
            items, key=lambda i: (rank.get(i.get("level"), 3), -i.get("updated", 0))
        )

    def get_list(self, hash, params):
        lang = self._lang
        views = [self.view(i, lang) for i in self.ordered(self.items.values())]
        return dumps(
            {
                "lang": lang,
                "open": [v for v in views if v["state"] == "open"],
                "later": [v for v in views if v["state"] != "open"],
            }
        )

    async def changed(self, notify_pages=True):
        """readings, open FHEMWEB pages, timer for snoozed notifications"""
        open_items = self.open_items()
        count = len(open_items)
        texts = STATE[self._lang]
        state = texts[min(count, 2)].format(count)
        worst = ""
        for level in LEVELS:
            if any(i.get("level") == level for i in open_items):
                worst = level
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "count", count)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "level", worst or "none")
        await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        await fhem.readingsEndUpdate(self.hash, 1)
        if notify_pages:
            await fhem.FW_runJavascript(
                self.hash,
                "if(window.fhempyNotifications)fhempyNotifications.changed("
                + dumps({"dev": self.hash["NAME"], "count": count, "level": worst})
                + ")",
            )
        self.schedule_wake()

    def schedule_wake(self):
        """counts again when the next snoozed notification is due"""
        now = time.time()
        due = [
            float(i["snoozed_until"])
            for i in self.items.values()
            if float(i.get("snoozed_until") or 0) > now
        ]
        wake_at = min(due) if due and not self._stopping else None
        running = self._wake_task is not None and not self._wake_task.done()
        if running and wake_at == self._wake_at:
            return
        if running:
            self._wake_task.cancel()
        self._wake_task = None
        self._wake_at = wake_at
        if wake_at is None:
            return
        self._wake_task = self.create_async_task(self.wake(wake_at - now + 1))

    async def wake(self, delay):
        await asyncio.sleep(delay)
        self._wake_task = None
        self._wake_at = None
        for item in self.items.values():
            if 0 < float(item.get("snoozed_until") or 0) <= time.time():
                item["snoozed_until"] = 0
        await self.save()
        await self.changed()

    async def publish(self, data):
        now = int(time.time())
        item = clean_item(data, now)
        key = item["key"]
        old = self.items.get(key)
        is_new = old is None or old.get("revision") != item["revision"]
        if old is not None and not self.merge(old, item, is_new):
            # nothing changed, no events
            return
        if is_new and self.dismissed.get(key) not in (None, item["revision"]):
            del self.dismissed[key]
        self.items[key] = item
        self.limit()
        await self.save()
        if is_new and self.is_open(item):
            await fhem.readingsSingleUpdate(self.hash, "new", key, 1)
            if not item["progress"]:
                await self.send_push(item)
        await self.changed()

    def merge(self, old, item, is_new):
        """keeps what the user did with the notification; False if nothing
        changed"""
        item["created"] = old.get("created", item["created"])
        if is_new:
            return True
        item["snoozed_until"] = old.get("snoozed_until", 0)
        item["last_action"] = old.get("last_action")
        return old.get("progress") != item["progress"] or not self.same(old, item)

    def limit(self):
        if len(self.items) <= MAX_ITEMS:
            return
        oldest = sorted(self.items.values(), key=lambda i: i.get("updated", 0))
        for entry in oldest[: len(self.items) - MAX_ITEMS]:
            self.items.pop(entry["key"], None)

    @staticmethod
    def same(old, new):
        fields = ("title", "message", "details", "url", "level", "actions")
        return all(old.get(f) == new.get(f) for f in fields)

    async def withdraw(self, data):
        key = str(data.get("key") or "")
        prefix = str(data.get("prefix") or "")
        if prefix:
            keep = data.get("keep") or []
            keys = [k for k in self.items if k.startswith(prefix) and k not in keep]
        else:
            keys = [key] if key in self.items else []
        if not keys:
            return
        for key in keys:
            self.items.pop(key, None)
            self.dismissed.pop(key, None)
        await self.save()
        await self.changed()

    async def handle_command(self, command):
        """publish/withdraw of modules in this process"""
        name, _, data = command.partition(" ")
        try:
            if name == "publish":
                await self.publish(decode(data))
            elif name == "withdraw":
                await self.withdraw(decode(data))
        except ValueError as exc:
            self.logger.error(f"Invalid notification: {exc}")

    async def adopt_pending(self):
        """notifications modules of this process handed over before this
        device existed (or while it was being defined again)"""
        changed = False
        for key, item in notify.pending().items():
            if item is None:
                if key in self.items:
                    self.items.pop(key)
                    changed = True
                continue
            try:
                await self.publish(item)
            except ValueError:
                continue
        if changed:
            await self.save()

    # --- phones -------------------------------------------------------------

    async def send_push(self, item):
        device = str(getattr(self, "_attr_push", "") or "").strip()
        if not device:
            return
        wanted = str(getattr(self, "_attr_push_level", "") or "info")
        if LEVELS.index(item["level"]) < LEVELS.index(
            wanted if wanted in LEVELS else "info"
        ):
            return
        lang = self._lang
        title = translate(item["title"], lang)
        text = translate(item.get("message", ""), lang) or title
        options = {"title": title}
        if item.get("url"):
            options["url"] = item["url"]
        commands = [a for a in item.get("actions", []) if a.get("cmd")]
        links = [a["url"] for a in item.get("actions", []) if a.get("url")]
        if links and not item.get("url"):
            options["url"] = links[0]
        for action in commands[:2]:
            number = item["actions"].index(action)
            label = translate(action["label"], lang).replace(":", " ")
            name = "action2" if "action" in options else "action"
            options[name] = (
                f"{label}:set {self.hash['NAME']} run {item['key']} {number + 1}"
            )
        cmd = f"{device} message" + "".join(
            f' {k}="{self.push_text(v)}"' for k, v in options.items()
        )
        cmd += " " + self.push_text(text)
        result = await fhem.run_command(
            self.hash, f"CommandSet(undef, {fhem.perlString(cmd)}) // ''"
        )
        if result:
            self.logger.warning(f"Push to {device} failed: {result}")

    @staticmethod
    def push_text(text):
        return re.sub(r"[\r\n]+", " ", str(text)).replace('"', "'")

    # --- set ----------------------------------------------------------------

    async def set_publish(self, hash, params):
        try:
            await self.publish(decode(params["data"]))
        except ValueError as exc:
            return str(exc)
        return ""

    async def set_withdraw(self, hash, params):
        text = str(params["key"])
        try:
            data = decode(text) if ":" not in text or text.startswith("{") else {}
        except ValueError:
            data = {}
        await self.withdraw(data or {"key": text})
        return ""

    async def set_dismiss(self, hash, params):
        item = self.items.get(str(params["key"]))
        if item is None:
            return "Unknown notification"
        self.dismissed[item["key"]] = item.get("revision", "")
        item["snoozed_until"] = 0
        await self.save()
        await self.changed()
        return ""

    async def set_snooze(self, hash, params):
        item = self.items.get(str(params["key"]))
        if item is None:
            return "Unknown notification"
        seconds = SNOOZE_OPTIONS.get(str(params["time"]))
        if seconds is None:
            return "time: one of " + ", ".join(SNOOZE_OPTIONS)
        item["snoozed_until"] = int(time.time()) + seconds
        await self.save()
        await self.changed()
        return ""

    async def set_run(self, hash, params):
        item = self.items.get(str(params["key"]))
        if item is None:
            return "This notification is gone already"
        try:
            number = int(params["button"])
            if number < 1:
                raise IndexError
            action = item["actions"][number - 1]
            if not action.get("cmd"):
                raise KeyError
        except (ValueError, IndexError, KeyError):
            return "Unknown button"
        command = action["cmd"]
        self.logger.info(f"Button of notification {item['key']} runs: {command}")
        item["last_action"] = {
            "label": action["label"],
            "ts": int(time.time()),
        }
        await self.save()
        result = await fhem.sendCommandHash(
            self.hash,
            f"AnalyzeCommandChain(undef, {fhem.perlString(command)}) // ''",
        )
        await fhem.readingsSingleUpdate(self.hash, "last_action", command, 1)
        await self.changed()
        return str(result or "")

    async def set_undismiss_all(self, hash, params):
        self.dismissed = {}
        for item in self.items.values():
            item["snoozed_until"] = 0
        await self.save()
        await self.changed()
        return ""

    async def set_clear(self, hash, params):
        self.items = {}
        self.dismissed = {}
        await self.save()
        await self.changed()
        return ""
