"""The AI providers of the voice assistant: Gemini, Claude API and Ollama.

All three are reached with plain HTTPS requests (aiohttp), no SDK has to be
installed on the Raspberry Pi. Each provider turns the neutral conversation
of agent.py into its own request format and its answer back into a Result.

Neutral conversation:
- {"role": "user", "text": "...", "audio": {"mime": "audio/wav", "data": b64}}
- {"role": "assistant", "text": "...", "tool_calls": [{"id", "name", "args"}],
   "raw": <the provider's own answer>, "provider": "claude"}
- {"role": "tool", "results": [{"id", "name", "content", "error"}]}

The raw answer is sent back unchanged to the provider which wrote it: Claude
needs its thinking blocks and Gemini its thought signatures in the next
request of a tool loop.
"""

import asyncio
import ipaddress
import json
import re

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta"
CLAUDE_URL = "https://api.anthropic.com/v1"
CLAUDE_VERSION = "2026-10-21"
OLLAMA_PORT = 11434

DEFAULT_MODELS = {
    "gemini": "gemini-3.5-flash",
    "claude": "claude-haiku-5-5",
    "ollama": "",
}
# where the key comes from, shown by the setup assistant
KEY_URLS = {
    "gemini": "https://aistudio.google.com/apikey",
    "claude": "https://platform.claude.com/settings/keys",
}
# US dollars per million tokens (input, output), for the cost reading
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-sonnet-4-6": (3.00, 15.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-opus-5": (5.00, 25.00),
}
REQUEST_TIMEOUT = 60
MAX_TOKENS = 4096


class ProviderError(Exception):
    """kind: auth, quota, model, network, refused, other"""

    def __init__(self, kind, message=""):
        super().__init__(message or kind)
        self.kind = kind
        self.message = message or kind


class Result:
    def __init__(self, text="", tool_calls=None, raw=None, usage=None):
        self.text = text or ""
        self.tool_calls = tool_calls or []
        self.raw = raw
        # input tokens, output tokens
        self.usage = usage or (0, 0)


def cost_of(model, usage):
    price = PRICES.get(model)
    if not price:
        return 0.0
    return (usage[0] * price[0] + usage[1] * price[1]) / 1_000_000


def short(text, limit=300):
    return " ".join(str(text or "").split())[:limit]


async def _post(session, url, headers, body, timeout=REQUEST_TIMEOUT):
    import aiohttp

    try:
        async with session.post(
            url,
            headers=headers,
            json=body,
            timeout=aiohttp.ClientTimeout(total=timeout),
        ) as resp:
            text = await resp.text()
            try:
                data = json.loads(text)
            except ValueError:
                data = {"_text": text}
            return resp.status, data
    except asyncio.TimeoutError as err:
        raise ProviderError("network", "timeout") from err
    except aiohttp.ClientError as err:
        raise ProviderError("network", str(err)) from err


async def _get(session, url, headers=None, timeout=15):
    import aiohttp

    try:
        async with session.get(
            url, headers=headers or {}, timeout=aiohttp.ClientTimeout(total=timeout)
        ) as resp:
            text = await resp.text()
            try:
                data = json.loads(text)
            except ValueError:
                data = {"_text": text}
            return resp.status, data
    except asyncio.TimeoutError as err:
        raise ProviderError("network", "timeout") from err
    except aiohttp.ClientError as err:
        raise ProviderError("network", str(err)) from err


def _error_text(data):
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err.get("status") or err)
        if err:
            return str(err)
        return str(data.get("_text") or data)[:300]
    return str(data)[:300]


class Provider:
    name = ""
    audio = False

    def __init__(self, session, key="", model="", url=""):
        self.session = session
        self.key = key
        self.model = model or DEFAULT_MODELS[self.name]
        self.url = url

    async def complete(self, system, messages, tools):
        raise NotImplementedError

    async def models(self):
        return []


# --- Gemini ---------------------------------------------------------------


def gemini_schema(schema):
    """Gemini takes an OpenAPI subset: no additionalProperties"""
    if isinstance(schema, dict):
        return {
            k: gemini_schema(v)
            for k, v in schema.items()
            if k not in ("additionalProperties", "title", "$schema")
        }
    if isinstance(schema, list):
        return [gemini_schema(v) for v in schema]
    return schema


def pick_gemini_model(names):
    """newest gemini-X-flash, without preview, lite, tts, image, live"""
    best = None
    for name in names:
        m = re.fullmatch(r"gemini-(\d+(?:\.\d+)?)-flash", name)
        if m and (best is None or float(m.group(1)) > best[0]):
            best = (float(m.group(1)), name)
    if best:
        return best[1]
    for name in names:
        if "flash" in name and not re.search(
            r"preview|lite|tts|image|live|exp|audio", name
        ):
            return name
    return DEFAULT_MODELS["gemini"]


class GeminiProvider(Provider):
    name = "gemini"
    audio = True

    def headers(self):
        return {"x-goog-api-key": self.key, "Content-Type": "application/json"}

    @staticmethod
    def contents(messages):
        result = []
        for msg in messages:
            if msg["role"] == "user":
                parts = []
                if msg.get("audio"):
                    parts.append(
                        {
                            "inlineData": {
                                "mimeType": msg["audio"]["mime"],
                                "data": msg["audio"]["data"],
                            }
                        }
                    )
                if msg.get("text"):
                    parts.append({"text": msg["text"]})
                result.append({"role": "user", "parts": parts or [{"text": "..."}]})
            elif msg["role"] == "assistant":
                if msg.get("provider") == "gemini" and msg.get("raw"):
                    result.append(msg["raw"])
                    continue
                parts = [{"text": msg["text"]}] if msg.get("text") else []
                for call in msg.get("tool_calls", []):
                    parts.append(
                        {"functionCall": {"name": call["name"], "args": call["args"]}}
                    )
                result.append({"role": "model", "parts": parts or [{"text": "..."}]})
            elif msg["role"] == "tool":
                parts = []
                for res in msg["results"]:
                    response = {"name": res["name"], "response": {}}
                    key = "error" if res.get("error") else "result"
                    response["response"][key] = res["content"]
                    if res.get("id") and not str(res["id"]).startswith("call_"):
                        response["id"] = res["id"]
                    parts.append({"functionResponse": response})
                result.append({"role": "user", "parts": parts})
        return result

    async def complete(self, system, messages, tools):
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": self.contents(messages),
        }
        if tools:
            body["tools"] = [
                {
                    "functionDeclarations": [
                        {
                            "name": t["name"],
                            "description": t["description"],
                            "parameters": gemini_schema(t["parameters"]),
                        }
                        for t in tools
                    ]
                }
            ]
        status, data = await _post(
            self.session,
            f"{GEMINI_URL}/models/{self.model}:generateContent",
            self.headers(),
            body,
        )
        if status != 200:
            raise self.error(status, data)
        candidates = data.get("candidates") or []
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason")
            raise ProviderError("refused", str(reason or "no answer"))
        content = candidates[0].get("content") or {"role": "model", "parts": []}
        content.setdefault("role", "model")
        text = []
        calls = []
        for n, part in enumerate(content.get("parts") or []):
            if part.get("thought"):
                continue
            if "text" in part:
                text.append(part["text"])
            if "functionCall" in part:
                call = part["functionCall"]
                calls.append(
                    {
                        "id": call.get("id") or f"call_{n}",
                        "name": call.get("name", ""),
                        "args": call.get("args") or {},
                    }
                )
        meta = data.get("usageMetadata") or {}
        usage = (
            int(meta.get("promptTokenCount") or 0),
            int(meta.get("candidatesTokenCount") or 0)
            + int(meta.get("thoughtsTokenCount") or 0),
        )
        return Result("".join(text).strip(), calls, content, usage)

    @staticmethod
    def error(status, data):
        text = _error_text(data)
        if status in (401, 403) or "API_KEY_INVALID" in text or "API key" in text:
            return ProviderError("auth", text)
        if status == 429:
            return ProviderError("quota", text)
        if status == 404:
            return ProviderError("model", text)
        return ProviderError("other", f"HTTP {status}: {text}")

    async def models(self):
        status, data = await _get(
            self.session, f"{GEMINI_URL}/models?pageSize=200", self.headers()
        )
        if status != 200:
            raise self.error(status, data)
        names = []
        for model in data.get("models") or []:
            if "generateContent" in (model.get("supportedGenerationMethods") or []):
                names.append(str(model.get("name", "")).replace("models/", ""))
        return names


# --- Claude API -----------------------------------------------------------


class ClaudeProvider(Provider):
    name = "claude"
    audio = False

    def headers(self):
        return {
            "x-api-key": self.key,
            "anthropic-version": CLAUDE_VERSION,
            "content-type": "application/json",
        }

    @staticmethod
    def messages(messages):
        result = []
        for msg in messages:
            if msg["role"] == "user":
                text = msg.get("text") or (
                    "(voice message)" if msg.get("audio") else ""
                )
                result.append({"role": "user", "content": text or "..."})
            elif msg["role"] == "assistant":
                if msg.get("provider") == "claude" and msg.get("raw"):
                    result.append({"role": "assistant", "content": msg["raw"]})
                    continue
                content = (
                    [{"type": "text", "text": msg["text"]}] if msg.get("text") else []
                )
                for call in msg.get("tool_calls", []):
                    content.append(
                        {
                            "type": "tool_use",
                            "id": call["id"],
                            "name": call["name"],
                            "input": call["args"],
                        }
                    )
                result.append(
                    {
                        "role": "assistant",
                        "content": content or [{"type": "text", "text": "..."}],
                    }
                )
            elif msg["role"] == "tool":
                result.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": res["id"],
                                "content": res["content"],
                                **({"is_error": True} if res.get("error") else {}),
                            }
                            for res in msg["results"]
                        ],
                    }
                )
        return result

    def supports_effort(self):
        return bool(re.match(r"claude-(opus|sonnet|haiku|fable)-[5-9]", self.model))

    async def complete(self, system, messages, tools):
        body = {
            "model": self.model,
            "max_tokens": MAX_TOKENS,
            "system": system,
            "messages": self.messages(messages),
            "cache_control": {"type": "ephemeral"},
        }
        if self.supports_effort():
            # short spoken answers, fast
            body["output_config"] = {"effort": "low"}
        if tools:
            body["tools"] = [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "input_schema": t["parameters"],
                }
                for t in tools
            ]
        status, data = await _post(
            self.session, f"{CLAUDE_URL}/messages", self.headers(), body
        )
        if status != 200:
            raise self.error(status, data)
        content = data.get("content") or []
        if data.get("stop_reason") == "refusal":
            raise ProviderError("refused", "refusal")
        text = []
        calls = []
        for block in content:
            if block.get("type") == "text":
                text.append(block.get("text", ""))
            elif block.get("type") == "tool_use":
                calls.append(
                    {
                        "id": block.get("id"),
                        "name": block.get("name", ""),
                        "args": block.get("input") or {},
                    }
                )
        usage = data.get("usage") or {}
        tokens = (
            int(usage.get("input_tokens") or 0)
            + int(usage.get("cache_read_input_tokens") or 0)
            + int(usage.get("cache_creation_input_tokens") or 0),
            int(usage.get("output_tokens") or 0),
        )
        return Result("".join(text).strip(), calls, content, tokens)

    @staticmethod
    def error(status, data):
        text = _error_text(data)
        if status in (401, 403):
            return ProviderError("auth", text)
        if status == 429 or status == 529:
            return ProviderError("quota", text)
        if status == 400 and re.search(r"credit|billing|balance", text, re.I):
            return ProviderError("quota", text)
        if status == 404 or "model" in text.lower() and status == 400:
            return ProviderError("model", text)
        return ProviderError("other", f"HTTP {status}: {text}")

    async def models(self):
        status, data = await _get(
            self.session, f"{CLAUDE_URL}/models?limit=100", self.headers()
        )
        if status != 200:
            raise self.error(status, data)
        return [m.get("id") for m in data.get("data") or [] if m.get("id")]


# --- Ollama ---------------------------------------------------------------

# models which call tools well, best first
OLLAMA_PREFERRED = ("qwen3", "qwen2.5", "llama3.3", "llama3.1", "mistral", "granite")


def pick_ollama_model(models):
    """models: [{"name", "tools": bool}]"""
    with_tools = [m["name"] for m in models if m.get("tools")]
    for prefix in OLLAMA_PREFERRED:
        for name in with_tools:
            if name.startswith(prefix):
                return name
    if with_tools:
        return with_tools[0]
    return models[0]["name"] if models else ""


def ollama_base(url):
    url = str(url or "").strip().rstrip("/")
    if not url:
        return ""
    if not re.match(r"^https?://", url):
        url = "http://" + url
    if not re.search(r":\d+$", url.split("//", 1)[1]):
        url += f":{OLLAMA_PORT}"
    return url


class OllamaProvider(Provider):
    name = "ollama"
    audio = False

    @staticmethod
    def messages(system, messages):
        result = [{"role": "system", "content": system}]
        for msg in messages:
            if msg["role"] == "user":
                result.append({"role": "user", "content": msg.get("text") or "..."})
            elif msg["role"] == "assistant":
                item = {"role": "assistant", "content": msg.get("text", "")}
                if msg.get("tool_calls"):
                    item["tool_calls"] = [
                        {"function": {"name": c["name"], "arguments": c["args"]}}
                        for c in msg["tool_calls"]
                    ]
                result.append(item)
            elif msg["role"] == "tool":
                for res in msg["results"]:
                    result.append(
                        {
                            "role": "tool",
                            "tool_name": res["name"],
                            "content": res["content"],
                        }
                    )
        return result

    async def complete(self, system, messages, tools):
        if not self.url:
            raise ProviderError("network", "no Ollama address")
        if not self.model:
            raise ProviderError("model", "no model")
        body = {
            "model": self.model,
            "messages": self.messages(system, messages),
            "stream": False,
            "keep_alive": "30m",
        }
        if tools:
            body["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t["name"],
                        "description": t["description"],
                        "parameters": t["parameters"],
                    },
                }
                for t in tools
            ]
        status, data = await _post(
            self.session, f"{self.url}/api/chat", {}, body, timeout=180
        )
        if status != 200:
            text = _error_text(data)
            if status == 404:
                raise ProviderError("model", text)
            raise ProviderError("other", f"HTTP {status}: {text}")
        msg = data.get("message") or {}
        calls = []
        for n, call in enumerate(msg.get("tool_calls") or []):
            fn = call.get("function") or {}
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            calls.append({"id": f"call_{n}", "name": fn.get("name", ""), "args": args})
        usage = (
            int(data.get("prompt_eval_count") or 0),
            int(data.get("eval_count") or 0),
        )
        text = re.sub(r"<think>.*?</think>", "", msg.get("content") or "", flags=re.S)
        return Result(text.strip(), calls, None, usage)

    async def models(self):
        """[{"name", "tools"}] of the models installed in Ollama"""
        status, data = await _get(self.session, f"{self.url}/api/tags")
        if status != 200:
            raise ProviderError("network", _error_text(data))
        result = []
        for model in data.get("models") or []:
            name = model.get("name")
            if not name:
                continue
            tools = None
            try:
                status, info = await _post(
                    self.session, f"{self.url}/api/show", {}, {"model": name}, 10
                )
                if status == 200:
                    tools = "tools" in (info.get("capabilities") or [])
            except ProviderError:
                pass
            result.append({"name": name, "tools": tools is not False})
        return result


async def is_ollama(session, url):
    try:
        status, data = await _get(session, f"{url}/api/version", timeout=2)
    except ProviderError:
        return False
    return status == 200 and isinstance(data, dict) and "version" in data


async def find_ollama(session, local_ip, candidates=()):
    """Ollama on this computer, named hosts or in the own /24 network"""
    import socket

    urls = [ollama_base(c) for c in candidates if c]
    urls += [f"http://127.0.0.1:{OLLAMA_PORT}", f"http://ollama:{OLLAMA_PORT}"]
    for url in urls:
        if await is_ollama(session, url):
            return url
    try:
        net = ipaddress.ip_network(f"{local_ip}/24", strict=False)
    except ValueError:
        return ""
    if net.is_loopback:
        return ""
    sem = asyncio.Semaphore(64)

    async def probe(ip):
        async with sem:
            try:
                _, writer = await asyncio.wait_for(
                    asyncio.open_connection(
                        str(ip), OLLAMA_PORT, family=socket.AF_INET
                    ),
                    0.5,
                )
                writer.close()
                return str(ip)
            except (OSError, asyncio.TimeoutError):
                return None

    hosts = [ip for ip in net.hosts() if str(ip) != local_ip]
    found = [ip for ip in await asyncio.gather(*(probe(ip) for ip in hosts)) if ip]
    for ip in found:
        url = f"http://{ip}:{OLLAMA_PORT}"
        if await is_ollama(session, url):
            return url
    return ""


PROVIDERS = {
    "gemini": GeminiProvider,
    "claude": ClaudeProvider,
    "ollama": OllamaProvider,
}
