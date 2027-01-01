"""Integrations of Home Assistant in FHEM, without Home Assistant.

The unchanged code of an integration runs on a small kernel (kernel/) which
offers what it expects from Home Assistant. The module installer lists the
integrations (www/fhempy/modules.js). Two kinds of FHEM devices:

- define <name> fhempy ha_integration <integration>: installs and runs it, the
  page shows its setup dialog
- define <name> fhempy ha_integration <integration> <owner>/<name>: the same with an
  integration from GitHub, see custom.py
- define <name> fhempy ha_integration <integration> <key>: one device of it,
  created by the first one

The first kind is only there for the setup. As soon as there is a device, it is
deleted: the integration (Hub) goes on without a FHEM device of its own, the pages
of its devices show its accounts, dialogs and errors.
"""

import asyncio
import functools
import json
import logging
import os
import re
import time

from .. import fhem, generic, utils
from ..core import new_device, notify, page_answers
from ..home_organizer.home_organizer import (
    decode,
    dumps,
    keep_reply,
    page_html,
    page_language,
    read_file,
    write_file,
)
from . import custom, found, installer, pictures, process, translation

USAGE = "Usage: define <name> fhempy ha_integration <integration> [<owner>/<name>]"
# states arrive one by one, collect them for one update
COLLECT_TIME = 0.05
# FHEM waits this long for the result of a set command (s)
SET_WAIT = 0.3
RETRY_INSTALL = 900
# the page asks GitHub for a new version, not more often than this (s)
CHECK_UPDATE = 12 * 3600
# States worth a reading in the devices, the others only last for a moment
SETTLED = (
    "connected",
    "partly connected",
    "disconnected",
    "login required",
    "setup required",
    "installation failed",
    "not possible",
    "stopped",
)
# The FHEM device of the setup is deleted when its page wasn't open for this time
# (s), the page asks every 3 s
PAGE_CLOSED = 15
CHECK_PAGE = 5
# an integration without devices stops after this time (s), defmod is shorter
STOP_DELAY = 10
# The integration goes with its last device, but not at once (s): Fresh UI can
# undo a deletion
REMOVE_DELAY = 60

# reading with the names of the readings Fresh UI shows on the page of the device
MAIN_VALUES = "main_values"
MAX_MAIN_VALUES = 12

# integration -> Hub, autodiscovery uses them too
_hubs = found.hubs
# (integration, key) -> its FHEM device (Device)
_devices = {}
# FHEM device -> integration, for Delete which comes after Undefine
_undefined = {}
# FHEM device -> (integration, key) for the same reason
_undefined_devices = {}
_cleanup_tasks = set()
# integration -> repository its running code came from, None: Home Assistant
_sources = {}
_uninstall_lock = asyncio.Lock()


def qr_image(text):
    """QR code of a setup dialog, e.g. for a login with an app"""
    import segno

    return segno.make(text, micro=False, error="m").png_data_uri(
        scale=5, border=4, dark="#000", light="#fff"
    )


async def _uninstall(domain):
    async with _uninstall_lock:
        running = await process.host.forget(domain)
        await installer.uninstall(domain, running)


def _in_background(coro):
    """not awaited: FHEM waits for the answer of Delete"""
    task = asyncio.create_task(coro)
    _cleanup_tasks.add(task)
    task.add_done_callback(_cleanup_tasks.discard)


async def _device_deleted(domain, hash):
    """The integration goes with its last device: login and libraries, too"""
    await asyncio.sleep(REMOVE_DELAY)
    hub = _hubs.get(domain)
    if _has_devices(domain) or (hub is not None and hub.face is not None):
        return
    # FHEM knows best: a disabled device is not in _devices
    spec = f"TYPE=fhempy:FILTER=DEF=ha_integration {domain}( .+)?"
    # devspec2array returns the spec if nothing matches
    left = await fhem.sendCommandHash(
        hash,
        f"join(',', grep {{ $defs{{$_}} }} devspec2array({fhem.perlString(spec)}))"
        " || 'none'",
    )
    if left != "none":
        return
    if hub is not None:
        await hub.stop()
    found.chosen.pop(domain, None)
    await _uninstall(domain)


def _has_devices(domain):
    return any(key[0] == domain for key in _devices)


async def _stop_unused(domain):
    """All devices of the integration were disabled or deleted"""
    await asyncio.sleep(STOP_DELAY)
    hub = _hubs.get(domain)
    if hub is not None and hub.face is None and not _has_devices(domain):
        await hub.stop()


def _read_data(domain, logger):
    return read_file(os.path.join(installer.domain_dir(domain), "devices.json"), logger)


async def _start_alone(domain, only_known=True):
    """Runs the integration without a FHEM device of its own. only_known: not if the
    user deleted it and kept its devices"""
    logger = logging.getLogger(f"ha_integration.{domain}")
    data = await utils.run_blocking(functools.partial(_read_data, domain, logger))
    if domain in _hubs or not _has_devices(domain):
        return
    if only_known and not data.get("alone"):
        return
    Hub(logger, domain, data.get("repo")).start(data)


def main_values(entities):
    """Readings for everyday use: Home Assistant marks the settings and those
    which are only good for finding errors with a category"""
    names = [
        entity.name
        for entity in entities
        if not entity.is_main
        and entity.name in entity.readings()
        and not entity.info.get("category")
    ]
    return names[:MAX_MAIN_VALUES]


def is_device(args):
    """define arguments of one device, not of an integration"""
    return len(args) > 4 and "/" not in args[4]


class Runner(generic.FhemModule):
    """Owns the tasks of a Hub, which outlives its FHEM device. FHEM gets the
    commands in the name of this device or of any device of the integration."""

    def __init__(self, hub):
        super().__init__(hub.logger)
        self._hub = hub
        self._last = {"NAME": hub.domain, "FHEMPYTYPE": "ha_integration"}

    @property
    def hash(self):
        module = self._hub.face
        if module is None:
            devices = (d for key, d in _devices.items() if key[0] == self._hub.domain)
            device = next(devices, None)
            module = device.module if device else None
        if module is not None:
            self._last = module.hash
        return self._last


class ha_integration(generic.FhemModule):
    """Passes everything to a Hub or Device"""

    def __init__(self, logger):
        super().__init__(logger)
        self.part = None

    @staticmethod
    def validate_define(args, argsh):
        if len(args) not in (4, 5):
            return USAGE
        domain, more = args[3], args[4] if len(args) > 4 else ""
        if "/" in more:
            if not custom.is_repo(more):
                return f"{more} is no repository of GitHub (<owner>/<name>)"
            return None if custom.is_domain(domain) else f"{domain} is no integration"
        # a device of an integration from GitHub may come before it
        if not installer.is_offered(domain) and not (more and custom.is_domain(domain)):
            return f"{domain} can't run in fhempy, the module installer lists all"
        return None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        error = self.validate_define(args, argsh)
        if error:
            return error
        self.default_group = installer.title(args[3])
        await super().Define(hash, args, argsh)
        if is_device(args):
            self.part = Device(self, args)
            return await self.part.define()
        self.part, error = await self._hub_of(args)
        return error or await self.part.show_in(self)

    async def _hub_of(self, args):
        """The integration may run already, without a FHEM device"""
        domain, repo = args[3], args[4] if len(args) > 4 else None
        hub = _hubs.get(domain)
        if hub is not None and hub.face not in (None, self):
            return None, f"{hub.title} already runs in the device {hub.name}"
        if hub is not None and hub.repo != repo:
            await hub.stop()
            hub = None
        return hub or Hub(self.logger, domain, repo), None

    # FHEM FUNCTION
    async def Undefine(self, hash):
        part, self.part = self.part, None
        if isinstance(part, Hub):
            await part.stop()
        elif part is not None:
            await part.undefine()
        await super().Undefine(hash)
        if isinstance(part, Hub):
            _undefined[hash["NAME"]] = part.domain
        elif part is not None:
            _undefined_devices[hash["NAME"]] = part.domain, part.key

    # FHEM FUNCTION
    @classmethod
    async def Delete(cls, hash):
        """The user deleted the integration: its logins and libraries go too"""
        if device := _undefined_devices.pop(hash["NAME"], None):
            _in_background(_device_deleted(device[0], hash))
            await pictures.forget(pictures.folder(*device))
            return
        domain = _undefined.pop(hash["NAME"], None)
        if domain is None or domain in _hubs:
            return
        found.chosen.pop(domain, None)
        _in_background(_uninstall(domain))

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        detail = str(await super().FW_detailFn(hash, args, argsh))
        return (self.part.page() if self.part else "") + detail

    # the commands of the Hub and the Device
    async def set_command(self, hash, params):
        return await self.part.set_command(params)

    async def set_apply(self, hash, params):
        return await self.part.apply(params)

    # the integration on the page of a device
    async def get_integration(self, hash, params):
        return await self.part.integration()

    async def get_integration_apply(self, hash, params):
        return await self.part.integration_apply(params)

    async def set_restart(self, hash, params):
        return await self.part.restart()

    async def set_update(self, hash, params):
        return self.part.update()

    async def set_create_devices(self, hash, params):
        return await self.part.create_all()

    async def get_page(self, hash, params):
        return self.part.page()

    async def get_status(self, hash, params):
        return await self.part.status()

    async def get_picture(self, hash, params):
        return await self.part.pictures.get_picture(params["name"], params["width"])

    async def get_live(self, hash, params):
        return await self.part.pictures.get_live(params["name"], params["offer"])

    async def get_recordings(self, hash, params):
        return await self.part.pictures.get_recordings(params["folder"])

    async def get_recording_picture(self, hash, params):
        return await self.part.pictures.get_recording_picture(params["id"])

    async def get_play(self, hash, params):
        return await self.part.pictures.get_play(
            params["id"], params["start"], params["offer"]
        )

    async def get_saved(self, hash, params):
        return await self.part.pictures.get_saved(params["id"], params["small"])

    async def set_save_picture(self, hash, params):
        self.part.pictures.save("manual")

    async def get_reply(self, hash, params):
        return self.part.reply(params.get("rid", ""))


class Hub:
    """The integration itself"""

    def __init__(self, logger, domain, repo=None):
        self.logger = logger
        self.domain = domain
        # owner/name of an integration from GitHub
        self.repo = repo
        # the FHEM device of the setup, None: only the devices are in FHEM
        self.face = None
        self.module = Runner(self)
        self._seen = 0
        # the FHEM device of the notification about the login
        self._login_told = None
        self.title = installer.title(self.domain)
        self.process = None
        self.entries = []
        self.reauth = []
        self.phase = "starting"
        self.problem = ""
        # why it can't run: [reason, detail], see installer.NotPossible
        self.reason = None
        self._updating = False
        self._newest = None
        self._checked = None
        # key -> {"info": ..., "device": translation.Device, "fhem": Device}
        self.devices = {}
        self._by_entity = {}
        self._data = {"names": {}, "created": []}
        self._replies = {}
        self._dialog = None
        # the device of autodiscovery the dialog is for
        self._choice = None
        # the integration is started, it answers questions
        self.ready = False
        self._create_lock = asyncio.Lock()
        self._answers = page_answers.PageAnswers(self.module)

    @property
    def name(self):
        return self.module.hash["NAME"]

    def start(self, data):
        _hubs[self.domain] = self
        self._data.update(data)
        self.module.create_async_task(self._run, restart=True)

    async def show_in(self, module):
        """module: the FHEM device with the setup dialog"""
        self.face = module
        # reserved while the commands are sent to FHEM
        running = _hubs.get(self.domain) is self
        _hubs[self.domain] = self
        await module.set_attr_config(
            {
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language of the page, default from attr global language.",
                }
            }
        )
        sets = {
            "create_devices": {
                "help": "Creates the devices in FHEM again which were deleted.",
            },
            "restart": {"help": "Starts the integration again."},
            "apply": {
                "args": ["data"],
                "help": "Answer of the setup dialog (used by the page).",
            },
        }
        if self.repo:
            sets["update"] = {"help": "Installs the newest version from GitHub."}
        await module.set_set_config(sets)
        await module.set_get_config(
            {
                "status": {"help": "State of the integration as JSON."},
                "page": {"help": "The page (used by FHEMWEB)."},
                "reply": {
                    "args": ["rid"],
                    "help": "Result of a step of the setup dialog (used by the page).",
                },
            }
        )
        await module.set_icon("it_server")
        if not running:
            data = await utils.run_blocking(
                functools.partial(_read_data, self.domain, self.logger)
            )
            if module.undefined:
                return None
            self.start(data)
        elif not module.undefined:
            await self._show(self.phase)
        await self._leave_hidden_room()
        self._seen = time.monotonic()
        module.create_async_task(self._leave_face(module))
        return None

    async def _leave_hidden_room(self):
        """fhempy 3.0.1 put it into the room hidden"""
        room = self._data.pop("room", None)
        self._data.pop("keep_room", None)
        if room is not None and await fhem.AttrVal(self.name, "room", "") == "hidden":
            await fhem.CommandAttr(
                self.module.hash, f"{self.name} room {room or 'fhempy'}"
            )

    async def _leave_face(self, module):
        """Only the devices stay in FHEM as soon as there is one"""
        while True:
            await asyncio.sleep(CHECK_PAGE)
            closed = time.monotonic() - self._seen > PAGE_CLOSED
            if closed and _has_devices(self.domain):
                if await fhem.init_done(module.hash) == 1:
                    break
        # Undefine cancels the tasks of the FHEM device
        self.module.create_async_task(self._delete_face(module))

    async def _delete_face(self, module):
        name = module.hash["NAME"]
        self._data["alone"] = True
        self._data["repo"] = self.repo
        self._data["language"] = getattr(module, "_attr_language", "")
        await self._save()
        if self.face is not module or not _has_devices(self.domain):
            return
        await self._tell_login(False)
        # the integration doesn't stop with its FHEM device
        self.face = module.part = None
        error = await fhem.run_command(
            self.module.hash, f"CommandDelete(undef, {fhem.perlString(name)})"
        )
        if error:
            self.logger.error(f"Can't delete {name}: {error}")
            if not module.undefined:
                self.face, module.part = module, self
        await self._tell_login(bool(self.reauth))
        await self._show(self.phase)

    async def stop(self):
        if _hubs.get(self.domain) is self:
            del _hubs[self.domain]
        await self.module.Undefine(self.module.hash)
        proc, self.process = self.process, None
        if proc is not None:
            await proc.stop()
        self._all_unavailable()
        for entry in self.devices.values():
            if entry["fhem"]:
                entry["fhem"].detach()

    def _data_path(self):
        return os.path.join(installer.domain_dir(self.domain), "devices.json")

    async def _save(self):
        text = json.dumps(self._data, ensure_ascii=False, indent=1)
        await utils.run_blocking(functools.partial(write_file, self._data_path(), text))

    # --- process ------------------------------------------------------------------

    async def _run(self):
        # deleted and added again
        async with _uninstall_lock:
            pass
        while True:
            try:
                changed = await installer.install(self.domain, self._show, self.repo)
                break
            except installer.InstallError as err:
                if await self._install_failed(err):
                    return
                await asyncio.sleep(RETRY_INSTALL)
        self._newest = None
        loaded = self.domain in process.host.loaded
        other = _sources.get(self.domain) != self.repo or changed == installer.CODE
        _sources[self.domain] = self.repo
        if changed == installer.LIBRARIES or (loaded and other):
            await process.host.renew()
        await self._show_title()
        self.problem = ""
        await self._show("starting")
        settings = await self._settings()
        language = await self._language()
        self.process = process.Integration(
            self.logger,
            self.domain,
            settings,
            language.lower(),
            self._on_event,
            self._on_down,
        )
        await self.process.run()

    async def _language(self):
        own = self._data.get("language", "")
        if self.face is not None:
            own = getattr(self.face, "_attr_language", "")
        return await page_language(self.module.hash, own)

    async def _install_failed(self, err):
        """Returns True if another try doesn't help"""
        self.problem = str(err)
        self.logger.error(f"Installation of {self.title} failed: {err}")
        if isinstance(err, installer.NotPossible):
            self.reason = [err.reason, err.detail]
            await self._show("not possible")
            return True
        await self._show("installation failed")
        return False

    async def _show_title(self):
        """The name of an integration from GitHub is only known now"""
        old, self.title = self.title, installer.title(self.domain)
        if self.repo is None or self.face is None:
            return
        name = self.name
        if old != self.title and await fhem.AttrVal(name, "group", "") == old:
            await fhem.CommandAttr(self.module.hash, f"{name} group {self.title}")
        await fhem.readingsSingleUpdateIfChanged(
            self.module.hash, "version", installer.info(self.domain)["version"], 1
        )

    def update(self):
        """Newest version from GitHub"""
        if self.process is None or self._updating:
            return f"{self.title} is not ready"
        self._updating = True
        self.module.create_async_task(self._update())
        return ""

    async def _update(self):
        self.problem, self.reason = "", None
        try:
            if await installer.install(self.domain, self._show, self.repo, True):
                await self._show("starting")
                await self._show_title()
                await process.host.renew()
                return
        except installer.InstallError as err:
            # the last version goes on
            self.problem = str(err)
            if isinstance(err, installer.NotPossible):
                self.reason = [err.reason, err.detail]
            self.logger.error(f"Update of {self.title} failed: {err}")
        finally:
            self._updating = False
        await self._show_entries()

    def _look_for_update(self):
        """While somebody looks at the page"""
        now = time.monotonic()
        if self.process is None or (
            self._checked is not None and now - self._checked < CHECK_UPDATE
        ):
            return
        self._checked = now
        self.module.create_async_task(self._check_update())

    async def _check_update(self):
        self._newest = await installer.newest_version(self.domain, self.repo)

    def _github(self):
        """for the page, None for the integrations of Home Assistant"""
        if self.repo is None:
            return None
        self._look_for_update()
        version = installer.info(self.domain).get("version")
        newest = self._newest if self._newest != version else None
        return {"repo": self.repo, "version": version, "newest": newest}

    async def _settings(self):
        """location of the house, some clouds and calculations need it"""
        settings = {}
        for name in ("latitude", "longitude", "altitude"):
            value = str(await fhem.AttrVal("global", name, "") or "")
            if re.fullmatch(r"-?\d+(\.\d+)?", value):
                settings[name] = value
        settings["time_zone"] = await utils.run_blocking(
            functools.partial(local_time_zone)
        )
        country = await utils.run_blocking(
            functools.partial(country_of, settings["time_zone"])
        )
        if country:
            settings["country"] = country
        return settings

    async def _show(self, phase):
        self.phase = phase
        if self.face is not None:
            await fhem.readingsSingleUpdateIfChanged(self.face.hash, "state", phase, 1)
        elif phase in SETTLED:
            for (domain, _), device in tuple(_devices.items()):
                if domain == self.domain:
                    await device.show_integration(phase)

    async def _show_entries(self):
        states = [entry["state"] for entry in self.entries]
        if self.reauth:
            state = "login required"
        elif not states:
            state = "setup required"
        elif all(s == "loaded" for s in states):
            state = "connected"
        elif any(s == "loaded" for s in states):
            state = "partly connected"
        elif "setup_in_progress" in states or "not_loaded" in states:
            state = "connecting"
        else:
            state = "disconnected"
        await self._show(state)

    async def _on_down(self):
        self.ready = False
        self.entries = []
        await self._show("stopped")
        self._all_unavailable()
        for entry in self.devices.values():
            if entry["fhem"]:
                entry["fhem"].changed()

    def _all_unavailable(self):
        for entry in self.devices.values():
            for entity in entry["device"].entities.values():
                entity.update(translation.UNAVAILABLE)

    async def restart(self):
        if self.process is None:
            return f"{self.title} is not installed yet"
        self.module.create_async_task(self._restart())
        return ""

    async def _restart(self):
        self.ready = False
        proc, self.process = self.process, None
        await proc.stop()
        await self._run()

    # --- events of the integration ----------------------------------------------------

    async def _on_event(self, event):
        await getattr(self, "_on_" + event["event"])(event)

    async def _on_ready(self, event):
        if not event["ok"]:
            self.problem = f"{self.title} did not start, see the log file"
            if event.get("reason"):
                self.problem = f"{self.title} did not start: {event['reason']}"
            self.logger.error(self.problem)
        self.ready = event["ok"]
        await self._show_entries()

    async def _on_entries(self, event):
        for entry in event["entries"]:
            old = next((e for e in self.entries if e["id"] == entry["id"]), {})
            failed = entry["state"] in ("setup_error", "setup_retry")
            if failed and entry["state"] != old.get("state"):
                self.logger.warning(
                    f"{entry['title']}: {entry['reason'] or entry['state']}"
                )
        self.entries = event["entries"]
        await self._show_entries()

    async def _on_reauth(self, event):
        self.reauth = event["flows"]
        await self._tell_login(bool(self.reauth))
        if self.phase != "starting":
            await self._show_entries()

    async def _tell_login(self, required):
        if required:
            self._login_told = {**self.module.hash}
            await notify.publish(
                self._login_told,
                "login",
                {
                    "DE": f"{self.title}: bitte neu anmelden",
                    "EN": f"{self.title}: please log in again",
                },
                message={
                    "DE": f"Öffne das Gerät {self.name} und melde dich dort an.",
                    "EN": f"Open the device {self.name} and log in there.",
                },
            )
        else:
            # its first device may be another one now
            await notify.withdraw(self._login_told or self.module.hash, "login")

    async def _on_flow(self, event):
        """a step which waited for something is done"""
        await self._show_dialog(event["dialog"])

    async def _show_dialog(self, dialog):
        for field in (dialog or {}).get("fields") or ():
            if field["type"] == "qr_code":
                field["image"] = await utils.run_blocking(
                    functools.partial(qr_image, field["data"])
                )
        self._dialog = dialog
        if cause := (dialog or {}).get("cause"):
            self.logger.error(f"Setup of {self.title} failed: {cause}")
        kind = (dialog or {}).get("type")
        if kind == "create_entry" or found.is_known((dialog or {}).get("reason")):
            found.done(self.domain, self._choice)
        if kind in (None, "create_entry", "abort"):
            self._choice = None

    # --- devices found by autodiscovery ------------------------------------------------

    def entry_ids(self):
        return {entry["id"] for entry in self.entries}

    async def refuses(self, source, data):
        """None if a device found in the network can be set up, otherwise the reason of
        the integration, see found.is_known. It also learns a new address this way."""
        if not self.entries:
            return None
        return await self.request("discovered", source=source, data=data)

    async def _on_device(self, event):
        key = event["key"]
        entry = self.devices.get(key)
        if entry is None:
            names = self._data["names"].setdefault(key, {})
            entry = {"device": translation.Device(names), "fhem": None}
            self.devices[key] = entry
            self.module.create_async_task(self._create_soon(key))
        entry["info"] = event
        if entry["fhem"]:
            entry["fhem"].changed()

    async def _on_entity(self, event):
        entity_id = event["entity_id"]
        old = self._by_entity.get(entity_id)
        if old is not None and old != event["device"]:
            self.devices[old]["device"].remove(entity_id)
        self._by_entity[entity_id] = event["device"]
        self.devices[event["device"]]["device"].add(event)

    async def _on_state(self, event):
        key = self._by_entity.get(event["entity_id"])
        if key is None:
            return
        entry = self.devices[key]
        entity = entry["device"].entities[event["entity_id"]]
        # the same button pressed twice are two events
        changed = entity.update(event["state"], event.get("attributes"))
        if entry["fhem"] and (changed or entity.domain == "event"):
            entry["fhem"].changed(entity)

    async def _on_removed(self, event):
        key = self._by_entity.pop(event["entity_id"], None)
        if key is None:
            return
        entry = self.devices[key]
        entry["device"].remove(event["entity_id"])
        if entry["fhem"]:
            entry["fhem"].changed()

    # --- FHEM devices -------------------------------------------------------------------

    async def _create_soon(self, key):
        """A new device of the integration: FHEM gets it when its entities are
        known, and never again after the user deleted it"""
        await asyncio.sleep(2)
        async with self._create_lock:
            while await fhem.init_done(self.module.hash) == 0:
                await asyncio.sleep(3)
            if key in self._data["created"]:
                await self._save()
                return
            await self._create(key)

    async def _create(self, key):
        entry = self.devices[key]
        if not entry["device"].entities:
            return
        if (self.domain, key) in _devices:
            # the user kept it when the integration was deleted
            await self._remember(key)
            return
        title = entry["info"]["name"]
        error = await new_device.create(
            self.module.hash,
            title,
            f"fhempy ha_integration {self.domain} {key}",
            self.domain,
        )
        if error:
            self.logger.error(error)
            return
        await self._remember(key)

    async def _remember(self, key):
        if key not in self._data["created"]:
            self._data["created"].append(key)
        await self._save()

    async def create_all(self):
        self.module.create_async_task(self._create_all())
        return ""

    async def _create_all(self):
        async with self._create_lock:
            for key in tuple(self.devices):
                await self._create(key)

    def attach(self, key, device):
        """device: Device of FHEM. Returns translation.Device or None"""
        entry = self.devices.get(key)
        if entry is None:
            return None
        entry["fhem"] = device
        return entry

    async def call(self, entity, name, text):
        domain, service, data = entity.call(name, text)
        await self.request(
            "call",
            domain=domain,
            service=service,
            data=data,
            entity_id=entity.entity_id,
        )

    async def request(self, cmd, **params):
        if self.process is None:
            raise process.RequestError(f"{self.title} is not running")
        return await self.process.request(cmd, **params)

    # --- page ---------------------------------------------------------------------------

    def page(self):
        self._seen = time.monotonic()
        return page_html(self.name, "fhempyHa", "ha_integration.js")

    async def status(self):
        self._seen = time.monotonic()
        return await self.answer()

    async def answer(self):
        return await self._answers.get("status", self._status)

    async def _status(self):
        return dumps(
            {
                "lang": await self._language(),
                "title": self.title,
                "state": self.phase,
                "problem": self.problem,
                "reason": self.reason,
                "github": self._github(),
                "entries": self.entries,
                "reauth": self.reauth,
                "dialog": self._dialog,
                "found": [
                    {"id": number, "title": info["title"]}
                    for number, info in found.chosen.get(self.domain, {}).items()
                ],
                "bluetooth": installer.uses_bluetooth(self.domain),
                "bluetooth_problem": self._bluetooth_problem(),
                "devices": [
                    {
                        "key": key,
                        "name": entry["info"]["name"],
                        "model": entry["info"].get("model"),
                        "device": entry["fhem"].name if entry["fhem"] else None,
                    }
                    for key, entry in self.devices.items()
                    if entry["device"].entities
                ],
            }
        )

    def _bluetooth_problem(self):
        if self.process is None or not installer.uses_bluetooth(self.domain):
            return None
        return process.host.bluetooth.problem

    def reply(self, rid):
        return self._replies.pop(rid, page_answers.PENDING)

    async def apply(self, params):
        """A step of the setup dialog. Clouds are slow: the page fetches the
        answer with get reply <rid>"""
        try:
            data = decode(params.get("data"))
        except ValueError as exc:
            return dumps({"error": str(exc)})
        rid = str(data.get("rid", ""))
        self.module.create_async_task(self._apply(rid, data))
        return ""

    async def _apply(self, rid, data):
        try:
            result = await self._do(data) or {}
        except process.RequestError as err:
            result = {"error": str(err)}
        except Exception as err:
            self.logger.exception("Setup dialog failed")
            result = {"error": utils.describe_exception(err)}
        keep_reply(self._replies, rid, dumps(result))

    async def _start_dialog(self, data):
        """Set up, or change what is set up already"""
        if installer.uses_bluetooth(self.domain):
            process.host.bluetooth.refresh_names()
        choice = found.chosen.get(self.domain, {}).get(data.get("found"))
        params = {"entry_id": data.get("entry")}
        if data.get("reconfigure"):
            params["source"] = "reconfigure"
        if choice is not None:
            params = {"source": choice["source"], "data": choice["data"]}
        dialog = await self.request("flow_init", **params)
        self._choice = data.get("found")
        await self._show_dialog(dialog)

    async def _do(self, data):
        action = data.get("action")
        if action == "start":
            await self._start_dialog(data)
        elif action == "part":
            # something which belongs to an account, e.g. another place
            dialog = await self.request(
                "part_init",
                entry_id=data["entry"],
                kind=data.get("kind"),
                part_id=data.get("part"),
            )
            await self._show_dialog(dialog)
        elif action == "step":
            await self._show_dialog(
                await self.request(
                    "flow_step", flow_id=data["flow"], data=data.get("data")
                )
            )
        elif action == "cancel":
            await self._show_dialog(None)
            await self.request("flow_abort", flow_id=data["flow"])
        elif action == "update":
            if error := self.update():
                raise process.RequestError(error)
            return {}
        elif action == "begin":
            # it runs again because of this request, see Device.integration_apply
            return {}
        elif action == "create":
            # a device the user deleted
            async with self._create_lock:
                if data["device"] in self.devices:
                    await self._create(data["device"])
            return {}
        elif action in ("remove", "reload"):
            params = {"part_id": data["part"]} if data.get("part") else {}
            await self.request(action, entry_id=data["entry"], **params)
            return {}
        else:
            raise process.RequestError(f"unknown action {action}")
        return {"dialog": self._dialog}


class Device:
    """One device of an integration"""

    def __init__(self, module, args):
        self.module = module
        self.logger = module.logger
        self.domain = args[3]
        self.key = args[4]
        self._entry = None
        self._written = {}
        self._sets = None
        # what self._sets was made of
        self._commands = None
        self._events = []
        self._dirty = False
        self._task = None
        self.pictures = pictures.Pictures(self)

    @property
    def name(self):
        return self.module.hash["NAME"]

    @property
    def entry(self):
        return self._entry

    async def define(self):
        _devices[self.domain, self.key] = self
        await self.module.set_get_config(self.get_config())
        if self.module.undefined:
            return None
        if self.domain not in _hubs:
            _in_background(_start_alone(self.domain))
        self._task = self.module.create_async_task(self._attach())
        return None

    async def undefine(self):
        if _devices.get((self.domain, self.key)) is self:
            del _devices[self.domain, self.key]
            if not _has_devices(self.domain):
                _in_background(_stop_unused(self.domain))
        if self._entry is not None and self._entry["fhem"] is self:
            self._entry["fhem"] = None
        await self.pictures.stop()

    @staticmethod
    def get_config():
        return {
            # without a help, FHEMWEB would show it on the page
            "integration": {},
            "integration_apply": {
                "args": ["data"],
                "help": "Answer of the setup dialog (used by the page).",
            },
            "reply": {
                "args": ["rid"],
                "help": "Result of a step of the setup dialog (used by the page).",
            },
            "page": {"help": "The page (used by FHEMWEB)."},
        }

    async def show_integration(self, state):
        await fhem.readingsSingleUpdateIfChanged(
            self.module.hash, "integration", state, 1
        )

    def page(self):
        """The pictures and the integration, which has no FHEM device"""
        page = ""
        if self.pictures.pictures():
            page = page_html(self.name, "fhempyHaPictures", "ha_pictures.js")
        return page + page_html(self.name, "fhempyHaDevice", "ha_integration.js")

    async def integration(self):
        if hub := _hubs.get(self.domain):
            return await hub.answer()
        # deleted by the user, its devices stayed
        return dumps(
            {
                "lang": await page_language(self.module.hash, ""),
                "title": installer.title(self.domain),
                "state": "removed",
            }
        )

    async def integration_apply(self, params):
        if self.domain not in _hubs:
            await _start_alone(self.domain, only_known=False)
        hub = _hubs.get(self.domain)
        if hub is None:
            return dumps({"error": f"{self.name} is not ready"})
        return await hub.apply(params)

    def reply(self, rid):
        hub = _hubs.get(self.domain)
        return hub.reply(rid) if hub else page_answers.PENDING

    async def status(self):
        return await self.pictures.status()

    async def _attach(self):
        """The hub or the device in its cloud may appear later"""
        while True:
            hub = _hubs.get(self.domain)
            entry = hub.attach(self.key, self) if hub else None
            if entry is not None:
                break
            await asyncio.sleep(1)
        self._entry = entry
        self._dirty = True
        await self._write_soon()

    def detach(self):
        """The integration was deleted or defined again"""
        if not self.module.undefined:
            self._task = self.module.create_async_task(self._detach())

    async def _detach(self):
        await self._write(list(self._entry["device"].entities.values()))
        self._entry = None
        await self._attach()

    def changed(self, entity=None):
        """The state of entity changed, None: something about the device"""
        self._dirty = True
        if entity is not None and entity.domain == "event":
            # the same button pressed twice are two events
            self._events.append(entity.readings())
        if self._entry is not None and (self._task is None or self._task.done()):
            self._task = self.module.create_async_task(self._write_soon())

    async def _write_soon(self):
        while self._dirty:
            await asyncio.sleep(COLLECT_TIME)
            self._dirty = False
            await self._write(list(self._entry["device"].entities.values()))

    def _readings(self, entities):
        device, info = self._entry["device"], self._entry["info"]
        readings = {}
        for entity in entities:
            if entity.state is not None:
                readings.update(entity.readings())
        for name in ("model", "manufacturer", "firmware"):
            if info.get(name):
                readings[name] = str(info[name])
        available = device.available
        if available is not None:
            readings["connection"] = "online" if available else "offline"
            if device.main is None:
                readings["state"] = readings["connection"]
        if names := main_values(device.entities.values()):
            readings[MAIN_VALUES] = ",".join(names)
        if names := self.pictures.pictures():
            readings[pictures.READING] = ",".join(names)
        return readings

    async def _write(self, entities):
        hash = self.module.hash
        events, self._events = self._events, []
        readings = self._readings(entities)
        changed = {k: v for k, v in readings.items() if self._written.get(k) != v}
        await self._update_sets()
        await self.pictures.update()
        if changed or events:
            await fhem.readingsBeginUpdate(hash)
            try:
                for name, value in changed.items():
                    await fhem.readingsBulkUpdateIfChanged(hash, name, value)
                for event in events:
                    for name, value in event.items():
                        await fhem.readingsBulkUpdate(hash, name, value)
            finally:
                await fhem.readingsEndUpdate(hash, 1)
        # not the values at the start of fhempy
        news = {k: v for k, v in changed.items() if k in self._written}
        for event in events:
            news.update(event)
        self._written.update(changed)
        self.pictures.event(news)

    # --- set commands ---------------------------------------------------------------

    async def _update_sets(self):
        """The commands depend on what the device can do right now"""
        device = self._entry["device"]
        commands = device.commands()
        has_pictures = bool(self.pictures.pictures())
        if self._commands is not None and (
            commands is self._commands[0] and has_pictures == self._commands[1]
        ):
            return
        self._commands = commands, has_pictures
        conf = {}
        for name, (entity, command) in commands.items():
            conf[name] = {
                "function": "set_command",
                "help": entity.info.get("name") or entity.domain.replace("_", " "),
            }
            if command.value is not None:
                conf[name]["args"] = ["value"]
                conf[name]["options"] = command.options
                conf[name]["text"] = True
                conf[name]["params"] = {"value": {"optional": True}}
        if has_pictures:
            conf["save_picture"] = {
                "help": f"Stores the current picture, the last {pictures.KEEP} "
                "are kept.",
            }
        if conf == self._sets or not conf:
            return
        self._sets = conf
        await self.module.set_set_config(conf)
        await fhem.setDefaultAttrs(self.module.hash, device.attributes())

    async def request(self, cmd, **params):
        hub = _hubs.get(self.domain)
        if hub is None or self._entry is None:
            raise process.RequestError(f"{self.name} is not connected")
        return await hub.request(cmd, **params)

    async def set_command(self, params):
        hub = _hubs.get(self.domain)
        if hub is None or self._entry is None:
            return f"{self.name} is not connected"
        name = params["cmd"]
        entity, _ = self._entry["device"].commands().get(name, (None, None))
        if entity is None:
            return f"{name} is not possible at the moment"
        try:
            # checks the value before anything is sent
            entity.call(name, params.get("value"))
        except translation.CommandError as err:
            return str(err)
        task = asyncio.create_task(self._call(hub, entity, name, params.get("value")))
        self.module.track_async_task(task)
        # quick errors are shown right away, FHEM doesn't wait for slow clouds
        await asyncio.wait({task}, timeout=SET_WAIT)
        return task.result() if task.done() and not task.cancelled() else ""

    async def _call(self, hub, entity, name, value):
        """Returns an error text or ''"""
        error = ""
        try:
            await hub.call(entity, name, value)
        except (process.RequestError, translation.CommandError) as err:
            error = f"{name} failed: {err}"
            self.logger.warning(error)
        await fhem.readingsSingleUpdateIfChanged(
            self.module.hash, "last_error", error or "none", 1
        )
        return error


def local_time_zone():
    """e.g. Europe/Vienna"""
    zone = os.environ.get("TZ", "").lstrip(":")
    if re.fullmatch(r"[A-Za-z_]+/[A-Za-z_/+-]+", zone):
        return zone
    path = os.path.realpath("/etc/localtime")
    if "/zoneinfo/" in path:
        return path.split("/zoneinfo/", 1)[1]
    try:
        with open("/etc/timezone", encoding="utf-8") as f:
            return f.read().strip() or "UTC"
    except OSError:
        return "UTC"


def country_of(time_zone, path="/usr/share/zoneinfo/zone.tab"):
    """e.g. AT for Europe/Vienna, FHEM has no setting for it"""
    try:
        with open(path, encoding="utf-8") as f:
            rows = [line.split() for line in f if not line.startswith("#")]
    except OSError:
        return None
    return next((r[0] for r in rows if len(r) > 2 and r[2] == time_zone), None)
