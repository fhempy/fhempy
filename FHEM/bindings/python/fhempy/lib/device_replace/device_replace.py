"""Replace a device: a new device takes over name, room, automations, plots
and history of an old (broken) one, also from another manufacturer.

The page asks two things: which device is replaced, which is the new one.
fhempy shows in plain words what will happen, the user confirms, everything
can be undone afterwards. How it works: plan.py.
"""

import functools
import json
import os
import re
import time
import uuid

from .. import fhem, generic, utils
from ..core import catalog
from ..home_organizer.home_organizer import decode, dumps
from . import perl, plan

HISTORY_MAX = 20
OFFLINE_SECONDS = 86400


def _answer(result):
    """JSON answer of FHEM, None if FHEM failed"""
    if fhem.no_answer(result) or not isinstance(result, str):
        return None
    try:
        return json.loads(result)
    except ValueError:
        return None


def summary(info):
    attrs = info.get("attrs") or {}
    age = info.get("age")
    return {
        "name": info["NAME"],
        "alias": attrs.get("alias", ""),
        "room": ",".join(
            r for r in plan.rooms(attrs.get("room", "")) if r != info.get("TYPE")
        ),
        "type": info.get("TYPE", ""),
        "age": age,
        "offline": age is not None and age > OFFLINE_SECONDS,
    }


class device_replace(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.history = []
        self._replies = {}

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_set_config(
            {
                "replace": {
                    "args": ["old", "new"],
                    "help": "The device new takes over name, room, automations "
                    "and history of the device old. Readings and commands "
                    "with other names are matched where fhempy is sure. "
                    "The page shows everything before.",
                },
                "undo": {
                    "args": ["id"],
                    "params": {"id": {"optional": True, "default": ""}},
                    "help": "Takes a replacement back, without id the last one.",
                },
                "apply": {
                    "args": ["data"],
                    "help": "Replacement chosen on the page (used by the page).",
                },
            }
        )
        await self.set_get_config(
            {
                "devices": {
                    "args": [],
                    "help": "Devices which can be replaced and the last "
                    "replacements as JSON.",
                },
                "candidates": {
                    "args": ["old"],
                    "help": "The devices which probably replace old, best "
                    "first, as JSON.",
                },
                "preview": {
                    "args": ["old", "new"],
                    "help": "What would change, as JSON.",
                },
                "page": {"args": [], "help": "The page (used by FHEMWEB)."},
                "reply": {
                    "args": ["rid"],
                    "help": "Result of a change of the page (used by the page).",
                },
            }
        )
        await self.set_attr_config(
            {
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language of the page, default from attr global language.",
                }
            }
        )
        await self.set_icon("system_fhem_update")
        await utils.run_blocking(functools.partial(self.load))
        await self.update_state()

    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        name = json.dumps(self.hash["NAME"]).replace("<", generic._JS_ESCAPED_LT)
        return (
            '<div id="fhempyReplace"></div><script>'
            'jQuery.getScript(FW_root+"/fhempy/device_replace.js",'
            f"function(){{fhempyReplace({name})}})</script>"
        )

    def get_page(self, hash, params):
        return self.page()

    # --- storage ------------------------------------------------------------

    def data_path(self):
        return os.path.join(
            os.getcwd(), ".fhempy", "device_replace", f"{self.hash['NAME']}.json"
        )

    def load(self):
        try:
            with open(self.data_path(), encoding="utf-8") as file:
                data = json.load(file)
            history = data.get("history", [])
            if isinstance(history, list):
                self.history = [h for h in history if isinstance(h, dict)]
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            self.logger.exception("Failed to read the replacements")

    def _write(self, text):
        path = self.data_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(tmp, path)

    async def save(self):
        text = json.dumps({"history": self.history}, ensure_ascii=False, indent=1)
        await utils.run_blocking(functools.partial(self._write, text))

    async def update_state(self):
        last = self.history[-1] if self.history else None
        if last:
            state = f"{last['new']['NAME']} replaced {last['old']['NAME']}"
        else:
            state = "ready"
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "replacements", len(self.history)
        )
        await fhem.readingsEndUpdate(self.hash, 1)

    # --- FHEM ---------------------------------------------------------------

    async def language(self):
        lang = str(getattr(self, "_attr_language", "") or "")
        if not lang:
            cmd = "AttrVal('global', 'language', 'EN')"
            lang = str(await fhem.sendCommandHash(self.hash, cmd))
        return "DE" if lang.upper() == "DE" else "EN"

    async def scan(self):
        data = _answer(await fhem.sendCommandHash(self.hash, perl.scan()))
        if not isinstance(data, dict):
            raise ValueError("FHEM did not answer")
        return data

    async def details(self, old, new):
        for name in (old, new):
            if not plan.NAME_RE.match(str(name)):
                raise ValueError(f"invalid device name {name}")
        if old == new:
            raise ValueError("old and new are the same device")
        data = _answer(await fhem.sendCommandHash(self.hash, perl.detail([old, new])))
        if not isinstance(data, dict):
            raise ValueError("FHEM did not answer")
        for name in (old, new):
            if name not in data:
                raise ValueError(f"{name} does not exist")
        for name in (old, new):
            info = dict(data[name])
            if not plan.is_device(self._flat(info)):
                raise ValueError(f"{name} is no device which can be replaced")
        return data[old], data[new]

    @staticmethod
    def _flat(info):
        """readings {name: value} of a detail answer"""
        flat = dict(info)
        flat["readings"] = {
            k: (v.get("v", "") if isinstance(v, dict) else v)
            for k, v in (info.get("readings") or {}).items()
        }
        return flat

    async def plan_for(self, old_name, new_name):
        old, new = await self.details(old_name, new_name)
        devices = await self.scan()
        others = {n: i for n, i in devices.items() if n not in (old_name, new_name)}
        flat_old, flat_new = self._flat(old), self._flat(new)
        return old, new, flat_old, flat_new, others

    # --- pages --------------------------------------------------------------

    async def get_devices(self, hash, params):
        try:
            devices = await self.scan()
        except ValueError as exc:
            return dumps({"error": str(exc)})
        items = [summary(i) for i in devices.values() if plan.is_device(i)]
        # devices without values for a day first: those break
        items.sort(key=lambda d: (not d["offline"], (d["alias"] or d["name"]).lower()))
        return dumps(
            {
                "lang": await self.language(),
                "devices": items,
                "history": self.history_view(),
            }
        )

    async def get_candidates(self, hash, params):
        old_name = params.get("old", "")
        try:
            devices = await self.scan()
        except ValueError as exc:
            return dumps({"error": str(exc)})
        old = devices.get(old_name)
        if not old:
            return dumps({"error": f"{old_name} does not exist"})
        newest = max((i.get("NR", 0) for i in devices.values()), default=0)
        scored = []
        for name, info in devices.items():
            if name == old_name or not plan.is_device(info):
                continue
            item = summary(info)
            item["score"] = round(plan.candidate_score(old, info, newest), 1)
            scored.append(item)
        scored.sort(key=lambda d: -d["score"])
        return dumps({"old": summary(old), "candidates": scored})

    async def get_preview(self, hash, params):
        try:
            old, new, flat_old, flat_new, others = await self.plan_for(
                params.get("old", ""), params.get("new", "")
            )
        except ValueError as exc:
            return dumps({"error": str(exc)})
        data = plan.preview(flat_old, flat_new, others)
        data["old"] = summary(flat_old)
        data["new"] = summary(flat_new)
        data["lang"] = await self.language()
        return dumps(data)

    def blocking(self, record):
        """a later replacement of the same device: it has to be undone first"""
        names = {record["old"]["NAME"], record["new"]["NAME"]}
        later = self.history[self.history.index(record) + 1 :]
        for other in reversed(later):
            if names & {other["old"]["NAME"], other["new"]["NAME"]}:
                return other
        return None

    def history_view(self):
        return [
            {
                "id": h["id"],
                "time": h["time"],
                "old": h["old"]["NAME"],
                "new": h["new"]["NAME"],
                "alias": (h["old"].get("attrs") or {}).get("alias", ""),
                "undo": self.blocking(h) is None,
            }
            for h in reversed(self.history)
        ]

    # --- replace ------------------------------------------------------------

    async def replace(self, old_name, new_name, chosen=None, commands=None):
        """returns (record, errors, saved)"""
        old, new, flat_old, flat_new, others = await self.plan_for(old_name, new_name)
        view = plan.preview(flat_old, flat_new, others)
        mapping = plan.readings_map(view["readings"], chosen)
        valid_readings = set(flat_new["readings"])
        mapping = {
            k: v
            for k, v in mapping.items()
            if v in valid_readings
            # both names end up in the Perl code of userReadings
            and plan.READING_RE.fullmatch(k)
            and plan.READING_RE.fullmatch(v)
        }
        new_commands = set(plan.set_names(flat_new.get("sets")))
        cmd_map = {c["old"]: c["new"] for c in view["commands"] if c["new"]}
        if commands is not None:
            cmd_map.update({str(k): str(v) for k, v in commands.items()})
        cmd_map = {
            k: v
            for k, v in cmd_map.items()
            # written into the rules
            if v in new_commands and re.fullmatch(r"[\w.-]+", v)
        }
        attrs = plan.attr_changes(
            flat_old, flat_new, mapping, view["event_map"], cmd_map
        )
        rules = plan.rule_changes(old_name, others, cmd_map)
        initial = {
            k: flat_new["readings"][v]
            for k, v in mapping.items()
            if v in flat_new["readings"]
        }
        cmd = perl.replace(old_name, new_name, attrs, initial, rules)
        result = _answer(await fhem.sendCommandHash(self.hash, cmd))
        catalog.get().invalidate([old_name, new_name])
        if not isinstance(result, dict):
            return None, ["FHEM did not answer, please check both devices"], False
        errors = [str(e) for e in result.get("errors") or []]
        if result.get("stage") != "done":
            return None, errors, False
        record = {
            "id": uuid.uuid4().hex[:8],
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "old": {
                "NAME": old_name,
                "TYPE": old.get("TYPE", ""),
                "DEF": old.get("DEF", ""),
                "attrs": old.get("attrs") or {},
                "readings": {
                    k: [v.get("v", ""), v.get("t", "")]
                    for k, v in (old.get("readings") or {}).items()
                },
            },
            "new": {
                "NAME": new_name,
                "TYPE": new.get("TYPE", ""),
                "attrs": new.get("attrs") or {},
                "readings": sorted(flat_new["readings"]),
            },
            "attrs": attrs,
            "bridged": mapping,
            "rules": {
                r: list(rules[r]) for r in result.get("rules") or [] if r in rules
            },
            "followers": [str(f) for f in result.get("followers") or []],
        }
        self.history.append(record)
        self.history = self.history[-HISTORY_MAX:]
        await self.save()
        await self.update_state()
        return record, errors, bool(result.get("saved"))

    async def undo(self, record_id=""):
        """returns (done, errors, saved)"""
        if not self.history:
            return False, ["Nothing to undo"], False
        if record_id:
            records = [h for h in self.history if h["id"] == record_id]
            if not records:
                return False, [f"unknown replacement {record_id}"], False
            record = records[0]
        else:
            record = self.history[-1]
        later = self.blocking(record)
        if later:
            return (
                False,
                [
                    f"{later['old']['NAME']} was replaced again by "
                    f"{later['new']['NAME']}, undo that first (id {later['id']})"
                ],
                False,
            )
        result = _answer(await fhem.sendCommandHash(self.hash, perl.undo(record)))
        catalog.get().invalidate([record["old"]["NAME"], record["new"]["NAME"]])
        if not isinstance(result, dict):
            return False, ["FHEM did not answer, please check both devices"], False
        errors = [str(e) for e in result.get("errors") or []]
        if result.get("stage") != "done":
            return False, errors, False
        self.history = [h for h in self.history if h is not record]
        await self.save()
        await self.update_state()
        return True, errors, bool(result.get("saved"))

    async def set_replace(self, hash, params):
        try:
            record, errors, _ = await self.replace(params["old"], params["new"])
        except ValueError as exc:
            return str(exc)
        if record is None:
            return "\n".join(errors) or "Nothing was changed"
        return "\n".join(errors)

    async def set_undo(self, hash, params):
        done, errors, _ = await self.undo(params.get("id", ""))
        return "\n".join(errors) if errors or done else "Nothing was changed"

    async def set_apply(self, hash, params):
        try:
            data = decode(params.get("data", ""))
            if not isinstance(data, dict):
                raise ValueError("invalid data")
        except ValueError as exc:
            return dumps({"error": str(exc)})
        action = data.get("action", "replace")
        answer = {}
        try:
            if action == "undo":
                done, errors, saved = await self.undo(str(data.get("id", "")))
                answer = {"undone": done, "errors": errors, "saved": saved}
            else:
                chosen = data.get("readings")
                commands = data.get("commands")
                record, errors, saved = await self.replace(
                    str(data.get("old", "")),
                    str(data.get("new", "")),
                    {str(k): str(v) for k, v in chosen.items()}
                    if isinstance(chosen, dict)
                    else None,
                    commands if isinstance(commands, dict) else None,
                )
                answer = {
                    "done": record is not None,
                    "id": record["id"] if record else "",
                    "errors": errors,
                    "saved": saved,
                }
        except ValueError as exc:
            answer = {"error": str(exc)}
        answer["history"] = self.history_view()
        result = dumps(answer)
        # FHEM gets an empty answer when a set takes longer than 50 ms, the
        # page fetches the result with get reply <rid> then
        rid = str(data.get("rid") or "")
        if rid:
            self._replies[rid] = result
            while len(self._replies) > 20:
                self._replies.pop(next(iter(self._replies)))
        return result

    async def get_reply(self, hash, params):
        rid = params.get("rid", "")
        if rid not in self._replies:
            return dumps({"pending": True})
        return self._replies.pop(rid)
