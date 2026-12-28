"""Camera streams for browsers with go2rtc (https://github.com/AlexxIT/go2rtc).

go2rtc turns almost every camera (RTSP, ONVIF, Doorbird, Reolink, ESPHome...)
into WebRTC, browsers show the picture without delay and can talk back to
cameras with a speaker. An existing go2rtc (e.g. of Frigate or Home Assistant)
is used if one is configured, otherwise fhempy downloads go2rtc and runs it."""

import asyncio
import functools
import json
import os
import platform
import re
import stat
import subprocess

from .. import utils
from . import child_process

VERSION = "1.11.0"
DOWNLOAD_URL = "https://github.com/AlexxIT/go2rtc/releases/download/v{}/go2rtc_linux_{}"
ARCHITECTURES = {
    "aarch64": "arm64",
    "arm64": "arm64",
    "armv6l": "armv6",
    "armv7l": "arm",
    "armv8l": "arm",
    "x86_64": "amd64",
    "amd64": "amd64",
    "i386": "i386",
    "i686": "i386",
}
# own ports, a go2rtc of Frigate or Home Assistant uses 1984/8555
API_PORT = 11984
WEBRTC_PORT = 18555
# a camera which sleeps needs some seconds
WEBRTC_TIMEOUT = 25
MAX_ERROR = 200
STREAM_NAME = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")


class Go2rtcError(RuntimeError):
    """go2rtc refused a request"""


def base_directory():
    return os.path.join(os.getcwd(), ".fhempy", "go2rtc")


def binary():
    return os.path.join(base_directory(), f"go2rtc-{VERSION}")


def config_path(name="go2rtc"):
    return os.path.join(base_directory(), f"{name}.yaml")


def parse_cameras(text):
    """'Haustuer=rtsp://... Garten=onvif://...' -> {name: source}"""
    cameras = {}
    for part in re.split(r"\s+", str(text or "").strip()):
        name, sep, source = part.partition("=")
        if sep and STREAM_NAME.match(name) and source:
            cameras[name] = source
    return cameras


# How ffmpeg opens a recording: at normal speed, from a position on. An address
# must not contain spaces, so it can't bring its own parameters, only the value
# of #timeout (whole seconds), go2rtc adds 000000.
RECORDING = "recording"
# Both start at the picture before the position (a complete one).
RECORDING_INPUT = "-re -ss {timeout}us -noaccurate_seek -i {input}"


def recording_sources(url, start):
    """Picture and sound on their own: many files contain the picture of some
    seconds and then their sound, the sound would come too late"""
    source = f"ffmpeg:{url}#input={RECORDING}#timeout={int(start)}"
    return [f"{source}#video=copy", f"{source}#audio=opus"]


def config_text(cameras, ports=(API_PORT, WEBRTC_PORT, None), ffmpeg=None):
    """go2rtc.yaml, YAML is a superset of JSON"""
    api_port, webrtc_port, rtsp_port = ports
    config = {
        "api": {"listen": f"127.0.0.1:{api_port}", "origin": "*"},
        "rtsp": {"listen": f"127.0.0.1:{rtsp_port}" if rtsp_port else ""},
        "webrtc": {"listen": f":{webrtc_port}"},
        "streams": cameras,
    }
    if ffmpeg:
        config["ffmpeg"] = {"bin": ffmpeg, RECORDING: RECORDING_INPUT}
    return json.dumps(config, indent=2)


def architecture():
    machine = platform.machine().lower()
    if machine not in ARCHITECTURES:
        raise RuntimeError(f"go2rtc is not available for {machine}")
    return ARCHITECTURES[machine]


def _write_binary(data):
    os.makedirs(base_directory(), exist_ok=True)
    path = binary()
    tmp = path + ".tmp"
    with open(tmp, "wb") as file:
        file.write(data)
    os.chmod(tmp, stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP)
    os.replace(tmp, path)
    # old versions
    for name in os.listdir(base_directory()):
        if name.startswith("go2rtc-") and name != os.path.basename(path):
            os.remove(os.path.join(base_directory(), name))


def _write_config(path, text):
    os.makedirs(base_directory(), exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        # it contains the passwords of cameras
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
        file.write(text)


async def install(logger):
    aiohttp = await utils.import_module("aiohttp")

    if await utils.run_blocking(functools.partial(os.path.isfile, binary())):
        return
    url = DOWNLOAD_URL.format(VERSION, architecture())
    logger.info(f"Downloading go2rtc {VERSION}")
    timeout = aiohttp.ClientTimeout(total=600, sock_read=60)
    async with (
        aiohttp.ClientSession(timeout=timeout) as session,
        session.get(url) as resp,
    ):
        resp.raise_for_status()
        data = await resp.read()
    await utils.run_blocking(functools.partial(_write_binary, data))


def _error(status, body):
    text = body.decode(errors="replace").strip()[:MAX_ERROR]
    return text or f"go2rtc answered {status}"


class Go2rtc:
    """the go2rtc of fhempy or an existing one (url)"""

    def __init__(
        self, logger, name="go2rtc", api_port=API_PORT, webrtc_port=WEBRTC_PORT
    ):
        self.logger = logger
        self.name = name
        self.api_port = api_port
        self.webrtc_port = webrtc_port
        self.proc = None
        self.url = ""

    async def start(self, url, cameras):
        await self.stop()
        if url:
            self.url = url.rstrip("/")
            return
        if not cameras:
            self.url = ""
            return
        await install(self.logger)
        text = config_text(cameras, (self.api_port, self.webrtc_port, None))
        await utils.run_blocking(functools.partial(_write_config, config_path(), text))
        await self._run(config_path())

    async def start_empty(self, ffmpeg=None, secrets=""):
        """The cameras are added later, their passwords aren't written into a
        file. ffmpeg: path, it converts sound and gets it with RTSP.
        secrets: YAML which must not be visible in the list of processes, go2rtc
        writes the cameras into its file too."""
        await install(self.logger)
        ports = self.api_port, self.webrtc_port, ffmpeg and self.api_port + 1000
        configs = [config_text({}, ports, ffmpeg)]
        if secrets:
            configs.append(config_path(self.name))
            await utils.run_blocking(
                functools.partial(_write_config, configs[-1], secrets)
            )
        await self._run(*configs)

    async def _run(self, *configs):
        """configs: paths or the text itself"""
        path = child_process.log_path(self.name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.proc = await child_process.start_async(
            [binary(), *(arg for config in configs for arg in ("-config", config))],
            cwd=base_directory(),
            stdin=subprocess.DEVNULL,
            output_log=child_process.OutputLog(path, self.logger),
        )
        self.url = f"http://127.0.0.1:{self.api_port}"  # NOSONAR local only

    def is_running(self):
        return self.proc is not None and self.proc.poll() is None

    async def stop(self):
        proc, self.proc = self.proc, None
        if proc is not None:
            await child_process.stop(proc)

    async def request(self, method, path, seconds=15, **kwargs):
        aiohttp = await utils.import_module("aiohttp")

        if not self.url:
            raise RuntimeError("no camera configured")
        timeout = aiohttp.ClientTimeout(total=seconds)
        async with (
            aiohttp.ClientSession(timeout=timeout) as session,
            session.request(method, self.url + path, **kwargs) as resp,
        ):
            body = await resp.read()
            return resp.status, resp.headers.get("Content-Type", ""), body

    async def streams(self):
        try:
            status, _, body = await self.request("GET", "/api/streams")
        except (RuntimeError, OSError, asyncio.TimeoutError):
            return []
        if status != 200:
            return []
        try:
            return sorted(json.loads(body))
        except (ValueError, TypeError):
            return []

    async def is_ready(self):
        try:
            status, _, _ = await self.request("GET", "/api/streams")
        except (OSError, asyncio.TimeoutError):
            if not self.is_running():
                raise Go2rtcError("go2rtc doesn't start, see its log") from None
            return False
        return status == 200

    async def _stream_infos(self):
        status, _, body = await self.request("GET", "/api/streams")
        return json.loads(body) if status == 200 else {}

    async def is_used(self):
        """Does somebody watch a camera?"""
        try:
            infos = await self._stream_infos()
        except (RuntimeError, OSError, ValueError, asyncio.TimeoutError):
            return False
        return any(info.get("consumers") for info in infos.values())

    async def can_talk(self, stream):
        """Has the camera a speaker? Known when it is connected"""
        try:
            infos = await self._stream_infos()
        except (RuntimeError, OSError, ValueError, asyncio.TimeoutError):
            return False
        return any(
            media.startswith("audio, sendonly")
            for producer in infos.get(stream, {}).get("producers") or ()
            for media in producer.get("medias") or ()
        )

    async def add(self, stream, sources):
        """A new camera or a new address of a known one"""
        params = [("name", stream), *(("src", source) for source in sources)]
        status, _, body = await self.request("PUT", "/api/streams", params=params)
        # it was added, but there is no file it could be written to
        if status != 200 and b"config file disabled" not in body:
            raise Go2rtcError(_error(status, body))

    async def webrtc(self, stream, offer):
        """SDP offer of the browser -> SDP answer of go2rtc"""
        status, _, body = await self.request(
            "POST",
            f"/api/webrtc?src={stream}",
            seconds=WEBRTC_TIMEOUT,
            data=offer.encode(),
            headers={"Content-Type": "application/sdp"},
        )
        if status not in (200, 201):
            raise Go2rtcError(_error(status, body))
        return body.decode()

    async def snapshot(self, stream):
        status, content_type, body = await self.request(
            "GET", f"/api/frame.jpeg?src={stream}", seconds=WEBRTC_TIMEOUT
        )
        if status != 200:
            raise Go2rtcError(_error(status, body))
        if not body:
            raise Go2rtcError("The camera didn't answer")
        return content_type or "image/jpeg", body
