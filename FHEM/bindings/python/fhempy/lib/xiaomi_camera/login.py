"""The login dialog: QR code, or password with captcha and code."""

import functools

from .. import utils
from ..core.device_pictures import data_uri
from ..xiaomi_tokens.xiaomi_cloud import (
    CaptchaRequired,
    VerificationRequired,
    XiaomiCloud,
    XiaomiCloudError,
)

WRONG_PASSWORD = "(code 70016)"


def _image(data):
    png = data.startswith(b"\x89PNG")
    return data_uri("image/png" if png else "image/jpeg", data)


class Login:
    """step: what the page shows, None: no dialog"""

    def __init__(self, module, on_login):
        self._module = module
        self._on_login = on_login
        self._cloud = None
        self.step = None

    def cancel(self):
        self._cloud = None
        self.step = None

    def start(self, data):
        """data: what the page sent. Returns an error or ''"""
        action = data.get("action")
        if action == "qr":
            self._begin(self._qr)
        elif action == "password":
            user, password = data.get("user", "").strip(), data.get("password", "")
            if not user or not password:
                return "user and password are missing"
            cloud = XiaomiCloud()
            self._begin(
                self._run, functools.partial(cloud.login, user, password), cloud
            )
        elif action in ("captcha", "code") and self._cloud is not None:
            cloud = self._cloud
            submit = {
                "captcha": cloud.submit_captcha,
                "code": cloud.submit_verification_code,
            }[action]
            text = str(data.get("text", "")).strip()
            self._begin(self._run, functools.partial(submit, text), cloud)
        else:
            return "please start the login again"
        return ""

    def _begin(self, function, call=None, cloud=None):
        self._cloud = cloud or XiaomiCloud()
        self.step = {"type": "wait"}
        args = (self._cloud, call) if call else (self._cloud,)
        self._module.create_async_task(self._guarded(function, *args))

    async def _guarded(self, function, cloud, *args):
        """Shows what the user has to do next"""
        step = None
        try:
            await function(cloud, *args)
        except CaptchaRequired as captcha:
            step = {"type": "captcha", "image": _image(captcha.image)}
        except VerificationRequired:
            step = {"type": "code"}
        except XiaomiCloudError as err:
            wrong = WRONG_PASSWORD in str(err)
            step = {"type": "failed", "reason": "password" if wrong else str(err)}
        except Exception as err:
            self._module.logger.exception("Login failed")
            step = {"type": "failed", "reason": utils.describe_exception(err)}
        # the user may have started again meanwhile
        if cloud is self._cloud:
            self.step = step
            if step is None or step["type"] == "failed":
                self._cloud = None

    async def _qr(self, cloud):
        image, url = await utils.run_blocking(functools.partial(cloud.qr_login_start))
        if cloud is not self._cloud:
            return
        self.step = {"type": "qr", "image": _image(image), "url": url}
        # it waits until the user scanned the code
        await utils.run_blocking_thread(functools.partial(cloud.qr_login_wait))
        await self._done(cloud)

    async def _run(self, cloud, call):
        await utils.run_blocking(call)
        await self._done(cloud)

    async def _done(self, cloud):
        if cloud is not self._cloud:
            return
        if not cloud.user_id or not cloud.pass_token:
            raise XiaomiCloudError("Xiaomi didn't send a login for later, please retry")
        await self._on_login(cloud)
