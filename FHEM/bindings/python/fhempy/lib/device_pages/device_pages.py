"""Device pages: the web pages of WLED, printers, routers, NAS... inside FHEM.

One page in FHEMWEB lists the web pages of the home (discover.py finds them) and
opens them right there. FHEMWEB passes them on (tunnel.py, proxy.py), so they
work wherever FHEMWEB works, away from home too, isolated from FHEM.
"""

import asyncio
import copy
import functools
import json
import os
import time

from .. import fhem, generic, utils
from ..core import page_answers
from ..home_organizer.home_organizer import (
    decode,
    dumps,
    keep_reply,
    page_html,
    page_language,
    read_file,
)
from . import discover, proxy, store, tunnel

FIRST_SEARCH = 30
SEARCH_INTERVAL = 24 * 3600
SAVE_DELAY = 3
MENU_FIELDS = ("id", "name", "module", "device")
# pages which were found and are gone for so long are removed
FORGET_AFTER = 30 * 24 * 3600


def local_address():
    """address of this computer FHEM is connected to, the proxy listens there.
    Loopback if FHEM runs on the same computer"""
    ws = getattr(getattr(fhem, "wsconnection", None), "wsconnection", None)
    try:
        address = str(ws.local_address[0])
    except (AttributeError, IndexError, TypeError):
        return "127.0.0.1"
    address = address.removeprefix("::ffff:")
    return "127.0.0.1" if address == "::1" or ":" in address else address


class device_pages(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.pages = {}
        self.proxy = None
        self._answers = page_answers.PageAnswers(self)
        self._replies = {}
        self._searching = None
        self._last_search = 0
        self._last_error = ""
        self._save_task = None
        self._unique_id = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_attr_config(
            {
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language of the page, default from attr global language.",
                },
                "search_network": {
                    "default": "on",
                    "options": "on,off",
                    "help": "off: only addresses of FHEM devices, the home network "
                    "isn't searched for other pages.",
                },
            }
        )
        await self.set_set_config(
            {
                "search": {"help": "Search for web pages now."},
                "known": {
                    "help": "Take over the pages of ESPHome and Zigbee2MQTT "
                    "(used by these modules).",
                },
                "add": {
                    "args": ["url", "name"],
                    "params": {"name": {"optional": True, "default": ""}},
                    "help": "Add a page, e.g. 192.168.1.20 or https://nas:5001.",
                },
                "remove": {
                    "args": ["url"],
                    "help": "Remove a page and what is stored for it.",
                },
                "apply": {
                    "args": ["data"],
                    "help": "Change made on the page (used by the page).",
                },
            }
        )
        await self.set_get_config(
            {
                "pages": {"args": [], "help": "All web pages as JSON."},
                "open": {
                    "args": ["id", "look"],
                    "params": {"look": {"optional": True, "default": ""}},
                    "help": "Secret address of a page in FHEMWEB (used by the page).",
                },
                "page": {"args": [], "help": "The page (used by FHEMWEB)."},
                "reply": {
                    "args": ["rid"],
                    "help": "Result of a change of the page (used by the page).",
                },
            }
        )
        await self.set_icon("it_internet")
        self._unique_id = await fhem.getUniqueId(hash)
        await self.load()
        self.proxy = proxy.Proxy(hash["NAME"], self.pages, self.save_later, self.logger)
        address = local_address()
        await self.proxy.start(address)
        result = await fhem.sendCommandHash(
            hash, tunnel.open_cmd(hash["NAME"], address, self.proxy.port)
        )
        if result != "ok":
            self.logger.error(f"FHEMWEB can't show the pages: {result}")
        await self.update_state()
        self.create_async_task(self.search_loop())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        await super().Undefine(hash)
        if self.proxy is not None:
            await fhem.sendCommandHash(hash, tunnel.close_cmd(hash["NAME"]))
            await self.proxy.stop()
        if self._save_task is not None:
            self._save_task = None
            await self.save()

    # FHEM FUNCTION
    @classmethod
    async def Delete(cls, hash):
        def remove():
            try:
                os.remove(data_path(hash["NAME"]))
            except FileNotFoundError:
                pass

        await utils.run_blocking(functools.partial(remove))

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        return page_html(self.hash["NAME"], "fhempyDevicePages", "device_pages.js")

    def get_page(self, hash, params):
        return self.page()

    # --- storage ------------------------------------------------------------

    async def load(self):
        data = await utils.run_blocking(
            functools.partial(read_file, data_path(self.hash["NAME"]), self.logger)
        )
        self._last_search = data.get("searched") or 0
        for key, page in (data.get("pages") or {}).items():
            login = page.get("login")
            if login:
                try:
                    login["password"] = await utils.async_decrypt_string(
                        login["password"], self._unique_id
                    )
                except Exception:
                    self.logger.warning(f"The login of {page['name']} is lost")
                    page.pop("login")
            self.pages[key] = page

    async def save(self):
        pages = copy.deepcopy(self.pages)
        for page in pages.values():
            if page.get("login"):
                page["login"]["password"] = await utils.async_encrypt_string(
                    page["login"]["password"], self._unique_id
                )
        text = json.dumps(
            {"searched": self._last_search, "pages": pages}, ensure_ascii=False
        )
        await utils.run_blocking(
            functools.partial(store.write_private, data_path(self.hash["NAME"]), text)
        )

    def save_later(self):
        """pages change cookies and storage often"""
        if self._save_task is None:
            self._save_task = self.create_async_task(self._save_soon())

    async def _save_soon(self):
        await asyncio.sleep(SAVE_DELAY)
        self._save_task = None
        await self.save()

    async def update_state(self):
        shown = [p for p in self.pages.values() if not p.get("hidden")]
        state = f"{len(shown)} page{'' if len(shown) == 1 else 's'}"
        if self._searching:
            state = "searching"
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "pages", len(shown))
        # Fresh UI puts these pages into its menu
        view = [p for p in self.view() if not p["hidden"]]
        for reading, field in (("menu_pages", "menu"), ("device_menu", "device")):
            pages = [{k: p[k] for k in MENU_FIELDS} for p in view if p[field]]
            await fhem.readingsBulkUpdateIfChanged(self.hash, reading, dumps(pages))
        await fhem.readingsEndUpdate(self.hash, 1)

    # --- search -------------------------------------------------------------

    async def search_loop(self):
        wait = self._last_search + SEARCH_INTERVAL - time.time()
        await asyncio.sleep(max(FIRST_SEARCH if self.pages else 1, wait))
        while True:
            await self.start_search()
            await asyncio.sleep(SEARCH_INTERVAL)

    def start_search(self):
        """the running search or a new one"""
        if self._searching is None:
            self._searching = self.create_async_task(self._search())
        return asyncio.shield(self._searching)

    async def _search(self):
        try:
            await self.update_state()
            search = discover.Search(
                self.hash, self.logger, self._attr_search_network != "off"
            )
            self.merge(await search.known(), complete=False)
            self.merge(await search.run())
            self._last_error = ""
        except Exception as err:
            self.logger.exception("Search for web pages failed")
            self._last_error = utils.describe_exception(err)
        finally:
            self._last_search = time.time()
            self._searching = None
        await self.save()
        await self.update_state()

    def merge(self, found, complete=True):
        """complete: pages which are not in found don't answer"""
        now = time.time()
        for new in found:
            key = store.page_id(new["url"])
            old = self.pages.get(key) or self._same_page(new)
            if old is None:
                self.pages[key] = old = {"url": new["url"], "path": new["path"]}
            elif not old.get("own"):
                old["path"] = new["path"]
            for field in ("name", "device", "alias", "room", "module"):
                old[field] = new[field]
            old["seen"] = now
            old["online"] = True
        if not complete:
            return
        urls = {new["url"] for new in found}
        missing = {k: p for k, p in self.pages.items() if p["url"] not in urls}
        for key, page in missing.items():
            page["online"] = False
            if not page.get("own") and now - page.get("seen", 0) > FORGET_AFTER:
                del self.pages[key]
                self.proxy.close_page(key)

    def _same_page(self, new):
        """a page which switched to https, or whose device got a new address"""
        for key, page in self.pages.items():
            if page["url"] == new["url"]:
                return page
        if not new["device"]:
            return None
        for key, page in self.pages.items():
            same = page.get("device") == new["device"] and page["name"] == new["name"]
            if same and not page.get("own"):
                if store.host_of(page["url"]) == store.host_of(new["url"]):
                    continue
                page["url"] = new["url"]
                self.proxy.close_page(key)
                return page
        return None

    # --- commands -----------------------------------------------------------

    def set_search(self, hash, params):
        self.start_search()

    async def set_known(self, hash, params):
        search = discover.Search(self.hash, self.logger)
        self.merge(await search.known(), complete=False)
        await self.save()
        await self.update_state()

    async def set_add(self, hash, params):
        try:
            await self.add(params["url"], params.get("name", ""))
        except ValueError as err:
            return str(err)

    async def set_remove(self, hash, params):
        text = params["url"]
        found = [k for k, p in self.pages.items() if text in (k, p["url"])]
        if not found:
            return f"There is no page {text}"
        await self.remove(found[0])
        return None

    async def add(self, url, title=""):
        """id of the page, also if it was known"""
        origin, path = store.split_url(url)
        for key, page in self.pages.items():
            if page["url"] == origin:
                page.update(own=True, path=path, hidden=False)
                break
        else:
            key = store.page_id(origin)
            name = ""
            if not title:
                name = await self._read_name(origin, path)
            self.pages[key] = {
                "url": origin,
                "path": path,
                "name": name or store.host_of(origin),
                "own": True,
                "online": True,
                "seen": time.time(),
            }
        if title:
            self.pages[key]["title"] = title
        await self.save()
        await self.update_state()
        return key

    async def _read_name(self, origin, path):
        import aiohttp

        connector = aiohttp.TCPConnector(ssl=False)  # NOSONAR self-signed
        try:
            async with aiohttp.ClientSession(connector=connector) as client:
                page = await discover.read_page(client, origin + path)
        except (aiohttp.ClientError, OSError, ValueError):
            return ""
        host = store.host_of(origin)
        return discover.page_name(page["title"], "", host) if page else ""

    async def remove(self, key):
        self.pages.pop(key, None)
        self.proxy.close_page(key)
        await self.save()
        await self.update_state()

    # --- the page -----------------------------------------------------------

    async def language(self):
        return await page_language(self.hash, getattr(self, "_attr_language", ""))

    def view(self):
        return [
            {
                "id": key,
                "name": page_title(p),
                "about": p["name"],
                "url": p["url"] + p.get("path", "/"),
                "device": p.get("device", ""),
                "online": p.get("online", False),
                "hidden": bool(p.get("hidden")),
                "own": bool(p.get("own")),
                "login": bool(p.get("login")),
                "module": p.get("module", ""),
                "menu": not p.get("hidden") and p.get("menu", bool(p.get("module"))),
            }
            for key, p in self.pages.items()
        ]

    async def get_pages(self, hash, params):
        return await self._answers.get("pages", self.build_pages)

    async def build_pages(self):
        self.proxy.language = await self.language()
        return dumps(
            {
                "lang": self.proxy.language,
                "pages": self.view(),
                "searching": self._searching is not None,
                "searched": self._last_search > 0,
                "error": "",
                "problem": self._last_error,
            }
        )

    def get_open(self, hash, params):
        page = self.pages.get(params.get("id", ""))
        if page is None:
            return dumps({"error": "This page doesn't exist any more"})
        look = params.get("look") and decode(params["look"])
        return dumps(
            {
                "prefix": self.proxy.open(params["id"], look),
                "path": page.get("path", "/"),
                "url": page["url"] + page.get("path", "/"),
                "name": page_title(page),
                "lang": self.proxy.language,
            }
        )

    async def set_apply(self, hash, params):
        try:
            data = decode(params.get("data", ""))
            if not isinstance(data, dict):
                raise ValueError("invalid data")
            answer = await self.change(data)
        except ValueError as err:
            data = {}
            answer = {"error": str(err)}
        answer["pages"] = self.view()
        result = dumps(answer)
        rid = str(data.get("rid") or "")
        if rid:
            keep_reply(self._replies, rid, result)
        return result

    async def change(self, data):
        action = data.get("action")
        if action == "add":
            try:
                return {
                    "id": await self.add(data.get("url"), str(data.get("name", "")))
                }
            except ValueError as err:
                return {"error": str(err)}
        key = str(data.get("id", ""))
        page = self.pages.get(key)
        if page is None:
            return {"error": "This page doesn't exist any more"}
        if action == "remove":
            await self.remove(key)
            return {}
        if action == "forget":
            # login, cookies and storage: like a fresh browser
            for field in ("login", "cookies", "storage"):
                page.pop(field, None)
            self.proxy.close_page(key)
        elif action == "rename":
            page["title"] = str(data.get("name", "")).strip()[:80]
        elif action == "menu":
            page["menu"] = bool(data.get("menu"))
        elif action == "hide":
            page["hidden"] = bool(data.get("hidden"))
        else:
            return {"error": f"unknown action {action}"}
        await self.save()
        await self.update_state()
        return {}

    def get_reply(self, hash, params):
        rid = params.get("rid", "")
        if rid not in self._replies:
            return dumps({"pending": True})
        return self._replies.pop(rid)


def page_title(page):
    device = "" if page.get("module") else page.get("device")
    return page.get("title") or page.get("alias") or device or page["name"]


def data_path(name):
    return os.path.join(os.getcwd(), ".fhempy", "device_pages", f"{name}.json")
