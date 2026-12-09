import asyncio
import functools
import threading
import time

import pytest
from fhempy.lib import utils


def test_local_ip():
    ip = utils.get_local_ip()
    assert ip != "127.0.0.1"


def test_encrypt_decrypt():
    teststring = "This is a test string"
    fhem_unique_id = "a3e36c8ec8622a0de0e11191dc430a34"
    encrypted_string = utils.encrypt_string(teststring, fhem_unique_id)
    decrypted_string = utils.decrypt_string(encrypted_string, fhem_unique_id)
    assert teststring == decrypted_string
    return decrypted_string


@pytest.mark.asyncio
async def test_async_encrypt_decrypt_imports_in_thread(monkeypatch):
    imported = []
    original = utils.import_module

    async def import_module(name):
        imported.append(name)
        return await original(name)

    monkeypatch.setattr(utils, "import_module", import_module)
    fhem_unique_id = "a3e36c8ec8622a0de0e11191dc430a34"
    encrypted = await utils.async_encrypt_string("secret", fhem_unique_id)
    assert await utils.async_decrypt_string(encrypted, fhem_unique_id) == "secret"
    assert set(imported) == set(utils.CRYPTO_MODULES)


@pytest.mark.asyncio
async def test_imports_run_one_after_another_in_own_thread(monkeypatch):
    running = 0
    most = 0
    threads = set()

    def slow_import(name):
        nonlocal running, most
        running += 1
        most = max(most, running)
        threads.add(threading.current_thread().name)
        time.sleep(0.05)
        running -= 1
        return name

    monkeypatch.setattr(utils.importlib, "import_module", slow_import)
    names = [f"fhempy.lib.notloaded{i}.notloaded{i}" for i in range(6)]
    assert await asyncio.gather(*(utils.import_module(n) for n in names)) == names
    # parallel imports only fight for the GIL and the import locks
    assert most == 1
    assert all(t.startswith("fhempy_import") for t in threads)
    # the shared pool stays free for blocking calls of modules
    assert not any(t.startswith("fhempy_blocking") for t in threads)


@pytest.mark.asyncio
async def test_run_blocking():
    test_string = await utils.run_blocking(functools.partial(test_encrypt_decrypt))
    assert "This is a test string" == test_string


@pytest.mark.asyncio
async def test_run_blocking_task():
    foo = None

    def set_foo():
        nonlocal foo
        foo = "bar"

    task = utils.run_blocking_task(functools.partial(set_foo))
    await task
    assert foo == "bar"


@pytest.mark.asyncio
async def test_persistent_blocking_executor():
    executor1 = utils.get_blocking_executor()
    executor2 = utils.get_blocking_executor()
    assert executor1 is executor2

    res = await utils.run_blocking(functools.partial(lambda x: x * 2, 21))
    assert res == 42

    utils.shutdown_blocking_executor(wait=True)
    assert utils._blocking_executor is None

    res2 = await utils.run_blocking(functools.partial(lambda x: x + 1, 10))
    assert res2 == 11
    assert utils._blocking_executor is not None


@pytest.mark.asyncio
async def test_handle_define_attr(mocker):
    sent = []

    async def sendCommandName(name, cmd):
        sent.append((name, cmd))
        return (
            '{"init_done":1,"attr":{"attr1":"","attr2":"","attr3":"test33",'
            '"attr4":"","attr5":"","room":"Wohnzimmer"}}'
        )

    mocker.patch("fhempy.lib.fhem.sendCommandName", sendCommandName)

    class TestClass:
        async def set_attr(self, hash):
            assert self._attr_attr4 == "test4"

    testinstance = TestClass()
    attr_conf = {
        "attr1": {},
        "attr2": {"default": 1, "format": "int"},
        "attr3": {"default": "test3"},
        "attr4": {"default": "test4", "function": "set_attr"},
        "attr5": {"default": "test5", "options": "on,off,test"},
    }
    hash = {"NAME": "test"}
    info = await utils.handle_define_attr(attr_conf, testinstance, hash, {"room": ""})
    assert testinstance._attr_attr1 == ""
    assert testinstance._attr_attr2 == 1
    assert testinstance._attr_attr3 == "test33"
    assert testinstance._attr_attr4 == "test4"
    assert testinstance._attr_attr5 == "test5"
    assert info["init_done"] == 1
    assert info["attr"]["room"] == "Wohnzimmer"
    # attribute list and all values in one roundtrip
    assert len(sent) == 1
    name, cmd = sent[0]
    assert name == "test"
    assert cmd.startswith(
        "setDevAttrList('test', 'attr1 attr2 attr3 attr4 attr5:on,off,test "
        "IODev disable:0,1 '.$readingFnAttributes);;to_json({init_done=>$init_done,"
    )
    assert "'attr3'=>AttrVal('test','attr3','')" in cmd
    assert "'room'=>AttrVal('test','room','')" in cmd


@pytest.mark.asyncio
async def test_handle_attr():
    class TestClass:
        async def set_attr(self, hash):
            assert self._attr_attr4 == "asdf"

    testinstance = TestClass()
    attr_conf = {
        "attr1": {},
        "attr2": {"default": 1, "format": "int"},
        "attr3": {"default": "test3"},
        "attr4": {"default": "test4", "function": "set_attr"},
        "attr5": {"default": "test5", "options": "on,off,test"},
    }
    hash = {"NAME": "test"}
    # set new value
    await utils.handle_attr(
        attr_conf, testinstance, hash, ["set", "test", "attr1", "NEWVALUE"], {}
    )
    assert testinstance._attr_attr1 == "NEWVALUE"

    # set integer
    await utils.handle_attr(
        attr_conf, testinstance, hash, ["set", "test", "attr2", "2"], {}
    )
    assert testinstance._attr_attr2 == 2

    # del attribute
    await utils.handle_attr(
        attr_conf, testinstance, hash, ["del", "test", "attr2", ""], {}
    )
    assert testinstance._attr_attr2 == 1

    await utils.handle_attr(
        attr_conf, testinstance, hash, ["set", "test", "attr4", "asdf"], {}
    )
    assert testinstance._attr_attr4 == "asdf"


def test_flatten_json():
    json = {"asdf": {"nested": {"nested2": "x"}}}
    flat_json = utils.flatten_json(json)
    for element in flat_json:
        assert element == "asdf_nested_nested2"
        assert flat_json[element] == "x"


def test_convert2format():
    listdef = {"format": "int"}
    newval = utils.convert2format("3", listdef)
    assert newval == 3

    listdef = {"format": "int"}
    newval = utils.convert2format("3", listdef)
    assert newval == 3
    assert isinstance(newval, int) == True

    listdef = {"format": "str"}
    newval = utils.convert2format("3", listdef)
    assert newval == "3"
    assert isinstance(newval, str) == True

    listdef = {"format": "float"}
    newval = utils.convert2format("3", listdef)
    assert newval == 3.0
    assert isinstance(newval, float) == True

    listdef = {}
    newval = utils.convert2format("3", listdef)
    assert newval == "3"

    listdef = {}
    newval = utils.convert2format(3, listdef)
    assert newval == 3


@pytest.mark.asyncio
async def test_handle_set():
    set_list_conf = {
        "mode": {
            "args": ["mode"],
            "argsh": ["mode"],
            "params": {"mode": {"optional": False}},
            "options": "eco,comfort",
        },
        "desiredTemp": {"args": ["temperature"], "options": "slider,10,1,30"},
        "holidayMode": {
            "args": ["temperature", "till", "end"],
            "params": {"till": {"default": "31.12.2030"}, "end": {"default": "23:59"}},
        },
        "on": {
            "args": ["seconds"],
            "params": {"seconds": {"optional": True, "format": "int"}},
        },
        "off": {},
    }

    newstate = None

    class TestClass:
        def __init__(self):
            pass

        async def set_on(self, hash, params):
            nonlocal newstate
            if len(params) == 0:
                newstate = "on"
            else:
                newstate = params

        async def set_off(self, hash, params):
            assert hash["NAME"] == "testhash"
            nonlocal newstate
            newstate = "off"

        async def set_mode(self, hash, params):
            nonlocal newstate
            newstate = params

        async def set_holidayMode(self, hash, params):
            nonlocal newstate
            newstate = params

    testhash = {"NAME": "testhash", "FHEMPYTYPE": "testtype"}

    testinstance = TestClass()
    retval = await utils.handle_set(
        set_list_conf, testinstance, testhash, ["testhash"], {}
    )
    assert (
        retval
        == "Unknown argument ?, choose one of mode:eco,comfort desiredTemp:slider,10,1,30 holidayMode on off:noArg"
    )

    retval = await utils.handle_set(
        set_list_conf, testinstance, testhash, ["testhash", "?"], {}
    )
    assert (
        retval
        == "Unknown argument ?, choose one of mode:eco,comfort desiredTemp:slider,10,1,30 holidayMode on off:noArg"
    )

    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "mode"],
        {},
    )
    assert retval == "Required argument mode missing."

    retval = await utils.handle_set(
        set_list_conf, testinstance, testhash, ["testhash", "nopossiblecommand"], {}
    )
    assert retval == "Command not available for this device."

    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "off", "toomanyarguments"],
        {},
    )
    assert retval == "Too many parameters provided: toomanyarguments"

    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "off"],
        {},
    )
    assert newstate == "off"

    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "mode", "eco"],
        {},
    )
    assert newstate == {"mode": "eco"}

    newstate = None
    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "mode"],
        {"mode": "eco"},
    )
    assert newstate == {"mode": "eco"}

    newstate = None
    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "mode", "nonexistent"],
        {},
    )
    assert retval == None
    assert newstate == {"mode": "nonexistent"}

    newstate = None
    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "holidayMode", "21"],
        {},
    )
    assert retval == None
    assert newstate == {"till": "31.12.2030", "end": "23:59", "temperature": "21"}

    newstate = None
    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "holidayMode", "21", "31.12.2040", "23:38"],
        {},
    )
    assert retval == None
    assert newstate == {"till": "31.12.2040", "end": "23:38", "temperature": "21"}

    newstate = None
    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "on"],
        {},
    )
    assert retval == None
    assert newstate == "on"

    newstate = None
    retval = await utils.handle_set(
        set_list_conf,
        testinstance,
        testhash,
        ["testhash", "on", "300"],
        {},
    )
    assert retval == None
    assert newstate == {"seconds": 300}


def test_to_float():
    assert utils.to_float("12.5") == 12.5
    assert utils.to_float(3) == 3.0
    assert utils.to_float("off") == 0.0
    assert utils.to_float(None) == 0.0
    assert utils.to_float("", default=1.0) == 1.0


@pytest.mark.asyncio
async def test_readings_float(mocker):
    from tests.utils import mock_fhem

    mock_fhem.mock_module(mocker)
    mock_fhem.readings["floatdev"] = {"energy": "off", "power": "12.5"}
    assert await utils.readings_float("floatdev", "energy") == 0.0
    assert await utils.readings_float("floatdev", "power") == 12.5
    assert await utils.readings_float("floatdev", "missing", 3.0) == 3.0
    mock_fhem.readings.pop("floatdev")


def test_remove_special_charachters():
    assert (
        utils.remove_special_charachters("Grüße aus Köln, Äpfel & Öfen!")
        == "Gruesse aus Koeln, Aepfel & Oefen!"
    )
    assert utils.remove_special_charachters("(\"test`quote')") == "testquote"
    assert utils.remove_special_charachters("plain_string_123") == "plain_string_123"


def test_gen_reading_name():
    assert utils.gen_reading_name("Temperatur (Küche)") == "temperatur_kueche"
    assert (
        utils.gen_reading_name("Total-Energy Consumption") == "total_energy_consumption"
    )


def test_gen_fhemdev_name():
    assert (
        utils.gen_fhemdev_name("Wohnzimmer:Licht (Decke)") == "Wohnzimmer_Licht_Decke"
    )


@pytest.mark.asyncio
async def test_endless_loops_do_not_block_the_pool(monkeypatch):
    # small pool, more endless loops than workers
    utils.shutdown_blocking_executor(wait=True)
    monkeypatch.setattr(utils, "BLOCKING_MAX_WORKERS", 2)
    stop = threading.Event()
    started = threading.Semaphore(0)

    def endless():
        started.release()
        stop.wait(10)
        return "stopped"

    loops = [
        asyncio.create_task(utils.run_blocking_thread(functools.partial(endless)))
        for _ in range(3)
    ]
    try:
        for _ in range(3):
            assert await asyncio.to_thread(started.acquire, True, 5)
        res = await asyncio.wait_for(
            utils.run_blocking(functools.partial(lambda: "pool free")), 5
        )
        assert res == "pool free"
        assert utils.get_blocking_executor()._max_workers == 2
    finally:
        stop.set()
        utils.shutdown_blocking_executor(wait=True)
    assert await asyncio.gather(*loops) == ["stopped"] * 3


def test_error_logger_logs_once(caplog):
    import logging

    logger = logging.getLogger("test_error_logger")
    errors = utils.ErrorLogger(logger)
    with caplog.at_level(logging.DEBUG, logger="test_error_logger"):
        for _ in range(3):
            try:
                raise ConnectionRefusedError("refused")
            except Exception:
                errors.failed("Failed to update")
        errors.success()
        errors.success()

    records = [(r.levelname, r.getMessage(), r.exc_info) for r in caplog.records]
    assert records == [
        ("WARNING", "Failed to update: ConnectionRefusedError: refused", None),
        ("DEBUG", "Failed to update: ConnectionRefusedError: refused", None),
        ("DEBUG", "Failed to update: ConnectionRefusedError: refused", None),
        ("INFO", "Works again after 0s and 3 failed attempts: Failed to update", None),
    ]


def test_error_logger_traceback_for_unexpected_errors(caplog):
    import logging

    logger = logging.getLogger("test_error_logger2")
    errors = utils.ErrorLogger(logger)
    with caplog.at_level(logging.DEBUG, logger="test_error_logger2"):
        try:
            raise KeyError("missing")
        except Exception:
            errors.failed("Failed to update readings", key="readings")
        try:
            raise asyncio.TimeoutError()
        except Exception:
            errors.failed("Failed to connect", key="connect")

    assert caplog.records[0].levelname == "ERROR"
    assert caplog.records[0].exc_info is not None
    assert caplog.records[1].getMessage() == "Failed to connect: TimeoutError"
    assert errors.is_failing("readings")
    assert not errors.is_failing()


@pytest.mark.asyncio
async def test_http_get_runs_in_thread(monkeypatch):
    loop_thread = threading.get_ident()
    calls = []

    def fake_get(url, headers, timeout):
        calls.append((url, headers, timeout, threading.get_ident()))
        return b"body"

    monkeypatch.setattr(utils, "_http_get", fake_get)
    assert await utils.http_get("https://example.org/x", {"A": "b"}, 5) == b"body"
    url, headers, timeout, thread = calls[0]
    assert (url, headers, timeout) == ("https://example.org/x", {"A": "b"}, 5)
    assert thread != loop_thread


@pytest.mark.asyncio
async def test_http_get_only_https():
    with pytest.raises(ValueError):
        await utils.http_get("file:///etc/passwd")


def test_convert2format_empty_array():
    """rct_power warned 'Unknown RCT object , skipping it' for the empty
    default of attr device_readings"""
    listdef = {"format": "array"}
    assert utils.convert2format("", listdef) == []
    assert utils.convert2format("a, b,,c", listdef) == ["a", "b", "c"]
