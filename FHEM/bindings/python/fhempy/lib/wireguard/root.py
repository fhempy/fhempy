"""The root helper (helper.py) as the modules wireguard and
wireguard_client use it: one-time setup (sudo -n, SSH form or the shown
command), running its commands and the setup state as readings.

run_command, tool and is_root are looked up in the module of the class
which uses this mixin, so each module (and its tests) keeps its own."""

import functools
import html
import json
import os
import shlex
import sys

from .. import fhem, utils
from . import helper, remote


class RootHelper:
    min_helper_version = 1
    root_reason = "A VPN server needs root rights."
    helper_problem = "not checked yet"
    helper_version = 0
    setup_state = ""

    def _module(self):
        return sys.modules[type(self).__module__]

    @staticmethod
    def helper_source():
        return os.path.abspath(helper.__file__)

    def setup_command(self):
        return (
            f"sudo python3 {shlex.quote(self.helper_source())} install "
            f"{shlex.quote(self.user)}"
        )

    def helper_command(self, *args):
        mod = self._module()
        if mod.is_root():
            return [mod.tool("python3"), "-I", self.helper_source(), *args]
        return [mod.tool("sudo"), "-n", helper.INSTALL_PATH, *args]

    async def run_helper(self, *args, stdin=None, limit=120):
        return await self._module().run_command(
            self.helper_command(*args), stdin, limit
        )

    def extra_helper_problem(self):
        """a problem of the module with a working helper, e.g. a feature
        which needs a newer one"""
        return ""

    async def check_helper(self):
        mod = self._module()
        installed = await utils.run_blocking(
            functools.partial(os.path.exists, helper.INSTALL_PATH)
        )
        if not mod.is_root() and not installed:
            problem = "helper not installed"
        elif not mod.is_root() and mod.tool("sudo") is None:
            problem = "sudo is not installed"
        else:
            code, out = await self.run_helper("version", limit=30)
            if code != 0:
                problem = "no sudo permission: " + mod.last_line(out)
            elif not out.strip().isdigit() or int(out) < self.min_helper_version:
                problem = "helper is outdated"
            else:
                self.helper_version = int(out)
                problem = self.extra_helper_problem()
        changed = problem != self.helper_problem
        self.helper_problem = problem
        if problem and changed:
            await self.set_readings(
                "setup needed: run the command shown on the device page",
                setup_problem=problem,
            )
        elif not problem and changed:
            await fhem.CommandDeleteReading(
                self.hash, f"{self.hash['NAME']} setup_problem"
            )
        return not problem

    async def try_sudo_setup(self):
        """fhempy may already use sudo (or runs as root): no question. An
        outdated helper is installed again the same way."""
        mod = self._module()
        if mod.tool("sudo") is None or self.helper_problem not in (
            "helper not installed",
            "helper is outdated",
        ):
            return
        code, out = await mod.run_command(
            [
                mod.tool("sudo"),
                "-n",
                mod.tool("python3"),
                "-I",
                self.helper_source(),
                "install",
                self.user,
            ],
            limit=remote.INSTALL_TIMEOUT,
        )
        if code == 0:
            await self.report_setup("done (sudo)")
        else:
            self.logger.debug(f"automatic setup with sudo -n: {mod.last_line(out)}")

    async def report_setup(self, text):
        self.setup_state = text
        await self.set_readings(setup=text)

    async def install_requirements(self):
        from ..pkg_installer import check_and_install_dependencies

        await check_and_install_dependencies("core/peer_installer")

    async def set_readings(self, state=None, **readings):
        await fhem.readingsBeginUpdate(self.hash)
        if state is not None:
            self.state = state
            await fhem.readingsBulkUpdateIfChanged(self.hash, "state", state)
        for name, value in readings.items():
            await fhem.readingsBulkUpdateIfChanged(self.hash, name, value)
        await fhem.readingsEndUpdate(self.hash, 1)

    def setup_box_html(self, extra=""):
        """the one-time setup on the device page: SSH form or command"""
        name = json.dumps(self.hash["NAME"]).replace("<", "\\u003c")
        form = (
            '<form onsubmit=\'var f=this;FW_cmd(FW_root+"?cmd="+'
            'encodeURIComponent("set "+' + html.escape(name) + '+" setup user="+'
            'f.user.value+" password="+f.pw.value)+"&XHR=1",'
            "function(r){if(r)FW_okDialog(r);});return false;'>"
            "User <input name='user' value='pi' size='8'> Password "
            "<input name='pw' type='password' size='12'> "
            "<input type='submit' value='Set up'></form>"
        )
        return (
            '<div style="border:1px solid #c80;padding:8px;margin:8px 0">'
            "<b>One-time setup needed</b> "
            f"({html.escape(self.helper_problem)})<br>{self.root_reason} Enter "
            "the user of this computer which may use sudo (e.g. pi), fhempy "
            "logs in via SSH and does everything. The password is not stored."
            f"{form}Setup: {html.escape(str(self.setup_state or '-'))}{extra}"
            "<br><br>Or log in yourself (e.g. with ssh) and run once:<br>"
            "<code style='user-select:all'>"
            f"{html.escape(self.setup_command())}</code><br>Both install "
            "WireGuard and a small helper "
            f"({html.escape(helper.INSTALL_PATH)}), fhempy may only run this "
            "helper as root. fhempy continues by itself afterwards.</div>"
        )
