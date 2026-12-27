# Bose SoundTouch

Bose switched off the cloud of the SoundTouch speakers in May 2026. Since then presets,
TuneIn radio and the internet radio of the speakers don't work anymore. This module makes
them usable again: fhempy answers the requests of the speakers instead of the Bose cloud.
Everything stays in your home network.

No USB stick, no app and no technical knowledge needed:

1. Open **+ Install modules** or the autodiscovery in FHEMWEB: every SoundTouch speaker in
   your network shows up. Click *Set up*.
2. fhempy saves the presets of the speaker and switches it over to fhempy. The speaker
   restarts once (about one minute). Autodiscovery, the doctor and the device page show the
   steps live, the reading `cloud_setup` ends with `done`.
3. That's it. The preset buttons on the speaker and on the remote, the radio stations and
   multiroom work again.

Like the community projects [AfterTouch](https://github.com/gesellix/Bose-SoundTouch) and
[soundcork](https://github.com/deborahgu/soundcork), on which this module is based.

## Switching over from BOSEST

If speakers are defined with the FHEM module BOSEST, autodiscovery and the
[doctor](../doctor/README.md) offer to switch them over (button *Switch over*). The device is defined again with the same name for this module,
its attributes (room, alias, userReadings, channel_07..20, tts...) and readings are kept. It
stays in its structure, readingsGroup and LightScene, and notifies, DOIFs, FileLogs and
dashboards keep working. The BOSEST main device gets the speaker in its attribute
`ignoreDeviceIDs`, so it doesn't define it again, and is deleted after the last speaker was
switched over. Speakers which BOSEST only finds with `staticIPs` are offered as well.

- Switch over all speakers: BOSEST and bose_soundtouch devices can't form a multiroom group.
- Save the FHEM configuration afterwards (*Save config*). Without it the BOSEST devices are
  back after a restart of FHEM, and the speakers are offered again.
- If a step fails, the page explains what to do and offers *Try again* and *Back to BOSEST*.
- Back to BOSEST at any time: `set <name> back_to_bosest` gives the speaker the Bose
  addresses back and defines the device for BOSEST again, with the same name and attributes.
  The BOSEST main device comes back as well if it was deleted. If the speaker can't be
  reached, it keeps the addresses of fhempy.

## AfterTouch, soundcork and others

If a speaker uses another replacement of the Bose cloud (e.g. AfterTouch or soundcork),
fhempy doesn't take it over on its own. The reading `cloud_setup` shows `waiting: ...`,
`other_cloud` names the software, and the device page explains the steps:

1. Button "Switch to fhempy now" (same as `set <name> local_cloud_setup`). For AfterTouch
   fhempy first lets AfterTouch undo its changes on the speaker (*Revert to Defaults*:
   configuration, DNS or hosts redirect, certificate), otherwise a speaker redirected via DNS
   could not resolve names any more once AfterTouch is stopped. Then the speaker is switched
   over, presets and stations are kept.
2. If AfterTouch can't do that (login, older version, no SSH access to the speaker), the
   speaker is switched over anyway and `cloud_setup` shows `done, but: ...`: press *Revert to
   Defaults* in AfterTouch yourself before removing it.
   soundcork and others may have written `/mnt/nv/OverrideSdkPrivateCfg.xml` on the speaker
   (via the USB stick with `remote_services`), which wins over the addresses of fhempy. While
   the USB stick is plugged in, the button moves that file aside
   (`OverrideSdkPrivateCfg.xml.fhempy-backup`). Without it the speaker uses the other server
   again after the restart and `cloud_setup` asks to plug in the USB stick and try again.
3. When no speaker uses AfterTouch any more, stop and remove it (e.g.
   `docker stop soundtouch-service && docker rm soundtouch-service`). fhempy uses its own port
   (18090, attribute `cloud_port`), AfterTouch 8000, so both can run side by side until then.

If AfterTouch is installed on the speaker itself, remove it there first, it would undo the
switch over.

## Define

```
define soundtouch_kitchen fhempy bose_soundtouch <deviceID|IP>
```

Autodiscovery defines the speaker with its device ID, fhempy finds it again if its IP
address changes. An IP address or host name works as well.

## Commands

The commands, readings and attributes are the same as in the FHEM module BOSEST, so existing
notifies, DOIFs and dashboards keep working when you switch from BOSEST to this module.

| Command | |
|---|---|
| `on`, `off`, `power` | switch on (last source), to standby, or like the power button |
| `play`, `pause`, `playPause`, `stop`, `nextTrack`, `prevTrack` | |
| `volume 0..100` | also relative: `volume +5`, `volume -5` |
| `mute on\|off\|toggle` | |
| `bass 1..10` | only on speakers with bass setting, soundbars -4..4 |
| `treble -4..4`, `dialog on\|off\|toggle` | only on soundbars (e.g. SoundTouch 300) |
| `balance -7..7` | only on stereo pairs |
| `channel 1..20` | 1-6 are the presets of the speaker, 7-20 are stored in fhempy (`saveChannel`) |
| `saveChannel 07..20` | stores what is playing now as channel 7-20 (attribute `channel_NN`) |
| `recent <n>` | plays entry n of the recently played list (reading `recent_NN`) |
| `source bluetooth\|bt-discover\|aux\|airplay` | `bt-discover` starts Bluetooth pairing (soundbars also `tv`, `hdmi1`) |
| `origin <value>` | `tv`, `bluetooth`, `aux`: like `source`, anything else runs the attribute `originHandler` |
| `shuffle on\|off`, `repeat all\|one\|off` | |
| `speak "text" [volume\|+x\|-x] [language]` | speaks the text, afterwards the speaker continues with what it played before |
| `speakOff "text" [volume] [language]` | like `speak`, the speaker switches off afterwards |
| `playNotification` | plays a short tone |
| `saveState` | remembers volume, sound settings and what is playing (until fhempy restarts) |
| `restoreState [seconds]` | plays what `saveState` remembered, optional after some seconds |
| `restoreVolAndOff [seconds]` | restores the volume and switches off |
| `reboot` | restarts the speaker |
| `playTrack <name>` | searches a track on the DLNA servers of the speaker and plays it |
| `playEverywhere`, `stopPlayEverywhere` | multiroom: all speakers play the same / end the group |
| `createZone <deviceIDs>`, `addToZone <deviceIDs>`, `removeFromZone <deviceIDs>` | multiroom with some speakers, comma separated device IDs or FHEM names |
| `clock enable\|disable` | clock display, only on speakers with a display |
| `addDLNAServer <name>`, `removeDLNAServer <name>` | DLNA servers in the music library of the speaker |
| `on-for-timer`, `off-for-timer`, `on-till`, `off-till`, `on-till-overnight`, `off-till-overnight`, `intervals`, `toggle` | timers like FHEM's SetExtensions |

Additional commands of fhempy:

| Command | |
|---|---|
| `play_radio <station>` | internet radio: a station name, searched on [radio-browser.info](https://www.radio-browser.info) (`set soundtouch_kitchen play_radio Radio Wien`), a stream URL or a TuneIn id like `s24896` |
| `save_preset 1..6` | stores what is playing now on a preset button of the speaker, e.g. after `play_radio` |
| `remove_preset 1..6` | |
| `notify <url> [volume]` | plays a short mp3, e.g. a door bell, then what played before continues |
| `local_cloud_setup` | switch the speaker over to fhempy again, normally not needed |
| `back_to_bosest` | define the device for the FHEM module BOSEST again (only for speakers switched over from BOSEST) |

Pressing the same preset button twice within one second starts `playEverywhere` (or ends the
group on the master), like with BOSEST.

`speak` downloads the speech from Google and fhempy serves it to the speaker, no
`ttsDirectory` or DLNA server is needed. The speaker plays it as a stream of the local cloud
and then returns to the previous station, volume and bass. The notification API of newer
speakers (`/speaker`) isn't used: it checks its key with a Bose server that is gone.

## Readings

Like BOSEST: `state` (online = standby, playing, paused, stopped, buffering, invalid,
offline), `presence`, `IP`, `deviceName`, `model`, `deviceID`, `softwareVersion`, `source`,
`playStatus`, `stationName`, `stationLocation`, `track`, `trackID`, `artist`, `artistID`,
`album`, `rating`, `description`, `shuffle`, `repeat`, `time`, `timeTotal`, `art`,
`artStatus`, `contentItemItemName`, `contentItemLocation`, `contentItemSource`,
`contentItemSourceAccount`, `contentItemType`, `contentItemIsPresetable`,
`connectionStatusInfo`, `volume`, `mute` (on/off, devices which already had true/false keep it), `bass` (1..10,
soundbars -4..4), `treble`, `dialog`, `balance`, `origin`, `playinfo1`, `playinfo2` (what is
playing as text for `stateFormat`), `channel`, `channel_01` .. `channel_06` (preset names),
`channel_07` .. `channel_20` (names of the stored channels), `recent_01` .. `recent_15`, `zoneMaster`,
`zoneMember_1` .., `connectedDLNAServers`, `supportClockDisplay`, `clockDisplay`.

Additional: `account`, `cloud` (fhempy, bose, other), `cloud_setup`, `other_cloud`.

## Attributes

- `channel_07` .. `channel_20`: channels 7-20 (itemName|type|location|source|sourceAccount),
  best stored with `set saveChannel`. Values copied from BOSEST work as they are.
- `originHandler`: Perl code run by `set origin`, `$DEVICE` and `$ORIGIN` are replaced, e.g.
  `myRadio('$DEVICE','$ORIGIN')`.
- `ttsLanguage` (default: `attr global language`), `ttsVolume` (0..100 or +x/-x, empty = current volume).
- `tts_device`: text to speech device for `speak`, e.g. a [piper](../piper/README.md) device for local speech without cloud. Empty (default): the first one. Without any text to speech device fhempy defines a [google_translate_tts](../google_translate_tts/README.md) device once.
- `ttsSpeakOnError` 0/1: 1 (default) writes a failed `speak` to the log.
- `ttsDirectory`: not needed with fhempy, accepted for BOSEST compatibility.
- `speakChannel`: speaks the name of a channel when it is selected, e.g. `1-6` or `1,3,7-9`
  (BOSEST style `123456` works too).
- `autoZone` on/off: the speaker joins another speaker automatically when both play the same.
- `autoAddDLNAServers` 0/1: a DLNA server on the fhempy computer is always added to the music
  library, with 1 all DLNA servers in the network.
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
