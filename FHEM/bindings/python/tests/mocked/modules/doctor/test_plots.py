import datetime
import json
import os

import pytest

from fhempy.lib.doctor import checks, doctor, plots
from tests.utils import mock_fhem

NOW = datetime.datetime(2026, 12, 20, 12, 0)


def write(path, device, days):
    """one line per day, days: how long ago"""
    with path.open("a") as handle:
        for ago in sorted(days, reverse=True):
            day = NOW - datetime.timedelta(days=ago)
            handle.write(f"{day:%Y-%m-%d}_10:00:00 {device} temperature: 21.5\n")


@pytest.fixture
def logs(tmp_path):
    (tmp_path / "log").mkdir()
    write(tmp_path / "log" / "t-2025.log", "old", [400])
    write(tmp_path / "log" / "t-2026.log", "old", [200])
    write(tmp_path / "log" / "t-2026.log", "lamp", range(60))
    return tmp_path


def plot(tmp_path, arg, file="CURRENT", attrs=None, **source):
    current = tmp_path / "log" / "t-2026.log"
    src = {
        "type": "FileLog",
        "arg": arg,
        "logfile": "./log/t-%Y.log",
        "current": "./log/t-2026.log",
        "size": current.stat().st_size if current.exists() else None,
        **source,
    }
    return {
        "DEF": f"log:x:{file}",
        "file": file,
        "attrs": attrs or {},
        "src": {"log": src},
    }


def empty(tmp_path, **items):
    return set(plots.empty({"cwd": str(tmp_path), "plots": items}, 90, NOW))


OLD = r"4:old.temperature\x3a:0:"
LAMP = r"4:lamp.temperature\x3a::"


def test_plots_without_data(logs):
    assert empty(
        logs,
        lamp=plot(logs, LAMP),
        # one line of the plot has data
        both=plot(logs, OLD + " " + LAMP),
        old=plot(logs, OLD),
        never=plot(logs, "4:gone.x::"),
        # the plot shows a year / two years, there is old data
        year=plot(logs, OLD, attrs={"fixedrange": "year"}),
        never_year=plot(logs, "4:gone.x::", attrs={"fixedrange": "2years"}),
        # a fixed file has no period
        fixed=plot(logs, OLD, file="t-2025.log"),
        fixed_gone=plot(logs, LAMP, file="t-2025.log"),
    ) == {"old", "never", "never_year", "fixed_gone"}


def test_what_cant_be_checked_is_not_listed(logs):
    gone = "4:gone.x::"
    assert (
        empty(
            logs,
            db=plot(logs, gone, type="DbLog"),
            regexp=plot(logs, "4:gone(::"),
            placeholder=plot(logs, "4:%device%.x::"),
            spec=plot(logs, "4:<SPEC1>.x::"),
            reformat=plot(logs, gone, reformat="fn"),
            offset=plot(logs, gone, attrs={"fixedoffset": "-5"}),
            start=plot(logs, gone, attrs={"startDate": "2020-01-01"}),
            dates=plot(logs, gone, attrs={"fixedrange": "2020-01-01 2020-02-01"}),
            # FHEM on another computer: other file, no folder
            other=plot(logs, gone, size=10**9),
            folder=plot(logs, gone, current="./nolog/t-2026.log"),
            archive=plot(logs, gone, archive="./gone"),
        )
        == set()
    )


def test_young_log_and_missing_log(tmp_path):
    (tmp_path / "log").mkdir()
    # no log file at all: nothing to show
    assert empty(tmp_path, a=plot(tmp_path, LAMP)) == {"a"}
    write(tmp_path / "log" / "t-2026.log", "other", range(3))
    assert empty(tmp_path, a=plot(tmp_path, LAMP)) == set()
    # other time format (attr outputFormat)
    (tmp_path / "log" / "t-2026.log").write_text("20.12.2026 lamp x: 1\n")
    assert empty(tmp_path, a=plot(tmp_path, "4:gone::")) == set()


def test_big_files(logs, monkeypatch):
    monkeypatch.setattr(plots, "PAUSE", 0)
    items = {"lamp": plot(logs, LAMP), "old": plot(logs, OLD)}
    # lines cut by a chunk are put together again
    monkeypatch.setattr(plots, "CHUNK", 37)
    assert empty(logs, **items) == {"old"}
    with (logs / "log" / "t-2026.log").open("rb") as handle:
        lines = [
            line
            for part in plots.lines_backwards(handle, {"left": 10**6})
            for line in part
        ]
    text = (logs / "log" / "t-2026.log").read_text().splitlines()
    assert [line for line in lines if line] == text[::-1]
    # not everything read: unknown, not listed
    monkeypatch.setattr(plots, "MAX_BYTES", 100)
    assert empty(logs, **items) == set()


def test_finding():
    infos = {
        "p": {"NAME": "p", "TYPE": "SVG", "DEF": "log:x:CURRENT"},
        "changed": {"NAME": "changed", "TYPE": "SVG", "DEF": "log:y:CURRENT"},
    }
    found = checks.no_data_findings(
        {"p": "log:x:CURRENT", "changed": "log:x:CURRENT", "deleted": "x"},
        infos,
        {"p", "changed", "log"},
        "EN",
    )
    assert [f["id"] for f in found] == ["no_data:p"]
    assert found[0]["title"] == "Plot p has no data"
    assert found[0]["level"] == "info"
    assert {"delete": "p"} in found[0]["fixes"]


def filelog(tmp_path, lines=0, time="", **values):
    current = tmp_path / "log" / "t-2026.log"
    return {
        "DEF": "./log/t-%Y.log x",
        "logfile": "./log/t-%Y.log",
        "current": "./log/t-2026.log",
        "size": current.stat().st_size if current.exists() else None,
        "archive": "",
        "lines": lines,
        "time": time,
        **values,
    }


def quiet(tmp_path, **logs):
    return plots.quiet_logs({"cwd": str(tmp_path), "logs": logs}, 90, NOW)


def age(path, days):
    stamp = (NOW - datetime.timedelta(days=days)).timestamp()
    os.utime(path, (stamp, stamp))


def test_quiet_logs(tmp_path):
    folder = tmp_path / "log"
    folder.mkdir()
    # lines were written: the reading tells when
    found = quiet(
        tmp_path,
        old=filelog(tmp_path, 5, "2026-06-01 10:00:00"),
        new=filelog(tmp_path, 5, "2026-12-01 10:00:00"),
    )
    assert set(found) == {"old"} and found["old"]["last"] == "2026-06-01 10:00:00"
    # no line since the change of the file: its time says nothing
    now = str(NOW)
    (folder / "t-2025.log").write_text("line")
    (folder / "t-2026.log").write_text("")
    age(folder / "t-2025.log", 20)
    age(folder / "t-2026.log", 1)
    assert quiet(tmp_path, a=filelog(tmp_path, 0, now)) == {}
    age(folder / "t-2025.log", 200)
    found = quiet(tmp_path, a=filelog(tmp_path, 0, now))
    assert found["a"]["written"] and found["a"]["last"].startswith("2026-06-03")
    # never a line, but a file for long
    (folder / "t-2025.log").write_text("")
    age(folder / "t-2025.log", 200)
    assert quiet(tmp_path, a=filelog(tmp_path, 0, now))["a"]["written"] is False
    # new log, log of another computer
    (folder / "t-2025.log").unlink()
    assert quiet(tmp_path, a=filelog(tmp_path, 0, now)) == {}
    assert quiet(tmp_path, a=filelog(tmp_path, 0, now, current="./no/t.log")) == {}


def test_quiet_log_finding():
    infos = {
        "log": {"NAME": "log", "TYPE": "FileLog", "DEF": "f x"},
        "p": {"NAME": "p", "TYPE": "SVG", "DEF": "log:x:CURRENT"},
    }
    data = {"DEF": "f x", "last": "2026-06-01 10:00:00", "written": True}
    (found,) = checks.quiet_log_findings({"log": data}, infos, "EN", NOW)
    assert found["title"] == "FileLog log hasn't written anything for 6 months"
    assert {"delete": "log"} in found["fixes"]
    assert [u["name"] for u in found["used_by"]] == ["p"]
    data["written"] = False
    (found,) = checks.quiet_log_findings({"log": data}, infos, "DE", NOW)
    assert "noch nie" in found["title"]
    assert checks.quiet_log_findings({"log": {**data, "DEF": "y"}}, infos, "EN") == []


@pytest.mark.asyncio
async def test_delete_quiet_log(mocker):
    module = doctor.doctor(mocker.Mock())
    module.hash = {"NAME": "docl"}
    info = {"NAME": "log", "TYPE": "FileLog", "DEF": "f x", "readings": {}}
    entry = {"DEF": "f x", "last": "2020-06-01 10:00:00", "written": True}
    module._devices = {"log": info}
    module.quiet_logs = {"log": entry}
    module._attr_unused_days = None
    mocker.patch.object(
        module,
        "fetch",
        mocker.AsyncMock(return_value={"devices": {"log": info}, "names": ["log"]}),
    )
    mocker.patch.object(module, "check", mocker.AsyncMock())
    send = mocker.patch(
        "fhempy.lib.fhem.sendCommandHash", mocker.AsyncMock(return_value="")
    )
    find = mocker.patch.object(module, "find_quiet_logs", mocker.AsyncMock())
    find.return_value = {}
    assert "not deleted" in await module.set_delete(module.hash, {"name": "log"})
    send.assert_not_called()
    find.return_value = {"log": entry}
    assert await module.set_delete(module.hash, {"name": "log"}) == ""
    assert "CommandDelete" in send.call_args.args[1]


@pytest.mark.asyncio
async def test_check_and_delete(mocker, logs, monkeypatch):
    monkeypatch.chdir(logs)
    mock_fhem.mock_module(mocker)
    mock_fhem.attributes["docp"] = {}
    answer = {"p": plot(logs, "4:gone.x::"), "q": plot(logs, "4:gone.x::")}
    devices = {
        n: {"NAME": n, "TYPE": "SVG", "DEF": "log:x:CURRENT", "readings": {}}
        for n in answer
    }
    commands = []

    async def send(hash, cmd):
        commands.append(cmd)
        if "structChangeHist" in cmd:
            return json.dumps({"devices": devices, "names": ["log", *devices]})
        if "SVG_readgplotfile" in cmd:
            wanted = {n: p for n, p in answer.items() if f"'{n}'" in cmd}
            return json.dumps({"cwd": str(logs), "plots": wanted})
        if "CommandDelete" in cmd:
            devices.pop(cmd.split("'")[1])
        return ""

    mocker.patch("fhempy.lib.fhem.sendCommandHash", send)
    module = doctor.doctor(mocker.Mock())
    module.hash = {"NAME": "docp"}
    module._attr_dead_days = module._attr_unused_days = module._attr_stale_hours = None
    module._attr_language = "EN"
    mocker.patch.object(module, "publish", mocker.AsyncMock())
    mocker.patch.object(module, "save", mocker.AsyncMock())
    mocker.patch.object(module, "history_changed")
    await module.check()
    assert module.findings == []
    await module.check_plots()
    assert [f["id"] for f in module.findings] == ["no_data:p", "no_data:q"]

    assert await module.set_delete(module.hash, {"name": "p"}) == ""
    assert "p" not in devices
    assert [f["id"] for f in module.findings] == ["no_data:q"]
    # data came meanwhile
    answer["q"] = plot(logs, LAMP)
    mocker.patch.object(plots, "shown_since", return_value="2026-01-01")
    assert "not deleted" in await module.set_delete(module.hash, {"name": "q"})
    assert "q" in devices
