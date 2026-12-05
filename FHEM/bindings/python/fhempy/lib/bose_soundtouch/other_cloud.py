"""Another replacement of the Bose cloud (AfterTouch, soundcork...) which a
speaker uses already. fhempy doesn't switch such a speaker over on its own:
the user gets instructions how to remove the other server first, otherwise
both would fight over the speaker.
"""

import html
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


def steps(found, device, german=False):
    """How to remove the other server, list of HTML lines"""
    url = html.escape(found.get("url", ""))
    device = html.escape(device)
    name = found.get("name")
    if name == "AfterTouch":
        if german:
            lines = [
                f"Im AfterTouch-Webinterface (<a href='{url}' target='_blank'>{url}</a>) "
                "bei jedem Lautsprecher die Umstellung rückgängig machen: "
                "<i>Restore Bose URLs via Telnet</i> bzw. <i>Revert to Defaults</i>.",
                "AfterTouch beenden und entfernen, je nachdem wie es installiert wurde:"
                "<br>Docker: <code>docker stop soundtouch-service &amp;&amp; "
                "docker rm soundtouch-service</code>"
                "<br>Raspberry Pi Installer: <code>curl -fsSL -o uninstall.sh "
                f"{AFTERTOUCH_PI_UNINSTALL} &amp;&amp; sudo bash uninstall.sh</code>"
                "<br>Auf dem Lautsprecher installiert (per SSH auf dem Lautsprecher): "
                f"<code>curl -sSL {AFTERTOUCH_DEVICE_UNINSTALL} | sh</code>",
            ]
        else:
            lines = [
                f"In the AfterTouch web interface (<a href='{url}' target='_blank'>{url}</a>) "
                "undo the migration of every speaker: <i>Restore Bose URLs via Telnet</i> "
                "or <i>Revert to Defaults</i>.",
                "Stop and remove AfterTouch, depending on how it was installed:"
                "<br>Docker: <code>docker stop soundtouch-service &amp;&amp; "
                "docker rm soundtouch-service</code>"
                "<br>Raspberry Pi installer: <code>curl -fsSL -o uninstall.sh "
                f"{AFTERTOUCH_PI_UNINSTALL} &amp;&amp; sudo bash uninstall.sh</code>"
                "<br>Installed on the speaker (SSH on the speaker): "
                f"<code>curl -sSL {AFTERTOUCH_DEVICE_UNINSTALL} | sh</code>",
            ]
    else:
        label = html.escape(name or ("einen anderen SoundTouch-Server" if german else "another SoundTouch server"))
        if german:
            lines = [
                f"Der Lautsprecher nutzt {label} unter {url}. In dessen Oberfläche oder "
                "Anleitung die Umstellung des Lautsprechers rückgängig machen "
                "(zurück auf die Bose-Adressen).",
                f"{label} beenden und deinstallieren (Dienst bzw. Docker-Container stoppen "
                "und entfernen).",
            ]
        else:
            lines = [
                f"The speaker uses {label} at {url}. Undo the migration of the speaker in "
                "its web interface or guide (back to the Bose addresses).",
                f"Stop and uninstall {label} (stop and remove its service or Docker "
                "container).",
            ]
    if german:
        lines.append(
            f"Danach <code>set {device} local_cloud_setup</code>: fhempy stellt den "
            "Lautsprecher um, Presets und Sender bleiben erhalten. Startet der Lautsprecher "
            "nach dem Rückgängigmachen neu, passiert das auch automatisch."
        )
    else:
        lines.append(
            f"Then <code>set {device} local_cloud_setup</code>: fhempy switches the speaker "
            "over, presets and stations are kept. If the speaker restarts after the undo, "
            "this happens automatically as well."
        )
    return lines


def detail_html(found, device, german=False):
    title = (
        f"{html.escape(summary(found))} steuert diesen Lautsprecher noch"
        if german
        else f"{html.escape(summary(found))} still controls this speaker"
    )
    intro = (
        "fhempy stellt den Lautsprecher erst um, wenn die andere Software entfernt ist, "
        "sonst würden beide den Lautsprecher umstellen. Bis dahin funktioniert er wie bisher."
        if german
        else "fhempy switches the speaker over only after the other software is removed, "
        "otherwise both would change the speaker. Until then it works as before."
    )
    items = "".join(f"<li>{line}</li>" for line in steps(found, device, german))
    return (
        "<div style='border:1px solid #c80;border-radius:8px;padding:8px 12px;"
        "margin:8px 0'>"
        f"<b>{title}</b><br>{intro}<ol>{items}</ol></div>"
    )
