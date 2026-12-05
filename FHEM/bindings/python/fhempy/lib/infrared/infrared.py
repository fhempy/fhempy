"""Infrared (and 433/868 MHz radio) remote control with ESPHome IR/RF proxies.

An ESP with ESPHome (infrared: platform ir_rf_proxy, ESPHome 2026.1 or newer)
sends and receives the signals, this module keeps the codes. Every learned
code is a set command of the device, e.g. set tv_remote power. Codes are
learned from the original remote (receiver needed) or added from a protocol
(NEC, Samsung, Sony, Pronto hex, raw timings), see codes.py.
"""

import asyncio
import functools
import ipaddress
import json
import os

from aioesphomeapi import APIClient, ReconnectLogic
from aioesphomeapi.core import (
    InvalidAuthAPIError,
    InvalidEncryptionKeyAPIError,
    RequiresEncryptionAPIError,
)
from aioesphomeapi.model import InfraredInfo, RadioFrequencyInfo

from .. import fhem, generic, utils
from ..core.zeroconf import zeroconf
from . import codes

USAGE = "Usage: define <name> fhempy infrared <host>[:port] [encryption_key]"
DEFAULT_PORT = 6053
LEARN_TIMEOUT = 30
TRANSMITTER = 1
RECEIVER = 2
RF_FREQUENCY = 433_920_000
# commands of the module, learned codes can't use these names
BUILTIN = (
    "learn",
    "add",
    "send",
    "send_nec",
    "send_samsung",
    "send_sony",
    "send_pronto",
    "send_raw",
    "delete",
    "rename",
    "cancel",
)


def _is_ip(text):
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


def _parse_host(text):
    host, sep, port = text.rpartition(":")
    if sep and port.isdigit() and "]" not in port:
        return host.strip("[]"), int(port)
    return text, DEFAULT_PORT


def _encryption_key(args, argsh):
    """FHEM's parseParams() treats every word with "=" as key=value, a Base64
    key with padding ("...xyz=") arrives as {"...xyz": ""}"""
    if len(args) > 4:
        return args[4].strip("'\"") or None
    if argsh:
        name, value = next(iter(argsh.items()))
        return f"{name}={value}"
    return None


class infrared(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self._errors = utils.ErrorLogger(logger)
        self._cli = None
        self._reconnect = None
        self._unsubscribe = None
        # key -> {"kind": "ir"|"rf", "caps": int, "frequency": Hz, "name": str}
        self._entities = {}
        self._codes = {}
        self._learning = None
        self._learn_task = None

    @staticmethod
    def validate_define(args, argsh):
        if len(args) in (4, 5) and not argsh:
            return None
        if len(args) == 4 and len(argsh) <= 1:
            return None
        return USAGE

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        error = self.validate_define(args, argsh)
        if error:
            return error
        await super().Define(hash, args, argsh)
        await self.set_icon("it_remote")
        self._host, self._port = _parse_host(args[3])
        self._key = _encryption_key(args, argsh)
        await utils.run_blocking(functools.partial(self.load))
        await self.update_set_config()
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdate(self.hash, "state", "connecting")
        await fhem.readingsBulkUpdateIfChanged(self.hash, "codes", len(self._codes))
        await fhem.readingsEndUpdate(self.hash, 1)
        self.create_async_task(self._start())

    # --- codes ----------------------------------------------------------------

    def data_path(self):
        return os.path.join(
            os.getcwd(), ".fhempy", "infrared", f"{self.hash['NAME']}.json"
        )

    def load(self):
        try:
            with open(self.data_path(), encoding="utf-8") as file:
                data = json.load(file)
            if isinstance(data.get("codes"), dict):
                self._codes = data["codes"]
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            self.logger.exception("Failed to read the stored codes")

    def _write(self, text):
        path = self.data_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(tmp, path)

    async def save(self):
        text = json.dumps({"codes": self._codes}, indent=1, sort_keys=True)
        await utils.run_blocking(functools.partial(self._write, text))
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "codes", len(self._codes), 1
        )

    def _check_name(self, name):
        if not codes.NAME_RE.match(name or ""):
            return f"invalid name {name}: letters, digits and _, start with a letter"
        if name in BUILTIN:
            return f"{name} is a command of this module, choose another name"
        return None

    async def update_set_config(self):
        conf = {
            "learn": {
                "args": ["name"],
                "help": "Learns a code from the original remote: press the button "
                f"within {LEARN_TIMEOUT} s. The code becomes a set command, "
                "e.g. set <device> power.",
            },
            "add": {
                "args": ["name", "protocol", "code"],
                "params": {"code": {"optional": True}},
                "text": True,
                "help": "Adds a code without receiver: add <name> nec|samsung "
                "<address> <command>, add <name> sony <address> <command> "
                "[12|15|20], add <name> pronto <hex words>, add <name> raw "
                "<timings in µs>, e.g. add power nec 0x04 0x08.",
            },
            "send": {
                "args": ["name"],
                "options": ",".join(sorted(self._codes)),
                "help": "Sends a learned code.",
            },
            "send_nec": {
                "args": ["address", "command"],
                "help": "Sends a NEC code, e.g. send_nec 0x04 0x08.",
            },
            "send_samsung": {
                "args": ["address", "command"],
                "help": "Sends a Samsung code, e.g. send_samsung 0x07 0x02.",
            },
            "send_sony": {
                "args": ["address", "command", "bits"],
                "params": {"bits": {"optional": True}},
                "help": "Sends a Sony code, e.g. send_sony 1 21.",
            },
            "send_pronto": {
                "args": ["code"],
                "text": True,
                "help": "Sends a Pronto hex code (0000 006D ...).",
            },
            "send_raw": {
                "args": ["timings"],
                "text": True,
                "help": "Sends raw timings in µs, positive = on, negative = "
                "off, e.g. send_raw 9000,-4500,560,-560,...",
            },
            "delete": {
                "args": ["name"],
                "options": ",".join(sorted(self._codes)),
                "help": "Deletes a code.",
            },
            "rename": {"args": ["old", "new"], "help": "Renames a code."},
            "cancel": {"help": "Stops learning."},
        }
        if not self._codes:
            del conf["send"]["options"]
            del conf["delete"]["options"]
        for name in sorted(self._codes):
            conf[name] = {
                "function": "set_code",
                "function_param": name,
                "help": f"Sends {codes.text_of(self._codes[name])}.",
            }
        await self.set_set_config(conf)

    # --- ESPHome ----------------------------------------------------------------

    async def _start(self):
        azc = zeroconf.get_instance(self.logger).get_async_zeroconf()
        self._cli = APIClient(
            self._host,
            self._port,
            "",
            client_info="fhempy",
            zeroconf_instance=azc,
            noise_psk=self._key,
        )
        name = self._host.removesuffix(".local")
        self._reconnect = ReconnectLogic(
            client=self._cli,
            on_connect=self._on_connect,
            on_disconnect=self._on_disconnect,
            on_connect_error=self._on_connect_error,
            zeroconf_instance=azc,
            name=None if _is_ip(name) else name,
        )
        await self._reconnect.start()

    @staticmethod
    def entities_of(infos):
        """IR/RF entities of the ESPHome device"""
        result = {}
        for info in infos:
            if isinstance(info, InfraredInfo):
                result[info.key] = {
                    "kind": "ir",
                    "caps": info.capabilities,
                    "frequency": codes.DEFAULT_CARRIER,
                    "name": info.name,
                }
            elif isinstance(info, RadioFrequencyInfo):
                frequency = info.frequency_min or info.frequency_max or RF_FREQUENCY
                result[info.key] = {
                    "kind": "rf",
                    "caps": info.capabilities,
                    "frequency": frequency,
                    "name": info.name,
                }
        return result

    def _with(self, kind, cap):
        return [
            k
            for k, e in self._entities.items()
            if e["kind"] == kind and e["caps"] & cap
        ]

    async def _on_connect(self):
        try:
            info = await self._cli.device_info()
            infos, _ = await self._cli.list_entities_services()
        except Exception as exc:
            self._errors.failed("Failed to read the device", exc=exc)
            return
        self._entities = self.entities_of(infos)
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "name", info.name)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "model", info.model)
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "esphome_version", info.esphome_version
        )
        for kind in ("ir", "rf"):
            parts = []
            if self._with(kind, TRANSMITTER):
                parts.append("send")
            if self._with(kind, RECEIVER):
                parts.append("receive")
            await fhem.readingsBulkUpdateIfChanged(
                self.hash, kind, ",".join(parts) or "none"
            )
        await fhem.readingsEndUpdate(self.hash, 1)
        if not self._entities:
            await fhem.readingsSingleUpdate(
                self.hash, "state", "no infrared configured", 1
            )
            self.logger.error(
                f"{info.name} has no IR/RF proxy, add 'infrared:' with "
                "'platform: ir_rf_proxy' to its ESPHome YAML (see README)"
            )
            return
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None
        if any(e["caps"] & RECEIVER for e in self._entities.values()):
            self._unsubscribe = self._cli.subscribe_infrared_rf_receive(
                self._on_receive
            )
        self._errors.success()
        await fhem.readingsSingleUpdate(self.hash, "state", "connected", 1)

    async def _on_disconnect(self, expected_disconnect):
        self._unsubscribe = None
        await fhem.readingsSingleUpdate(self.hash, "state", "disconnected", 1)

    async def _on_connect_error(self, exc):
        if isinstance(exc, RequiresEncryptionAPIError):
            state = "encryption key required"
        elif isinstance(exc, (InvalidEncryptionKeyAPIError, InvalidAuthAPIError)):
            state = "wrong encryption key"
        else:
            state = "disconnected"
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", state, 1)
        self._errors.failed(
            f"Connection to {self._host} failed", exc=exc, traceback=False
        )

    # --- receive --------------------------------------------------------------

    def _on_receive(self, event):
        self.create_async_task(self.received(event.key, list(event.timings)))

    async def received(self, key, timings):
        timings = codes.normalize(timings)
        if len(timings) < 4:
            return
        entity = self._entities.get(key, {"kind": "ir", "frequency": 0})
        code = {"kind": entity["kind"], "timings": timings}
        code["carrier"] = (
            entity.get("frequency") or RF_FREQUENCY
            if entity["kind"] == "rf"
            else codes.DEFAULT_CARRIER
        )
        decoded = codes.decode(timings)
        if decoded:
            code["decoded"] = decoded
            if decoded["protocol"] == "sony":
                code["carrier"] = codes.SONY_CARRIER
                code["repeat"] = 3
        learning, self._learning = self._learning, None
        if learning is not None:
            if self._learn_task is not None:
                self._learn_task.cancel()
            self._codes[learning] = code
            await self.save()
            await self.update_set_config()
            await fhem.readingsSingleUpdate(
                self.hash, "state", f"learned {learning}", 1
            )
            return
        match = next(
            (n for n, c in sorted(self._codes.items()) if codes.same(c, timings)),
            "unknown",
        )
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdate(self.hash, "received", codes.text_of(code))
        await fhem.readingsBulkUpdate(self.hash, "received_code", match)
        await fhem.readingsEndUpdate(self.hash, 1)

    # --- send -----------------------------------------------------------------

    def transmit(self, code):
        if self._cli is None or not self._entities:
            raise RuntimeError("not connected")
        kind = code.get("kind", "ir")
        keys = self._with(kind, TRANSMITTER)
        if not keys:
            raise RuntimeError(f"the ESPHome device has no {kind.upper()} transmitter")
        repeat = int(code.get("repeat") or 1)
        if kind == "rf":
            self._cli.radio_frequency_transmit_raw_timings(
                keys[0],
                int(code.get("carrier") or self._entities[keys[0]]["frequency"]),
                code["timings"],
                repeat_count=repeat,
            )
        else:
            self._cli.infrared_rf_transmit_raw_timings(
                keys[0],
                int(code.get("carrier") or codes.DEFAULT_CARRIER),
                code["timings"],
                repeat_count=repeat,
            )

    async def _send(self, code):
        try:
            self.transmit(code)
        except Exception as exc:
            return str(exc)
        await fhem.readingsSingleUpdate(self.hash, "sent", codes.text_of(code), 1)
        return ""

    async def set_code(self, hash, params):
        name = params["function_param"]
        code = self._codes.get(name)
        if code is None:
            return f"unknown code {name}"
        result = await self._send(code)
        if not result:
            await fhem.readingsSingleUpdate(self.hash, "state", name, 1)
        return result

    async def set_send(self, hash, params):
        return await self.set_code(hash, {"function_param": params.get("name", "")})

    async def _send_protocol(self, protocol, args):
        try:
            code = codes.make_code(protocol, [a for a in args if a not in (None, "")])
        except codes.CodeError as exc:
            return str(exc)
        return await self._send(code)

    async def set_send_nec(self, hash, params):
        return await self._send_protocol(
            "nec", [params.get("address"), params.get("command")]
        )

    async def set_send_samsung(self, hash, params):
        return await self._send_protocol(
            "samsung", [params.get("address"), params.get("command")]
        )

    async def set_send_sony(self, hash, params):
        return await self._send_protocol(
            "sony", [params.get("address"), params.get("command"), params.get("bits")]
        )

    async def set_send_pronto(self, hash, params):
        return await self._send_protocol("pronto", [params.get("code")])

    async def set_send_raw(self, hash, params):
        return await self._send_protocol("raw", [params.get("timings")])

    # --- manage codes -----------------------------------------------------------

    async def set_learn(self, hash, params):
        name = params.get("name", "")
        error = self._check_name(name)
        if error:
            return error
        if not any(e["caps"] & RECEIVER for e in self._entities.values()):
            return (
                "the ESPHome device has no receiver, add one (remote_receiver and "
                "infrared ir_rf_proxy) or use set add with a code"
            )
        if self._learn_task is not None:
            self._learn_task.cancel()
        self._learning = name
        await fhem.readingsSingleUpdate(self.hash, "state", f"learning {name}", 1)

        async def timeout():
            await asyncio.sleep(LEARN_TIMEOUT)
            if self._learning == name:
                self._learning = None
                await fhem.readingsSingleUpdate(
                    self.hash, "state", f"nothing received for {name}", 1
                )

        self._learn_task = self.create_async_task(timeout())
        return ""

    async def set_cancel(self, hash, params):
        self._learning = None
        if self._learn_task is not None:
            self._learn_task.cancel()
        await fhem.readingsSingleUpdate(self.hash, "state", "connected", 1)
        return ""

    async def set_add(self, hash, params):
        name = params.get("name", "")
        error = self._check_name(name)
        if error:
            return error
        kind = "ir"
        protocol = str(params.get("protocol", "")).lower()
        words = str(params.get("code") or "").split()
        if protocol == "rf":
            # add <name> rf raw <timings>: a 433 MHz code
            kind = "rf"
            protocol = words.pop(0).lower() if words else "raw"
        frequency = next(
            (e["frequency"] for e in self._entities.values() if e["kind"] == "rf"),
            None,
        )
        try:
            code = codes.make_code(protocol, words, kind=kind, frequency=frequency)
        except codes.CodeError as exc:
            return str(exc)
        self._codes[name] = code
        await self.save()
        await self.update_set_config()
        return ""

    async def set_delete(self, hash, params):
        name = params.get("name", "")
        if self._codes.pop(name, None) is None:
            return f"unknown code {name}"
        await self.save()
        await self.update_set_config()
        return ""

    async def set_rename(self, hash, params):
        old, new = params.get("old", ""), params.get("new", "")
        if old not in self._codes:
            return f"unknown code {old}"
        error = self._check_name(new)
        if error:
            return error
        self._codes[new] = self._codes.pop(old)
        await self.save()
        await self.update_set_config()
        return ""

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._learning = None
        if self._unsubscribe is not None:
            try:
                self._unsubscribe()
            except Exception:
                self.logger.debug("Failed to unsubscribe", exc_info=True)
            self._unsubscribe = None
        reconnect, self._reconnect = self._reconnect, None
        cli, self._cli = self._cli, None
        if reconnect is not None:
            await reconnect.stop()
        if cli is not None:
            try:
                await cli.disconnect()
            except Exception:
                self.logger.debug("Failed to disconnect", exc_info=True)
        await super().Undefine(hash)
