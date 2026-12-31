"""The pages of the devices, as FHEMWEB passes them on (see tunnel.py).

Addresses are /fhempy_pages/<FHEM device>/<session>/<path>. The session is a
secret which only a user of FHEM gets (get <device> open), it stands for exactly
one page: a request can never choose where it goes.

FHEMWEB and the pages have the same address for the browser. So every answer
has a Content-Security-Policy which takes the origin away from the page: it
can't read or control FHEM, just like any other web site.
"""

import asyncio
import functools
import html
import json
import re
import secrets
import time
from urllib.parse import parse_qs, urlsplit

from .. import utils
from . import rewrite, store
from .tunnel import PATH

SANDBOX = (
    "sandbox allow-scripts allow-forms allow-popups "
    "allow-popups-to-escape-sandbox allow-modals allow-downloads"
)
SECURITY = {
    "Content-Security-Policy": SANDBOX,
    "X-Content-Type-Options": "nosniff",
    # the address contains the session
    "Referrer-Policy": "no-referrer",
}
# a session ends without a request for this time (s) and at the latest after
# SESSION_MAX, the open page asks for a new one
# seconds until a page which does not answer is tried again
RETRY = 5
SESSION_IDLE = 30 * 60
SESSION_MAX = 24 * 3600
MAX_SESSIONS = 200
# small web servers have few connections
REQUESTS_PER_PAGE = 5
CONNECT_TIMEOUT = 10
ANSWER_TIMEOUT = 60
# pages and scripts are changed up to this size, larger ones are passed on
MAX_REWRITE = 12 * 1024 * 1024
# larger ones are changed in a thread
REWRITE_IN_LOOP = 32 * 1024
MAX_UPLOAD_IN_MEMORY = 1024 * 1024

REQUEST_DROP = {
    "host",
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
    "content-length",
    "accept-encoding",
    # of FHEM, not of the page
    "authorization",
    "cookie",
    "origin",
    "referer",
    "forwarded",
    "x-real-ip",
    "upgrade-insecure-requests",
}
REQUEST_DROP_PREFIX = ("sec-", "x-forwarded-", "tailscale-", "cf-", "remote-", "x-auth")
# everything the browser would do for the whole address, which is FHEM's
RESPONSE_DROP = {
    "connection",
    "keep-alive",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
    "proxy-authenticate",
    "content-length",
    "content-encoding",
    "content-type",
    "location",
    "set-cookie",
    "set-cookie2",
    "www-authenticate",
    "content-security-policy",
    "content-security-policy-report-only",
    "strict-transport-security",
    "clear-site-data",
    "x-frame-options",
    "x-content-type-options",
    "referrer-policy",
    "origin-agent-cluster",
    "permissions-policy",
    "feature-policy",
    "document-policy",
    "report-to",
    "reporting-endpoints",
    "nel",
    "service-worker-allowed",
    "alt-svc",
    "link",
    "refresh",
    "speculation-rules",
    "accept-ch",
    "critical-ch",
    "origin-trial",
    "set-login",
    "vary",
}
RESPONSE_DROP_PREFIX = ("access-control-", "cross-origin-", "x-accel-")
HTML = "text/html"
_NAME = re.compile(r"[a-z]{1,20}")
_COLOR = re.compile(r"[#\w(),.% /-]{1,120}")
SCRIPT_TYPES = ("javascript", "ecmascript")
# nosniff: the browser refuses scripts and styles with a wrong type, small web
# servers often send none
TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css"}

TEXTS = {
    "DE": {
        "login": "Anmelden",
        "text": "Diese Seite verlangt eine Anmeldung. FHEM merkt sie sich, "
        "du brauchst sie nur einmal.",
        "wrong": "Benutzer oder Passwort stimmt nicht.",
        "user": "Benutzer",
        "password": "Passwort",
        "off": "ist gerade nicht erreichbar",
        "again": "Nochmal versuchen",
        "ended": "Diese Seite war zu lange offen. Bitte öffne sie neu.",
    },
    "EN": {
        "login": "Log in",
        "text": "This page needs a login. FHEM remembers it, you only have to "
        "enter it once.",
        "wrong": "User or password is wrong.",
        "user": "User",
        "password": "Password",
        "off": "can't be reached right now",
        "again": "Try again",
        "ended": "This page was open for too long. Please open it again.",
    },
}
_STYLE = (
    "body{font:16px/1.5 system-ui,sans-serif;margin:0;min-height:100vh;display:grid;"
    "place-items:center;background:#f4f5f7;color:#1c2128}main{background:#fff;"
    "border-radius:16px;padding:24px;width:min(340px,86vw)}h1{font-size:20px;margin:0 0 8px}"
    "input,button{box-sizing:border-box;width:100%;height:44px;font:inherit;margin:6px 0;"
    "border-radius:10px;border:1px solid #c9ced6;padding:0 12px}button{background:#2f6fb3;"
    "color:#fff;border:0;font-weight:600;cursor:pointer}p{margin:0 0 12px}.e{color:#a32020}"
    "@media(prefers-color-scheme:dark){body{background:#15181c;color:#e8eaed}"
    "main{background:#20242a}input{background:#15181c;color:inherit;border-color:#454c56}"
    ".e{color:#ff9b93}}"
)


def _look_style(look):
    """the colours of Fresh UI for the pages of this module"""
    colors = (look or {}).get("colors", {})
    if not {"ground", "text", "surface", "line", "accent", "onaccent"} <= set(colors):
        return ""
    c = colors
    return (
        f":root{{color-scheme:{'dark' if look['dark'] else 'light'}}}"
        f"body{{background:{c['ground']};color:{c['text']}}}"
        f"main{{background:{c['surface']}}}"
        f"input{{background:{c['ground']};color:inherit;border-color:{c['line']}}}"
        f"button{{background:{c['accent']};color:{c['onaccent']}}}"
    )


def _document(title, body, look=None):
    return (
        "<!DOCTYPE html><html><head><meta charset=utf-8>"
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title><style>{_STYLE}{_look_style(look)}</style></head>"
        f"<body><main><h1>{html.escape(title)}</h1>{body}</main></body></html>"
    )


class Session:
    def __init__(self, page, look=None):
        self.page = page
        # colours of Fresh UI, None: the page keeps its own
        self.look = look
        self.created = time.monotonic()
        self.used = self.created
        # open web sockets and streams keep it alive
        self.open = 0

    def alive(self, now):
        if now - self.created > SESSION_MAX:
            return False
        return self.open > 0 or now - self.used < SESSION_IDLE


class Proxy:
    """pages: {id: page dict}, changed: called after cookies, storage or login of
    a page changed, language: DE or EN"""

    def __init__(self, name, pages, changed, logger):
        self.name = name
        self.pages = pages
        self.changed = changed
        self.logger = logger
        self.language = "EN"
        self.port = None
        self.sessions = {}
        self._runner = None
        self._client = None
        self._limits = {}
        self._digest = {}

    # --- start and stop ------------------------------------------------------

    async def start(self, host="127.0.0.1"):
        aiohttp = await utils.import_module("aiohttp")
        web = await utils.import_module("aiohttp.web")

        app = web.Application()
        app.router.add_route("*", "/{path:.*}", self.handle)
        self._runner = web.AppRunner(app, access_log=None, auto_decompress=False)
        await self._runner.setup()
        site = web.TCPSite(self._runner, host, 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        self._client = aiohttp.ClientSession(
            # certificates of devices in the home network are self-signed
            connector=aiohttp.TCPConnector(ssl=False, limit=0),  # NOSONAR
            cookie_jar=aiohttp.DummyCookieJar(),
            timeout=aiohttp.ClientTimeout(total=None, sock_connect=CONNECT_TIMEOUT),
        )

    async def stop(self):
        self.sessions = {}
        runner, self._runner = self._runner, None
        client, self._client = self._client, None
        if client is not None:
            await client.close()
        if runner is not None:
            await runner.cleanup()

    # --- sessions ------------------------------------------------------------

    def open(self, page_id, look=None):
        """path of FHEMWEB for a new session of the page"""
        now = time.monotonic()
        self.sessions = {t: s for t, s in self.sessions.items() if s.alive(now)}
        while len(self.sessions) >= MAX_SESSIONS:
            del self.sessions[min(self.sessions, key=lambda t: self.sessions[t].used)]
        token = secrets.token_urlsafe(32)
        self.sessions[token] = Session(page_id, clean_look(look))
        return f"{PATH}/{self.name}/{token}"

    def close_page(self, page_id):
        """after the page was removed or has a new address or login"""
        self.sessions = {t: s for t, s in self.sessions.items() if s.page != page_id}
        self.forget_login(page_id)

    def forget_login(self, page_id):
        self._digest.pop(page_id, None)

    # --- requests ------------------------------------------------------------

    async def handle(self, request):
        from aiohttp import web

        try:
            answer = await self._handle(request)
        except (asyncio.CancelledError, web.HTTPException):
            raise
        except Exception:
            self.logger.exception("Failed to show a page")
            answer = self.message(500, "FHEM", "")
        return self._send(request, answer)

    def _send(self, request, answer):
        if answer.prepared:
            return answer
        if request.headers.get("Origin") == "null":
            # an isolated page has no origin, FHEMWEB is another site for it.
            # What allows a request is the session in the address
            exposed = ", ".join(sorted({k.lower() for k in answer.headers}))
            answer.headers["Access-Control-Allow-Origin"] = "null"
            answer.headers["Access-Control-Allow-Credentials"] = "true"
            answer.headers["Access-Control-Expose-Headers"] = exposed
        answer.headers["Vary"] = "Origin"
        # the next request of this connection may be one for FHEMWEB
        answer.force_close()
        return answer

    async def _handle(self, request):
        from aiohttp import web

        parts = request.rel_url.raw_path.split("/", 4)
        session = None
        if len(parts) == 5 and f"/{parts[1]}/{parts[2]}" == f"{PATH}/{self.name}":
            session = self.sessions.get(parts[3])
        now = time.monotonic()
        page = self.pages.get(session.page) if session else None
        if page is None or not session.alive(now):
            return self.message(404, "FHEM", TEXTS[self.language]["ended"])
        session.used = now
        if request.headers.get("Service-Worker"):
            # it would control FHEM
            return web.Response(status=403, headers=SECURITY)
        wanted = request.headers.get("Access-Control-Request-Method")
        if request.method == "OPTIONS" and wanted:
            headers = {**SECURITY, "Access-Control-Allow-Methods": wanted}
            headers["Access-Control-Max-Age"] = "600"
            asked = request.headers.get("Access-Control-Request-Headers")
            if asked:
                headers["Access-Control-Allow-Headers"] = asked
            return web.Response(status=204, headers=headers)
        path = "/" + parts[4]
        prefix = "/".join(parts[:4])
        if path.startswith("/__fhempy/"):
            return await self._own(request, session, page, prefix, path[10:])
        if request.query_string:
            path += "?" + request.rel_url.raw_query_string
        import aiohttp

        try:
            if request.headers.get("Upgrade", "").lower() == "websocket":
                return await self._websocket(request, session, page, path)
            return await self._http(request, session, page, prefix, path)
        except (aiohttp.ClientError, OSError) as err:
            self.logger.debug(f"{page['url']} failed: {type(err).__name__} {err}")
            return self._offline(request, session, page)

    def _offline(self, request, session, page):
        title = f"{page['name']} {TEXTS[self.language]['off']}"
        answer = self.message(502, title, None, session.look)
        if request.method == "GET":
            # it may still start, e.g. right after the installation
            answer.headers["Refresh"] = str(RETRY)
        return answer

    def message(self, status, title, text, look=None):
        """text None: with a button to try it again"""
        from aiohttp import web

        if text is None:
            again = TEXTS[self.language]["again"]
            body = (
                f'<form method="get" action=""><button>{html.escape(again)}</button>'
                "</form>"
            )
        else:
            body = f"<p>{html.escape(text)}</p>"
        return web.Response(
            status=status,
            text=_document(title, body, look),
            content_type=HTML,
            headers={**SECURITY, "Cache-Control": "no-store"},
        )

    # --- cookies, storage and login of a page ----------------------------------

    async def _own(self, request, session, page, prefix, what):
        from aiohttp import web

        done = web.Response(status=204, headers=SECURITY)
        if what == "ping":
            return done
        if request.method != "POST":
            return web.Response(status=404, headers=SECURITY)
        body = bytearray()
        async for chunk in request.content.iter_any():
            body += chunk
            if len(body) > 4 * store.MAX_STORAGE:
                return web.Response(status=413, headers=SECURITY)
        text = body.decode("utf-8", "replace")
        if what == "cookie":
            if store.Cookies(page.setdefault("cookies", {})).set(text, "/", True):
                self.changed()
            return done
        if what == "storage":
            data = _json(text)
            if not isinstance(data, dict) or len(text) > store.MAX_STORAGE:
                return web.Response(status=400, headers=SECURITY)
            page["storage"] = {str(k): str(v) for k, v in data.items()}
            self.changed()
            return done
        if what == "look":
            # for the next page, the open one gets it from the viewer
            session.look = clean_look(_json(text))
            return done
        if what == "login":
            form = {k: v[0] for k, v in parse_qs(text, True).items()}
            return await self._login(session, page, prefix, form)
        return web.Response(status=404, headers=SECURITY)

    async def _login(self, session, page, prefix, form):
        from aiohttp import web

        path = form.get("path", "/")
        if not path.startswith("/") or any(ord(c) < 32 for c in path):
            path = "/"
        login = {"user": form.get("user", ""), "password": form.get("password", "")}
        kind = await self.check_login(page["url"] + path, login)
        if kind is None:
            return self.login_form(session, page, prefix, path, wrong=True)
        page["login"] = {**login, "kind": kind}
        self.forget_login(session.page)
        self.changed()
        # quoted by aiohttp, a location with control characters is refused
        return web.Response(status=303, headers={**SECURITY, "Location": prefix + path})

    async def check_login(self, url, login):
        """basic or digest, None if the page refuses the login"""
        import aiohttp

        basic = aiohttp.encode_basic_auth(login["user"], login["password"], "utf-8")
        digest = aiohttp.DigestAuthMiddleware(login["user"], login["password"])
        for kind, options in (
            ("digest", {"middlewares": (digest,)}),
            ("basic", {"headers": {"Authorization": basic}}),
        ):
            if await self._status(url, options) != 401:
                return kind
        return None

    async def _status(self, url, options):
        async with asyncio.timeout(ANSWER_TIMEOUT):
            answer = await self._client.get(url, allow_redirects=False, **options)
            async with answer:
                return answer.status

    def login_form(self, session, page, prefix, path, wrong=False):
        text = TEXTS[self.language]
        error = f'<p class="e">{text["wrong"]}</p>' if wrong else ""
        answer = self.message(200, page["name"], "")
        answer.text = _document(
            page["name"],
            f'<p>{text["text"]}</p>{error}<form method="post" '
            f'action="{html.escape(prefix)}/__fhempy/login">'
            f'<input type="hidden" name="path" value="{html.escape(path)}">'
            f'<input name="user" autocomplete="off" autocapitalize="none" '
            f'placeholder="{text["user"]}" aria-label="{text["user"]}">'
            f'<input name="password" type="password" autocomplete="off" '
            f'placeholder="{text["password"]}" aria-label="{text["password"]}">'
            f"<button>{text['login']}</button></form>",
            session.look,
        )
        return answer

    # --- http ----------------------------------------------------------------

    def _request_headers(self, request, page, path):
        from multidict import CIMultiDict

        headers = CIMultiDict(
            (k, v)
            for k, v in request.headers.items()
            if k.lower() not in REQUEST_DROP
            and not k.lower().startswith(REQUEST_DROP_PREFIX)
        )
        if "Origin" in request.headers:
            headers["Origin"] = page["url"]
        headers["Referer"] = page["url"] + "/"
        cookie = store.Cookies(page.get("cookies")).header(path.partition("?")[0])
        if cookie:
            headers["Cookie"] = cookie
        login = page.get("login")
        # a page which logs in with a header of its own keeps it
        own = request.headers.get("Authorization", "")
        if own and not own.lower().startswith(("basic ", "digest ")):
            headers["Authorization"] = own
        elif login and login["kind"] == "basic":
            import aiohttp

            headers["Authorization"] = aiohttp.encode_basic_auth(
                login["user"], login["password"], "utf-8"
            )
        return headers

    def _middlewares(self, session, page):
        """[] or the one for the Digest login"""
        login = page.get("login")
        if not login or login["kind"] != "digest":
            return []
        import aiohttp

        if session.page not in self._digest:
            self._digest[session.page] = aiohttp.DigestAuthMiddleware(
                login["user"], login["password"]
            )
        return [self._digest[session.page]]

    async def _body(self, request, headers):
        if not request.body_exists:
            return None
        length = request.content_length
        if length is not None and length <= MAX_UPLOAD_IN_MEMORY:
            return await request.content.readexactly(length)
        if length is not None:
            # without the length it would be sent in chunks, which small web
            # servers can't read (firmware update)
            headers["Content-Length"] = str(length)
        return request.content

    async def _http(self, request, session, page, prefix, path):
        limit = self._limits.setdefault(
            session.page, asyncio.Semaphore(REQUESTS_PER_PAGE)
        )
        headers = self._request_headers(request, page, path)
        document = request.method == "GET" and HTML in request.headers.get("Accept", "")
        if document:
            # the page contains cookies and storage, always a fresh one
            headers.popall("If-None-Match", None)
            headers.popall("If-Modified-Since", None)
        from yarl import URL

        async with limit:
            body = await self._body(request, headers)
            timeout = (
                ANSWER_TIMEOUT if body is None or isinstance(body, bytes) else None
            )
            async with asyncio.timeout(timeout):
                result = await self._client.request(
                    request.method,
                    URL(page["url"] + path, encoded=True),
                    headers=headers,
                    data=body,
                    allow_redirects=False,
                    middlewares=self._middlewares(session, page),
                )
        page["online"] = True
        async with result:
            self._store_cookies(page, path, result)
            if result.status == 401 and document and _asks_login(result):
                return self.login_form(session, page, prefix, path)
            return await self._answer(request, session, page, prefix, path, result)

    def _store_cookies(self, page, path, result):
        cookies = result.headers.getall("Set-Cookie", ())
        if cookies:
            jar = store.Cookies(page.setdefault("cookies", {}))
            before = dict(jar.data)
            for cookie in cookies:
                jar.set(cookie, path.partition("?")[0])
            if jar.data != before:
                self.changed()

    def _location(self, page, prefix, result):
        location = result.headers["Location"]
        try:
            target = urlsplit(str(result.url.join(type(result.url)(location))))
            origin, rest = store.split_url(target.geturl())
        except ValueError:
            return location
        if origin == page["url"]:
            return prefix + rest
        old = urlsplit(page["url"])
        if target.hostname == old.hostname and old.scheme == "http":
            if target.scheme == "https":
                # NAS, printers and routers switch to https on their own
                page["url"] = origin
                self.changed()
                return prefix + rest
        return location

    async def _answer(self, request, session, page, prefix, path, result):
        from aiohttp import web

        kind = _content_type(path.partition("?")[0], result)
        is_html = HTML in kind or "xhtml" in kind
        headers = {
            k: v
            for k, v in result.headers.items()
            if k.lower() not in RESPONSE_DROP
            and not k.lower().startswith(RESPONSE_DROP_PREFIX)
        }
        headers.update(SECURITY)
        if is_html:
            headers["Cache-Control"] = "no-store"
            headers.pop("ETag", None)
            headers.pop("Last-Modified", None)
        elif "Cache-Control" not in headers:
            headers["Cache-Control"] = "private"
        if "Location" in result.headers:
            headers["Location"] = self._location(page, prefix, result)
        if kind:
            headers["Content-Type"] = kind
        change = self._change(session, page, prefix, kind, is_html)
        if (
            change is None
            or request.method == "HEAD"
            or result.status in (204, 206, 304)
            or (result.content_length or 0) > MAX_REWRITE
        ):
            return await self._stream(request, session, result, headers)
        body = await _read(result.content)
        if body is None:
            raise OSError(f"{path} is too large")
        if len(body) > REWRITE_IN_LOOP:
            body = await utils.run_blocking(functools.partial(change, body))
        else:
            body = change(body)
        answer = web.Response(status=result.status, headers=headers, body=body)
        if len(body) > 1024:
            answer.enable_compression()
        return answer

    def _change(self, session, page, prefix, kind, is_html):
        """function which changes the content, None if it stays as it is"""
        if is_html:
            first = rewrite.script(
                {
                    "prefix": prefix,
                    "site": page["url"],
                    "page": session.page,
                    "cookies": store.Cookies(page.get("cookies")).valid(script=True),
                    "storage": page.get("storage") or {},
                    "look": session.look,
                }
            )
            return functools.partial(
                rewrite.rewrite_html, prefix=prefix, origin=page["url"], first=first
            )
        if any(t in kind for t in SCRIPT_TYPES):
            return functools.partial(rewrite.rewrite_js, prefix=prefix)
        if "text/css" in kind:
            return functools.partial(rewrite.rewrite_css, prefix=prefix)
        return None

    async def _stream(self, request, session, result, headers):
        """downloads, pictures and live values as they come"""
        import aiohttp
        from aiohttp import web

        answer = web.StreamResponse(status=result.status, headers=headers)
        encoded = "Content-Encoding" in result.headers
        if result.content_length is not None and not encoded:
            answer.content_length = result.content_length
        self._send(request, answer)
        await answer.prepare(request)
        session.open += 1
        try:
            async for chunk in result.content.iter_any():
                await answer.write(chunk)
            await answer.write_eof()
        except aiohttp.ClientError as err:
            # don't let half a download look complete
            self.logger.debug(f"Stream ended: {type(err).__name__}")
            if request.transport is not None:
                request.transport.abort()
        finally:
            session.open -= 1
            session.used = time.monotonic()
        return answer

    # --- web sockets ----------------------------------------------------------

    async def _websocket(self, request, session, page, path):
        import aiohttp
        from aiohttp import web

        offered = request.headers.get("Sec-WebSocket-Protocol", "").split(",")
        async with asyncio.timeout(CONNECT_TIMEOUT):
            upstream = await self._client.ws_connect(
                page["url"] + path,
                headers=self._request_headers(request, page, path),
                protocols=[p.strip() for p in offered if p.strip()],
                max_msg_size=0,
            )
        client = web.WebSocketResponse(
            protocols=[upstream.protocol] if upstream.protocol else (), max_msg_size=0
        )
        session.open += 1
        try:
            await client.prepare(request)

            async def pipe(source, target):
                async for msg in source:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        await target.send_str(msg.data)
                    elif msg.type == aiohttp.WSMsgType.BINARY:
                        await target.send_bytes(msg.data)

            tasks = [
                asyncio.create_task(pipe(client, upstream)),
                asyncio.create_task(pipe(upstream, client)),
            ]
            try:
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            session.open -= 1
            session.used = time.monotonic()
            await upstream.close()
            await client.close()
        return client


def clean_look(look):
    """{"dark", "colors": {name: CSS colour}} of the viewer or None"""
    if not isinstance(look, dict) or not isinstance(look.get("colors"), dict):
        return None
    colors = {
        str(k): str(v)
        for k, v in list(look["colors"].items())[:40]
        if _NAME.fullmatch(str(k)) and _COLOR.fullmatch(str(v))
    }
    return {"dark": bool(look.get("dark")), "colors": colors}


def _json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def _asks_login(result):
    kinds = " ".join(result.headers.getall("WWW-Authenticate", ())).lower()
    return "basic" in kinds or "digest" in kinds


def _content_type(path, result):
    """type of the content, small web servers send none or a wrong one"""
    kind = result.headers.get("Content-Type", "")
    suffix = "." + path.rpartition("/")[2].rpartition(".")[2]
    if suffix in TYPES and "html" not in kind:
        # html: a page instead of a script, login or 404
        known = ("css",) if suffix == ".css" else SCRIPT_TYPES
        if not any(k in kind for k in known):
            kind = TYPES[suffix]
    if not kind and (path.endswith("/") or suffix in (".html", ".htm")):
        kind = HTML
    return kind


async def _read(content):
    """the whole content, None if it is too large"""
    data = bytearray()
    async for chunk in content.iter_any():
        data += chunk
        if len(data) > MAX_REWRITE:
            return None
    return bytes(data)
