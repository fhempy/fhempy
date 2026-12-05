# Bose SoundTouch

Bose switched off the cloud of the SoundTouch speakers in May 2026. Since then presets,
TuneIn radio and the internet radio of the speakers don't work anymore. This module makes
them usable again: fhempy answers the requests of the speakers instead of the Bose cloud.
Everything stays in your home network.

No USB stick, no app and no technical knowledge needed:

1. Open **+ Install modules** or the autodiscovery in FHEMWEB: every SoundTouch speaker in
   your network shows up. Click *Set up*.
2. fhempy saves the presets of the speaker and switches it over to fhempy. The speaker
   restarts once (about one minute), the reading `cloud_setup` shows the progress and ends
   with `done`.
3. That's it. The preset buttons on the speaker and on the remote, the radio stations and
   multiroom work again.

Like the community projects [AfterTouch](https://github.com/gesellix/Bose-SoundTouch) and
[soundcork](https://github.com/deborahgu/soundcork), on which this module is based.

## Define

```
define soundtouch_kitchen fhempy bose_soundtouch <deviceID|IP>
```

Autodiscovery defines the speaker with its device ID, fhempy finds it again if its IP
address changes. An IP address or host name works as well.

## Commands

| Command | |
|---|---|
| `on`, `off` | switch on (last source) or to standby |
| `play`, `pause`, `playpause`, `stop`, `next`, `previous` | |
| `volume 0..100`, `volumeUp`, `volumeDown`, `mute on\|off\|toggle` | |
| `preset 1..6` | plays a preset, like the buttons on the speaker |
| `play_radio <station>` | internet radio: a station name, searched on [radio-browser.info](https://www.radio-browser.info) (`set soundtouch_kitchen play_radio Radio Wien`), a stream URL or a TuneIn id like `s24896` |
| `save_preset 1..6` | stores what is playing now as preset, e.g. after `play_radio` |
| `remove_preset 1..6` | |
| `source aux\|bluetooth` | AUX or Bluetooth (soundbars also `tv`, `hdmi`) |
| `shuffle on\|off`, `repeat off\|one\|all` | |
| `bass` | only on speakers with bass setting |
| `zone_add <speakers>` | multiroom: the other speakers play the same as this one |
| `zone_remove <speakers>`, `zone_off` | end multiroom for some or all speakers |
| `notify <url> [volume]` | plays a short mp3 over the music, e.g. a door bell (SoundTouch 10/20/30 series III) |
| `local_cloud_setup` | switch the speaker over to fhempy again, normally not needed |

## Readings

`state` (playing, paused, stopped, standby, offline), `power`, `playStatus`, `source`,
`station`, `track`, `artist`, `album`, `cover`, `volume`, `mute`, `bass`, `preset1` ..
`preset6`, `zone` (none, master, member), `zoneMembers`, `name`, `model`, `firmware`, `ip`,
`deviceID`, `account`, `cloud` (fhempy, bose, other), `cloud_setup`.

## Attributes

- `local_cloud` on (default) / off: with `off` the speaker gets the Bose addresses back.
- `cloud_port`: port of the local SoundTouch cloud in fhempy, default 18090. All speakers
  use the same port. If you change it, the speakers are switched over again.

## How it works

A SoundTouch speaker asks four Bose servers: its account with presets and recently played
stations, the internet radio service (TuneIn and own stations), software updates and
statistics. fhempy runs a small web server (port 18090) which answers these requests. The
speaker is switched over through its diagnostic console on port 17000, which every
SoundTouch has, so no USB stick and no root access is needed. The account data is stored in
`.fhempy/bose_soundtouch/` of the FHEM directory, the presets of every speaker separately.

- **Presets** are kept: fhempy reads them before the switch and gives them back to the
  speaker after the restart.
- **TuneIn** stations (also old presets) are played via the public TuneIn directory.
- **Own stations** (`play_radio` with a name or URL) are played through fhempy, store them
  with `save_preset` on a preset button.
- **Spotify Connect, AirPlay, Bluetooth and AUX** never needed the Bose cloud and keep
  working as before.
- A speaker without account (e.g. after a factory reset) gets one automatically.
- If fhempy gets a new IP address, the speakers are switched over to the new address
  automatically.

fhempy has to run while you use the speakers, like the Bose cloud before.

## Troubleshooting

- `cloud_setup` shows `failed: console port 17000 ... not reachable`: some rare firmware
  versions have no diagnostic console. Then the speaker can only be switched over with a
  USB stick, see the [AfterTouch migration guide](https://gesellix.github.io/Bose-SoundTouch/docs/guides/MIGRATION-GUIDE/).
- `cloud_setup` shows `port 18090 is in use`: another program uses the port, set another
  one with `attr <name> cloud_port 18091` on all speakers.
- A firewall on the fhempy computer has to allow incoming connections on the port.

Tested with the mocked API, not yet with real speakers.
