# piper

Local text to speech with [Piper](https://github.com/OHF-Voice/piper1-gpl): natural voices, no cloud, no account.

Once the device is ready, all fhempy modules which speak use it automatically: `set <speaker> speak <text>` of Cast speakers (googlecast), Bose SoundTouch and the voice assistant. If Piper fails, a [google_translate_tts](../google_translate_tts/README.md) device speaks instead, if there is one.

## Setup

```
define tts fhempy piper
```

That's all. fhempy installs Piper and the device loads the voice of your FHEM language (`attr global language`, about 60 MB), the state shows the progress and says `ready` at the end. Voices of other languages are loaded on first use.

Piper needs a 64 bit system (e.g. Raspberry Pi OS 64 bit on a Pi 3, 4 or 5, or a PC). On 32 bit systems the device says that it needs a 64 bit system; use google_translate_tts there. A short sentence takes less than a second on a Pi 4 or 5.

## Attributes

- `voice`: the voice, e.g. `de_DE-kerstin-low`. Several voices separated by comma: the one in the language of the text is used. Empty (default): the best voice of each language (German: thorsten, English: lessac). On systems with less than 1.5 GB memory the smaller "low" voices are the default. All voices: [piper-voices](https://huggingface.co/rhasspy/piper-voices/tree/v1.0.0).
- `speed`: speaking speed from 0.5 (slow) to 2.0 (fast), default 1.0.
- `port`: port of the HTTP server the speakers fetch the speech from, default 0 (any free port).

## Set

- `say <text>`: speaks the text into a sound file, the reading `audio_url` has its address (for anything which plays URLs).
- `restart`: loads the voice again, e.g. after an error.
- `clear_cache`: deletes the stored speech of recent texts (repeated texts are stored and are ready at once).

## Get

- `voices`: voices which can be used, installed ones are marked.

## Readings

- `state`: progress of the installation, `ready`, or the error
- `piper_version`, `voices_installed`, `mp3` (yes: MP3 for speakers which don't play WAV)
- `last_duration_ms`: time of the last speech in milliseconds
- `audio_url`, `audio_duration`: result of `set say`

## For module developers

Modules speak through `core/tts.py` and don't need to know the engine:

```python
from ..core import tts

speech = await tts.synthesize(text, hash=self.hash)  # lang default: attr global language
url = await tts.serve(speech, host=speaker_ip)       # URL the speaker can fetch
```

Other engines can be added as modules of their own, they register with `tts.register()`. Voices and the cache are stored in `.fhempy/piper`, the voice is freed after 30 minutes without speech. Piper (piper-tts) is GPL licensed, fhempy installs it from PyPI on your system, it is not part of fhempy.
