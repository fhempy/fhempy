import asyncio
import json
import time
import types

import pytest
from fhempy.lib import fhem, fhem_pythonbinding, pkg_installer
from fhempy.lib.core import loop_watchdog, worker_groups, workers, zygote

MANIFESTS = {
    "core_mod": {"requirements": ["pkg-a==1.0"]},
    "old_mqtt": {"requirements": ["paho-mqtt==1.6.1"]},
    "new_mqtt": {"requirements": ["paho-mqtt==2.1.0"]},
    "new_mqtt_too": {"requirements": ["paho-mqtt==2.1.0", "other==1"]},
    "gateway": {"requirements": ["miio==1"]},
    "gateway_device": {"requirements": ["miio==1"], "worker": {"with": ["gateway"]}},
    "updater": {"requirements": [], "worker": {"core": True}},
    "backup": {"requirements": ["git==1"], "worker": {"with": ["updater"]}},
    "plain": {"requirements": []},
}


def paho_resolver(calls):
    """Conflict if two different paho-mqtt versions are requested."""

    async def resolve(reqs):
        calls.append(list(reqs))
        paho = {r for r in reqs if r.startswith("paho-mqtt")}
        if len(paho) > 1:
            return False, True
        return True, False

    return resolve


def assigner(tmp_path, monkeypatch, calls=None, installed=()):
    monkeypatch.delenv("FHEMPY_WORKERS", raising=False)
    monkeypatch.setattr(pkg_installer, "find_uv", lambda: "/usr/bin/uv")
    monkeypatch.setattr(worker_groups, "core_requirements", lambda: ("websockets==17",))

    async def deps_ok(reqs):
        return all(r in installed for r in reqs)

    return worker_groups.GroupAssigner(
        path=str(tmp_path / "workers.json"),
        manifests=MANIFESTS,
        resolver=paho_resolver([] if calls is None else calls),
        deps_ok=deps_ok,
    )


def test_families_join_modules_which_use_each_other():
    families = worker_groups.Families(MANIFESTS)

    assert families.key("gateway_device") == "gateway"
    assert families.members("gateway") == ["gateway", "gateway_device"]
    assert families.core_only("backup")
    assert not families.core_only("gateway")


@pytest.mark.asyncio
async def test_installed_requirements_stay_in_core(tmp_path, monkeypatch):
    calls = []
    a = assigner(tmp_path, monkeypatch, calls, installed=("pkg-a==1.0",))

    assert await a.group_for("core_mod") == worker_groups.CORE
    assert await a.group_for("plain") == worker_groups.CORE
    # no uv check needed
    assert calls == []


@pytest.mark.asyncio
async def test_conflicting_module_gets_own_worker(tmp_path, monkeypatch):
    a = assigner(tmp_path, monkeypatch)

    assert await a.group_for("old_mqtt") == worker_groups.CORE
    assert await a.group_for("new_mqtt", core_modules={"old_mqtt"}) == "new_mqtt"
    assert a.group_info("new_mqtt") == {"venv": True}
    # a module which fits into the existing worker joins it
    assert await a.group_for("new_mqtt_too", core_modules={"old_mqtt"}) == "new_mqtt"

    stored = json.loads((tmp_path / "workers.json").read_text())
    assert stored["families"]["new_mqtt"]["group"] == "new_mqtt"
    assert stored["families"]["new_mqtt"]["reason"] == "conflict"
    assert stored["families"]["old_mqtt"]["group"] == "core"


@pytest.mark.asyncio
async def test_assignment_is_kept_until_requirements_change(tmp_path, monkeypatch):
    calls = []
    a = assigner(tmp_path, monkeypatch, calls)
    await a.group_for("old_mqtt")
    await a.group_for("new_mqtt")
    count = len(calls)

    # fhempy restart: the stored decision is used without a new check
    b = assigner(tmp_path, monkeypatch, calls)
    assert await b.group_for("new_mqtt") == "new_mqtt"
    assert len(calls) == count

    # fhempy update changed the requirements: decided again
    manifests = dict(MANIFESTS)
    manifests["new_mqtt"] = {"requirements": ["paho-mqtt==1.6.1"]}
    c = assigner(tmp_path, monkeypatch, calls)
    c._manifests = manifests
    assert await c.group_for("new_mqtt") == worker_groups.CORE


@pytest.mark.asyncio
async def test_failed_check_keeps_module_in_core(tmp_path, monkeypatch):
    a = assigner(tmp_path, monkeypatch)

    async def offline(reqs):
        return False, False

    a._resolver = offline
    await a.group_for("old_mqtt")
    assert await a.group_for("new_mqtt") == worker_groups.CORE


@pytest.mark.asyncio
async def test_core_only_family_never_moves(tmp_path, monkeypatch):
    a = assigner(tmp_path, monkeypatch)

    assert await a.group_for("backup") == worker_groups.CORE
    assert a.record_blocking("backup", 5, now=1) is None
    assert a.record_blocking("backup", 5, now=2) is None
    assert a.record_blocking("backup", 5, now=3) is None


@pytest.mark.asyncio
async def test_workers_can_be_disabled(tmp_path, monkeypatch):
    a = assigner(tmp_path, monkeypatch)
    monkeypatch.setenv("FHEMPY_WORKERS", "0")

    await a.group_for("old_mqtt")
    assert await a.group_for("new_mqtt") == worker_groups.CORE


def test_module_blocking_again_and_again_gets_a_worker(tmp_path, monkeypatch):
    a = assigner(tmp_path, monkeypatch)

    # short blockades don't count
    assert a.record_blocking("gateway_device", 0.6, now=100) is None
    assert a.record_blocking("gateway_device", 2, now=100) is None
    assert a.record_blocking("gateway_device", 2, now=200) is None
    # the first one is too old
    assert a.record_blocking("gateway_device", 2, now=3750) is None
    assert a.record_blocking("gateway_device", 2, now=3780) == "gateway"
    assert a.assigned_group("gateway") == "gateway"
    assert a.group_info("gateway") == {"venv": False}
    # already in a worker
    assert a.record_blocking("gateway", 2, now=3800) is None
    # unknown code (e.g. fhempy itself) doesn't move anything
    assert a.record_blocking(None, 5) is None


def test_watchdog_reports_the_blocking_module(monkeypatch):
    reported = []
    wd = loop_watchdog.LoopWatchdog(asyncio.new_event_loop())
    wd.on_blocked = lambda module, duration: reported.append((module, duration))
    monkeypatch.setattr(wd, "_report", lambda *args, **kwargs: None)
    frame = type("F", (), {"filename": "/x/fhempy/lib/tuya/tuya.py"})()
    wd._seen = (1.0, [frame])

    wd.finished(1.0, 0.8)

    assert [module for module, _ in reported] == ["tuya"]
    assert reported[0][1] == pytest.approx(0.8)


class FakeFHEM:
    """Websocket of the core's FHEM connection, answers commands."""

    def __init__(self):
        self.sent = []
        self.pb = None

    async def send(self, msg):
        m = json.loads(msg)
        self.sent.append(m)
        if m.get("msgtype") == "command":
            cmd = m.get("command") or ""
            result = ""
            if "to_json({init_done" in cmd:
                result = '{"init_done":1,"attr":{}}'
            reply = {"awaitId": m["awaitId"], "error": 0, "result": result}
            asyncio.get_running_loop().call_soon(self.pb.dispatch_without_task, reply)


async def wait_for(condition, timeout=60):
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError("timeout")
        await asyncio.sleep(0.05)


def function_msg(function, args, msg_id, name="hello"):
    return {
        "id": msg_id,
        "msgtype": "function",
        "NAME": name,
        "function": function,
        "args": args,
        "argsh": {},
        "defargs": [name, "fhempy", "helloworld"],
        "defargsh": {},
        "FHEMPYTYPE": "helloworld",
        "timeout": 3000,
    }


@pytest.mark.asyncio
async def test_device_runs_in_worker_process(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FHEMPY_WORKERS", raising=False)
    (tmp_path / ".fhempy").mkdir()
    (tmp_path / ".fhempy" / "workers.json").write_text(
        json.dumps(
            {
                "version": 1,
                "blocking": {},
                "families": {
                    "helloworld": {"group": "hello", "reason": "manual", "venv": False}
                },
            }
        )
    )
    ws = FakeFHEM()
    pb = fhem_pythonbinding.fhempy(ws)
    ws.pb = pb
    fhem.updateConnection(pb)
    router = workers.Router(pb)
    pb.router = router
    try:
        define = function_msg("Define", ["hello", "fhempy", "helloworld"], 1)
        # the core answers FHEM before the requirements are checked
        await pb.handle_function(define, json.dumps(define))
        assert any(m.get("id") == 1 and m.get("finished") for m in ws.sent)
        assert "hello" not in fhem_pythonbinding.loadedModuleInstances
        assert router.devices["hello"]["group"] == "hello"

        worker = router.workers["hello"]
        await asyncio.wait_for(worker.connected.wait(), 60)
        if zygote.supported():
            # forked by the zygote, which imported fhempy already
            assert isinstance(worker.proc, zygote.ForkedProcess)
            assert _parent_pid(worker.proc.pid) == router.forks.proc.pid
        # the worker defines the device and sets its readings via the core
        await wait_for(
            lambda: any(
                m.get("msgtype") == "command" and m.get("NAME") == "hello"
                for m in ws.sent
            )
        )

        get = function_msg("Set", ["hello", "?"], 2)
        assert await router.route_function(get, json.dumps(get))
        await wait_for(
            lambda: any(m.get("id") == 2 and m.get("finished") for m in ws.sent)
        )
        reply = next(m for m in ws.sent if m.get("id") == 2 and m.get("finished"))
        assert "mode" in reply["returnval"]
        # FHEM doesn't wait for the device anymore
        assert fhem.function_active == []

        # devices of the core aren't passed to the worker
        assert router.runs_type("helloworld")
        assert not router.runs_type("tuya")

        # a crashed worker is started again and gets its devices again
        monkeypatch.setattr(workers, "RESTART_DELAYS", (0.1,))
        ws.sent.clear()
        worker.proc.kill()
        await wait_for(
            lambda: any(
                m.get("command", "").startswith("readingsSingleUpdate")
                and "fhempy worker restarting" in m.get("command", "")
                for m in ws.sent
                if m.get("msgtype") == "command"
            )
        )
        await asyncio.wait_for(worker.connected.wait(), 60)
        ws.sent.clear()
        await wait_for(
            lambda: any(
                m.get("msgtype") == "command" and m.get("NAME") == "hello"
                for m in ws.sent
            )
        )
    finally:
        await router.stop_all()
        fhem_instance_cleanup(pb)
    assert worker.proc is None


def fhem_instance_cleanup(pb):
    pb.connection_closed()
    fhem.function_active.clear()


@pytest.mark.asyncio
async def test_rename_and_undefine_follow_the_device(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    ws = FakeFHEM()
    pb = fhem_pythonbinding.fhempy(ws)
    ws.pb = pb
    fhem.updateConnection(pb)
    router = workers.Router(pb, assigner=assigner(tmp_path, monkeypatch))
    router._type_group["helloworld"] = "hello"
    started = []
    monkeypatch.setattr(workers.Worker, "start", lambda self: started.append(self))
    try:
        define = function_msg("Define", ["hello", "fhempy", "helloworld"], 1)
        assert await router.route_function(define, json.dumps(define))
        rename = function_msg("Rename", ["hello2", "hello"], 2, name="hello2")
        assert await router.route_function(rename, json.dumps(rename))
        assert list(router.devices) == ["hello2"]
        assert router.devices["hello2"]["define"]["NAME"] == "hello2"

        undefine = function_msg("Undefine", [], 3, name="hello2")
        assert await router.route_function(undefine, json.dumps(undefine))
        assert router.devices == {}
        # FHEM's delete follows: the worker which ran it cleans up, the
        # device is not remembered (no Define when the worker restarts)
        delete = function_msg("Delete", [], 5, name="hello2")
        assert await router.route_function(delete, json.dumps(delete))
        assert router.devices == {} and router._deleted_group == {}
        # unknown device of a core module
        router._type_group["plain"] = "core"
        other = function_msg("Define", ["x", "fhempy", "plain"], 4, name="x")
        other["FHEMPYTYPE"] = "plain"
        assert not await router.route_function(other, json.dumps(other))
        # FHEM got a reply for each function
        assert sorted(m["id"] for m in ws.sent if m.get("finished")) == [1, 2, 3, 5]
    finally:
        fhem_instance_cleanup(pb)


class StubRouter:
    def __init__(self, handled):
        self.handled = handled
        self.routed = []
        self.events = []

    async def route_function(self, hash, msg):
        self.routed.append(hash["function"])
        return self.handled

    def has_workers(self):
        return True

    def forward_event(self, message, hash=None):
        self.events.append(message)


@pytest.mark.asyncio
async def test_core_passes_devices_of_workers_to_the_router(monkeypatch):
    pb = fhem_pythonbinding.fhempy(FakeFHEM())
    pb.router = StubRouter(handled=True)
    imported = []

    async def import_module(hash):
        imported.append(hash)

    monkeypatch.setattr(pb, "import_module", import_module)
    define = function_msg("Define", ["hello", "fhempy", "helloworld"], 1)

    await pb.handle_function(define, json.dumps(define))

    assert pb.router.routed == ["Define"]
    assert imported == []
    assert "hello" not in fhem_pythonbinding.loadedModuleInstances


class ListWebsocket:
    def __init__(self, messages):
        self.messages = messages

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        for message in self.messages:
            yield message


@pytest.mark.asyncio
async def test_events_are_passed_to_workers():
    pb = fhem_pythonbinding.fhempy(FakeFHEM())
    pb.router = StubRouter(handled=True)
    event = json.dumps({"msgtype": "event", "NAME": "lamp", "args": ["on"]})
    reply = json.dumps({"awaitId": 5, "result": ""})

    await fhem_pythonbinding.read_messages(pb, ListWebsocket([event, reply]))

    assert pb.router.events == [event]


class FakeDist:
    def __init__(self, ver, requires):
        self.version = ver
        self.requires = requires


class SentWorker:
    def __init__(self):
        self.sent = []

    def send_soon(self, message):
        self.sent.append(message)


def test_events_only_go_to_workers_which_listen():
    router = workers.Router(None)
    router.workers = {"a": SentWorker(), "b": SentWorker(), "c": SentWorker()}
    router.devices = {
        "bridge": {"group": "a", "type": "matter_bridge", "define": {}},
        "rules": {"group": "b", "type": "doif_editor", "define": {}},
        "tl": {"group": "c", "type": "timeline", "define": {}},
    }
    router._event_devices(
        "bridge", {"op": "event_devices", "args": {"devspec": "lamp,door"}}
    )
    router._event_devices("rules", {"op": "event_devices", "args": {"devspec": ""}})

    def sent(hash):
        for worker in router.workers.values():
            worker.sent.clear()
        router.forward_event("msg", hash)
        return sorted(g for g, w in router.workers.items() if w.sent)

    assert sent({"msgtype": "event", "NAME": "lamp"}) == ["a"]
    assert sent({"msgtype": "event", "NAME": "sensor"}) == []
    assert sent(
        {
            "msgtype": "eventlist",
            "NAME": "x",
            "args": [[["sensor", "a: 1"], ["door", "state: open"]]],
        }
    ) == ["a"]
    # recorded events only to the worker of the recorder
    assert sent({"msgtype": "events", "NAME": "tl"}) == ["c"]
    assert sent({"msgtype": "events", "NAME": "core_timeline"}) == []
    # one record for all recorders: the workers of the recorders named
    assert sent(
        {
            "msgtype": "recorded",
            "NAME": "tl",
            "args": [[], {}, {}, ["tl", "core_timeline"]],
        }
    ) == ["c"]
    assert sent({"msgtype": "recorded", "NAME": "x", "args": [[], {}, {}, ["x"]]}) == []
    # older BindingsIo: Perl code, the devices are unknown
    router._event_devices("rules", {"command": "fhempy_setEventDevices('rules', 'x')"})
    assert sent({"msgtype": "event", "NAME": "sensor"}) == ["b"]
    # unknown message: all
    assert sent({"msgtype": "eventlist", "NAME": "x", "args": []}) == ["a", "b", "c"]
    # gone with the device
    router.devices.pop("bridge")
    assert sent({"msgtype": "event", "NAME": "lamp"}) == ["b"]


@pytest.mark.asyncio
async def test_collected_events_are_not_dispatched_twice():
    from fhempy.lib import fhem

    got = []
    fhem.register_event_listener("meter", lambda d, r, v: got.append((r, v)))
    try:
        # another fhempy device listens without filter: right away
        await fhem.dispatch_event("meter", "power: 100")
        # the eventlist of the device with filter 0.3 s later: same value
        await fhem.dispatch_event("meter", "power: 100", collected=True)
        await fhem.dispatch_event("meter", "power: 120", collected=True)
        await fhem.dispatch_event("meter", "voltage: 230", collected=True)
        assert got == [("power", "100"), ("power", "120"), ("voltage", "230")]
    finally:
        fhem.event_listeners.pop("meter", None)
        fhem._dispatched.clear()


def test_dispatched_values_are_forgotten(monkeypatch):
    from fhempy.lib import fhem

    now = 1000.0
    monkeypatch.setattr(fhem, "_dispatched_cleaned", 1000.0)
    monkeypatch.setattr(fhem, "_dispatched", {})
    fhem._remember_dispatched(("old", "state"), "x" * 1000, now)
    now += fhem.DISPATCHED_CLEANUP - 1
    fhem._remember_dispatched(("new", "state"), "on", now)
    assert len(fhem._dispatched) == 2
    now += 1
    fhem._remember_dispatched(("third", "state"), "on", now)
    assert set(fhem._dispatched) == {("new", "state"), ("third", "state")}


def fake_installed(monkeypatch, dists):
    def distribution(name):
        try:
            return dists[name]
        except KeyError:
            raise worker_groups.PackageNotFoundError(name) from None

    monkeypatch.setattr(worker_groups, "distribution", distribution)


def test_installed_conflict_detects_dependency_of_installed_package(monkeypatch):
    fake_installed(
        monkeypatch,
        {
            "aiomqtt": FakeDist("2.5.1", ["paho-mqtt<3.0.0,>=2.1.0"]),
            "tuya-iot-py-sdk": FakeDist("0.6.6", ["paho-mqtt", "requests"]),
        },
    )
    # aiomqtt 2 needs paho-mqtt 2, the core pins 1.6.1
    assert worker_groups.installed_conflict(["paho-mqtt==1.6.1"], ["aiomqtt==2.5.1"])
    # the module with the pin stays, it doesn't need another version
    assert not worker_groups.installed_conflict(
        ["aiomqtt==2.5.1"], ["paho-mqtt==1.6.1", "tuya-iot-py-sdk==0.6.6"]
    )
    # not installed in this version: uv decides
    assert not worker_groups.installed_conflict(
        ["paho-mqtt==1.6.1"], ["aiomqtt==2.6.0"]
    )


@pytest.mark.asyncio
async def test_module_installed_into_core_by_mistake_moves_to_worker(
    tmp_path, monkeypatch
):
    """aiomqtt 2 was installed into the core next to paho-mqtt 1.6.1, the
    stored assignment core is checked again"""
    fake_installed(
        monkeypatch, {"aiomqtt": FakeDist("2.5.1", ["paho-mqtt<3.0.0,>=2.1.0"])}
    )
    manifests = dict(MANIFESTS)
    manifests["discovery"] = {"requirements": ["aiomqtt==2.5.1"]}
    a = assigner(
        tmp_path, monkeypatch, installed=("paho-mqtt==1.6.1", "aiomqtt==2.5.1")
    )
    a._manifests = manifests
    reqs = a.family_requirements("discovery")
    a.state["families"] = {
        "old_mqtt": {"group": "core", "requirements": "x"},
        "discovery": {
            "group": "core",
            "requirements": worker_groups.requirements_hash(reqs),
        },
    }

    assert await a.group_for("discovery") == "discovery"
    assert a.state["families"]["discovery"]["reason"] == "conflict"


BROKEN = RuntimeError(
    "pip install failed: error: Failed to install: x.whl\n"
    "  cause: The wheel is invalid: Invalid Wheel-Version in `WHEEL` file: None"
)
EXTRA = ["--extra-index-url", "https://www.piwheels.org/simple"]


def recording(calls, fail):
    async def run_command(args, env):
        calls.append((list(args), dict(env)))
        if fail(args, env):
            raise BROKEN

    return run_command


@pytest.mark.asyncio
async def test_broken_cached_wheel_is_downloaded_again(monkeypatch):
    calls = []
    monkeypatch.setattr(
        workers, "_run_command", recording(calls, lambda a, e: "--refresh" not in a)
    )
    await workers._install(["uv", "pip", "install", "x==1"], EXTRA, {}, "grp")
    assert [c[0] for c in calls] == [
        ["uv", "pip", "install", "x==1"] + EXTRA,
        ["uv", "pip", "install", "x==1"] + EXTRA + ["--refresh"],
    ]


@pytest.mark.asyncio
async def test_broken_wheel_of_extra_index_is_taken_from_pypi(monkeypatch):
    calls = []
    monkeypatch.setattr(
        workers,
        "_run_command",
        recording(
            calls,
            lambda a, e: "--extra-index-url" in a or "UV_EXTRA_INDEX_URL" in e,
        ),
    )
    env = {"UV_EXTRA_INDEX_URL": "https://www.piwheels.org/simple", "PATH": "/bin"}
    await workers._install(["uv", "pip", "install", "x==1"], EXTRA, env, "grp")
    assert len(calls) == 3
    assert calls[2] == (["uv", "pip", "install", "x==1", "--refresh"], {"PATH": "/bin"})


@pytest.mark.asyncio
async def test_broken_wheel_without_extra_index_fails(monkeypatch):
    calls = []
    monkeypatch.setattr(workers, "_run_command", recording(calls, lambda a, e: True))
    with pytest.raises(RuntimeError):
        await workers._install(["uv", "pip", "install", "x==1"], [], {}, "grp")
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_other_install_errors_are_not_retried(monkeypatch):
    calls = []

    async def run_command(args, env):
        calls.append(list(args))
        raise RuntimeError("pip install failed: No solution found")

    monkeypatch.setattr(workers, "_run_command", run_command)
    with pytest.raises(RuntimeError):
        await workers._install(["uv", "pip", "install", "x==1"], EXTRA, {}, "grp")
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_failing_setup_increases_the_restart_delay(monkeypatch):
    delays = []

    class Router:
        async def worker_down(self, worker):
            pass

    worker = workers.Worker(Router(), "grp", True)

    async def prepare():
        raise RuntimeError("pip install failed")

    def error(msg, *args, **kwargs):
        delays.append(msg.rsplit(" ", 1)[-1])
        if len(delays) >= 4:
            worker.stopping = True

    monkeypatch.setattr(worker, "_prepare", prepare)
    monkeypatch.setattr(workers, "RESTART_DELAYS", (0, 0.001, 0.002, 0.003))
    # a long running system, the monotonic clock is far beyond STABLE_TIME
    clock = types.SimpleNamespace(monotonic=lambda: time.monotonic() + 100000)
    monkeypatch.setattr(workers, "time", clock)
    monkeypatch.setattr(workers.logger, "error", error)
    monkeypatch.setattr(workers.logger, "exception", lambda *a, **k: None)
    await asyncio.wait_for(worker._run(), 10)
    assert delays == ["0s", "0.001s", "0.002s", "0.003s"]


@pytest.mark.asyncio
async def test_core_requirements_are_read_outside_the_event_loop(monkeypatch):
    import threading

    threads = []

    class Dist:
        requires = ["websockets==17"]

    def distribution(name):
        threads.append(threading.get_ident())
        return Dist()

    monkeypatch.setattr(worker_groups, "distribution", distribution)
    worker_groups.core_requirements.cache_clear()
    try:
        await worker_groups.load_core_requirements()
        await worker_groups.load_core_requirements()
        assert worker_groups.core_requirements() == ("websockets==17",)
    finally:
        worker_groups.core_requirements.cache_clear()
    assert len(threads) == 1
    assert threads[0] != threading.get_ident()


def _parent_pid(pid):
    with open(f"/proc/{pid}/stat") as f:
        return int(f.read().rsplit(")", 1)[1].split()[1])


def test_core_requirements_are_computed_once_for_many_threads(monkeypatch):
    """at startup every module's Define asks at the same time"""
    import threading
    import time as _time

    calls = []

    def slow_distribution(name):
        calls.append(name)
        _time.sleep(0.05)

        class Dist:
            requires = ["aiohttp>=3"]

        return Dist()

    monkeypatch.setattr(worker_groups, "distribution", slow_distribution)
    worker_groups.core_requirements.cache_clear()
    try:
        threads = [
            threading.Thread(target=worker_groups.core_requirements) for _ in range(8)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert calls == ["fhempy"]
        assert worker_groups.core_requirements() == ("aiohttp>=3",)
    finally:
        worker_groups.core_requirements.cache_clear()


def test_manifests_are_read_once_for_many_threads(monkeypatch, tmp_path):
    import threading

    for name in ("mod_a", "mod_b"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "manifest.json").write_text("{}")
    monkeypatch.setattr(worker_groups.utils, "get_fhempy_root", lambda: str(tmp_path))
    reads = []
    original = worker_groups._read_manifest

    def counting(module):
        reads.append(module)
        return original(module)

    monkeypatch.setattr(worker_groups, "_read_manifest", counting)
    assigner = worker_groups.GroupAssigner(path=str(tmp_path / "workers.json"))
    threads = [threading.Thread(target=assigner.manifests) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(reads) == ["mod_a", "mod_b"]


@pytest.mark.asyncio
async def test_readings_of_workers_are_sent_without_reply(monkeypatch):
    sent = []
    monkeypatch.setattr(fhem, "readings_without_reply", True)
    monkeypatch.setattr(fhem, "queue_readings", lambda *args: sent.append(args))
    router = workers.Router(None)
    msg = {
        "NAME": "hello",
        "msgtype": "command",
        "noreply": 1,
        "readings": [["state", "on", None, 0]],
        "trigger": 1,
    }
    router.from_worker(SentWorker(), json.dumps(msg))
    assert sent == [("hello", [["state", "on", None, 0]], 1)]
