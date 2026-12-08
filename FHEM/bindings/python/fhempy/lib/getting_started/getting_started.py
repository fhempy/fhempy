"""Getting started: a checklist for a new FHEM with fhempy.

Language, rooms, finding devices, dashboard, notifications, health check,
timeline and backup. Each step shows whether it is done (FHEM has a device
of the module), why it helps and a button which opens the module installer
with that module. Steps can be skipped. The state reading counts the steps
done or skipped; when all are, the page says so and the device can be
deleted.
"""

import asyncio
import functools
import json
import os

from .. import fhem, generic, utils
from . import steps as steps_module

GLOBAL_DELAY = 2
STATUS_PERL = (
    "my %t; foreach my $d (sort keys %defs) {"
    " my $x = $defs{$d}{FHEMPYTYPE} // ''; next if ($x eq '');"
    " $t{$x} //= $d }"
    " to_json({lang => AttrVal('global', 'language', ''), types => \\%t})"
)


def dumps(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


class getting_started(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.skipped = set()
        self.items = []
        self.lang = ""
        self._global_task = None
        self._stopping = False

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        ids = ",".join(steps_module.IDS)
        await self.set_set_config(
            {
                "language": {
                    "args": ["language"],
                    "options": "DE,EN",
                    "help": "Sets attr global language.",
                },
                "skip": {
                    "args": ["step"],
                    "options": ids,
                    "help": "Marks a step as not needed.",
                },
                "unskip": {
                    "args": ["step"],
                    "options": ids,
                    "help": "Shows a skipped step again.",
                },
                "refresh": {"help": "Checks the steps again."},
            }
        )
        await self.set_get_config(
            {
                "status": {"args": [], "help": "The steps as JSON."},
                "page": {"args": [], "help": "The page (used by FHEMWEB)."},
            }
        )
        await self.set_icon("rc_HOME")
        await utils.run_blocking(functools.partial(self.load))
        fhem.register_event_listener("global", self.handle_global)
        await fhem.setEventDevices(self.hash, ["global"])
        self.create_async_task(self.refresh())

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        fhem.unregister_event_listener("global", self.handle_global)
        await super().Undefine(hash)

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        name = json.dumps(self.hash["NAME"]).replace("<", generic._JS_ESCAPED_LT)
        return (
            '<div id="fhempyStart"></div><script>'
            'jQuery.getScript(FW_root+"/fhempy/getting_started.js",'
            f"function(){{fhempyStart({name})}})</script>"
        )

    def get_page(self, hash, params):
        return self.page()

    # --- storage ------------------------------------------------------------

    def data_path(self):
        return os.path.join(
            os.getcwd(), ".fhempy", "getting_started", f"{self.hash['NAME']}.json"
        )

    def load(self):
        try:
            with open(self.data_path(), encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            return
        except (OSError, ValueError):
            self.logger.exception("Failed to read the skipped steps")
            return
        if isinstance(data, dict):
            self.skipped = {
                str(s) for s in data.get("skipped", []) if s in steps_module.IDS
            }

    def _write(self, text):
        path = self.data_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(tmp, path)

    async def save(self):
        text = json.dumps({"skipped": sorted(self.skipped)})
        await utils.run_blocking(functools.partial(self._write, text))

    # --- status -------------------------------------------------------------

    async def refresh(self):
        answer = await fhem.sendCommandHash(self.hash, STATUS_PERL)
        try:
            info = json.loads(answer)
        except (TypeError, ValueError):
            self.logger.error(f"Unexpected answer of FHEM: {str(answer)[:300]}")
            return
        self.lang = str(info.get("lang") or "")
        self.items = steps_module.status(steps_module.STEPS, info, self.skipped)
        handled, total = steps_module.summary(self.items)
        state = "done" if handled == total else f"{handled}/{total} done"
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        await fhem.readingsBulkUpdateIfChanged(
            self.hash,
            "open_steps",
            ",".join(i["id"] for i in self.items if not (i["done"] or i["skipped"]))
            or "none",
        )
        await fhem.readingsEndUpdate(self.hash, 1)

    def handle_global(self, device, reading, value):
        words = str(value).split(" ")
        if words[0] in ("DEFINED", "DELETED", "RENAMED") or (
            words[0] in ("ATTR", "DELETEATTR") and words[1:3] == ["global", "language"]
        ):
            if self._global_task is None or self._global_task.done():
                self._global_task = self.create_async_task(self.refresh_later())

    async def refresh_later(self):
        # a burst of changes (e.g. installer) gives one check
        await asyncio.sleep(GLOBAL_DELAY)
        if not self._stopping:
            await self.refresh()

    def language(self):
        return "DE" if self.lang.upper() == "DE" else "EN"

    async def get_status(self, hash, params):
        await self.refresh()
        lang = self.language()
        texts = {s["id"]: s[lang] for s in steps_module.STEPS}
        steps = [
            dict(item, title=texts[item["id"]][0], text=texts[item["id"]][1])
            for item in self.items
        ]
        handled, total = steps_module.summary(self.items)
        return dumps(
            {
                "lang": lang,
                "language": self.lang,
                "steps": steps,
                "handled": handled,
                "total": total,
            }
        )

    # --- set ----------------------------------------------------------------

    async def set_language(self, hash, params):
        lang = str(params.get("language", "")).upper()
        if lang not in ("DE", "EN"):
            return "language must be DE or EN"
        result = await fhem.sendCommandHash(
            self.hash,
            f"CommandAttr(undef, {fhem.perlString('global language ' + lang)})",
        )
        await self.refresh()
        return result or ""

    async def set_skip(self, hash, params):
        step = str(params.get("step", ""))
        if step not in steps_module.IDS:
            return f"unknown step {step}"
        self.skipped.add(step)
        await self.save()
        await self.refresh()
        return ""

    async def set_unskip(self, hash, params):
        self.skipped.discard(str(params.get("step", "")))
        await self.save()
        await self.refresh()
        return ""

    async def set_refresh(self, hash, params):
        await self.refresh()
        return ""
