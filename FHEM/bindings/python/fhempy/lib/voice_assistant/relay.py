"""Talk to a voice_assistant device through FHEM, for other modules.

The tablet dashboard uses this: its tablets aren't FHEMWEB users, the
dashboard sends their questions with the same set/get commands as the chat
window of FHEMWEB. The voice_assistant device may run in another fhempy
process, so everything goes through FHEM.
"""

import asyncio
import base64
import json
import re
import time

from .. import fhem

POLL = 0.5
WAIT = 150
ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,40}$")
DATA_RE = re.compile(r"^[A-Za-z0-9_-]*$")


def encode(data):
    raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


async def find(hash):
    """name of the first voice_assistant device, '' if there is none"""
    result = await fhem.sendCommandHash(
        hash,
        "(grep { ($defs{$_}{FHEMPYTYPE} // '') eq 'voice_assistant' }"
        " sort keys %defs)[0] // ''",
    )
    name = str(result or "")
    return name if re.fullmatch(r"[A-Za-z0-9._]+", name) else ""


async def command(hash, kind, text):
    return await fhem.sendCommandHash(
        hash, f"Command{kind}(undef, {fhem.perlString(text)}) // ''"
    )


async def status(hash, device):
    try:
        return json.loads(await command(hash, "Get", f"{device} status"))
    except (TypeError, ValueError):
        return None


async def audio_part(hash, device, upload, part, data):
    if not ID_RE.match(str(upload)) or not DATA_RE.match(str(data)):
        return "invalid"
    return await command(hash, "Set", f"{device} audio {upload} {int(part)} {data}")


async def ask(hash, device, message):
    """message: id, client and text, audio (upload id), confirm or activate.
    Returns the reply as dict."""
    reply_id = str(message.get("id", ""))
    if not ID_RE.match(reply_id):
        return {"done": True, "error": True, "text": "invalid id"}
    error = await command(hash, "Set", f"{device} chat {encode(message)}")
    if error:
        return {"done": True, "error": True, "text": str(error)}
    end = time.monotonic() + WAIT
    while time.monotonic() < end:
        await asyncio.sleep(POLL)
        try:
            reply = json.loads(await command(hash, "Get", f"{device} reply {reply_id}"))
        except (TypeError, ValueError):
            continue
        if reply.get("done"):
            return reply
    return {"done": True, "error": True, "text": "timeout"}
