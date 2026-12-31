"""Runs integrations of Home Assistant on the kernel in this directory.

Started by process.py with the Python of the integrations' environment. Talks
JSON lines: requests on stdin ({"id": 1, "integration": "wled", "cmd": "call", ...}),
answers and events on stdout. Everything the libraries print goes to stderr, the
log file.
"""

import argparse
import asyncio
import base64
import contextvars
import functools
import glob
import hashlib
import importlib
import importlib.util
import json
import logging
import os
import re
import shutil
import signal
import sys
import time

LOG = logging.getLogger("ha_host")
# How long (s) the setup dialog looks for Bluetooth devices. Some only send
# every few seconds, therefore it doesn't stop with the first one.
BLUETOOTH_MIN_SEARCH = 10
BLUETOOTH_MAX_SEARCH = 30
MAX_LINE = 16 * 1024 * 1024
IMAGE_TIMEOUT = 20
# a setup dialog, the others are for the options of an entry or its parts (subentries)
CONFIG = ("config",)
ENDS = ("create_entry", "abort")
# Errors the integration logged during the current step of a setup dialog. The
# dialog itself often only says "unknown error, see the log".
_step_errors = contextvars.ContextVar("step_errors", default=None)


class StepErrors(logging.Handler):
    """Collects them, each step (task) has its own list"""

    def emit(self, record):
        errors = _step_errors.get()
        if errors is not None:
            errors.append(error_text(record))


def error_text(record):
    """One line, without the parameters of addresses: they may contain logins"""
    err = record.exc_info[1] if record.exc_info else None
    text = record.getMessage() if err is None else str(err) or type(err).__name__
    text = re.sub(r"(https?://[^\s?'\"]+)\?[^\s'\"]*", r"\1", text)
    return " ".join(text.split())[:500]


def _json_default(value):
    if isinstance(value, (set, frozenset)):
        return sorted(value, key=str)
    # orjson doesn't know classes made of them, e.g. named tuples
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, float):
        return float(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "as_dict"):
        return value.as_dict()
    return str(value)


def json_line(message):
    import orjson

    try:
        return orjson.dumps(
            message,
            default=_json_default,
            option=orjson.OPT_NON_STR_KEYS
            | orjson.OPT_PASSTHROUGH_DATACLASS
            | orjson.OPT_APPEND_NEWLINE,
        )
    except TypeError:
        # it is stricter, e.g. with very big numbers
        return (json.dumps(message, default=_json_default) + "\n").encode()


class Channel:
    """JSON lines on the original stdin and stdout"""

    def __init__(self):
        # print() of a library must not end up between the JSON lines
        self._out = os.fdopen(os.dup(1), "wb")
        os.dup2(2, 1)
        self._waiting = []
        self.closed = asyncio.Event()

    def send(self, message):
        """Written at the end of this round of the event loop: an update of a
        device usually changes many entities at once"""
        if not self._waiting:
            asyncio.get_running_loop().call_soon(self.flush)
        self._waiting.append(json_line(message))

    def flush(self):
        lines, self._waiting = self._waiting, []
        try:
            self._out.writelines(lines)
            self._out.flush()
        except (BrokenPipeError, ValueError):
            self.closed.set()

    async def lines(self):
        reader = asyncio.StreamReader(limit=MAX_LINE)
        await asyncio.get_running_loop().connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(reader), sys.stdin
        )
        while line := await reader.readline():
            yield json.loads(line)


# entities which are shown with their name, e.g. to choose one
LABELED = ("binary_sensor", "camera", "event")


LIVE_TIMEOUT = 20
# cameras with WebRTC send the addresses for the connection after the answer (s)
CANDIDATE_TIME = 1
NATIVE_LIVE_TIME = 600


def is_native(camera):
    """Its integration answers offers itself"""
    from homeassistant.components.camera import Camera

    return (
        type(camera).async_handle_async_webrtc_offer
        is not Camera.async_handle_async_webrtc_offer
    )


def with_candidates(sdp, candidates):
    """Adds each candidate to its part (m= line) of the SDP"""
    head, *parts = sdp.replace("\r\n", "\n").rstrip("\n").split("\nm=")
    for candidate in candidates:
        index = getattr(candidate, "sdp_m_line_index", None) or 0
        text = candidate.candidate.removeprefix("a=").strip()
        if text and index < len(parts):
            parts[index] += f"\na={text}"
    return "\nm=".join([head, *parts]).replace("\n", "\r\n") + "\r\n"


def stable_key(*parts):
    """Short key which survives a new device registry"""
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:10]


class Host:
    """One integration"""

    def __init__(self, hass, domain, channel, language):
        self.hass = hass
        self.domain = domain
        self.channel = channel
        self.language = language
        self.texts = None
        self._class_texts = {}
        self._entities = {}
        self._devices = {}
        self._flows = {}
        self._tasks = set()
        self._reauth = None
        self._stop_watching = None
        self._sent = {}
        self._library = None

    # --- start and stop -----------------------------------------------------

    async def start(self):
        import library_fixes
        from ha_forms import Texts
        from homeassistant import loader
        from homeassistant.config_entries import ConfigEntryState
        from homeassistant.setup import async_setup_component

        hass = self.hass
        integration = await loader.async_get_integration(hass, self.domain)
        if not integration.is_built_in:
            # otherwise only the log says what is missing
            await integration.async_get_platforms(["config_flow"])
        self.texts = await hass.async_add_executor_job(
            Texts, str(integration.file_path), self.language
        )
        for domain in LABELED:
            try:
                component = await loader.async_get_integration(hass, domain)
            except loader.IntegrationNotFound:
                # cameras are only installed with an integration which has some
                continue
            self._class_texts[domain] = await hass.async_add_executor_job(
                class_texts, str(component.file_path), self.language
            )
        await hass.async_add_executor_job(library_fixes.apply, self.domain, hass)
        ok = await async_setup_component(hass, self.domain, {})
        # started again: Home Assistant sets up its entries only the first time
        for entry in self.entries():
            if entry.state is ConfigEntryState.NOT_LOADED and not entry.disabled_by:
                await hass.config_entries.async_setup(entry.entry_id)
        self.send_entries()
        self.send({"event": "ready", "ok": ok})
        self._stop_watching = hass.config_entries.flow.async_subscribe_flow(
            self._on_flow
        )
        self._send_reauth()

    async def stop(self):
        """The other integrations go on"""
        if self._stop_watching is not None:
            self._stop_watching()
        for task in self._tasks:
            task.cancel()
        for flow_id in list(self._flows):
            await self.do_flow_abort(flow_id)
        for entry in self.entries():
            await self.hass.config_entries.async_unload(entry.entry_id)

    def send(self, message):
        self.channel.send({"integration": self.domain, **message})

    def create_task(self, coro):
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def has_entity(self, entity_id):
        return entity_id in self._entities

    def has_flow(self, flow_id):
        """A dialog may go on before its first step was sent"""
        if flow_id in self._flows:
            return True
        flows = self.hass.config_entries.flow.async_progress_by_handler(self.domain)
        return any(flow["flow_id"] == flow_id for flow in flows)

    # --- entries --------------------------------------------------------------

    def entries(self):
        return self.hass.config_entries.async_entries(self.domain)

    def send_entries(self):
        self.send(
            {
                "event": "entries",
                "entries": [
                    {
                        "id": entry.entry_id,
                        "title": entry.title,
                        "state": entry.state.value,
                        "reason": entry.reason or self._failure(entry),
                        "options": entry.supports_options,
                        "reconfigure": entry.supports_reconfigure,
                        **self._parts(entry),
                    }
                    for entry in self.entries()
                ],
            }
        )

    def _parts(self, entry):
        """What belongs to an account, e.g. the places of a weather service, and
        what can be added to it"""

        def text(kind, *path, default):
            return self.texts.get("config_subentries", kind, *path, default=default)

        kinds = entry.supported_subentry_types
        return {
            "parts": [
                {
                    "id": part.subentry_id,
                    "title": part.title,
                    "kind": text(part.subentry_type, "entry_type", default=""),
                    "reconfigure": kinds.get(part.subentry_type, {}).get(
                        "supports_reconfigure", False
                    ),
                }
                for part in entry.subentries.values()
            ],
            "add": [
                [kind, text(kind, "initiate_flow", "user", default=kind)]
                for kind in kinds
            ],
        }

    def _failure(self, entry):
        """Home Assistant only writes unexpected errors into its log"""
        if entry.state.value != "setup_error":
            return None
        failure = self.hass.config_entries.failures.get(entry.entry_id)
        return failure or "error in the integration, see the log file"

    def _on_flow(self, change, flow_id):
        """A dialog which the user didn't start began or ended"""
        self._send_reauth()

    def _send_reauth(self):
        """The integration asks for a new login with a flow of its own"""
        flows = [
            flow["flow_id"]
            for flow in self.hass.config_entries.flow.async_progress_by_handler(
                self.domain
            )
            if flow["context"].get("source") == "reauth"
        ]
        if flows != self._reauth:
            self._reauth = flows
            self.send({"event": "reauth", "flows": flows})

    # --- devices and entities ---------------------------------------------------

    def _device_info(self, device_id, entry_id):
        """Key of the FHEM device and its description"""
        from homeassistant.helpers import device_registry as dr

        device = dr.async_get(self.hass).async_get(device_id) if device_id else None
        if device is None:
            # entities without a device belong to the account/hub itself
            entry = self.hass.config_entries.async_get_entry(entry_id or "")
            title = entry.title if entry else self.domain
            unique = (entry.unique_id if entry else None) or entry_id or self.domain
            return {"key": stable_key("entry", str(unique)), "name": title}
        # Home Assistant joins the same device of several integrations
        ids = sorted(
            ":".join(map(str, i)) for i in device.identifiers if i[0] == self.domain
        )
        ids = ids or sorted(":".join(c) for c in getattr(device, "connections", ()))
        return {
            "key": stable_key("device", *ids),
            "name": device.name_by_user or device.name or self.domain,
            "manufacturer": getattr(device, "manufacturer", None),
            "model": getattr(device, "model", None),
            "firmware": getattr(device, "sw_version", None),
            "url": getattr(device, "configuration_url", None),
        }

    def _entity_info(self, entity_id, state):
        from homeassistant.helpers import entity_registry as er

        entry = er.async_get(self.hass).async_get(entity_id)
        domain, object_id = entity_id.split(".", 1)
        device = self._device_info(
            entry.device_id if entry else None, entry.config_entry_id if entry else None
        )
        self._announce(device)
        info = {
            "entity_id": entity_id,
            "domain": domain,
            "device": device["key"],
            "name": object_id,
            "main": False,
            "category": None,
            "unique": entity_id,
        }
        if domain == "camera":
            info["motion_detection"] = self._has_motion_switch(entity_id)
        if entry is not None:
            name = entry.original_name
            info.update(
                name=name or "",
                label=self._label(domain, entry) or name or "",
                main=not name,
                category=entry.entity_category and entry.entity_category.value,
                unique=f"{domain}:{entry.unique_id}",
            )
        return info

    def _label(self, domain, entry):
        """The name in the language of the user, the readings are English"""
        if domain not in LABELED:
            return ""
        label = ""
        if entry.translation_key:
            label = self.texts.get("entity", domain, entry.translation_key, "name")
        elif device_class := entry.device_class or entry.original_device_class:
            texts = self._class_texts[domain]
            label = texts.get("entity_component", device_class, "name")
        # with a placeholder: only the entity knows its value
        return "" if "{" in label else label

    def _has_motion_switch(self, entity_id):
        """Home Assistant offers it for all cameras, most don't have it"""
        from homeassistant.components.camera import Camera
        from homeassistant.components.camera.const import DATA_COMPONENT

        camera = type(self.hass.data[DATA_COMPONENT].get_entity(entity_id))
        return any(
            getattr(camera, name) is not getattr(Camera, name)
            for name in ("enable_motion_detection", "async_enable_motion_detection")
        )

    def _announce(self, device):
        if self._devices.get(device["key"]) != device:
            self._devices[device["key"]] = device
            self.send({"event": "device", **device})

    def on_state(self, event):
        entity_id = event.data["entity_id"]
        state = event.data["new_state"]
        if state is None:
            self._sent.pop(entity_id, None)
            if self._entities.pop(entity_id, None) is not None:
                self.send({"event": "removed", "entity_id": entity_id})
            return
        if entity_id not in self._entities:
            self._send_entity(self._entity_info(entity_id, state))
        self._send_state(state)

    def _send_entity(self, info):
        self._entities[info["entity_id"]] = info
        self._sent.pop(info["entity_id"], None)
        self.send({"event": "entity", **info})

    def _send_state(self, state):
        """The attributes only if they changed: most of the time it is the
        value alone, and Home Assistant keeps the same object then"""
        message = {
            "event": "state",
            "entity_id": state.entity_id,
            "state": state.state,
        }
        if self._sent.get(state.entity_id) is not state.attributes:
            self._sent[state.entity_id] = state.attributes
            message["attributes"] = dict(state.attributes)
        self.send(message)

    def on_device(self, event):
        """e.g. a new name or firmware"""
        if event.data["action"] != "update":
            return
        info = self._device_info(event.data["device_id"], None)
        if info["key"] in self._devices:
            self._announce(info)

    def on_registry(self, event):
        """The integration renamed an entity or moved it to another device"""
        if event.data["action"] != "update":
            return
        entity_id = event.data["entity_id"]
        state = self.hass.states.get(entity_id)
        if entity_id in self._entities and state is not None:
            info = self._entity_info(entity_id, state)
            if info != self._entities[entity_id]:
                self._send_entity(info)
                self._send_state(state)

    # --- setup dialogs ------------------------------------------------------------

    def _manager(self, base):
        entries = self.hass.config_entries
        managers = {"options": "options", "config_subentries": "subentries"}
        return getattr(entries, managers.get(base[0], "flow"))

    def _dialog(self, result, base, schema_errors=None):
        """base: what the dialog is for, it is also the place of its texts"""
        from ha_forms import dialog

        self._flows[result["flow_id"]] = (result, base)
        answer = dialog(result, self.texts, self.hass, base, schema_errors)
        if answer["type"] == "create_entry" and base == CONFIG:
            answer["entry"] = result["result"].entry_id
        logged = _step_errors.get()
        if logged and (answer.get("errors") or answer["type"] == "abort"):
            answer["cause"] = logged[-1]
        return answer

    def on_flow_progress(self, flow_id):
        """A dialog which waits for something (e.g. a login) goes on"""
        self.create_task(self._continue_flow(flow_id))

    async def _continue_flow(self, flow_id):
        result = await self.do_flow_step(flow_id)
        self.send({"event": "flow", "dialog": result})

    async def do_part_init(self, entry_id, kind=None, part_id=None):
        """Adds something to an account or, with part_id, changes it"""
        _step_errors.set([])
        entries = self.hass.config_entries
        context = {"source": "user"}
        if part_id:
            kind = entries.async_get_entry(entry_id).subentries[part_id].subentry_type
            context = {"source": "reconfigure", "subentry_id": part_id}
        result = await entries.subentries.async_init((entry_id, kind), context=context)
        return self._dialog(result, ("config_subentries", kind))

    def _try_again(self, entry_id):
        """The integration only notices a new part while it runs. It may have failed
        because there was none."""
        entry = self.hass.config_entries.async_get_entry(entry_id)
        if entry and entry.state.value in ("setup_error", "setup_retry"):
            self.hass.config_entries.async_schedule_reload(entry_id)

    async def do_flow_init(self, entry_id=None, source=None, data=None):
        """New account/device or, with entry_id, the options of an existing one.
        source "reconfigure": what was entered when the entry was set up.
        source, data: a device autodiscovery found"""
        _step_errors.set([])
        base = CONFIG
        if source == "reconfigure":
            await self._forget_dialogs()
            result = await self.hass.config_entries.flow.async_init(
                self.domain, context={"source": source, "entry_id": entry_id}
            )
        elif entry_id:
            base = ("options",)
            result = await self.hass.config_entries.options.async_init(entry_id)
        elif source:
            await self._forget_dialogs()
            result = await self._found_flow(source, data)
        else:
            result = await self._start_flow()
        return self._dialog(result, base)

    async def do_discovered(self, source, data):
        """Why a found device can't be set up, usually because the integration has it.
        None: it can. Home Assistant does the same with everything it finds."""
        result = await self._found_flow(source, data)
        if result["type"] == "abort":
            return result["reason"]
        if result["type"] == "create_entry":
            return "already_configured"
        self.hass.config_entries.flow.async_abort(result["flow_id"])
        return None

    async def _found_flow(self, source, data):
        """The integration reads the address etc. from what was found"""
        import discovered

        info = await discovered.service_info(self.hass, source, data)
        return await self.hass.config_entries.flow.async_init(
            self.domain, context={"source": source}, data=info
        )

    async def _forget_dialogs(self):
        """Earlier ones, e.g. of a closed page. The integration refuses a second one
        for the same device."""
        for flow in self.hass.config_entries.flow.async_progress_by_handler(
            self.domain
        ):
            if flow["context"].get("source") != "reauth":
                await self.do_flow_abort(flow["flow_id"])

    async def _start_flow(self):
        async def start():
            return await self.hass.config_entries.flow.async_init(
                self.domain, context={"source": "user"}
            )

        from homeassistant.loader import async_get_integration

        scanner = bluetooth_scanner(self.hass)
        integration = await async_get_integration(self.hass, self.domain)
        if scanner is None or "bluetooth_adapters" not in integration.dependencies:
            return await start()
        await asyncio.sleep(scanner.started + BLUETOOTH_MIN_SEARCH - time.monotonic())
        end = time.monotonic() + BLUETOOTH_MAX_SEARCH - BLUETOOTH_MIN_SEARCH
        while True:
            result = await start()
            if result.get("reason") != "no_devices_found" or time.monotonic() > end:
                return result
            await asyncio.sleep(2)

    async def do_flow_step(self, flow_id, data=None):
        from homeassistant.data_entry_flow import InvalidData, UnknownFlow

        _step_errors.set([])
        last, base = self._flows.get(flow_id, (None, CONFIG))
        try:
            result = await self._manager(base).async_configure(flow_id, data)
        except InvalidData as err:
            errors = {
                str(name): "\n".join(map(str, found))
                if isinstance(found, list)
                else str(found)
                for name, found in err.schema_errors.items()
            }
            return self._dialog(last, base, errors)
        except UnknownFlow:
            self._flows.pop(flow_id, None)
            return {"type": "abort", "reason": "expired", "description": ""}
        if base[0] == "config_subentries" and result["type"] in ENDS:
            self._try_again(result["handler"][0])
        return self._dialog(result, base)

    async def do_flow_abort(self, flow_id):
        from homeassistant.data_entry_flow import UnknownFlow

        _, base = self._flows.pop(flow_id, (None, CONFIG))
        try:
            self._manager(base).async_abort(flow_id)
        except UnknownFlow:
            pass

    # --- commands -------------------------------------------------------------------

    async def do_call(self, domain, service, data=None, entity_id=None):
        """Calls a service (action) of Home Assistant"""
        if entity_id:
            # Home Assistant only writes a line into its log
            state = self.hass.states.get(entity_id)
            if state is None or state.state == "unavailable":
                raise RuntimeError("the device is not reachable")
        target = {"entity_id": entity_id} if entity_id else None
        await self.hass.services.async_call(
            domain, service, data or {}, blocking=True, target=target
        )

    async def do_picture(self, entity_id, width=None, small=None):
        """Current picture of a camera or an image, e.g. the map of a robot.
        width: not wider, small: width of a second one for a list"""
        if entity_id.startswith("camera."):
            from homeassistant.components import camera as component
        else:
            from homeassistant.components import image as component
        picture = await component.async_get_image(
            self.hass, entity_id, timeout=IMAGE_TIMEOUT
        )
        result = {"type": picture.content_type}
        for key, size in (("data", width), ("small", small)):
            if key == "small" and not small:
                continue
            content = picture.content
            if size and picture.content_type in ("image/jpeg", "image/jpg"):
                content = await self.hass.async_add_executor_job(
                    smaller_picture, picture, size
                )
            result[key] = base64.b64encode(content).decode()
        return result

    async def do_live(self, entity_id, offer):
        """Address of the stream, or the answer to the WebRTC offer if the
        camera (e.g. of Ring) connects to the browser itself"""
        from homeassistant.components.camera.const import DATA_COMPONENT

        camera = self.hass.data[DATA_COMPONENT].get_entity(entity_id)
        if camera is None:
            raise RuntimeError("the camera is not reachable")
        if is_native(camera):
            return {"answer": await self._native_live(camera, offer), "talk": True}
        async with asyncio.timeout(LIVE_TIMEOUT):
            source = await camera.stream_source()
        if not source:
            raise RuntimeError("the camera has no live picture")
        if self.domain == "generic" and not source.startswith("ffmpeg:"):
            # like Home Assistant: any address ffmpeg understands
            source = f"ffmpeg:{source}"
        return {"source": source, "ffmpeg": shutil.which("ffmpeg")}

    async def _native_live(self, camera, offer):
        """The candidates are added to the answer: there is no connection to
        the browser which could send them later"""
        from homeassistant.components.camera import (
            WebRTCAnswer,
            WebRTCCandidate,
            WebRTCError,
        )

        session = os.urandom(8).hex()
        messages = asyncio.Queue()
        self.create_task(self._close_live(camera, session))
        await camera.async_handle_async_webrtc_offer(
            offer, session, messages.put_nowait
        )
        answer, candidates, wait = None, [], LIVE_TIMEOUT
        while True:
            try:
                async with asyncio.timeout(wait):
                    message = await messages.get()
            except TimeoutError:
                break
            if isinstance(message, WebRTCError):
                raise RuntimeError(message.message or message.code)
            if isinstance(message, WebRTCAnswer):
                answer, wait = message.answer, CANDIDATE_TIME
            elif isinstance(message, WebRTCCandidate):
                candidates.append(message.candidate)
        if answer is None:
            raise RuntimeError("the camera didn't answer")
        return with_candidates(answer, candidates)

    @staticmethod
    async def _close_live(camera, session):
        """The browser can't tell that it was closed"""
        await asyncio.sleep(NATIVE_LIVE_TIME)
        camera.close_webrtc_session(session)

    # --- recordings -------------------------------------------------------------------

    @property
    def library(self):
        from media import Library, MediaServer

        if self._library is None:
            server = self.hass.data.setdefault("fhempy_media", MediaServer(self.hass))
            self._library = Library(self.hass, self.domain, server)
        return self._library

    async def do_recordings(self, entity_id, folder):
        """A folder of the recordings, "": the first one of the camera"""
        from homeassistant.helpers import device_registry as dr, entity_registry as er

        entry = er.async_get(self.hass).async_get(entity_id)
        device = entry and dr.async_get(self.hass).async_get(entry.device_id)
        name = device.name if device else None
        return await self.library.browse(folder, entity_id, name)

    async def do_recording(self, item):
        """Address of a video, or a picture"""
        return {**await self.library.file(item), "ffmpeg": shutil.which("ffmpeg")}

    async def do_recording_part(self, url, start):
        """Address and position to play an HLS recording from start (s)"""
        return await self.library.part(url, start)

    async def do_recording_picture(self, url):
        """Small picture of a recording"""
        return await self.library.picture(url)

    async def do_services(self):
        """The services of the integration itself, e.g. roborock.get_maps"""
        services = self.hass.services.async_services_for_domain(self.domain)
        return sorted(services)

    async def do_remove(self, entry_id, part_id=None):
        """An account, or only a part of it"""
        entries = self.hass.config_entries
        if part_id:
            entries.async_remove_subentry(entries.async_get_entry(entry_id), part_id)
        else:
            await entries.async_remove(entry_id)
        self.send_entries()

    async def do_reload(self, entry_id):
        await self.hass.config_entries.async_reload(entry_id)


class Kernel:
    """All integrations on one Home Assistant core"""

    def __init__(self, hass, channel):
        self.hass = hass
        self.channel = channel
        self.hosts = {}
        self._tasks = set()
        self._sources = None

    async def start(self):
        from homeassistant import config_entries
        from homeassistant.const import EVENT_STATE_CHANGED
        from homeassistant.core import callback
        from homeassistant.data_entry_flow import EVENT_DATA_ENTRY_FLOW_PROGRESSED
        from homeassistant.helpers import device_registry as dr, entity_registry as er
        from homeassistant.helpers.dispatcher import async_dispatcher_connect
        from homeassistant.helpers.entity import entity_sources

        self._sources = functools.partial(entity_sources, self.hass)

        def listener(func):
            # without a marked function the bus calls it in a thread
            @callback
            def call(*args):
                func(*args)

            return call

        for event_type, func in (
            (EVENT_STATE_CHANGED, self._on_state),
            (dr.EVENT_DEVICE_REGISTRY_UPDATED, self._on_device),
            (er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_registry),
            (EVENT_DATA_ENTRY_FLOW_PROGRESSED, self._on_flow_progress),
        ):
            self.hass.bus.async_listen(event_type, listener(func))
        async_dispatcher_connect(
            self.hass,
            config_entries.SIGNAL_CONFIG_ENTRY_CHANGED,
            listener(self._on_entry),
        )
        await self.hass.async_start()
        self.channel.send({"event": "started"})

    def create_task(self, coro):
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    # --- events: to the integration they belong to ----------------------------------

    def _on_state(self, event):
        entity_id = event.data["entity_id"]
        source = self._sources().get(entity_id)
        if source is not None:
            host = self.hosts.get(source["domain"])
            if host is not None:
                host.on_state(event)
            return
        # already removed
        for host in self.hosts.values():
            if host.has_entity(entity_id):
                host.on_state(event)

    def _on_device(self, event):
        for host in self.hosts.values():
            host.on_device(event)

    def _on_registry(self, event):
        for host in self.hosts.values():
            host.on_registry(event)

    def _on_flow_progress(self, event):
        for host in self.hosts.values():
            if host.has_flow(event.data["flow_id"]):
                host.on_flow_progress(event.data["flow_id"])

    def _on_entry(self, change, entry):
        host = self.hosts.get(entry.domain)
        if host is not None:
            host.send_entries()

    # --- requests -------------------------------------------------------------------

    async def do_start(self, domain, language):
        from homeassistant.loader import async_clear_custom_components_cache

        # the libraries and the integrations of GitHub may be new since the start
        importlib.invalidate_caches()
        async_clear_custom_components_cache(self.hass)
        await self.hass.async_add_executor_job(provide_ffmpeg)
        host = self.hosts[domain] = Host(self.hass, domain, self.channel, language)
        await host.start()

    async def do_stop(self, domain):
        host = self.hosts.pop(domain, None)
        if host is not None:
            await host.stop()

    async def do_forget(self, domain):
        """The integration was deleted, with its accounts"""
        await self.do_stop(domain)
        for entry in self.hass.config_entries.async_entries(domain):
            await self.hass.config_entries.async_remove(entry.entry_id)

    async def do_bluetooth(self, domain, advertisements):
        """What fhempy received"""
        scanner = bluetooth_scanner(self.hass)
        if scanner is not None:
            scanner.receive(advertisements)

    async def handle(self, request):
        domain = request.pop("integration")
        cmd = request.pop("cmd")
        answer = {"id": request.pop("id")}
        try:
            if cmd in ("start", "stop", "forget", "bluetooth"):
                result = await getattr(self, "do_" + cmd)(domain, **request)
            elif domain in self.hosts:
                result = await getattr(self.hosts[domain], "do_" + cmd)(**request)
            else:
                raise RuntimeError(f"{domain} is not running")
            answer["result"] = result
        except Exception as err:
            LOG.debug("request failed", exc_info=True)
            answer["error"] = str(err) or type(err).__name__
        self.channel.send(answer)


@functools.cache
def class_texts(component_dir, language):
    """Texts of the entity classes, the same for all integrations"""
    from ha_forms import Texts

    return Texts(component_dir, language)


def smaller_picture(picture, width):
    from homeassistant.components.camera.img_util import scale_jpeg_camera_image

    return scale_jpeg_camera_image(picture, width, 1)


def provide_ffmpeg():
    """Everybody finds the one of the environment if the system has none, see
    FFMPEG_PACKAGE in installer.py"""
    folder = os.path.dirname(sys.executable)
    if folder not in os.environ["PATH"].split(os.pathsep):
        os.environ["PATH"] += os.pathsep + folder
    if shutil.which("ffmpeg"):
        return
    spec = importlib.util.find_spec("imageio_ffmpeg")
    if spec is None:
        return
    for path in glob.glob(
        os.path.join(os.path.dirname(spec.origin), "binaries", "ffmpeg-*")
    ):
        link = os.path.join(folder, "ffmpeg")
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(path, link)
        return


def bluetooth_scanner(hass):
    """None if no integration uses Bluetooth, its libraries are not loaded then"""
    if "bluetooth" not in hass.config.components:
        return None
    from homeassistant.components import bluetooth

    return bluetooth.scanner(hass)


@functools.cache
def has_platform(name):
    return importlib.util.find_spec(f"homeassistant.components.{name}") is not None


def config_entries_of(hass):
    from homeassistant.config_entries import ConfigEntries

    class Entries(ConfigEntries):
        """Leaves out what FHEM can't show, e.g. calendars"""

        def __init__(self, *args):
            super().__init__(*args)
            # why the entities of an entry (id) could not be loaded
            self.failures = {}

        async def async_forward_entry_setups(self, entry, platforms):
            platforms = [p for p in platforms if has_platform(str(p))]
            self.failures.pop(entry.entry_id, None)
            try:
                await super().async_forward_entry_setups(entry, platforms)
            except Exception as err:
                self.failures[entry.entry_id] = str(err) or type(err).__name__
                raise

        async def async_unload_platforms(self, entry, platforms):
            platforms = [p for p in platforms if has_platform(str(p))]
            return await super().async_unload_platforms(entry, platforms)

    return Entries(hass, {})


async def create_hass(config_dir, settings):
    from homeassistant import loader
    from homeassistant.components.http import HomeAssistantHTTP
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers import (
        area_registry,
        category_registry,
        device_registry,
        entity,
        entity_registry,
        floor_registry,
        frame,
        issue_registry,
        label_registry,
        restore_state,
        translation,
    )
    from homeassistant.helpers.storage import get_internal_store_manager

    hass = HomeAssistant(config_dir)
    hass.http = HomeAssistantHTTP()
    config = hass.config
    # names of entities stay English, the readings are made of them
    config.language = "en"
    config.latitude = float(settings.get("latitude") or 0)
    config.longitude = float(settings.get("longitude") or 0)
    config.elevation = int(float(settings.get("altitude") or 0))
    config.country = settings.get("country") or None
    await config.async_set_time_zone(settings.get("time_zone") or "UTC")
    # everybody else gets the real one from Home Assistant's bootstrap
    config.components.add("homeassistant")
    loader.async_setup(hass)
    entity.async_setup(hass)
    frame.async_setup(hass)
    translation.async_setup(hass)
    device_registry.async_setup(hass)
    hass.config_entries = config_entries_of(hass)
    await get_internal_store_manager(hass).async_initialize()
    # they wait for each other
    registries = (
        area_registry,
        category_registry,
        floor_registry,
        label_registry,
        device_registry,
        entity_registry,
        issue_registry,
        restore_state,
    )
    await asyncio.gather(
        hass.config_entries.async_initialize(),
        *(registry.async_load(hass) for registry in registries),
    )
    return hass


async def main(args):
    logging.basicConfig(
        stream=sys.stderr,
        level=args.loglevel.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger().addHandler(StepErrors(logging.ERROR))
    channel = Channel()
    hass = await create_hass(args.config, json.loads(args.settings))
    kernel = Kernel(hass, channel)
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, channel.closed.set)
    try:
        await kernel.start()

        async def read():
            async for request in channel.lines():
                kernel.create_task(kernel.handle(request))
            channel.closed.set()

        kernel.create_task(read())
        await channel.closed.wait()
    finally:
        await hass.async_stop(force=True)
        channel.flush()


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", required=True, help="files of Home Assistant")
    parser.add_argument("--config", required=True, help="data of the integrations")
    parser.add_argument("--settings", default="{}", help="location, JSON")
    parser.add_argument("--loglevel", default="warning")
    return parser.parse_args()


if __name__ == "__main__":
    ARGS = parse_args()
    # the kernel wins over the files of Home Assistant, see homeassistant/__init__
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [ARGS.src]
    if here in sys.path:
        sys.path.remove(here)
    sys.path.insert(0, here)
    # custom_components, the integrations from GitHub. Last: a library wins
    sys.path.append(ARGS.config)
    asyncio.run(main(ARGS))
