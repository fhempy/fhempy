"""Cameras of the Xiaomi Home app (Mi Home) in FHEM.

- define <name> fhempy xiaomi_camera: the Xiaomi account, its page shows the
  login and the cameras
- define <name> fhempy xiaomi_camera <did>: a camera, created by the account

The account only tells which cameras there are and gives the keys for the
connection. go2rtc gets the video straight from the camera.
"""

import asyncio
import functools
import re
from urllib.parse import urlencode

from .. import fhem, generic, utils
from ..core import new_device, notify, page_answers
from ..core.device_pictures import forget
from ..home_organizer.home_organizer import (
    decode,
    dumps,
    keep_reply,
    page_html,
    page_language,
)
from ..xiaomi_tokens.xiaomi_cloud import SERVERS, LoginExpired, XiaomiCloud
from . import accounts
from .camera import Camera, folder
from .login import Login

USAGE = "Usage: define <name> fhempy xiaomi_camera"
# IP addresses and new cameras (s)
UPDATE_INTERVAL = 6 * 3600
# like go2rtc: cameras, doorbells and pet feeders with a camera
CAMERA_MODEL = re.compile(r"\.(?:camera|cateye|feeder)\.")

# FHEM device -> user id or did, for Delete which comes after Undefine
_undefined_accounts = {}
_undefined_cameras = {}
_cleanup_tasks = set()


class xiaomi_camera(generic.FhemModule):
    """Passes everything to an Account or a Camera"""

    default_group = "Xiaomi"

    def __init__(self, logger):
        super().__init__(logger)
        self.part = None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        if len(args) not in (3, 4) or not re.fullmatch(r"[\w.-]+", args[-1]):
            return USAGE
        await super().Define(hash, args, argsh)
        self.part = Camera(self, args[3]) if len(args) == 4 else Account(self)
        return await self.part.define()

    # FHEM FUNCTION
    async def Undefine(self, hash):
        part, self.part = self.part, None
        if part is not None:
            await part.undefine()
        await super().Undefine(hash)
        if isinstance(part, Account):
            _undefined_accounts[hash["NAME"]] = part.user_id
        elif part is not None:
            _undefined_cameras[hash["NAME"]] = part.did

    # FHEM FUNCTION
    @classmethod
    async def Delete(cls, hash):
        """The user deleted the device: its login or its pictures go too"""
        if did := _undefined_cameras.pop(hash["NAME"], None):
            await forget(folder(did))
            return
        user_id = _undefined_accounts.pop(hash["NAME"], None)
        if user_id and user_id not in accounts.running:
            # not awaited: FHEM waits for the answer of Delete
            task = asyncio.create_task(accounts.remove(user_id))
            _cleanup_tasks.add(task)
            task.add_done_callback(_cleanup_tasks.discard)

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        detail = str(await super().FW_detailFn(hash, args, argsh))
        return (self.part.page() if self.part else "") + detail

    async def get_page(self, hash, params):
        return self.part.page()

    async def get_status(self, hash, params):
        return await self.part.status()

    async def get_reply(self, hash, params):
        return self.part.replies.pop(params["rid"], page_answers.PENDING)

    # account
    async def set_apply(self, hash, params):
        return self.part.apply(params)

    async def set_search_cameras(self, hash, params):
        return self.part.search()

    async def set_create_devices(self, hash, params):
        return self.part.create_all()

    # camera
    async def get_picture(self, hash, params):
        return await self.part.get_picture(params["name"], params["width"])

    async def get_live(self, hash, params):
        return await self.part.get_live(params["name"], params["offer"])

    async def get_saved(self, hash, params):
        return await self.part.get_saved(params["id"], params["small"])

    async def set_save_picture(self, hash, params):
        self.part.save("manual")

    async def set_attr_quality(self, hash):
        await self.part.changed()

    async def set_attr_lenses(self, hash):
        await self.part.changed()


class Account:
    """A Xiaomi account"""

    def __init__(self, module):
        self.module = module
        self.logger = module.logger
        self.user_id = ""
        self.cameras = {}
        self.login = Login(module, self._logged_in)
        self.login_required = True
        self._cloud = None
        # ask all regions, not only those which had cameras
        self._search = False
        self.replies = {}
        self._answers = page_answers.PageAnswers(module)
        self._create_lock = asyncio.Lock()

    @property
    def name(self):
        return self.module.hash["NAME"]

    async def define(self):
        module = self.module
        await module.set_attr_config(
            {
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language of the page, default from attr global language.",
                }
            }
        )
        await module.set_set_config(
            {
                "search_cameras": {
                    "help": "Looks for new cameras of the account and changed IP "
                    "addresses, happens every 6 hours by itself.",
                },
                "create_devices": {
                    "help": "Creates the cameras in FHEM again which were deleted.",
                },
                "apply": {
                    "args": ["data"],
                    "help": "Answer of the login dialog (used by the page).",
                },
            }
        )
        await module.set_get_config(
            {
                "status": {"help": "State of the account as JSON."},
                "page": {"help": "The page (used by FHEMWEB)."},
                "reply": {
                    "args": ["rid"],
                    "help": "Result of a step of the login (used by the page).",
                },
            }
        )
        await module.set_icon("it_camera")
        await accounts.load(self.logger)
        self.user_id = str(await fhem.ReadingsVal(self.name, "user_id", "") or "")
        if self.user_id:
            accounts.running[self.user_id] = self
        account = accounts.get(self.user_id)
        self.login_required = not (account and account.get("token"))
        if self.login_required:
            await self._show("login required")
        module.poll(self._update, UPDATE_INTERVAL, message="Xiaomi doesn't answer")
        return None

    async def undefine(self):
        self.login.cancel()
        if accounts.running.get(self.user_id) is self:
            del accounts.running[self.user_id]

    async def _show(self, state):
        await fhem.readingsSingleUpdateIfChanged(self.module.hash, "state", state, 1)

    # --- cameras ------------------------------------------------------------------

    async def _logged_in(self, cloud):
        user_id = str(cloud.user_id)
        other = accounts.running.get(user_id)
        if other is not None and other is not self:
            raise ValueError(f"The device {other.name} already uses this account")
        if self.user_id != user_id:
            accounts.running.pop(self.user_id, None)
            await accounts.remove(self.user_id)
        self.user_id = user_id
        accounts.running[user_id] = self
        self._cloud = cloud
        await accounts.update(user_id, token=cloud.pass_token)
        await fhem.readingsSingleUpdateIfChanged(
            self.module.hash, "user_id", user_id, 1
        )
        self.login_required = False
        await notify.login_ok(self.module.hash)
        self.search()

    def search(self):
        if self.login_required:
            return "please log in first"
        self._search = True
        self.module.reconnect_now()
        return ""

    async def _update(self):
        """For module.poll, raises if Xiaomi can't be reached"""
        account = accounts.get(self.user_id)
        if self.login_required or account is None:
            return
        search, self._search = self._search, False
        regions = SERVERS if search else account["regions"] or SERVERS
        try:
            found = await utils.run_blocking(
                functools.partial(self._fetch, account["token"], regions)
            )
        except LoginExpired as err:
            self.logger.warning(f"Xiaomi login: {err}")
            self.login_required = True
            await self._show("login required")
            await notify.login_failed(self.module.hash, "Xiaomi")
            return
        await accounts.update(
            self.user_id,
            token=self._cloud.pass_token,
            regions=sorted({camera["region"] for camera in found.values()}),
        )
        self.cameras = found
        await fhem.readingsBeginUpdate(self.module.hash)
        try:
            for name, value in (("state", "connected"), ("cameras", len(found))):
                await fhem.readingsBulkUpdateIfChanged(self.module.hash, name, value)
        finally:
            await fhem.readingsEndUpdate(self.module.hash, 1)
        for did, info in found.items():
            if did in Camera.running:
                await Camera.running[did].found(self, info)
        self.module.create_async_task(self._create_new())

    def _fetch(self, token, regions):
        """blocking: {did: camera} of all regions"""
        for new_login in (self._cloud is None, True):
            if new_login:
                cloud = XiaomiCloud()
                cloud.login_with_token(self.user_id, token)
                self._cloud = cloud
            cameras, answered = {}, False
            for region in regions:
                devices = self._cloud.get_device_page(region)
                answered = answered or devices is not None
                for device in devices or ():
                    if CAMERA_MODEL.search(device.get("model", "")):
                        camera = {**device, "region": region}
                        cameras.setdefault(str(device["did"]), camera)
            if answered:
                return cameras
            # the session expires after some time, the login of the user later
        raise ConnectionError("the Xiaomi cloud refuses the request")

    def source(self, camera, quality, lens):
        """Address for go2rtc, None: the camera has no IP address"""
        address, params = camera, {}
        if not camera.get("localip"):
            # battery cameras are connected with a hub
            hubs = [c for c in self.cameras.values() if ".camera.mwc10" in c["model"]]
            if ".camera.mwc11" not in camera["model"] or len(hubs) != 1:
                return None
            address, params = hubs[0], {"subdid": camera["did"]}
        query = {"did": address["did"], "model": address["model"], **params}
        query["subtype"] = quality
        if lens > 1:
            query["channel"] = lens
        region, ip = camera["region"], address["localip"]
        return f"xiaomi://{self.user_id}:{region}@{ip}?{urlencode(query)}"

    # --- FHEM devices ---------------------------------------------------------------

    async def _create_new(self):
        """Never again after the user deleted one"""
        while await fhem.init_done(self.module.hash) == 0:
            await asyncio.sleep(3)
        account = accounts.get(self.user_id)
        known = account["created"] if account else []
        await self._create([did for did in self.cameras if did not in known])

    async def _create(self, dids):
        async with self._create_lock:
            for did in dids:
                if did in Camera.running or did not in self.cameras:
                    continue
                title = self.cameras[did].get("name") or did
                error = await new_device.create(
                    self.module.hash,
                    title,
                    f"fhempy xiaomi_camera {did}",
                    "xiaomi_camera",
                )
                if error:
                    self.logger.error(error)
            account = accounts.get(self.user_id)
            if account is not None:
                created = sorted({*account["created"], *dids})
                await accounts.update(self.user_id, created=created)

    def create_all(self):
        self.module.create_async_task(self._create(list(self.cameras)))
        return ""

    # --- page -------------------------------------------------------------------------

    def page(self):
        return page_html(self.name, "fhempyXiaomi", "xiaomi_camera.js")

    async def status(self):
        return await self._answers.get("status", self._status)

    async def _status(self):
        language = getattr(self.module, "_attr_language", "")
        return dumps(
            {
                "lang": await page_language(self.module.hash, language),
                "login_required": self.login_required,
                "step": self.login.step,
                "state": await fhem.ReadingsVal(self.name, "state", ""),
                "cameras": [
                    {
                        "name": camera.get("name") or did,
                        "model": camera["model"],
                        "online": camera.get("isOnline"),
                        "device": Camera.running[did].name
                        if did in Camera.running
                        else None,
                    }
                    for did, camera in self.cameras.items()
                ],
            }
        )

    def apply(self, params):
        try:
            data = decode(params.get("data"))
        except ValueError as exc:
            return dumps({"error": str(exc)})
        action = data.get("action")
        if action == "cancel":
            self.login.cancel()
            error = ""
        elif action == "search":
            error = self.search()
        elif action == "create":
            error = self.create_all()
        else:
            error = self.login.start(data)
        result = dumps({"error": error} if error else {"ok": True})
        keep_reply(self.replies, str(data.get("rid", "")), result)
        return result
