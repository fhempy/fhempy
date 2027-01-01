# Internet radio

Thousands of radio stations on your speakers, phone or browser: search, favorites, sleep timer, title of the song and a
tile in the dashboard. No account and no API key needed.

![Radio](screenshot.png)

## Set up

```
define Radio fhempy radio
```

That's all: the room **Radio** opens the radio. Tap a station to play it, tap the heart to keep it.

The stations come from [radio-browser.info](https://www.radio-browser.info), a free directory kept by its users. Any
other station can be added with the address of its stream (also `.m3u` and `.pls`).

## Speakers

Speakers which FHEM knows already are found by themselves:

|Speaker|Module|
|-------|------|
|Google Cast (Nest, Chromecast, Android TV)|[googlecast](../googlecast/README.md)|
|Bose SoundTouch|[bose_soundtouch](../bose_soundtouch/README.md)|
|DLNA speakers and TVs|[dlna_dmr](../dlna_dmr/), DLNARenderer|
|Sonos|SONOSPLAYER|
|Music Player Daemon|MPD|
|Everything with the set command `play_media`|e.g. media players of [ha_integration](../ha_integration/README.md)|

Any other device is added with the attribute `own_speakers`, with its command to play a stream:

```
attr Radio own_speakers Garden:play $URL, Office:stream $URL
```

The speaker loads the stream itself from the internet, fhempy only tells it the address. The music goes on even if FHEM
restarts.

**This device** on the page plays the radio in the browser, without any speaker. In Fresh UI the music goes on while you
look at other pages, it ends when the page is closed. If FHEMWEB is opened with https, the browser blocks stations which
are only sent unencrypted, a speaker plays them.

## Set commands

|Command|What it does|
|-------|------------|
|`play <station>`|Plays a favorite, any other station by its name, or a stream address. Without a station: the last one. Optional: `speaker=`, `volume=`, `sleep=`|
|`favorite <name or number>`|Plays a favorite|
|`next`, `prev`|Next or previous favorite|
|`stop`, `on`, `off`, `toggle`|`on` plays the last station|
|`speaker <name>`|Where it plays, several separated by commas. A running station moves along|
|`volume <0-100>`, `volume_up`, `volume_down`|Volume of the speakers|
|`sleep <minutes>`, `sleep off`|Sleep timer|
|`add_favorite [station]`, `remove_favorite <station>`|Without a station: the one that plays|

Speakers are named by their device or alias. An alias with spaces is written without them (`speaker=LivingRoom`):

```
set Radio play Radio Wien speaker=Bath volume=20 sleep=30
set Radio play speaker=LivingRoom,Bath
```

### In the morning in the bathroom

```
defmod bath_radio DOIF ([06:00-09:00] and [bath_motion:"motion"]) (set Radio favorite 1) DOELSEIF ([09:00]) (set Radio off)
defmod alarm_radio at *06:30:00 set Radio play speaker=Bath volume=15 sleep=45
```

`get Radio search <name>` lists stations with their addresses.

## Readings

|Reading|Content|
|-------|-------|
|`state`|`off`, `connecting`, `playing`|
|`station`, `title`, `artist`|What plays. Not every station sends the title|
|`speaker`, `volume`|Where it plays and how loud|
|`favorite`|Number of the favorite that plays, 0 if it is none|
|`sleep_until`|Time the sleep timer ends, or `off`|
|`logo`, `stream`|Addresses of the logo and the stream|
|`error`|Why a station doesn't play|

If somebody stops the speaker or plays something else on it, the radio notices it and goes `off`.

## Attributes

|Attribute|Description|
|---------|-----------|
|`country`|Country whose stations are preferred, e.g. `AT`. Default: the country of your browser|
|`own_speakers`|Other devices which can play a stream, see above|
|`language`|`DE` or `EN`, default is `attr global language`|

## Dashboard

The [dashboard](../dashboard/README.md) shows the radio as a tile with station, title, logo and volume. A tap opens the
favorites and the speakers.
