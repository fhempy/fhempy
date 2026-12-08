import asyncio
import base64
import json
import logging

import pytest
import pytest_asyncio
from tests.utils import mock_fhem

from fhempy.lib.voice_assistant import agent, providers
from fhempy.lib.voice_assistant.voice_assistant import voice_assistant

from ..mcp_server import test_mcp_server as mcp_test

logger = logging.getLogger(__name__)

NAME = "testvoice"
LOCK = {
    "type": "NUKIDevice",
    "alias": "Haustür",
    "room": "Flur",
    "state": "locked",
    "attributes": {"alias": "Haustür"},
    "commands": "lock unlock unlatch",
}


class ScriptedProvider(providers.Provider):
    """answers from a list, records what it got"""

    name = "claude"
    audio = False

    def __init__(self, answers, audio=False):
        self.answers = list(answers)
        self.calls = []
        self.model = "claude-haiku-5-5"
        self.audio = audio

    async def complete(self, system, messages, tools):
        self.calls.append(
            {
                "system": system,
                "messages": list(messages),
                "tools": [t["name"] for t in tools],
            }
        )
        text, calls = self.answers.pop(0)
        calls = [
            {"id": f"t{n}", "name": c[0], "args": c[1]} for n, c in enumerate(calls)
        ]
        return providers.Result(text, calls, None, (100, 10))


def b64(data):
    raw = json.dumps(data).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


@pytest_asyncio.fixture
async def module(mocker):
    mock_fhem.mock_module(mocker)
    mock_fhem.readings.pop(NAME, None)
    mock_fhem.attributes[NAME] = {"provider": "claude"}
    mocker.patch.dict(mcp_test.DEVICES, {"Front_lock": LOCK})
    fake = mcp_test.FakeFhem()
    mocker.patch("fhempy.lib.fhem.sendCommandHash", fake.send)
    mocker.patch("fhempy.lib.fhem.CommandDeleteAttr", fake.delete_attr)
    mod = voice_assistant(logger)
    await mod.Define({"NAME": NAME, "FHEMPYTYPE": "voice_assistant"}, [], {})
    await asyncio.sleep(0)
    mod.fake = fake
    yield mod
    await mod.Undefine(mod.hash)
    mock_fhem.attributes.pop(NAME, None)


def test_yes_no():
    assert agent.is_yes("Ja")
    assert agent.is_yes("ja, bitte")
    assert agent.is_yes("Yes please")
    assert not agent.is_yes("ja nicht")
    assert not agent.is_yes("Mach das Licht im Wohnzimmer an und dann noch etwas")
    assert agent.is_no("Nein")
    assert agent.is_no("lieber nicht")
    assert not agent.is_no("Wie warm ist es?")


def test_transcript():
    assert agent.split_transcript("» Ist ein Fenster offen?\nNein, alle zu.") == (
        "Ist ein Fenster offen?",
        "Nein, alle zu.",
    )
    assert agent.split_transcript("Alles zu.") == ("", "Alles zu.")
    assert agent.clean_for_speech("**Hallo** `x`") == "Hallo x"


def test_pick_models():
    assert (
        providers.pick_gemini_model(
            [
                "gemini-3-flash-preview",
                "gemini-3.5-flash",
                "gemini-3.8-flash",
                "gemini-3.8-flash-lite",
            ]
        )
        == "gemini-3.8-flash"
    )
    assert providers.pick_gemini_model([]) == providers.DEFAULT_MODELS["gemini"]
    assert (
        providers.pick_ollama_model(
            [
                {"name": "gemma3:4b", "tools": False},
                {"name": "llama3.1:8b", "tools": True},
                {"name": "qwen3:8b", "tools": True},
            ]
        )
        == "qwen3:8b"
    )
    assert providers.ollama_base("192.168.1.2") == "http://192.168.1.2:11434"
    assert providers.ollama_base("http://pc:8080/") == "http://pc:8080"
    assert providers.cost_of(
        "claude-haiku-5-5", (1_000_000, 1_000_000)
    ) == pytest.approx(0.6)


CONVERSATION = [
    {
        "role": "user",
        "text": "Licht aus",
        "audio": {"mime": "audio/wav", "data": "AAAA"},
    },
    {
        "role": "assistant",
        "text": "",
        "tool_calls": [
            {"id": "x1", "name": "set_device", "args": {"name": "L", "command": "off"}}
        ],
        "raw": None,
        "provider": "other",
    },
    {
        "role": "tool",
        "results": [
            {"id": "x1", "name": "set_device", "content": "ok", "error": False}
        ],
    },
]


def test_formats():
    gem = providers.GeminiProvider.contents(CONVERSATION)
    assert gem[0]["parts"][0]["inlineData"]["mimeType"] == "audio/wav"
    assert gem[1]["role"] == "model"
    assert gem[1]["parts"][0]["functionCall"]["name"] == "set_device"
    assert gem[2]["parts"][0]["functionResponse"]["response"] == {"result": "ok"}
    cl = providers.ClaudeProvider.messages(CONVERSATION)
    assert cl[1]["content"][0]["type"] == "tool_use"
    assert cl[2]["content"][0] == {
        "type": "tool_result",
        "tool_use_id": "x1",
        "content": "ok",
    }
    ol = providers.OllamaProvider.messages("sys", CONVERSATION)
    assert ol[0]["role"] == "system"
    assert ol[2]["tool_calls"][0]["function"]["arguments"] == {
        "name": "L",
        "command": "off",
    }
    assert ol[3]["role"] == "tool"
    schema = providers.gemini_schema(
        {
            "type": "object",
            "additionalProperties": False,
            "properties": {"a": {"type": "string"}},
        }
    )
    assert "additionalProperties" not in schema


@pytest.mark.asyncio
async def test_claude_request(mocker):
    seen = {}

    async def post(session, url, headers, body, timeout=60):
        seen.update(url=url, headers=headers, body=body)
        return 200, {
            "content": [
                {"type": "thinking", "thinking": "", "signature": "s"},
                {"type": "text", "text": "Ich schaue nach."},
                {
                    "type": "tool_use",
                    "id": "tu1",
                    "name": "list_devices",
                    "input": {"room": "Küche"},
                },
            ],
            "stop_reason": "tool_use",
            "usage": {
                "input_tokens": 50,
                "cache_read_input_tokens": 10,
                "output_tokens": 7,
            },
        }

    mocker.patch.object(providers, "_post", post)
    p = providers.ClaudeProvider(None, "sk-test", "")
    result = await p.complete(
        "sys", [{"role": "user", "text": "hi"}], [agent.tool("list_devices", "d")]
    )
    assert seen["headers"]["anthropic-version"] == providers.CLAUDE_VERSION
    assert seen["body"]["model"] == "claude-haiku-5-5"
    assert seen["body"]["output_config"] == {"effort": "low"}
    assert "temperature" not in seen["body"]
    assert result.tool_calls == [
        {"id": "tu1", "name": "list_devices", "args": {"room": "Küche"}}
    ]
    assert result.usage == (60, 7)
    # the raw answer (with thinking) goes back unchanged
    again = providers.ClaudeProvider.messages(
        [
            {
                "role": "assistant",
                "text": "",
                "tool_calls": [],
                "raw": result.raw,
                "provider": "claude",
            }
        ]
    )
    assert again[0]["content"][0]["type"] == "thinking"

    async def fail(session, url, headers, body, timeout=60):
        return 401, {
            "error": {"type": "authentication_error", "message": "invalid x-api-key"}
        }

    mocker.patch.object(providers, "_post", fail)
    with pytest.raises(providers.ProviderError) as err:
        await p.complete("sys", [{"role": "user", "text": "hi"}], [])
    assert err.value.kind == "auth"


@pytest.mark.asyncio
async def test_gemini_request(mocker):
    async def post(session, url, headers, body, timeout=60):
        assert url.endswith("/models/gemini-3.5-flash:generateContent")
        assert headers["x-goog-api-key"] == "key"
        assert body["contents"][0]["parts"][0]["inlineData"]["data"] == "QUJD"
        return 200, {
            "candidates": [
                {
                    "content": {
                        "role": "model",
                        "parts": [
                            {"text": "» Licht aus\n"},
                            {
                                "functionCall": {
                                    "name": "set_device",
                                    "args": {"name": "L", "command": "off"},
                                },
                                "thoughtSignature": "sig",
                            },
                        ],
                    }
                }
            ],
            "usageMetadata": {"promptTokenCount": 30, "candidatesTokenCount": 5},
        }

    mocker.patch.object(providers, "_post", post)
    p = providers.GeminiProvider(None, "key", "")
    result = await p.complete(
        "sys",
        [{"role": "user", "text": "", "audio": {"mime": "audio/wav", "data": "QUJD"}}],
        [],
    )
    assert result.tool_calls[0]["name"] == "set_device"
    assert result.raw["parts"][1]["thoughtSignature"] == "sig"
    assert result.usage == (30, 5)


@pytest.mark.asyncio
async def test_switch_device(module):
    provider = ScriptedProvider(
        [
            ("", [("list_devices", {"room": "Küche"})]),
            ("", [("set_device", {"name": "Lamp_kitchen", "command": "off"})]),
            ("Die Küchenlampe ist aus.", []),
        ]
    )
    reply = await module.agent.ask(provider, "c1", "Küchenlicht aus", lang="DE")
    assert reply["text"] == "Die Küchenlampe ist aus."
    assert reply["actions"] == [{"device": "Lamp_kitchen", "command": "off"}]
    assert any("CommandSet(" in c for c in module.fake.commands)
    # the passwords of the devices never reach the AI
    tool_results = json.dumps(provider.calls[-1]["messages"])
    assert "geheim" not in tool_results
    assert "set_device" in provider.calls[0]["tools"]


@pytest.mark.asyncio
async def test_lock_needs_confirmation(module):
    provider = ScriptedProvider(
        [
            ("", [("set_device", {"name": "Front_lock", "command": "unlock"})]),
            ("Soll ich die Haustür wirklich aufsperren?", []),
            ("Die Haustür ist offen.", []),
        ]
    )
    reply = await module.agent.ask(provider, "c1", "Sperr die Haustür auf", lang="DE")
    assert reply["question"] == "Haustür wirklich aufsperren?"
    assert not any("CommandSet(" in c for c in module.fake.commands)
    result = json.loads(provider.calls[1]["messages"][-1]["results"][0]["content"])
    assert result["status"] == "needs_confirmation"
    # yes in words runs exactly the shown action
    reply = await module.agent.ask(provider, "c1", "Ja", lang="DE")
    assert reply["actions"] == [{"device": "Front_lock", "command": "unlock"}]
    assert sum("CommandSet(" in c for c in module.fake.commands) == 1
    assert reply["question"] == ""


@pytest.mark.asyncio
async def test_lock_cancel_and_ask_always(module):
    provider = ScriptedProvider(
        [
            ("", [("set_device", {"name": "Front_lock", "command": "unlock"})]),
            ("Wirklich?", []),
        ]
    )
    await module.agent.ask(provider, "c1", "Sperr auf", lang="DE")
    reply = await module.agent.ask(provider, "c1", "Nein", lang="DE")
    assert reply["text"] == agent.TEXTS["DE"]["cancelled"]
    assert not any("CommandSet(" in c for c in module.fake.commands)
    # attr ask_before always: also the kitchen lamp asks
    module._attr_ask_before = "always"
    provider = ScriptedProvider(
        [
            ("", [("set_device", {"name": "Lamp_kitchen", "command": "on"})]),
            ("Sicher?", []),
            ("Ist an.", []),
        ]
    )
    reply = await module.agent.ask(provider, "c2", "Licht an", lang="DE")
    assert reply["question"]
    reply = await module.agent.ask(provider, "c2", "x", lang="DE", confirm=True)
    assert reply["actions"] == [{"device": "Lamp_kitchen", "command": "on"}]


@pytest.mark.asyncio
async def test_automation_draft(module):
    provider = ScriptedProvider(
        [
            (
                "",
                [
                    (
                        "create_automation",
                        {
                            "name": "va_hall_night",
                            "type": "DOIF",
                            "definition": '([Residents] eq "home" and [22:00-06:00]) (set Lamp_living on)',
                            "description": "Licht nachts",
                        },
                    )
                ],
            ),
            (
                "Wenn nachts jemand da ist, geht das Licht an. Soll ich sie aktivieren?",
                [],
            ),
            ("", [("activate_automation", {"name": "va_hall_night"})]),
            ("Ist aktiv.", []),
        ]
    )
    reply = await module.agent.ask(provider, "c1", "Mach eine Automation", lang="DE")
    assert reply["drafts"] == ["va_hall_night"]
    assert module.fake.defs["va_hall_night"]["disable"] == "1"
    assert module.pending == ["va_hall_night"]
    # "ja" to the draft activates it without asking twice
    reply = await module.agent.ask(provider, "c1", "Ja", lang="DE")
    assert module.fake.defs["va_hall_night"]["disable"] == "0"
    assert module.pending == []
    assert reply["text"] == "Ist aktiv."


@pytest.mark.asyncio
async def test_no_control(module):
    module._attr_allow_control = 0
    module._attr_allow_automations = 0
    provider = ScriptedProvider(
        [
            ("", [("set_device", {"name": "Lamp_kitchen", "command": "off"})]),
            ("Darf ich nicht.", []),
        ]
    )
    await module.agent.ask(provider, "c1", "Licht aus", lang="DE")
    assert "set_device" not in provider.calls[0]["tools"]
    assert "create_automation" not in provider.calls[0]["tools"]
    assert not any("CommandSet(" in c for c in module.fake.commands)
    assert provider.calls[1]["messages"][-1]["results"][0]["error"]


@pytest.mark.asyncio
async def test_chat_flow(module, mocker):
    assert (
        json.loads(await module.Get(module.hash, ["x", "status"], {}))["configured"]
        is False
    )
    assert (
        await module.Set(module.hash, ["x", "api_key", "sk-ant-test-1234567890"], {})
        == ""
    )
    assert module.keys["claude"] == "sk-ant-test-1234567890"
    stored = mock_fhem.readings[NAME][".key_claude"]
    assert stored.startswith("crypt-aes:") and "sk-ant" not in stored
    status = json.loads(await module.Get(module.hash, ["x", "status"], {}))
    assert status["configured"] is True and status["keys"] == {"claude": True}

    provider = ScriptedProvider([("Alle Fenster sind zu.", [])])
    mocker.patch.object(module, "provider", lambda name=None: provider)
    data = b64(
        {"id": "abcd1234", "client": "browser1", "text": "Ist ein Fenster offen?"}
    )
    assert await module.Set(module.hash, ["x", "chat", data], {}) == ""
    for _ in range(50):
        reply = json.loads(
            await module.Get(module.hash, ["x", "reply", "abcd1234"], {})
        )
        if reply["done"]:
            break
        await asyncio.sleep(0.02)
    assert reply["text"] == "Alle Fenster sind zu."
    assert module.usage["questions"] == 1
    assert json.loads(await module.Get(module.hash, ["x", "reply", "nope1234"], {}))[
        "error"
    ]


@pytest.mark.asyncio
async def test_audio_upload(module, mocker):
    module.keys["gemini"] = "key"
    module._attr_provider = "gemini"
    provider = ScriptedProvider([("» Licht aus\nIst aus.", [])], audio=True)
    provider.name = "gemini"
    mocker.patch.object(module, "provider", lambda name=None: provider)
    wav = b"RIFF" + bytes(4000)
    data = base64.urlsafe_b64encode(wav).decode().rstrip("=")
    for n, i in enumerate(range(0, len(data), 1000)):
        assert (
            await module.Set(
                module.hash, ["x", "audio", "up1234", str(n), data[i : i + 1000]], {}
            )
            == ""
        )
    parts = module.uploads["up1234"]["parts"]
    joined = "".join(parts[n] for n in sorted(parts))
    reply = await module.answer("web-1", audio={"mime": "audio/wav", "data": joined})
    assert reply["text"] == "Ist aus."
    assert reply["heard"] == "Licht aus"
    sent = provider.calls[0]["messages"][0]["audio"]
    assert base64.b64decode(sent["data"]) == wav


@pytest.mark.asyncio
async def test_not_set_up(module):
    module._attr_provider = ""
    reply = await module.answer("web-1", text="Hallo")
    assert reply["error"]
    module._attr_provider = "claude"
    reply = await module.answer("web-1", text="Hallo")
    assert "Schlüssel" in reply["text"] or "key" in reply["text"]


@pytest.mark.asyncio
async def test_ask_from_fhem(module, mocker):
    module.keys["claude"] = "k"
    provider = ScriptedProvider([("Es sind 21 Grad.", [])])
    mocker.patch.object(module, "provider", lambda name=None: provider)
    await module.Set(module.hash, ["x", "ask", "Wie", "warm", "ist", "es?"], {"a": "b"})
    for _ in range(50):
        if mock_fhem.readings.get(NAME, {}).get("answer"):
            break
        await asyncio.sleep(0.02)
    assert mock_fhem.readings[NAME]["answer"] == "Es sind 21 Grad."
    assert provider.calls[0]["messages"][0]["text"] == "Wie warm ist es? a=b"


@pytest.mark.asyncio
async def test_relay(module, mocker):
    """the dashboard asks the module through FHEM set/get"""
    from fhempy.lib.voice_assistant import relay

    module.keys["claude"] = "k"
    provider = ScriptedProvider([("Hallo Tablet.", [])])
    mocker.patch.object(module, "provider", lambda name=None: provider)

    async def send(hash, code):
        if "eq 'voice_assistant'" in code:
            return NAME
        if not code.startswith("Command"):
            return await module.fake.send(hash, code)
        kind, text = (
            code.split("(undef, ", 1)[0][-3:],
            code.split("(undef, ", 1)[1].rsplit(")", 1)[0].strip("'"),
        )
        args = text.split(" ")
        if kind == "Set":
            return await module.Set(module.hash, args, {})
        return await module.Get(module.hash, args, {})

    mocker.patch("fhempy.lib.fhem.sendCommandHash", send)
    mocker.patch.object(relay, "POLL", 0.01)
    mocker.patch.object(relay, "WAIT", 5)
    hash = {"NAME": "dash"}
    assert await relay.find(hash) == NAME
    reply = await relay.ask(
        hash, NAME, {"id": "tab12345", "client": "tablet-1", "text": "Hallo"}
    )
    assert reply["text"] == "Hallo Tablet."
    assert (await relay.status(hash, NAME))["configured"] is True
    assert await relay.audio_part(hash, NAME, "bad id!", 0, "x") == "invalid"
