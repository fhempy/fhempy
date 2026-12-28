import asyncio
import json
import logging
import os
import re
import time

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem, fhem_pythonbinding, pkg_installer
from fhempy.lib.core import update_hooks
from fhempy.lib.update_guard import update_guard as mod
from fhempy.lib.update_guard import watch

logger = logging.getLogger(__name__)

NAME = "guard"
HOUR = 3600
DAY = 24 * HOUR
NOW = 1_800_000_000


def row(t, **changes):
    values = {
        "t": round(t),
        "type": "fhempy",
        "state": "ok",
        "only_state": False,
        "reach": {},
        "disabled": False,
        "fhempy": "tuya",
    }
    return {**values, **changes}


def learned(gap, last, now=NOW, days=2, **changes):
    """a device known for some days which reports every gap seconds"""
    learner = watch.Learner()
    learner.add({"D": row(last - gap, **changes)}, now - days * DAY)
    learner.add({"D": row(last, **changes)}, now)
    return learner.devices["D"]


# --- learning and plan ------------------------------------------------------


def test_learner_keeps_the_longest_gap():
    learner = watch.Learner()
    learner.add({"Plug": row(NOW - 600)}, NOW)
    assert learner.learned() == 0
    learner.add({"Plug": row(NOW)}, NOW + 900)
    learner.add({"Plug": row(NOW + 300)}, NOW + 1800)
    assert watch.Learner.max_gap(learner.devices["Plug"]) == 600
    assert learner.devices["Plug"]["since"] == NOW
    assert learner.learned() == 1
    # only the last 7 days count
    later = NOW + 9 * DAY
    learner.add({"Plug": row(later - 60)}, later)
    learner.add({"Plug": row(later)}, later)
    learner.add({"Plug": row(later + 8 * DAY)}, later + 8 * DAY)
    learner.add({"Plug": row(later + 8 * DAY + 60)}, later + 8 * DAY + 60)
    assert watch.Learner.max_gap(learner.devices["Plug"]) == 8 * DAY
    # deleted devices are forgotten
    learner.add({}, later)
    assert learner.devices == {}


def test_plan_expects_values_only_from_regular_devices():
    devices = {
        "Plug": learned(60, NOW - 30),
        "Sensor": learned(2 * HOUR, NOW - 100),
        # used by people, silent every night: only checked for errors
        "Lamp": learned(11 * HOUR, NOW - HOUR),
        "New": learned(60, NOW - 30, days=0),
        "Broken": learned(60, NOW - 30, state="disconnected"),
        "Died": learned(300, NOW - 5 * HOUR),
        "Rule": learned(60, NOW - 30, type="DOIF"),
        "Off": learned(60, NOW - 30, disabled=True),
        "Test_1": learned(60, NOW - 30),
    }
    # a TV: offline yesterday, online now
    learner = watch.Learner()
    learner.add({"TV": row(NOW - 30 * HOUR, state="offline")}, NOW - 30 * HOUR)
    learner.add({"TV": row(NOW - HOUR)}, NOW)
    devices["TV"] = learner.devices["TV"]

    planned = watch.plan(devices, NOW, 300, 900, re.compile("Test_.*"))
    items = planned["devices"]
    assert {n: d["value"] for n, d in items.items()} == {
        "Plug": True,
        "Sensor": True,
        "Lamp": False,
        "New": False,
    }
    assert items["Plug"]["deadline"] == NOW + 300 + 90 + 900
    assert items["Sensor"]["deadline"] == NOW + 300 + 3 * HOUR + 900
    assert items["Lamp"]["deadline"] == NOW + 300 + watch.MIN_WAIT
    assert planned["skipped"] == {
        "Broken": "offline",
        "Died": "silent before",
        "TV": "often offline",
    }


def new_check(devices):
    return {"started": NOW, "grace": 0, **watch.plan(devices, NOW, 0, 900)}


def test_evaluate():
    check = new_check(
        {
            "Plug": learned(60, NOW - 30),
            "Quiet": learned(60, NOW - 30),
            "Lamp": learned(11 * HOUR, NOW - HOUR),
            "Lost": learned(11 * HOUR, NOW - HOUR),
            "Slow": learned(5 * HOUR, NOW - HOUR),
            "Deleted": learned(60, NOW - 30),
            "Disabled": learned(60, NOW - 30),
        }
    )
    names = set(check["devices"])
    rows = {
        "Plug": row(NOW + 100),
        "Quiet": row(NOW - 30),
        "Lamp": row(NOW - HOUR),
        # state was written after the start, but it is not connected
        "Lost": row(NOW + 5, state="disconnected", reach={"error": "timeout"}),
        "Slow": row(NOW - HOUR),
        "Disabled": row(NOW - 30, disabled=True),
    }
    watch.evaluate(check, rows, NOW + 200, names)
    status = {n: d["status"] for n, d in check["devices"].items()}
    assert status == {
        "Plug": watch.OK,
        "Quiet": watch.WAITING,
        "Lamp": watch.WAITING,
        "Lost": watch.WAITING,
        "Slow": watch.WAITING,
    }
    assert watch.phase(check) == "checking"
    watch.evaluate(check, rows, NOW + 1000, names)
    status = {n: d["status"] for n, d in check["devices"].items()}
    assert status == {
        "Plug": watch.OK,
        "Quiet": watch.SILENT,
        "Lamp": watch.OK,
        "Lost": watch.ERROR,
        "Slow": watch.WAITING,
    }
    assert check["devices"]["Lost"]["error"] == "timeout"
    assert watch.phase(check) == "problems"
    assert not watch.finished(check)
    # both come back, the slow one is still watched
    rows["Quiet"] = row(NOW + 2000)
    rows["Lost"] = row(NOW + 5)
    watch.evaluate(check, rows, NOW + 2000, names)
    assert watch.phase(check) == "ok"
    s = watch.summary(check)
    assert (s["total"], s["ok"], s["reported"], s["waiting"]) == (5, 4, 3, 1)
    assert watch.next_wake(check, NOW) == check["devices"]["Slow"]["deadline"]


def test_an_old_error_text_is_not_the_reason():
    before = {"error": "timeout last week"}
    check = new_check({"Plug": learned(60, NOW - 30, reach=before)})
    watch.evaluate(check, {"Plug": row(NOW - 30, reach=before)}, NOW + HOUR)
    assert check["devices"]["Plug"]["status"] == watch.SILENT
    assert check["devices"]["Plug"]["error"] == ""


def test_values_and_not_values():
    assert watch.counts_as_value("temperature", "21", False)
    assert not watch.counts_as_value("state", "on", False)
    assert watch.counts_as_value("state", "on", True)
    assert not watch.counts_as_value("state", "connecting", True)
    assert not watch.counts_as_value("connection", "connected", False)
    assert not watch.counts_as_value("last_error", "x", False)


def test_parse_sample():
    answer = {"A": [1700000000, "fhempy", "on", 0, {"error": "x"}, "1", "tuya"]}
    rows = mod.parse_sample(json.dumps({**answer, "B": "broken"}))
    assert set(rows) == {"A"}
    assert rows["A"]["t"] == 1700000000 and rows["A"]["disabled"]
    assert mod.parse_sample("Unknown command") is None


def test_copy_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "fhem.cfg").write_text("define x dummy")
    assert mod.copy_config(["configDB"], "1.0.0") is None
    for i in range(5):
        target = mod.copy_config(["fhem.cfg", "./log/fhem.save"], f"1.0.{i}")
    assert os.listdir(target) == ["fhem.cfg"]
    assert os.stat(target).st_mode & 0o077 == 0
    backups = os.listdir(tmp_path / ".fhempy/update_guard/backup")
    assert len(backups) == mod.BACKUPS


# --- update hooks ------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_hook_never_stops_the_update(mocker):
    mocker.patch.object(update_hooks, "TIMEOUT", 0.1)
    called = []

    async def good(target):
        called.append(target)

    async def bad(target):
        raise RuntimeError("broken")

    async def slow(target):
        await asyncio.sleep(5)

    hooks = (good, bad, slow)
    for hook in hooks:
        update_hooks.register(hook)
    try:
        await asyncio.wait_for(update_hooks.before_update("fhempy==2.0.0"), 2)
    finally:
        for hook in hooks:
            update_hooks.unregister(hook)
    assert called == ["fhempy==2.0.0"]


@pytest.mark.asyncio
async def test_the_hook_runs_before_the_installation(mocker):
    mock_fhem.mock_module(mocker)
    steps = []

    async def hook(target):
        steps.append(("hook", target))

    async def install(package):
        steps.append(("install", package))
        return False

    mocker.patch.object(pkg_installer, "force_update_package", install)
    update_hooks.register(hook)
    try:
        binding = fhem_pythonbinding.fhempy(mocker.MagicMock())
        await binding.update_and_exit({"NAME": "io", "args": ["2.40.1"]})
    finally:
        update_hooks.unregister(hook)
    assert steps == [("hook", "fhempy==2.40.1"), ("install", "fhempy==2.40.1")]


# --- module ------------------------------------------------------------------


class FakeFhem:
    def __init__(self):
        self.rows = {}
        self.commands = []
        self.published = []
        self.listening = []

    async def send(self, hash, cmd, fields=None):
        self.commands.append(cmd)
        if "configfile" in cmd:
            return '["fhem.cfg"]'
        if "to_json" not in cmd:
            return ""
        keys = ("t", "type", "state", "only_state", "reach", "disabled", "fhempy")
        return json.dumps({n: [r[k] for k in keys] for n, r in self.rows.items()})

    async def set_event_devices(self, hash, devices):
        self.listening = devices

    async def publish(self, hash, key, title, message="", **fields):
        self.published.append((title, message, fields))


@pytest.fixture
def fake(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "fhem.cfg").write_text("define x dummy")
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = {"grace": "0"}
    mock_fhem.attributes["global"] = {"language": "DE"}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", fake.set_event_devices)
    mocker.patch.object(fhem, "io_name", "fhempy_local")
    mocker.patch("fhempy.lib.core.notify.publish", fake.publish)
    fake.resolved = mocker.patch("fhempy.lib.core.notify.resolved", mocker.AsyncMock())
    mocker.patch.object(mod, "EVENT_DELAY", 0)
    yield fake
    mock_fhem.attributes.pop(NAME, None)


async def define(mocker, version):
    mocker.patch.object(mod, "__version__", version)
    device = mod.update_guard(logger)
    hash = {"NAME": NAME, "FHEMPYTYPE": "update_guard"}
    await device.Define(hash, [NAME, "fhempy", "update_guard"], {})
    return device


async def learn_and_update(mocker, fake, rows):
    """known for two days, then the update to 2.40.1"""
    now = time.time()
    device = await define(mocker, "2.40.0")
    assert mock_fhem.readings[NAME]["state"] == "learning"
    first = {n: {**r, "t": r["t"] - 60} for n, r in rows.items()}
    device.learner.add(first, now - 2 * DAY)
    fake.rows = rows
    await update_hooks.before_update("fhempy")
    assert "fhempy-2.40.0" in mock_fhem.readings[NAME]["last_backup"]
    await device.Undefine(device.hash)
    # not registered any more
    assert not update_hooks._callbacks
    return await define(mocker, "2.40.1")


async def wait_for(condition):
    for _ in range(200):
        if condition():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition not met in time")


@pytest.mark.asyncio
async def test_everything_fine(fake, mocker):
    now = time.time()
    rows = {"Plug": row(now - 30), "Sensor": row(now - 30, type="MQTT2_DEVICE")}
    device = await learn_and_update(mocker, fake, rows)
    readings = mock_fhem.readings[NAME]
    await wait_for(lambda: fake.listening == ["Plug", "Sensor"])
    assert readings["state"] == "checking"
    assert readings["update"] == "2.40.0 -> 2.40.1"
    assert fake.published == []
    # "connecting" is no value
    device.handle_event("Plug", "state", "connecting")
    assert not device._wake.is_set()
    fake.rows = {n: {**r, "t": round(now + 5)} for n, r in rows.items()}
    device.handle_event("Plug", "power", "5")
    await wait_for(lambda: device.check["done"])
    assert readings["state"] == "ok"
    assert readings["result"] == (
        "Update auf fhempy 2.40.1: alles in Ordnung, "
        "alle geprüften Geräte melden sich (2)."
    )
    assert fake.listening == []
    # nothing to do: no notification, one from before is gone
    assert fake.published == []
    fake.resolved.assert_awaited_with(device.hash, "result")
    assert "ok       Plug" in device.get_report(None, {})
    await device.Undefine(device.hash)

    # a normal restart doesn't check or notify again
    device = await define(mocker, "2.40.1")
    assert device.check["done"] and fake.published == []
    assert readings["state"] == "ok"
    await device.Undefine(device.hash)


@pytest.mark.asyncio
async def test_problem_reconnect_and_rollback(fake, mocker):
    now = time.time()
    device = await learn_and_update(mocker, fake, {"Plug": row(now - 30)})
    readings = mock_fhem.readings[NAME]
    await wait_for(lambda: fake.listening)
    fake.rows["Plug"] = row(now + 5, state="connecting", reach={"error": "timeout <b>"})
    device.check["devices"]["Plug"]["deadline"] = 0
    device._wake.set()
    await wait_for(lambda: readings["state"] == "problems: 1")
    assert readings["problem_devices"] == "Plug"
    assert readings["result"].endswith("1 Gerät funktioniert nicht mehr.")
    await wait_for(lambda: fake.published)
    fake.resolved.reset_mock()
    _, message, fields = fake.published[-1]
    assert fields["level"] == "warning"
    assert message["DE"] == "- Plug: timeout <b>"
    assert fields["actions"][0]["cmd"] == f"set {NAME} reconnect"
    # going back is only offered on the page, with a question
    assert not any("rollback" in str(a) for a in fields["actions"])
    page = device.page()
    assert "fhempy 2.40.0 installieren und neu starten?" in page
    assert "timeout &lt;b&gt;" in page
    # the open page loads only its content again
    assert device.get_page(None, {}) in page

    # connect again: the device works
    fake.rows["Plug"] = row(now + 10)
    device.set_reconnect(None, {})
    await wait_for(lambda: device.check["done"])
    assert any("IOWrite" in c and "'Define'" in c for c in fake.commands)
    assert readings["state"] == "ok"
    fake.resolved.assert_awaited_with(device.hash, "result")
    assert len(fake.published) == 1 and "notified" not in device.check
    assert "No fhempy device" in device.set_reconnect(None, {})

    fake.commands.clear()
    await device.set_rollback(None, {})
    await wait_for(lambda: fake.commands)
    assert "fhempy_local update 2.40.0" in fake.commands[-1]
    assert ".autoUpdateVersion', '2.40.1'" in fake.commands[-1]
    await device.Undefine(device.hash)
    device = await define(mocker, "2.40.0")
    assert device.check["kind"] == "rollback"
    assert "no update" in await device.set_rollback(None, {})
    await device.Undefine(device.hash)


@pytest.mark.asyncio
async def test_check_by_hand_and_delete(fake, mocker):
    device = await define(mocker, "2.40.0")
    fake.rows = {"Plug": row(time.time() - 30)}
    device.set_check(None, {})
    await wait_for(lambda: mock_fhem.readings[NAME]["state"] == "checking")
    assert device.check["kind"] == "manual" and not device.can_rollback()
    # not known for a day yet: only checked for errors
    assert not device.check["devices"]["Plug"]["value"]
    await device.Undefine(device.hash)
    path = device.data_path()
    assert os.path.exists(path)
    await mod.update_guard.Delete(device.hash)
    assert not os.path.exists(path)


@pytest.mark.asyncio
async def test_a_staged_start_gets_more_time(fake, mocker):
    mock_fhem.attributes[NAME] = {}
    device = await learn_and_update(mocker, fake, {"Plug": row(time.time() - 30)})
    deadline = device.check["devices"]["Plug"]["deadline"]
    gate = mocker.patch.object(mod.startup_gate, "get").return_value
    gate.staged = True
    device._wake.set()
    extra = mod.STAGED_GRACE - mod.GRACE
    await wait_for(
        lambda: device.check["devices"]["Plug"]["deadline"] == deadline + extra
    )
    # nothing is asked while the devices start
    assert fake.listening == []
    await device.Undefine(device.hash)


@pytest.mark.asyncio
async def test_a_restart_during_the_check_waits_again(fake, mocker):
    now = time.time()
    device = await learn_and_update(mocker, fake, {"Plug": row(now - 30)})
    await wait_for(lambda: fake.listening)
    await device.Undefine(device.hash)

    # the values from before the restart say nothing about the device
    mock_fhem.attributes[NAME] = {"grace": "120"}
    fake.rows["Plug"] = row(now + 5)
    fake.listening = []
    device = await define(mocker, "2.40.1")
    device._wake.set()
    await asyncio.sleep(0.05)
    assert not device.check["done"] and fake.listening == []
    # the start is over
    device._quiet_until = 0
    device.check["started"] -= 300
    device._wake.set()
    await wait_for(lambda: device.check["done"])
    await device.Undefine(device.hash)
