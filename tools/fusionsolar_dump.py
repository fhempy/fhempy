#!/usr/bin/env python3
"""Zeigt die Rohantworten des FusionSolar-Servers (Issue #1130).

Nutzt den Login aus fhempy selbst, daher mit dem Python aus dem fhempy-venv starten:

  sudo -u fhem /opt/fhem/.fhempy/fhempy_venv/bin/python fusionsolar_dump.py USER [REGION]

Das Passwort wird abgefragt (oder per Umgebungsvariable FS_PASSWORD).
REGION wie im define (Standard eu5). Mit --out datei.json wird alles zusaetzlich gespeichert.
"""

import argparse
import asyncio
import getpass
import json
import logging
import os
import sys

try:
    from fhempy.lib.fusionsolar.fusionsolar_api import FusionSolarRestApi
except ImportError:
    sys.exit(
        "fhempy nicht gefunden: bitte mit /opt/fhem/.fhempy/fhempy_venv/bin/python starten"
    )

ENDPOINTS = [
    ("station-detail", FusionSolarRestApi.STATION_DETAIL_PATH),
    ("station-real-kpi", FusionSolarRestApi.STATION_REAL_KPI),
    ("energy-balance", FusionSolarRestApi.ENERGY_BALANCE),
    ("energy-flow", FusionSolarRestApi.ENERGY_FLOW_PATH),
    ("device-statistics-signal", FusionSolarRestApi.DEVICE_STATISTICS_SIGNALS),
]


def flow_summary(flow):
    """Kurzuebersicht der Knoten/Links, an denen fhempy die Werte abliest."""
    lines = []
    if not isinstance(flow, dict) or "flow" not in flow:
        return ["(keine 'flow'-Daten in der Antwort)"]
    for node in flow["flow"].get("nodes", []):
        desc = node.get("description") or {}
        lines.append(
            f"NODE id={node.get('id')} name={node.get('name')}\n"
            f"     description.value={desc.get('value')!r} label={desc.get('label')!r}\n"
            f"     deviceTips={node.get('deviceTips')}\n"
            f"     devIds={node.get('devIds')}"
        )
    for link in flow["flow"].get("links", []):
        desc = link.get("description") or {}
        lines.append(
            f"LINK {link.get('fromNode')} -> {link.get('toNode')} "
            f"label={desc.get('label')!r} value={desc.get('value')!r}"
        )
    return lines


async def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("username")
    parser.add_argument("region", nargs="?", default="eu5")
    parser.add_argument("--out", help="alle Antworten als JSON in diese Datei")
    parser.add_argument("--debug", action="store_true", help="Login-Details loggen")
    args = parser.parse_args()

    password = os.environ.get("FS_PASSWORD") or getpass.getpass("FusionSolar Passwort: ")
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.WARNING)
    api = FusionSolarRestApi(logging.getLogger("fusionsolar"), args.username, password, args.region)

    if not await api.login():
        sys.exit("Login fehlgeschlagen" + (" (Captcha verlangt)" if api.captcha_required else ""))
    print(f"Login ok, API: {api.api_base}\n")

    results = {}
    for name, path in ENDPOINTS:
        if "%INVERTER_STATION%" in path and not api._inverter_station:
            results[name] = "(uebersprungen: kein Wechselrichter im energy-flow gefunden)"
            continue
        try:
            data = await api._get_rest_data(path)
        except Exception as ex:  # alles anzeigen, auch Fehler
            data = f"FEHLER: {type(ex).__name__}: {ex}"
        results[name] = data
        if name == "energy-flow" and isinstance(data, dict):
            for node in data.get("flow", {}).get("nodes", []):
                if node.get("name") == "neteco.pvms.devTypeLangKey.inverter" and node.get("devIds"):
                    api._inverter_station = node["devIds"][0]

    for name, data in results.items():
        print("=" * 70)
        print(name)
        print("=" * 70)
        print(json.dumps(data, indent=2, ensure_ascii=False) if not isinstance(data, str) else data)
        print()

    print("=" * 70)
    print("energy-flow Kurzuebersicht (hier liest fhempy die Leistungswerte)")
    print("=" * 70)
    print("\n".join(flow_summary(results.get("energy-flow"))))

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(results, fh, indent=2, ensure_ascii=False)
        print(f"\nGespeichert in {args.out}")


if __name__ == "__main__":
    asyncio.run(main())
