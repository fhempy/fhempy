"""Voices, speech and cache of the module piper.

Piper (piper-tts, installed from the manifest like every requirement) runs in
fhempy's thread pool, the loaded voice stays in memory for the next text and
is freed after some idle time. Files live in .fhempy/piper:
  voices/  downloaded voices
  cache/   recently spoken texts, a repeated announcement is ready at once
"""

import asyncio
import functools
import gc
import hashlib
import json
import logging
import os
import time
import wave
from pathlib import Path

import aiofiles

from .. import utils
from . import voices

logger = logging.getLogger(__name__)

DOWNLOAD_TIMEOUT = 900
# the voice is freed after this idle time (s)
IDLE_UNLOAD = 1800
CACHE_FILES = 100
MP3_BITRATE = 64


class PiperError(Exception):
    pass


def base_dir():
    return Path(os.getcwd()) / ".fhempy" / "piper"


def cache_key(voice, length_scale, content_type, text):
    raw = json.dumps([voice, round(length_scale, 3), content_type, text])
    return hashlib.sha256(raw.encode()).hexdigest()


def piper_version():
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("piper-tts")
    except PackageNotFoundError:
        return ""


def mp3_available():
    try:
        import lameenc  # noqa: F401
    except ImportError:
        return False
    return True


def load_voice(model):
    """blocking: loads a Piper voice"""
    try:
        from piper_tts import PiperVoice
    except ImportError:  # piper-tts < 1.4
        from piper import PiperVoice
    return PiperVoice.load(str(model))


def synthesize_wav(voice, text, length_scale, path):
    """blocking: speech as WAV file"""
    try:
        from piper_tts import SynthesisConfig
    except ImportError:  # piper-tts < 1.4
        from piper import SynthesisConfig
    config = SynthesisConfig(length_scale=length_scale)
    with wave.open(str(path), "wb") as wav:
        voice.synthesize_wav(text, wav, config)


def wav_to_mp3(path, out):
    """blocking: WAV file to MP3 file"""
    import lameenc

    with wave.open(str(path), "rb") as wav:
        encoder = lameenc.Encoder()
        encoder.set_bit_rate(MP3_BITRATE)
        encoder.set_in_sample_rate(wav.getframerate())
        encoder.set_channels(wav.getnchannels())
        encoder.set_quality(2)
        data = encoder.encode(wav.readframes(wav.getnframes())) + encoder.flush()
    Path(out).write_bytes(data)


class Engine:
    def __init__(self, directory=None):
        self.dir = Path(directory) if directory else base_dir()
        self.version = ""
        self.mp3 = False
        self._voice = None
        self._model = None
        self._lock = asyncio.Lock()
        self._download_locks = {}
        self._last_used = 0.0
        self._idle_task = None

    @property
    def voices_dir(self):
        return self.dir / "voices"

    @property
    def cache_dir(self):
        return self.dir / "cache"

    # --- voices -----------------------------------------------------------------

    def voice_path(self, name):
        return self.voices_dir / (name + ".onnx")

    def installed_voices(self):
        if not self.voices_dir.is_dir():
            return []
        return sorted(
            p.name[: -len(".onnx")]
            for p in self.voices_dir.glob("*.onnx")
            if voices.valid(p.name[: -len(".onnx")])
            and p.with_name(p.name + ".json").is_file()
        )

    async def ensure_voice(self, name, session, progress=None):
        """downloads the voice if it isn't there yet, returns the model path"""
        if not voices.valid(name):
            raise PiperError(f"unknown voice {name}")
        path = self.voice_path(name)
        lock = self._download_locks.setdefault(name, asyncio.Lock())
        async with lock:
            if path.is_file() and path.with_name(path.name + ".json").is_file():
                return path
            if progress:
                await progress("downloading", name)
            await utils.run_blocking(
                functools.partial(self.voices_dir.mkdir, parents=True, exist_ok=True)
            )
            # settings first: a model without its settings isn't used
            for suffix in (".onnx.json", ".onnx"):
                target = self.voices_dir / (name + suffix)
                await self._download(session, voices.url(name, suffix), target)
            return path

    async def _download(self, session, url, target):
        tmp = target.with_name(target.name + ".part")
        try:
            async with asyncio.timeout(DOWNLOAD_TIMEOUT):
                async with session.get(url) as res:
                    if res.status != 200:
                        raise PiperError(
                            f"download of {target.name} failed: HTTP {res.status}"
                        )
                    async with aiofiles.open(tmp, "wb") as file:
                        async for chunk in res.content.iter_chunked(256 * 1024):
                            await file.write(chunk)
            await utils.run_blocking(functools.partial(os.replace, tmp, target))
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise

    def delete_voice(self, name):
        for suffix in (".onnx", ".onnx.json"):
            (self.voices_dir / (name + suffix)).unlink(missing_ok=True)

    # --- speech -----------------------------------------------------------------

    async def load(self, model):
        """loads the voice (once), returns it"""
        model = str(model)
        if self._model != model or self._voice is None:
            self._voice = None
            self._voice = await utils.run_blocking(functools.partial(load_voice, model))
            self._model = model
            if not self.version:
                self.version = await utils.run_blocking(functools.partial(piper_version))
                self.mp3 = await utils.run_blocking(functools.partial(mp3_available))
        self._last_used = time.monotonic()
        if self._idle_task is None or self._idle_task.done():
            self._idle_task = asyncio.create_task(self._unload_when_idle())
        return self._voice

    @property
    def loaded(self):
        return self._voice is not None

    def unload(self):
        self._voice = None
        self._model = None
        gc.collect()

    async def stop(self):
        task, self._idle_task = self._idle_task, None
        if task is not None and task is not asyncio.current_task():
            task.cancel()
        self.unload()

    async def _unload_when_idle(self):
        while self._voice is not None:
            await asyncio.sleep(60)
            if time.monotonic() - self._last_used > IDLE_UNLOAD and not self._lock.locked():
                logger.debug("Piper idle, voice freed")
                await utils.run_blocking(functools.partial(self.unload))
                return

    async def synthesize(self, model, text, length_scale=1.0, content_type="audio/wav"):
        """returns (bytes, content type, cached)"""
        name = Path(model).name[: -len(".onnx")]
        key = cache_key(name, length_scale, content_type, text)
        cached = await utils.run_blocking(functools.partial(self._cached, key))
        if cached is not None:
            return cached[0], cached[1], True
        async with self._lock:
            voice = await self.load(model)
            await utils.run_blocking(
                functools.partial(self.cache_dir.mkdir, parents=True, exist_ok=True)
            )
            wav = self.cache_dir / f"{key}.wav.part"
            try:
                await utils.run_blocking(
                    functools.partial(synthesize_wav, voice, text, length_scale, wav)
                )
                got = "audio/wav"
                part = wav
                if content_type == "audio/mpeg" and self.mp3:
                    part = self.cache_dir / f"{key}.mp3.part"
                    await utils.run_blocking(functools.partial(wav_to_mp3, wav, part))
                    got = "audio/mpeg"
                data = await utils.run_blocking(
                    functools.partial(self._store, key, part, got)
                )
            except Exception as exc:
                raise PiperError(f"{type(exc).__name__}: {exc}") from exc
            finally:
                self._last_used = time.monotonic()
                await utils.run_blocking(functools.partial(self._remove_parts, key))
            return data, got, False

    def _remove_parts(self, key):
        for path in self.cache_dir.glob(key + ".*.part"):
            path.unlink(missing_ok=True)

    def _cached(self, key):
        for content_type, suffix in (("audio/wav", ".wav"), ("audio/mpeg", ".mp3")):
            path = self.cache_dir / (key + suffix)
            if path.is_file():
                os.utime(path)
                return path.read_bytes(), content_type
        return None

    def _store(self, key, part, content_type):
        suffix = ".mp3" if content_type == "audio/mpeg" else ".wav"
        target = self.cache_dir / (key + suffix)
        os.replace(part, target)
        data = target.read_bytes()
        files = sorted(self.cache_dir.glob("*.*"), key=lambda p: p.stat().st_mtime)
        for old in files[:-CACHE_FILES]:
            old.unlink(missing_ok=True)
        return data

    def clear_cache(self):
        if self.cache_dir.is_dir():
            for path in self.cache_dir.iterdir():
                path.unlink(missing_ok=True)
