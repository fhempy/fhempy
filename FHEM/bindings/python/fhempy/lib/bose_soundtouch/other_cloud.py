"""Another replacement of the Bose cloud (AfterTouch, soundcork...) which a
speaker uses already. fhempy doesn't switch such a speaker over on its own:
the user gets instructions how to remove the other server first, otherwise
both would fight over the speaker.
"""

import html
import json
from urllib.parse import urlsplit, urlunsplit

import aiohttp

AFTERTOUCH_DOCS = "https://github.com/gesellix/Bose-SoundTouch"
AFTERTOUCH_PI_UNINSTALL = (
    "https://raw.githubusercontent.com/gesellix/Bose-SoundTouch/main/"
    "scripts/raspberry-pi/uninstall.sh"
)
AFTERTOUCH_DEVICE_UNINSTALL = (
    "https://raw.githubusercontent.com/gesellix/Bose-SoundTouch/main/"
    "scripts/on-device-install/uninstall.sh"
)
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def server_of(marge_url):
    """(host, port, base URL) of the server in the marge URL of a speaker"""
    parts = urlsplit(marge_url or "")
    if not parts.hostname:
        return "", 0, ""
    port = parts.port or (443 if parts.scheme == "https" else 80)
    return parts.hostname, port, f"{parts.scheme}://{parts.netloc}"


async def _get(session, url):
    """text of the page, None if it can't be loaded"""
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
            if resp.status >= 400:
                return None
            return (await resp.content.read(65536)).decode("utf-8", "replace")
    except (aiohttp.ClientError, OSError, ValueError):
        return None


def _software(text):
    lower = text.lower()
    if "aftertouch" in lower or "soundtouch-service" in lower:
        return "AfterTouch"
    if "soundcork" in lower:
        return "soundcork"
    return ""


async def identify(session, marge_url, speaker_ip=""):
    """Which software answers instead of the Bose cloud:
    dict name (fhempy, AfterTouch, soundcork or ''), url, reachable, on_speaker"""
    host, port, base = server_of(marge_url)
    on_speaker = host in LOCAL_HOSTS or (bool(speaker_ip) and host == speaker_ip)
    result = {"name": "", "url": base, "reachable": False, "on_speaker": on_speaker}
    if not host:
        return result
    probe = base
    if on_speaker and speaker_ip:
        probe = urlunsplit(("http", f"{speaker_ip}:{port}", "", "", ""))
    # the local cloud of fhempy (e.g. another port or computer)
    if await _get(session, probe + "/fhempy-soundtouch") is not None:
        result.update(name="fhempy", reachable=True)
        return result
    pages = (probe + "/", urlunsplit(("http", f"{speaker_ip or host}:8000", "/", "", "")))
    for url in pages:
        text = await _get(session, url)
        if text is None:
            continue
        result["reachable"] = True
        result["name"] = _software(text)
        if result["name"]:
            return result
    if port == 8000:
        result["name"] = "AfterTouch"  # its default port
    return result


def blocks(found):
    """True if another, still running software controls the speaker"""
    return bool(found) and found.get("name") != "fhempy" and (
        found.get("reachable") or found.get("on_speaker")
    )


def summary(found):
    name = found.get("name") or "another SoundTouch server"
    where = "on the speaker itself" if found.get("on_speaker") else found.get("url", "")
    return f"{name} ({where})"


TEXT = {
    "title": (
        "{name} still controls this speaker",
        "{name} steuert diesen Lautsprecher noch",
    ),
    "intro": (
        "fhempy doesn't take over a speaker from other software on its own. "
        "Until you do, the speaker works as before.",
        "fhempy übernimmt einen Lautsprecher nicht von selbst von einer anderen "
        "Software. Bis dahin funktioniert er wie bisher.",
    ),
    "button": ("Switch to fhempy now", "Jetzt auf fhempy umstellen"),
    "running": (
        "Switching over, the speaker restarts once...",
        "Wird umgestellt, der Lautsprecher startet einmal neu...",
    ),
    "takeover": (
        "The button (or <code>set {device} local_cloud_setup</code>) switches the "
        "speaker from {name} to fhempy. Presets and stations are kept, the speaker "
        "restarts once. The reading <code>cloud_setup</code> shows the progress.",
        "Der Knopf (oder <code>set {device} local_cloud_setup</code>) stellt den "
        "Lautsprecher von {name} auf fhempy um. Presets und Sender bleiben erhalten, "
        "der Lautsprecher startet einmal neu. Das Reading <code>cloud_setup</code> "
        "zeigt den Fortschritt.",
    ),
    "on_speaker": (
        "{name} is installed on the speaker itself and would undo the switch over. "
        "Remove it from the speaker first (SSH on the speaker): {command}, then press "
        "the button.",
        "{name} ist auf dem Lautsprecher selbst installiert und würde die Umstellung "
        "rückgängig machen. Zuerst vom Lautsprecher entfernen (per SSH auf dem "
        "Lautsprecher): {command}, danach den Knopf drücken.",
    ),
    "cleanup": (
        "Afterwards {name} isn't needed any more. When no other speaker uses it, "
        "stop and remove it on the computer it runs on ({url}):",
        "Danach wird {name} nicht mehr gebraucht. Wenn kein anderer Lautsprecher es "
        "noch nutzt, auf dem Rechner, auf dem es läuft ({url}), beenden und entfernen:",
    ),
    "docker": ("Docker", "Docker"),
    "pi": ("Raspberry Pi installer", "Raspberry Pi Installer"),
    "generic_cleanup": (
        "stop and remove its service or Docker container.",
        "dessen Dienst bzw. Docker-Container stoppen und entfernen.",
    ),
    "other": ("another SoundTouch server", "ein anderer SoundTouch-Server"),
}


def _t(key, german, **values):
    return TEXT[key][1 if german else 0].format(**values)


def steps(found, device, german=False):
    """What the user does, list of HTML lines"""
    url = html.escape(found.get("url", ""))
    device = html.escape(device)
    name = html.escape(found.get("name") or _t("other", german))
    lines = []
    if found.get("on_speaker"):
        if found.get("name") == "AfterTouch":
            command = f"<code>curl -sSL {AFTERTOUCH_DEVICE_UNINSTALL} | sh</code>"
        else:
            command = _t("generic_cleanup", german)
        lines.append(_t("on_speaker", german, name=name, command=command))
    lines.append(_t("takeover", german, name=name, device=device))
    if found.get("on_speaker"):
        return lines
    cleanup = _t("cleanup", german, name=name, url=f"<a href='{url}' target='_blank'>{url}</a>")
    if found.get("name") == "AfterTouch":
        cleanup += (
            f"<br>{_t('docker', german)}: <code>docker stop soundtouch-service &amp;&amp; "
            "docker rm soundtouch-service</code>"
            f"<br>{_t('pi', german)}: <code>curl -fsSL -o uninstall.sh "
            f"{AFTERTOUCH_PI_UNINSTALL} &amp;&amp; sudo bash uninstall.sh</code>"
        )
    else:
        cleanup += " " + _t("generic_cleanup", german)
    lines.append(cleanup)
    return lines


def button_html(device, german=False):
    """One click switch over, runs set <device> local_cloud_setup"""
    command = html.escape(json.dumps(f"set {device} local_cloud_setup"), quote=True)
    running = html.escape(json.dumps(_t("running", german)), quote=True)
    return (
        "<button type='button' class='fhempy-bose-takeover' "
        f"onclick='FW_cmd(FW_root+\"?cmd=\"+encodeURIComponent({command})+\"&amp;XHR=1\");"
        f"this.disabled=true;this.textContent={running};'>"
        f"{_t('button', german)}</button>"
    )


def detail_html(found, device, german=False):
    title = _t("title", german, name=html.escape(summary(found)))
    items = "".join(f"<li>{line}</li>" for line in steps(found, device, german))
    return (
        "<div style='border:1px solid #c80;border-radius:8px;padding:8px 12px;"
        "margin:8px 0'>"
        f"<b>{title}</b><br>{_t('intro', german)}<br><br>"
        f"{button_html(device, german)}<ol>{items}</ol></div>"
    )
