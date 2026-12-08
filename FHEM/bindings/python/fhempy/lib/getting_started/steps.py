"""Steps of the getting started checklist. A step is done when FHEM has a
device of its module (or attr global language for the language). The
button opens the module installer of FHEMWEB (www/fhempy/modules.js) with
that module, it knows names, parameters and requirements."""

STEPS = (
    {
        "id": "language",
        "icon": "🌐",
        "DE": (
            "Sprache wählen",
            "FHEM und die fhempy-Seiten sprechen dann Deutsch.",
        ),
        "EN": (
            "Choose the language",
            "FHEM and the fhempy pages use this language.",
        ),
    },
    {
        "id": "rooms",
        "module": "home_organizer",
        "icon": "🏠",
        "DE": (
            "Räume ordnen",
            "Trennt die echten Räume deines Zuhauses von technischen Gruppen "
            "und verteilt Geräte per Klick.",
        ),
        "EN": (
            "Sort your rooms",
            "Tells the rooms of your home apart from technical groups and "
            "moves devices with a click.",
        ),
    },
    {
        "id": "discovery",
        "module": "autodiscovery",
        "icon": "🔍",
        "DE": (
            "Geräte finden",
            "Sucht Geräte im Netzwerk, per Bluetooth und Zigbee und bietet sie "
            "zum Einrichten an.",
        ),
        "EN": (
            "Find devices",
            "Finds devices in the network, via Bluetooth and Zigbee and offers "
            "to set them up.",
        ),
    },
    {
        "id": "dashboard",
        "module": "dashboard",
        "icon": "📱",
        "DE": (
            "Dashboard für Handy und Tablet",
            "Alle Räume, Licht, Heizung und Kameras auf einer Seite, ohne "
            "Einrichtung.",
        ),
        "EN": (
            "Dashboard for phone and tablet",
            "All rooms, lights, heating and cameras on one page, no setup "
            "needed.",
        ),
    },
    {
        "id": "notifications",
        "module": "notifications",
        "icon": "🔔",
        "DE": (
            "Benachrichtigungen",
            "Eine Glocke in FHEMWEB für Updates, abgelaufene Anmeldungen und "
            "Probleme, auf Wunsch aufs Handy.",
        ),
        "EN": (
            "Notifications",
            "A bell in FHEMWEB for updates, expired logins and problems, on "
            "request on your phone.",
        ),
    },
    {
        "id": "doctor",
        "module": "doctor",
        "icon": "🩺",
        "DE": (
            "Gesundheitscheck",
            "Findet leere Batterien, stumme Geräte, Fehler in Regeln und im "
            "Log und erklärt sie.",
        ),
        "EN": (
            "Health check",
            "Finds empty batteries, quiet devices, errors in rules and in the "
            "log and explains them.",
        ),
    },
    {
        "id": "timeline",
        "module": "timeline",
        "icon": "🕒",
        "DE": (
            "Zeitleiste",
            "Was zu Hause passiert ist, lesbar als Geschichte, und warum ein "
            "Gerät geschaltet hat.",
        ),
        "EN": (
            "Timeline",
            "What happened at home, readable as a story, and why a device "
            "switched.",
        ),
    },
    {
        "id": "backup",
        "module": "github_backup",
        "icon": "💾",
        "DE": (
            "Sicherung",
            "Sichert die FHEM-Konfiguration täglich in ein privates "
            "GitHub-Repository.",
        ),
        "EN": (
            "Backup",
            "Backs up the FHEM configuration daily into a private GitHub "
            "repository.",
        ),
    },
)
IDS = tuple(step["id"] for step in STEPS)


def status(steps, info, skipped):
    """steps with done/skipped/device for the page.
    info: {"lang": attr global language, "types": {FHEMPYTYPE: device}}"""
    types = info.get("types") or {}
    result = []
    for step in steps:
        module = step.get("module")
        if module is None:
            device = ""
            done = bool(info.get("lang"))
        else:
            device = types.get(module, "")
            done = bool(device)
        result.append(
            {
                "id": step["id"],
                "icon": step["icon"],
                "module": module or "",
                "device": device,
                "done": done,
                "skipped": not done and step["id"] in skipped,
            }
        )
    return result


def summary(items):
    """(done or skipped, all): skipped steps count as handled"""
    handled = sum(1 for item in items if item["done"] or item["skipped"])
    return handled, len(items)
