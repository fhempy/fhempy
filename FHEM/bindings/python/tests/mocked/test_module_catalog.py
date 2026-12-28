import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[5]


def load_builder():
    spec = importlib.util.spec_from_file_location(
        "manifest2modules", REPO / "manifest2modules.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_modules_json_is_up_to_date(monkeypatch):
    monkeypatch.chdir(REPO)
    builder = load_builder()
    current = (REPO / builder.OUTPUT).read_text(encoding="utf-8")
    assert builder.build() == current, "run: python3 manifest2modules.py"
    current = (REPO / builder.HA_OUTPUT).read_text(encoding="utf-8")
    assert builder.build_ha() == current, "run: python3 manifest2modules.py"


def write_manifest(lib, module, installer):
    (lib / module).mkdir(parents=True)
    (lib / module / "manifest.json").write_text(
        json.dumps({"requirements": [], "installer": installer})
    )


def test_presets_order_and_logo(tmp_path):
    builder = load_builder()
    lib = tmp_path / "lib"
    www = tmp_path / "www"
    www.mkdir()
    (www / "b.png").write_bytes(b"")
    base = {"description": "d", "category": "bt", "name": "n"}
    write_manifest(
        lib,
        "b_mod",
        {
            **base,
            "title": "B",
            "logo": "b.png",
            "params": [{"type": "mac", "optional": True}],
        },
    )
    write_manifest(lib, "a_mod", {**base, "title": "A", "order": 5000})
    write_manifest(lib, "c_mod", {**base, "title": "C", "order": 10})
    (lib / "no_installer").mkdir()
    (lib / "no_installer" / "manifest.json").write_text('{"requirements": []}')

    catalog = json.loads(builder.build(str(lib), str(www)))

    assert [m["id"] for m in catalog] == ["c_mod", "b_mod", "a_mod"]
    assert catalog[1]["params"] == [{**builder.PRESETS["mac"], "optional": True}]
    assert "order" not in catalog[0]


def test_missing_logo_fails(tmp_path):
    builder = load_builder()
    write_manifest(
        tmp_path / "lib",
        "x",
        {
            "title": "X",
            "description": "d",
            "category": "bt",
            "name": "x",
            "logo": "missing.png",
        },
    )
    with pytest.raises(ValueError, match="missing.png"):
        builder.build(str(tmp_path / "lib"), str(tmp_path))


def test_modules_news_json_is_up_to_date(monkeypatch):
    monkeypatch.chdir(REPO)
    builder = load_builder()
    current = (REPO / builder.NEWS_OUTPUT).read_text(encoding="utf-8")
    assert builder.build_news_file(builder.build()) == current, (
        "run: python3 manifest2modules.py"
    )


CHANGELOG = """# CHANGELOG

<!-- version list -->

## v2.3.0 (2026-12-05)

### Bug Fixes

- **old_mod**: Reconnect after a timeout
  ([#12](https://github.com/fhempy/fhempy/pull/12),
  [`abc1234`](https://github.com/fhempy/fhempy/commit/abc1234))

- **deps**: Bump something ([#13](https://github.com/fhempy/fhempy/pull/13),
  [`abc1235`](https://github.com/fhempy/fhempy/commit/abc1235))

### Chores

- **old_mod**: Internal cleanup

### Features

- **new_mod**: Brand new module ([#11](https://github.com/fhempy/fhempy/pull/11),
  [`abc1236`](https://github.com/fhempy/fhempy/commit/abc1236))

- **old_mod**: Shiny feature
  ([#10](https://github.com/fhempy/fhempy/pull/10),
  [`abc1237`](https://github.com/fhempy/fhempy/commit/abc1237))


## v2.2.0 (2026-11-01)

### Bug Fixes

- **mid_mod**: Fix A

- **unscoped_mod**: Fix B

### Features

- Add unscoped_mod module for lamps


## v2.1.0 (2026-10-01)

### Bug Fixes

- **old_mod**: First fix, the module is older than the changelog

### Features

- **mid_mod**: Module mid
"""


def test_news_order_new_and_changes():
    builder = load_builder()
    ids = ["old_mod", "new_mod", "mid_mod", "unscoped_mod", "unused_mod"]
    news = json.loads(builder.build_news(ids, CHANGELOG))

    assert [n["id"] for n in news] == ["new_mod", "old_mod", "unscoped_mod", "mid_mod"]
    new_mod, old_mod, unscoped_mod, mid_mod = news
    assert new_mod == {
        "id": "new_mod",
        "version": "2.3.0",
        "date": "2026-12-05",
        "changes": ["Brand new module"],
        "added": {"version": "2.3.0", "date": "2026-12-05"},
        "new": True,
    }
    # features first, links removed, chores left out, first entry a fix: no "added"
    assert old_mod["changes"] == ["Shiny feature", "Reconnect after a timeout"]
    assert old_mod["new"] is False and "added" not in old_mod
    assert mid_mod["new"] is False
    assert mid_mod["added"] == {"version": "2.1.0", "date": "2026-10-01"}
    # unscoped feature naming the module counts as added, it wins over a fix
    # of the same release
    assert unscoped_mod["added"] == {"version": "2.2.0", "date": "2026-11-01"}
    assert unscoped_mod["new"] is True and unscoped_mod["changes"] == ["Fix B"]


def test_news_limit():
    builder = load_builder()
    news = json.loads(
        builder.build_news(["old_mod", "new_mod", "mid_mod"], CHANGELOG, 2)
    )
    assert [n["id"] for n in news] == ["new_mod", "old_mod"]
