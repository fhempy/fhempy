"""Load spikes per device, measured by FHEM."""

from fhempy.lib.doctor import spikes

INFOS = {
    "meter": {"NAME": "meter", "TYPE": "dummy", "alias": "Meter"},
    "plug": {"NAME": "plug", "TYPE": "MQTT2_DEVICE"},
    "overview": {"NAME": "overview", "TYPE": "readingsGroup"},
}
RESULT = {
    "seconds": 300.2,
    "cpu": 4.56,
    "spikes": 20,
    "web": 4,
    "causes": {
        "": {"spikes": 1, "ms": 60, "workers": {"": 60}},
        "meter": {
            "spikes": 10,
            "ms": 800,
            "workers": {"overview": 600, "meter": 150, "": 50},
        },
        "plug": {"spikes": 4, "ms": 200, "workers": {"plug": 200}},
        "gone": {"spikes": 1, "ms": 50, "workers": {}},
    },
}


def test_report_ranks_devices():
    report = spikes.report(RESULT, "2026-12-01T10:00:00")
    assert (report["spikes"], report["web"], report["seconds"]) == (20, 4, 300)
    assert [r["device"] for r in report["rows"]] == ["meter", "plug", "", "gone"]
    meter = report["rows"][0]
    assert (meter["per_hour"], meter["ms"]) == (120, 80)
    assert meter["workers"] == [["overview", 75], ["meter", 19], ["", 6]]
    assert spikes.report({}, "") is None


def test_findings_name_the_busy_devices():
    report = spikes.report(RESULT, "2026-12-01T10:00:00")
    found = spikes.findings(report, set(), "EN", INFOS)
    assert [f["id"] for f in found] == ["spikes:meter", "spikes:plug"]
    assert found[0]["title"] == "Meter: about 120 load spikes per hour"
    assert "react to the events need a large part of it: overview" in found[0]["help"]
    assert "react" not in found[1]["help"]
    assert "75 % overview" in found[0]["detail"]
    rule = {**INFOS, "plug": {"NAME": "plug", "TYPE": "at"}}
    found = spikes.findings(report, set(), "EN", rule)
    assert "whether plug has to run that often" in found[1]["help"]
    german = spikes.findings(report, set(), "DE", INFOS)
    assert german[0]["title"] == "Meter: rund 120 Lastspitzen pro Stunde"


def test_known_and_rare_devices_are_no_findings():
    report = spikes.report(RESULT, "2026-12-01T10:00:00")
    other = [{"id": "burst:meter", "kind": "load", "links": [{"name": "meter"}]}]
    known = spikes.covered(other)
    assert known == {"meter"}
    assert [f["id"] for f in spikes.findings(report, known, "EN", INFOS)] == [
        "spikes:plug"
    ]
    # own findings don't hide themselves
    assert spikes.covered(spikes.findings(report, set(), "EN", INFOS)) == set()
    rare = spikes.report(dict(RESULT, seconds=3600), "")
    assert spikes.findings(rare, set(), "EN", INFOS) == []


def test_rows_for_the_page():
    report = spikes.report(RESULT, "2026-12-01T10:00:00")
    rows = spikes.rows(report, {"plug"}, INFOS, "EN")
    assert rows[0]["label"] == "Meter"
    assert rows[0]["workers"][2] == {"label": "FHEM itself", "share": 6}
    assert [r["suggestion"] for r in rows] == [False, True, False, False]
    assert spikes.rows(None, set(), INFOS, "EN") == []
