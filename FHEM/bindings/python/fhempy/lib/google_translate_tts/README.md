# google_translate_tts

Online text to speech with Google Translate, no account needed. The device is a text to speech provider for all fhempy modules: `set <speaker> speak <text>` of Cast speakers (googlecast), Bose SoundTouch and the voice assistant use it.

The text is sent to Google. For speech without cloud define a [piper](../piper/README.md) device. If both exist, the device defined first speaks and the other one steps in if it fails. A speaker can name its device with `attr <speaker> tts_device <name>`.

## Define

```
define google_translate_tts fhempy google_translate_tts
```

When something speaks and there is no text to speech device at all, fhempy defines this device once by itself, so speakers keep working as before. If you delete it, fhempy doesn't define it again.

## Set

- `say <text>`: speaks the text into a sound file, its address is in the reading `audio_url`, the length in `audio_duration`.

## Attributes

- `port`: port of the HTTP server for `set say` and for modules in other fhempy processes, 0 (default): any free port.

## Readings

- `state`: `ready` or the error.
- `audio_url`, `audio_duration`: the last `set say`.
- `last_error`: the last failure of `set say`.
