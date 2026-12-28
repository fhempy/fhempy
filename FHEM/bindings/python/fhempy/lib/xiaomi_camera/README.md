# xiaomi_camera

The cameras of the Xiaomi Home app (Mi Home) in FHEM: live video with sound, talking and still pictures.

## Setup

Choose *Xiaomi cameras* in the module installer or define the account:

```
define Xiaomi fhempy xiaomi_camera
```

Open the device and click *Log in with a QR code*. Scan the code with the Xiaomi Home app and confirm. On the phone itself use the link below the code. The login with user name and password works too, Xiaomi may ask for the text of a picture and for a code it sends by e-mail then.

All cameras, video doorbells and pet feeders with a camera appear in FHEM a few seconds later, each as a device of its own. A camera you delete in FHEM doesn't come back by itself, `set Xiaomi create_devices` creates it again. New cameras are found every 6 hours or with `set Xiaomi search_cameras`. You don't need to know the region of your account.

fhempy doesn't store the password, only the token Xiaomi sends after the login (`.fhempy/xiaomi_camera/accounts.json`, readable for fhempy only). It is removed when you delete the device of the account.

## Pictures and live video

* The page of a camera shows the current picture, *Live* starts the video. *Talk* appears if the camera has a speaker. Browsers only allow the microphone on https pages.
* The Fresh UI shows the picture in the room too, the [dashboard](../dashboard/README.md) adds the cameras to its camera page by itself.
* The picture is renewed every 30 seconds, for battery cameras and doorbells every 5 minutes: every connection asks the Xiaomi cloud and wakes the camera. The live video has no such delay.
* `set <camera> save_picture` stores the current picture, the last 20 are kept. The reading `last_picture` is the name of the newest one. The cameras don't report motion to fhempy, but any motion sensor in FHEM can do it:

```
define n_porch notify motion_porch:motion:.on set Porch save_picture
```

## Attributes of a camera

|Attribute|Meaning|
|---------|-------|
|quality|Quality of the video: `hd` (default), `sd`, `auto` or the number the camera uses, `3` is the best one of some new cameras|
|lenses|`2` for cameras with two lenses, each has a picture of its own|

## Good to know

* The video comes straight from the camera, but every connection needs keys of the Xiaomi cloud. So it needs the internet, and the camera must be in the same network as fhempy.
* Not every camera is supported, see the [list of go2rtc](https://github.com/AlexxIT/go2rtc/blob/master/internal/xiaomi/DEVICES.md). Old models are the most likely ones to fail.
* [go2rtc](https://github.com/AlexxIT/go2rtc) is downloaded at the first use and only runs while somebody watches. The browser connects to port 18557 (TCP and UDP) of the computer with fhempy.
* Many cameras send H.265. A browser which can't play it shows no live video, still pictures work nevertheless.
* ffmpeg makes the still pictures, fhempy installs it if the system has none. 32-bit systems need `sudo apt install ffmpeg`.
