import asyncio
import functools
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess

import aiofiles
import ifaddr
from git import Repo

from fhempy.lib.generic import FhemModule

from .. import fhem, utils
from ..core import child_process, notify, pending_restore, web_ui
from ..core.shell_env import interactive_shell_env

# homeassistant: Zigbee2MQTT announces its devices, autodiscovery offers them
DEFAULT_CONFIG = (
    "homeassistant:\n"
    "  enabled: true\n"
    "mqtt:\n"
    "  base_topic: zigbee2mqtt\n"
    "  server: 'mqtt://localhost'\n"
    "  client_id: 'zigbee_pi'\n"
    "serial:\n"
    "  port: /dev/ttyUSB0\n"
    "frontend:\n"
    "  enabled: true\n"
    "  port: 8080\n"
)
# without these Zigbee2MQTT uses its default network key, which is public. It
# replaces GENERATE by random values at the first start.
NEW_NETWORK_CONFIG = (
    "advanced:\n"
    "  network_key: GENERATE\n"
    "  pan_id: GENERATE\n"
    "  ext_pan_id: GENERATE\n"
)
# files of a network with paired devices, a new key would lock them out
NETWORK_FILES = ("database.db", "coordinator_backup.json")


# pnpm asks before it removes node_modules (e.g. after a pnpm major update),
# without a terminal it aborts. CI=true and confirmModulesPurge=false make
# it reinstall without asking.
PNPM_INSTALL = "pnpm install --frozen-lockfile --config.confirm-modules-purge=false"
PNPM_BUILD = "pnpm run build"
# written after dependencies were installed and built successfully, holds
# the state of the checkout they were installed for
INSTALL_MARKER = "node_modules/.fhempy_installed"
OUTPUT_TAIL_LINES = 30
RELEASE_URL = "https://api.github.com/repos/Koenkk/zigbee2mqtt/releases/latest"
# GitHub has no event for new releases, once a day is enough
UPDATE_CHECK_INTERVAL = 24 * 3600
UPDATE_CHECK_RETRY = 3600
MAX_RELEASE_NOTES = 5000


def install_signature(z2m_directory):
    """Fingerprint of the files the installed node_modules depend on."""
    digest = hashlib.sha256()
    for name in ["package.json", "pnpm-lock.yaml"]:
        path = os.path.join(z2m_directory, name)
        digest.update(name.encode())
        if os.path.exists(path):
            with open(path, "rb") as file:
                digest.update(file.read())
    return digest.hexdigest()


def dependencies_up_to_date(z2m_directory):
    """True if node_modules was installed for the current checkout."""
    marker = os.path.join(z2m_directory, INSTALL_MARKER)
    if not os.path.exists(marker):
        return False
    with open(marker) as file:
        return file.read().strip() == install_signature(z2m_directory)


def write_install_marker(z2m_directory):
    marker = os.path.join(z2m_directory, INSTALL_MARKER)
    os.makedirs(os.path.dirname(marker), exist_ok=True)
    with open(marker, "w") as file:
        file.write(install_signature(z2m_directory) + "\n")


def remove_install_marker(z2m_directory):
    marker = os.path.join(z2m_directory, INSTALL_MARKER)
    if os.path.exists(marker):
        os.remove(marker)


def remove_node_modules(z2m_directory):
    shutil.rmtree(os.path.join(z2m_directory, "node_modules"), ignore_errors=True)


def version_tuple(version):
    """'2.7.0' -> (2, 7, 0), unknown parts count as 0"""
    parts = []
    for part in str(version or "").lstrip("vV").split("."):
        digits = re.match(r"\d+", part)
        parts.append(int(digits.group()) if digits else 0)
    return tuple(parts)


def newer(latest, installed):
    return bool(latest) and version_tuple(latest) > version_tuple(installed)


def release_notes(body):
    """release notes of GitHub without the long list of new devices and
    contributors, which make up most of a Zigbee2MQTT release"""
    text = str(body or "").replace("\r\n", "\n").strip()
    if len(text) > MAX_RELEASE_NOTES:
        cut = text.rfind("\n", 0, MAX_RELEASE_NOTES)
        text = text[: cut if cut > 0 else MAX_RELEASE_NOTES] + "\n..."
    return text


def write_default_config(conf_file):
    """Write the default configuration, return False if one exists already."""
    if os.path.exists(conf_file):
        return False
    data_dir = os.path.dirname(conf_file)
    os.makedirs(data_dir, exist_ok=True)
    config = DEFAULT_CONFIG
    if not any(os.path.exists(os.path.join(data_dir, f)) for f in NETWORK_FILES):
        config += NEW_NETWORK_CONFIG
    with open(conf_file, "w") as file:
        file.write(config)
    return True


def read_frontend(conf_file):
    """port, path and state of the web page in configuration.yaml"""
    found = {"enabled": True, "port": 8080, "path": "/"}
    try:
        with open(conf_file, encoding="utf-8") as file:
            text = file.read()
    except (OSError, UnicodeDecodeError):
        return found
    block = re.search(r"^frontend:[^\n]*\n((?:[ \t#][^\n]*\n|\n)*)", text + "\n", re.M)
    values = dict(
        re.findall(r"^\s+(\w+):\s*['\"]?([^'\"\s#]+)", block[1] if block else "", re.M)
    )
    off = re.search(r"^frontend:\s*false\b", text, re.M)
    found["enabled"] = not off and values.get("enabled", "true").lower() != "false"
    if values.get("port", "").isdigit():
        found["port"] = int(values["port"])
    if values.get("base_url", "").startswith("/"):
        found["path"] = values["base_url"].rstrip("/") + "/"
    return found


class zigbee2mqtt(FhemModule):
    def __init__(self, logger):
        super().__init__(logger)
        self.proc = None
        self.check_process_task = None
        self._restart_backoff = child_process.RestartBackoff()
        self._shell_env = None
        self._update_check_task = None
        self._updating = False

    async def _get_shell_env(self):
        if self._shell_env is None:
            self._shell_env = await utils.run_blocking(
                functools.partial(interactive_shell_env)
            )
        return self._shell_env

    async def _shell(self, func, command, **kwargs):
        # run command in bash with the PATH of an interactive shell
        env = await self._get_shell_env()
        return await utils.run_blocking(
            functools.partial(
                func,
                ["bash", "-c", command],
                env=env,
                stdin=subprocess.DEVNULL,
                **kwargs,
            )
        )

    async def _run_step(self, command, cwd):
        """Run command, log its output and raise if it fails."""
        env = dict(await self._get_shell_env())
        env["CI"] = "true"
        self.logger.info(f"zigbee2mqtt: running '{command}'")
        result = await utils.run_blocking(
            functools.partial(
                subprocess.run,
                ["bash", "-c", command],
                env=env,
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
        )
        output = result.stdout.decode(errors="replace").strip().splitlines()
        tail = "\n".join(output[-OUTPUT_TAIL_LINES:])
        if result.returncode != 0:
            self.logger.error(
                f"zigbee2mqtt: '{command}' failed with exit code "
                f"{result.returncode}:\n{tail}"
            )
            raise RuntimeError(f"'{command}' failed with exit code {result.returncode}")
        self.logger.info(f"zigbee2mqtt: '{command}' finished")
        if tail:
            self.logger.debug(tail)

    async def install_dependencies(self, z2m_directory, reading):
        """Install node_modules and build zigbee2mqtt like its update.sh."""
        # an interrupted install must not look like a finished one
        await utils.run_blocking(
            functools.partial(remove_install_marker, z2m_directory)
        )
        await fhem.readingsSingleUpdate(
            self.hash, reading, "installing dependencies, may take a few minutes", 1
        )
        try:
            await self._run_step(PNPM_INSTALL, z2m_directory)
        except RuntimeError:
            # a broken or incompatible node_modules can't always be
            # repaired in place, start from scratch once
            self.logger.warning(
                "zigbee2mqtt: removing node_modules and installing again"
            )
            await utils.run_blocking(
                functools.partial(remove_node_modules, z2m_directory)
            )
            await self._run_step(PNPM_INSTALL, z2m_directory)
        await fhem.readingsSingleUpdate(
            self.hash, reading, "building zigbee2mqtt, may take a few minutes", 1
        )
        await self._run_step(PNPM_BUILD, z2m_directory)
        await utils.run_blocking(functools.partial(write_install_marker, z2m_directory))
        self.logger.info("zigbee2mqtt: dependencies installed and built")

    async def pull_z2m(self, z2m_directory):
        rep = Repo(z2m_directory)
        old = rep.head.commit.hexsha
        try:
            await utils.run_blocking(functools.partial(rep.remotes.origin.pull))
        except Exception:
            # local changes to tracked files (e.g. a lockfile written by an
            # older install) block the pull, data/ is not tracked by git
            self.logger.exception(
                "zigbee2mqtt: git pull failed, resetting to the remote branch"
            )
            await utils.run_blocking(functools.partial(rep.remotes.origin.fetch))
            await utils.run_blocking(functools.partial(rep.git.reset, "--hard", "@{u}"))
        new = rep.head.commit.hexsha
        if old == new:
            self.logger.info(f"zigbee2mqtt: already up to date ({new[:8]})")
        else:
            self.logger.info(f"zigbee2mqtt: updated {old[:8]} -> {new[:8]}")

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        await super().Define(hash, args, argsh)

        self._set_list = {
            "start": {},
            "stop": {},
            "restart": {},
            "update": {},
            "check_update": {
                "help": "Checks now whether a new Zigbee2MQTT version is "
                "available (also done once a day)."
            },
        }
        await self.set_set_config(self._set_list)
        attr_conf = {
            "disable": {"options": "0,1", "default": "0", "format": "int"},
            "update_check": {
                "options": "0,1",
                "default": "1",
                "format": "int",
                "help": "1: checks once a day for a new Zigbee2MQTT version "
                "and shows it in the notification center (notifications) "
                "with an Update button.",
            },
        }
        await self.set_attr_config(attr_conf)

        if self._attr_disable == 1:
            return

        self.create_async_task(self.run_z2m())

    async def run_z2m(self):
        res = await self.check_node_installation()
        if res is False:
            return

        # npm and pnpm are only needed to install: "npm --version" and
        # "pnpm --version" start Node.js twice, ~1.5s CPU on a Raspberry Pi
        # at every start of fhempy
        res = await self.install_z2m()
        if res is False:
            return

        await self.start_process()

    async def update_z2m(self):
        if self._updating:
            return
        self._updating = True
        try:
            ok = await self._update_z2m()
        finally:
            self._updating = False
        await self.update_finished(ok)

    async def _update_z2m(self):
        stopped = False
        ok = False
        try:
            await fhem.readingsSingleUpdate(
                self.hash, "update", "started, may take a few minutes", 1
            )
            await self.notify_update_running()
            current_directory = os.getcwd()
            z2m_directory = os.path.join(current_directory, r".fhempy/zigbee2mqtt")

            if not await self.stop_process():
                # a second zigbee2mqtt can't open the serial port while the
                # old one is still running
                await fhem.readingsSingleUpdate(
                    self.hash, "update", "failed, zigbee2mqtt did not stop", 1
                )
                return False
            stopped = True
            try:
                await utils.run_blocking(
                    functools.partial(
                        shutil.copytree,
                        z2m_directory + "/data",
                        z2m_directory + "/data-backup",
                    )
                )
            except FileExistsError:
                shutil.rmtree(z2m_directory + "/data-backup")
                await utils.run_blocking(
                    functools.partial(
                        shutil.copytree,
                        z2m_directory + "/data",
                        z2m_directory + "/data-backup",
                    )
                )

            await fhem.readingsSingleUpdate(
                self.hash, "update", "downloading zigbee2mqtt", 1
            )
            await self.pull_z2m(z2m_directory)
            # always reinstall, the new version might need other node_modules
            await self.install_dependencies(z2m_directory, "update")

            source_folder = z2m_directory + "/data-backup"
            destination_folder = z2m_directory + "/data"
            for file in os.listdir(source_folder):
                file_path = os.path.join(source_folder, file)
                if os.path.isfile(file_path):
                    await utils.run_blocking(
                        functools.partial(shutil.copy, file_path, destination_folder)
                    )

            await fhem.readingsSingleUpdate(self.hash, "update", "successful", 1)
            ok = True
        except Exception:
            self.logger.exception("Failed to update")
            await fhem.readingsSingleUpdate(
                self.hash, "update", "failed to update, check log", 1
            )
        if stopped:
            # start zigbee2mqtt again, also if the update failed
            await self._wait_for_port_release()
            await self.start_process()
        return ok

    async def _install_needed(self, z2m_directory, clone_needed):
        # a fresh clone always needs to be installed
        if clone_needed:
            return True
        # an interrupted or failed update leaves node_modules that don't
        # fit the checkout
        if not await utils.run_blocking(
            functools.partial(dependencies_up_to_date, z2m_directory)
        ):
            self.logger.warning(
                "zigbee2mqtt: node_modules doesn't match the installed "
                "version, installing dependencies again"
            )
            return True
        # the installation reading might come from a restored fhem.save
        installation = await fhem.ReadingsVal(self.hash["NAME"], "installation", "nok")
        return installation != "successful"

    async def install_z2m(self):
        GIT_URL = "https://github.com/Koenkk/zigbee2mqtt.git"

        current_directory = os.getcwd()
        install_directory = os.path.join(current_directory, r".fhempy")
        if not os.path.exists(install_directory):
            os.makedirs(install_directory)
        z2m_directory = os.path.join(current_directory, r".fhempy/zigbee2mqtt")
        clone_needed = True
        if not os.path.exists(z2m_directory):
            os.makedirs(z2m_directory)
        else:
            try:
                Repo(z2m_directory)
                clone_needed = False
            except Exception:
                pass

        try:
            if clone_needed:
                await fhem.readingsSingleUpdate(
                    self.hash,
                    "installation",
                    "downloading zigbee2mqtt",
                    1,
                )
                await utils.run_blocking(
                    functools.partial(Repo.clone_from, GIT_URL, z2m_directory)
                )

            if await self._install_needed(z2m_directory, clone_needed):
                if not await self.check_npm_installation():
                    return False
                if not await self.check_pnpm_installation():
                    return False
                await self.install_dependencies(z2m_directory, "installation")

                # never replace an existing configuration, it holds the
                # network key and PAN ID of the paired zigbee network
                z2m_conf_file = os.path.join(z2m_directory, "data/configuration.yaml")
                if not await utils.run_blocking(
                    functools.partial(write_default_config, z2m_conf_file)
                ):
                    self.logger.info(
                        "Keep existing zigbee2mqtt configuration " + z2m_conf_file
                    )

                await self.show_page(True)
                await fhem.readingsSingleUpdate(
                    self.hash, "installation", "successful", 1
                )
        except Exception:
            self.logger.exception("Failed to clone repo")
            await fhem.readingsSingleUpdate(
                self.hash,
                "state",
                "failed to install, check fhempy log",
                1,
            )
            return False

        await fhem.readingsSingleUpdate(self.hash, "state", "ready", 1)

        return True

    async def check_node_installation(self):
        try:
            # call subprocess and respect the users PATH from .bashrc
            ver = await self._shell(subprocess.check_output, "node --version")
            await fhem.readingsSingleUpdateIfChanged(
                self.hash, "node", ver.decode("ascii").rstrip(), 1
            )
            return True
        except Exception:
            await fhem.readingsSingleUpdate(
                self.hash, "node", "nodejs installation missing", 1
            )
            return False

    async def check_npm_installation(self):
        try:
            ver = await self._shell(subprocess.check_output, "npm --version")
            await fhem.readingsSingleUpdateIfChanged(
                self.hash, "npm", ver.decode("ascii").rstrip(), 1
            )
            return True
        except Exception:
            await fhem.readingsSingleUpdate(
                self.hash, "npm", "npm installation missing", 1
            )
            return False

    async def check_pnpm_installation(self):
        try:
            ver = await self._shell(subprocess.check_output, "pnpm --version")
            await fhem.readingsSingleUpdateIfChanged(
                self.hash, "pnpm", ver.decode("ascii").rstrip(), 1
            )
            return True
        except Exception:
            await fhem.readingsSingleUpdate(
                self.hash, "pnpm", "pnpm installation missing", 1
            )
            return False

    async def apply_restored_backup(self, z2m_directory):
        # data restored by github_restore is applied after the installation
        # and before zigbee2mqtt starts, otherwise it would be overwritten
        try:
            applied = await utils.run_blocking(
                functools.partial(pending_restore.apply_z2m_restore, z2m_directory)
            )
        except Exception:
            self.logger.exception("Failed to apply restored zigbee2mqtt backup")
            await fhem.readingsSingleUpdate(
                self.hash, "restore", "failed to apply backup, check log", 1
            )
            return
        if applied:
            self.logger.info(f"Applied restored zigbee2mqtt backup: {applied}")
            await fhem.readingsSingleUpdate(
                self.hash, "restore", "backup applied: " + ", ".join(applied), 1
            )

    async def start_process(self):
        current_directory = os.getcwd()
        z2m_directory = os.path.join(current_directory, r".fhempy/zigbee2mqtt")

        await self.apply_restored_backup(z2m_directory)

        # Load the package.json file
        async with aiofiles.open(z2m_directory + "/package.json", "r") as f:
            package_data = json.loads(await f.read())

        # Extract the version number
        version = package_data["version"]
        await fhem.readingsSingleUpdate(self.hash, "z2m_version", version, 1)

        try:
            self.proc = await child_process.start_async(
                ["bash", "-c", "exec node ./index.js"],
                cwd=z2m_directory,
                env=await self._get_shell_env(),
                stdin=subprocess.DEVNULL,
                output_log=child_process.OutputLog(
                    child_process.log_path(self.hash["NAME"]), self.logger
                ),
            )
            self._restart_backoff.started()
            await fhem.readingsSingleUpdate(self.hash, "state", "running", 1)
            self.create_async_task(self.show_page(False))
            if self.check_process_task is None:
                self.check_process_task = self.create_async_task(self.check_process())
            if self._update_check_task is None or self._update_check_task.done():
                self._update_check_task = self.create_async_task(
                    self.update_check_loop()
                )
        except Exception:
            self.logger.exception("Failed to start zigbee2mqtt with npm start")

    async def check_process(self):
        while True:
            try:
                if self.proc is not None:
                    poll = self.proc.poll()
                    if poll is None:
                        await fhem.readingsSingleUpdateIfChanged(
                            self.hash, "state", "running", 1
                        )
                    elif poll != 0:
                        await fhem.readingsSingleUpdate(
                            self.hash,
                            "state",
                            "error, check "
                            + os.path.relpath(
                                child_process.log_path(self.hash["NAME"])
                            ),
                            1,
                        )
                        await asyncio.sleep(self._restart_backoff.next_delay())
                        await self.start_process()
                    elif poll == 0:
                        await fhem.readingsSingleUpdate(
                            self.hash, "state", "stopped", 1
                        )
                        await asyncio.sleep(10)
                        await self.start_process()
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                raise

    async def stop_process(self):
        if self.check_process_task:
            self.cancel_async_task(self.check_process_task)
            self.check_process_task = None
        if self.proc is None:
            return True
        # stop the process before talking to FHEM, FHEM might not answer
        # anymore during fhempy update or shutdown
        # give zigbee2mqtt some time to stop
        if await child_process.stop(self.proc, signal.SIGINT, timeout=15):
            self.proc = None
            await fhem.readingsSingleUpdate(self.hash, "state", "stopped", 1)
            return True
        self.logger.error("Failed to stop zigbee2mqtt process")
        await fhem.readingsSingleUpdate(self.hash, "state", "failed to stop", 1)
        return False

    async def show_page(self, installed):
        """the frontend in the menu of Fresh UI, without Fresh UI as weblink"""
        path = os.path.join(os.getcwd(), ".fhempy/zigbee2mqtt/data/configuration.yaml")
        frontend = await utils.run_blocking(functools.partial(read_frontend, path))
        if not frontend["enabled"]:
            return
        weblink = installed and await fhem.checkIfDeviceExists(
            self.hash, "TYPE", "weblink", "NAME", "z2m_frontend"
        )
        create = bool(installed and not weblink)
        shown = await web_ui.show(
            self.hash, frontend["port"], frontend["path"], create=create
        )
        if create and not shown:
            await self.create_weblink()

    async def create_weblink(self):
        ip_list = [
            ip.ip
            for adapter in ifaddr.get_adapters()
            if adapter.name != "lo"
            for ip in adapter.ips
            if ip.is_IPv4
        ]
        await fhem.CommandDefine(
            self.hash, "z2m_frontend weblink iframe http://" + ip_list[0] + ":8080/"
        )
        await fhem.CommandAttr(
            self.hash,
            (
                "z2m_frontend htmlattr width='100%' height='90%' "
                "frameborder='0' marginheight='0' marginwidth='0'"
            ),
        )
        await fhem.CommandAttr(self.hash, "z2m_frontend room Zigbee2MQTT")

    # --- new Zigbee2MQTT versions -------------------------------------------

    async def installed_version(self):
        path = os.path.join(os.getcwd(), ".fhempy/zigbee2mqtt/package.json")
        try:
            async with aiofiles.open(path, "r") as f:
                return json.loads(await f.read()).get("version", "")
        except (OSError, ValueError):
            return ""

    async def latest_release(self):
        raw = await utils.http_get(
            RELEASE_URL, headers={"Accept": "application/vnd.github+json"}
        )
        data = json.loads(raw)
        return {
            "version": str(data.get("tag_name") or "").lstrip("vV"),
            "notes": release_notes(data.get("body")),
            "url": str(data.get("html_url") or ""),
        }

    async def update_check_loop(self):
        while True:
            delay = UPDATE_CHECK_INTERVAL
            if str(getattr(self, "_attr_update_check", 1)) == "1":
                if not await self.check_update():
                    delay = UPDATE_CHECK_RETRY
            await asyncio.sleep(delay)

    async def check_update(self):
        """True if the check worked; publishes or withdraws the notification"""
        if self._updating:
            return True
        installed = await self.installed_version()
        try:
            release = await self.latest_release()
        except Exception as exc:
            if not utils.is_connection_error(exc) and not isinstance(exc, ValueError):
                self.logger.exception("zigbee2mqtt: update check failed")
            else:
                self.logger.info(f"zigbee2mqtt: update check failed: {exc}")
            return False
        latest = release["version"]
        available = newer(latest, installed)
        await fhem.readingsBeginUpdate(self.hash)
        await fhem.readingsBulkUpdateIfChanged(self.hash, "latest_version", latest)
        await fhem.readingsBulkUpdateIfChanged(
            self.hash, "update_available", "yes" if available else "no"
        )
        await fhem.readingsEndUpdate(self.hash, 1)
        if available:
            await self.notify_update_available(installed, release)
        else:
            await notify.withdraw(self.hash, "update")
        return True

    async def notify_update_available(self, installed, release):
        name = self.hash["NAME"]
        version = release["version"]
        await notify.publish(
            self.hash,
            "update",
            {
                "DE": f"Zigbee2MQTT {version} verfügbar",
                "EN": f"Zigbee2MQTT {version} available",
            },
            {
                "DE": f"Installiert ist {installed}. Während des Updates "
                "(ein paar Minuten) ist Zigbee aus.",
                "EN": f"Installed: {installed}. Zigbee is off during the "
                "update (a few minutes).",
            },
            details=release["notes"],
            url=release["url"],
            revision=version,
            actions=[
                notify.action(
                    {"DE": "Jetzt aktualisieren", "EN": "Update now"},
                    f"set {name} update",
                )
            ],
        )

    async def notify_update_running(self):
        latest = await fhem.ReadingsVal(self.hash["NAME"], "latest_version", "")
        await notify.publish(
            self.hash,
            "update",
            {
                "DE": "Zigbee2MQTT wird aktualisiert",
                "EN": "Zigbee2MQTT is being updated",
            },
            {
                "DE": "Das dauert ein paar Minuten, Zigbee ist so lange aus.",
                "EN": "This takes a few minutes, Zigbee is off meanwhile.",
            },
            revision=latest,
            progress=True,
        )

    async def update_finished(self, ok):
        if ok:
            # the new version withdraws the notification
            await self.check_update()
            return
        name = self.hash["NAME"]
        latest = await fhem.ReadingsVal(name, "latest_version", "")
        log = os.path.relpath(child_process.log_path(name))
        await notify.publish(
            self.hash,
            "update",
            {
                "DE": "Update von Zigbee2MQTT fehlgeschlagen",
                "EN": "Zigbee2MQTT update failed",
            },
            {
                "DE": "Die bisherige Version läuft weiter. Details im "
                f"fhempy-Log und in {log}.",
                "EN": "The previous version keeps running. Details in the "
                f"fhempy log and in {log}.",
            },
            level="error",
            revision=f"failed-{latest}",
            actions=[
                notify.action(
                    {"DE": "Erneut versuchen", "EN": "Try again"},
                    f"set {name} update",
                )
            ],
        )

    async def set_check_update(self, hash, params):
        if not await self.check_update():
            return "Update check failed, see fhempy log"
        return ""

    # FHEM FUNCTION
    async def Undefine(self, hash):
        # the notification stays (Undefine also runs on restart), the
        # notification center removes it when the device is deleted
        if self._update_check_task is not None:
            self.cancel_async_task(self._update_check_task)
            self._update_check_task = None
        await self.stop_process()
        return await super().Undefine(hash)

    async def set_attr_disable(self, hash):
        if self._attr_disable == 0:
            self.create_async_task(self.start_process())
        else:
            self.create_async_task(self.stop_process())

    async def set_start(self, hash, params):
        self.create_async_task(self._restart())
        return ""

    async def set_stop(self, hash, params):
        self.create_async_task(self.stop_process())
        return ""

    async def set_restart(self, hash, params):
        self.create_async_task(self._restart())

    async def _restart(self):
        if not await self.stop_process():
            return
        await self._wait_for_port_release()
        await self.start_process()

    async def _wait_for_port_release(self):
        # wait for z2m to release hardware connection
        await asyncio.sleep(10)

    async def set_update(self, hash, params):
        self.create_async_task(self.update_z2m())
