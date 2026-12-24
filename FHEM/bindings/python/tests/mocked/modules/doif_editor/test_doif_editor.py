import asyncio
import shutil
import subprocess
import datetime
import json
import logging
import time

import pytest
from tests.utils import mock_fhem
from tests.utils import catalog_fake
from fhempy.lib.core import catalog as device_catalog

from fhempy.lib import fhem
from fhempy.lib.doif_editor import doif_editor as doif_editor_module
from fhempy.lib.doif_editor import evaluate, index, parser, values
from fhempy.lib.doif_editor.doif_editor import (
    decode,
    doif_editor,
    encode,
    parse_sets,
)
from fhempy.lib.doif_editor.history import History
from fhempy.lib.timeline.store import Store

logger = logging.getLogger(__name__)

# definitions in the style of the DOIF commandref, each must come back exactly
DEFINITIONS = [
    '([lamp] eq "on") (set light on) DOELSE (set light off)',
    "([08:00]) (set heating on)\nDOELSEIF ([22:00]) (set heating off)",
    '([06:00-22:00|8] and [motion] eq "motion") (set light on)',
    "## morning\n([07:00|Mo Di Mi Do Fr]) (set blind up)\n"
    "DOELSEIF ## evening\n([{sunset(1800)}]) (set blind down)",
    '([sensor:temperature] > 25 and [?window] eq "closed") (set fan on) DOELSE',
    '([+00:15]) ({Log 3, "every 15 minutes"})',
    '(["^door:open"]) (set push message door, set siren on)',
    '([button:"short"]) (set light toggle)',
    '([#"^window":state:$_ eq "open"] > 0) (set heating eco)'
    " DOELSE (set heating comfort)",
    "([[$SELF:alarm_time]]) (set radio on)",
    "([08:00-20:00,+01:00]) (set pump on-for-timer 300)",
    '([dummy] eq "1")\n  (set a on)\n  (set a off)\nDOELSE\n  (set b on)',
    '(([a] eq "on" or [b] eq "on") and [c:brightness] < 50) (set d on)',
    "(!([07:00-08:00])) (set e off)",
    '{if ([lamp] eq "on") {fhem_set("light on")}}\n'
    'evening {if ([20:00]) {fhem_set("blind down")}}',
    "([lamp]) (setreading $SELF counter 1)",
    '(([outside:temperature]-2) > [inside:temperature] and [door] eq "open")'
    " (set push message close)",
    "([a:power] * 1.5 >= [?b:limit] + 10) (set c off)",
]


@pytest.mark.parametrize("definition", DEFINITIONS)
def test_round_trip(definition):
    rule = parser.parse_rule(definition, {})
    assert rule["error"] == ""
    assert parser.generate_definition(rule) == definition


def test_parse_leaves():
    tree = parser.parse_condition("[07:30] and [?sensor:temperature:d] >= 20")
    assert tree["items"][0] == {"t": "time", "at": {"k": "clock", "v": "07:30"}}
    leaf = tree["items"][1]
    assert leaf["check"] and leaf["dev"] == "sensor" and leaf["fmt"] == "d"
    assert leaf["op"] == ">=" and leaf["value"] == {"k": "number", "v": "20"}
    assert parser.parse_condition("[08:00-22:00|8]")["days"] == "8"
    assert parser.parse_condition("[+00:15]")["t"] == "every"
    sun = parser.parse_condition("[{sunrise(-600)}]")["at"]
    assert sun["k"] == "sun" and sun["event"] == "sunrise" and sun["offset"] == -600
    # unknown expressions stay code
    assert parser.parse_condition("ReadingsNum('x','y',0) > 3")["t"] == "code"


def test_reading_calculation():
    tree = parser.parse_condition(
        '([outside:temperature]-2) > [inside:temperature] and [door] eq "open"'
    )
    assert tree["t"] == "and"
    leaf = tree["items"][0]
    assert leaf["t"] == "cmp" and leaf["dev"] == "outside"
    assert leaf["calc"] == {"op": "-", "v": "2", "sp": False} and leaf["paren"]
    assert leaf["value"]["k"] == "reading" and leaf["value"]["dev"] == "inside"
    right = parser.parse_condition("[a:t] > ([?b:t] + 1)")["value"]
    assert right["calc"]["op"] == "+" and right["check"] and right["paren"]
    # a reading on both sides triggers on both
    triggers, _, _, _ = parser.reads_and_writes(
        {"mode": "fhem", "cases": [{"cond": tree, "blocks": []}]}
    )
    assert ("outside", "temperature") in triggers
    assert ("inside", "temperature") in triggers
    assert evaluate.calculate("25", leaf["calc"]) == 23
    assert evaluate.calculate("3", {"op": "/", "v": "0"}) is None
    assert evaluate.compare(evaluate.calculate("25", leaf["calc"]), ">", "22")


def test_edit_keeps_untouched_parts():
    definition = (
        '## Licht an\n([motion] eq "on"   and [?lux] < 30) (set light on)\n'
        "DOELSE (set light off)"
    )
    attrs = {"wait": "0:120", "cmdpause": "60", "room": "Hall"}
    rule = parser.parse_rule(definition, attrs)
    assert rule["cases"][1]["blocks"][0]["wait"] == "120"
    assert rule["cases"][0]["attrs"] == {"cmdpause": "60"}
    # change only the command of the second case
    rule["cases"][1]["blocks"][0]["cmds"][0]["cmd"] = "dim"
    rule["cases"][1]["blocks"][0]["cmds"][0]["args"] = "10"
    text = parser.generate_definition(rule)
    assert text.startswith('## Licht an\n([motion] eq "on"   and [?lux] < 30)')
    assert text.endswith("(set light dim 10)")
    generated = parser.generate_attrs(rule)
    assert generated["wait"] == "0:120"
    assert generated["cmdpause"] == "60"
    assert generated["room"] == "Hall"


def test_new_rule_and_wait_steps():
    rule = {
        "mode": "fhem",
        "cases": [
            {
                "kind": "if",
                "comment": "Morgens",
                "cond": {
                    "t": "and",
                    "items": [
                        {"t": "time", "at": {"k": "clock", "v": "06:00"}},
                        {
                            "t": "cmp",
                            "check": True,
                            "dev": "regeln",
                            "reading": "Regen",
                            "fmt": "",
                            "op": "<",
                            "value": {"k": "number", "v": "1"},
                        },
                    ],
                },
                "blocks": [
                    {"cmds": [{"t": "set", "dev": "valve", "cmd": "on", "args": ""}]},
                    {
                        "cmds": [
                            {"t": "set", "dev": "valve", "cmd": "off", "args": ""}
                        ],
                        "wait": "[regeln:Dauer_s]",
                    },
                ],
            },
            {"kind": "else", "cond": None, "blocks": [{"cmds": []}], "comment": ""},
        ],
        "attrs": {"do": "always"},
        "tail": "",
    }
    text = parser.generate_definition(rule)
    assert text == (
        "## Morgens\n([06:00] and [?regeln:Regen] < 1) (set valve on) (set valve off)"
        "\nDOELSE ()"
    )
    attrs = parser.generate_attrs(rule)
    assert attrs["wait"] == "0,[regeln:Dauer_s]"
    assert attrs["do"] == "always"
    assert attrs["cmdpause"] is None
    again = parser.parse_rule(text, {k: v for k, v in attrs.items() if v})
    assert again["cases"][0]["blocks"][1]["wait"] == "[regeln:Dauer_s]"


def test_empty_command_blocks_are_valid():
    """() is a valid DOIF block which does nothing (DOELSE () resets the
    state so the case before runs again)"""
    for text in (
        '([lamp] eq "on") (set light on) DOELSE ()',
        '([lamp] eq "on") (set light on)\nDOELSE ()',
        '([lamp] eq "on") () DOELSE (set light off)',
        '([a] eq "1") (set b on) DOELSEIF ([a] eq "2") () DOELSE ()',
        '([lamp] eq "on") (set light on) DOELSE',
    ):
        rule = parser.parse_rule(text, {})
        assert rule["error"] == ""
        assert parser.generate_definition(rule) == text
    rule = parser.parse_rule('([lamp] eq "on") (set light on)', {})
    rule["cases"].append({"kind": "else", "cond": None, "blocks": []})
    assert parser.generate_definition(rule) == (
        '([lamp] eq "on") (set light on)\nDOELSE ()'
    )
    rule["cases"].insert(
        1,
        {
            "kind": "elseif",
            "cond": {"t": "code", "text": '[lamp] eq "x"'},
            "blocks": [],
        },
    )
    assert parser.generate_definition(rule) == (
        '([lamp] eq "on") (set light on)\nDOELSEIF ([lamp] eq "x") ()\nDOELSE ()'
    )


def test_reads_and_writes():
    rule = parser.parse_rule(DEFINITIONS[4], {})
    triggers, checks, writes, _ = parser.reads_and_writes(rule)
    assert triggers == {("sensor", "temperature")}
    assert checks == {("window", "state")}
    assert writes == {"fan": {"on"}}
    perl = parser.parse_rule(DEFINITIONS[14], {})
    _, _, writes, times = parser.reads_and_writes(perl)
    assert writes == {"light": {"on"}, "blind": {"down"}}
    assert times


def test_evaluate():
    now = datetime.datetime(2026, 11, 2, 7, 30)
    ctx = evaluate.Context(
        {("lamp", "state"): (0, "on"), ("sensor", "temperature"): (0, "21.5 °C")}, now
    )
    assert evaluate.eval_tree(ctx, parser.parse_condition('[lamp] eq "on"')) is True
    assert (
        evaluate.eval_tree(ctx, parser.parse_condition("[sensor:temperature] > 25"))
        is False
    )
    assert evaluate.eval_tree(ctx, parser.parse_condition("[07:00-08:00]")) is True
    assert evaluate.eval_tree(ctx, parser.parse_condition("[07:00-08:00|7]")) is False
    rule = parser.parse_rule(DEFINITIONS[0], {})
    assert evaluate.which_case(ctx, rule) == 0
    ctx.values[("lamp", "state")] = (0, "off")
    assert evaluate.which_case(ctx, rule) == 1
    assert evaluate.which_case(ctx, rule, last_case=1) is None


def test_simulate():
    rule = parser.parse_rule(DEFINITIONS[0], {})
    start = datetime.datetime(2026, 11, 1).timestamp()
    events = [
        (start + 10, "lamp", "state", "on"),
        (start + 20, "lamp", "state", "on"),
        (start + 30, "lamp", "state", "off"),
    ]
    executions, unknown = evaluate.simulate(
        rule, events, {}, start, start + 3600, {"latitude": 48.2, "longitude": 16.4}
    )
    assert [e["case"] for e in executions] == [0, 1]
    assert unknown == 0
    timer = parser.parse_rule(DEFINITIONS[1], {})
    executions, _ = evaluate.simulate(
        timer, [], {}, start, start + 2 * 86400, {"latitude": 48.2, "longitude": 16.4}
    )
    assert [e["case"] for e in executions] == [0, 1, 0, 1]


def test_values_receipt():
    value = {
        "title": "Bewässerung",
        "unit": "min",
        "min": "5",
        "max": "40",
        "round": "1",
        "rows": [
            {"op": "start", "amount": {"k": "fixed", "v": 20}},
            {
                "op": "mul",
                "amount": {
                    "k": "source",
                    "source": {
                        "k": "reading",
                        "dev": "weather",
                        "reading": "condition",
                    },
                    "map": {
                        "mode": "values",
                        "values": [
                            {"value": "sunny", "v": 100},
                            {"value": "cloudy", "v": 80},
                        ],
                        "else": 90,
                    },
                },
            },
            {
                "op": "add",
                "amount": {
                    "k": "source",
                    "source": {
                        "k": "reading",
                        "dev": "weather",
                        "reading": "temperature",
                    },
                    "map": {
                        "mode": "steps",
                        "steps": [
                            {"from": "", "to": "15", "v": -5},
                            {"from": "28", "to": "", "v": 10},
                        ],
                        "else": 0,
                    },
                },
            },
            {
                "op": "add",
                "amount": {
                    "k": "source",
                    "source": {
                        "k": "history",
                        "dev": "rain",
                        "reading": "amount",
                        "func": "sum",
                        "hours": 48,
                    },
                    "map": {"mode": "per", "v": -2},
                },
            },
        ],
    }
    readings = {("weather", "condition"): "cloudy", ("weather", "temperature"): "30.2"}
    ctx = {
        "reading": lambda d, r: readings.get((d, r)),
        "now": datetime.datetime(2026, 7, 1, 6, 0),
        "history": lambda d, r, f, h: 1.5,
        "input": lambda name: None,
        "value": lambda name: None,
    }
    result, steps = values.compute(value, ctx)
    # 20 × 80 % = 16, + 10 = 26, - 2 × 1.5 = 23
    assert result == 23
    assert [step["result"] for step in steps] == [20, 16, 26, 23]
    assert values.readings_of(value, result) == {
        "Bewaesserung": "23",
        "Bewaesserung_s": "1380",
    }
    readings[("weather", "condition")] = "sunny"
    readings[("weather", "temperature")] = "40"
    assert values.compute(value, ctx)[0] == 27
    del readings[("weather", "temperature")]
    assert values.compute(value, ctx)[0] is None
    linear = {"mode": "linear", "points": [[10, 0], [30, 100]]}
    assert values.map_value(linear, "20") == 50
    assert values.map_value(linear, "40") == 100
    assert values._in_step(23, {"from": "22", "to": "6"})


def doif(name, definition, attrs=None, readings=None, times=None):
    return {
        "NAME": name,
        "TYPE": "DOIF",
        "DEF": definition,
        "attrs": attrs or {},
        "readings": readings or {},
        "times": times or {},
    }


def test_index_health_and_box():
    rules = [
        doif(
            "di_on",
            '([motion] eq "on") (set light on)',
            times={"cmd": "2026-11-02 08:00:00"},
        ),
        doif(
            "di_off",
            "([22:00]) (set light off)",
            readings={"timer_01_c01": "02.11.2026 22:00:00"},
            times={"cmd": "2026-11-01 22:00:00"},
        ),
        doif("di_a", '([x] eq "on") (set y on) DOELSE (set y off)'),
        doif("di_b", '([y] eq "on") (set x off) DOELSE (set x on)'),
        doif("di_c", '([missing_dev] eq "on") (set light on) DOELSE (set light off)'),
        {
            "NAME": "n_door",
            "TYPE": "notify",
            "DEF": "door:open set siren on",
            "attrs": {},
        },
        {
            "NAME": "n_door2",
            "TYPE": "notify",
            "DEF": "door:open set siren on",
            "attrs": {},
        },
    ]
    devices = [
        {"NAME": n, "TYPE": "dummy", "attrs": {"room": "Hall"}}
        for n in ("motion", "light", "x", "y", "door", "siren")
    ]
    idx = index.Index(
        rules, devices, editor="regeln", values=[{"name": "Unused", "title": "Unused"}]
    )
    now = datetime.datetime(2026, 11, 2, 12, 0).timestamp()
    findings = idx.health(now=now)
    kinds = {(f["kind"], tuple(f["rules"])) for f in findings}
    assert ("conflict", ("di_c", "di_off", "di_on")) in kinds
    assert ("loop", ("di_a", "di_b")) in kinds
    assert ("missing", ("di_c",)) in kinds
    assert ("duplicate", ("n_door", "n_door2")) in kinds
    assert any(f["kind"] == "unused_value" for f in findings)
    box = idx.device_box("light")
    assert [c["rule"] for c in box["controls"]] == ["di_c", "di_off", "di_on"]
    assert box["conflict"]
    assert [u["rule"] for u in idx.device_box("door")["uses"]] == ["n_door", "n_door2"]
    graph = idx.graph("device", "light")
    assert {n["id"] for n in graph["nodes"]} >= {
        "rule:di_on",
        "dev:light",
        "dev:motion",
    }
    plan = idx.plan(datetime.datetime(2026, 11, 2, 12, 0))
    assert plan[0]["rule"] == "di_off" and plan[0]["future"]
    assert plan[0]["writes"] == ["set light off"]


def test_precedence():
    loser = parser.parse_rule(
        '([motion] eq "on") (set light on) DOELSE (set light off)', {}
    )
    winner = parser.parse_rule("([22:00]) (set light off)", {})
    numbers = index.cases_writing(winner, "light")
    assert numbers == [1]
    assert index.add_precedence(loser, "di_night", numbers, "light") == 1
    assert parser.generate_definition(loser) == (
        '([motion] eq "on" and [?di_night:cmd_nr] != 1) (set light on)'
        " DOELSE (set light off)"
    )


def test_history(tmp_path):
    path = str(tmp_path / "tl.db")
    store = Store(path)
    store.open()
    now = datetime.datetime.now().timestamp()
    hour = int(now // 3600 * 3600)
    store.add(
        [
            (now - 7200, "lamp", "state", "on", "story", "light"),
            (now - 3600, "lamp", "state", "off", "story", "light"),
        ],
        {(hour - 3600, "rain", "amount"): ["climate", 1.0, 2.0, 3.0, 2, "2"]},
        {},
    )
    store.close()
    history = History(path)
    assert history.available()
    rows = history.events([("lamp", "state")], now - 86400, now)
    assert [row[3] for row in rows] == ["on", "off"]
    before = history.values_before([("lamp", "state")], now - 3000)
    assert before[("lamp", "state")][1] == "off"
    assert history.aggregate("lamp", "state", "count", 24, now) == 2
    assert history.aggregate("rain", "amount", "sum", 24, now) == 3.0
    assert 3500 < history.aggregate("lamp", "state", "since", 24, now) < 3700
    history.close()


def test_helpers():
    assert parse_sets("on:noArg off:noArg dim:slider,0,1,100 ?") == [
        {"cmd": "on", "options": "noArg"},
        {"cmd": "off", "options": "noArg"},
        {"cmd": "dim", "options": "slider,0,1,100"},
    ]
    token = encode({"a": "ä?>"})
    assert "=" not in token and "+" not in token and "/" not in token
    assert decode(token) == {"a": "ä?>"}
    with pytest.raises(ValueError):
        decode("not base64!")
    assert values.reading_name("Kochzeit Eier") == "Kochzeit_Eier"
    assert values.reading_name("Bewässerung") == "Bewaesserung"


EDITOR_DEVICES = {
    "motion": {
        "NAME": "motion",
        "TYPE": "dummy",
        "readings": {"state": "off"},
        "attrs": {},
    },
    "light": {
        "NAME": "light",
        "TYPE": "dummy",
        "readings": {"state": "off"},
        "attrs": {},
        "sets": "on off",
    },
}


class FakeFhem:
    def __init__(self):
        self.commands = []
        self.rules = {
            "di_light": doif(
                "di_light",
                '([motion] eq "on") (set light on) DOELSE (set light off)',
                attrs={"wait": "0:120", "room": "Hall"},
                readings={"cmd": "cmd_2", "state": "cmd_2"},
            )
        }

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if catalog_fake.is_catalog(cmd):
            return catalog_fake.answer(cmd, EDITOR_DEVICES)
        if "my %t = map" in cmd:
            return json.dumps(
                {
                    k: v
                    for k, v in self.rules.items()
                    if f"'{k}'" in cmd or "keys %defs" in cmd
                }
            )
        if "getAllSets" in cmd or "'webCmd'" in cmd:
            return json.dumps(EDITOR_DEVICES)
        if "my @r" in cmd:
            return json.dumps([["motion", "state", "on", 0]])
        if "-temporary" in cmd:
            return "ok"
        if "FHEMPYTYPE} // '') eq 'timeline'" in cmd:
            return ""
        if "while (defined($defs{$n}))" in cmd:
            return "di_new"
        if "CommandRename" in cmd:
            return getattr(self, "send_answer", "")
        return ""


def b64(data):
    return encode(data)


@pytest.mark.asyncio
async def test_module(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("regeln", None)
    mock_fhem.attributes["regeln"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    mocker.patch.object(fhem, "CommandDeleteReading", mocker.AsyncMock())
    module = doif_editor(logger)
    hash = {"NAME": "regeln", "FHEMPYTYPE": "doif_editor"}
    assert await module.Define(hash, ["regeln", "fhempy", "doif_editor"], {}) is None
    for _ in range(100):
        if mock_fhem.readings["regeln"].get("state") == "ready":
            break
        await asyncio.sleep(0.05)
    assert mock_fhem.readings["regeln"]["state"] == "ready"
    assert any(
        "FWEXT" in c and "doif_editor_inject.js?editor=regeln" in c
        for c in fake.commands
    )

    overview = json.loads(await module.get_overview(hash, {}))
    assert [r["name"] for r in overview["rules"]] == ["di_light"]
    page = module.get_page(hash, {})
    assert 'id="fhempyRegeln"' in page and "rg-sk" in page
    assert 'fhempyRegeln("regeln")' in page
    # the device list comes from the cache built at start
    await module._catalog_task
    catalog = json.loads(await module.get_catalog(hash, {}))
    assert [d["name"] for d in catalog["devices"]] == ["light", "motion"]
    rule = json.loads(await module.get_rule(hash, {"rule": "di_light"}))
    model = rule["model"]
    assert model["cases"][1]["blocks"][0]["wait"] == "120"

    now = json.loads(await module.get_now(hash, {"data": b64({"model": model})}))
    assert now["case"] == 0
    assert now["last_case"] == 1
    assert now["assumed"] is False
    # what if: the motion sensor reports off
    now = json.loads(
        await module.get_now(
            hash,
            {"data": b64({"model": model, "assume": [["motion", "state", "off"]]})},
        )
    )
    assert now["case"] == 1
    assert now["assumed"] is True
    assert now["blocked"] is True

    model["cases"][0]["blocks"][0]["cmds"][0]["args"] = "60"
    model["cases"][0]["blocks"][0]["cmds"][0]["cmd"] = "dim"
    result = json.loads(
        await module.set_save(
            hash,
            {
                "data": b64(
                    {"name": "di_light", "type": "DOIF", "model": model, "rid": "r1"}
                )
            },
        )
    )
    reply = json.loads(await module.get_reply(hash, {"rid": "r1"}))
    assert json.loads(reply["reply"]) == result
    assert json.loads(await module.get_reply(hash, {"rid": "r1"})) == {"pending": True}
    assert result == {"ok": True, "name": "di_light"}
    save = [c for c in fake.commands if "-temporary" in c][-1]
    assert "(set light dim 60) DOELSE (set light off)" in save
    # attributes are only written when they differ, room is not managed
    assert "if (AttrVal('di_light', 'wait', '\\x00') ne '0:120')" in save
    assert "di_light room" not in save
    if shutil.which("perl"):
        # the generated Perl must compile
        check = subprocess.run(
            ["perl", "-c", "-e", save], capture_output=True, text=True
        )
        assert check.returncode == 0, check.stderr
    versions = json.loads(await module.get_versions(hash, {"rule": "di_light"}))[
        "versions"
    ]
    assert [v["note"] for v in versions] == ["before", "editor"]

    value = {
        "title": "Kochzeit",
        "unit": "min",
        "rows": [
            {"op": "start", "amount": {"k": "fixed", "v": 8}},
            {
                "op": "add",
                "amount": {
                    "k": "source",
                    "source": {"k": "input", "name": "Extra"},
                    "map": {"mode": "direct"},
                },
            },
        ],
    }
    assert json.loads(
        await module.set_input_save(
            hash,
            {
                "data": b64(
                    {"input": {"title": "Extra", "kind": "number", "default": "2"}}
                )
            },
        )
    )["ok"]
    assert json.loads(
        await module.set_value_save(hash, {"data": b64({"value": value})})
    )["ok"]
    assert mock_fhem.readings["regeln"]["Kochzeit"] == "10"
    assert mock_fhem.readings["regeln"]["Kochzeit_s"] == "600"
    await module.set_input(hash, {"name": "Extra", "value": "4"})
    assert mock_fhem.readings["regeln"]["Kochzeit"] == "12"
    preview = json.loads(
        await module.get_value_preview(hash, {"data": b64({"value": value})})
    )
    assert preview["text"] == "12"
    stored = json.loads(
        (tmp_path / ".fhempy" / "doif_editor" / "regeln.json").read_text()
    )
    assert stored["values"][0]["name"] == "Kochzeit"

    template = {
        "cases": [
            {
                "kind": "if",
                "cond": {"t": "cmp", "dev": "", "op": "eq", "_slot": "motion"},
                "blocks": [{"cmds": [{"t": "set", "dev": "", "cmd": "on"}]}],
            }
        ],
        "attrs": {"do": "resetwait"},
    }
    saved = json.loads(
        await module.set_template_save(
            hash, {"data": b64({"title": "Flurlicht", "model": template})}
        )
    )
    assert saved == {"ok": True, "id": "Flurlicht"}
    assert (
        await module.set_template_save(hash, {"data": b64({"title": "", "model": {}})})
        == "title and model needed"
    )
    stored = json.loads(
        (tmp_path / ".fhempy" / "doif_editor" / "regeln.json").read_text()
    )
    assert stored["templates"][0]["model"]["attrs"] == {"do": "resetwait"}
    await module.set_template_delete(hash, {"id": "Flurlicht"})
    assert module.data["templates"] == []

    simulate = json.loads(
        await module.get_simulate(hash, {"data": b64({"model": model})})
    )
    assert simulate["error"] == "no_history"
    await module.Undefine(hash)
    if shutil.which("perl"):
        for cmd in set(fake.commands):
            check = subprocess.run(
                ["perl", "-c", "-e", cmd], capture_output=True, text=True
            )
            assert check.returncode == 0, cmd + "\n" + check.stderr


@pytest.mark.asyncio
async def test_catalog_slow_fhem(mocker, tmp_path, monkeypatch):
    """FHEM waits only 3s for a get: a slow device list answers pending, the
    page asks again and gets the list built in the background"""
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    fake = FakeFhem()
    slow = {"on": True}

    async def send(hash, cmd):
        if ("getAllSets" in cmd or catalog_fake.is_catalog(cmd)) and slow["on"]:
            await asyncio.sleep(0.3)
        return await fake.send(hash, cmd)

    mocker.patch.object(fhem, "sendCommandHash", send)
    mocker.patch.object(doif_editor_module, "CATALOG_WAIT", 0.05)
    module = doif_editor(logger)
    module.hash = {"NAME": "regeln"}
    hash = module.hash
    assert json.loads(await module.get_catalog(hash, {})) == {"pending": True}
    await module._catalog_task
    catalog = json.loads(await module.get_catalog(hash, {}))
    assert len(catalog["devices"]) == 2

    # FHEM answered no JSON: nothing cached, asked again next time
    module._catalog = None
    device_catalog.get().reset()
    slow["on"] = False
    mocker.patch.object(fhem, "sendCommandHash", mocker.AsyncMock(return_value="error"))
    assert json.loads(await module.get_catalog(hash, {})) == {"pending": True}
    assert module._catalog is None


@pytest.mark.asyncio
async def test_overview_slow_fhem(mocker, tmp_path, monkeypatch):
    """Right after a start the overview takes longer than FHEM waits for a
    get: it answers pending (never an empty rule list), the page asks again
    and gets the overview built in the background"""
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    fake = FakeFhem()
    slow = {"on": True}

    async def send(hash, cmd):
        if "my %t = map" in cmd and slow["on"]:
            await asyncio.sleep(0.3)
        return await fake.send(hash, cmd)

    mocker.patch.object(fhem, "sendCommandHash", send)
    mocker.patch.object(doif_editor_module, "OVERVIEW_WAIT", 0.05)
    module = doif_editor(logger)
    module.hash = {"NAME": "regeln"}
    hash = module.hash
    assert json.loads(await module.get_overview(hash, {})) == {"pending": True}
    # asking again doesn't start a second build
    task = module._overview_task
    assert json.loads(await module.get_overview(hash, {})) == {"pending": True}
    assert module._overview_task is task
    await task
    overview = json.loads(await module.get_overview(hash, {}))
    assert [r["name"] for r in overview["rules"]] == ["di_light"]

    # unchanged: answered right away from the last build
    calls = []
    original = fhem.sendCommandHash

    async def counting(hash, cmd):
        calls.append(cmd)
        return await original(hash, cmd)

    mocker.patch.object(fhem, "sendCommandHash", counting)
    overview = json.loads(await module.get_overview(hash, {}))
    assert [r["name"] for r in overview["rules"]] == ["di_light"]
    assert calls == []
    mocker.patch.object(fhem, "sendCommandHash", send)

    # a rule was deleted: the next get waits for a new overview
    slow["on"] = False
    fake.rules = {}
    module.handle_global("DELETED di_light")
    overview = json.loads(await module.get_overview(hash, {}))
    assert overview["rules"] == []

    # FHEM didn't answer: an error the page retries, not "no rules"
    mocker.patch.object(
        fhem, "sendCommandHash", mocker.AsyncMock(return_value=fhem.NoAnswer("x"))
    )
    module.handle_global('DEFINED di_new DOIF ([a] eq "on") (set b on)')
    overview = json.loads(await module.get_overview(hash, {}))
    assert overview["retry"] is True and "rules" not in overview


def test_gets_answer_pending_before_slow_reply_log():
    """A get that waits for a background build must answer pending well
    before fhempy logs the reply as slow (error)"""
    from fhempy.lib import fhem_pythonbinding

    limit = fhem_pythonbinding.SLOW_REPLY_MS / 1000 * 0.9
    assert doif_editor_module.OVERVIEW_WAIT < limit
    assert doif_editor_module.CATALOG_WAIT < limit


@pytest.mark.asyncio
async def test_overview_is_refreshed_in_the_background(mocker, tmp_path, monkeypatch):
    """An overview older than OVERVIEW_REFRESH is still answered right away,
    the next get gets the rebuilt one; a set of the page invalidates it"""
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    module = doif_editor(logger)
    module.hash = {"NAME": "regeln"}
    hash = module.hash
    first = await module.get_overview(hash, {})
    assert json.loads(first)["rules"]

    # older than OVERVIEW_REFRESH: old answer, rebuild in the background
    generation, built, text = module._overview
    module._overview = (
        generation,
        built - doif_editor_module.OVERVIEW_REFRESH - 1,
        text,
    )
    assert await module.get_overview(hash, {}) == text
    await module._overview_task
    assert module._overview[1] > built - 1

    # too old: not answered any more, built again
    module._overview = (
        generation,
        built - doif_editor_module.OVERVIEW_MAX_AGE - 1,
        "old",
    )
    assert await module.get_overview(hash, {}) != "old"

    # a set of the page (e.g. value saved) is shown by the next overview
    generation = module._overview_generation
    await module.Set(hash, ["regeln", "?"], {})
    assert module._overview_generation == generation
    await module.Set(hash, ["regeln", "unknown_cmd"], {})
    assert module._overview_generation == generation + 1


@pytest.mark.asyncio
async def test_device_box_never_waits_for_a_slow_index(mocker, tmp_path, monkeypatch):
    """The box on device pages built the index of all rules (seconds on a
    Raspberry Pi) when it was older than 30s: it answers pending without an
    index and from the previous one while a new one is built"""
    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    fake = FakeFhem()
    slow = {"on": True}

    async def send(hash, cmd):
        if "my %t = map" in cmd and slow["on"]:
            await asyncio.sleep(0.3)
        return await fake.send(hash, cmd)

    mocker.patch.object(fhem, "sendCommandHash", send)
    mocker.patch.object(doif_editor_module, "INDEX_WAIT", 0.05)
    module = doif_editor(logger)
    module.hash = {"NAME": "regeln"}
    hash = module.hash
    params = {"device": "lamp"}
    assert json.loads(await module.get_devicebox(hash, params)) == {"pending": True}
    await module._index_task
    box = json.loads(await module.get_devicebox(hash, params))
    assert "pending" not in box and box["editor"] == "regeln"

    # outdated: answered right away from the previous index
    module._index_time = 0
    start = asyncio.get_running_loop().time()
    again = json.loads(await module.get_devicebox(hash, params))
    assert asyncio.get_running_loop().time() - start < 0.2
    assert again == box
    await module._index_task
    assert module._index_time > 0


def test_pause_durations():
    from fhempy.lib.doif_editor import pause

    now = datetime.datetime(2026, 12, 15, 10, 0).timestamp()
    assert pause.until("2h", now) == now + 7200
    assert pause.until("30m", now) == now + 1800
    assert pause.until("90", now) == now + 5400
    assert pause.until("1d", now) == now + 86400
    assert pause.until("1,5h", now) == now + 5400
    # a clock time today, or tomorrow when it has passed
    assert pause.until("18:00", now) == now + 8 * 3600
    assert pause.until("06:00", now) == now + 20 * 3600
    for bad in ("", "soon", "0h", "31d", "25:00", "-1h"):
        with pytest.raises(ValueError):
            pause.until(bad, now)
    assert pause.end_text(now + 8 * 3600, now, "DE") == "18:00"
    assert pause.end_text(now + 20 * 3600, now, "DE") == "morgen 06:00"
    assert pause.end_text(now + 20 * 3600, now, "EN") == "tomorrow 06:00"
    assert pause.end_text(now + 3 * 86400, now, "DE") == "Fr 10:00"
    assert pause.end_text(now + 10 * 86400, now, "EN") == "25.12. 10:00"
    paused = {"b": now + 7200, "a": now + 3600}
    assert pause.summary(paused, now, "DE", {"a": "Licht"}) == (
        "Licht bis 11:00, b bis 12:00"
    )
    title, message = pause.notification(paused, now, {})
    assert title["DE"] == "2 Regeln pausiert"
    assert message["EN"] == "- a until 11:00\n- b until 12:00"


@pytest.mark.asyncio
async def test_pause_rule(mocker, tmp_path, monkeypatch):
    from fhempy.lib.core import notify

    monkeypatch.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("regeln", None)
    mock_fhem.attributes["regeln"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    mocker.patch.object(fhem, "CommandDeleteReading", mocker.AsyncMock())
    publish = mocker.patch.object(notify, "publish", mocker.AsyncMock())
    withdraw = mocker.patch.object(notify, "withdraw", mocker.AsyncMock())
    module = doif_editor(logger)
    hash = {"NAME": "regeln", "FHEMPYTYPE": "doif_editor"}
    await module.Define(hash, ["regeln", "fhempy", "doif_editor"], {})
    for _ in range(100):
        if mock_fhem.readings["regeln"].get("state") == "ready":
            break
        await asyncio.sleep(0.05)
    assert mock_fhem.readings["regeln"]["paused"] == 0

    assert "invalid duration" in await module.set_pause(
        hash, {"rule": "di_light", "duration": "soon"}
    )
    assert "not found" in await module.set_pause(
        hash, {"rule": "missing", "duration": "2h"}
    )
    assert await module.set_pause(hash, {"rule": "di_light", "duration": "2h"}) == ""
    assert any("di_light disable" in c for c in fake.commands)
    assert 7190 < module.data["paused"]["di_light"] - time.time() < 7210
    assert mock_fhem.readings["regeln"]["paused"] == 1
    assert mock_fhem.readings["regeln"]["paused_rules"].startswith("di_light until ")
    assert publish.call_args.args[1] == "paused"
    assert "resume_all" in publish.call_args.kwargs["actions"][0]["cmd"]
    overview = json.loads(await module.get_overview(hash, {}))
    assert "di_light" in overview["paused"]
    stored = json.loads(
        (tmp_path / ".fhempy" / "doif_editor" / "regeln.json").read_text()
    )
    assert "di_light" in stored["paused"]

    # the pause ends by itself
    fake.commands.clear()
    module.data["paused"]["di_light"] = time.time() + 0.1
    await module.pauses_changed()
    for _ in range(50):
        if mock_fhem.readings["regeln"]["paused"] == 0:
            break
        await asyncio.sleep(0.05)
    assert module.data["paused"] == {}
    assert any("di_light enable" in c for c in fake.commands)
    assert mock_fhem.readings["regeln"]["paused"] == 0
    withdraw.assert_called_with(hash, "paused")
    assert module.data["changes"][-1]["action"] == "resumed"

    # switched on by hand: the pause is over, nothing is switched later
    await module.set_pause(hash, {"rule": "di_light", "duration": "18:00"})
    await module.set_enable(hash, {"rule": "di_light"})
    assert module.data["paused"] == {}
    assert module._pause_task is None

    # resume and resume_all, a deleted rule is forgotten
    await module.set_pause(hash, {"rule": "di_light", "duration": "1h"})
    assert "not paused" in await module.set_resume(hash, {"rule": "other"})
    assert await module.set_resume_all(hash, {}) == ""
    assert module.data["paused"] == {}
    await module.set_pause(hash, {"rule": "di_light", "duration": "1h"})
    module.handle_global("RENAMED di_light di_hall")
    assert list(module.data["paused"]) == ["di_hall"]
    module.handle_global("DELETED di_hall")
    assert module.data["paused"] == {}

    # rename: FHEM renames, the RENAMED event moves the versions along
    assert "invalid name" in await module.set_rename_rule(
        hash, {"rule": "di_light", "new_name": "bad name"}
    )
    assert "not found" in await module.set_rename_rule(
        hash, {"rule": "missing", "new_name": "di_other"}
    )
    fake.commands.clear()
    module.data["versions"]["di_light"] = [{"ts": 1, "def": "x", "type": "DOIF"}]
    result = await module.set_rename_rule(
        hash, {"rule": "di_light", "new_name": "di_flur"}
    )
    assert json.loads(result) == {"ok": True, "name": "di_flur"}
    assert any("CommandRename(undef, 'di_light di_flur')" in c for c in fake.commands)
    module.handle_global("RENAMED di_light di_flur")
    assert "di_light" not in module.data["versions"]
    assert module.data["versions"]["di_flur"][0]["def"] == "x"
    fake.send_answer = "exists"
    assert "already exists" in await module.set_rename_rule(
        hash, {"rule": "di_light", "new_name": "di_flur"}
    )
    await asyncio.sleep(0.05)
    await module.Undefine(hash)
