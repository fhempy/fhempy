import json
import shutil
import subprocess

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.core import web_ui

WEBLINK = {
    "TYPE": "weblink",
    "WLTYPE": "iframe",
    "LINK": "http://192.168.1.2:6052/",
}
ATTR = {"room": "ESPHome", "htmlattr": "width='900'"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "answer,before,weblink,wanted",
    [
        ("pages\nmore", "", 0, False),
        ("", "", 0, True),
        ("", "", 1, False),
        # the user removed the weblink
        ("", "http://192.168.1.2:8080/", 0, False),
    ],
)
async def test_show(mocker, answer, before, weblink, wanted):
    mock_fhem.mock_module(mocker)
    mocker.patch("fhempy.lib.utils.get_local_ip", return_value="192.168.1.2")
    mocker.patch("fhempy.lib.fhem.ReadingsVal", return_value=before)
    mocker.patch("fhempy.lib.fhem.checkIfDeviceExists", return_value=weblink)
    send = mocker.patch("fhempy.lib.fhem.sendCommandHash", return_value=answer)
    run = mocker.patch("fhempy.lib.fhem.run_command", return_value="")
    result = await web_ui.show({"NAME": "web"}, 8080, "/z2m/", "z2m_frontend", "Z")
    assert result is wanted
    assert f"my $first = {int(not before)};" in send.call_args.args[1]
    assert mock_fhem.readings["web"]["web_ui"] == "http://192.168.1.2:8080/z2m/"
    assert [call.args[1] for call in run.call_args_list] == [
        f"CommandSet(undef, {fhem.perlString(name + ' known')})"
        for name in answer.split()
    ]


def run_perl(types, first, weblink=None, attrs=None):
    """(answer, remaining devices); a mistake there would stop FHEM"""
    defs = {f"d{i}": {"TYPE": "fhempy", "FHEMPYTYPE": t} for i, t in enumerate(types)}
    if weblink:
        defs["esphome_dashboard"] = weblink
    cmd = web_ui.pages_cmd(
        first, 6052, "esphome_dashboard", "ESPHome", ["127.0.1.1", "192.168.1.2"]
    )
    code = (
        "use strict; use warnings; use JSON::PP; our %defs = %{decode_json(shift)};"
        " our %attr = (esphome_dashboard => decode_json(shift));"
        " sub Log3 {} sub CommandDelete { delete $defs{$_[1]}; undef }"
        " sub CommandDefine { my ($n) = split(' ', $_[1]);"
        " $defs{$n} = {TYPE => 'fhempy', FHEMPYTYPE => 'device_pages'}; undef }"
        " my $r = eval "
        + fhem.perlString(cmd)
        + "; die $@ if ($@); print encode_json([$r, sort keys %defs]);"
    )
    result = subprocess.run(
        ["perl", "-e", code, json.dumps(defs), json.dumps(attrs or {})],
        capture_output=True,
        text=True,
    )
    assert result.stderr == ""
    answer, *devices = json.loads(result.stdout)
    return answer, devices


@pytest.mark.skipif(not shutil.which("perl"), reason="no perl")
@pytest.mark.parametrize(
    "types,first,wanted",
    [
        (["device_pages"], True, "d0"),
        (["fresh_ui"], True, "geraeteseiten"),
        # the user deleted device_pages
        (["fresh_ui"], False, ""),
        # without Fresh UI there is no menu to put it into
        (["esphome"], True, ""),
    ],
)
def test_define(types, first, wanted):
    assert run_perl(types, first)[0] == wanted


@pytest.mark.skipif(not shutil.which("perl"), reason="no perl")
def test_old_weblink_is_replaced():
    new = ("geraeteseiten", ["d0", "geraeteseiten"])
    assert run_perl(["fresh_ui"], True, WEBLINK, ATTR) == new
    # Fresh UI was installed later
    assert run_perl(["fresh_ui"], False, WEBLINK, ATTR) == new
    loopback = {**WEBLINK, "LINK": "http://127.0.1.1:6052/"}
    assert run_perl(["fresh_ui"], True, loopback, ATTR) == new
    assert run_perl(["device_pages", "fresh_ui"], False, WEBLINK, ATTR) == (
        "d0",
        ["d0", "d1"],
    )


@pytest.mark.skipif(not shutil.which("perl"), reason="no perl")
@pytest.mark.parametrize(
    "types,link,attrs",
    [
        (["esphome"], {}, {}),
        (["device_pages"], {}, {}),
        # changed by the user
        (["fresh_ui"], {}, {"room": "Technik"}),
        (["fresh_ui"], {}, {"alias": "Builder"}),
        (["fresh_ui"], {"LINK": "http://192.168.1.9:6052/"}, {}),
        (["fresh_ui"], {"LINK": "http://192.168.1.2:6053/"}, {}),
        (["fresh_ui"], {"LINK": "http://192.168.1.2:6052/x"}, {}),
        (["fresh_ui"], {"WLTYPE": "link"}, {}),
        (["fresh_ui"], {"TYPE": "dummy"}, {}),
    ],
)
def test_other_weblinks_stay(types, link, attrs):
    answer, devices = run_perl(types, True, {**WEBLINK, **link}, {**ATTR, **attrs})
    assert "esphome_dashboard" in devices
    if "fresh_ui" in types:
        assert answer == "geraeteseiten"
