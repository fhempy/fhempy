"""Downloads for the integrations of Home Assistant."""

import asyncio
import functools
import hashlib

import aiohttp

from .. import utils

TIMEOUT = 1800


class InstallError(Exception):
    """The text is for the user."""


class NotPossible(InstallError):
    """Another try doesn't help. reason: its texts are in ha_integration.js"""

    def __init__(self, text, reason, detail=""):
        super().__init__(text)
        self.reason = reason
        self.detail = detail


def new_session():
    timeout = aiohttp.ClientTimeout(total=TIMEOUT, sock_connect=30, sock_read=60)
    return aiohttp.ClientSession(timeout=timeout, trust_env=True)


async def download(session, url, path, max_size=None):
    """Returns the SHA256 of the file"""
    digest = hashlib.sha256()
    size = 0

    def save(chunk):
        digest.update(chunk)
        f.write(chunk)

    async with session.get(url) as resp:
        resp.raise_for_status()
        f = await utils.run_blocking(functools.partial(open, path, "wb"))
        try:
            async for chunk in resp.content.iter_chunked(1 << 20):
                size += len(chunk)
                if max_size and size > max_size:
                    raise InstallError(f"{url} is too big")
                await utils.run_blocking(functools.partial(save, chunk))
        finally:
            # writes the rest, takes long on a busy SD card
            await utils.run_blocking(functools.partial(f.close))
    return digest.hexdigest()


def failed(what, err):
    """InstallError for an error of the connection"""
    if isinstance(err, asyncio.TimeoutError):
        text = "no answer"
    else:
        text = utils.describe_exception(err)
    return InstallError(f"Download of {what} failed: {text}")
