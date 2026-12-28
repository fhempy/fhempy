"""Another replacement of the Bose cloud (AfterTouch, soundcork...) which a
speaker uses already. fhempy doesn't switch such a speaker over on its own,
only on request (button on the device page, set local_cloud_setup). Before
that AfterTouch is asked to undo its changes on the speaker and an override
file of another cloud (soundcork) is moved aside if the speaker has a shell.
"""

import html
import json
from urllib.parse import quote, urlsplit, urlunsplit

import aiohttp

from . import shell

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


# AfterTouch changes on the speaker that stay after a switch over (via SSH)
SPEAKER_CHANGES = ("xml_migrated", "hosts_migrated", "resolv_migrated")


async def _request(session, method, url, seconds):
    """(HTTP status, JSON object), status 0 if the server didn't answer"""
    try:
        async with session.request(
            method, url, timeout=aiohttp.ClientTimeout(total=seconds)
        ) as resp:
            text = (await resp.content.read(65536)).decode("utf-8", "replace")
            try:
                data = json.loads(text)
            except ValueError:
                data = None
            if not isinstance(data, dict):
                data = {"message": " ".join(text.split())[:120]}
            return resp.status, data
    except (aiohttp.ClientError, OSError, TimeoutError) as exc:
        return 0, {"message": str(exc) or type(exc).__name__}


async def undo(session, found, device_id, speaker_ip, own_url=""):
    """Removes the changes of the other software from the speaker, so it keeps
    working after that software is stopped (e.g. a DNS redirect to AfterTouch)
    and the speaker keeps the addresses of fhempy (override file of soundcork).
    None if done or not needed, otherwise what the user still has to do
    before removing the other software (the switch over works anyway)."""
    note = None
    if found.get("name") == "AfterTouch" and not found.get("on_speaker"):
        note = await _undo_aftertouch(session, found, device_id)
    try:
        await shell.move_override(speaker_ip, own_url)
    except shell.ShellError:
        pass  # no root shell (USB stick): the switch over shows if it sticks
    return note


async def _undo_aftertouch(session, found, device_id):
    """AfterTouch's Revert to Defaults, None if done or not needed"""
    base = found.get("url", "")
    device = quote(device_id or "", safe="")
    status, summary = await _request(
        session, "GET", f"{base}/api/setup/summary/{device}", 90
    )
    if status == 404:
        return None  # AfterTouch doesn't know the speaker
    if status in (401, 403):
        return _manual("AfterTouch asks for a login")
    if status != 200:
        # e.g. 502: AfterTouch can't reach the speaker or is an older version
        detail = summary.get("message") or status
        return _manual(f"AfterTouch couldn't check the speaker ({status}: {detail})")
    if not any(summary.get(key) for key in SPEAKER_CHANGES):
        return None  # only the addresses were changed, fhempy overwrites them
    if not summary.get("ssh_success"):
        return _manual("AfterTouch can't reach the speaker via SSH")
    status, result = await _request(
        session, "POST", f"{base}/api/setup/revert/{device}", 180
    )
    if status == 200 and result.get("ok"):
        return None
    return _manual(f"Revert to Defaults failed ({result.get('message') or status})")


def _manual(reason):
    return (
        f"{reason}: before you remove AfterTouch, press Revert to Defaults there "
        "for this speaker (only needed if AfterTouch changed it via SSH)"
    )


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
        "Until then the speaker works as before.",
        "fhempy übernimmt einen Lautsprecher nicht von selbst von einer anderen "
        "Software. Bis dahin funktioniert er wie bisher.",
    ),
    "button": ("Switch to fhempy now", "Jetzt auf fhempy umstellen"),
    "running": (
        "Switching over, the speaker restarts once...",
        "Wird umgestellt, der Lautsprecher startet einmal neu...",
    ),
    "revert": (
        "Before the switch over the button lets {name} undo its changes on the speaker "
        "(<i>Revert to Defaults</i>: configuration, DNS or hosts redirect, "
        "certificate), otherwise a speaker redirected via DNS couldn't resolve names "
        "any more once {name} is stopped. If {name} can't do that (e.g. login, older "
        "version), the speaker is switched over anyway and <code>cloud_setup</code> "
        "says so: then press <i>Revert to Defaults</i> in {name} "
        "(<a href='{url}' target='_blank'>{url}</a>) before you remove it.",
        "Vor der Umstellung lässt der Knopf {name} seine Änderungen am Lautsprecher "
        "rückgängig machen (<i>Revert to Defaults</i>: Konfiguration, DNS- bzw. "
        "hosts-Umleitung, Zertifikat), sonst könnte ein per DNS umgeleiteter "
        "Lautsprecher keine Namen mehr auflösen, sobald {name} beendet ist. Klappt "
        "das nicht (z. B. Login, ältere Version), wird trotzdem umgestellt und "
        "<code>cloud_setup</code> sagt es: dann vor dem Entfernen von {name} dort "
        "(<a href='{url}' target='_blank'>{url}</a>) <i>Revert to Defaults</i> drücken.",
    ),
    "takeover": (
        "The button below (or <code>set {device} local_cloud_setup</code>) switches the "
        "speaker from {name} to fhempy. Presets and stations are kept, the speaker "
        "restarts once. The reading <code>cloud_setup</code> shows the progress.",
        "Der Knopf unten (oder <code>set {device} local_cloud_setup</code>) stellt den "
        "Lautsprecher von {name} auf fhempy um. Presets und Sender bleiben erhalten, "
        "der Lautsprecher startet einmal neu. Das Reading <code>cloud_setup</code> "
        "zeigt den Fortschritt.",
    ),
    "override": (
        "If {name} wrote the file <code>OverrideSdkPrivateCfg.xml</code> on the "
        "speaker (e.g. soundcork with the USB stick <code>remote_services</code>), "
        "the button removes it as long as the USB stick is plugged in. Otherwise "
        "the speaker would use {name} again after the restart: then plug in the USB "
        "stick, restart the speaker and press the button again.",
        "Hat {name} die Datei <code>OverrideSdkPrivateCfg.xml</code> auf dem "
        "Lautsprecher angelegt (z. B. soundcork mit dem USB-Stick "
        "<code>remote_services</code>), entfernt der Knopf sie, solange der USB-Stick "
        "steckt. Sonst würde der Lautsprecher nach dem Neustart wieder {name} nutzen: "
        "dann den USB-Stick einstecken, den Lautsprecher neu starten und nochmal den "
        "Knopf drücken.",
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
        "When no other speaker uses {name} any more, stop and remove it on the "
        "computer it runs on (fhempy uses its own port 18090, both can run side by "
        "side until then):",
        "Wenn kein anderer Lautsprecher {name} mehr nutzt, auf dem Rechner, auf dem es "
        "läuft, beenden und entfernen (fhempy nutzt einen eigenen Port 18090, beide "
        "können bis dahin parallel laufen):",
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
    if found.get("name") == "AfterTouch" and not found.get("on_speaker"):
        lines.append(_t("revert", german, name=name, url=url))
    elif not found.get("on_speaker"):
        lines.append(_t("override", german, name=name))
    if found.get("on_speaker"):
        return lines
    cleanup = _t("cleanup", german, name=name)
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
    name = html.escape(json.dumps(device), quote=True)
    running = html.escape(json.dumps(_t("running", german)), quote=True)
    return (
        "<button type='button' class='fhempy-bose-takeover' "
        f"onclick='FW_cmd(FW_root+\"?cmd=\"+encodeURIComponent({command})+\"&amp;XHR=1\");"
        f"this.disabled=true;this.textContent={running};"
        f"if(window.fhempyBoseSetup)fhempyBoseSetup.watch({name});'>"
        f"{_t('button', german)}</button>"
    )


def detail_html(found, device, german=False):
    title = _t("title", german, name=html.escape(summary(found)))
    items = "".join(f"<li>{line}</li>" for line in steps(found, device, german))
    return (
        "<div style='border:1px solid #c80;border-radius:8px;padding:8px 12px;"
        "margin:8px 0'>"
        f"<b>{title}</b><br>{_t('intro', german)}<ol>{items}</ol>"
        f"{button_html(device, german)}</div>"
    )
