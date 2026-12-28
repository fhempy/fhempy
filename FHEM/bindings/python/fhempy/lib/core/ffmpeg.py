"""ffmpeg: the one of the system, otherwise fhempy installs one."""

import asyncio
import functools
import glob
import importlib.util
import os
import shutil
import subprocess

from .. import pkg_installer, utils

PACKAGE = "imageio-ffmpeg==0.8.2"
TIMEOUT = 20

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


async def smaller(path, picture, width):
    """JPEG in, JPEG with this width out, never larger"""
    try:
        return await utils.run_blocking(functools.partial(_scale, path, picture, width))
    except subprocess.TimeoutExpired:
        raise FfmpegError("ffmpeg takes too long") from None
