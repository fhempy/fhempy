"""Builds the catalog of the fhempy module installer (www/fhempy/modules.json)
and the catalog of autodiscovery (lib/autodiscovery/discovery.json).

Every module describes its tile in the "installer" section of its manifest.json:
title, description, category, order (within the category), name (suggested
device name), single, logo (file in www/fhempy) or icon, badge, args, params
and modes. Parameters can use a preset, e.g. {"type": "mac"}, other keys of the
parameter override the preset.

The "discovery" section (one rule or a list of rules) says how autodiscovery
recognizes the devices of a module: mdns, ssdp, ble or search (the module's own
search() in discovery.py), see lib/autodiscovery/README.md.

www/fhempy/modules_news.json lists the modules of the catalog which were added
or changed most recently, newest first, with the release notes of their latest
release. It is read from CHANGELOG.md (entries "- **<module>**: ..."), the
release workflow runs this script after writing the new CHANGELOG section, so
the file of every release tag contains the release itself.

www/fhempy/ha_catalog.json lists the integrations of Home Assistant, the module
installer offers the ones which can run (module ha_integration).

Run it after changing an installer or discovery section:
python3 manifest2modules.py
Use --check to only verify that both files are up to date.
"""

import json
import os
import re
import sys

LIB_DIR = "FHEM/bindings/python/fhempy/lib"
WWW_DIR = "www/fhempy"
OUTPUT = WWW_DIR + "/modules.json"
DISCOVERY_OUTPUT = LIB_DIR + "/autodiscovery/discovery.json"
HA_CATALOG = LIB_DIR + "/ha_integration/catalog.json"
HA_OUTPUT = WWW_DIR + "/ha_catalog.json"
NEWS_OUTPUT = WWW_DIR + "/modules_news.json"
CHANGELOG = "CHANGELOG.md"
# modules in the "New & updated" view of the installer
NEWS_LIMIT = 40
# release notes per module shown in the view
NEWS_CHANGES = 4
# sections of CHANGELOG.md users notice, chores, tests etc. are left out
NEWS_SECTIONS = ("Features", "Bug Fixes", "Performance Improvements")

MAC_HELP = (
    "Bluetooth address, e.g. A4:C1:38:12:34:56. "
    "Autodiscovery finds most devices on its own."
)
PRESETS = {
    "mac": {
        "label": "Bluetooth address (MAC)",
        "placeholder": "AA:BB:CC:DD:EE:FF",
        "help": MAC_HELP,
    },
    "username": {"label": "Username / e-mail", "placeholder": "me@example.com"},
    "password": {"label": "Password", "secret": True},
    "ip": {"label": "IP address", "placeholder": "192.168.1.50"},
}


def expand_params(module, params):
    result = []
    for param in params:
        param = dict(param)
        preset = param.pop("type", None)
        if preset is not None:
            if preset not in PRESETS:
                raise ValueError(f"{module}: unknown parameter type {preset}")
            param = {**PRESETS[preset], **param}
        if "label" not in param:
            raise ValueError(f"{module}: parameter without label")
        result.append(param)
    return result


def read_manifest(lib_dir, module):
    path = os.path.join(lib_dir, module, "manifest.json")
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as manifest_file:
        return json.load(manifest_file)


def read_installer(lib_dir, module):
    return read_manifest(lib_dir, module).get("installer")


def catalog_entry(module, installer, www_dir):
    for key in ("title", "description", "category", "name"):
        if key not in installer:
            raise ValueError(f"{module}: installer needs {key}")
    logo = installer.get("logo")
    if logo and not os.path.isfile(os.path.join(www_dir, logo)):
        raise ValueError(f"{module}: logo {www_dir}/{logo} not found")
    entry = {"id": module, **installer}
    if "params" in entry:
        entry["params"] = expand_params(module, entry["params"])
    if "modes" in entry:
        entry["modes"] = [
            {**mode, "params": expand_params(module, mode.get("params", []))}
            for mode in entry["modes"]
        ]
    return entry


def build(lib_dir=LIB_DIR, www_dir=WWW_DIR):
    modules = []
    for module in sorted(os.listdir(lib_dir)):
        installer = read_installer(lib_dir, module)
        if installer is not None:
            modules.append(catalog_entry(module, installer, www_dir))
    modules.sort(key=lambda m: (m.get("order", 1000), m["title"].lower()))
    for entry in modules:
        entry.pop("order", None)
    return json.dumps(modules, indent=1, ensure_ascii=False) + "\n"


def build_ha(path=HA_CATALOG):
    """Integrations of Home Assistant by title:
    [[integration, title, 1 if tested with fhempy, reason if it can't run]]"""
    with open(path, encoding="utf-8") as catalog_file:
        catalog = json.load(catalog_file)
    entries = [
        [domain, info["title"], int(info.get("tested", False))]
        + ([info["blocked"]] if "blocked" in info else [])
        for domain, info in catalog.items()
    ]
    entries.sort(key=lambda entry: entry[1].lower())
    lines = ",\n".join(json.dumps(entry, ensure_ascii=False) for entry in entries)
    return f"[\n{lines}\n]\n"


DISCOVERY_SOURCES = ("mdns", "ssdp", "ble", "search")
DISCOVERY_ACTIONS = ("define", "set", "installer")


def discovery_rule(module, rule, lib_dir):
    sources = [source for source in DISCOVERY_SOURCES if rule.get(source)]
    if not sources:
        raise ValueError(f"{module}: discovery rule needs one of {DISCOVERY_SOURCES}")
    # search() and describe_ble() are in the module's discovery.py
    for key in ("search", "describe"):
        if rule.get(key) and not os.path.isfile(
            os.path.join(lib_dir, module, "discovery.py")
        ):
            raise ValueError(f"{module}: {key} needs {module}/discovery.py")
    rule = dict(rule)
    if "mdns" in rule:
        rule["mdns"] = [
            {"type": matcher} if isinstance(matcher, str) else matcher
            for matcher in rule["mdns"]
        ]
        for matcher in rule["mdns"]:
            if not matcher.get("type", "").endswith(".local."):
                raise ValueError(f"{module}: mdns type must end with .local.")
    action = rule.get("action", "define")
    if action not in DISCOVERY_ACTIONS:
        raise ValueError(f"{module}: unknown discovery action {action}")
    if action == "set" and "command" not in rule.get("set", {}):
        raise ValueError(f"{module}: discovery action set needs set.command")
    if "unique" not in rule and not rule.get("single") and "search" not in sources:
        raise ValueError(f"{module}: discovery rule needs unique or single")
    if "params" in rule:
        rule["params"] = expand_params(module, rule["params"])
    return rule


def discovery_entry(module, manifest, lib_dir):
    discovery = manifest["discovery"]
    installer = manifest.get("installer", {})
    entry = {
        "module": module,
        "title": installer.get("title", module),
        "name": installer.get("name", module),
    }
    for key in ("logo", "icon"):
        if key in installer:
            entry[key] = installer[key]
    if isinstance(discovery, dict):
        discovery = [discovery]
    entry["rules"] = [discovery_rule(module, rule, lib_dir) for rule in discovery]
    return entry


def build_discovery(lib_dir=LIB_DIR):
    entries = []
    for module in sorted(os.listdir(lib_dir)):
        manifest = read_manifest(lib_dir, module)
        if "discovery" in manifest:
            entries.append(discovery_entry(module, manifest, lib_dir))
    return json.dumps(entries, indent=1, ensure_ascii=False) + "\n"


VERSION_RE = re.compile(r"^## v(\d+\.\d+\.\d+) \((\d{4}-\d{2}-\d{2})\)")
SECTION_RE = re.compile(r"^### (.+)$")
ENTRY_RE = re.compile(r"^- (?:\*\*([\w.-]+)\*\*: )?(.*)$")
LINK_RE = re.compile(r"\(\[(?:#\d+|`[0-9a-f]+`)\]")


def changelog_entries(text):
    """(version, date, section, scope, text) of every entry of CHANGELOG.md,
    newest release first. Entries span several lines, the links to the PR and
    the commit at their end are removed."""
    entries = []
    version = date = section = None
    current = None

    def finish():
        if current is not None:
            entry = " ".join(current[4])
            links = LINK_RE.search(entry)
            if links:
                entry = entry[: links.start()]
            entry = entry.strip()
            entries.append((*current[:4], entry))

    for line in text.splitlines():
        match = VERSION_RE.match(line)
        if match or line.startswith("#"):
            finish()
            current = None
            if match:
                version, date = match.groups()
                section = None
            else:
                match = SECTION_RE.match(line)
                section = match.group(1).strip() if match else None
            continue
        if version is None or section is None:
            continue
        match = ENTRY_RE.match(line)
        if match:
            finish()
            current = (version, date, section, match.group(1), [match.group(2)])
        elif line.strip() and current is not None:
            current[4].append(line.strip())
        elif not line.strip():
            finish()
            current = None
    finish()
    return entries


def named_modules(ids, text):
    """Modules named in text as a whole word, e.g. "Add mantra_ble module"."""
    return [
        module
        for module in ids
        if re.search(r"(?<![\w.-])" + re.escape(module) + r"(?![\w-])", text)
    ]


def build_news(module_ids, changelog_text, limit=NEWS_LIMIT):
    """Modules of the catalog in the order they were added or changed last.

    A module counts as new in the release of its first entry in CHANGELOG.md
    when this is a feature (fixes first mean the module is older than the
    CHANGELOG, e.g. without scope back then). Features without scope count
    too when they name the module, e.g. "Add mantra_ble module".
    """
    ids = set(module_ids)
    latest = {}
    first = {}

    def older(module, version, date, section):
        # the oldest release counts, a feature wins within the same release
        known = first.get(module)
        if known is None or known[0] != version or section == "Features":
            first[module] = (version, date, section)

    for version, date, section, scope, text in changelog_entries(changelog_text):
        if section not in NEWS_SECTIONS:
            continue
        if scope is None:
            if section == "Features":
                for module in named_modules(ids, text):
                    older(module, version, date, section)
            continue
        if scope not in ids:
            continue
        older(scope, version, date, section)
        item = latest.setdefault(
            scope, {"id": scope, "version": version, "date": date, "changes": []}
        )
        if item["version"] == version and (section, text) not in item["changes"]:
            item["changes"].append((section, text))
    news = []
    for module, item in latest.items():
        # features first, then fixes, in the order of CHANGELOG.md
        changes = sorted(item["changes"], key=lambda c: NEWS_SECTIONS.index(c[0]))
        item["changes"] = [text for _, text in changes[:NEWS_CHANGES]]
        version, date, section = first[module]
        if section == "Features":
            item["added"] = {"version": version, "date": date}
            item["new"] = version == item["version"]
        else:
            item["new"] = False
        news.append(item)

    def key(item):
        version = tuple(int(x) for x in item["version"].split("."))
        return (item["date"], version, item["new"])

    news.sort(key=key, reverse=True)
    return json.dumps(news[:limit], indent=1, ensure_ascii=False) + "\n"


def build_news_file(catalog, changelog=CHANGELOG):
    with open(changelog, encoding="utf-8") as changelog_file:
        text = changelog_file.read()
    return build_news([m["id"] for m in json.loads(catalog)], text)


def update(output, content, check):
    current = None
    if os.path.isfile(output):
        with open(output, encoding="utf-8") as current_file:
            current = current_file.read()
    if current == content:
        return 0
    if check:
        print(f"{output} is outdated, run: python3 manifest2modules.py")
        return 1
    with open(output, "w", encoding="utf-8") as output_file:
        output_file.write(content)
    print(f"{output} updated")
    return 0


def main():
    check = "--check" in sys.argv
    catalog = build()
    ret = update(OUTPUT, catalog, check)
    ret |= update(NEWS_OUTPUT, build_news_file(catalog), check)
    ret |= update(DISCOVERY_OUTPUT, build_discovery(), check)
    ret |= update(HA_OUTPUT, build_ha(), check)
    return ret


if __name__ == "__main__":
    sys.exit(main())
