"""What fhempy knows about a page: address, name, login, cookies, storage."""

import email.utils
import hashlib
import os
import time
from urllib.parse import urlsplit

# characters, like the limit of browsers
MAX_STORAGE = 5 * 1024 * 1024
MAX_COOKIES = 100


def split_url(url):
    """(origin, path) of an address, http is optional. Raises ValueError"""
    text = str(url or "").strip()
    if "://" not in text:
        text = "http://" + text  # NOSONAR devices in the home network
    parts = urlsplit(text)
    port = parts.port
    host = parts.hostname
    if parts.scheme not in ("http", "https") or not host or " " in text:
        raise ValueError(f"{url} is no address of a web page")
    if ":" in host:
        host = f"[{host}]"
    default = 443 if parts.scheme == "https" else 80
    origin = f"{parts.scheme}://{host}"
    if port and port != default:
        origin += f":{port}"
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    if parts.fragment:
        path += "#" + parts.fragment
    return origin, path


def page_id(origin):
    return hashlib.sha256(origin.encode()).hexdigest()[:10]


def host_of(origin):
    return urlsplit(origin).hostname or ""


class Cookies:
    """Cookies of one page as {name: {"v", "path", "until", "http"}}.

    The browser never gets them: they would be cookies of FHEM."""

    def __init__(self, data=None):
        self.data = data if isinstance(data, dict) else {}

    def set(self, header, request_path="/", from_script=False):
        """a Set-Cookie header or a value of document.cookie, True if something
        changed"""
        pair, *options = str(header).split(";")
        name, found, value = pair.partition("=")
        name = name.strip()
        if not found or not name or any(c in name + value for c in "\r\n"):
            return False
        cookie = {
            "v": value.strip(),
            "path": request_path.rpartition("/")[0] or "/",
            "until": None,
            "http": False,
            **_cookie_options(options),
        }
        if from_script:
            cookie["http"] = False
        old = self.data.get(name)
        if from_script and old and old["http"]:
            return False
        if cookie["until"] is not None and cookie["until"] <= time.time():
            return self.data.pop(name, None) is not None
        if old == cookie or (old is None and len(self.data) >= MAX_COOKIES):
            return False
        self.data[name] = cookie
        return True

    def valid(self, path=None, script=False):
        """{name: value} for a request to path or for the scripts of a page"""
        now = time.time()
        return {
            name: c["v"]
            for name, c in self.data.items()
            if (c["until"] is None or c["until"] > now)
            and not (script and c["http"])
            and (path is None or _path_matches(path, c["path"]))
        }

    def header(self, path):
        return "; ".join(f"{k}={v}" for k, v in self.valid(path).items())


def _cookie_options(options):
    """path, end and HttpOnly of a cookie"""
    found = {}
    max_age = None
    for option in options:
        key, _, text = option.strip().partition("=")
        key, text = key.lower(), text.strip()
        if key == "path" and text.startswith("/"):
            found["path"] = text
        elif key == "httponly":
            found["http"] = True
        elif key == "max-age" and text.lstrip("-").isdigit():
            max_age = int(text)
        elif key == "expires":
            found["until"] = _timestamp(text)
    if max_age is not None:
        # it counts more than expires
        found["until"] = time.time() + max_age
    return found


def _timestamp(text):
    try:
        return email.utils.parsedate_to_datetime(text.replace("-", " ")).timestamp()
    except (TypeError, ValueError, IndexError, OverflowError):
        return None


def _path_matches(path, cookie_path):
    base = cookie_path.rstrip("/")
    return path == base or path.startswith(base + "/")


def write_private(path, text):
    """like write_file of home_organizer, only the user of fhempy may read it"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with open(fd, "w", encoding="utf-8") as file:
        file.write(text)
    os.replace(tmp, path)
