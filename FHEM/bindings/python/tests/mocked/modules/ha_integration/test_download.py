"""Downloads must not block the event loop, a busy SD card takes long"""

import hashlib
import threading

import pytest

from fhempy.lib.ha_integration import download
from fhempy.lib.ha_integration.download import InstallError

CHUNKS = [b"a" * 1000, b"b" * 1000]


class Session:
    """Session and answer in one"""

    def get(self, url):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    def raise_for_status(self):
        pass

    @property
    def content(self):
        return self

    async def iter_chunked(self, size):
        for chunk in CHUNKS:
            yield chunk


@pytest.fixture
def used(monkeypatch):
    """[(what was done with the file, thread)]"""
    calls = []

    class File:
        def __init__(self, *args):
            calls.append(("open", threading.current_thread()))
            self.file = open(*args)

        def write(self, data):
            calls.append(("write", threading.current_thread()))
            return self.file.write(data)

        def close(self):
            calls.append(("close", threading.current_thread()))
            self.file.close()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.close()

    monkeypatch.setattr(download, "open", File, raising=False)
    return calls


def check(used, expected):
    assert [what for what, _ in used] == expected
    assert threading.current_thread() not in [thread for _, thread in used]


@pytest.mark.asyncio
async def test_file_is_never_used_in_the_event_loop(used, tmp_path):
    path = tmp_path / "file"
    digest = await download.download(Session(), "http://x", path)
    data = b"".join(CHUNKS)
    assert path.read_bytes() == data
    assert digest == hashlib.sha256(data).hexdigest()
    check(used, ["open", "write", "write", "close"])


@pytest.mark.asyncio
async def test_too_big_file_is_closed(used, tmp_path):
    with pytest.raises(InstallError):
        await download.download(Session(), "http://x", tmp_path / "file", 1500)
    check(used, ["open", "write", "close"])
