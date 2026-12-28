"""Video streams: Home Assistant converts them itself with PyAV for its own
frontend. Here is only what cameras need for still pictures: a picture of the
stream is made with ffmpeg when somebody asks for it, nothing runs meanwhile.
"""

import asyncio
from enum import IntEnum
import shutil

from yarl import URL

from homeassistant.exceptions import HomeAssistantError

DOMAIN = "stream"
ATTR_SETTINGS = "settings"
CONF_EXTRA_PART_WAIT_TIME = "extra_part_wait_time"
CONF_RTSP_TRANSPORT = "rtsp_transport"
CONF_USE_WALLCLOCK_AS_TIMESTAMPS = "use_wallclock_as_timestamps"
HLS_PROVIDER = "hls"
OUTPUT_FORMATS = [HLS_PROVIDER]
FORMAT_CONTENT_TYPE = {HLS_PROVIDER: "application/vnd.apple.mpegurl"}
RTSP_TRANSPORTS = {
    "tcp": "TCP",
    "udp": "UDP",
    "udp_multicast": "UDP Multicast",
    "http": "HTTP",
}
SOURCE_TIMEOUT = 30
CONNECT_TIMEOUT = 5
IMAGE_TIMEOUT = 15
DEFAULT_PORTS = {"rtsp": 554, "rtsps": 322, "rtmp": 1935}


class Orientation(IntEnum):
    """How a camera is mounted."""

    NO_TRANSFORM = 1
    MIRROR = 2
    ROTATE_180 = 3
    FLIP = 4
    ROTATE_LEFT_AND_FLIP = 5
    ROTATE_LEFT = 6
    ROTATE_RIGHT_AND_FLIP = 7
    ROTATE_RIGHT = 8


class StreamClientError(IntEnum):
    """Why a stream can't be opened."""

    BadRequest = 400
    Unauthorized = 401
    Forbidden = 403
    NotFound = 404
    Other = 4


class StreamOpenClientError(HomeAssistantError):
    """The camera refused the stream."""

    def __init__(self, message, error_code):
        super().__init__(message)
        self.error_code = error_code


async def _is_reachable(source):
    url = URL(source)
    port = url.port or DEFAULT_PORTS.get(url.scheme)
    if not url.host or not port:
        return True
    try:
        async with asyncio.timeout(CONNECT_TIMEOUT):
            _, writer = await asyncio.open_connection(url.host, port)
    except OSError:
        return False
    writer.close()
    return True


async def async_check_stream_client_error(hass, source, pyav_options=None):
    """The login is only checked when a picture is made."""
    if not await _is_reachable(source):
        raise StreamOpenClientError(
            "The camera is not reachable", StreamClientError.Other
        )


def _ffmpeg():
    """The one of the system or of the environment, see ha_host.py"""
    path = shutil.which("ffmpeg")
    if path is None:
        raise HomeAssistantError("Pictures of this camera need ffmpeg")
    return path


class StreamOutput:
    """Player of a stream, there is none."""

    def __init__(self, stream):
        self._stream = stream

    async def part_recv(self, timeout=None):
        """If the stream works, dialogs ask for it."""
        return await _is_reachable(self._stream.source)


class Stream:
    """Address of a stream and its options."""

    def __init__(self, hass, source, options, dynamic_stream_settings):
        self.hass = hass
        self.source = source
        self.dynamic_stream_settings = dynamic_stream_settings
        self.available = True
        self._options = options

    def add_provider(self, fmt, timeout=None):
        return StreamOutput(self)

    def endpoint_url(self, fmt):
        raise HomeAssistantError("fhempy has no web server for streams")

    def set_update_callback(self, update_callback):
        """The state never changes."""

    def update_source(self, new_source):
        self.source = new_source

    async def start(self):
        """Nothing runs in the background."""

    async def stop(self):
        """Nothing runs in the background."""

    async def async_get_image(
        self, width=None, height=None, wait_for_next_keyframe=False
    ):
        """JPEG of the current picture."""
        args = [_ffmpeg(), "-loglevel", "error", "-nostdin"]
        if self.source.startswith(("rtsp://", "rtsps://")):
            args += [
                "-rtsp_transport",
                self._options.get(CONF_RTSP_TRANSPORT) or "tcp",
            ]
        args += ["-i", self.source, "-an", "-frames:v", "1"]
        if width:
            args += ["-vf", f"scale={int(width)}:-2"]
        args += ["-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "4", "pipe:1"]
        process = await asyncio.create_subprocess_exec(
            *args,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            async with asyncio.timeout(IMAGE_TIMEOUT):
                image, error = await process.communicate()
        finally:
            if process.returncode is None:
                process.kill()
        if not image:
            # without the address, it contains the password
            text = error.decode(errors="replace").replace(self.source, "the stream")
            raise HomeAssistantError(text.strip()[-200:] or "The stream has no picture")
        return image


def create_stream(
    hass, stream_source, options, dynamic_stream_settings, stream_label=None
):
    return Stream(hass, stream_source, dict(options), dynamic_stream_settings)


async def async_setup(hass, config):
    return True
