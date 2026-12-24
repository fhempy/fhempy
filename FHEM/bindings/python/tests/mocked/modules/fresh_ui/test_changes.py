import os
import stat

import pytest

from fhempy.lib.fresh_ui import changes


def config(definition="", kind="dummy", **attrs):
    return {"t": kind, "d": definition, "a": attrs}


@pytest.fixture
def store(tmp_path):
    result = changes.Changes(str(tmp_path / "fresh_ui" / "ui.db"))
    result.open()
    yield result
    result.close()


def kinds(page):
    return [(r["d"], r["k"], r["n"]) for r in page["rows"]]


def test_first_look_is_no_change(store):
    assert not store.ready
    assert store.compare({"lamp": config(room="Hall")}) == 0
    assert store.ready
    assert store.page()["rows"] == []
    assert stat.S_IMODE(os.stat(store.path).st_mode) == 0o600


def test_attributes_and_definition(store):
    store.compare({"lamp": config("a", room="Hall", alias="Lamp")}, ts=1000)
    new = {"lamp": config("b", room="Hall,Küche", comment="new")}
    assert store.compare(new, ["lamp"], ts=2000) == 4
    rows = {r["n"]: r for r in store.page("lamp")["rows"]}
    assert (rows["dummy"]["old"], rows["dummy"]["new"]) == ("a", "b")
    assert (rows["room"]["old"], rows["room"]["new"]) == ("Hall", "Hall,Küche")
    assert (rows["alias"]["old"], rows["alias"]["new"]) == ("Lamp", None)
    assert rows["comment"]["old"] is None
    assert all(r["undo"] and "now" not in r for r in rows.values())
    # nothing new
    assert store.compare(new, ["lamp"]) == 0


def test_changed_again_and_back(store):
    for ts, room in ((1000, "a"), (2000, "b"), (3000, "c"), (4000, "a")):
        store.compare({"lamp": config(room=room)}, ts=ts)
    last, middle, first = store.page()["rows"]
    assert last["undo"] and "now" not in last  # c -> a
    assert middle["undo"] and middle["now"] == "a"  # b -> c
    assert not first["undo"] and first["now"] == "a"  # a -> b, it is a again


def test_new_deleted_and_its_attributes(store):
    store.compare({"global": config()}, ts=1000)
    store.compare({"lamp": config()}, ["lamp"], ts=2000)
    # the attributes set right after the definition belong to it
    assert store.compare({"lamp": config(room="Hall")}, ["lamp"], ts=2005) == 0
    assert store.page()["rows"][0]["attrs"] == 1
    assert store.compare({}, ["lamp"], ts=5000) == 1
    deleted, new = store.page()["rows"]
    assert deleted["k"] == "deleted" and deleted["undo"]
    assert new["k"] == "new" and not new["undo"]
    # it exists again
    store.compare({"lamp": config()}, ["lamp"], ts=6000)
    assert not store.page()["rows"][1]["undo"]


def test_only_named_devices(store):
    store.compare({"a": config(), "b": config()})
    # b was not asked for, so it is not deleted
    assert store.compare({"a": config("x")}, ["a"]) == 1
    # after a start all are compared
    assert store.compare({"a": config("x")}, None, "start") == 1
    row = store.page()["rows"][0]
    assert (row["d"], row["k"], row["how"]) == ("b", "deleted", "start")


def test_not_recorded(store):
    store.compare({"global": config(motd="x", version="1", room="a")})
    found = {
        "global": config(motd="y", version="2", room="b"),
        "once": config("+00:10:00 set lamp off", "at"),
        "daily": config("*22:00:00 set lamp off", "at"),
        "every": config("+*01:00:00 set lamp off", "at"),
    }
    store.compare(found)
    assert sorted(kinds(store.page())) == [
        ("daily", "new", "at"),
        ("every", "new", "at"),
        ("global", "attr", "room"),
    ]


def test_rename(store):
    store.compare({"old": config(room="a")}, ts=1000)
    store.compare({"old": config(room="b")}, ts=2000)
    store.rename("old", "new")
    store.rename("unknown", "other")
    assert kinds(store.page("new")) == [("new", "renamed", ""), ("new", "attr", "room")]
    assert store.compare({"new": config(room="b")}) == 0
    row = store.rows([store.page("new")["rows"][0]["id"]])[0]
    assert changes.undo_commands(row) == [("CommandRename", "new old")]


def undo(store, position=0):
    row = store.rows([store.page()["rows"][position]["id"]])[0]
    return changes.undo_commands(row)


def test_undo_commands(store):
    store.compare({"lamp": config("a\nb", room="x y")}, ts=1000)
    store.compare({"lamp": config("c", room="x y")}, ts=2000)
    assert undo(store) == [("CommandModify", "lamp a\nb")]
    store.compare({"lamp": config("c")}, ts=3000)
    assert undo(store) == [("CommandAttr", "lamp room x y")]
    store.compare({"lamp": config("c", alias="Lamp")}, ts=4000)
    assert undo(store) == [("CommandDeleteAttr", "lamp alias")]
    info = config("c", alias="Lamp", userattr="abc", abc="1")
    store.compare({"lamp": info}, ts=5000)
    store.compare({}, ts=6000)
    assert undo(store) == [
        ("CommandDefine", "lamp dummy c"),
        ("CommandAttr", "lamp userattr abc"),
        ("CommandAttr", "lamp abc 1"),
        ("CommandAttr", "lamp alias Lamp"),
    ]
    store.compare({"lamp": info}, ts=7000)
    assert undo(store) == []


def test_long_values_and_search(store):
    old = "\n".join(f"line {i}" for i in range(50))
    store.compare({"rule": config(old), "lamp": config()}, ts=1000)
    new = old.replace("line 7", "changed")
    store.compare({"rule": config(new), "lamp": config(room="Hall")}, ts=2000)
    row = store.page(text="RULE changed")["rows"][0]
    assert len(row["old"]) < 200
    assert [x for x in row["diff"] if x[0] in "+-"] == ["-line 7", "+changed"]
    assert kinds(store.page(text="hall")) == [("lamp", "attr", "room")]
    assert store.page(text="nothing")["rows"] == []


def test_pages_and_cleanup(store):
    store.compare({"lamp": config()}, ts=1)
    for i in range(changes.ROWS + 5):
        store.compare({"lamp": config(str(i))}, ts=1000 + i)
    first = store.page()
    assert first["more"] and len(first["rows"]) == changes.ROWS
    second = store.page(before=first["rows"][-1]["id"])
    assert not second["more"] and len(second["rows"]) == 5
    store.cleanup(365)
    assert store.page()["rows"] == []


def test_closed_and_reopened(store):
    store.compare({"lamp": config()})
    store.close()
    assert store.compare({"lamp": config("x")}) == 0
    assert store.page() == {"rows": [], "more": False}
    assert store.rows([1]) == []
    store.open()
    assert store.ready
    assert store.compare({"lamp": config("x")}, None, "start") == 1
