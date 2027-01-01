import asyncio
import base64
import json
import logging
import shutil
import subprocess

import aiohttp
import pytest
from aiohttp import web
from tests.utils import mock_fhem
from yarl import URL

from fhempy.lib import fhem
from fhempy.lib.device_pages import discover, proxy, rewrite, store, tunnel
from fhempy.lib.device_pages.device_pages import device_pages

logger = logging.getLogger(__name__)
PREFIX = "/fhempy_pages/dp/tok"


class Device:
    """a web server like the one of a device"""

    def __init__(self):
        self.requests = []

    async def __aenter__(self):
        app = web.Application(client_max_size=0)
        app.router.add_route("*", "/{path:.*}", self.handle)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        return self

    async def __aexit__(self, *_):
        await self.runner.cleanup()

    async def handle(self, request):
        body = await request.read()
        self.requests.append((request.method, request.path_qs, request.headers, body))
        path = request.path
        if path == "/ws":
            ws = web.WebSocketResponse(protocols=["p1"])
            await ws.prepare(request)
            async for msg in ws:
                await ws.send_str("got " + msg.data)
            return ws
        if path == "/moved":
            raise web.HTTPFound(f"{self.url}/there?a=1")
        if path == "/app.js":
            return web.Response(
                body=b'import a from "/a.js";', content_type="text/plain"
            )
        if path == "/secret":
            wanted = "Basic " + base64.b64encode(b"me:pw").decode()
            if request.headers.get("Authorization") != wanted:
                return web.Response(
                    status=401, headers={"WWW-Authenticate": 'Basic realm="Printer"'}
                )
            return web.Response(text="<html>inside", content_type="text/html")
        if path == "/api":
            return web.json_response({"on": True}, headers={"X-Extra": "1"})
        return web.Response(
            text='<html><head><title>Lamp</title></head><img src="/a.png"></html>',
            content_type="text/html",
            headers={
                "Set-Cookie": "sid=1; Path=/; HttpOnly",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'self'",
                "Service-Worker-Allowed": "/",
            },
        )


@pytest.fixture
def changes():
    return []


async def start(device, changes, **page):
    pages = {"p1": {"url": device.url, "path": "/", "name": "Lamp", **page}}
    prox = proxy.Proxy("dp", pages, lambda: changes.append(1), logger)
    await prox.start()
    return prox, f"http://127.0.0.1:{prox.port}" + prox.open("p1")


# --- rewriting --------------------------------------------------------------


def test_html_stays_in_its_path():
    html = (
        b'<!doctype html><html><head><base href="/"></head><body>'
        b'<img src="/a.png"><a href=/b>b</a><a href="//cdn.example/x">c</a>'
        b'<a href="http://10.0.0.5/c">d</a><a href="rel/e">e</a>'
        b'<img srcset="/1.png 1x, /2.png 2x"><i style="background:url(/f.png)"></i>'
        b"<button onclick=\"location.href='/g'\">g</button>"
        b'<script>var a = "<a href=\'/no\'>"; if (location.pathname) getURL("/x");'
        b"</script></body></html>"
    )
    out = rewrite.rewrite_html(html, PREFIX, "http://10.0.0.5", b"<script>1</script>")
    text = out.decode()
    assert "<head><script>1</script><base" in text
    assert f'<base href="{PREFIX}/">' in text
    assert f'<img src="{PREFIX}/a.png">' in text
    assert f"<a href={PREFIX}/b>" in text
    assert '"//cdn.example/x"' in text
    assert f'<a href="{PREFIX}/c">d' in text
    assert '"rel/e"' in text
    assert f'"{PREFIX}/1.png 1x, {PREFIX}/2.png 2x"' in text
    assert f"url({PREFIX}/f.png)" in text
    assert "__fhempyLocation(location).href='/g'" in text
    # scripts: only the location, their texts stay
    assert "\"<a href='/no'>\"" in text and 'getURL("/x")' in text
    assert "if (__fhempyLocation(location).pathname)" in text


@pytest.mark.parametrize(
    "source,wanted",
    [
        ('import a from"/a.js"', f'import a from"{PREFIX}/a.js"'),
        ('import("/a.js")', f'import("{PREFIX}/a.js")'),
        ('import "./a.js"', 'import "./a.js"'),
        ('Array.from("/ab")', 'Array.from("/ab")'),
        ('window.location="/x"', '__fhempyLocation(window.location).href="/x"'),
        ('window.location=="/x"', 'window.location=="/x"'),
        ("let location=use()", "let location=use()"),
        ("a.location.href", "a.location.href"),
        ("$location.path()", "$location.path()"),
        ("location.host", "__fhempyLocation(location).host"),
    ],
)
def test_scripts(source, wanted):
    assert rewrite.rewrite_js(source.encode(), PREFIX).decode() == wanted


def test_config_cannot_end_the_script():
    script = rewrite.script({"storage": {"a": "</script><script>alert(1)"}}).decode()
    assert script.count("</script") == 1


def test_css():
    out = rewrite.rewrite_css(b"@import '/a.css';b{background:URL( \"/b.png\")}", "/p")
    assert out == b"@import '/p/a.css';b{background:URL( \"/p/b.png\")}"


# --- addresses and cookies ---------------------------------------------------


def test_split_url():
    assert store.split_url("192.168.1.2") == ("http://192.168.1.2", "/")
    assert store.split_url("https://nas:5001/a?b=1#c") == (
        "https://nas:5001",
        "/a?b=1#c",
    )
    assert store.split_url("http://h:80") == ("http://h", "/")
    for wrong in ("", "ftp://x", "http://", "http://a:99999999", "a b"):
        with pytest.raises(ValueError):
            store.split_url(wrong)


def test_cookies():
    data = {}
    jar = store.Cookies(data)
    assert jar.set("a=1; Path=/admin; HttpOnly")
    assert not jar.set("a=1; Path=/admin; HttpOnly")
    assert jar.set("b=2; Path=/; Max-Age=100")
    assert jar.header("/") == "b=2"
    assert jar.header("/admin/x") == "a=1; b=2"
    assert jar.header("/administrator") == "b=2"
    assert jar.valid(script=True) == {"b": "2"}
    # scripts can't change a cookie they can't see
    assert not jar.set("a=evil", from_script=True)
    assert jar.set("b=; Expires=Thu, 01 Jan 1970 00:00:00 GMT")
    assert not jar.set("x=1\r\nEvil: 1")
    assert jar.header("/") == ""


# --- proxy ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_page_is_isolated(changes):
    async with Device() as device, aiohttp.ClientSession() as client:
        prox, base = await start(device, changes)
        try:
            send = {
                "Cookie": "AuthToken=fhem",
                "Authorization": "Basic Zmhlbg==",
                "Accept": "text/html",
            }
            async with client.get(base + "/", headers=send) as answer:
                text = await answer.text()
                assert answer.status == 200
                csp = answer.headers["Content-Security-Policy"]
                assert csp.startswith("sandbox ") and "same-origin" not in csp
                for name in ("Set-Cookie", "X-Frame-Options", "Service-Worker-Allowed"):
                    assert name not in answer.headers
                assert answer.headers["Connection"] == "close"
            # the login of FHEM never reaches the device
            _, _, headers, _ = device.requests[0]
            assert "Cookie" not in headers and "Authorization" not in headers
            path = base.partition(str(prox.port))[2]
            assert f'<img src="{path}/a.png">' in text and "__fhempyLocation" in text
            assert changes and '"sid"' not in text
            # its own cookie is sent by fhempy
            async with client.get(base + "/api", headers={"Origin": "null"}) as answer:
                assert await answer.json() == {"on": True}
                assert answer.headers["Access-Control-Allow-Origin"] == "null"
                assert "x-extra" in answer.headers["Access-Control-Expose-Headers"]
            assert device.requests[1][2]["Cookie"] == "sid=1"
            assert device.requests[1][2]["Origin"] == device.url
            async with client.get(
                base + "/sw.js", headers={"Service-Worker": "script"}
            ) as answer:
                assert answer.status == 403
        finally:
            await prox.stop()


@pytest.mark.asyncio
async def test_only_with_a_session(changes):
    async with Device() as device, aiohttp.ClientSession() as client:
        prox, base = await start(device, changes)
        try:
            root = f"http://127.0.0.1:{prox.port}"
            for path in (
                "/",
                "/fhempy_pages/dp/",
                "/fhempy_pages/dp/wrong/",
                "/x/y/z/",
            ):
                async with client.get(root + path) as answer:
                    assert answer.status == 404
                    assert answer.headers["Content-Security-Policy"].startswith(
                        "sandbox"
                    )
            prox.close_page("p1")
            async with client.get(base + "/") as answer:
                assert answer.status == 404
            assert device.requests == []
            session = proxy.Session("p1")
            assert session.alive(session.used + 60)
            assert not session.alive(session.used + proxy.SESSION_IDLE + 1)
            session.open = 1
            assert session.alive(session.used + proxy.SESSION_IDLE + 1)
            assert not session.alive(session.created + proxy.SESSION_MAX + 1)
        finally:
            await prox.stop()


@pytest.mark.asyncio
async def test_requests_are_passed_on(changes):
    async with Device() as device, aiohttp.ClientSession() as client:
        prox, base = await start(device, changes)
        path = base.partition(str(prox.port))[2]
        try:
            async with client.get(base + "/moved", allow_redirects=False) as answer:
                assert answer.headers["Location"] == path + "/there?a=1"
            async with client.get(base + "/app.js") as answer:
                # nosniff: the browser would refuse text/plain
                assert answer.headers["Content-Type"] == "text/javascript"
                assert await answer.text() == f'import a from "{path}/a.js";'
            body = bytes(range(256)) * 8000
            async with client.post(
                URL(base + "/api?x=%2Fy", encoded=True), data=body
            ) as answer:
                assert answer.status == 200
            method, target, headers, got = device.requests[-1]
            assert (method, target, got) == ("POST", "/api?x=%2Fy", body)
            assert headers["Content-Length"] == str(len(body))
            async with client.ws_connect(base + "/ws", protocols=["p1"]) as ws:
                assert ws.protocol == "p1"
                await ws.send_str("hi")
                assert await ws.receive_str(timeout=5) == "got hi"
            async with client.options(
                base + "/api",
                headers={
                    "Origin": "null",
                    "Access-Control-Request-Method": "PUT",
                    "Access-Control-Request-Headers": "x-a",
                },
            ) as answer:
                assert answer.status == 204
                assert answer.headers["Access-Control-Allow-Methods"] == "PUT"
                assert answer.headers["Access-Control-Allow-Headers"] == "x-a"
        finally:
            await prox.stop()


@pytest.mark.asyncio
async def test_login_is_asked_once(changes):
    async with Device() as device, aiohttp.ClientSession() as client:
        prox, base = await start(device, changes)
        html = {"Accept": "text/html"}
        try:
            async with client.get(base + "/secret", headers=html) as answer:
                assert 'type="password"' in await answer.text()
            # a script gets the 401, without a dialog of the browser
            async with client.get(base + "/secret") as answer:
                assert answer.status == 401
                assert "WWW-Authenticate" not in answer.headers
            form = {"path": "/secret", "user": "me", "password": "no"}
            async with client.post(base + "/__fhempy/login", data=form) as answer:
                assert "wrong" in await answer.text()
            assert "login" not in prox.pages["p1"]
            form["password"] = "pw"
            async with client.post(base + "/__fhempy/login", data=form) as answer:
                assert await answer.text() == "" or "inside" in await answer.text()
            assert prox.pages["p1"]["login"]["kind"] == "basic"
            async with client.get(base + "/secret", headers=html) as answer:
                assert "inside" in await answer.text()
        finally:
            await prox.stop()


@pytest.mark.asyncio
async def test_storage_and_cookies_of_scripts(changes):
    async with Device() as device, aiohttp.ClientSession() as client:
        prox, base = await start(device, changes)
        own = base + "/__fhempy/"
        try:
            async with client.post(own + "storage", data='{"a":"1"}') as answer:
                assert answer.status == 204
            async with client.post(own + "storage", data="[]") as answer:
                assert answer.status == 400
            async with client.post(own + "cookie", data="js=1; path=/") as answer:
                assert answer.status == 204
            async with client.get(base + "/") as answer:
                text = await answer.text()
            assert '"storage": {"a": "1"}' in text and '"cookies": {"js": "1"}' in text
            assert device.requests[-1][2]["Cookie"] == "js=1"
            async with client.get(own + "ping") as answer:
                assert answer.status == 204
            assert len(changes) >= 2
        finally:
            await prox.stop()


@pytest.mark.asyncio
async def test_device_is_off(changes):
    async with Device() as device:
        prox, base = await start(device, changes)
    async with aiohttp.ClientSession() as client:
        try:
            async with client.get(base + "/") as answer:
                assert answer.status == 502
                assert "Lamp can&#x27;t be reached" in await answer.text()
                # right after an installation the page still starts
                assert answer.headers["Refresh"] == str(proxy.RETRY)
            async with client.post(base + "/", data="x") as answer:
                assert answer.status == 502 and "Refresh" not in answer.headers
        finally:
            await prox.stop()


@pytest.mark.asyncio
async def test_look_of_fresh_ui(changes):
    colors = dict.fromkeys(
        ("ground", "text", "surface", "line", "accent", "onaccent"), "#112233"
    )
    look = {"dark": True, "colors": {**colors, "ok": "red}</style>", "x y": "#fff"}}
    assert proxy.clean_look(look) == {"dark": True, "colors": colors}
    for wrong in (None, "", [], {}, {"colors": 1}):
        assert proxy.clean_look(wrong) is None
    async with Device() as device, aiohttp.ClientSession() as client:
        prox, _ = await start(device, changes)
        base = f"http://127.0.0.1:{prox.port}" + prox.open("p1", look)
        try:
            async with client.get(base + "/") as answer:
                assert '"look": {"dark": true' in await answer.text()
            look["dark"] = False
            async with client.post(
                base + "/__fhempy/look", data=json.dumps(look)
            ) as answer:
                assert answer.status == 204
            html = {"Accept": "text/html"}
            async with client.get(base + "/secret", headers=html) as answer:
                text = await answer.text()
                assert "color-scheme:light" in text and "background:#112233" in text
            async with client.post(base + "/__fhempy/look", data="{") as answer:
                assert answer.status == 204
            async with client.get(base + "/") as answer:
                assert '"look": null' in await answer.text()
        finally:
            await prox.stop()


# --- search -----------------------------------------------------------------


def test_known_devices():
    rows = [
        ["lamp", "Lamp", "Kitchen", 2, "http://192.168.1.5", ""],
        ["lamp_state", "", "", 1, "192.168.1.5", ""],
        ["esp", "ESPHome", "", 3, "http://192.168.1.2:6052", ""],
        ["z2m", "", "", 4, "http://192.168.1.2:8080/z2m/", "zigbee2mqtt"],
        ["weather", "", "", 2, "https://api.example.com", ""],
        ["me", "", "", 2, "127.0.0.1:1234", ""],
        *[["router", "", "", 1, f"192.168.1.{i}", ""] for i in range(20, 30)],
    ]
    devices, addresses = discover.known_devices(rows)
    assert devices[("192.168.1.5", None)]["name"] == "lamp"
    assert devices[("192.168.1.2", 6052)]["alias"] == "ESPHome"
    assert addresses == {
        ("http", "192.168.1.5", None),
        (None, "192.168.1.5", None),
        ("http", "192.168.1.2", 6052),
        ("http", "192.168.1.2", 8080),
    }
    # only the page a module told, not every address of a fhempy device
    assert discover.module_pages(devices, addresses) == [
        {
            "url": "http://192.168.1.2:8080",
            "path": "/z2m/",
            "name": "Zigbee2MQTT",
            "device": "z2m",
            "alias": "",
            "room": "",
            "module": "zigbee2mqtt",
        }
    ]


def test_refresh():
    for meta in (
        '<meta http-equiv="refresh" content="0; url=/a?b=1&amp;c=2">',
        "<META content='0;URL=/a?b=1&c=2' HTTP-EQUIV=Refresh>",
    ):
        assert discover._refresh("<html>" + meta) == "/a?b=1&c=2"
    assert discover._refresh('<meta name="x" content="refresh url=/a">') is None


def test_double_pages():
    pages = [
        {"url": "http://10.0.0.1", "title": "NAS"},
        None,
        {"url": "https://10.0.0.1", "title": "NAS"},
        {"url": "http://10.0.0.1:81", "title": ""},
        {"url": "http://10.0.0.1:82", "title": ""},
    ]
    found = discover._without_doubles(pages)
    assert [(p["url"][-2:], p["first"]) for p in found] == [
        (".1", True),
        ("81", False),
        ("82", False),
    ]
    assert discover._schemes(8443, None) == ["https", "http"]
    assert discover._schemes(80, "http") == ["http"]


def test_names():
    assert discover.page_name("WLED", "wled-1", "10.0.0.1") == "WLED"
    assert discover.page_name("Login", "nas", "10.0.0.1") == "nas"
    assert discover.page_name("", "", "10.0.0.1") == "10.0.0.1"


@pytest.mark.asyncio
async def test_read_page():
    async with Device() as device, aiohttp.ClientSession() as client:
        page = await discover.read_page(client, device.url)
        assert page == {"url": device.url, "path": "/", "title": "Lamp"}
        page = await discover.read_page(client, device.url + "/moved")
        assert page["title"] == "Lamp" and page["path"] == "/moved"
        page = await discover.read_page(client, device.url + "/secret")
        assert page["title"] == "Printer"
        # no page for people
        assert await discover.read_page(client, device.url + "/api") is None
        assert await discover.is_open("127.0.0.1", device.port) is True


# --- FHEMWEB ----------------------------------------------------------------


@pytest.mark.skipif(not shutil.which("perl"), reason="no perl")
def test_perl_code():
    """a mistake there would stop FHEM"""
    code = (
        "use strict; use warnings; our (%modules, %defs, %attr, %selectlist);"
        " $modules{FHEMWEB} = {LOADED => 1, ReadFn => 'FW_Read'}; my $seen = 0;"
        " sub FW_Read { $seen++; } sub LoadModule {} sub Log3 {} sub AttrVal { $_[2] }"
        " my $r = eval "
        + fhem.perlString(tunnel.open_cmd("dp", "127.0.0.1", 1234))
        + "; die $@ if ($@); print $r; print $modules{FHEMWEB}{ReadFn};"
        " { no strict 'refs'; &{$modules{FHEMWEB}{ReadFn}}({SERVERSOCKET => 1}); }"
        " eval " + fhem.perlString(tunnel.close_cmd("dp")) + "; die $@ if ($@);"
        " print $modules{FHEMWEB}{ReadFn};"
        " { no strict 'refs'; &{$modules{FHEMWEB}{ReadFn}}({}); } print $seen;"
    )
    result = subprocess.run(["perl", "-e", code], capture_output=True, text=True)
    assert result.stderr == ""
    assert result.stdout == "okfhempyPages::Readmain::FW_Read2"


@pytest.mark.asyncio
async def test_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mocker.patch("fhempy.lib.fhem.sendCommandHash", return_value="ok")
    mocker.patch("fhempy.lib.fhem.getUniqueId", return_value="1234567890123456")
    found = [
        {
            "url": "http://192.168.1.5",
            "path": "/",
            "title": "WLED",
            "name": "WLED",
            "device": "lamp",
            "alias": "Lamp",
            "room": "Kitchen",
            "module": "",
        }
    ]
    mocker.patch.object(discover.Search, "run", return_value=found)
    known = mocker.patch.object(discover.Search, "known", return_value=[])

    def command(data):
        text = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
        return {"data": text.rstrip("=")}

    dev = device_pages(logger)
    hash = {"NAME": "dp", "FHEMPYTYPE": "device_pages"}
    await dev.Define(hash, ["dp", "fhempy", "device_pages"], {})
    await dev.start_search()
    (page,) = json.loads(await dev.get_pages(hash, {}))["pages"]
    assert page["name"] == "Lamp" and page["device"] == "lamp" and page["online"]
    opened = json.loads(dev.get_open(hash, {"id": page["id"]}))
    assert opened["prefix"].startswith("/fhempy_pages/dp/") and opened["path"] == "/"
    assert "error" in json.loads(dev.get_open(hash, {"id": "x"}))

    # the device got another address: name, login and cookies stay
    dev.pages[page["id"]]["login"] = {
        "user": "u",
        "password": "geheim",
        "kind": "basic",
    }
    found[0]["url"] = "http://192.168.1.9"
    await dev.start_search()
    assert [p["url"] for p in dev.pages.values()] == ["http://192.168.1.9"]

    async def apply(**data):
        return json.loads(await dev.set_apply(hash, command(data)))

    assert "error" in await apply(action="add", url="ftp://x")
    answer = await apply(action="rename", id=page["id"], name="Desk")
    assert answer["pages"][0]["name"] == "Desk"
    # a hidden page is still hidden after the next search
    await apply(action="hide", id=page["id"], hidden=True)
    await dev.start_search()
    assert dev.view()[0]["hidden"] and dev.view()[0]["name"] == "Desk"

    # the page of a fhempy module comes into the menu, others only if wanted
    def menu():
        return [p["name"] for p in json.loads(mock_fhem.readings["dp"]["menu_pages"])]

    assert menu() == []
    esphome = {**found[0], "url": "http://192.168.1.2:6052", "name": "ESPHome"}
    esphome.update(device="esp", alias="", module="esphome")
    known.return_value = [esphome]
    await dev.set_known(hash, {})
    assert menu() == ["ESPHome"]
    # the others are not offline because of that
    assert dev.pages[page["id"]]["online"]
    await apply(action="hide", id=page["id"], hidden=False)
    await apply(action="menu", id=page["id"], menu=True)
    assert menu() == ["Desk", "ESPHome"]
    (own,) = [p["id"] for p in dev.view() if p["module"]]
    await apply(action="menu", id=own, menu=False)
    await dev.set_known(hash, {})
    assert menu() == ["Desk"]
    # the settings of a device find its page, in the menu or not
    devices = json.loads(mock_fhem.readings["dp"]["device_menu"])
    assert {"esp": own}.items() <= {p["device"]: p["id"] for p in devices}.items()

    # nobody else may read the file, the password is encrypted
    path = tmp_path / ".fhempy" / "device_pages" / "dp.json"
    assert path.stat().st_mode & 0o777 == 0o600
    assert "geheim" not in path.read_text()
    await dev.Undefine(hash)
    again = device_pages(logger)
    await again.Define(hash, ["dp", "fhempy", "device_pages"], {})
    assert again.pages[page["id"]]["login"]["password"] == "geheim"
    await apply_forget(again, hash, command(dict(action="forget", id=page["id"])))
    assert "login" not in again.pages[page["id"]]
    await again.Undefine(hash)
    await device_pages.Delete(hash)
    assert not path.exists()
    await asyncio.sleep(0)


async def apply_forget(dev, hash, params):
    assert "error" not in json.loads(await dev.set_apply(hash, params))
