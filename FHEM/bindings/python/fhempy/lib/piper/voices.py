"""Voices of Piper (https://huggingface.co/rhasspy/piper-voices).

A voice is named <language>_<COUNTRY>-<speaker>-<quality>, e.g.
de_DE-thorsten-medium. Its files are <name>.onnx (the model, 20-110 MB)
and <name>.onnx.json (its settings).
"""

import re

from yarl import URL

VOICES_HOST = "huggingface.co"
VOICES_PATH = "/rhasspy/piper-voices/resolve/v1.0.0/"
NAME_RE = re.compile(
    r"^([a-z]{2,3})_([A-Z]{2})-(\w+)-(x_low|low|medium|high)$", re.ASCII
)

# voices offered in the dropdown, the first one of a language is its default
VOICES = {
    "de": [
        "de_DE-thorsten-medium",
        "de_DE-thorsten-high",
        "de_DE-thorsten-low",
        "de_DE-thorsten_emotional-medium",
        "de_DE-kerstin-low",
        "de_DE-ramona-low",
        "de_DE-eva_k-x_low",
        "de_DE-karlsson-low",
        "de_DE-pavoque-low",
        "de_DE-mls-medium",
    ],
    "en": [
        "en_US-lessac-medium",
        "en_US-lessac-high",
        "en_US-lessac-low",
        "en_US-amy-medium",
        "en_US-ryan-medium",
        "en_US-ryan-high",
        "en_GB-alba-medium",
        "en_GB-northern_english_male-medium",
    ],
    "fr": ["fr_FR-siwis-medium", "fr_FR-siwis-low", "fr_FR-mls-medium"],
    "it": ["it_IT-paola-medium"],
    "nl": ["nl_BE-nathalie-medium", "nl_BE-nathalie-x_low"],
    "es": ["es_ES-davefx-medium"],
}

# smaller voices for systems with little memory (< 1.5 GB)
SMALL_DEFAULTS = {
    "de": "de_DE-thorsten-low",
    "en": "en_US-lessac-low",
    "fr": "fr_FR-siwis-low",
    "nl": "nl_BE-nathalie-x_low",
}
SMALL_MEMORY = 1536 * 1024 * 1024


def valid(name):
    return bool(NAME_RE.match(str(name or "")))


def language(name):
    """de for de_DE-thorsten-medium"""
    match = NAME_RE.match(str(name or ""))
    return match.group(1) if match else ""


def all_voices():
    return [voice for voices in VOICES.values() for voice in voices]


def default_voice(lang, memory=None):
    """voice for texts in lang, None if Piper has no voice for it here"""
    lang = str(lang or "").lower()[:2]
    if memory is not None and memory < SMALL_MEMORY and lang in SMALL_DEFAULTS:
        return SMALL_DEFAULTS[lang]
    voices = VOICES.get(lang)
    return voices[0] if voices else None


def choose(configured, lang, memory=None):
    """voice for a text in lang. configured: attr voice, one voice or a comma
    separated list (the one in the language of the text is used, otherwise
    the first one)"""
    wanted = [v.strip() for v in str(configured or "").split(",") if valid(v.strip())]
    prefix = str(lang or "").lower()[:2] + "_"
    for voice in wanted:
        if voice.startswith(prefix):
            return voice
    voice = default_voice(lang, memory)
    if voice:
        return voice
    return wanted[0] if wanted else None


def url(name, suffix=".onnx"):
    """download address of a voice file"""
    match = NAME_RE.match(name)
    if not match:
        raise ValueError(f"invalid voice name {name}")
    lang, country, speaker, quality = match.groups()
    path = f"{VOICES_PATH}{lang}/{lang}_{country}/{speaker}/{quality}/{name}{suffix}"
    return str(URL.build(scheme="https", host=VOICES_HOST, path=path))
