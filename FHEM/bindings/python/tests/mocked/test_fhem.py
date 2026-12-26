import asyncio
import json
from unittest.mock import AsyncMock

import pytest
import websockets
from fhempy.lib import fhem, fhem_pythonbinding


@pytest.mark.asyncio
async def test_send_command_name_propagates_cancel(monkeypatch):
    async def hang(*_):
        await asyncio.Event().wait()

    monkeypatch.setattr(fhem, "send_and_wait", hang)
    task = asyncio.create_task(fhem.sendCommandName("dev", "get dev state"))
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_send_command_name_returns_exception_text(monkeypatch):
    async def fail(*_):
        await asyncio.sleep(0)
        raise RuntimeError("boom")

    monkeypatch.setattr(fhem, "send_and_wait", fail)
    assert await fhem.sendCommandName("dev", "get dev state") == "boom"


@pytest.mark.asyncio
async def test_bulk_updates_are_sent_in_one_command(monkeypatch):
    sent = []

    async def send(hash, cmd):
        sent.append(cmd)
        return ""

    monkeypatch.setattr(fhem, "sendCommandHash", send)
    hash = {"NAME": "dev"}

    await fhem.readingsBeginUpdate(hash)
    await fhem.readingsBulkUpdate(hash, "a", 1)
    await fhem.readingsBulkUpdateIfChanged(hash, "b", "it's")
    await fhem.readingsEndUpdate(hash, 1)

    assert sent == [
        "readingsBeginUpdate($defs{'dev'});;"
        "readingsBulkUpdate($defs{'dev'},'a','1');;"
        "readingsBulkUpdateIfChanged($defs{'dev'},'b','it\\'s');;"
        "readingsEndUpdate($defs{'dev'},1);;"
    ]
    assert not fhem.update_locks["dev"].locked()


@pytest.mark.asyncio
async def test_end_update_releases_lock_on_error(monkeypatch):
    async def fail(hash, cmd):
        raise RuntimeError("connection lost")

    monkeypatch.setattr(fhem, "sendCommandHash", fail)
    hash = {"NAME": "dev_error"}

    await fhem.readingsBeginUpdate(hash)
    with pytest.raises(RuntimeError):
        await fhem.readingsEndUpdate(hash, 1)

    assert not fhem.update_locks["dev_error"].locked()


@pytest.mark.asyncio
async def test_missing_end_update_does_not_block_next_update(monkeypatch):
    sent = []

    async def send(hash, cmd):
        sent.append(cmd)
        return ""

    monkeypatch.setattr(fhem, "sendCommandHash", send)
    hash = {"NAME": "dev_no_end"}

    # module raised an exception after readingsBeginUpdate
    await fhem.readingsBeginUpdate(hash)
    await fhem.readingsBulkUpdate(hash, "lost", 1)

    # same task updates again, must not wait 120s for the lock
    await asyncio.wait_for(fhem.readingsBeginUpdate(hash), 1)
    await fhem.readingsBulkUpdate(hash, "a", 1)
    await fhem.readingsEndUpdate(hash, 1)
    await asyncio.wait_for(fhem.readingsSingleUpdate(hash, "state", "ok", 1), 1)

    assert sent == [
        "readingsBeginUpdate($defs{'dev_no_end'});;"
        "readingsBulkUpdate($defs{'dev_no_end'},'a','1');;"
        "readingsEndUpdate($defs{'dev_no_end'},1);;",
        "readingsSingleUpdate($defs{'dev_no_end'},'state','ok',1)",
    ]
    assert not fhem.update_locks["dev_no_end"].locked()


@pytest.mark.asyncio
async def test_missing_end_update_of_finished_task(monkeypatch):
    async def send(hash, cmd):
        return ""

    monkeypatch.setattr(fhem, "sendCommandHash", send)
    hash = {"NAME": "dev_task_end"}

    async def failing_update():
        await fhem.readingsBeginUpdate(hash)
        raise ValueError("bad data")

    with pytest.raises(ValueError):
        await asyncio.create_task(failing_update())

    await asyncio.wait_for(fhem.readingsSingleUpdate(hash, "state", "ok", 1), 1)
    assert not fhem.update_locks["dev_task_end"].locked()


def test_escape_value_for_perl_single_quotes():
    assert fhem.escapeValue("it's a\\b") == "it\\'s a\\\\b"


class FakeWebsocket:
    def __init__(self):
        self.sent = []

    async def send(self, msg):
        self.sent.append(json.loads(msg))


@pytest.mark.asyncio
async def test_send_and_wait_gets_reply_by_await_id(monkeypatch):
    pb = fhem_pythonbinding.fhempy(FakeWebsocket())
    monkeypatch.setattr(fhem, "wsconnection", pb)

    task = asyncio.create_task(fhem.send_and_wait("dev", "1+1"))
    await asyncio.sleep(0)
    await_id = pb.wsconnection.sent[0]["awaitId"]
    reply = {"awaitId": await_id, "error": 0, "result": "2"}
    await pb.handle_message(json.dumps(reply), reply)

    assert (await task)["result"] == "2"
    assert pb._msg_listeners == {}


@pytest.mark.asyncio
async def test_send_and_wait_removes_listener_on_timeout(monkeypatch):
    pb = fhem_pythonbinding.fhempy(FakeWebsocket())
    monkeypatch.setattr(fhem, "wsconnection", pb)

    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(fhem.send_and_wait("dev", "1+1"), 0.01)

    assert pb._msg_listeners == {}


@pytest.mark.asyncio
async def test_command_waits_for_active_function_of_other_device(monkeypatch):
    sent = []

    async def send_and_wait(name, cmd):
        sent.append(name)
        return {"result": ""}

    monkeypatch.setattr(fhem, "send_and_wait", send_and_wait)
    fhem.setFunctionActive({"NAME": "busy"})
    try:
        task = asyncio.create_task(fhem.sendCommandName("other", "cmd"))
        await asyncio.sleep(0.01)
        assert sent == []

        # commands of the device with the active function are sent right away
        await fhem.sendCommandName("busy", "cmd")
        assert sent == ["busy"]
    finally:
        fhem.setFunctionInactive({"NAME": "busy"})

    await asyncio.wait_for(task, 1)
    assert sent == ["busy", "other"]
    assert fhem.function_waiters == []


class ClosedWebsocket:
    async def send(self, msg):
        raise websockets.exceptions.ConnectionClosedOK(None, None)


@pytest.mark.asyncio
async def test_command_returns_at_once_when_connection_is_closed(monkeypatch):
    pb = fhem_pythonbinding.fhempy(ClosedWebsocket())
    monkeypatch.setattr(fhem, "wsconnection", pb)

    # without the fix this waits for the 180s timeout
    ret = await asyncio.wait_for(fhem.sendCommandName("dev", "1+1"), 1)

    assert ret == ""
    assert pb._msg_listeners == {}


@pytest.mark.asyncio
async def test_waiting_commands_fail_when_connection_closes(monkeypatch):
    pb = fhem_pythonbinding.fhempy(FakeWebsocket())
    monkeypatch.setattr(fhem, "wsconnection", pb)
    monkeypatch.setattr(fhem, "function_active", [])

    task = asyncio.create_task(fhem.sendCommandName("dev", "1+1"))
    await asyncio.sleep(0.01)
    assert len(pb._msg_listeners) == 1

    pb.connection_closed()

    assert await asyncio.wait_for(task, 1) == ""
    assert pb._msg_listeners == {}

    # later commands on the old connection aren't sent at all
    assert await asyncio.wait_for(fhem.sendCommandName("dev", "1+1"), 1) == ""
    assert len(pb.wsconnection.sent) == 1


@pytest.mark.asyncio
async def test_connection_close_releases_commands_of_other_devices(monkeypatch):
    pb = fhem_pythonbinding.fhempy(FakeWebsocket())
    monkeypatch.setattr(fhem, "wsconnection", pb)
    monkeypatch.setattr(fhem, "function_active", [])
    fhem.setFunctionActive({"NAME": "busy", "id": 1, "function": "Set"})

    task = asyncio.create_task(fhem.sendCommandName("other", "1+1"))
    await asyncio.sleep(0.01)
    assert not task.done()

    pb.connection_closed()

    assert await asyncio.wait_for(task, 1) == ""


@pytest.mark.asyncio
async def test_other_devices_are_released_when_fhem_stops_waiting(monkeypatch):
    sent = []

    async def send_and_wait(name, cmd):
        sent.append(name)
        return {"result": ""}

    monkeypatch.setattr(fhem, "send_and_wait", send_and_wait)
    monkeypatch.setattr(fhem, "function_active", [])
    slow = {"NAME": "slow", "id": 1, "function": "Set", "timeout": 50}
    fhem.setFunctionActive(slow)

    task = asyncio.create_task(fhem.sendCommandName("other", "cmd"))
    await asyncio.sleep(0.01)
    assert sent == []

    # FHEM gave up waiting for "slow", other devices must not wait any longer
    await asyncio.wait_for(task, 1)
    assert sent == ["other"]
    assert fhem.function_active == []

    # the late reply of the slow function doesn't touch the list anymore
    fhem.setFunctionInactive(slow)
    assert fhem.function_active == []


@pytest.mark.asyncio
async def test_functions_finishing_out_of_order(monkeypatch):
    monkeypatch.setattr(fhem, "function_active", [])
    first = {"NAME": "dev1", "id": 1, "function": "Set"}
    second = {"NAME": "dev2", "id": 2, "function": "Set"}
    fhem.setFunctionActive(first)
    fhem.setFunctionActive(second)

    fhem.setFunctionInactive(first)
    assert [f["NAME"] for f in fhem.function_active] == ["dev2"]

    fhem.setFunctionInactive(second)
    assert fhem.function_active == []


@pytest.mark.asyncio
async def test_error_reply_for_non_function_message_keeps_active_function(
    monkeypatch,
):
    monkeypatch.setattr(fhem, "function_active", [])
    fhem.setFunctionActive({"NAME": "dev1", "id": 1, "function": "Set"})

    # e.g. sendBackError for a failed event, which never was active
    fhem.setFunctionInactive({"NAME": "dev2", "id": 99})
    assert [f["NAME"] for f in fhem.function_active] == ["dev1"]
    fhem.setFunctionInactive({"NAME": "dev1", "id": 1})


@pytest.mark.asyncio
async def test_function_timeout_defaults(monkeypatch):
    # older 10_BindingsIo.pm doesn't send its timeout
    monkeypatch.setattr(fhem, "function_active", [])
    fhem.setFunctionActive({"NAME": "d", "id": 1, "function": "Set"})
    fhem.setFunctionActive({"NAME": "e", "id": 2, "function": "Define"})
    now = asyncio.get_running_loop().time()
    set_entry, define_entry = fhem.function_active
    assert set_entry["timer"].when() - now == pytest.approx(3, abs=0.1)
    assert define_entry["timer"].when() - now == pytest.approx(30, abs=0.1)

    fhem.setFunctionInactive({"NAME": "e", "id": 2})
    fhem.setFunctionInactive({"NAME": "d", "id": 1})
    assert fhem.function_active == []


@pytest.mark.asyncio
async def test_get_device_info_in_one_command(monkeypatch):
    sent = []

    async def send(name, cmd):
        sent.append(cmd)
        # FHEM's JSON encoder might send numbers for numeric attribute values
        return '{"init_done":1,"attr":{"verbose":5,"disable":"0"}}'

    monkeypatch.setattr(fhem, "sendCommandName", send)
    info = await fhem.getDeviceInfo("dev'x", {"verbose": "3", "disable": "0"})

    assert sent == [
        "to_json({init_done=>$init_done,attr=>{"
        "'verbose'=>AttrVal('dev\\'x','verbose','3'),"
        "'disable'=>AttrVal('dev\\'x','disable','0')}})"
    ]
    assert info == {"init_done": 1, "attr": {"verbose": "5", "disable": "0"}}


@pytest.mark.asyncio
async def test_get_device_info_uses_defaults_without_reply(monkeypatch):
    async def send(name, cmd):
        # sendCommandName returns "" on timeout
        return ""

    monkeypatch.setattr(fhem, "sendCommandName", send)
    info = await fhem.getDeviceInfo("dev", {"verbose": "3", "room": ""})

    assert info == {"init_done": 0, "attr": {"verbose": "3", "room": ""}}


def test_perl_string_is_not_interpolated():
    assert fhem.perlString("a'b\\c $x @{[1]}") == "'a\\'b\\\\c $x @{[1]}'"


@pytest.mark.asyncio
async def test_commands_quote_values_as_perl_strings(monkeypatch):
    sent = []

    async def send(name, cmd, hash=None, fields=None):
        sent.append(cmd)

    monkeypatch.setattr(fhem, "sendCommandName", send)
    monkeypatch.setattr(fhem, "operations", False)
    hash = {"NAME": "dev"}

    await fhem.CommandAttr(hash, "dev alias it's $name")
    await fhem.checkIfDeviceExists(hash, "TYPE", "BindingsIo", "IP", "1'2")

    assert sent[0] == "CommandAttr(undef, 'dev alias it\\'s $name')"
    assert "eq '1\\'2'" in sent[1]


@pytest.mark.asyncio
async def test_reading_names_are_escaped(monkeypatch):
    sent = []

    async def send(hash, cmd):
        sent.append(cmd)

    monkeypatch.setattr(fhem, "sendCommandHash", send)
    hash = {"NAME": "dev_reading_escape"}

    await fhem.readingsSingleUpdate(hash, "a'b", "v", 1)

    assert sent[0] == (
        "readingsSingleUpdate($defs{'dev_reading_escape'},'a\\'b','v',1)"
    )


@pytest.fixture
def structured(monkeypatch):
    sent = []

    async def send(name, cmd, hash=None, fields=None):
        sent.append((name, cmd, fields))
        return ""

    monkeypatch.setattr(fhem, "sendCommandName", send)
    monkeypatch.setattr(fhem, "structured_readings", True)
    return sent


@pytest.mark.asyncio
async def test_bulk_update_as_list_without_perl_code(structured):
    hash = {"NAME": "dev_list"}
    await fhem.readingsBeginUpdate(hash)
    await fhem.readingsBulkUpdate(hash, "a", 1)
    await fhem.readingsBulkUpdate(hash, "b", "it's", 0)
    await fhem.readingsBulkUpdateIfChanged(hash, "c", True)
    await fhem.readingsEndUpdate(hash, 1)

    assert structured == [
        (
            "dev_list",
            None,
            {
                "readings": [
                    ["a", "1", None, 0],
                    ["b", "it's", 0, 0],
                    ["c", "1", None, 1],
                ],
                "trigger": 1,
            },
        )
    ]
    assert not fhem.update_locks["dev_list"].locked()


@pytest.mark.asyncio
async def test_single_updates_as_list(structured):
    hash = {"NAME": "dev_single"}
    await fhem.readingsSingleUpdate(hash, "state", "on", 1)
    await fhem.readingsSingleUpdateIfChanged(hash, "state", "off", 0)
    assert [fields for _, _, fields in structured] == [
        {"readings": [["state", "on", None, 0]], "trigger": 1},
        {"readings": [["state", "off", None, 1]], "trigger": 0},
    ]


@pytest.mark.asyncio
async def test_capabilities_are_detected(monkeypatch):
    # BindingsIo replies its protocol: 2 operations, 1 readings lists, 0 Perl
    replies = {
        "3": (True, True),
        "2": (True, True),
        2: (True, True),
        "1": (True, False),
        "0": (False, False),
        "": (False, False),
    }
    for reply, expected in replies.items():
        monkeypatch.setattr(
            fhem, "sendCommandName", lambda *a, r=reply, **kw: _value(r)
        )
        await fhem.detect_capabilities()
        assert (fhem.structured_readings, fhem.operations) == expected
        assert fhem.readings_without_reply is (str(reply) == "3")
    fhem.updateConnection(fhem.wsconnection)
    assert fhem.structured_readings is False
    assert fhem.operations is False
    assert fhem.readings_without_reply is False


@pytest.fixture
def operations(monkeypatch):
    sent = []
    replies = {}

    async def send(name, cmd, hash=None, fields=None):
        sent.append((name, cmd, fields))
        return replies.get(fields["op"], "") if fields else ""

    monkeypatch.setattr(fhem, "sendCommandName", send)
    monkeypatch.setattr(fhem, "operations", True)
    return sent, replies


@pytest.mark.asyncio
async def test_operations_send_values_as_data(operations):
    sent, replies = operations
    hash = {"NAME": "dev"}
    replies["find_device"] = "other"

    await fhem.CommandAttr(hash, "dev alias it's $name @{[1]}")
    await fhem.ReadingsVal("dev", "r'x", 5)
    assert await fhem.checkIfDeviceExists(hash, "TYPE", "x", "IP", "1'2") == 1
    replies["find_device"] = 0
    assert await fhem.checkIfDeviceExists(hash, "TYPE", "x", "IP", "1'2") == 0
    await fhem.FW_runJavascript(hash, "location.reload()", detail="dev")

    # no Perl code at all
    assert all(cmd is None for _, cmd, _ in sent)
    assert sent[0][2] == {"op": "attr", "args": {"def": "dev alias it's $name @{[1]}"}}
    assert sent[1][2] == {
        "op": "readings_val",
        "args": {"name": "dev", "reading": "r'x", "default": "5"},
    }
    assert sent[2][2]["args"]["value"] == "1'2"
    assert sent[4][2] == {
        "op": "run_javascript",
        "args": {"js": "location.reload()", "detail": "dev"},
    }


@pytest.mark.asyncio
async def test_device_info_operation(operations):
    sent, replies = operations
    replies["device_info"] = {"init_done": 1, "attr": {"verbose": 5, "room": None}}

    info = await fhem.getDeviceInfo("dev", {"verbose": "3", "room": "x"}, "a:1,2")

    assert sent[0][2] == {
        "op": "device_info",
        "args": {
            "name": "dev",
            "attrs": {"verbose": "3", "room": "x"},
            "dev_attr_list": "a:1,2 IODev disable:0,1 ",
        },
    }
    assert info == {"init_done": 1, "attr": {"verbose": "5", "room": "x"}}


@pytest.mark.asyncio
async def test_event_devices_with_old_fhempy_module(operations):
    sent, replies = operations
    replies["event_devices"] = "old"

    assert await fhem.setEventDevices({"NAME": "dev"}, ["a", "b"]) is False
    assert sent[0][2] == {"op": "event_devices", "args": {"devspec": "a,b"}}


def test_operation_is_described_in_logs():
    assert fhem.describeCommand(None, {"op": "attr", "args": {"def": "x"}}) == "attr"
    assert fhem.describeCommand(None) == "readings update"


def test_perl_code_is_described_in_logs():
    # the first word of Perl code like "my" or "defined" says nothing
    assert fhem.describeCommand("my ($err, $ver) = getKeyValue('x');; $ver") == (
        "Perl code"
    )
    assert fhem.describeCommand("defined(&f) ? f() : 0") == "Perl code"
    assert fhem.describeCommand("$defs{x}{STATE}") == "Perl code"
    assert fhem.describeCommand("CommandSet(undef, 'x on')") == "CommandSet"
    assert fhem.describeCommand("my $x = 1", label="version check") == ("version check")


@pytest.mark.asyncio
async def test_capabilities_are_asked_again_without_answer(monkeypatch):
    # FHEM busy with its start: no answer must not mean the old Perl protocol
    send = AsyncMock(side_effect=[fhem.NoAnswer("no answer within 180s"), "2"])
    monkeypatch.setattr(fhem, "sendCommandName", send)
    await fhem.detect_capabilities()
    assert (fhem.structured_readings, fhem.operations) == (True, True)
    labels = [call.kwargs["label"] for call in send.call_args_list]
    assert labels == [fhem.CAPABILITIES_LABEL] * 2

    # a closed connection ends asking
    send = AsyncMock(side_effect=[fhem.NoAnswer(fhem.CONNECTION_CLOSED)])
    monkeypatch.setattr(fhem, "sendCommandName", send)
    await fhem.detect_capabilities()
    assert send.await_count == 1
    fhem.updateConnection(fhem.wsconnection)


@pytest.mark.asyncio
async def test_no_answer_log_names_the_label(monkeypatch, caplog):
    async def never(*args):
        await asyncio.sleep(10)

    def timed_out(coro, timeout):
        coro.close()
        raise asyncio.TimeoutError

    monkeypatch.setattr(fhem, "send_and_wait", never)
    monkeypatch.setattr(fhem, "waitForFunction", AsyncMock(return_value=None))
    monkeypatch.setattr(fhem.asyncio, "wait_for", AsyncMock(side_effect=timed_out))
    ret = await fhem.sendCommandName("x", "my $v = 1", label="version check")
    assert fhem.no_answer(ret)
    assert "no response from FHEM since 180s for version check" in caplog.text


async def _value(value):
    return value


@pytest.mark.asyncio
async def test_structured_command_message(monkeypatch):
    pb = fhem_pythonbinding.fhempy(FakeWebsocket())
    monkeypatch.setattr(fhem, "wsconnection", pb)
    task = asyncio.create_task(
        fhem.send_and_wait(
            "dev", None, {"readings": [["a", "1", None, 0]], "trigger": 1}
        )
    )
    await asyncio.sleep(0)
    msg = pb.wsconnection.sent[0]
    assert "command" not in msg
    assert msg["readings"] == [["a", "1", None, 0]]
    pb._msg_listeners.pop(msg["awaitId"])({"awaitId": msg["awaitId"], "result": ""})
    assert (await task)["result"] == ""


def test_slow_fhem_replies_after_connect_are_warnings(monkeypatch):
    # FHEM handles the Define of all devices right after connecting
    monkeypatch.setattr(fhem, "connected_at", 1000.0)
    assert fhem._slow_fhem_log(1000.0 + 100) == fhem.logger.warning
    assert fhem._slow_fhem_log(1000.0 + fhem.STARTUP_PHASE + 1) == fhem.logger.error


@pytest.mark.asyncio
async def test_closed_connection_is_no_answer_not_success(monkeypatch):
    pb = fhem_pythonbinding.fhempy(ClosedWebsocket())
    monkeypatch.setattr(fhem, "wsconnection", pb)
    hash = {"NAME": "dev"}

    ret = await asyncio.wait_for(fhem.sendCommandName("dev", "1+1"), 1)

    # still empty for code which reads values ...
    assert ret == ""
    # ... but a command can tell it apart from a successful empty answer
    assert fhem.no_answer(ret)
    assert "didn't answer" in fhem.command_error(ret)
    error = await asyncio.wait_for(fhem.run_command(hash, "CommandSet(undef, 'x')"), 1)
    assert "connection to FHEM closed" in error


@pytest.mark.asyncio
async def test_timeout_is_no_answer(monkeypatch):
    real_wait_for = asyncio.wait_for

    async def hang(*_):
        await asyncio.Event().wait()

    async def short_wait_for(coro, timeout):
        return await real_wait_for(coro, 0.01)

    monkeypatch.setattr(fhem, "send_and_wait", hang)
    monkeypatch.setattr(fhem.asyncio, "wait_for", short_wait_for)

    ret = await fhem.sendCommandName("dev", "1+1")

    assert ret == "" and fhem.no_answer(ret)
    assert fhem.command_error(ret) == "FHEM didn't answer (no answer within 180s)"


@pytest.mark.asyncio
async def test_command_helpers_report_no_answer(monkeypatch):
    async def closed(name, cmd, hash=None, fields=None):
        return fhem.NoAnswer("connection to FHEM closed")

    monkeypatch.setattr(fhem, "sendCommandName", closed)
    hash = {"NAME": "dev"}

    assert "didn't answer" in await fhem.CommandAttr(hash, "dev room x")
    assert "didn't answer" in await fhem.CommandDeleteAttr(hash, "dev room")
    assert "didn't answer" in await fhem.CommandDefine(hash, "x dummy")


def test_command_error_of_normal_results():
    assert fhem.command_error("") == ""
    assert fhem.command_error(None) == ""
    assert fhem.command_error("Unknown argument") == "Unknown argument"


@pytest.mark.asyncio
async def test_dispatch_shared_record():
    got = {}

    async def timeline(events, skipped):
        got["tl"] = (events, skipped)

    async def habits(events, skipped, sets):
        got["hb"] = (events, skipped, sets)

    fhem.register_recorder_listener("tl", timeline)
    fhem.register_recorder_listener("hb", habits, with_sets=True)
    try:
        await fhem.dispatch_shared_record(
            [
                [
                    ["1.5", "sensor", "rssi: -60", "tl"],
                    ["1.6", "lamp", "on"],
                    ["1.7", "tl", "state: ok"],
                ],
                {"tl": {"sensor": 3}},
                {"hb": [["1.6", "lamp", "on", "user", "FHEMWEB", "WEB", ""]]},
                ["hb", "tl"],
            ]
        )
    finally:
        fhem.unregister_recorder_listener("tl", timeline)
        fhem.unregister_recorder_listener("hb", habits)
    # timeline skips rssi and doesn't get its own events
    assert got["tl"] == ([(1.6, "lamp", "state", "on")], {"sensor": 3})
    events, skipped, sets = got["hb"]
    assert events == [
        (1.5, "sensor", "rssi", "-60"),
        (1.6, "lamp", "state", "on"),
        (1.7, "tl", "state", "ok"),
    ]
    assert skipped == {}
    assert sets == [(1.6, "lamp", "on", "user", "FHEMWEB", "WEB", "")]


@pytest.fixture
def without_reply(monkeypatch):
    pb = fhem_pythonbinding.fhempy(FakeWebsocket())
    fhem.updateConnection(pb)
    monkeypatch.setattr(fhem, "structured_readings", True)
    monkeypatch.setattr(fhem, "operations", True)
    monkeypatch.setattr(fhem, "readings_without_reply", True)
    yield pb.wsconnection.sent
    fhem.updateConnection(None)


@pytest.mark.asyncio
async def test_single_updates_of_a_device_are_sent_together(without_reply):
    hash = {"NAME": "dev_together"}
    for i in range(5):
        await fhem.readingsSingleUpdate(hash, f"r{i}", i, 1)
    # nothing waited for FHEM, the updates go out in the next loop iteration
    assert without_reply == []
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert without_reply == [
        {
            "NAME": "dev_together",
            "msgtype": "command",
            "noreply": 1,
            "readings": [[f"r{i}", str(i), None, 0] for i in range(5)],
            "trigger": 1,
        }
    ]
    assert not fhem.update_locks["dev_together"].locked()


@pytest.mark.asyncio
async def test_bulk_and_single_updates_keep_their_order(without_reply):
    hash = {"NAME": "dev_order"}
    await fhem.readingsBeginUpdate(hash)
    await fhem.readingsBulkUpdate(hash, "a", 1)
    await fhem.readingsEndUpdate(hash, 1)
    await fhem.readingsSingleUpdateIfChanged(hash, "b", 2, 1)
    await fhem.readingsSingleUpdate(hash, "c", 3, 0)
    await fhem.readingsSingleUpdate({"NAME": "other"}, "d", 4, 1)
    await fhem.flush_readings()
    assert [(m["NAME"], m["trigger"], m["readings"]) for m in without_reply] == [
        ("dev_order", 1, [["a", "1", None, 0], ["b", "2", None, 1]]),
        # another trigger value is another readings update in FHEM
        ("dev_order", 0, [["c", "3", None, 0]]),
        ("other", 1, [["d", "4", None, 0]]),
    ]
    assert all("awaitId" not in m for m in without_reply)


@pytest.mark.asyncio
async def test_commands_are_sent_after_waiting_readings(without_reply):
    hash = {"NAME": "dev_cmd"}
    await fhem.readingsSingleUpdate(hash, "state", "on", 1)
    task = asyncio.create_task(fhem.send_and_wait("dev_cmd", "ReadingsVal(...)"))
    for _ in range(5):
        await asyncio.sleep(0)
    assert [m.get("noreply") for m in without_reply] == [1, None]
    assert without_reply[1]["command"] == "ReadingsVal(...)"
    task.cancel()


@pytest.mark.asyncio
async def test_waiting_readings_are_dropped_on_new_connection(without_reply):
    await fhem.readingsSingleUpdate({"NAME": "dev_drop"}, "state", "on", 1)
    fhem.updateConnection(fhem.wsconnection)
    await asyncio.sleep(0)
    assert without_reply == []
    assert fhem.pending_readings == {}


@pytest.mark.asyncio
async def test_readings_with_closed_connection_are_dropped(monkeypatch):
    fhem.updateConnection(fhem_pythonbinding.fhempy(ClosedWebsocket()))
    monkeypatch.setattr(fhem, "structured_readings", True)
    monkeypatch.setattr(fhem, "readings_without_reply", True)
    try:
        assert await fhem.readingsSingleUpdate({"NAME": "d"}, "a", 1, 1) == ""
        await fhem.flush_readings()
        assert fhem.pending_readings == {}
    finally:
        fhem.updateConnection(None)
