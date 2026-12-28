"""Xiaomi's cloud, go2rtc and ffmpeg are replaced"""

import asyncio
import base64
import json
import logging
import stat
from pathlib import Path

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.core import ffmpeg, live, notify
from fhempy.lib.core import pictures as core_pictures
from fhempy.lib.xiaomi_camera import accounts, camera, login
from fhempy.lib.xiaomi_camera import xiaomi_camera as module
from fhempy.lib.xiaomi_tokens.xiaomi_cloud import (
    CaptchaRequired,
    LoginExpired,
    VerificationRequired,
    XiaomiCloudError,
)

logger = logging.getLogger(__name__)
PORCH = {
    "did": "11",
    "name": "Porch",
    "model": "isa.camera.hlc7",
    "localip": "192.168.1.11",
    "isOnline": True,
}
DOOR = {
    "did": "12",
    "name": "Door bell",
    "model": "madv.cateye.mi3iot",
    "localip": "192.168.1.12",
    "isOnline": False,
}
LAMP = {"did": "13", "name": "Lamp", "model": "yeelink.light.color2"}


class FakeCloud:
    valid = {"V1:one"}
    devices = {}
    asked = []

    def __init__(self):
        self.user_id = None
        self.pass_token = None

    def _done(self):
        self.user_id, self.pass_token = 4711, "V1:one"

    def login(self, user, password):
        if password != "right":
            raise XiaomiCloudError("Login failed: ? (code 70016), please check")
        raise CaptchaRequired(b"\x89PNG")

    def submit_captcha(self, text):
        raise VerificationRequired()

    def submit_verification_code(self, text):
        assert text == "123456"
        self._done()

    def qr_login_start(self):
        return b"\xff\xd8", "https://account.xiaomi.com/login"

    def qr_login_wait(self):
        self._done()

    def login_with_token(self, user_id, token):
        if token not in self.valid:
            raise LoginExpired("expired")
        self.user_id, self.pass_token = user_id, token

    def get_device_page(self, region):
        FakeCloud.asked.append(region)
        return FakeCloud.devices.get(region, [])


class FakeServer:
    def __init__(self):
        self.asked = []
        self.error = None

    async def picture(self, logger, key, source, ffmpeg):
        self.asked.append((key, source))
        if self.error:
            raise live.LiveError(self.error)
        return b"picture"

    async def answer(self, logger, key, source, offer, ffmpeg):
        self.asked.append((key, source))
        return f"answer to {offer}", True

    async def stop(self):
        self.asked.append("stopped")


async def until(condition):
    async with asyncio.timeout(5):
        while not condition():
            await asyncio.sleep(0.01)


@pytest.fixture
def rig(mocker, tmp_path, monkeypatch):
    mock_fhem.mock_module(mocker)
    monkeypatch.chdir(tmp_path)
    for store in (mock_fhem.readings, mock_fhem.attributes, mock_fhem.internals):
        store.clear()
    mock_fhem.command_define.clear()
    accounts.running.clear()
    camera.Camera.running.clear()
    monkeypatch.setattr(accounts, "_accounts", None)
    monkeypatch.setattr(accounts, "server", FakeServer())
    monkeypatch.setattr(module, "XiaomiCloud", FakeCloud)
    monkeypatch.setattr(login, "XiaomiCloud", FakeCloud)
    FakeCloud.valid = {"V1:one"}
    FakeCloud.asked = []
    FakeCloud.devices = {"de": [PORCH, LAMP], "sg": [DOOR]}
    mocker.patch.object(core_pictures, "_server", core_pictures._Server())
    for name in ("offer", "withdraw", "get"):
        mocker.patch.object(core_pictures, name, getattr(core_pictures._server, name))
    mocker.patch.object(fhem, "sendCommandHash", mocker.AsyncMock(return_value="EN"))

    async def find():
        return "/bin/ffmpeg"

    async def smaller(path, picture, width):
        return f"{picture.decode()} {width}".encode()

    monkeypatch.setattr(ffmpeg, "find", find)
    monkeypatch.setattr(ffmpeg, "smaller", smaller)

    async def define(name, *args):
        device = module.xiaomi_camera(logger)
        hash = {"NAME": name, "FHEMPYTYPE": "xiaomi_camera"}
        for store in (mock_fhem.readings, mock_fhem.attributes, mock_fhem.internals):
            store.setdefault(name, {})
        definition = [name, "fhempy", "xiaomi_camera", *args]
        assert await device.Define(hash, definition, {}) is None
        return device, hash

    return define


async def answer(get):
    async with asyncio.timeout(5):
        while (data := json.loads(await get())).get("pending"):
            await asyncio.sleep(0.01)
    return data


async def send(device, hash, **data):
    data = {"rid": "1", **data}
    text = base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    result = json.loads(await device.set_apply(hash, {"data": text}))
    # FHEM may not have waited for the answer
    assert json.loads(await device.get_reply(hash, {"rid": "1"})) == result
    return result


async def logged_in(define):
    device, hash = await define("Xiaomi")
    await send(device, hash, action="qr")
    await until(lambda: len(device.part.cameras) == 2)
    return device, hash


@pytest.mark.asyncio
async def test_login_with_password(rig, monkeypatch):
    device, hash = await rig("Xiaomi")
    readings = mock_fhem.readings["Xiaomi"]
    assert readings["state"] == "login required"
    step = lambda: (device.part.login.step or {}).get("type")  # noqa: E731

    assert "error" in await send(device, hash, action="code", text="1")
    assert "error" in await send(device, hash, action="password", user="me")
    assert await device.set_search_cameras(hash, {}) == "please log in first"
    who = {"action": "password", "user": "me"}
    await send(device, hash, password="wrong", **who)
    await until(lambda: step() == "failed")
    assert device.part.login.step["reason"] == "password"

    await send(device, hash, password="right", **who)
    await until(lambda: step() == "captcha")
    status = await answer(lambda: device.get_status(hash, {}))
    assert status["step"]["image"].startswith("data:image/png;base64,")
    assert status["login_required"] is True
    await send(device, hash, action="captcha", text="AB12")
    await until(lambda: step() == "code")
    await send(device, hash, action="code", text=" 123456 ")
    await until(lambda: readings.get("state") == "connected")
    assert step() is None
    assert readings["user_id"] == "4711"

    stored = Path(accounts.path())
    text = stored.read_text()  # noqa: ASYNC240
    assert json.loads(text)["4711"]["token"] == "V1:one"
    assert "right" not in text
    assert stat.S_IMODE(stored.stat().st_mode) == 0o600  # noqa: ASYNC240
    assert accounts.secrets() == 'xiaomi:\n  "4711": "V1:one"\n'


@pytest.mark.asyncio
async def test_cameras_of_the_account(rig):
    device, hash = await logged_in(rig)
    created = mock_fhem.command_define
    await until(lambda: len(accounts.get("4711")["created"]) == 2)
    assert "Porch fhempy xiaomi_camera 11" in str(created)
    assert "Door_bell fhempy xiaomi_camera 12" in str(created)
    assert "Lamp" not in str(created)
    assert accounts.get("4711")["regions"] == ["de", "sg"]

    # deleted cameras don't come back, only the known regions are asked
    created.clear()
    FakeCloud.asked = []
    await device.part._update()
    assert FakeCloud.asked == ["de", "sg"]
    await asyncio.sleep(0.05)
    assert not created
    await device.set_create_devices(hash, {})
    await until(lambda: len(created) == 2)

    status = await answer(lambda: device.get_status(hash, {}))
    assert status["cameras"][0] == {
        "name": "Porch",
        "model": "isa.camera.hlc7",
        "online": True,
        "device": None,
    }

    other = module.xiaomi_camera(logger)
    assert await other.Define(
        {"NAME": "x"}, ["x", "fhempy", "xiaomi_camera", "a b"], {}
    )

    # its login goes when the user deletes it
    await device.Undefine(hash)
    await module.xiaomi_camera.Delete(hash)
    await until(lambda: accounts.get("4711") is None)


@pytest.mark.asyncio
async def test_expired_login(rig, mocker):
    failed = mocker.patch.object(notify, "login_failed")
    device, hash = await logged_in(rig)
    FakeCloud.valid = {}
    device.part._cloud = None
    await device.part._update()
    assert mock_fhem.readings["Xiaomi"]["state"] == "login required"
    failed.assert_called_once()

    # the session is renewed, Xiaomi refuses it nevertheless
    FakeCloud.valid = {"V1:one"}
    device.part.login_required = False
    mocker.patch.object(FakeCloud, "get_device_page", return_value=None)
    with pytest.raises(ConnectionError):
        await device.part._update()


@pytest.mark.asyncio
async def test_pictures_and_live(rig, tmp_path):
    account, _ = await logged_in(rig)
    server = accounts.server
    device, hash = await rig("Porch", "11")
    readings = mock_fhem.readings["Porch"]
    assert readings["state"] == "online"
    assert readings["pictures"] == "camera"
    server.asked.clear()

    params = {"name": "camera", "width": 640}
    data = await answer(lambda: device.get_picture(hash, params))
    assert data["image"].endswith(base64.b64encode(b"picture 640").decode())
    source = "xiaomi://4711:de@192.168.1.11?did=11&model=isa.camera.hlc7&subtype=hd"
    assert server.asked == [("11 1", source)]
    # the camera isn't asked every few seconds
    await answer(lambda: device.get_picture(hash, {"name": "camera", "width": 320}))
    assert len(server.asked) == 1

    offer = base64.urlsafe_b64encode(b"offer").decode()
    data = await answer(
        lambda: device.get_live(hash, {"name": "camera", "offer": offer})
    )
    assert data == {"answer": "answer to offer", "talk": True}

    device._attr_lenses, device._attr_quality = "2", "3"
    await device.set_attr_lenses(hash)
    assert readings["pictures"] == "camera,camera2"
    await answer(lambda: device.get_live(hash, {"name": "camera2", "offer": offer}))
    assert server.asked[-1] == ("11 2", source[:-2] + "3&channel=2")
    status = json.loads(await device.get_status(hash, {}))
    assert (status["renew"], status["port"]) == (30000, 18557)
    assert status["triggers"] == {}

    await device.set_save_picture(hash, {})
    await until(lambda: "last_picture" in readings)
    folder = tmp_path / ".fhempy" / "xiaomi_camera" / "pictures" / "11"
    name = readings["last_picture"]
    assert (folder / "small" / name).read_bytes() == b"picture 240"

    device.part._cache.clear()
    server.error = f"dial {server.asked[-1][1]}: refused"
    with pytest.raises(core_pictures.PictureError, match="^dial the camera: refused$"):
        await device.part.picture("camera2", 100)

    await device.Undefine(hash)
    await module.xiaomi_camera.Delete(hash)
    assert not folder.exists()


@pytest.mark.asyncio
async def test_battery_cameras(rig):
    hub = {**PORCH, "did": "20", "model": "mxiang.camera.mwc10"}
    battery = {**PORCH, "did": "21", "model": "mxiang.camera.mwc11", "localip": ""}
    FakeCloud.devices = {"de": [hub, battery]}
    account, _ = await logged_in(rig)
    camera_info = account.part.cameras["21"]
    source = account.part.source(camera_info, "hd", 1)
    assert source == (
        "xiaomi://4711:de@192.168.1.11?did=20&model=mxiang.camera.mwc10"
        "&subdid=21&subtype=hd"
    )
    device, _ = await rig("Battery", "21")
    assert device.part.renew == 300000

    del account.part.cameras["20"]
    with pytest.raises(core_pictures.PictureError, match="no IP address"):
        await device.part.live("camera", "offer")


@pytest.mark.asyncio
async def test_smaller_picture(monkeypatch):
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: None)
    monkeypatch.setattr(ffmpeg.importlib.util, "find_spec", lambda name: None)
    installed = []

    async def install(package):
        installed.append(package)

    monkeypatch.setattr(ffmpeg.pkg_installer, "force_update_package", install)
    with pytest.raises(ffmpeg.FfmpegError, match="apt install ffmpeg"):
        await ffmpeg.find()
    assert installed == [ffmpeg.PACKAGE]
    with pytest.raises(ffmpeg.FfmpegError, match="can't read"):
        await ffmpeg.smaller("/bin/false", b"no picture", 100)
