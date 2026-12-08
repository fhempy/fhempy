"""Speech to text on this computer with faster-whisper (optional).

Only used with attr speech whisper: the recording never leaves the house.
faster-whisper is installed when the attribute is set, the model (small,
int8) is loaded once and runs in a thread, the event loop never waits.
A Raspberry Pi 5 needs 1-3 seconds for a short sentence.
"""

import asyncio
import functools
import io
import threading

from .. import utils

PACKAGE = "faster-whisper==1.2.1"
DEFAULT_MODEL = "small"

_model = None
_model_name = None
_lock = threading.Lock()


def available():
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return False
    return True


async def install():
    from .. import pkg_installer

    return await pkg_installer.force_update_package(PACKAGE)


def _load(name):
    global _model, _model_name
    with _lock:
        if _model is None or _model_name != name:
            from faster_whisper import WhisperModel

            _model = WhisperModel(name, device="cpu", compute_type="int8")
            _model_name = name
        return _model


def _transcribe(wav, lang, name):
    model = _load(name)
    segments, _ = model.transcribe(
        io.BytesIO(wav),
        language=(lang or "de").lower(),
        beam_size=1,
        vad_filter=True,
    )
    return " ".join(s.text.strip() for s in segments).strip()


async def transcribe(wav, lang, name=DEFAULT_MODEL):
    return await asyncio.wait_for(
        utils.run_blocking_thread(functools.partial(_transcribe, wav, lang, name)),
        120,
    )
