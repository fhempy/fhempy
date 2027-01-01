import ast
import asyncio
import hashlib
import json
import logging
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests.utils import catalog_fake, mock_fhem

from fhempy.lib import fhem
from fhempy.lib.dashboard import model
from fhempy.lib.fresh_ui import fresh_ui as theme
from fhempy.lib.fresh_ui.fresh_ui import fresh_ui as module_class

logger = logging.getLogger(__name__)

DEVICES = {
    "wz_Lampe": {
        "TYPE": "MQTT2_DEVICE",
        "alias": "Stehlampe",
        "room": "Wohnzimmer",
        "readings": ["state", "brightness"],
        "sets": "on:noArg off:noArg pct:slider,0,1,100",
        "gets": "",
        "attrs": "alias room",
    },
    "WEB": {"TYPE": "FHEMWEB"},
}


def test_encode_decode():
    data = {"q": "Küche an", "n": [1, 2]}
    token = theme.encode(data)
    assert "=" not in token
    assert theme.decode(token) == data
    for bad in ("a=b", "a b", "%%%"):
        with pytest.raises(ValueError):
            theme.decode(bad)


def test_decode_empty_is_error_free():
    # an empty token is no JSON, the gets answer with defaults
    with pytest.raises(ValueError):
        theme.decode("")


def test_clean_instance():
    assert theme.clean_instance(None) == theme.DEFAULTS
    values = theme.clean_instance(
        {"theme": "dark", "accent": "pink", "density": "huge", "evil": 1}
    )
    assert values == {
        "enabled": True,
        "theme": "dark",
        "accent": "pink",
        "density": "comfortable",
        "mode": "pro",
    }
    # what a browser starts with
    assert theme.clean_instance({"mode": "user"})["mode"] == "user"
    assert theme.clean_instance({"mode": "admin"})["mode"] == "pro"
    # an accent colour of one's own
    assert theme.clean_instance({"accent": "#12ab9f"})["accent"] == "#12ab9f"
    for bad in ("#12ab9", "red;}", "#12ab9f;", "#12ab9f\n", 5, None):
        assert theme.clean_instance({"accent": bad})["accent"] == "blue"
    # unknown values keep the old ones
    old = dict(theme.DEFAULTS, theme="light")
    assert theme.clean_instance({"theme": "neon", "enabled": 0}, old) == dict(
        old, enabled=False
    )


def test_clean_settings():
    data = {
        "instances": {"WEB": {"theme": "dark"}, "bad name;": {}, "tablet": "x"},
        "favorites": ["a", "a", "b c", 3, "d"] + [f"f{i}" for i in range(80)],
    }
    settings = theme.clean_settings(data)
    assert set(settings["instances"]) == {"WEB", "tablet"}
    assert settings["instances"]["tablet"] == theme.DEFAULTS
    assert settings["favorites"][:2] == ["a", "d"]
    assert len(settings["favorites"]) == theme.MAX_FAVORITES
    empty = {"instances": {}, "tiles": {}, "groups": {}}
    empty |= {key: [] for key in theme.DEVICE_LISTS}
    tiles = {"inside": "a:temp", "outside": "a b;", "other": "a:temp"}
    assert theme.clean_settings({"tiles": tiles})["tiles"] == {"inside": "a:temp"}
    assert theme.clean_settings({"tiles": "x"}) == empty
    assert theme.clean_settings("nonsense") == empty
    assert theme.clean_settings({"pages": "abc", "favorites": 5}) == empty
    # settings stored before there were pages
    assert theme.clean_settings({"favorites": ["a"]})["pages"] == []
    assert theme.clean_settings({"pages": ["a", "a", "b;"]})["pages"] == ["a"]


def test_script_url():
    url = theme.script_url("ui", "DE", {"instances": {}, "favorites": ["x"]})
    assert url.startswith("/fhempy/fresh_ui.js?dev=ui&lang=DE&v=")
    cfg = url.split("&cfg=")[1]
    assert theme.decode(cfg) == {"instances": {}, "favorites": ["x"]}


def test_log_command_limits_lines():
    assert "@a - 2000" in theme.log_command(10**6)
    assert "@a - 1 " in theme.log_command(-5)
    assert "ResolveDateWildcards" in theme.log_command(10)


WWW = Path(__file__).resolve().parents[7] / "www" / "fhempy"


@pytest.mark.parametrize(
    "name, file",
    [
        ("CSS_HASH", "fresh_ui.css"),
        ("CODE_HASH", "fresh_ui_code.js"),
        ("ICONS_HASH", "fresh_ui_icons.js"),
        ("OPTIONS_HASH", "fresh_ui_options.js"),
    ],
)
def test_script_knows_hash_of_its_files(name, file):
    """the script loads its files with their hash in the url, so browsers
    never keep an old cached file next to a new script"""
    digest = hashlib.sha256((WWW / file).read_bytes()).hexdigest()[:10]
    script = (WWW / "fresh_ui.js").read_text(encoding="utf-8")
    assert re.search(rf'var {name} = "([0-9a-f]{{10}})"', script).group(1) == digest


def _module_attributes():
    """module -> attribute -> default as text, as far as the code names it"""
    found = {}
    for path in Path(theme.__file__).parents[1].glob("*/*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {
            getattr(target, "id", getattr(target, "attr", "")): node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Assign)
            for target in node.targets
        }
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            for key, config in zip(node.keys, node.values):
                if not isinstance(key, ast.Constant) or not isinstance(
                    config, ast.Dict
                ):
                    continue
                for option, value in zip(config.keys, config.values):
                    if getattr(option, "value", None) != "default":
                        continue
                    if isinstance(value, ast.Name):
                        value = names.get(value.id, value)
                    default = getattr(value, "value", None)
                    if isinstance(default, bool):
                        default = int(default)
                    found.setdefault(path.parent.name, {}).setdefault(
                        key.value, set()
                    ).add(str(default))
    return found


def test_settings_in_plain_words():
    """names of the options in both languages, defaults like in the modules"""
    script = (WWW / "fresh_ui_options.js").read_text(encoding="utf-8")
    labels = script.split("var LABELS =", 1)[1].split("var DEFAULTS", 1)[0]
    rows = [
        line.split("|")
        for line in re.findall(r'"([^"]+)\\n"|"([^"]+)";', labels)
        for line in line
        if line
    ]
    assert len(rows) > 200
    names = [row[0] for row in rows]
    assert len(names) == len(set(names))
    assert all(len(row) in range(3, 7) and row[1] and row[2] for row in rows)
    attributes = _module_attributes()
    known = {name for options in attributes.values() for name in options}
    assert set(names) <= known
    defaults = script.split("var DEFAULTS = ", 1)[1].split("};", 1)[0] + "}"
    for module, options in json.loads(defaults).items():
        for name, value in options.items():
            assert value in attributes[module][name], (module, name)


DRAW = """
global.window = {};
require(process.argv[1]);
const get = window.freshUiIcons.get;
console.log(JSON.stringify(JSON.parse(process.argv[2]).map(get)));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_icons_of_fhem_are_drawn():
    """every name of the lists and the names with a value give an icon"""
    file = WWW / "fresh_ui_icons.js"
    text = file.read_text(encoding="utf-8")
    lists = re.findall(r'^    "[\w]+": \["([^"]+)"', text, re.M)
    lists += re.findall(r'^    "\w+:?[\w.]*": "([^"]+)"', text, re.M)
    names = [name for names in lists for name in names.split()]
    assert len(names) > 500
    assert len(names) == len(set(names))
    names += [f"fts_shutter_{v}" for v in range(0, 101, 10)]
    names += ["light_light_dim_00", "dim06%", "zisterne_100", "sani_heating_level_50"]
    names += ["battery_0", "fts_garage_door_70", "vent_ventilation_level_2"]
    run = subprocess.run(
        ["node", "-e", DRAW, str(file), json.dumps([*names, "system_fhem"])],
        capture_output=True,
        text=True,
        check=True,
    )
    *icons, logo = json.loads(run.stdout)
    assert logo is None
    for name, icon in zip(names, icons, strict=True):
        assert icon and not re.search("NaN|undefined|null", icon[1]), name


FORMAT = """
global.window = {};
require(process.argv[1]);
const code = window.freshUiCode;
const [attr, text] = JSON.parse(process.argv[2]);
const type = code.lang(attr, text), out = code.format(text, type, attr);
console.log(JSON.stringify([type, out, code.join(out, type), code.format(out, type, attr)]));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(
    "attr, text, kind, formatted",
    [
        (
            "devStateIcon",
            '{my $a = "x; {y"; if($a =~ m/^a;{2}/) {$a = 1;} else {$a++} qq(<b>$a; </b>)}',
            "perl",
            '{\n  my $a = "x; {y";\n  if($a =~ m/^a;{2}/) {\n    $a = 1;\n  } else {'
            "\n    $a++\n  }\n  qq(<b>$a; </b>)\n}",
        ),
        ("stateFormat", '{sprintf("%d", 1)}', "perl", '{sprintf("%d", 1)}'),
        # can't be read without doubt: stays as it is
        ("stateFormat", "{my $a = <<EOT; 1;\n x; y\nEOT\n}", "perl", None),
        ("stateFormat", "{if($a { 1; 2 }", "perl", None),
        ("devStateIcon", "on:a@red:off  off:b", "icons", "on:a@red:off\noff:b"),
        ("conf", '{"a":1.50,"b":[1,2]}', "json", '{\n  "a": 1.50,\n  "b": [1, 2]\n}'),
        (
            "userReadings",
            "a:b.* {1}, c { my $x = 1; $x }",
            "readings",
            "a:b.* {1},\nc {\n  my $x = 1;\n  $x\n}",
        ),
        ("readingList", "a:.* { x($E); y() }\nb:.* c", "mixed", None),
        ("comment", "{a; b}", "text", None),
    ],
)
def test_format_attribute(attr, text, kind, formatted):
    result = subprocess.run(
        ["node", "-e", FORMAT, str(WWW / "fresh_ui_code.js"), json.dumps([attr, text])],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    found, out, line, again = json.loads(result.stdout)
    assert (found, out) == (kind, formatted or text)
    assert again == out
    if formatted and kind in ("perl", "icons"):
        assert "\n" not in line and line.split() == out.split()


COMMANDS = """
global.window = {};
require("vm").runInThisContext(require("fs").readFileSync(process.argv[1], "utf8"));
const code = window.freshUiCode, text = process.argv[2];
const know = { cmds: ["attr", "define", "delete", "list", "rename", "save", "set"],
  mods: ["dummy", "doif"], devs: ["lamp"] };
const list = code.commands(text);
const found = code.checkCommands(list, know).map((e) => [e.line, e.key, e.what || ""]);
console.log(JSON.stringify([list.map((c) => c.send), found, code.doubled(text)]));
"""


def _commands(text):
    result = subprocess.run(
        ["node", "-e", COMMANDS, str(WWW / "fresh_ui_code.js"), text],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return json.loads(result.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(
    "text, sent",
    [
        ("set lamp on\n\n# a note\nset lamp off", ["set lamp on", "set lamp off"]),
        ("set lamp on; set lamp off", ["set lamp on; set lamp off"]),
        ("attr lamp comment a \\\n b\nsave", ["attr lamp comment a \n b", "save"]),
        ("{ my $x = 1;;\n  $x }\nsave", ["{ my $x = 1;;\n  $x }", "save"]),
        # a bracket that never closes does not swallow the commands below
        ("{ fhem(1\nset lamp on\nsave", ["{ fhem(1", "set lamp on", "save"]),
    ],
)
def test_commands_of_a_list(text, sent):
    assert _commands(text)[0] == sent


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(
    "text, errors",
    [
        ("set lamp on\nse lamp off\nlist TYPE=dummy", []),
        ("set lamp on\nset lmap on", [[2, "dev", "lmap"]]),
        ("sett lamp on", [[1, "cmd", "sett"]]),
        ("define new dumy", [[1, "type", "dumy"]]),
        ("attr lamp", [[1, "args", "attr"]]),
        # known from the lines above
        ("define new dummy\nset new on\nrename new newer\nset newer on", []),
        # Perl code may define devices
        ('{ fhem("define new dummy") }\nset new on', []),
        ("set TYPE=dummy on\nset lamp,lamp2 on\nset lamp.* on", []),
        ("save\nattr lamp stateFormat { a( }", [[2, "wrong", "}"]]),
        ("save\n{ a(1)", [[2, "open", "{"]]),
    ],
)
def test_check_of_commands(text, errors):
    assert _commands(text)[1] == errors


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_single_semicolon_in_perl_code():
    text = "save\nattr lamp stateFormat { my $s = 1; return $s }; save"
    _, errors, doubled = _commands(text)
    assert errors == [[2, "semi", ""]]
    assert doubled == text.replace("1; return", "1;; return")
    assert _commands(doubled)[1] == []


def test_save_preview_diff():
    data = {
        "file": "fhem.cfg",
        "configdb": 0,
        "changes": ["attr lamp room Hall", "deleteattr lamp alias"],
        "saved": [
            "# the comments stay",
            "",
            "include ./extra.cfg",
            "define lamp dummy",
            "setuuid lamp 123",
            "attr lamp alias Old",
            "define other dummy",
        ],
        "current": [
            "define lamp dummy\nsetuuid lamp 123",
            "attr lamp room Hall",
            "define other dummy",
        ],
    }
    result = theme.save_preview(data)
    assert result["file"] == "fhem.cfg" and not result["configdb"]
    assert result["changes"] == ["attr lamp room Hall", "deleteattr lamp alias"]
    assert "-attr lamp alias Old" in result["diff"]
    assert "+attr lamp room Hall" in result["diff"]
    assert not any("comments" in line or "setuuid" in line for line in result["diff"])
    assert result["more"] == 0


def test_save_preview_nothing_changed_and_limits():
    same = ["define a dummy", "attr a room x"]
    result = theme.save_preview({"saved": same, "current": same, "changes": []})
    assert result["diff"] == [] and result["changes"] == []
    many = [f"define d{i} dummy" for i in range(600)]
    result = theme.save_preview({"saved": [], "current": many})
    assert len(result["diff"]) == theme.SAVE_DIFF_LINES
    assert result["more"] == 600 + 1 - theme.SAVE_DIFF_LINES
    assert theme.save_preview({"configdb": 1, "changes": ["x"]})["diff"] == []
    assert theme.save_preview(None) == {"error": "no answer from FHEM"}


class FakeFhem:
    def __init__(self):
        self.commands = []
        self.reach = {}

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        if catalog_fake.is_catalog(cmd):
            return catalog_fake.answer(cmd, DEVICES)
        if "'availability'" in cmd:
            return json.dumps(self.reach)
        if "ReadingsVal($d, 'state'" in cmd:
            return json.dumps({"wz_Lampe": "on"})
        if "AttrVal('global', 'language'" in cmd:
            return "DE"
        if "keys %modules" in cmd:
            return "dummy,DOIF,bad;name,FHEMWEB"
        if "ResolveDateWildcards" in cmd:
            return json.dumps({"file": "fhem.log", "lines": ["a", "b"]})
        if "structChangeHist" in cmd:
            return json.dumps(
                {
                    "file": "fhem.cfg",
                    "configdb": 0,
                    "changes": ["attr lamp alias Lamp"],
                    "saved": ["# comment", "define lamp dummy", "setuuid lamp 1"],
                    "current": ["define lamp dummy", "attr lamp alias Lamp"],
                }
            )
        return "ok"


async def define(mocker):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop("ui", None)
    mock_fhem.attributes["ui"] = {}
    fake = FakeFhem()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    module = module_class(logger)
    hash = {"NAME": "ui", "FHEMPYTYPE": "fresh_ui"}
    await module.Define(hash, ["ui", "fhempy", "fresh_ui"], {})
    return module, hash, fake


def published(fake):
    """settings in the url of the last published script"""
    cmd = [c for c in fake.commands if "FWEXT" in c and "SCRIPT" in c][-1]
    return theme.decode(cmd.split("&cfg=")[1].split("'")[0])


@pytest.mark.asyncio
async def test_define_publishes_script(mocker):
    module, hash, fake = await define(mocker)
    assert mock_fhem.readings["ui"]["state"] == "active"
    assert any(
        "{FWEXT}{'/fresh_ui'}{SCRIPT}" in c
        and "/fhempy/fresh_ui.js?dev=ui&lang=DE" in c
        for c in fake.commands
    )
    await module.Undefine(hash)
    assert any("delete $data{FWEXT}{'/fresh_ui'}" in c for c in fake.commands)


@pytest.mark.asyncio
async def test_settings_and_favorites(mocker):
    module, hash, fake = await define(mocker)
    assert await module.set_disable(hash, {"instance": "WEB"}) == ""
    assert published(fake)["instances"]["WEB"]["enabled"] is False
    assert await module.set_enable(hash, {"instance": "x;y"}) != ""

    data = theme.encode({"instance": "WEB", "theme": "dark", "accent": "teal"})
    assert await module.set_settings(hash, {"data": data}) == ""
    web = json.loads(module.get_settings(hash, {}))["instances"]["WEB"]
    assert (web["theme"], web["accent"], web["enabled"]) == ("dark", "teal", False)
    assert await module.set_settings(hash, {"data": "a=b"}) != ""
    bad = theme.encode({"instance": "../x"})
    assert await module.set_settings(hash, {"data": bad}) == "invalid instance"

    await module.set_favorite(hash, {"device": "wz_Lampe"})
    assert published(fake)["favorites"] == ["wz_Lampe"]
    # stored for the next start
    stored = json.loads(mock_fhem.readings["ui"][".settings"])
    assert stored["favorites"] == ["wz_Lampe"]
    # renamed and deleted devices follow
    await module.handle_global("global", "state", "RENAMED wz_Lampe wz_Licht")
    assert module._settings["favorites"] == ["wz_Licht"]
    await module.handle_global("global", "state", "DELETED wz_Licht")
    assert module._settings["favorites"] == []
    # toggles
    await module.set_favorite(hash, {"device": "a"})
    await module.set_favorite(hash, {"device": "a"})
    assert module._settings["favorites"] == []
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_devices_under_functions(mocker):
    module, hash, fake = await define(mocker)
    assert published(fake)["menu_show"] == published(fake)["menu_hide"] == []
    assert await module.set_function(hash, {"device": "lamp", "what": "show"}) == ""
    assert await module.set_function(hash, {"device": "radio", "what": "hide"}) == ""
    assert published(fake)["menu_show"] == ["lamp"]
    assert published(fake)["menu_hide"] == ["radio"]
    # the user mode has its own lists
    assert published(fake)["user_show"] == published(fake)["user_hide"] == []
    await module.set_function(hash, {"device": "radio"})
    assert published(fake)["menu_hide"] == []
    await module.handle_global("global", "state", "RENAMED lamp light")
    assert module._settings["menu_show"] == ["light"]
    await module.handle_global("global", "state", "DELETED light")
    assert module._settings["menu_show"] == []
    assert await module.set_function(hash, {"device": "a", "what": "x"}) != ""
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_devices_of_the_user_mode(mocker):
    module, hash, fake = await define(mocker)
    assert published(fake)["user_show"] == published(fake)["user_hide"] == []
    assert await module.set_usermode(hash, {"device": "rule", "what": "show"}) == ""
    assert await module.set_usermode(hash, {"device": "lamp", "what": "hide"}) == ""
    assert published(fake)["user_show"] == ["rule"]
    assert published(fake)["user_hide"] == ["lamp"]
    # a device is in one list only, auto takes it out of both
    await module.set_usermode(hash, {"device": "rule", "what": "hide"})
    assert published(fake)["user_show"] == []
    assert published(fake)["user_hide"] == ["lamp", "rule"]
    await module.set_usermode(hash, {"device": "rule"})
    assert published(fake)["user_hide"] == ["lamp"]
    await module.handle_global("global", "state", "RENAMED lamp light")
    assert module._settings["user_hide"] == ["light"]
    await module.handle_global("global", "state", "DELETED light")
    assert module._settings["user_hide"] == []
    assert await module.set_usermode(hash, {"device": "a;b", "what": "hide"}) != ""
    assert await module.set_usermode(hash, {"device": "a", "what": "x"}) != ""
    for i in range(theme.MAX_FAVORITES):
        await module.set_usermode(hash, {"device": f"d{i}", "what": "hide"})
    assert await module.set_usermode(hash, {"device": "more", "what": "hide"}) != ""
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_sort_favorites(mocker):
    module, hash, fake = await define(mocker)
    for name in ("a", "b", "c", "d"):
        await module.set_favorite(hash, {"device": name})
    assert await module.set_favorites(hash, {"devices": "d,b,a,c"}) == ""
    assert published(fake)["favorites"] == ["d", "b", "a", "c"]
    stored = json.loads(mock_fhem.readings["ui"][".settings"])
    assert stored["favorites"] == ["d", "b", "a", "c"]
    # a page that doesn't know the latest changes loses and brings back nothing
    assert await module.set_favorites(hash, {"devices": "c,gone,b,c"}) == ""
    assert published(fake)["favorites"] == ["c", "b", "d", "a"]
    assert await module.set_favorites(hash, {"devices": "gone,x;y"}) != ""
    assert await module.set_favorites(hash, {"devices": ""}) != ""
    assert published(fake)["favorites"] == ["c", "b", "d", "a"]
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_groups_of_the_start_page(mocker):
    module, hash, fake = await define(mocker)
    assert published(fake)["groups"] == {}
    order = "favorites,often,needs/rooms,recent"
    assert await module.set_groups(hash, {"order": order}) == ""
    wide = [["favorites", "often", "needs"], ["rooms", "recent"]]
    assert published(fake)["groups"] == {"wide": wide}
    stored = json.loads(mock_fhem.readings["ui"][".settings"])
    assert stored["groups"] == {"wide": wide}
    # the phone has its own order
    order = "recent,rooms,often,needs,favorites"
    assert await module.set_groups(hash, {"order": order}) == ""
    assert published(fake)["groups"] == {"wide": wide, "narrow": order.split(",")}
    # the same as the columns: follows them again
    order = "favorites,often,needs,rooms,recent"
    assert await module.set_groups(hash, {"order": order}) == ""
    assert published(fake)["groups"] == {"wide": wide}
    # a column may be empty, no group gets lost, doubles and unknown ones do
    assert await module.set_groups(hash, {"order": "rooms,x,rooms,often/"}) == ""
    wide = [["rooms", "often", "needs"], ["favorites", "recent"]]
    assert published(fake)["groups"] == {"wide": wide}
    order = "often,needs,rooms,favorites,recent/"
    assert await module.set_groups(hash, {"order": order}) == ""
    assert published(fake)["groups"]["wide"][1] == []
    for wrong in ("", "x", "rooms/often/recent"):
        assert await module.set_groups(hash, {"order": wrong}) != ""
    assert published(fake)["groups"]["wide"][1] == []
    # the settings of an instance leave them alone
    data = theme.encode({"instance": "WEB", "favorites": ["a"]})
    await module.set_settings(hash, {"data": data})
    assert published(fake)["groups"]["wide"][1] == []
    assert await module.set_groups(hash, {"order": "default"}) == ""
    assert published(fake)["groups"] == {}
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_groups_of_the_rooms(mocker):
    module, hash, _ = await define(mocker)

    async def arrange(room, groups):
        data = theme.encode({"room": room, "groups": groups})
        return await module.set_roomgroups(hash, {"data": data})

    def stored():
        return json.loads(mock_fhem.readings["ui"]["room_groups"])

    two = [["k:embed"], ["g:Licht", "k:more:dummy"], ["k:blind"], []]
    assert await arrange("Küche, oben", {"2": two}) == ""
    assert stored() == {"Küche, oben": {"2": two}}
    assert mock_fhem.readings["ui"]["room_groups"].isascii()
    # each group once, wrong numbers of columns are left out
    one = [["a", "a", "", "x" * 300, "b"]]
    groups = {"1": one, "2": one, "3": [["a"], ["a", "b"], [], [], []], "4": two}
    assert await arrange("Bad", groups) == ""
    layouts = {"1": [["a", "b"]], "3": [["a"], ["b"], [], [], []]}
    assert stored()["Bad"] == layouts
    # still there after a restart
    assert await module.load_rooms() == stored()
    # without groups as it was
    assert await arrange("Bad", {}) == ""
    assert list(stored()) == ["Küche, oben"]
    for wrong in ("", 5, "x" * 300):
        assert await arrange(wrong, {"1": one}) != ""
    assert await module.set_roomgroups(hash, {"data": "a=b"}) != ""
    assert await module.set_roomgroups(hash, {"data": theme.encode([1])}) != ""
    mocker.patch.object(theme, "MAX_ROOMS", 1)
    assert await arrange("Bad", {"1": one}) != ""
    assert await module.set_roomgroups(hash, {"data": "default"}) == ""
    assert stored() == {}
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_devices_in_the_groups_of_the_rooms(mocker):
    module, hash, _ = await define(mocker)

    async def arrange(room, devices):
        data = theme.encode({"room": room, "devices": devices})
        return await module.set_roomdevices(hash, {"data": data})

    def stored():
        return json.loads(mock_fhem.readings["ui"]["room_devices"])

    assert await arrange("Küche", {"g:Licht": ["b", "a"], "k:sensor": ["c"]}) == ""
    assert stored() == {"Küche": {"g:Licht": ["b", "a"], "k:sensor": ["c"]}}
    assert mock_fhem.readings["ui"]["room_devices"].isascii()
    # each device once, no broken names and groups
    wrong = {"g:x": ["a", "a", "b;c", 5], "": ["a"], "g:y": "a", "g:z": []}
    assert await arrange("Bad", wrong) == ""
    assert stored()["Bad"] == {"g:x": ["a", "5"]}
    await module.handle_global("global", "state", "RENAMED a lamp")
    await module.handle_global("global", "state", "DELETED c")
    assert stored() == {
        "Küche": {"g:Licht": ["b", "lamp"]},
        "Bad": {"g:x": ["lamp", "5"]},
    }
    assert await arrange("Bad", {}) == ""
    assert list(stored()) == ["Küche"]
    # the order of the groups is something else
    assert "room_groups" not in mock_fhem.readings["ui"]
    assert await arrange("", {"g:x": ["a"]}) != ""
    assert await module.set_roomdevices(hash, {"data": "a=b"}) != ""
    assert await module.set_roomdevices(hash, {"data": "default"}) == ""
    assert stored() == {}
    await module.Undefine(hash)


@pytest.mark.parametrize("broken", [None, [], {"r": 1}, {"r": {"g": 1, "h": [";"]}}])
def test_broken_devices_of_the_rooms(broken):
    assert theme.clean_rooms(broken, theme.clean_room_devices) == {}


@pytest.mark.asyncio
async def test_values_on_the_page_of_a_device(mocker):
    module, hash, _ = await define(mocker)

    async def choose(device, values):
        data = theme.encode({"device": device, "values": values})
        return await module.set_pagevalues(hash, {"data": data})

    def stored():
        return json.loads(mock_fhem.readings["ui"]["page_values"])

    assert await choose("sky", [["phase", " Mondphase "], ["pv.power", ""]]) == ""
    assert stored() == {"sky": [["phase", "Mondphase"], ["pv.power", ""]]}
    # each reading once, no broken ones, not too many
    wrong = [["a", ""], ["a", "b"], ["a b", ""], ["x"], 5]
    more = [[f"r{i}", ""] for i in range(theme.MAX_PAGE_VALUES)]
    assert await choose("lamp", wrong + more) == ""
    assert stored()["lamp"] == ([["a", ""]] + more)[: theme.MAX_PAGE_VALUES]
    # nothing at all is a choice, too
    assert await choose("lamp", []) == ""
    assert stored()["lamp"] == []
    await module.handle_global("global", "state", "RENAMED lamp light")
    await module.handle_global("global", "state", "DELETED sky")
    assert stored() == {"light": []}
    # chosen by itself again
    assert await choose("light", None) == ""
    assert stored() == {}
    for name, values in (("a;b", []), (5, []), ("lamp", "x")):
        assert await choose(name, values) != ""
    assert await module.set_pagevalues(hash, {"data": "a=b"}) != ""
    mocker.patch.object(theme, "MAX_PAGE_DEVICES", 1)
    assert await choose("lamp", []) == ""
    assert await choose("more", []) != ""
    assert await module.set_pagevalues(hash, {"data": "default"}) == ""
    assert stored() == {}
    await module.Undefine(hash)


@pytest.mark.parametrize("broken", [None, [], {"d": 1}, {"a;b": []}, {"d": {"r": ""}}])
def test_broken_page_values(broken):
    assert theme.clean_page_values(broken) == {}


@pytest.mark.parametrize("broken", [None, [], {"r": 1}, {"r": {"1": [1], "2": 3}}])
def test_broken_rooms(broken):
    assert theme.clean_rooms(broken) == {}


@pytest.mark.parametrize(
    "broken", [None, [], {"wide": "x", "narrow": 1}, {"wide": [1]}]
)
def test_broken_groups(broken):
    assert theme.clean_settings({"groups": broken})["groups"] == {}


@pytest.mark.asyncio
async def test_pages_at_the_top(mocker):
    module, hash, fake = await define(mocker)
    assert await module.set_page(hash, {"device": "x;y"}) != ""
    await module.set_page(hash, {"device": "history"})
    await module.set_page(hash, {"device": "rules"})
    await module.set_favorite(hash, {"device": "rules"})
    assert published(fake)["pages"] == ["history", "rules"]
    # a rename and a delete reach both lists
    await module.handle_global("global", "state", "RENAMED rules automations")
    assert published(fake)["pages"] == ["history", "automations"]
    assert published(fake)["favorites"] == ["automations"]
    await module.handle_global("global", "state", "DELETED automations")
    assert published(fake)["pages"] == ["history"]
    assert published(fake)["favorites"] == []
    # settings of an instance leave the pages alone
    data = theme.encode({"instance": "WEB", "favorites": ["a"]})
    await module.set_settings(hash, {"data": data})
    assert published(fake)["pages"] == ["history"]
    await module.set_page(hash, {"device": "history"})
    assert published(fake)["pages"] == []
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_settings_survive_restart(mocker):
    module, hash, fake = await define(mocker)
    await module.set_disable(hash, {"instance": "tablet"})
    await module.Undefine(hash)
    saved = mock_fhem.readings["ui"][".settings"]
    mock_fhem.mock_module(mocker)
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "setEventDevices", mocker.AsyncMock(return_value=True))
    mock_fhem.readings["ui"] = {".settings": saved}
    again = module_class(logger)
    await again.Define(hash, ["ui", "fhempy", "fresh_ui"], {})
    assert again._settings["instances"]["tablet"]["enabled"] is False
    await again.Undefine(hash)


@pytest.mark.asyncio
async def test_query_log_modules(mocker):
    module, hash, fake = await define(mocker)
    answer = json.loads(
        await module.get_query(hash, {"data": theme.encode({"q": "stehlampe"})})
    )
    first = answer["results"][0]
    assert first["device"] == "wz_Lampe" and first["state"] == "on"
    # the page knows all states: FHEM is not asked for them
    asked = len(fake.commands)
    answer = json.loads(
        await module.get_query(hash, {"data": theme.encode({"q": "steh", "st": 0})})
    )
    assert answer["results"][0]["device"] == "wz_Lampe"
    assert "state" not in answer["results"][0]
    assert len(fake.commands) == asked
    assert "error" in json.loads(await module.get_query(hash, {"data": "a=b"}))
    # a long command runs as a whole, never only its beginning
    line = "attr wz_Lampe comment " + "x" * 400 + "; { 1 }"
    answer = json.loads(
        await module.get_query(hash, {"data": theme.encode({"q": line})})
    )
    assert [r["go"] for r in answer["results"]] == [{"cmd": line}]

    log = json.loads(await module.get_log(hash, {"data": theme.encode({"lines": 5})}))
    assert log == {"file": "fhem.log", "lines": ["a", "b"]}
    assert any("@a - 5 " in c for c in fake.commands)

    assert json.loads(await module.get_modules(hash, {})) == [
        "dummy",
        "DOIF",
        "FHEMWEB",
    ]

    preview = json.loads(await module.get_savepreview(hash, {}))
    assert preview["changes"] == ["attr lamp alias Lamp"]
    assert "+attr lamp alias Lamp" in preview["diff"]
    await module.Undefine(hash)


def test_power_readings_like_dashboard():
    """Fresh UI and the dashboard know the same readings with the power in W"""
    script = WWW / "fresh_ui.js"
    names = re.search(r"var POWER_R = (\[[^\]]*\]);", script.read_text("utf-8"))
    assert tuple(json.loads(names.group(1))) == model.POWER_READINGS


def test_page_change_is_not_hidden():
    """a local variable with the name of go() breaks every page change after it"""
    script = (WWW / "fresh_ui.js").read_text(encoding="utf-8")
    assert len(re.findall(r"function go\(", script)) == 1
    assert not re.search(r"\b(var|let|const) (\w+ = [^;\n]*, )?go\b", script)


@pytest.mark.parametrize(
    "readings,result",
    [
        ({"state": "dead"}, "dead"),
        ({"state": "on", "Activity": "dead"}, "dead"),
        ({"state": "on", "availability": "offline"}, "dead"),
        ({"state": "on", "reachable": "0"}, "dead"),
        ({"state": "on", "reachable": "1"}, "alive"),
        ({"state": "off", "Activity": "alive"}, "alive"),
        ({"state": "on"}, "alive"),
        # says nothing: after a restart, a command on its way
        ({"state": "off", "Activity": "unknown"}, ""),
        ({"state": "set_on"}, ""),
        ({"state": "???"}, ""),
        ({}, ""),
    ],
)
def test_reach(readings, result):
    assert theme.reach(readings) == result


@pytest.mark.parametrize(
    "what,readings,result",
    [
        # contact true: closed, window true: open
        ("open", {"state": "x", "contact": "true"}, "ok"),
        ("open", {"state": "x", "contact": "false"}, "bad"),
        ("open", {"state": "x", "window": "true"}, "bad"),
        ("open", {"state": "x", "window": "false"}, "ok"),
        ("open", {"state": "open"}, "bad"),
        ("open", {"state": "tilted"}, "bad"),
        ("open", {"state": "closed"}, "ok"),
        ("open", {"state": "dead"}, ""),
        ("open", {"state": "???"}, ""),
        ("open", {}, ""),
        ("battery", {"battery": "low"}, "bad"),
        ("battery", {"battery": "ok"}, "ok"),
        ("battery", {"battery": "ok", "batteryPercent": "9"}, "bad"),
        ("battery", {"battery": "12 %"}, "bad"),
        ("battery", {"batteryPercent": "18"}, ""),
        ("battery", {"batteryPercent": "95"}, "ok"),
        # a voltage says nothing
        ("battery", {"battery": "2.9"}, ""),
        ("battery", {"batteryState": "unknown"}, ""),
        ("battery", {}, ""),
        ("unreachable", {"state": "dead"}, "bad"),
        ("unreachable", {"state": "on"}, "ok"),
    ],
)
def test_problem(what, readings, result):
    assert theme.problem(what, readings) == result


@pytest.mark.asyncio
async def test_temperature_of_the_start_page(mocker):
    module, hash, fake = await define(mocker)

    async def choose(tile, sensor=""):
        return await module.set_temperature(hash, {"tile": tile, "sensor": sensor})

    assert await choose("outside", "heatpump:outdoor-temp") == ""
    assert await choose("inside", "sensor") == ""
    tiles = {"outside": "heatpump:outdoor-temp", "inside": "sensor:temperature"}
    assert published(fake)["tiles"] == tiles
    assert "inside" in await choose("cellar", "sensor")
    assert "device:reading" in await choose("inside", "a;b:temperature")
    assert published(fake)["tiles"] == tiles
    assert await choose("outside", "none") == ""
    assert await choose("inside") == ""
    assert published(fake)["tiles"] == {"outside": "none"}
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_ignore_every_problem_and_temperature(mocker):
    module, hash, fake = await define(mocker)
    window = {"device": "window", "what": "open"}
    battery = {"device": "window", "what": "battery"}
    fake.reach = {"window": {"contact": "true", "battery": "ok"}}
    assert "is not open" in await module.set_ignore(hash, window)
    assert "battery is not low" in await module.set_ignore(hash, battery)
    assert "open" in await module.set_ignore(hash, {"device": "window", "what": "x"})
    assert "open" in await module.set_unignore(hash, {"device": "window", "what": "x"})

    fake.reach = {"window": {"contact": "false", "battery": "low"}}
    assert await module.set_ignore(hash, window) == ""
    assert await module.set_ignore(hash, battery) == ""
    assert published(fake)["ignored_open"] == ["window"]
    # needs no problem and no events
    warm = {"device": "sensor", "what": "temperature"}
    assert await module.set_ignore(hash, warm) == ""
    assert published(fake)["no_temp"] == ["sensor"]
    assert fhem.setEventDevices.await_args.args[1] == ["global", "window"]

    # closed: only this problem is over
    fake.reach = {"window": {"contact": "true", "battery": "low"}}
    await module.check_ignored(["window"])
    assert module._settings["ignored_open"] == []
    assert module._settings["ignored_battery"] == ["window"]
    assert module._settings["no_temp"] == ["sensor"]
    await module.set_unignore(hash, warm)
    assert module._settings["no_temp"] == []
    await module.Undefine(hash)


@pytest.mark.asyncio
async def test_ignore_unreachable_until_back(mocker):
    module, hash, fake = await define(mocker)
    fake.reach = {"valve": {"state": "off", "Activity": "alive"}}
    assert "is not unreachable" in await module.set_ignore(hash, {"device": "valve"})
    assert await module.set_ignore(hash, {"device": "a;b"}) != ""

    fake.reach = {"valve": {"state": "off", "Activity": "dead"}}
    assert await module.set_ignore(hash, {"device": "valve"}) == ""
    assert await module.set_ignore(hash, {"device": "valve"}) == ""
    assert published(fake)["ignored"] == ["valve"]
    assert fhem.setEventDevices.await_args.args[1] == ["global", "valve"]

    async def event(reading, value):
        for callback in list(fhem.event_listeners.get("valve", [])):
            callback("valve", reading, value)
        for _ in range(5):
            await asyncio.sleep(0)

    # still gone: other events and an unknown state change nothing
    await event("state", "set_on")
    await event("Activity", "dead")
    await event("Activity", "unknown")
    assert module._settings["ignored"] == ["valve"]
    # reachable for a moment, FHEM already answers dead again
    await event("Activity", "alive")
    assert module._settings["ignored"] == []
    assert published(fake)["ignored"] == []
    assert "valve" not in fhem.event_listeners

    # taken back by the user
    await module.set_ignore(hash, {"device": "valve"})
    assert await module.set_unignore(hash, {"device": "valve"}) == ""
    assert module._settings["ignored"] == []

    # reachable again while fhempy was not running, renamed before
    await module.set_ignore(hash, {"device": "valve"})
    await module.handle_global("global", "state", "RENAMED valve garden")
    assert "valve" not in fhem.event_listeners
    assert "garden" in fhem.event_listeners
    await module.Undefine(hash)
    assert "garden" not in fhem.event_listeners
    fake.reach = {"garden": {"state": "off", "Activity": "alive"}}
    again = module_class(logger)
    await again.Define(hash, ["ui", "fhempy", "fresh_ui"], {})
    assert again._settings["ignored"] == []
    await again.Undefine(hash)


def test_one_type_scale():
    """Every text uses the sizes and weights of the scale, code the only other font."""
    www = Path(theme.__file__).parents[6] / "www" / "fhempy"
    css = (www / "fresh_ui.css").read_text(encoding="utf-8")
    css = re.sub(r"@font-face \{[^}]*\}|/\*.*?\*/", "", css, flags=re.DOTALL)
    script = (www / "fresh_ui.js").read_text(encoding="utf-8")
    sizes = re.findall(r"font-size:\s*([^;}\"'!]+)", css + script)
    assert {size.strip() for size in sizes} <= {
        "var(--fs-s)",
        "var(--fs-m)",
        "var(--fs-l)",
        "var(--fs-xl)",
        "var(--fs-code)",
        "inherit",
    }
    weights = re.findall(r"font-weight:\s*([^;}\"'!]+)", css + script)
    assert {w.strip() for w in weights} <= {"400", "500", "600", "var(--fw-b)"}
    fonts = re.findall(r"font-family:\s*([^;}\"!]+)", css + script)
    assert {f.strip() for f in fonts} <= {"var(--font)", "var(--mono)", "inherit"}


@pytest.mark.asyncio
async def test_changes_recorded_and_taken_back(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mocker.patch.object(theme, "CHANGES_START", 0)
    mocker.patch.object(theme, "CHANGES_DELAY", 0)
    mocker.patch.object(fhem, "init_done", mocker.AsyncMock(return_value=1))
    module, hash, fake = await define(mocker)
    lamp = {"t": "dummy", "d": "", "a": {"room": "Hall"}}
    ran = []

    async def send(hash, cmd, fields=None):
        if cmd == theme.ALL_NAMES:
            return json.dumps(["lamp"])
        if cmd.startswith("my %r"):
            return json.dumps({"lamp": lamp})
        if cmd.startswith("Command"):
            ran.append(cmd)
            lamp["a"]["room"] = "Hall"
            return None
        return await fake.send(hash, cmd)

    async def rows(count):
        for _ in range(200):
            found = json.loads(await module.get_changes(hash, {"data": ""}))
            if len(found["rows"]) >= count and not found.get("off"):
                return found["rows"]
            await asyncio.sleep(0.01)
        raise AssertionError(found)

    try:
        assert json.loads(await module.get_changes(hash, {}))["off"]
        assert await module.set_restore(hash, {"ids": "1"}) == "Unknown change"
        mocker.patch.object(fhem, "sendCommandHash", send)
        await rows(0)
        for _ in range(200):
            if module._changes.ready:
                break
            await asyncio.sleep(0.01)
        lamp["a"]["room"] = "Kitchen"
        await module.handle_global("global", "state", "ATTR lamp room Kitchen")
        row = (await rows(1))[0]
        assert (row["old"], row["new"]) == ("Hall", "Kitchen")
        assert await module.set_restore(hash, {"ids": "x"}) == "Unknown change"
        assert await module.set_restore(hash, {"ids": "99"}) == "Unknown change"
        assert await module.set_restore(hash, {"ids": str(row["id"])}) == ""
        assert ran == ["CommandAttr(undef, 'lamp room Hall')"]
        found = await rows(2)
        assert (found[0]["old"], found[0]["new"]) == ("Kitchen", "Hall")
        assert "error" in json.loads(await module.get_changes(hash, {"data": "%"}))
    finally:
        await module.Undefine(hash)


def test_device_list_does_not_encode_twice():
    """values from fhempy are UTF-8 bytes which Perl marks as characters: the
    page showed "68.2 Â°C" after it had read all devices again"""
    perl = shutil.which("perl")
    if perl is None:
        pytest.skip("no perl")
    script = (WWW / "fresh_ui.js").read_text(encoding="utf-8")
    line = re.search(r"^\s*'(my \$s = sub .*)',$", script, re.MULTILINE).group(1)
    code = line.replace("\\\\", "\\").replace(";;", ";")
    # bytes, bytes marked as characters, Latin-1 and wide characters, both mixed
    cases = r"""
        my $marked = "68.2 \xC2\xB0C"; utf8::upgrade($marked);
        my $latin = "68.2 \xB0C"; utf8::upgrade($latin);
        print unpack("H*", $s->($_)), "\n" foreach ("68.2 \xC2\xB0C", $marked,
          $latin, "\x{26A0} \xC2\xB0", "on");
    """
    result = subprocess.run(
        [perl, "-e", f"our $unicodeEncoding = 0; {code}; {cases}"],
        capture_output=True,
        text=True,
        check=True,
    )
    texts = [bytes.fromhex(x).decode("utf-8") for x in result.stdout.split()]
    assert texts == ["68.2 °C", "68.2 °C", "68.2 °C", "⚠ °", "on"]


def test_unsaved_changes_are_shown_at_the_top():
    """in the bar which stays on every page, on the desktop and on the phone"""
    script = (WWW / "fresh_ui.js").read_text(encoding="utf-8")
    for bar in ("topbar", "phoneTop"):
        body = script.split(f"function {bar}(")[1].split("\n  }")[0]
        assert "saveButton(" in body


@pytest.mark.parametrize(
    "moves,end,heard",
    [
        # up or down: the page scrolls, the slider keeps its value
        ([[1, -20]], "pointercancel", []),
        ([[1, -20]], "pointerup", []),
        # first a bit sideways, then up
        ([[20, -3], [22, -60]], "pointerup", []),
        # a tap and a move sideways set the value
        ([], "pointerup", ["input", "change"]),
        ([[20, 2], [60, 5]], "pointerup", ["input", "change"]),
    ],
)
def test_scrolling_does_not_move_a_slider(moves, end, heard):
    """the browser sets a slider as soon as a finger touches it"""
    node = shutil.which("node")
    if node is None:
        pytest.skip("no node")
    script = (WWW / "fresh_ui.js").read_text(encoding="utf-8")
    swipe = re.search(
        r"^  var Swipe = \(function.*?^  \}\)\(\);$", script, re.MULTILINE | re.DOTALL
    ).group(0)
    code = """
    const on = {}, heard = [], S = {}, r = { value: "30", matches: () => true,
      style: { getPropertyValue: () => "30%", setProperty() {} },
      dispatchEvent(e) { heard.push(e.type); } };
    const document = { addEventListener: (n, fn) => { on[n] = fn; } };
    class Event { constructor(type) { this.type = type; } }
    const finger = (type, x, y) => on[type]({ type, target: r, pointerId: 1,
      pointerType: "touch", isPrimary: true, clientX: x, clientY: y });
    const browser = (type, value) => { let stopped = false; r.value = value;
      on[type]({ type, target: r, isTrusted: true,
        stopImmediatePropagation() { stopped = true; } });
      if (!stopped) heard.push(type); };
    """
    code += (
        f"{swipe}\nSwipe.bind(); finger('pointerdown', 0, 0); browser('input', '70');"
        f"const moves = {json.dumps(moves)};"
        "moves.forEach(([x, y]) => finger('pointermove', x, y));"
        "if (moves.length) browser('input', '80');"
        f"finger('{end}', 0, 0); if (moves.length) browser('change', r.value);"
        "setTimeout(() => console.log(JSON.stringify([r.value, heard])), 20);"
    )
    result = subprocess.run([node, "-e", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    value = "30" if not heard else "80" if moves else "70"
    assert json.loads(result.stdout) == [value, heard]
