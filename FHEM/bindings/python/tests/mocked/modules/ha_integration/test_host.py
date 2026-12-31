"""The parts of the kernel which don't need Home Assistant's libraries"""

import asyncio
import datetime
import functools
import importlib.util
import json
import logging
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


@pytest.mark.asyncio
async def test_details_of_an_entry_can_be_changed(mocker):
    flow, options = mocker.AsyncMock(), mocker.AsyncMock()
    # the page was closed during an earlier dialog, a login is still needed
    earlier = [
        {"flow_id": "old", "context": {"source": "reconfigure"}},
        {"flow_id": "login", "context": {"source": "reauth"}},
    ]
    flow.async_progress_by_handler = lambda domain: earlier
    host, _ = new_host(flow)
    host.hass.config_entries.options = options
    abort = mocker.patch.object(host, "do_flow_abort")
    dialog = mocker.patch.object(host, "_dialog")
    await host.do_flow_init("1", "reconfigure")
    flow.async_init.assert_awaited_once_with(
        "wled", context={"source": "reconfigure", "entry_id": "1"}
    )
    abort.assert_awaited_once_with("old")
    dialog.assert_called_once_with(flow.async_init.return_value, ("config",))
    await host.do_flow_init("1")
    options.async_init.assert_awaited_once_with("1")
    dialog.assert_called_with(options.async_init.return_value, ("options",))


@pytest.mark.asyncio
async def test_parts_of_an_account(mocker):
    host, _ = new_host()
    entries = host.hass.config_entries
    part = SimpleNamespace(subentry_id="p1", subentry_type="place", title="Garden")
    entry = SimpleNamespace(
        subentries={"p1": part},
        supported_subentry_types={"place": {"supports_reconfigure": True}, "x": {}},
    )
    texts = {
        ("place", "entry_type"): "Place",
        ("place", "initiate_flow", "user"): "Add",
    }
    host.texts = SimpleNamespace(
        get=lambda _, *path, default: texts.get(path) or default
    )
    assert host._parts(entry) == {
        "parts": [
            {"id": "p1", "title": "Garden", "kind": "Place", "reconfigure": True}
        ],
        "add": [["place", "Add"], ["x", "x"]],
    }
    entries.async_get_entry = lambda entry_id: entry
    entries.subentries = mocker.AsyncMock()
    entries.async_remove_subentry = mocker.Mock()
    entries.async_entries = lambda domain: []
    dialog = mocker.patch.object(host, "_dialog")
    init = entries.subentries.async_init
    await host.do_part_init("1", "place")
    init.assert_awaited_with(("1", "place"), context={"source": "user"})
    await host.do_part_init("1", part_id="p1")
    change = {"source": "reconfigure", "subentry_id": "p1"}
    init.assert_awaited_with(("1", "place"), context=change)
    dialog.assert_called_with(init.return_value, ("config_subentries", "place"))
    assert host._manager(("config_subentries", "place")) is entries.subentries
    entries.async_schedule_reload = mocker.Mock()
    for state in ("loaded", "setup_error"):
        entry.state = SimpleNamespace(value=state)
        host._try_again("1")
    entries.async_schedule_reload.assert_called_once_with("1")
    await host.do_remove("1", "p1")
    entries.async_remove_subentry.assert_called_once_with(entry, "p1")


def test_page_shows_why_an_entry_failed():
    host, sent = new_host()

    def entry(entry_id, state, reason=None):
        return SimpleNamespace(
            entry_id=entry_id,
            title="Moon",
            state=SimpleNamespace(value=state),
            reason=reason,
            supports_options=False,
            supports_reconfigure=True,
            supported_subentry_types={},
            subentries={},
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


@pytest.mark.asyncio
async def test_dialog_shows_what_the_integration_logged(monkeypatch):
    """Its own text is often only "unknown error, check your logs" """
    logger = logging.getLogger("test_step_errors")
    logger.propagate = False
    logger.addHandler(ha_host.StepErrors(logging.ERROR))
    answers = iter(["form", "form", "abort", "create_entry", "ok"])

    async def configure(flow_id, data):
        kind = next(answers)
        if kind != "ok":
            logger.warning("not important")
            try:
                raise ValueError("refused\nby https://a.b/login?token=secret now")
            except ValueError:
                logger.exception("Unexpected exception")
        entry = SimpleNamespace(entry_id="1")
        kind = "form" if kind == "ok" else kind
        return {"type": kind, "flow_id": flow_id, "result": entry}

    def dialog(result, *args):
        errors = {"base": "unknown"} if result["type"] == "form" else None
        return {"type": result["type"], "errors": errors}

    monkeypatch.setitem(sys.modules, "ha_forms", SimpleNamespace(dialog=dialog))
    flow = SimpleNamespace(InvalidData=KeyError, UnknownFlow=LookupError)
    monkeypatch.setitem(sys.modules, "homeassistant", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "homeassistant.data_entry_flow", flow)
    host, _ = new_host(SimpleNamespace(async_configure=configure))
    causes = [(await host.do_flow_step("1")).get("cause") for _ in range(5)]
    cause = "refused by https://a.b/login now"
    # not when it worked, and nothing is left of an earlier step
    assert causes == [cause, cause, cause, None, None]


def test_error_without_an_exception():
    record = logging.makeLogRecord({"msg": "Code %s", "args": (3006,)})
    assert ha_host.error_text(record) == "Code 3006"
    record.exc_info = (TimeoutError, TimeoutError(), None)
    assert ha_host.error_text(record) == "TimeoutError"


@pytest.mark.parametrize(
    "account, home, expected",
    [
        (("AT", None), "DE", ("AT", "43")),
        ((None, "43"), "DE", ("AT", "43")),
        # several countries have this code
        ((None, "1"), "CA", ("CA", "1")),
        ((None, 1), "AT", ("CA", 1)),
        ((None, None), "AT", ("AT", "43")),
        ((None, None), None, (None, None)),
        ((None, "999"), "AT", (None, "999")),
        (("KR", "82"), "AT", ("KR", "82")),
    ],
)
@pytest.mark.asyncio
async def test_roborock_account_without_a_country(monkeypatch, account, home, expected):
    class Client:
        async def _get_iot_login_info(self):
            return SimpleNamespace(country=account[0], country_code=account[1])

    fixes = load("library_fixes")
    web_api = SimpleNamespace(RoborockApiClient=Client)
    monkeypatch.setitem(sys.modules, "roborock", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "roborock.web_api", web_api)
    hass = SimpleNamespace(config=SimpleNamespace(country=home))
    fixes.apply("roborock", hass)
    patched = Client._get_iot_login_info
    # started again
    fixes.apply("roborock", hass)
    assert Client._get_iot_login_info is patched
    info = await Client()._get_iot_login_info()
    assert (info.country, info.country_code) == expected


def test_library_which_changed(monkeypatch, caplog):
    fixes = load("library_fixes")
    fixes.apply("wled", None)
    monkeypatch.setitem(sys.modules, "roborock", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "roborock.web_api", SimpleNamespace())
    fixes.apply("roborock", None)
    assert "roborock was not corrected" in caplog.text
