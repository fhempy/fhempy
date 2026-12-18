"""Backups of the router's settings in FHEM: the same archive as LuCI's
"Generate archive" (sysupgrade -b, also on GL.iNet), kept in
.fhempy/openwrt/<device>_backups. Made automatically every few days
(attr backup_interval) and on request; restore puts an archive back and
restarts the router."""

import functools
import os
import re
import time

from .. import utils
from . import ui
from .router import RouterError

# a fresh private temp file of the router (mktemp), removed afterwards
CREATE = (
    'f=$(mktemp) || exit 1; sysupgrade -b "$f" >/dev/null 2>&1 && cat "$f"; '
    's=$?; rm -f "$f"; exit $s'
)
# the archive comes on stdin
RESTORE = (
    'f=$(mktemp) || exit 1; cat > "$f" && sysupgrade -r "$f"; s=$?; rm -f "$f"; '
    "[ $s = 0 ] && { (sleep 3; reboot) >/dev/null 2>&1 & }; exit $s"
)
FILE = re.compile(r"^[A-Za-z0-9_.-]+-\d{8}-\d{6}\.tar\.gz$")
DAY = 24 * 3600


def backup_dir(name):
    return os.path.join(".fhempy", "openwrt", name + "_backups")


def list_backups(folder):
    """[(file, size, mtime)] newest first"""
    try:
        files = [f for f in os.listdir(folder) if FILE.match(f)]
    except OSError:
        return []
    result = []
    for file in files:
        path = os.path.join(folder, file)
        try:
            result.append((file, os.path.getsize(path), os.path.getmtime(path)))
        except OSError:
            continue
    return sorted(result, key=lambda x: x[0], reverse=True)


def write_backup(folder, file, data, keep):
    os.makedirs(folder, mode=0o700, exist_ok=True)
    path = os.path.join(folder, file)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    for old, _, _ in list_backups(folder)[max(1, keep) :]:
        os.remove(os.path.join(folder, old))


def read_file(path):
    with open(path, "rb") as f:
        return f.read()


class BackupMixin:
    ATTRS = {
        "backup_interval": {
            "default": 7,
            "format": "int",
            "help": "Days between automatic backups of the router's settings "
            "into FHEM, 0: only with set backup.",
        },
        "backup_keep": {
            "default": 10,
            "format": "int",
            "help": "Number of backups kept.",
        },
    }
    SETS = {
        "backup": {"help": "Save the settings of the router into FHEM now."},
        "backup_restore": {
            "args": ["file"],
            "help": "Put a backup back on the router; it restarts.",
        },
        "backup_delete": {"args": ["file"], "help": "Delete a backup."},
    }
    HTML = ["backup_html"]
    AFTER_UPDATE = ["backup_auto"]

    def backup_folder(self):
        return backup_dir(self.hash["NAME"])

    def backups(self):
        return list_backups(self.backup_folder())

    async def backup_auto(self):
        days = self._attr_backup_interval or 0
        if days <= 0 or getattr(self, "_backup_running", False):
            return
        last = self.config.get("backup_time", 0)
        if time.time() - last > days * DAY:
            self._backup_running = True
            self.create_async_task(self.backup_task())

    async def backup_task(self):
        try:
            await self.backup_now()
        except RouterError as err:
            self.logger.info("backup of the router failed: %s", err)
        finally:
            self._backup_running = False

    async def backup_now(self):
        status, data = await self.router.run_bytes(CREATE, limit=120)
        if status != 0 or data[:2] != b"\x1f\x8b":
            raise RouterError("the router made no backup archive")
        file = f"{self.hash['NAME']}-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz"
        await utils.run_blocking(
            functools.partial(
                write_backup,
                self.backup_folder(),
                file,
                data,
                self._attr_backup_keep or 10,
            )
        )
        self.config["backup_time"] = time.time()
        await self.save_config()
        await self.set_readings(backup_last=file, backup_count=len(self.backups()))
        return file

    async def set_backup(self, hash, params):
        try:
            await self.backup_now()
        except (RouterError, OSError) as err:
            return f"Failed: {err}"
        return None

    def backup_file(self, params):
        wanted = str(params.get("file") or "")
        # the path is built from the folder listing, never from the input
        for file, _, _ in self.backups():
            if file == wanted:
                return os.path.join(self.backup_folder(), file)
        raise ValueError("Unknown backup: see the list on the device page")

    async def set_backup_restore(self, hash, params):
        try:
            path = self.backup_file(params)
            data = await utils.run_blocking(functools.partial(read_file, path))
            status, _ = await self.router.run_bytes(RESTORE, stdin=data, limit=120)
            if status != 0:
                raise RouterError("the router did not take the backup")
        except ValueError as err:
            return str(err)
        except (RouterError, OSError) as err:
            return f"Failed: {err}"
        self.router.drop()
        await self.set_readings(state="restarting")
        return None

    async def set_backup_delete(self, hash, params):
        try:
            path = self.backup_file(params)
            await utils.run_blocking(functools.partial(os.remove, path))
        except ValueError as err:
            return str(err)
        except OSError as err:
            return f"Failed: {err}"
        await self.set_readings(backup_count=len(self.backups()))
        return None

    def backup_html(self):
        name = self.js_name()
        rows = []
        for file, size, mtime in self.backups():
            when = time.strftime("%d.%m.%Y %H:%M", time.localtime(mtime))
            rows.append(
                ui.row(
                    "",
                    when,
                    ui.meta(
                        f"{size / 1000:.0f} kB", f"<span class='owMac'>{file}</span>"
                    ),
                    ui.menu(
                        [
                            ui.item(
                                "Restore (router restarts)",
                                f'owCmd({name},"backup_restore {file}",true)',
                            ),
                            ui.item(
                                "Delete",
                                f'owCmd({name},"backup_delete {file}",true)',
                                danger=True,
                            ),
                        ]
                    ),
                )
            )
        days = self._attr_backup_interval or 0
        shown = rows[:3]
        more = (
            f"<details class='owMore'><summary>Show {len(rows) - 3} older</summary>"
            + "".join(rows[3:])
            + "</details>"
            if len(rows) > 3
            else ""
        )
        return ui.card(
            "lock",
            "Backup",
            ui.meta(
                f"automatic every {days} days" if days > 0 else "only by hand",
                f"{len(rows)} kept in FHEM",
            ),
            side=ui.button("Backup now", f'owCmd({name},"backup")'),
            body="<div class='owList'>"
            + ("".join(shown) or "<div class='owEmpty'>No backup yet</div>")
            + more
            + "</div>"
            + "<p class='owNote'>The same archive as LuCI's backup, also on GL.iNet. "
            "Files: <code>" + ui.esc(self.backup_folder()) + "</code></p>",
        )
