import asyncio
import json
import logging
import pathlib
import shutil
import subprocess

import pytest

from fhempy.lib import generic
from fhempy.lib.core import page_answers

ROOT = pathlib.Path(__file__).resolve()
while not (ROOT / "www" / "fhempy").is_dir():
    ROOT = ROOT.parent


@pytest.mark.asyncio
async def test_slow_answer_is_pending_then_ready(monkeypatch):
    """FHEM gives up after 3 s, the get must answer long before"""
    monkeypatch.setattr(page_answers, "WAIT", 0.02)
    answers = page_answers.PageAnswers(generic.FhemModule(logging.getLogger("test")))
    ready = asyncio.Event()
    builds = []

    async def build():
        builds.append(1)
        await ready.wait()
        return '{"rooms":[]}'

    assert json.loads(await answers.get("overview", build)) == {"pending": True}
    assert json.loads(await answers.get("overview", build)) == {"pending": True}
    ready.set()
    assert await answers.get("overview", build) == '{"rooms":[]}'
    # one build for all three, the next question is built again
    assert builds == [1]
    assert await answers.get("overview", build) == '{"rooms":[]}'
    assert builds == [1, 1]


@pytest.mark.asyncio
async def test_error_and_old_answer(monkeypatch):
    monkeypatch.setattr(page_answers, "WAIT", 0.02)
    answers = page_answers.PageAnswers(generic.FhemModule(logging.getLogger("test")))

    async def broken():
        raise RuntimeError("no devices")

    assert "no devices" in json.loads(await answers.get("a", broken))["error"]

    results = ["old", "new"]

    async def slow():
        await asyncio.sleep(0.05)
        return results.pop(0)

    # nobody fetches the first answer in time
    assert await answers.get("b", slow) == page_answers.PENDING
    await asyncio.sleep(0.1)
    monkeypatch.setattr(page_answers, "MAX_AGE", 0)
    assert await answers.get("b", slow) == page_answers.PENDING
    await asyncio.sleep(0.05)
    monkeypatch.setattr(page_answers, "MAX_AGE", 10)
    assert await answers.get("b", slow) == "new"


PAGE = """
Object.defineProperty(globalThis, "navigator", {value: {language: "de-AT"}, configurable: true});
globalThis.FW_root = "/fhem";
globalThis.setTimeout = (f) => { queueMicrotask(f); return 0; };
const answers = JSON.parse(process.argv[2]), asked = [];
// jQuery of FHEMWEB: the page is ready a moment after the scripts ran
let ready = false;
queueMicrotask(() => { ready = true; });
globalThis.$ = (f) => queueMicrotask(f);
globalThis.FW_cmd = (url, cb) => {
  if (!ready) throw new Error("asked without the csrfToken");
  asked.push(decodeURIComponent(url));
  cb(answers.length > 1 ? answers.shift() : answers[0]);
};
const code = require("fs").readFileSync(process.argv[1], "utf8");
const api = new Function(code + "; return fhempyPageApi;")()("rooms");
const done = (res) => console.log(JSON.stringify([res, asked.length]));
if (process.argv[3] === "apply") api.apply({ops: []}, done);
else api.call("get rooms overview", done);
"""


def ask(answers, kind="call"):
    run = subprocess.run(
        [
            "node",
            "-e",
            PAGE,
            str(ROOT / "www" / "fhempy" / "page_api.js"),
            json.dumps(answers),
            kind,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return json.loads(run.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_asks_again():
    rooms = '{"rooms":[]}'
    pending = '{"pending":true}'
    assert ask([rooms]) == [{"rooms": []}, 1]
    assert ask([pending, "", pending, rooms]) == [{"rooms": []}, 4]
    # never an empty message or a question mark
    result, asked = ask([""])
    assert "nicht geantwortet" in result["error"] and asked == 5
    assert ask(["rooms is unknown\n"]) == [{"error": "rooms is unknown"}, 1]
    # a set which takes longer comes back empty, then get reply
    assert ask(["", pending, rooms], "apply") == [{"rooms": []}, 3]
