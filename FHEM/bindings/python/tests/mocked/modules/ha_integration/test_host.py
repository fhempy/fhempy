"""The parts of the kernel which don't need Home Assistant's libraries"""

import asyncio
import datetime
import functools
import importlib.util
import json
import os
import sys
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace

import pytest

KERNEL = Path(__file__).resolve().parents[4] / "fhempy/lib/ha_integration/kernel"


def load(name):
    spec = importlib.util.spec_from_file_location(name, KERNEL / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ha_host = load("ha_host")
lazy_ssl = load("lazy_ssl")


class Channel(ha_host.Channel):
    """on a pipe instead of stdout"""

    def __init__(self, fd):
        self._out = os.fdopen(fd, "wb")
        self._waiting = []
        self.closed = asyncio.Event()


@pytest.mark.asyncio
async def test_messages_of_one_round_are_written_together(mocker):
    read, write = os.pipe()
    channel = Channel(write)
    flush = mocker.spy(channel, "flush")
    for number in range(3):
        channel.send({"id": number})
    await asyncio.sleep(0.01)
    assert flush.call_count == 1
    lines = os.read(read, 1000).splitlines()
    assert [json.loads(line)["id"] for line in lines] == [0, 1, 2]
    channel.send({"id": 3})
    channel.flush()
    assert json.loads(os.read(read, 1000)) == {"id": 3}
    # fhempy is gone
    os.close(read)
    channel.send({"id": 4})
    await asyncio.sleep(0.01)
    assert channel.closed.is_set()


def test_values_of_home_assistant_become_json():
    color = namedtuple("color", "r g b")(255, 1, 2)
    message = {
        "color": color,
        "time": datetime.datetime(2026, 12, 29, tzinfo=datetime.UTC),
        "modes": {"b", "a"},
        "big": 1 << 70,
        "text": "Küche",
        3: SimpleNamespace(as_dict=lambda: {"x": 1.5}),
    }
    expected = {
        "color": [255, 1, 2],
        "time": "2026-12-29T00:00:00+00:00",
        "modes": ["a", "b"],
        "big": 1 << 70,
        "text": "Küche",
        "3": {"x": 1.5},
    }
    assert json.loads(ha_host.json_line(message)) == expected
    del message["big"], expected["big"]
    assert json.loads(ha_host.json_line(message)) == expected


def new_host(flow=None):
    sent = []
    hass = SimpleNamespace(config_entries=SimpleNamespace(flow=flow))
    channel = SimpleNamespace(send=sent.append)
    return ha_host.Host(hass, "wled", channel, "de"), sent


def test_attributes_are_only_sent_when_they_changed():
    host, sent = new_host()
    attributes = {"unit_of_measurement": "W"}

    def state(value, attributes):
        host._send_state(
            SimpleNamespace(entity_id="sensor.a", state=value, attributes=attributes)
        )
        return sent.pop()

    assert state("1", attributes)["attributes"] == attributes
    assert "attributes" not in state("2", attributes)
    assert state("3", {"unit_of_measurement": "kW"})["attributes"]
    # fhempy may have a new object for it
    host._send_entity({"entity_id": "sensor.a"})
    assert "attributes" in state("3", attributes)


def test_login_required_is_an_event():
    flows = []
    flow = SimpleNamespace(async_progress_by_handler=lambda domain: flows)
    host, sent = new_host(flow)
    host._send_reauth()
    assert sent.pop()["flows"] == []
    flows.append({"flow_id": "1", "context": {"source": "reauth"}})
    flows.append({"flow_id": "2", "context": {"source": "zeroconf"}})
    host._on_flow("added", "1")
    assert sent == [{"integration": "wled", "event": "reauth", "flows": ["1"]}]
    host._on_flow("added", "2")
    assert len(sent) == 1
    flows.clear()
    host._on_flow("removed", "1")
    assert sent[-1]["flows"] == []


def test_page_shows_why_an_entry_failed():
    host, sent = new_host()

    def entry(entry_id, state, reason=None):
        return SimpleNamespace(
            entry_id=entry_id,
            title="Moon",
            state=SimpleNamespace(value=state),
            reason=reason,
            supports_options=False,
        )

    entries = [
        entry("1", "setup_error"),
        entry("2", "setup_error"),
        entry("3", "setup_retry", "timeout"),
        entry("4", "loaded"),
    ]
    host.hass.config_entries.async_entries = lambda domain: entries
    host.hass.config_entries.failures = {"1": "No module named 'astral'"}
    host.send_entries()
    reasons = [e["reason"] for e in sent.pop()["entries"]]
    assert reasons == [
        "No module named 'astral'",
        "error in the integration, see the log file",
        "timeout",
        None,
    ]


def test_ssl_contexts_are_created_when_they_are_needed(tmp_path, monkeypatch):
    (tmp_path / "helper_ssl.py").write_text(
        "from functools import cache\n"
        "created = []\n"
        "@cache\n"
        "def context(name):\n"
        "    created.append(name)\n"
        "    return object()\n"
        "context('a')\n"
        "context('b')\n"
    )
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.setattr(lazy_ssl, "HELPER", "helper_ssl")
    monkeypatch.setattr(sys, "meta_path", list(sys.meta_path))
    original = functools.cache
    lazy_ssl.install()
    helper = importlib.import_module("helper_ssl")
    assert functools.cache is original
    assert helper.created == []
    assert helper.context("a") is helper.context("a")
    assert helper.created == ["a"]
    del sys.modules["helper_ssl"]
