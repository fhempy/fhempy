"""ffmpeg: the one of the system, otherwise fhempy installs one."""

import asyncio
import functools
import glob
import importlib.util
import os
import re
import shutil
import subprocess

from .. import pkg_installer, utils

PACKAGE = "imageio-ffmpeg==0.8.2"
TIMEOUT = 20
DURATION_TIMEOUT = 40

_install_lock = asyncio.Lock()


class FfmpegError(RuntimeError):
    """The text is for the user"""


def _find():
    path = shutil.which("ffmpeg")
    if path:
        return path
    importlib.invalidate_caches()
    spec = importlib.util.find_spec("imageio_ffmpeg")
    if spec is None:
        return None
    folder = os.path.join(os.path.dirname(spec.origin), "binaries")
    return next(iter(glob.glob(os.path.join(folder, "ffmpeg-*"))), None)


async def find():
    """The path, installs ffmpeg if there is none"""
    async with _install_lock:
        path = await utils.run_blocking(functools.partial(_find))
        if path is None:
            await pkg_installer.force_update_package(PACKAGE)
            path = await utils.run_blocking(functools.partial(_find))
    if path is None:
        raise FfmpegError(
            "ffmpeg is missing, install it with 'sudo apt install ffmpeg'"
        )
    return path


def _scale(path, picture, width):
    args = [path, "-v", "error", "-i", "-", "-vf", f"scale='min({width},iw)':-2"]
    result = subprocess.run(
        [*args, "-f", "mjpeg", "-q:v", "4", "-"],
        input=picture,
        capture_output=True,
        timeout=TIMEOUT,
        check=False,
    )
    if result.returncode or not result.stdout:
        raise FfmpegError("ffmpeg can't read the picture")
    return result.stdout


def _duration(path, url):
    result = subprocess.run(
        [path, "-hide_banner", "-i", url],
        capture_output=True,
        timeout=DURATION_TIMEOUT,
        check=False,
    )
    # it always fails: there is no output file
    text = result.stderr.decode(errors="replace")
    found = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", text)
    if found is None:
        return None
    hours, minutes, seconds = found.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


async def duration(path, url):
    """Length of a video in seconds, None: unknown"""
    try:
        return await utils.run_blocking(functools.partial(_duration, path, url))
    except (OSError, subprocess.TimeoutExpired):
        return None


async def smaller(path, picture, width):
    """JPEG in, JPEG with this width out, never larger"""
    try:
        return await utils.run_blocking(functools.partial(_scale, path, picture, width))
    except subprocess.TimeoutExpired:
        raise FfmpegError("ffmpeg takes too long") from None
