import asyncio
import logging
import uuid

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies


async def create_device(mocker):
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("googlecast")
    from fhempy.lib.googlecast import googlecast as googlecast_module

    device = googlecast_module.googlecast(logging.getLogger(__name__))
    device.hash = {"NAME": "testcast", "FHEMPYTYPE": "googlecast"}
    device._set_conf = {"authcode": {"args": ["code"]}, "pause": {}}
    await device.set_set_config(device._set_conf)
    return device


@pytest.mark.asyncio
async def test_set_without_cast_returns_error(mocker):
    device = await create_device(mocker)
    hash = {"NAME": "testcast", "CASTNAME": "Wohnzimmer"}

    ret = await device.Set(hash, ["testcast", "pause"], {})
    assert "Wohnzimmer not found yet" in ret

    # set list and unknown commands still work without cast
    assert (await device.Set(hash, ["testcast", "?"], {})).startswith("Unknown")
    device.handle_authcode = mocker.AsyncMock()
    device.create_async_task = mocker.MagicMock()
    await device.Set(hash, ["testcast", "authcode", "abc"], {})
    device.handle_authcode.assert_called_once_with("abc")


@pytest.mark.asyncio
async def test_set_not_connected_returns_error(mocker):
    from pychromecast.error import NotConnected

    device = await create_device(mocker)
    device.cast = mocker.MagicMock()
    device.cast.media_controller.pause.side_effect = NotConnected("gone")
    hash = {"NAME": "testcast", "CASTNAME": "Wohnzimmer"}

    ret = await device.Set(hash, ["testcast", "pause"], {})
    assert "Wohnzimmer not connected" in ret


@pytest.mark.asyncio
async def test_failing_reading_update_does_not_block_listener(mocker):
    device = await create_device(mocker)
    status = mocker.MagicMock(status="LOST")
    device.updateConnectionReadings = mocker.AsyncMock(side_effect=Exception("x"))

    # listener runs in pychromecast thread, must survive a failing update and
    # must not keep the lock (a second event would hang the socket thread)
    await asyncio.to_thread(device.new_connection_status, status)
    status.status = "FAILED"
    await asyncio.wait_for(asyncio.to_thread(device.new_connection_status, status), 5)
    assert device.updateConnectionReadings.await_count == 2


@pytest.mark.asyncio
async def test_set_before_define_finished(mocker):
    # FHEM can send a Set while Define still waits for FHEM
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("googlecast")
    from fhempy.lib.googlecast import googlecast as googlecast_module

    device = googlecast_module.googlecast(logging.getLogger(__name__))
    hash = {"NAME": "testcast", "CASTNAME": "Living Room"}

    ret = await device.Set(hash, ["testcast", "pause"], {})
    assert "Living Room not found yet" in ret


@pytest.mark.asyncio
async def test_alarm_plays_sound_with_display_metadata(mocker):
    device = await create_device(mocker)
    device._set_conf = googlecast_conf(device)
    await device.set_set_config(device._set_conf)
    device.cast = mocker.MagicMock()
    device.cast.status.volume_level = 0.3
    device.start_tts_server = mocker.AsyncMock(return_value="http://192.0.2.1:8080")
    device.tts_server = mocker.MagicMock()
    device.tts_server.add.return_value = "/tts/abc.wav"
    tasks = []
    device.create_async_task = lambda coro: tasks.append(coro)
    hash = {"NAME": "testcast"}

    assert (
        await device.Set(hash, ["testcast", "alarm", "Water in the basement"], {})
        is None
    )
    await tasks.pop(0)
    wav = device.tts_server.add.call_args.args[0]
    assert wav[:4] == b"RIFF" and wav[8:12] == b"WAVE"
    assert device.tts_server.add.call_args.args[1] == ".wav"
    args, kwargs = device.cast.play_media.call_args
    assert args == ("http://192.0.2.1:8080/tts/abc.wav", "audio/wav")
    assert kwargs["metadata"]["title"] == "Water in the basement"
    assert kwargs["metadata"]["subtitle"].startswith("Alarm · ")
    assert kwargs["metadata"]["images"] == [
        {"url": "http://192.0.2.1:8080/static/alarm.png"}
    ]
    # volume untouched without volume parameter
    device.cast.set_volume.assert_not_called()


@pytest.mark.asyncio
async def test_alarm_defaults_volume_and_restore(mocker):
    device = await create_device(mocker)
    device._set_conf = googlecast_conf(device)
    await device.set_set_config(device._set_conf)
    device.cast = mocker.MagicMock()
    device.cast.status.volume_level = 0.3
    device.start_tts_server = mocker.AsyncMock(return_value="http://192.0.2.1:8080")
    device.tts_server = mocker.MagicMock()
    device.tts_server.add.return_value = "/tts/abc.wav"
    tasks = []
    device.create_async_task = lambda coro: tasks.append(coro)
    hash = {"NAME": "testcast"}

    await device.Set(hash, ["testcast", "alarm"], {"volume": "80", "duration": "5"})
    await tasks.pop(0)
    assert device.cast.play_media.call_args.kwargs["metadata"]["title"] == "Alarm"
    device.cast.set_volume.assert_called_once_with(0.8)
    # restore task is scheduled, stop restores the old volume right away
    restore = asyncio.ensure_future(tasks.pop(0))
    device._alarm_volume_task = restore
    await device.Set(hash, ["testcast", "stop"], {})
    assert device.cast.set_volume.call_args.args == (0.3,)
    assert restore.cancelled() or restore.done()

    assert "volume must be" in await device.Set(
        hash, ["testcast", "alarm"], {"volume": "120"}
    )
    assert "duration must be" in await device.Set(
        hash, ["testcast", "alarm"], {"duration": "0"}
    )


def googlecast_conf(device):
    conf = dict(device._set_conf)
    conf.update(type(device)(logging.getLogger(__name__))._set_conf)
    return conf


def test_alarm_wav():
    from fhempy.lib.googlecast import alarm

    wav = alarm.make_wav(10)
    assert wav[:4] == b"RIFF" and wav[8:16] == b"WAVEfmt "
    seconds = (len(wav) - 44) / 2 / alarm.SAMPLE_RATE
    assert abs(seconds - 10) <= alarm.cycle_length()
    # out of range durations are clamped
    assert len(alarm.make_wav(10000)) <= 44 + 2 * alarm.SAMPLE_RATE * (
        alarm.MAX_DURATION + 1
    )


def test_alarm_siren_loops_without_click():
    from fhempy.lib.googlecast import alarm

    # whole number of oscillations per sweep: last sample leads into the first
    turns = alarm._phase(alarm.SWEEP_LEN)
    assert abs(turns - round(turns)) < 1e-9
    assert len(alarm._cycle()) == 2 * round(alarm.SWEEP_LEN * alarm.SAMPLE_RATE)
    assert memoryview(alarm._cycle()).cast("h")[0] == 0
    # highest harmonic stays below the Nyquist frequency (no aliasing)
    assert alarm.HIGH_FREQ * alarm.HARMONICS[-1][0] < alarm.SAMPLE_RATE / 2


@pytest.mark.asyncio
async def test_stop_browser_keeps_shared_zeroconf_running(mocker):
    # fhempy shares one zeroconf instance, after delete/defmod of a cast
    # device a new define must still find cast devices
    await create_device(mocker)
    import pychromecast
    from fhempy.lib.core.zeroconf import zeroconf
    from fhempy.lib.googlecast import googlecast as googlecast_module

    zc = zeroconf.get_instance(logging.getLogger(__name__)).get_zeroconf()
    browser = pychromecast.get_chromecasts(
        blocking=False, callback=lambda cast: None, zeroconf_instance=zc
    )
    await asyncio.to_thread(googlecast_module.stop_browser, browser)
    assert not zc.done
    assert zeroconf.get_instance(None).get_zeroconf() is zc


@pytest.mark.asyncio
async def test_closed_shared_zeroconf_is_started_again(mocker):
    from fhempy.lib.core.zeroconf import zeroconf

    instance = zeroconf.get_instance(logging.getLogger(__name__))
    old = instance.get_zeroconf()
    await asyncio.to_thread(old.close)
    new = instance.get_zeroconf()
    assert new is not old
    assert not new.done


def test_cast_name_matches_without_case_and_spaces():
    from fhempy.lib.googlecast.googlecast import same_name

    assert same_name("Living Room TV", "living room tv ")
    assert not same_name("Living Room TV", "Living Room")
    assert not same_name(None, "Living Room")


@pytest.mark.asyncio
async def test_speak_uses_core_tts(mocker):
    from fhempy.lib.core import tts

    device = await create_device(mocker)
    device._set_conf = googlecast_conf(device)
    await device.set_set_config(device._set_conf)
    device.cast = mocker.MagicMock()
    device.start_tts_server = mocker.AsyncMock(return_value="http://192.0.2.1:8080")
    device.tts_server = mocker.MagicMock()
    device.tts_server.add.return_value = "/tts/abc.wav"
    device._attr_speak_lang = "de"
    device._attr_tts_device = "tts"
    speech = tts.Speech(b"RIFFxxxx", tts.WAV, "tts", 1.0)
    synthesize = mocker.patch.object(
        tts, "synthesize", mocker.AsyncMock(return_value=speech)
    )
    tasks = []
    device.create_async_task = lambda coro: tasks.append(coro)
    hash = {"NAME": "testcast"}

    await device.Set(hash, ["testcast", "speak", "Hallo", "Welt"], {})
    await tasks.pop(0)
    assert synthesize.call_args.args == ("Hallo Welt", "de")
    assert synthesize.call_args.kwargs["provider"] == "tts"
    device.tts_server.add.assert_called_once_with(b"RIFFxxxx", ".wav")
    args, kwargs = device.cast.play_media.call_args
    assert args == ("http://192.0.2.1:8080/tts/abc.wav", "audio/wav")
    assert kwargs["metadata"]["title"] == "Hallo Welt"


@pytest.mark.asyncio
async def test_play_leaves_nothing_behind(mocker):
    """every play kept a controller and an open connection"""
    import aiohttp
    from aiohttp import web

    closed = asyncio.Event()

    async def radio(request):
        response = web.StreamResponse(headers={"Content-Type": "audio/mpeg"})
        await response.prepare(request)
        try:
            while True:
                await response.write(b"x" * 1000)
                await asyncio.sleep(0.01)
        except ConnectionError:
            return response
        finally:
            closed.set()

    app = web.Application()
    app.router.add_get("/radio", radio)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    sessions = []
    session_class = aiohttp.ClientSession

    def client_session(*args, **kwargs):
        sessions.append(session_class(*args, **kwargs))
        return sessions[-1]

    mocker.patch.object(aiohttp, "ClientSession", client_session)
    try:
        device = await create_device(mocker)
        device._attr_player = "DefaultMediaRenderer"
        device.cast = mocker.MagicMock()
        url = f"http://127.0.0.1:{port}/radio"
        await device.playDefaultMedia(url)
        device.cast.play_media.assert_called_once_with(url, "audio/mpeg", enqueue=False)
        assert [session.closed for session in sessions] == [True]
        await asyncio.wait_for(closed.wait(), 5)
    finally:
        await runner.cleanup()


@pytest.mark.asyncio
async def test_only_last_controller_stays_registered(mocker):
    device = await create_device(mocker)
    from pychromecast import Chromecast
    from pychromecast.controllers.dashcast import DashCastController
    from pychromecast.controllers.youtube import YouTubeController
    from pychromecast.models import CastInfo

    def cast():
        # not connected, start() is not called
        return Chromecast(
            CastInfo(set(), uuid.uuid4(), "", "TV", "127.0.0.1", 8009, "cast", "")
        )

    def registered():
        handlers = device.cast.socket_client._handlers
        return handlers[website.namespace] | handlers[youtube.namespace]

    device.cast = cast()
    youtube = YouTubeController()
    device.use_controller(youtube)
    for _ in range(3):
        website = DashCastController()
        device.use_controller(website)
    assert registered() == {youtube, website}

    # found again with a new connection
    device.cast = cast()
    website = DashCastController()
    device.use_controller(website)
    assert registered() == {website}
