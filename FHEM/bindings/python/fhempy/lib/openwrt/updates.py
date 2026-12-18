"""Updates of the router: packages that have a newer version (opkg or apk)
and a newer OpenWrt release. Checked once a day and on request. Packages
can be updated (not the kernel modules and not GL.iNet's own packages,
which only come with a firmware update). The firmware is updated with
owut (attended sysupgrade, OpenWrt 24.10+), which builds an image with the
installed packages and keeps the settings. GL.iNet firmware is only
updated in the GL.iNet interface: owut would replace it with plain
OpenWrt."""

import json
import re
import shlex
import time

from . import ui
from .packages import install_script
from .router import RouterError

DAY = 24 * 3600
VERSIONS_URL = "https://downloads.openwrt.org/.versions.json"
CHECK = f"""echo '@@glversion'; cat /etc/glversion 2>/dev/null
echo '@@latest'
(uclient-fetch -q -T 15 -O- {VERSIONS_URL} || wget -q -T 15 -O- {VERSIONS_URL}) 2>/dev/null
echo; echo '@@owut'; command -v owut >/dev/null && echo yes
echo '@@packages'
if command -v apk >/dev/null; then
  apk update >/dev/null 2>&1; apk list -u 2>/dev/null
else
  opkg update >/dev/null 2>&1; opkg list-upgradable 2>/dev/null
fi"""
INSTALL_OWUT = install_script("owut", optional=("luci-app-attendedsysupgrade",))
# runs on after fhempy's connection is gone (the router restarts); the
# output goes to the system log (logread -e fhempy-owut)
OWUT_UPGRADE = (
    "nohup sh -c 'owut upgrade 2>&1 | logger -t fhempy-owut' </dev/null "
    ">/dev/null 2>&1 & echo started"
)
PACKAGE = re.compile(r"^[a-z0-9][a-z0-9._+-]{0,60}$")
# apk: name-1.2-r3 arch {origin} (license) [upgradable from: name-1.1-r1]
UPGRADABLE = "[upgradable from: "
VERSION = re.compile(r"\d+(?:\.\d+)+(?:-[\w.]+)?")


def split_check(text):
    parts, current = {}, None
    for line in (text or "").splitlines():
        if line.startswith("@@"):
            current = line[2:].strip()
            parts[current] = []
        elif current:
            parts[current].append(line)
    return {k: "\n".join(v).strip() for k, v in parts.items()}


def parse_packages(text):
    """[(name, old, new)] of opkg list-upgradable or apk list -u"""
    result = []
    for line in (text or "").splitlines():
        line = line.strip()
        apk = parse_apk_line(line)
        if apk:
            result.append(apk)
            continue
        words = [w.strip() for w in line.split(" - ")]
        if len(words) == 3 and PACKAGE.match(words[0]):
            result.append((words[0], words[1], words[2]))
    return result


def split_version(text):
    """("name", "1.2-r3") of "name-1.2-r3": the version starts at the first
    '-' followed by a digit"""
    for i in range(len(text) - 1):
        if text[i] == "-" and text[i + 1].isdigit():
            return text[:i], text[i + 1 :]
    return None


def parse_apk_line(line):
    """(name, old, new) of an apk line: name-1.2-r3 arch {origin} (license)
    [upgradable from: name-1.1-r1]"""
    start = line.find(UPGRADABLE)
    if start < 0 or not line.endswith("]"):
        return None
    new = split_version(line.split(" ", 1)[0])
    old = split_version(line[start + len(UPGRADABLE) : -1].strip())
    if not new or not old:
        return None
    return new[0], old[1], new[1]


def held_back(name):
    """packages that only a firmware update brings"""
    return name.startswith(("kmod-", "kernel", "gl-", "gl_", "base-files", "libc"))


def version_key(version):
    return [int(x) for x in re.findall(r"\d+", version or "")[:3]]


def parse_check(text):
    parts = split_check(text)
    latest = None
    try:
        latest = json.loads(parts.get("latest") or "{}").get("stable_version")
    except ValueError:
        pass
    return {
        "time": time.time(),
        "gl": parts.get("glversion") or "",
        "latest": latest,
        "owut": parts.get("owut") == "yes",
        "packages": parse_packages(parts.get("packages")),
    }


class UpdatesMixin:
    SETS = {
        "updates_check": {
            "help": "Look for package and firmware updates now (else once a day)."
        },
        "updates_install": {
            "args": ["packages"],
            "params": {"packages": {"default": "all", "optional": True}},
            "help": "Update packages: all (without kernel modules and GL.iNet "
            "packages) or names separated by commas.",
        },
        "firmware_upgrade": {
            "help": "Install the newest OpenWrt release with owut (keeps "
            "settings and packages, the router restarts). Not on GL.iNet.",
        },
    }
    HTML = ["updates_html"]
    AFTER_UPDATE = ["updates_daily"]

    def updates_info(self):
        return self.config.get("updates") or {}

    def firmware_version(self):
        release = self.board.get("release") or {}
        if release.get("version"):
            return release["version"]
        for word in (release.get("description") or "").split():
            if VERSION.fullmatch(word):
                return word
        return ""

    def is_glinet(self):
        # /etc/glversion; GL.iNet configs as a hint before the first check
        return bool(self.updates_info().get("gl")) or any(
            c in self.uci for c in ("wireguard_server", "parental_control")
        )

    def updates_daily(self):
        info = self.updates_info()
        if time.time() - info.get("time", 0) > DAY and not getattr(
            self, "_updates_running", False
        ):
            self._updates_running = True
            self.create_async_task(self.updates_check_task())

    async def updates_check_task(self):
        try:
            await self.updates_check()
        except RouterError as err:
            self.logger.info("update check failed: %s", err)
        finally:
            self._updates_running = False

    async def updates_check(self):
        _, out = await self.router.run(CHECK, limit=300)
        info = parse_check(out)
        self.config["updates"] = info
        await self.save_config()
        await self.updates_readings()
        return info

    def firmware_newer(self):
        info = self.updates_info()
        current, latest = self.firmware_version(), info.get("latest")
        if not latest or not current or "SNAPSHOT" in current.upper():
            return None
        return latest if version_key(latest) > version_key(current) else None

    async def updates_readings(self):
        info = self.updates_info()
        packages = info.get("packages") or []
        await self.set_readings(
            updates_packages=len(packages),
            firmware_version=info.get("gl") or self.firmware_version() or "-",
            firmware_update=self.firmware_newer() or "none",
        )

    async def set_updates_check(self, hash, params):
        try:
            await self.updates_check()
        except RouterError as err:
            return f"Failed: {err}"
        return None

    async def set_updates_install(self, hash, params):
        info = self.updates_info()
        wanted = str(params.get("packages") or "all")
        available = [p[0] for p in info.get("packages") or []]
        if wanted == "all":
            names = [n for n in available if not held_back(n)]
        else:
            asked = {n.strip() for n in wanted.split(",") if n.strip()}
            unknown = sorted(asked - set(available))
            if unknown:
                return f"No update for {unknown[0]} (set updates_check looks again)"
            # only names of the router's own list go into the command
            names = [n for n in available if n in asked]
        if not names:
            return "No package updates (set updates_check looks again)"
        quoted = " ".join(shlex.quote(n) for n in names)
        command = (
            f"if command -v apk >/dev/null; then apk add --upgrade {quoted}; "
            f"else opkg upgrade {quoted}; fi"
        )
        try:
            await self.router.check(command, limit=900)
        except RouterError as err:
            return f"Failed: {err}"
        try:
            await self.updates_check()
        except RouterError:
            pass
        return None

    async def set_firmware_upgrade(self, hash, params):
        await self.ensure_state()
        try:
            if not self.updates_info():
                await self.updates_check()
        except RouterError as err:
            return f"Failed: {err}"
        if self.is_glinet():
            return (
                "GL.iNet firmware: update it in the GL.iNet interface "
                "(System → Upgrade)"
            )
        if not self.has_tool("owut"):
            return "owut is not installed: set owut_install (More functions)"
        try:
            await self.router.check(OWUT_UPGRADE)
        except RouterError as err:
            return f"Failed: {err}"
        await self.set_readings(firmware_update="installing")
        return None

    def updates_html(self):
        name = self.js_name()
        info = self.updates_info()
        packages = info.get("packages") or []
        version = self.firmware_version() or "-"
        rows = []
        if info.get("gl"):
            rows.append(
                ui.row(
                    "on",
                    f"GL.iNet firmware {ui.esc(info['gl'])}",
                    f"OpenWrt {ui.esc(version)} · updates in the GL.iNet interface "
                    "(System → Upgrade)",
                )
            )
        else:
            newer = self.firmware_newer()
            rows.append(
                ui.row(
                    "warn" if newer else "on",
                    f"OpenWrt {ui.esc(version)}",
                    (
                        f"OpenWrt {ui.esc(newer)} is available"
                        + (
                            ""
                            if self.has_tool("owut")
                            else " · needs owut (More functions)"
                        )
                    )
                    if newer
                    else "newest",
                    ui.button(
                        "Upgrade firmware",
                        f'owCmd({name},"firmware_upgrade",true)',
                        "primary",
                    )
                    if newer and self.has_tool("owut")
                    else "",
                )
            )
        updatable = [p for p in packages if not held_back(p[0])]
        held = [p for p in packages if held_back(p[0])]
        lines = "".join(
            ui.row(
                "",
                ui.esc(p[0]),
                f"{ui.esc(p[1])} → {ui.esc(p[2])}"
                + (" · comes with a firmware update" if held_back(p[0]) else ""),
            )
            for p in updatable + held
        )
        if packages:
            rows.append(
                f"<details class='owMore'><summary>{len(packages)} package "
                f"updates</summary>{lines}</details>"
            )
        checked = (
            time.strftime("%d.%m. %H:%M", time.localtime(info["time"]))
            if info.get("time")
            else "not yet"
        )
        buttons = ui.button("Check now", f'owCmd({name},"updates_check")')
        if updatable:
            buttons += ui.button(
                f"Update {len(updatable)} packages",
                f'owCmd({name},"updates_install all",true)',
            )
        note = (
            "<p class='owNote'>A firmware upgrade restarts the router and takes "
            "a few minutes; make a backup first. Package updates do not survive a "
            "firmware upgrade, owut puts them into the new image.</p>"
            if not info.get("gl")
            else ""
        )
        return ui.card(
            "gear",
            "Updates",
            f"checked {checked}",
            body="<div class='owList'>" + "".join(rows) + "</div>" + buttons + note,
        )
