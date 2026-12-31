import asyncio
import base64
import datetime
import fcntl
import io
import json
import logging
import os
import re
import sys
import tarfile

import aiohttp
import pytest
import pytest_asyncio
from aiohttp import web
from tests.utils import mock_fhem

from fhempy.lib.core import notify
from fhempy.lib.remote_access import remote_access as ra
from fhempy.lib.remote_access import sites, tailscale

logger = logging.getLogger(__name__)

NAME = "remote"
DNS = "fhem.tail1234.ts.net"
LOGIN_URL = "https://login.tailscale.com/a/abc123"
ENABLE_URL = "https://login.tailscale.com/f/funnel?node=n1"

# tailscale command line tool: answers from the state file next to it
FAKE_TAILSCALE = r"""
import contextlib, fcntl, json, os, sys, time

state_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fake.json")

def load():
    with open(state_file) as f:
        return json.load(f)

def save(state):
    with open(state_file + ".tmp", "w") as f:
        json.dump(state, f)
    os.replace(state_file + ".tmp", state_file)

@contextlib.contextmanager
def change():
    # calls run in parallel: without the lock a status call writes back
    # the backend it read before a logout
    with open(state_file + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = load()
        yield state
        save(state)

args = [a for a in sys.argv[1:] if not a.startswith("--socket=")]
with change() as state:
    state.setdefault("calls", []).append(args)
if args[:1] == ["status"]:
    print(json.dumps({
        "BackendState": state["backend"],
        "AuthURL": state.get("auth_url", ""),
        "Self": {
            "DNSName": "%s." % state["dns"] if state["backend"] == "Running" else "",
            "KeyExpiry": state.get("key_expiry", ""),
        },
    }))
elif args[:1] == ["up"]:
    with change() as state:
        state["auth_url"] = state["login_url"]
    while load()["backend"] != "Running":
        time.sleep(0.05)
elif args[:2] == ["funnel", "status"]:
    # like tailscale: the entries keep the name they were created with
    host = state.get("funnel_dns") or state["dns"]
    allow = {"%s:443" % host: True} if state.get("target") else {}
    for port in state.get("ports", {}):
        allow["%s:%s" % (host, port)] = True
    print(json.dumps({"AllowFunnel": allow}))
elif args[:1] == ["funnel"] and any(a.startswith("--https=") for a in args):
    port = [a for a in args if a.startswith("--https=")][0].split("=")[1]
    with change() as state:
        ports = state.setdefault("ports", {})
        if args[-1] == "off":
            ports.pop(port, None)
        else:
            ports[port] = args[-1]
elif args[:1] == ["funnel"]:
    if not state.get("funnel_enabled"):
        print("Funnel is not enabled on your tailnet.\nTo enable, visit:\n")
        print("         " + state["enable_url"] + "\n", flush=True)
        while not load().get("funnel_enabled"):
            time.sleep(0.05)
        print("Success.")
    with change() as state:
        state["target"] = args[-1]
        state["funnel_dns"] = state["dns"]
elif args[:1] == ["set"]:
    hostname = [a for a in args if a.startswith("--hostname=")][0].split("=")[1]
    with change() as state:
        state["dns"] = hostname + "." + state["dns"].split(".", 1)[1]
elif args[:2] == ["serve", "reset"]:
    with change() as state:
        state["target"] = None
        state["ports"] = {}
elif args[:1] == ["logout"]:
    with change() as state:
        state["backend"] = "NeedsLogin"
        state["auth_url"] = ""
        state["target"] = None
"""

FAKE_TAILSCALED = r"""
import signal, sys, time
signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
while True:
    time.sleep(1)
"""


def write_script(path, code):
    with open(path, "w") as f:
        f.write(f"#!{sys.executable}\n{code}")
    os.chmod(path, 0o755)


class FakeTailscale:
    def __init__(self):
        self.file = os.path.join(tailscale.base_directory(), "fake.json")
        os.makedirs(tailscale.bin_directory(), exist_ok=True)
        write_script(tailscale.binary("tailscale"), FAKE_TAILSCALE)
        write_script(tailscale.binary("tailscaled"), FAKE_TAILSCALED)
        with open(os.path.join(tailscale.bin_directory(), "VERSION"), "w") as f:
            f.write("1.90.0")
        self.save(
            {
                "backend": "NeedsLogin",
                "dns": DNS,
                "login_url": LOGIN_URL,
                "enable_url": ENABLE_URL,
            }
        )

    def load(self):
        with open(self.file) as f:
            return json.load(f)

    def save(self, state):
        with open(self.file + ".tmp", "w") as f:
            json.dump(state, f)
        os.replace(self.file + ".tmp", self.file)

    def update(self, **changes):
        with open(self.file + ".lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = self.load()
            state.update(changes)
            self.save(state)


class FakeFhemweb:
    """FHEMWEB with an allowed device: 401 without the right password"""

    def __init__(self):
        self.credentials = None
        self.protected = True
        # False: closeConn isn't set, a login counts for the connection
        self.every_request = True
        self.logged_in = set()
        self.runner = None
        self.port = None

    def token(self):
        return base64.b64encode(self.credentials.encode()).decode()

    async def handle(self, request):
        if not self.protected:
            return web.Response(text="FHEM")
        if not self.every_request and request.transport in self.logged_in:
            return web.Response(text="FHEM")
        header = request.headers.get("Authorization", "")
        if header.startswith("Basic ") and self.credentials:
            if header[6:] == self.token():
                self.logged_in.add(request.transport)
                return web.Response(text="FHEM")
        if self.credentials and f"AuthToken={self.token()}" in request.headers.get(
            "Cookie", ""
        ):
            return web.Response(status=404)
        return web.Response(status=401, headers={"WWW-Authenticate": "Basic"})

    async def start(self):
        app = web.Application()
        app.router.add_get("/{path:.*}", self.handle)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]

    async def stop(self):
        await self.runner.cleanup()


class FakeFhem:
    def __init__(self, fhemweb):
        self.fhemweb = fhemweb
        self.commands = []
        self.weblinks = {}
        self.rewrites = []
        # FHEM too busy to answer (sendCommand returns "" after its timeout)
        self.busy = False
        # allowed devices the setup removed the FHEMWEB from (validFor)
        self.freed = ""

    async def send(self, hash, code):
        self.commands.append(code)
        if self.busy:
            return ""
        if "TYPE=weblink" in code:
            return json.dumps(self.weblinks)
        if "fhempy_remote_access" in code:
            self.rewrites.append(code)
            return ""
        if "FHEMWEB $p" in code:
            freed = f" freed {self.freed}" if self.freed else ""
            return f"port {self.fhemweb.port}{freed}"
        if "'basicAuth', '')" in code:
            return "yes" if self.fhemweb.credentials else "no"
        match = re.search(r"CommandSet\(undef, '(\S+) basicAuth (\S+) (\S+)'\)", code)
        if match:
            self.fhemweb.credentials = f"{match.group(2)}:{match.group(3)}"
            return ""
        return ""


async def wait_for(condition, timeout=15):
    for _ in range(int(timeout * 20)):
        if condition():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("condition not reached")


def state():
    return mock_fhem.readings.get(NAME, {}).get("state")


@pytest_asyncio.fixture
async def module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes.pop(NAME, None)
    mocker.patch.object(ra, "WAIT_INTERVAL", 0.05)
    mocker.patch.object(ra, "ONLINE_INTERVAL", 0.1)
    mocker.patch.object(ra, "RETRY_FIRST", 0.1)
    mocker.patch.object(ra, "RETRY_MAX", 0.4)
    fake_ts = FakeTailscale()

    async def install(logger):
        return "1.90.0"

    mocker.patch.object(tailscale, "install", install)
    fhemweb = FakeFhemweb()
    await fhemweb.start()
    fake = FakeFhem(fhemweb)
    mocker.patch("fhempy.lib.fhem.sendCommandHash", fake.send)
    mod = ra.remote_access(logger)
    mod.fake_ts = fake_ts
    mod.fake = fake
    mod.fhemweb = fhemweb
    yield mod
    await mod.Undefine(mod.hash)
    await fhemweb.stop()


async def define(mod):
    await mod.Define({"NAME": NAME, "FHEMPYTYPE": "remote_access"}, [], {})


@pytest.mark.asyncio
async def test_setup_flow(module):
    await define(module)
    await wait_for(lambda: state() == "login required" and module.login_url)
    assert module.login_url == LOGIN_URL
    html = module.setup_html()
    assert "Log in to Tailscale" in html and LOGIN_URL in html

    # password protection is set before anything is reachable
    assert module.fhemweb.credentials == f"fhem:{module.password}"
    assert len(module.password) >= ra.MIN_PASSWORD_LENGTH
    calls = module.fake_ts.load()["calls"]
    assert ["up", "--hostname=fhem", "--json"] in calls
    assert not any(c[:1] == ["funnel"] and c[1] != "status" for c in calls)

    module.fake_ts.update(backend="Running")
    await wait_for(lambda: state() == "enable funnel")
    assert module.enable_url == ENABLE_URL
    html = module.setup_html()
    assert "Allow Funnel" in html and "funnel?node=n1" in html

    module.fake_ts.update(funnel_enabled=True)
    await wait_for(lambda: state() == f"online: https://{DNS}")
    assert mock_fhem.readings[NAME]["url"] == f"https://{DNS}"
    target = module.fake_ts.load()["target"]
    assert target == f"http://127.0.0.1:{module.fhemweb.port}"
    html = module.setup_html()
    assert f"https://{DNS}" in html and "data:image/png;base64" in html
    assert module.password in html
    # same look as the FHEMWEB WEB
    setup = next(c for c in module.fake.commands if "FHEMWEB $p" in c)
    assert "roomIcons" in setup and "HTTPS" not in setup
    # the detail page reloads for every step
    assert any("location.reload()" in js for _, js in mock_fhem.javascript)


@pytest.mark.asyncio
async def test_other_passwords_dont_open_remote_access(module, caplog):
    # e.g. the allowed device with the password of WEB is also valid for the
    # FHEMWEB of the remote access: FHEM would accept that password too
    module.fake.freed = "allowed_WEB"
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    with caplog.at_level(logging.WARNING):
        await define(module)
        await wait_for(lambda: state() == f"online: https://{DNS}")
    assert "from validFor of allowed_WEB" in caplog.text
    setup = next(c for c in module.fake.commands if "FHEMWEB $p" in c)
    # every other allowed device loses the FHEMWEB of the remote access
    assert "devspec2array('TYPE=allowed')" in setup
    assert "grep { $_ ne $web } @vf" in setup


@pytest.mark.asyncio
async def test_no_funnel_without_password(module):
    module.fhemweb.protected = False
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    await define(module)
    await wait_for(lambda: (state() or "").startswith("error"))
    assert "doesn't ask for a password" in state()
    await asyncio.sleep(0.3)
    assert module.fake_ts.load().get("target") is None

    # fixed by the user, set restart starts again
    module.fhemweb.protected = True
    await module.set_restart(module.hash, {})
    await wait_for(lambda: state() == f"online: https://{DNS}")


@pytest.mark.asyncio
async def test_password_for_every_request(module):
    module.fhemweb.every_request = False
    # Funnel is still on from the previous fhempy
    os.makedirs(tailscale.state_directory(), exist_ok=True)
    module.ts.start_daemon("1.90.0")
    module.fake_ts.update(
        backend="Running", funnel_enabled=True, target="http://127.0.0.1:1"
    )
    await define(module)
    await wait_for(lambda: (state() or "").startswith("error"))
    assert "closeConn 1" in state()
    assert module.fake_ts.load()["target"] is None
    setup = next(c for c in module.fake.commands if "FHEMWEB $p" in c)
    assert '"$web closeConn 1"' in setup

    module.fhemweb.every_request = True
    await module.set_restart(module.hash, {})
    await wait_for(lambda: state() == f"online: https://{DNS}")


@pytest.mark.asyncio
async def test_retry_while_fhem_is_busy(module):
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    module.fake.busy = True
    await define(module)
    await wait_for(lambda: (state() or "").startswith("waiting: FHEM doesn't answer"))
    assert "next try in" in state()
    assert "tries again by itself" in module.setup_html()
    # tries again with growing delay instead of giving up
    tries = len(module.fake.commands)
    await wait_for(lambda: len(module.fake.commands) > tries)
    assert module.fake_ts.load().get("target") is None

    module.fake.busy = False
    await wait_for(lambda: state() == f"online: https://{DNS}")


@pytest.mark.asyncio
async def test_retry_while_fhemweb_is_unreachable(module):
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    port = module.fhemweb.port
    await module.fhemweb.stop()
    await define(module)
    await wait_for(lambda: "is not reachable" in (state() or ""))
    assert state().startswith("waiting: FHEMWEB")
    assert module.fake_ts.load().get("target") is None

    # FHEMWEB answers again on the same port
    app = web.Application()
    app.router.add_get("/{path:.*}", module.fhemweb.handle)
    module.fhemweb.runner = web.AppRunner(app)
    await module.fhemweb.runner.setup()
    await web.TCPSite(module.fhemweb.runner, "127.0.0.1", port).start()
    await wait_for(lambda: state() == f"online: https://{DNS}")


@pytest.mark.asyncio
async def test_retry_while_download_fails(module, mocker):
    calls = []

    async def install(logger):
        calls.append(1)
        if len(calls) < 3:
            raise tailscale.DownloadError("Tailscale download failed: no internet")
        return "1.90.0"

    mocker.patch.object(tailscale, "install", install)
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    await define(module)
    await wait_for(lambda: state() == f"online: https://{DNS}")
    assert len(calls) == 3


@pytest.mark.asyncio
async def test_hostname_change_without_logout(module):
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    await define(module)
    await wait_for(lambda: state() == f"online: https://{DNS}")

    # Tailscale renames the node, Funnel still has the old name
    module._attr_hostname = "myhome"
    await module.set_attr_hostname(module.hash)
    new_dns = "myhome." + DNS.split(".", 1)[1]
    await wait_for(lambda: state() == f"online: https://{new_dns}")
    assert mock_fhem.readings[NAME]["url"] == f"https://{new_dns}"
    fake = module.fake_ts.load()
    assert fake["funnel_dns"] == new_dns
    assert ["set", "--hostname=myhome"] in fake["calls"]
    assert fake["backend"] == "Running"


@pytest.mark.asyncio
async def test_password_and_logout(module):
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    await define(module)
    await wait_for(lambda: state() == f"online: https://{DNS}")

    assert "at least" in await module.set_password(module.hash, {"password": "short"})
    assert await module.set_password(module.hash, {"password": "my secret pw"})
    assert await module.set_password(module.hash, {"password": "longenough1"}) is None
    assert module.fhemweb.credentials == "fhem:longenough1"

    old = module.password
    await module.set_new_password(module.hash, {})
    assert module.password != old
    assert module.fhemweb.credentials == f"fhem:{module.password}"

    # the password survives a restart of fhempy
    stored = mock_fhem.readings[NAME][".password"]
    assert module.password not in stored
    second = ra.remote_access(logger)
    second.hash = module.hash
    second._unique_id = module._unique_id
    await second.load_password()
    assert second.password == module.password

    await module.logout()
    await wait_for(lambda: state() == "login required")
    assert module.fake_ts.load()["target"] is None


@pytest.mark.asyncio
async def test_notification_center(module):
    notify._pending.clear()
    soon = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
        days=5, hours=1
    )
    expiry = soon.strftime("%Y-%m-%dT%H:%M:%SZ")
    module.fake_ts.update(backend="Running", funnel_enabled=True, key_expiry=expiry)
    await define(module)
    await wait_for(lambda: state() == f"online: https://{DNS}")
    # no notification while it is set up, the user is on the page
    assert notify.pending()[f"{NAME}:status"] is None
    item = notify.pending()[f"{NAME}:key_expiry"]
    assert item["title"]["EN"] == "Remote access: Tailscale login expires in 5 days"
    assert item["revision"] == expiry and item["actions"][0]["url"] == ra.ADMIN_URL

    module.fake_ts.update(key_expiry="0001-01-01T00:00:00Z")
    await wait_for(lambda: notify.pending()[f"{NAME}:key_expiry"] is None)

    await module.logout()
    await wait_for(lambda: state() == "login required")
    item = notify.pending()[f"{NAME}:status"]
    assert item["level"] == "warning" and item["revision"] == "login required"
    assert item["actions"][0]["url"] == f"?detail={NAME}"
    module.fake_ts.update(backend="Running")
    await wait_for(lambda: state() == f"online: https://{DNS}")
    assert notify.pending()[f"{NAME}:status"] is None


class Stopping:
    _stopping = True


def daemon_pid():
    info = tailscale.read_pid_file()
    return info["pid"] if info else None


@pytest.mark.asyncio
async def test_tailscale_survives_fhempy_restart(module, mocker):
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    await define(module)
    await wait_for(lambda: state() == f"online: https://{DNS}")
    pid = daemon_pid()
    assert pid == module.ts.daemon.pid and tailscale.daemon_alive(pid)

    # fhempy restarts for an update: tailscaled and Funnel keep running
    mocker.patch("fhempy.lib.fhem.wsconnection", Stopping())
    await module.Undefine(module.hash)
    assert tailscale.daemon_alive(pid)
    assert module.fake_ts.load()["target"] is not None
    mocker.patch("fhempy.lib.fhem.wsconnection", None)

    # the next fhempy takes tailscaled over instead of starting another one
    second = ra.remote_access(logger)
    second.fake_ts = module.fake_ts
    module.ts = second.ts
    module.sites = second.sites
    mock_fhem.readings[NAME]["state"] = "-"
    await define(second)
    await wait_for(lambda: state() == f"online: https://{DNS}")
    assert second.ts.daemon is None and second.ts.daemon_pid == pid
    assert daemon_pid() == pid

    # a new Tailscale version restarts tailscaled
    await second.Undefine(second.hash)
    assert daemon_pid() is None and not tailscale.daemon_alive(pid)
    tailscale.write_pid_file(pid, "1.80.0")
    third = ra.remote_access(logger)
    module.ts = third.ts
    module.sites = third.sites
    await define(third)
    await wait_for(lambda: daemon_pid() not in (None, pid))
    assert tailscale.read_pid_file()["version"] == "1.90.0"
    await third.Undefine(third.hash)
    assert daemon_pid() is None


@pytest.mark.asyncio
async def test_orphaned_tailscale_is_stopped(module, mocker):
    await define(module)
    await wait_for(lambda: daemon_pid() is not None)
    pid = daemon_pid()
    mocker.patch("fhempy.lib.fhem.wsconnection", Stopping())
    await module.Undefine(module.hash)
    mocker.patch("fhempy.lib.fhem.wsconnection", None)
    assert tailscale.daemon_alive(pid)

    # the device was deleted while fhempy didn't run
    await tailscale.stop_orphan(logger)
    assert not tailscale.daemon_alive(pid)
    assert daemon_pid() is None
    # a stale pid file of another process isn't trusted
    tailscale.write_pid_file(os.getpid(), "1.90.0")
    assert not tailscale.daemon_alive(os.getpid())
    await tailscale.stop_orphan(logger)
    assert daemon_pid() is None


def test_rotate_log(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = os.path.join(tmp_path, ".fhempy", "log", "tailscale.log")
    os.makedirs(os.path.dirname(path))
    with open(path, "ab") as log:
        log.write(b"x" * 100)
        log.flush()
        tailscale.rotate_log(max_bytes=50)
        # tailscaled keeps its file open and writes at the new end
        log.write(b"new\n")
    with open(path, "rb") as f:
        assert f.read() == b"new\n"
    with open(path + ".1", "rb") as f:
        assert f.read() == b"x" * 100


class FakeEsphome:
    """web page in the home network with a websocket"""

    async def page(self, request):
        self.headers = dict(request.headers)
        return web.Response(text="ESPHome")

    async def events(self, request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for msg in ws:
            await ws.send_str("echo " + msg.data)
        return ws

    async def start(self):
        app = web.Application()
        app.router.add_get("/events", self.events)
        app.router.add_get("/{path:.*}", self.page)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        return site._server.sockets[0].getsockname()[1]


@pytest.mark.asyncio
async def test_web_pages(module):
    esphome = FakeEsphome()
    port = await esphome.start()
    module.fake.weblinks = {
        "other": "http://10.0.0.3:1234/",
        "z2m_frontend": "http://192.168.1.20:8080/",
        "esphome_dashboard": f"http://127.0.0.1:{port}/",
        "google": "https://www.google.com/",
    }
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    await define(module)
    await wait_for(
        lambda: module.fake_ts.load().get("ports", {}).keys() == {"8443", "10000"}
    )
    await wait_for(lambda: "web_pages" in mock_fhem.readings.get(NAME, {}))
    assert mock_fhem.readings[NAME]["web_pages"] == (
        f"esphome_dashboard: https://{DNS}:8443/, z2m_frontend: https://{DNS}:10000/"
    )
    rewrite = module.fake.rewrites[-1]
    assert f"'http://127.0.0.1:{port}' => 'https://{DNS}:8443'" in rewrite
    assert (
        "'http://192.168.1.20:8080' => 'https://{DNS}:10000'".format(DNS=DNS) in rewrite
    )
    assert "esphome_dashboard" in module.setup_html()

    proxy_url = module.fake_ts.load()["ports"]["8443"]
    async with aiohttp.ClientSession() as session:
        # no password: no access
        async with session.get(proxy_url + "/devices") as resp:
            assert resp.status == 401
        async with session.get(
            proxy_url + "/", headers={"Cookie": "AuthToken=wrong"}
        ) as resp:
            assert resp.status == 401
        # the login cookie of FHEMWEB
        cookie = {"Cookie": f"AuthToken={module.fhemweb.token()}; theme=dark"}
        async with session.get(
            proxy_url + "/x?a=1", headers=dict(cookie, Origin=f"https://{DNS}:8443")
        ) as resp:
            assert resp.status == 200
            text = await resp.text()
        assert text == "ESPHome"
        assert esphome.headers["Origin"] == f"http://127.0.0.1:{port}"
        assert esphome.headers["Cookie"] == "theme=dark"
        # browsers offer compression, which is negotiated per connection
        async with session.ws_connect(
            proxy_url + "/events", headers=cookie, compress=15
        ) as ws:
            await ws.send_str("hi")
            msg = await ws.receive(timeout=5)
            assert msg.data == "echo hi"

    # FHEMWEB without password: the pages are closed too
    module.fhemweb.protected = False
    module.sites.login._protected_until = 0
    async with aiohttp.ClientSession() as session:
        async with session.get(proxy_url + "/", headers=cookie) as resp:
            assert resp.status == 401
    module.fhemweb.protected = True

    # weblink deleted: its port is closed
    del module.fake.weblinks["z2m_frontend"]
    await wait_for(lambda: module.sites.shared[-1].startswith("other:"))
    assert module.fake_ts.load()["ports"].keys() == {"8443", "10000"}
    await esphome.runner.cleanup()


def make_tarball(names):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name in names:
            data = f"#!/bin/sh\necho {name}\n".encode()
            info = tarfile.TarInfo(f"tailscale_1.90.6_arm64/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def test_extract(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert tailscale.installed_version() is None
    tailscale.extract(
        make_tarball(["tailscale", "tailscaled", "systemd/tailscaled.service"]),
        "1.90.6",
    )
    assert tailscale.installed_version() == "1.90.6"
    assert os.access(tailscale.binary("tailscaled"), os.X_OK)
    with pytest.raises(RuntimeError):
        tailscale.extract(make_tarball(["tailscale"]), "1.90.7")


def test_helpers():
    assert tailscale.version_of("tailscale_1.90.6_arm64.tgz") == "1.90.6"
    assert tailscale.funnel_active({"AllowFunnel": {"a.ts.net:443": True}})
    assert tailscale.funnel_active({"AllowFunnel": {"a.ts.net:443": True}}, "a.ts.net")
    assert not tailscale.funnel_active(
        {"AllowFunnel": {"a.ts.net:443": True}}, "b.ts.net"
    )
    assert not tailscale.funnel_active({"AllowFunnel": {}})
    assert not tailscale.funnel_active(None)
    assert tailscale.find_login_url(f"To enable, visit:\n\n  {ENABLE_URL}\n") == (
        ENABLE_URL
    )
    assert ra.valid_hostname("My FHEM!") == "my-fhem"
    assert ra.valid_hostname("") == "fhem"
    now = datetime.datetime(2026, 12, 8, 12, tzinfo=datetime.timezone.utc)
    assert ra.days_left("2026-12-20T13:00:00Z", now) == 12
    assert ra.days_left("2026-12-01T13:00:00Z", now) == 0
    assert ra.days_left("0001-01-01T00:00:00Z", now) is None
    assert ra.days_left("", now) is None and ra.days_left("nonsense", now) is None
    assert ra.expiry_title(1)["DE"] == "Fernzugriff: Tailscale-Anmeldung läuft morgen ab"
    assert ra.expiry_title(0)["EN"] == "Remote access: Tailscale login expires today"
    assert ra.fhem_address() is None
    assert sites.home_origin("http://192.168.1.5:6052/x") == "http://192.168.1.5:6052"
    assert sites.home_origin("http://raspberrypi:8080") == "http://raspberrypi:8080"
    assert sites.home_origin("http://8.8.8.8:80/") is None
    assert sites.home_origin("https://192.168.1.5/") is None
    assert sites.home_origin("http://example.com/") is None
    assert sites.home_origin("http://u:p@192.168.1.5/") is None
    ports = sites.assign_ports(
        {
            "a": "http://10.0.0.1:1/",
            "z2m_frontend": "http://10.0.0.2:8080/",
            "b": "http://10.0.0.2:8080/x",
        }
    )
    assert ports == {
        8443: ("http://10.0.0.2:8080", ["z2m_frontend", "b"]),
        10000: ("http://10.0.0.1:1", ["a"]),
    }


@pytest.mark.asyncio
async def test_logout_waits_for_running_check(module):
    module.fake_ts.update(backend="Running", funnel_enabled=True)
    await define(module)
    await wait_for(lambda: state() == f"online: https://{DNS}")

    stopped = []
    original = module.ts.stop_funnel

    async def stop_funnel():
        stopped.append(True)
        await original()

    module.ts.stop_funnel = stop_funnel
    # a check is running, e.g. it is about to start Funnel again
    await module._check_lock.acquire()
    task = asyncio.create_task(module.logout())
    await asyncio.sleep(0.1)
    assert stopped == []
    module._check_lock.release()
    await asyncio.wait_for(task, 5)
    assert stopped == [True]


@pytest.mark.asyncio
async def test_install_imports_aiohttp_in_thread(mocker):
    """another thread may import aiohttp at the same time, a plain import
    would wait for its import lock on the event loop"""
    from fhempy.lib import utils

    class Stop(Exception):
        pass

    imported = []

    async def import_module(name):
        imported.append(name)
        raise Stop()

    mocker.patch.object(utils, "import_module", import_module)
    with pytest.raises(Stop):
        await tailscale.install(mocker.Mock())
    assert imported == ["aiohttp"]
