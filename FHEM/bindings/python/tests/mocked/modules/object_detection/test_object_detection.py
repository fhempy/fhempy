import asyncio
import logging
import threading
import time

import pytest
from tests.utils import mock_fhem

from fhempy.lib.pkg_installer import check_and_install_dependencies


class FakeInterpreter:
    def __init__(self, model_path):
        pass

    def allocate_tensors(self):
        pass

    def get_input_details(self):
        # numpy is installed with the module, not with fhempy
        import numpy as np

        return [{"shape": [1, 300, 300, 3], "dtype": np.uint8, "index": 0}]

    def get_output_details(self):
        return [{"index": 0}, {"index": 1}, {"index": 2}]


class UnreachableStream:
    """cv2.VideoCapture of a stream which can't be reached"""

    reads = 0

    def __init__(self, uri):
        pass

    def set(self, *args):
        return False

    def read(self):
        UnreachableStream.reads += 1
        return (False, None)

    def release(self):
        pass


def stream_threads():
    return [t for t in threading.enumerate() if t.name == "object_detection_stream"]


@pytest.mark.asyncio
async def test_start_twice_and_stop_without_picture(mocker):
    await check_and_install_dependencies("object_detection")
    # ai_edge_litert has no build for every Python version (e.g. 3.15)
    pytest.importorskip("ai_edge_litert")
    pytest.importorskip("cv2")
    from fhempy.lib.object_detection import object_detection as module

    mock_fhem.mock_module(mocker)
    mocker.patch.object(module, "Interpreter", FakeInterpreter)
    mocker.patch.object(module.cv2, "VideoCapture", UnreachableStream)
    mocker.patch.object(module, "NO_FRAME_WAIT", 0.05)
    mocker.patch.object(module.time, "sleep", lambda s: time_sleep(min(s, 0.05)))
    device = module.object_detection(logging.getLogger("test"))
    device.loop = asyncio.get_running_loop()
    hash = {"NAME": "objdet", "FHEMPYTYPE": "object_detection"}
    await device.Define(
        hash, ["objdet", "fhempy", "object_detection", "stream", "rtsp://x"], {}
    )

    try:
        assert await device.set_start(hash, {}) == ""
        assert await device.set_start(hash, {}) == "Detection is already running"
        await asyncio.sleep(0.3)
        assert len(stream_threads()) == 1
        # no busy loop while the stream delivers no picture
        UnreachableStream.reads = 0
        await asyncio.sleep(0.3)
        assert UnreachableStream.reads < 20

        await device.set_stop(hash, {})
        await asyncio.wait_for(device._detection_task, 5)
        await asyncio.sleep(0.2)
        assert stream_threads() == []
        assert mock_fhem.readings["objdet"]["state"] == "stopped"
        # can be started again after the stop
        assert await device.set_start(hash, {}) == ""
        await device.Undefine(hash)

    finally:
        # the detection thread must not outlive the test
        device._stop_detection = True


time_sleep = time.sleep
