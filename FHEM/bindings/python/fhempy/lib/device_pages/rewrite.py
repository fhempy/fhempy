"""Keeps a page inside its path of FHEMWEB.

A page of a device believes to be at the root of its own address, in FHEM it is
at /fhempy_pages/<device>/<session>/. Addresses in HTML, CSS and scripts are
changed here before the browser gets them, those a script builds later are
changed in the browser (inject.js).

The way to do this (sandboxed page, storage and cookies outside the browser) is
the one of https://github.com/ashald/ha-local-web-ui (MIT), written anew for
FHEM.
"""

import json
import pathlib
import re

_LINKS = rb"src|href|action|formaction|poster|data|background|manifest"
_STYLE_URL = rb"""(?<![\w$.\\-])(url\(\s*["']?|@import\s+["'])/(?!/)"""
_CSS_URL = re.compile(_STYLE_URL, re.IGNORECASE)
# in a page scripts are searched too, getURL("/x") isn't CSS
_HTML_CSS_URL = re.compile(_STYLE_URL)
_SRCSET = re.compile(rb"(\s(?:srcset|imagesrcset)\s*=\s*[\"'])([^\"'<>]*)", re.I)
_REFERRER = re.compile(rb"(<meta\s[^<>]*?name\s*=\s*[\"']?)referrer", re.I)
_SCRIPT = re.compile(rb"(<script\b[^<>]*>)(.*?)(</script)", re.I | re.S)
_HANDLER = re.compile(rb"""(\son[a-z]{3,20}\s*=\s*)("[^"<>]*"|'[^'<>]*')""", re.I)
_START = (
    re.compile(rb"<head(\s[^<>]*)?>", re.I),
    re.compile(rb"<html(\s[^<>]*)?>", re.I),
    re.compile(rb"<!doctype[^<>]*>", re.I),
)
# import x from "/x.js", import "/x.js", import("/x.js")
_IMPORT = re.compile(rb"""(?<![\w$.])(from\s*["']|import\s*\(?\s*["'])/(?!/)""")
# window.location = "/x" (a plain location = could be a variable of the script)
_LOCATION_SET = re.compile(
    rb"(?<![\w$.])((?:window|document|self)\.location)\s*=(?![=>])"
)
# location.pathname, window.location.host...
_LOCATION = re.compile(
    rb"(?<![\w$.])((?:(?:window|document|self|globalThis)\.)?location)"
    rb"(?=\.(?:href|pathname|hostname|host|origin|port|protocol|search|hash"
    rb"|assign|replace|reload|toString)\b)"
)

INJECT = pathlib.Path(__file__).with_name("inject.js").read_text(encoding="utf-8")


def _js(value):
    """JSON which can't end the script element it is in"""
    text = json.dumps(value)
    for char in "<>&\u2028\u2029":
        text = text.replace(char, f"\\u{ord(char):04x}")
    return text


def script(config):
    """the script which runs before all others of the page"""
    return f"<script>({INJECT})({_js(config)});</script>".encode()


def rewrite_js(body, prefix):
    body = _IMPORT.sub(rb"\1" + prefix.encode() + b"/", body)
    body = _LOCATION_SET.sub(rb"__fhempyLocation(\1).href=", body)
    return _LOCATION.sub(rb"__fhempyLocation(\1)", body)


def rewrite_css(body, prefix):
    return _CSS_URL.sub(rb"\1" + prefix.encode() + b"/", body)


def _site(origin):
    """the address of the device in front of a path, optional"""
    without_scheme = origin.partition(":")[2]
    return b"(?:%s|%s)?" % (
        re.escape(origin.encode()),
        re.escape(without_scheme.encode()),
    )


def rewrite_html(body, prefix, origin, first=b""):
    """first: script() for the start of the page"""
    site = _site(origin)
    target = rb"\1" + prefix.encode() + b"/"
    # scripts first: their texts may look like HTML, addresses in them are
    # changed when the browser uses them
    parts = []
    end = 0
    for match in _SCRIPT.finditer(body):
        parts.append(_rewrite_markup(body[end : match.start()], site, target))
        parts.append(_rewrite_markup(match[1], site, target))
        parts.append(rewrite_js(match[2], prefix))
        parts.append(match[3])
        end = match.end()
    parts.append(_rewrite_markup(body[end:], site, target))
    return _insert_first(b"".join(parts), first)


def _rewrite_markup(body, site, target):
    body = re.sub(
        rb"(\s(?:" + _LINKS + rb")(?:\s*=\s*[\"']|=))" + site + rb"/(?!/)",
        target,
        body,
        flags=re.I,
    )
    body = re.sub(
        rb"(<meta\s[^<>]*?content\s*=\s*[\"']?\s*\d+\s*[;,]\s*url\s*=\s*[\"']?)"
        + site
        + rb"/(?!/)",
        target,
        body,
        flags=re.I,
    )
    item = re.compile(rb"((?:^|,)\s*)" + site + rb"/(?!/)")
    body = _SRCSET.sub(lambda m: m[1] + item.sub(target, m[2]), body)
    body = _HTML_CSS_URL.sub(target, body)
    # the address contains the session, it isn't told to other sites
    body = _REFERRER.sub(rb"\1x-referrer", body)
    return _HANDLER.sub(lambda m: m[1] + rewrite_js(m[2], ""), body)


def _insert_first(body, first):
    for pattern in _START:
        match = pattern.search(body)
        if match:
            return body[: match.end()] + first + body[match.end() :]
    return first + body
