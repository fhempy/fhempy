"""Finds out which other parts of Home Assistant an integration uses.

Used by tools/ha_catalog.py for the integrations of Home Assistant, and as a script
for the ones from GitHub:

    needs.py <homeassistant wheel> <folder of the integration> <entity platforms>

Prints {"needs": [...], "missing": [...], "dependencies": [...], "ffmpeg": true}. It
has to run with Home Assistant's Python, an older one doesn't know its syntax. The
code of the integration is only read, not run.
"""

import ast
import json
import pathlib
import sys
import zipfile

COMPONENTS = "homeassistant.components"
KERNEL = pathlib.Path(__file__).resolve().parent / "kernel"
# parts of the kernel which use the original files and libraries
EXTENDED = {"bluetooth", "ssdp"}
# can't be added by the user, but others use the original files
USED = {"camera", "ffmpeg", "web_rtc", "zone"}
# Part of Home Assistant an integration depends on -> why it can't run. The
# texts are in modules.js and ha_integration.js.
BLOCKED = {
    "application_credentials": "login",
    "webhook": "web",
    "cloud": "web",
    "bluetooth": "bluetooth",
    "bluetooth_adapters": "bluetooth",
}
# helpers which combine entities of Home Assistant
OTHER_TYPES = {"entity", "hardware", "helper", "system"}


class Components:
    """read: function which returns the text of a file like "wled/light.py", None if
    it doesn't exist"""

    def __init__(self, read, platforms):
        self.read = read
        self.platforms = platforms
        own = KERNEL / "homeassistant/components"
        self.available = {path.parent.name for path in own.glob("*/manifest.json")}
        # cameras need further parts and libraries, only installed with a camera
        self.available |= set(platforms) - USED

    def manifest(self, domain):
        return {"dependencies": [], **json.loads(self.read(f"{domain}/manifest.json"))}

    def needs(self, domain):
        """Other integrations whose files it uses, and what doesn't exist"""
        found, missing, todo = set(), set(), [domain]
        while todo:
            uses = self.uses(todo.pop())
            found |= uses & EXTENDED
            if "bluetooth_adapters" in uses:
                found.add("bluetooth")
            for used in uses - self.available - found - {domain}:
                if self.read(f"{used}/manifest.json") is not None:
                    found.add(used)
                    todo.append(used)
                else:
                    missing.add(used)
        return sorted(found), missing

    def dependencies(self, domain):
        """of the manifests, with the ones of the integrations it uses"""
        names = {domain, *self.needs(domain)[0]}
        return {d for name in names for d in self.manifest(name)["dependencies"]}

    def uses_ffmpeg(self, domain):
        """If its cameras make still pictures out of a video, or the sound of
        their live pictures may have to be converted for browsers"""
        return self.read(f"{domain}/camera.py") is not None and bool(
            {"ffmpeg", "stream"} & self.uses(domain)
        )

    def uses(self, domain):
        """What is imported at the start of its files"""
        used = set(self.manifest(domain)["dependencies"])
        seen = set()
        todo = [(), ("config_flow",), *((name,) for name in self.platforms)]
        while todo:
            module = todo.pop()
            if module in seen:
                continue
            seen.add(module)
            package, text = module[:-1], None
            if module:
                text = self.read("/".join((domain, *module)) + ".py")
            if text is None:
                package = module
                text = self.read("/".join((domain, *module, "__init__.py")))
            if text is None:
                continue
            for node in ast.parse(text).body:
                parts, own = _imported(node, domain, package)
                used |= parts
                todo += own
        return used - {domain}


def _imported(node, domain, package):
    """Other integrations and modules of its own an import statement uses"""
    if not isinstance(node, ast.ImportFrom):
        return set(), []
    names = [alias.name for alias in node.names]
    module = node.module.split(".") if node.module else []
    if node.level:
        up = node.level - 1
        if up > len(package):
            return set(), []
        base = (*package[: len(package) - up], *module)
    elif module[:2] == ["custom_components", domain]:
        base = tuple(module[2:])
    elif node.module == COMPONENTS:
        return set(names), []
    elif node.module.startswith(COMPONENTS + "."):
        return {module[2]}, []
    else:
        return set(), []
    return set(), [base, *((*base, name) for name in names)]


def _reader(archive, folder, available):
    """Files of the integration in folder, everything else from the wheel. Parts
    without a setup dialog only work in Home Assistant itself."""
    names = set(archive.namelist())

    def read(path):
        domain, name = path.split("/", 1)
        if domain == folder.name:
            file = folder / name
            return file.read_text("utf-8") if file.is_file() else None
        path = f"homeassistant/components/{path}"
        if path not in names:
            return None
        text = archive.read(path).decode("utf-8")
        if name == "manifest.json" and domain not in available:
            if not json.loads(text).get("config_flow"):
                return None
        return text

    return read


def main(wheel, folder, platforms):
    folder = pathlib.Path(folder)
    components = Components(None, platforms.split(","))
    with zipfile.ZipFile(wheel) as archive:
        components.read = _reader(archive, folder, components.available | USED)
        needs, missing = components.needs(folder.name)
        result = {
            "needs": needs,
            "missing": sorted(missing),
            "dependencies": sorted(components.dependencies(folder.name)),
            "ffmpeg": components.uses_ffmpeg(folder.name),
        }
    print(json.dumps(result))


if __name__ == "__main__":
    main(*sys.argv[1:])
