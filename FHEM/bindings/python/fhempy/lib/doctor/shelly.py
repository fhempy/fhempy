"""Shelly devices of the first generation which send everything every 30 s.

They publish all values (relays, inputs, power, temperature ...) in one go
once per period (default 30 s). For FHEM that is a burst of messages, enough
to raise the clock of a Raspberry Pi each time. Their HTTP API tells and
changes the period: /settings?mqtt_update_period=300.

A Shelly is recognized by its MQTT topic (shellies/<id>/...) and asked itself:
only one whose MAC address fits is offered and changed, because the address
FHEM knows may belong to another device by now. One with a password isn't offered.
doctor.py talks to FHEM.
"""

import asyncio
import ipaddress
import json
import re
from urllib.parse import urlencode, urlunsplit

import aiohttp

from . import load

# seconds: suggested period, up to which one it is suggested
PERIOD = 300
MAX_SUGGEST = 120
TIMEOUT = 5
# devices are asked again after this time
INTERVAL = 86400
# the first time after the start of fhempy
DELAY = 90
PREFIX = "shelly:"
# readings which change on their own between two periods
MEASURED = re.compile(r"power|energy|current|voltage|temperature", re.IGNORECASE)

TEXTS = {
    "DE": {
        "summary": "{n} Shellys senden sehr oft alle Werte auf einmal",
        "summary_help": "Ein Klick stellt alle um, deren Messwerte keine Regel "
        "verwendet. „Rückgängig“ stellt den alten Abstand wieder her.",
        "device": "{d}: sendet alle {p} s alle Werte auf einmal",
        "device_help": "Jedes Mal kommen viele Nachrichten in einem Moment, das "
        "treibt die CPU kurz hoch. Alle {n} Minuten reicht meistens. Schalten wird "
        "weiter sofort gemeldet, Messwerte wie Leistung und Energie können "
        "seltener kommen. Geändert wird die Einstellung im Shelly selbst "
        "(mqtt_update_period).",
        "used": "Messwerte verwendet in: {u}. Diese bekommen sie danach "
        "vielleicht seltener.",
        "done": "{n} Shellys senden seltener alle Werte",
        "done_help": "Umgestellt: {l}. „Rückgängig“ stellt den alten Abstand "
        "wieder her, „Passt so“ blendet das aus.",
        "failed": "Nicht geändert: {e}",
        "gone": "der Shelly antwortet nicht unter {ip}",
        "ignored": "der Shelly hat den neuen Abstand nicht übernommen",
    },
    "EN": {
        "summary": "{n} Shellys send all values at once very often",
        "summary_help": "One click changes all of them whose measured values no "
        "rule uses. Undo restores the old period.",
        "device": "{d}: sends all values at once every {p} s",
        "device_help": "Each time many messages come in one moment, which "
        "raises the CPU load for a short time. Every {n} minutes is mostly enough. "
        "Switching is still reported right away, measured values like power and "
        "energy may come less often. The setting is changed in the Shelly "
        "itself (mqtt_update_period).",
        "used": "Measured values used in: {u}. They may get them less often.",
        "done": "{n} Shellys send all values less often",
        "done_help": "Changed: {l}. Undo restores the old period, Keep hides this.",
        "failed": "Not changed: {e}",
        "gone": "the Shelly doesn't answer at {ip}",
        "ignored": "the Shelly didn't take over the new period",
    },
}

# {device: {topics: [...], readings: {name: value}}} of all MQTT devices with
# topics of Shelly
QUERY = (
    "my %r; foreach my $d (keys %defs) { my $h = $defs{$d};"
    " next if (($h->{TYPE} // '') !~ /^MQTT2?_DEVICE$/ || IsDisabled($d));"
    " my %t; foreach my $v (values %{$attr{$d} // {}}) {"
    " $t{$1} = 1 while ($v =~ m,\\bshellies/([^/\\s:]+)/,g) }"
    " next if (!%t); my $rd = $h->{READINGS} // {};"
    " $r{$d} = {topics => [sort keys %t], readings => {map {"
    " $_ => ($rd->{$_}{VAL} // '') } grep { /(^|_)(ip|mac)$/i } keys %$rd}} }"
    " to_json(\\%r)"
)


class ShellyError(Exception):
    """not reachable, another device or an unexpected answer"""


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def _mac(value):
    return re.sub(r"[^0-9A-F]", "", str(value).upper())


def is_lan_ip(value):
    try:
        ip = ipaddress.IPv4Address(value)
    except ValueError:
        return False
    return ip.is_private and not (ip.is_loopback or ip.is_link_local)


def _mac_of(readings, reading):
    """MAC address which belongs to an ip reading (wifi_ip -> wifi_mac)"""
    wanted = reading.lower()[:-2] + "mac"
    return next((_mac(v) for n, v in readings.items() if n.lower() == wanted), "")


def addresses(data):
    """answer of QUERY -> [{"device", "ip", "macs": MAC addresses (or their
    end) one of which the Shelly must have}]"""
    result = []
    for device in sorted(data or {}, key=str.lower):
        readings = data[device].get("readings") or {}
        # default id: model-MAC or model-end of the MAC
        ids = [
            _mac(t.rpartition("-")[2])
            for t in data[device].get("topics") or []
            if re.search(r"-(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{12})$", t)
        ]
        for reading, ip in sorted(readings.items()):
            if not reading.lower().endswith("ip") or not is_lan_ip(ip):
                continue
            mac = _mac_of(readings, reading)
            macs = [mac] if len(mac) == 12 else ids
            if macs:
                result.append({"device": device, "ip": ip, "macs": macs})
    return result


def _url(ip, path, **params):
    return urlunsplit(("http", ip, path, urlencode(params), ""))


async def _get(session, ip, path, **params):
    try:
        async with (
            asyncio.timeout(TIMEOUT),
            session.get(_url(ip, path, **params), allow_redirects=False) as answer,
        ):
            if answer.status != 200:
                raise ShellyError(f"HTTP {answer.status}")
            data = json.loads(await answer.text())
    except (aiohttp.ClientError, OSError, ValueError) as exc:
        raise ShellyError(str(exc) or type(exc).__name__) from exc
    if not isinstance(data, dict):
        raise ShellyError("unexpected answer")
    return data


def _period(settings):
    mqtt = settings.get("mqtt")
    period = mqtt.get("update_period") if isinstance(mqtt, dict) else None
    if isinstance(period, bool) or not isinstance(period, int):
        raise ShellyError("no update_period")
    return period


async def read(session, ip, macs):
    """{"mac", "period"} of the Shelly at ip"""
    info = await _get(session, ip, "/shelly")
    mac = _mac(info.get("mac", ""))
    # newer generations have "gen" and no periodic messages
    if info.get("gen") or not mac or not any(mac.endswith(m) for m in macs):
        raise ShellyError("another device")
    return {"mac": mac, "period": _period(await _get(session, ip, "/settings"))}


async def change(session, ip, mac, period):
    """sets the period of the Shelly with this MAC address, checked right
    before; the answer has to show it"""
    await read(session, ip, [mac])
    answer = await _get(session, ip, "/settings", mqtt_update_period=int(period))
    return _period(answer) == int(period)


async def scan(session, found):
    """asks all addresses -> {mac: {"devices", "ip", "period"}}"""
    limit = asyncio.Semaphore(5)

    async def ask(entry):
        async with limit:
            try:
                return entry, await read(session, entry["ip"], entry["macs"])
            except (ShellyError, TimeoutError):
                return entry, None

    result = {}
    for entry, info in await asyncio.gather(*(ask(e) for e in found)):
        if info is None:
            continue
        shelly = result.setdefault(
            info["mac"], {"devices": [], "ip": entry["ip"], "period": info["period"]}
        )
        if entry["device"] not in shelly["devices"]:
            shelly["devices"].append(entry["device"])
    return result


def suggested(shellies, applied):
    """{mac: shelly} which send often enough for a change"""
    return {
        mac: shelly
        for mac, shelly in shellies.items()
        if mac not in applied and 0 < shelly["period"] <= MAX_SUGGEST
    }


def safe(shellies, applied):
    """MAC addresses *Change all* changes: no rule uses the measured values"""
    found = suggested(shellies, applied)
    return [mac for mac, shelly in found.items() if not shelly.get("used")]


def findings(shellies, applied, lang, infos, errors):
    """shellies: scan() with "used" (rules using measured values), applied:
    {mac: {"device", "ip", "old", "new"}}, errors: {mac: text}"""
    result = []
    found = suggested(shellies, applied)
    if len(found) > 1 and safe(shellies, applied):
        result.append(
            load.finding(
                "shelly",
                text(lang, "summary", n=len(found)),
                text(lang, "summary_help"),
                [{"fix": PREFIX + "all", "label": "shellyAll"}],
                [s["devices"][0] for s in found.values()],
                infos,
            )
        )
    for mac, shelly in found.items():
        device = shelly["devices"][0]
        used = shelly.get("used") or []
        help_ = [text(lang, "device_help", n=PERIOD // 60)]
        if mac in errors:
            help_.insert(0, text(lang, "failed", e=errors[mac]))
        if used:
            help_.append(text(lang, "used", u=", ".join(used)))
        result.append(
            load.finding(
                PREFIX + mac,
                text(lang, "device", d=load.label(device, infos), p=shelly["period"]),
                " ".join(help_),
                [{"fix": PREFIX + mac, "label": "shelly"}, {"open": device}],
                shelly["devices"] + used,
                infos,
            )
        )
    if applied:
        names = [a["device"] for a in applied.values()]
        failed = [text(lang, "failed", e=errors[m]) for m in applied if m in errors]
        changes = ", ".join(
            f"{load.label(a['device'], infos)} {a['old']} s → {a['new']} s"
            for a in applied.values()
        )
        result.append(
            load.finding(
                "shelly_done",
                text(lang, "done", n=len(names)),
                " ".join([*failed, text(lang, "done_help", l=changes)]),
                [
                    {"fix": "shelly_keep", "label": "shellyKeep"},
                    {"fix": "shelly_undo", "label": "shellyUndo"},
                ],
                names,
                infos,
            )
        )
    return result
