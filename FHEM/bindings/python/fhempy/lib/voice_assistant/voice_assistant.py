"""Voice assistant: talk to FHEM in plain language.

"Is a window open somewhere?", "Blinds down except the bedroom", "When the
front door opens after 22:00, hall light to 30 %". The module asks an AI
(Gemini, Claude API or Ollama in the home network, chosen in the setup
assistant on the detail page) and gives it the tools of the mcp_server
module, called in this process: no port is opened.

FHEMWEB shows a microphone button on every page (www/fhempy/voice_assistant.js
as FHEMWEB extension), the tablet dashboard shows one too. Both send the
question with `set <name> chat <data>` and ask for the answer with
`get <name> reply <id>`: FHEM waits for the answer of a set or get, the AI
needs seconds, so the answer is prepared in the background. Only users
logged in to FHEMWEB (allowed/csrf of FHEMWEB) can use it.

`set <name> ask <text>` is for own automations (e.g. a Telegram bot), the
answer is in the reading answer.
"""

import asyncio
import base64
import binascii
import datetime
import functools
import json
import re
import time

from .. import fhem, generic, utils
from . import agent, providers

FWEXT_KEY = "/fhempy_voice_assistant"
REPLY_KEEP = 300
MAX_AUDIO = 4 * 1024 * 1024
MAX_CHUNKS = 200
MAX_TEXT = 2000
FHEM_CLIENT = "fhem"
ERRORS = {
    "DE": {
        "nokey": "Es ist noch kein Schlüssel eingetragen. Öffne das Gerät "
        "{name} und folge dem Einrichtungsassistenten.",
        "noprovider": "Der Sprachassistent ist noch nicht eingerichtet. Öffne "
        "das Gerät {name} und wähle einen Anbieter.",
        "auth": "Der Schlüssel wird von {provider} nicht angenommen. Bitte "
        "neu kopieren und einfügen.",
        "quota": "{provider} sagt: Kontingent aufgebraucht oder kein Guthaben. "
        "Warte ein paar Minuten oder lade Guthaben auf.",
        "model": "Das Modell „{model}“ gibt es bei {provider} nicht. Lösche "
        "das Attribut model, dann nehme ich ein passendes.",
        "network": "Keine Verbindung zu {provider}. Ist FHEM online?",
        "network_ollama": "Ollama unter {url} antwortet nicht. Läuft der PC "
        "mit Ollama?",
        "refused": "Darauf antwortet {provider} nicht.",
        "other": "{provider} meldet einen Fehler: {message}",
        "audio": "Die Aufnahme ist leer oder zu lang.",
        "whisper": "Die Spracherkennung auf diesem Gerät ist noch nicht bereit.",
        "heard_nothing": "Ich habe nichts verstanden.",
    },
    "EN": {
        "nokey": "No key entered yet. Open the device {name} and follow the "
        "setup assistant.",
        "noprovider": "The voice assistant isn't set up yet. Open the device "
        "{name} and choose a provider.",
        "auth": "{provider} doesn't accept the key. Please copy and paste it again.",
        "quota": "{provider} says: quota used up or no credit. Wait a few "
        "minutes or add credit.",
        "model": "{provider} doesn't know the model “{model}”. Delete the "
        "attribute model, then I take a suitable one.",
        "network": "No connection to {provider}. Is FHEM online?",
        "network_ollama": "Ollama at {url} doesn't answer. Is the computer "
        "with Ollama running?",
        "refused": "{provider} doesn't answer that.",
        "other": "{provider} reports an error: {message}",
        "audio": "The recording is empty or too long.",
        "whisper": "Speech recognition on this computer isn't ready yet.",
        "heard_nothing": "I didn't understand anything.",
    },
}
PROVIDER_NAMES = {"gemini": "Gemini", "claude": "Claude", "ollama": "Ollama"}


def decode(token):
    """data of the page: base64url JSON without padding, FHEM would take a
    "=" as named argument"""
    text = str(token or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]*", text):
        raise ValueError("invalid data")
    try:
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
        return json.loads(raw.decode("utf-8"))
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"invalid data: {exc}") from exc


def dumps(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def month_key():
    return datetime.date.today().strftime("%Y-%m")


class voice_assistant(generic.FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.agent = agent.Agent(self)
        self.session = None
        self._unique_id = None
        self.keys = {}
        self.models = {}
        self.replies = {}
        self.uploads = {}
        self.created = []
        self.pending = []
        self.usage = {
            "month": month_key(),
            "questions": 0,
            "in": 0,
            "out": 0,
            "cost": 0.0,
        }
        self.timeline = ""
        self.editor = ""
        self.test = {}
        self.ollama_search = None
        self.whisper_state = ""
        self._stopping = False
        self._lock = asyncio.Lock()

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        await super().Define(hash, args, argsh)
        await self.set_attr_config(
            {
                "provider": {
                    "default": "",
                    "options": "gemini,claude,ollama",
                    "help": "The AI: gemini (Google, free quota), claude "
                    "(Anthropic, paid per use) or ollama (own computer in the "
                    "home network). The setup assistant on this page sets it.",
                },
                "model": {
                    "default": "",
                    "help": "Model of the provider, empty: a fast, cheap one "
                    "is chosen (Gemini Flash, Claude Haiku, an Ollama model "
                    "which can use tools).",
                },
                "ollama_url": {
                    "default": "",
                    "help": "Address of Ollama, e.g. 192.168.1.20 or "
                    "http://pc:11434. Empty: searched in the home network.",
                },
                "speech": {
                    "default": "auto",
                    "options": "auto,browser,whisper",
                    "help": "Speech recognition. auto: Gemini listens itself, "
                    "with Claude and Ollama the browser recognizes the speech "
                    "(Chrome, Edge, Safari). whisper: on this computer with "
                    "faster-whisper, the recording never leaves the house "
                    "(Raspberry Pi 5 or faster).",
                },
                "speaker": {
                    "default": "",
                    "help": "Speaker for the answers of set ask, e.g. a "
                    "googlecast or bose_soundtouch device (set <speaker> "
                    "speak <text>).",
                },
                "allow_control": {
                    "default": "1",
                    "format": "int",
                    "options": "0,1",
                    "help": "1: the assistant may switch devices. 0: it only "
                    "answers questions.",
                },
                "allow_automations": {
                    "default": "1",
                    "format": "int",
                    "options": "0,1",
                    "help": "1: the assistant may create automations. They "
                    "are drafts until you said yes.",
                },
                "ask_before": {
                    "default": "critical",
                    "options": "critical,always",
                    "help": "critical: asks before locks, doors, alarm "
                    "systems and before activating or deleting automations. "
                    "always: asks before every switching.",
                },
                "devices": {
                    "default": "",
                    "help": "Only these devices are visible for the assistant, "
                    "e.g. room=Livingroom,Kitchen. Empty: all devices.",
                },
                "hidden_devices": {
                    "default": "",
                    "help": "These devices are never visible for the assistant.",
                },
                "automation_room": {
                    "default": "Automations",
                    "help": "Room of the automations created by the assistant.",
                },
                "button": {
                    "default": "1",
                    "options": "0,1",
                    "help": "1: microphone button on every FHEMWEB page.",
                },
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language, default from attr global language.",
                },
            }
        )
        await self.set_set_config(self.set_config())
        await self.set_get_config(
            {
                "reply": {
                    "args": ["id"],
                    "help": "Answer of a question of the chat window as JSON "
                    "(used by the chat window).",
                },
                "status": {
                    "args": [],
                    "help": "Settings and state as JSON (used by the setup assistant).",
                },
                "page": {"args": [], "help": "The page (used by FHEMWEB)."},
            }
        )
        await self.set_icon("audio_mic")
        self._unique_id = await fhem.getUniqueId(hash)
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "starting", 1)
        fhem.register_event_listener("global", self.handle_global)
        await fhem.setEventDevices(self.hash, ["global"])
        self.create_async_task(self.start())

    async def start(self):
        await self.load_state()
        await self.find_helpers()
        await self.setup_button()
        await self.update_state()

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self._stopping = True
        fhem.unregister_event_listener("global", self.handle_global)
        try:
            await self.setup_button(False)
        except Exception:
            self.logger.debug("FWEXT not removed", exc_info=True)
        session, self.session = self.session, None
        if session is not None:
            await session.close()
        await super().Undefine(hash)

    async def handle_global(self, device, reading, value):
        if self._stopping:
            return
        words = str(value).split(" ")
        # attr global language: the button script url carries the language
        if words[:3] in (
            ["ATTR", "global", "language"],
            ["DELETEATTR", "global", "language"],
        ):
            await self.setup_button()
        # timeline or automations editor defined or deleted later
        elif words[0] in ("DEFINED", "DELETED"):
            await self.find_helpers()

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        detail = await super().FW_detailFn(hash, args, argsh)
        return self.page() + str(detail)

    def page(self):
        name = json.dumps(self.hash["NAME"]).replace("<", generic._JS_ESCAPED_LT)
        return (
            '<div id="fhempyVoiceSetup"></div><script>'
            'jQuery.getScript(FW_root+"/fhempy/voice_assistant.js",'
            f"function(){{fhempyVoiceSetup({name})}})</script>"
        )

    def get_page(self, hash, params):
        return self.page()

    # --- settings ---------------------------------------------------------

    @property
    def provider_name(self):
        return str(getattr(self, "_attr_provider", "") or "")

    @property
    def allow_control(self):
        return str(getattr(self, "_attr_allow_control", 1)) == "1"

    @property
    def allow_automations(self):
        return str(getattr(self, "_attr_allow_automations", 1)) == "1"

    @property
    def ask_before(self):
        return str(getattr(self, "_attr_ask_before", "critical") or "critical")

    # used by mcp_server.tools.FhemTools: all automations need approval
    _attr_require_approval = 1

    def speech_mode(self):
        speech = str(getattr(self, "_attr_speech", "auto") or "auto")
        if speech == "whisper":
            return "whisper"
        if speech == "auto" and self.provider_name == "gemini":
            return "gemini"
        return "browser"

    async def language(self):
        lang = str(getattr(self, "_attr_language", "") or "")
        if not lang and hasattr(self, "hash"):
            lang = str(
                await fhem.sendCommandHash(
                    self.hash, "AttrVal('global', 'language', 'EN')"
                )
            )
        return "DE" if lang.upper() == "DE" else "EN"

    def model_name(self):
        model = str(getattr(self, "_attr_model", "") or "").strip()
        return (
            model
            or self.models.get(self.provider_name)
            or providers.DEFAULT_MODELS.get(self.provider_name, "")
        )

    def ollama_url(self):
        return providers.ollama_base(
            getattr(self, "_attr_ollama_url", "")
        ) or self.models.get("ollama_url", "")

    def http(self):
        import aiohttp

        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(trust_env=True)
        return self.session

    def provider(self, name=None):
        name = name or self.provider_name
        cls = providers.PROVIDERS.get(name)
        if cls is None:
            return None
        if name == "ollama":
            model = str(getattr(self, "_attr_model", "") or "") or self.models.get(
                "ollama", ""
            )
            return cls(self.http(), "", model, self.ollama_url())
        return cls(self.http(), self.keys.get(name, ""), self.model_name())

    # --- state ------------------------------------------------------------

    async def load_state(self):
        name = self.hash["NAME"]
        for provider in ("gemini", "claude"):
            value = await fhem.ReadingsVal(name, f".key_{provider}", "")
            if value:
                try:
                    self.keys[provider] = await utils.async_decrypt_string(
                        value, self._unique_id
                    )
                except Exception:
                    self.logger.error(f"Stored {provider} key can't be read")
        try:
            usage = json.loads(await fhem.ReadingsVal(name, ".usage", "") or "{}")
            if isinstance(usage, dict) and usage.get("month"):
                self.usage.update(usage)
        except ValueError:
            pass
        try:
            models = json.loads(await fhem.ReadingsVal(name, ".models", "") or "{}")
            if isinstance(models, dict):
                self.models.update(models)
        except ValueError:
            pass
        self.created = self._split(await fhem.ReadingsVal(name, ".created", ""))
        self.pending = self._split(await fhem.ReadingsVal(name, ".pending", ""))

    @staticmethod
    def _split(value):
        return [v for v in str(value or "").split(",") if v]

    async def find_helpers(self):
        """names of the timeline and the automations editor, if defined"""
        result = await fhem.sendCommandHash(
            self.hash,
            "my %r; foreach my $d (sort keys %defs) {"
            " my $t = $defs{$d}{FHEMPYTYPE} // '';"
            " $r{$t} //= $d if ($t eq 'timeline' || $t eq 'doif_editor') }"
            " to_json(\\%r)",
        )
        try:
            found = json.loads(result)
        except (TypeError, ValueError):
            return
        self.timeline = found.get("timeline", "")
        self.editor = found.get("doif_editor", "")

    def configured(self):
        name = self.provider_name
        if name == "ollama":
            return bool(self.ollama_url())
        return bool(name) and bool(self.keys.get(name))

    async def update_state(self, state=None):
        if state is None:
            if not self.provider_name:
                state = "setup needed"
            elif not self.configured():
                state = (
                    "key missing"
                    if self.provider_name != "ollama"
                    else "Ollama not found"
                )
            else:
                state = "ready"
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", state, 1)
        if (
            hasattr(self, "_button_ready")
            and self._button_ready != self.configured()
            and not self._stopping
        ):
            await self.setup_button()

    async def save_models(self):
        await fhem.readingsSingleUpdate(self.hash, ".models", dumps(self.models), 0)

    # --- FHEMWEB button ---------------------------------------------------

    async def setup_button(self, enable=None):
        # One floating button for all voice assistants: a set up device takes
        # it over, a device that is not set up only takes it when it is free.
        if enable is None:
            enable = str(getattr(self, "_attr_button", "1")) == "1"
        key = fhem.perlString(FWEXT_KEY)
        name = fhem.perlString(self.hash["NAME"])
        owner = (
            f"my $s = $data{{FWEXT}}{{{key}}}{{SCRIPT}} // ''; "
            "my ($o) = $s =~ /[?&]va=([^&]+)/; "
        )
        if enable:
            script = fhem.perlString(
                "/fhempy/voice_assistant.js?va="
                + self.hash["NAME"]
                + "&lang="
                + await self.language()
            )
            ready = "1" if self.configured() else "0"
            cmd = (
                owner + f"if (!$o || $o eq {name} || !$defs{{$o}} || {ready} || "
                f"(ReadingsVal($o, 'state', '') ne 'ready')) "
                f"{{ $data{{FWEXT}}{{{key}}}{{SCRIPT}} = {script} }} 'ok'"
            )
        else:
            cmd = (
                owner + f"delete $data{{FWEXT}}{{{key}}} if (!$o || $o eq {name}); 'ok'"
            )
        self._button_ready = self.configured()
        await fhem.sendCommandHash(self.hash, cmd)

    async def set_attr_button(self, hash):
        if not self._stopping and hasattr(self, "hash"):
            await self.setup_button()

    async def set_attr_language(self, hash):
        if not self._stopping and hasattr(self, "hash"):
            await self.setup_button()

    async def set_attr_provider(self, hash):
        if self._stopping or not hasattr(self, "hash"):
            return
        self.agent.forget()
        self.create_async_task(self.after_provider_change())

    async def after_provider_change(self):
        await self.update_state()
        await self.setup_button()
        if self.provider_name == "ollama" and not self.ollama_url():
            self.start_ollama_search()
        elif self.configured():
            await self.choose_model()

    async def set_attr_model(self, hash):
        self.agent.forget()

    async def set_attr_ollama_url(self, hash):
        if not self._stopping and hasattr(self, "hash"):
            self.create_async_task(self.after_provider_change())

    async def set_attr_speech(self, hash):
        if self._stopping or not hasattr(self, "hash"):
            return
        if str(getattr(self, "_attr_speech", "")) == "whisper":
            self.create_async_task(self.prepare_whisper())

    async def prepare_whisper(self):
        from . import stt

        if stt.available():
            self.whisper_state = "ready"
            return
        self.whisper_state = "installing"
        await fhem.readingsSingleUpdate(
            self.hash, "speech_recognition", "installing", 1
        )
        ok = await stt.install()
        self.whisper_state = "ready" if ok and stt.available() else "failed"
        await fhem.readingsSingleUpdate(
            self.hash, "speech_recognition", self.whisper_state, 1
        )

    # --- models -----------------------------------------------------------

    async def choose_model(self):
        """the default model of the provider, from its list of models"""
        name = self.provider_name
        provider = self.provider()
        if provider is None:
            return
        try:
            models = await provider.models()
        except providers.ProviderError as err:
            self.logger.info(f"Model list of {name} not available: {err.message}")
            return
        if name == "gemini":
            self.models["gemini"] = providers.pick_gemini_model(models)
            self.models["gemini_list"] = sorted(m for m in models if "gemini" in m)[:60]
        elif name == "claude":
            choice = providers.DEFAULT_MODELS["claude"]
            if models and choice not in models:
                haiku = [m for m in models if "haiku" in m]
                choice = haiku[0] if haiku else models[0]
            self.models["claude"] = choice
            self.models["claude_list"] = models[:60]
        elif name == "ollama":
            self.models["ollama"] = providers.pick_ollama_model(models)
            self.models["ollama_list"] = [m["name"] for m in models][:60]
            self.models["ollama_tools"] = [m["name"] for m in models if m.get("tools")]
        await self.save_models()
        await fhem.readingsSingleUpdateIfChanged(
            self.hash, "model", self.model_name(), 1
        )

    def start_ollama_search(self):
        if self.ollama_search is None or self.ollama_search.done():
            self.ollama_search = self.create_async_task(self.search_ollama())
        return self.ollama_search

    async def search_ollama(self):
        await fhem.readingsSingleUpdate(self.hash, "ollama", "searching", 1)
        ip = await utils.run_blocking(functools.partial(utils.get_local_ip))
        url = await providers.find_ollama(
            self.http(), ip, [getattr(self, "_attr_ollama_url", "")]
        )
        self.models["ollama_url"] = url
        await self.save_models()
        await fhem.readingsSingleUpdate(self.hash, "ollama", url or "not found", 1)
        if url and self.provider_name == "ollama":
            await self.choose_model()
        await self.update_state()

    # --- set commands -----------------------------------------------------

    def set_config(self):
        config = {
            "ask": {
                "args": ["text"],
                "text": True,
                "help": "Ask the assistant, e.g. set {name} ask Is a window "
                "open? The answer is in the reading answer (also spoken by "
                "attr speaker). Answer its questions with set {name} ask ja.",
            },
            "api_key": {
                "args": ["key"],
                "help": "The key of the provider (attr provider), stored "
                "encrypted. The setup assistant on this page sets it.",
            },
            "test": {"help": "Asks the AI a short question to check the setup."},
            "confirm": {"help": "Yes to the open question of set ask."},
            "cancel": {"help": "No to the open question of set ask."},
            "reset": {"help": "Forgets all conversations."},
            "find_ollama": {"help": "Searches Ollama in the home network."},
            "chat": {
                "args": ["data"],
                "help": "Question of the chat window (used by the chat window).",
            },
            "audio": {
                "args": ["id", "part", "data"],
                "help": "Recording of the chat window (used by the chat window).",
            },
        }
        if self.pending:
            config["activate"] = {
                "args": ["automation"],
                "options": ",".join(self.pending),
                "help": "Activates a draft automation of the assistant.",
            }
        for value in config.values():
            value["help"] = value["help"].replace(
                "{name}", getattr(self, "hash", {}).get("NAME", "<name>")
            )
        return config

    async def Set(self, hash, args, argsh):
        # free text with "=" (e.g. ask what is 2+2=?) comes as named arguments
        if len(args) > 1 and args[1] == "ask" and argsh:
            args = list(args) + [f"{k}={v}" for k, v in argsh.items()]
            argsh = {}
        try:
            return await super().Set(hash, args, argsh)
        except ValueError as err:
            return str(err)

    async def set_api_key(self, hash, params):
        provider = self.provider_name
        if provider not in ("gemini", "claude"):
            return "Choose the provider first: attr <name> provider gemini or claude"
        key = str(params.get("key", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9_\-.]{10,300}", key):
            return "This doesn't look like a key, please copy it again."
        self.keys[provider] = key
        await fhem.readingsSingleUpdate(
            self.hash,
            f".key_{provider}",
            await utils.async_encrypt_string(key, self._unique_id),
            0,
        )
        self.test = {}
        await self.update_state()
        self.create_async_task(self.choose_model())
        return ""

    async def set_test(self, hash, params):
        self.test = {"running": True}
        self.create_async_task(self.run_test())
        return ""

    async def run_test(self):
        lang = await self.language()
        try:
            await self.check_ready(lang)
            if not self.models.get(self.provider_name):
                await self.choose_model()
            provider = self.provider()
            prompt = (
                "Antworte nur mit: Hallo, ich bin bereit!"
                if lang == "DE"
                else "Answer only with: Hello, I'm ready!"
            )
            result = await provider.complete(
                "You are a voice assistant.",
                [{"role": "user", "text": prompt}],
                [],
            )
            self.count_usage(provider, result.usage)
            self.test = {"ok": True, "text": result.text, "model": provider.model}
            await fhem.readingsSingleUpdate(self.hash, "test", "ok", 1)
        except ReadyError as err:
            self.test = {"ok": False, "error": str(err)}
        except providers.ProviderError as err:
            self.test = {"ok": False, "error": self.error_text(err, lang)}
            await fhem.readingsSingleUpdate(self.hash, "test", f"error: {err.kind}", 1)
        await self.update_state()

    async def set_reset(self, hash, params):
        self.agent.forget()
        return ""

    async def set_find_ollama(self, hash, params):
        self.start_ollama_search()
        return ""

    async def set_ask(self, hash, params):
        text = str(params.get("text", "")).strip()[:MAX_TEXT]
        if not text:
            return "Usage: set <name> ask <question>"
        self.create_async_task(self.ask_from_fhem(text))
        return ""

    async def set_confirm(self, hash, params):
        self.create_async_task(self.ask_from_fhem("", True))
        return ""

    async def set_cancel(self, hash, params):
        self.create_async_task(self.ask_from_fhem("", False))
        return ""

    async def ask_from_fhem(self, text, confirm=None):
        await fhem.readingsSingleUpdate(
            self.hash, "question", text or ("ja" if confirm else "nein"), 1
        )
        reply = await self.answer(FHEM_CLIENT, text=text, confirm=confirm)
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdate(self.hash, "answer", reply.get("text", ""))
        await fhem.readingsBulkUpdate(
            self.hash, "open_question", reply.get("question") or "none"
        )
        await fhem.readingsEndUpdate(self.hash, 1)
        speaker = str(getattr(self, "_attr_speaker", "") or "").strip()
        if speaker and reply.get("text") and re.fullmatch(r"[A-Za-z0-9._]+", speaker):
            await fhem.sendCommandHash(
                self.hash,
                f"CommandSet(undef, {fhem.perlString(speaker + ' speak ' + reply['text'])}) // ''",
            )

    async def set_activate(self, hash, params):
        result = await self.activate_automation(params.get("automation", ""))
        return "" if result.get("result") == "ok" else result.get("note", "")

    # --- chat window ------------------------------------------------------

    async def set_audio(self, hash, params):
        upload_id = str(params.get("id", ""))
        if not re.fullmatch(r"[A-Za-z0-9_-]{4,40}", upload_id):
            return "invalid id"
        data = str(params.get("data", ""))
        if not re.fullmatch(r"[A-Za-z0-9_-]*", data):
            return "invalid data"
        try:
            part = int(params.get("part", 0))
        except ValueError:
            return "invalid part"
        self.clean_up()
        upload = self.uploads.setdefault(upload_id, {"parts": {}, "time": time.time()})
        if part < 0 or part >= MAX_CHUNKS:
            return "too many parts"
        upload["parts"][part] = data
        if sum(len(p) for p in upload["parts"].values()) > MAX_AUDIO * 4 // 3:
            self.uploads.pop(upload_id, None)
            return "recording too long"
        return ""

    async def set_chat(self, hash, params):
        try:
            data = decode(params.get("data", ""))
        except ValueError as err:
            return str(err)
        if not isinstance(data, dict):
            return "invalid data"
        reply_id = str(data.get("id", ""))
        if not re.fullmatch(r"[A-Za-z0-9_-]{4,40}", reply_id):
            return "invalid id"
        client = str(data.get("client") or "web")[:60]
        self.clean_up()
        self.replies[reply_id] = {"done": False, "time": time.time()}
        audio = None
        if data.get("audio"):
            upload = self.uploads.pop(str(data["audio"]), None)
            if upload:
                parts = upload["parts"]
                b64 = "".join(parts[n] for n in sorted(parts))
                audio = {"mime": "audio/wav", "data": b64}
        confirm = data.get("confirm")
        if data.get("activate"):
            task = self.create_async_task(
                self.activate_from_chat(reply_id, str(data["activate"]))
            )
            self.replies[reply_id]["task"] = task
            return ""
        task = self.create_async_task(
            self.chat(
                reply_id,
                "web-" + client,
                str(data.get("text") or "")[:MAX_TEXT],
                audio,
                confirm if isinstance(confirm, bool) else None,
            )
        )
        self.replies[reply_id]["task"] = task
        return ""

    async def chat(self, reply_id, client, text, audio, confirm):
        reply = await self.answer(client, text, audio, confirm)
        self.replies[reply_id] = dict(reply, done=True, time=time.time())

    async def activate_from_chat(self, reply_id, name):
        """button Activate below a draft in the chat window"""
        lang = await self.language()
        result = await self.activate_automation(name)
        if result.get("result") == "ok":
            text = "Ist aktiv." if lang == "DE" else "It's active now."
        else:
            text = result.get("note", "")
        self.replies[reply_id] = {
            "done": True,
            "time": time.time(),
            "text": text,
            "activated": name,
        }

    def get_reply(self, hash, params):
        reply = self.replies.get(str(params.get("id", "")))
        if reply is None:
            return dumps({"done": True, "error": "unknown question, please ask again"})
        return dumps({k: v for k, v in reply.items() if k not in ("task", "time")})

    def clean_up(self):
        now = time.time()
        for store in (self.replies, self.uploads):
            for key in [
                k for k, v in store.items() if now - v.get("time", now) > REPLY_KEEP
            ]:
                del store[key]

    # --- answering --------------------------------------------------------

    def error_text(self, err, lang):
        provider = PROVIDER_NAMES.get(self.provider_name, self.provider_name)
        kind = err.kind
        if kind == "network" and self.provider_name == "ollama":
            kind = "network_ollama"
        return ERRORS[lang][kind].format(
            provider=provider,
            model=self.model_name(),
            url=self.ollama_url() or "?",
            message=providers.short(err.message, 200),
            name=self.hash["NAME"],
        )

    async def check_ready(self, lang):
        name = self.hash["NAME"]
        if not self.provider_name:
            raise ReadyError(ERRORS[lang]["noprovider"].format(name=name))
        if self.provider_name == "ollama":
            if not self.ollama_url():
                await self.start_ollama_search()
            if not self.ollama_url():
                raise ReadyError(
                    ERRORS[lang]["network_ollama"].format(url="?", name=name)
                )
            if not self.provider().model:
                await self.choose_model()
        elif not self.keys.get(self.provider_name):
            raise ReadyError(ERRORS[lang]["nokey"].format(name=name))

    async def answer(self, client, text="", audio=None, confirm=None):
        """the answer to a question as dict for the chat window"""
        lang = await self.language()
        await fhem.readingsSingleUpdateIfChanged(self.hash, "state", "thinking", 1)
        try:
            async with self._lock:
                await self.check_ready(lang)
                await self.find_helpers()
                provider = self.provider()
                if audio is not None:
                    audio, text = await self.audio_input(provider, audio, text, lang)
                if not text and audio is None and confirm is None:
                    raise ReadyError(ERRORS[lang]["heard_nothing"])
                reply = await self.agent.ask(
                    provider, client, text, audio, lang, confirm
                )
                self.count_usage(provider, reply["usage"])
        except ReadyError as err:
            reply = {"text": str(err), "error": True}
        except providers.ProviderError as err:
            self.logger.info(f"{self.provider_name}: {err.kind} {err.message}")
            reply = {"text": self.error_text(err, lang), "error": True}
            await fhem.readingsSingleUpdate(self.hash, "last_error", err.kind, 1)
        except Exception as err:
            self.logger.exception("Answer failed")
            reply = {
                "text": ERRORS[lang]["other"].format(
                    provider="fhempy", message=str(err)
                ),
                "error": True,
            }
        await self.update_state()
        reply["editor"] = self.editor
        if reply.get("drafts"):
            await self.save_lists()
        return reply

    async def audio_input(self, provider, audio, text, lang):
        """(audio for the AI or None, text)"""
        try:
            wav = base64.urlsafe_b64decode(
                audio["data"] + "=" * (-len(audio["data"]) % 4)
            )
        except (binascii.Error, ValueError):
            raise ReadyError(ERRORS[lang]["audio"])
        if len(wav) < 1000 or len(wav) > MAX_AUDIO:
            raise ReadyError(ERRORS[lang]["audio"])
        if self.speech_mode() == "whisper":
            from . import stt

            if not stt.available():
                if self.whisper_state != "installing":
                    self.create_async_task(self.prepare_whisper())
                raise ReadyError(ERRORS[lang]["whisper"])
            heard = await stt.transcribe(wav, lang)
            if not heard:
                raise ReadyError(ERRORS[lang]["heard_nothing"])
            return None, heard
        if provider.audio:
            return {"mime": "audio/wav", "data": base64.b64encode(wav).decode()}, text
        raise ReadyError(ERRORS[lang]["heard_nothing"])

    def count_usage(self, provider, usage):
        if self.usage.get("month") != month_key():
            self.usage = {
                "month": month_key(),
                "questions": 0,
                "in": 0,
                "out": 0,
                "cost": 0.0,
            }
        self.usage["questions"] += 1
        self.usage["in"] += int(usage[0])
        self.usage["out"] += int(usage[1])
        self.usage["cost"] += providers.cost_of(provider.model, usage)
        self.create_async_task(self.save_usage())

    async def save_usage(self):
        u = self.usage
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdate(self.hash, ".usage", dumps(u))
        await fhem.readingsBulkUpdate(self.hash, "questions_month", u["questions"])
        await fhem.readingsBulkUpdate(self.hash, "tokens_month", u["in"] + u["out"])
        await fhem.readingsBulkUpdate(self.hash, "cost_month", f"{u['cost']:.2f}")
        await fhem.readingsEndUpdate(self.hash, 1)

    # --- host of mcp_server.tools.FhemTools --------------------------------

    @property
    def _attr_allow_set(self):
        return 1 if self.allow_control else 0

    _attr_allow_fhem_command = 0

    async def save_lists(self):
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdate(self.hash, ".created", ",".join(self.created))
        await fhem.readingsBulkUpdate(self.hash, ".pending", ",".join(self.pending))
        await fhem.readingsBulkUpdate(
            self.hash, "drafts", ",".join(self.pending) or "none"
        )
        await fhem.readingsEndUpdate(self.hash, 1)
        await self.set_set_config(self.set_config())

    async def add_created(self, name, needs_approval):
        if name not in self.created:
            self.created.append(name)
        if needs_approval and name not in self.pending:
            self.pending.append(name)

    async def forget(self, name):
        for names in (self.created, self.pending):
            if name in names:
                names.remove(name)
        await self.save_lists()

    async def forget_missing(self, names=None):
        if not self.created:
            return
        names_perl = ",".join(fhem.perlString(n) for n in self.created)
        result = await fhem.sendCommandHash(
            self.hash, f"join(',', grep {{ defined($defs{{$_}}) }} ({names_perl}))"
        )
        if not isinstance(result, str) or result.startswith("Exception"):
            return
        existing = self._split(result)
        changed = False
        for name in [n for n in self.created if n not in existing]:
            for names in (self.created, self.pending):
                if name in names:
                    names.remove(name)
                    changed = True
        if changed:
            await self.save_lists()

    async def log_action(self, action):
        self.logger.info(f"Assistant: {action}")
        await fhem.readingsSingleUpdate(self.hash, "last_action", action, 1)

    async def delete_automation(self, name):
        from ..mcp_server import tools

        result = await fhem.sendCommandHash(
            self.hash,
            f"my $n = {fhem.perlString(name)};"
            " return 'missing' if (!defined($defs{$n})"
            f" || $defs{{$n}}{{TYPE}} !~ /^(?:{'|'.join(tools.AUTOMATION_TYPES)})$/);"
            " CommandDelete(undef, $n) // ''",
        )
        await self.forget(name)
        return result != "missing"

    async def activate_automation(self, name):
        name = str(name or "")
        if name not in self.created:
            return {
                "result": "error",
                "note": f"{name} was not created by the assistant",
            }
        await fhem.CommandDeleteAttr(self.hash, f"{name} disable")
        if name in self.pending:
            self.pending.remove(name)
        await self.save_lists()
        await self.log_action(f"activated {name}")
        return {"result": "ok", "note": f"'{name}' is active now."}

    # --- status for the setup assistant -----------------------------------

    async def get_status(self, hash, params):
        return self.status_json(await self.language())

    def status_json(self, lang="EN"):
        name = self.provider_name
        u = (
            self.usage
            if self.usage.get("month") == month_key()
            else {"questions": 0, "in": 0, "out": 0, "cost": 0.0}
        )
        return dumps(
            {
                "name": self.hash["NAME"],
                "lang": lang,
                "provider": name,
                "configured": self.configured(),
                "keys": {p: bool(k) for p, k in self.keys.items()},
                "key_urls": providers.KEY_URLS,
                "model": self.model_name(),
                "model_attr": str(getattr(self, "_attr_model", "") or ""),
                "models": self.models.get(f"{name}_list", []),
                "ollama_url": self.ollama_url(),
                "ollama_attr": str(getattr(self, "_attr_ollama_url", "") or ""),
                "ollama_searching": bool(
                    self.ollama_search and not self.ollama_search.done()
                ),
                "speech": self.speech_mode(),
                "speech_attr": str(getattr(self, "_attr_speech", "auto") or "auto"),
                "whisper": self.whisper_state,
                "allow_control": self.allow_control,
                "allow_automations": self.allow_automations,
                "ask_before": self.ask_before,
                "button": str(getattr(self, "_attr_button", "1")) == "1",
                "speaker": str(getattr(self, "_attr_speaker", "") or ""),
                "drafts": self.pending,
                "editor": self.editor,
                "timeline": self.timeline,
                "test": self.test,
                "usage": {
                    "month": month_key(),
                    "questions": u["questions"],
                    "tokens": u["in"] + u["out"],
                    "cost": round(u["cost"], 2),
                },
            }
        )


class ReadyError(Exception):
    """not set up, nothing heard: told to the user as answer"""
