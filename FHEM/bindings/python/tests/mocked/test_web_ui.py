import json
import shutil
import subprocess

import pytest
from tests.utils import mock_fhem

from fhempy.lib import fhem
from fhempy.lib.core import web_ui


@pytest.mark.asyncio
@pytest.mark.parametrize("answer,shown", [("pages\nmore", True), ("", False)])
async def test_show(mocker, answer, shown):
    mock_fhem.mock_module(mocker)
    mocker.patch("fhempy.lib.utils.get_local_ip", return_value="192.168.1.2")
    mocker.patch("fhempy.lib.fhem.sendCommandHash", return_value=answer)
    run = mocker.patch("fhempy.lib.fhem.run_command", return_value="")
    assert await web_ui.show({"NAME": "web"}, 8080, "/z2m/") is shown
    assert mock_fhem.readings["web"]["web_ui"] == "http://192.168.1.2:8080/z2m/"
    names = ["pages", "more"] if shown else []
    assert [call.args[1] for call in run.call_args_list] == [
        f"CommandSet(undef, {fhem.perlString(name + ' known')})" for name in names
    ]


@pytest.mark.skipif(not shutil.which("perl"), reason="no perl")
@pytest.mark.parametrize(
    "types,create,wanted",
    [
        (["device_pages"], True, "d0"),
        (["fresh_ui"], True, "geraeteseiten"),
        (["fresh_ui"], False, ""),
        # without Fresh UI there is no menu to put it into
        (["esphome"], True, ""),
    ],
)
def test_perl_code(types, create, wanted):
    """a mistake there would stop FHEM"""
    defs = {f"d{i}": {"TYPE": "fhempy", "FHEMPYTYPE": t} for i, t in enumerate(types)}
    code = (
        "use strict; use warnings; use JSON::PP; our %defs = %{decode_json(shift)};"
        " sub Log3 {} sub CommandDefine { my ($n) = split(' ', $_[1]);"
        " $defs{$n} = {TYPE => 'fhempy', FHEMPYTYPE => 'device_pages'}; undef }"
        " my $r = eval "
        + fhem.perlString(web_ui.pages_cmd(create))
        + "; die $@ if ($@); print $r;"
    )
    result = subprocess.run(
        ["perl", "-e", code, json.dumps(defs)], capture_output=True, text=True
    )
    assert result.stderr == ""
    assert result.stdout == wanted
