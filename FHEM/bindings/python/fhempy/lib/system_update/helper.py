#!/usr/bin/python3 -I
"""Root helper of the fhempy module system_update.

fhempy runs as user fhem, apt needs root. Instead of allowing apt-get for
fhem in sudoers (apt-get with any options is the same as root), fhem may
only run this helper with sudo. It runs a few fixed commands and checks the
package names it gets.

Install it once as root, the device page of system_update shows the command:
    sudo python3 .../system_update/helper.py install fhem
This copies the helper to /usr/local/sbin (owned by root, fhem can't change
it) and allows fhem to run it with sudo without password.

Only the Python standard library is used, it runs with the system Python.
"""

import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import time

HELPER_VERSION = 4
INSTALL_PATH = "/usr/local/sbin/fhempy-system-update"
SUDOERS_PATH = "/etc/sudoers.d/fhempy-system-update"
# readable for fhem, written only by this helper
STATE_DIR = "/var/log/fhempy-system-update"
STATUS_FILE = STATE_DIR + "/status.json"
LOG_FILE = STATE_DIR + "/upgrade.log"
REBOOT_LOG = STATE_DIR + "/reboot.log"
# packages held during an upgrade, released again if the upgrade got killed
HOLD_FILE = "/var/lib/fhempy-system-update-holds.json"
UNIT_PREFIX = "fhempy-system-update"

PACKAGE = re.compile(r"^[a-z0-9][a-z0-9+.-]*(:[a-z0-9-]+)?$")
USER = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
INST = re.compile(r"^Inst (\S+) \[(\S+)\] \(")
SERVICE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9@_.:-]*\.service$")
# stopped after fhempy before the reboot, FHEM writes its statefile
FHEM_SERVICE = "fhem.service"

APT_ENV = {
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
    "LANG": "C.UTF-8",
    "LC_ALL": "C.UTF-8",
    "DEBIAN_FRONTEND": "noninteractive",
    "APT_LISTCHANGES_FRONTEND": "none",
    # needrestart must not restart FHEM or fhempy in the middle of the update
    "NEEDRESTART_SUSPEND": "1",
    "NEEDRESTART_MODE": "l",
}
# keep changed config files, wait up to 10 minutes for another apt to finish
APT_OPTIONS = [
    "-o",
    "Dpkg::Options::=--force-confdef",
    "-o",
    "Dpkg::Options::=--force-confold",
    "-o",
    "DPkg::Lock::Timeout=600",
]
# never removes packages and never changes the Debian release
UPGRADE = ["apt-get", "-y", "-q"] + APT_OPTIONS + ["--with-new-pkgs", "upgrade"]


def run(args, **kwargs):
    return subprocess.run(args, env=APT_ENV, check=False, **kwargs)


def output(args):
    result = run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return result.stdout.decode("utf-8", "replace")


def write_json(path, data, shared=True):
    directory = os.path.dirname(path)
    # mkstemp creates the file only readable for root
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    if shared:
        share(tmp)
    os.replace(tmp, path)


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def pid_alive(pid):
    try:
        os.kill(int(pid), 0)
    except (OSError, ValueError, TypeError):
        return False
    return True


def state_gid():
    """group of the fhempy user, set by install"""
    try:
        return os.stat(STATE_DIR).st_gid
    except OSError:
        return 0


def ensure_state_dir(gid=None):
    os.makedirs(STATE_DIR, mode=0o750, exist_ok=True)
    if gid is not None:
        os.chown(STATE_DIR, 0, gid)
    os.chmod(STATE_DIR, 0o750)


def share(path):
    """readable for the group of the fhempy user, not for others"""
    os.chown(path, 0, state_gid())
    os.chmod(path, 0o640)


def upgradable():
    """installed packages which have an update"""
    sim = output(["apt-get", "-s", "-o", "Debug::NoLocking=1"] + UPGRADE[3:])
    return {m.group(1) for m in map(INST.match, sim.splitlines()) if m}


def held():
    return set(output(["apt-mark", "showhold"]).split())


def release_holds():
    """unhold packages of an upgrade which got killed"""
    stored = set(read_json(HOLD_FILE).get("packages") or [])
    # only names apt-mark itself lists are passed on
    holds = sorted(p for p in held() if p in stored)
    if holds:
        run(["apt-mark", "unhold"] + holds, stdout=subprocess.DEVNULL)
    try:
        os.remove(HOLD_FILE)
    except FileNotFoundError:
        pass


def check_packages(packages):
    """the requested packages which have an update: the names passed on
    to apt are the ones of apt itself, never the command line arguments"""
    bad = [p for p in packages if not PACKAGE.match(p)]
    if bad or not packages:
        sys.exit("invalid package names: " + " ".join(bad or ["(none)"]))
    requested = set(packages)
    valid = sorted(p for p in upgradable() if p in requested)
    if not valid:
        sys.exit("no update available for " + " ".join(sorted(requested)))
    return valid


def do_upgrade(packages, log):
    """upgrade only packages, all other updates are held meanwhile"""
    release_holds()
    to_hold = sorted(upgradable() - set(packages) - held())
    if to_hold:
        write_json(HOLD_FILE, {"packages": to_hold}, shared=False)
        run(["apt-mark", "hold"] + to_hold, stdout=log, stderr=log)
    try:
        log.write(("$ " + " ".join(UPGRADE) + "\n").encode())
        log.flush()
        return run(UPGRADE, stdout=log, stderr=subprocess.STDOUT).returncode
    finally:
        release_holds()


def cmd_upgrade_now(packages):
    """runs the upgrade, the status file tells fhempy the result"""
    packages = check_packages(packages)
    ensure_state_dir()
    status = {
        "running": True,
        "pid": os.getpid(),
        "packages": packages,
        "started": time.time(),
    }
    write_json(STATUS_FILE, status)
    code = 1
    with open(LOG_FILE, "wb") as log:
        share(LOG_FILE)
        try:
            code = do_upgrade(packages, log)
        except Exception as exc:  # status must be written in any case
            log.write(f"\nupgrade failed: {exc}\n".encode())
        finally:
            status.update(running=False, exit_code=code, finished=time.time())
            write_json(STATUS_FILE, status)
    return code


def cmd_upgrade(packages):
    """starts the upgrade outside of fhempy: a restart of fhempy or FHEM
    (e.g. by the update itself) must not kill apt in the middle"""
    packages = check_packages(packages)
    status = read_json(STATUS_FILE)
    if status.get("running") and pid_alive(status.get("pid")):
        sys.exit("an update is already running")
    ensure_state_dir()
    write_json(STATUS_FILE, {"running": True, "packages": packages, "queued": True})
    if shutil.which("systemd-run") and os.path.isdir("/run/systemd/system"):
        unit = f"{UNIT_PREFIX}-{int(time.time())}"
        result = run(
            ["systemd-run", "--quiet", "--collect", "--unit", unit, INSTALL_PATH]
            + ["upgrade-now"]
            + packages
        )
        if result.returncode == 0:
            print("started " + unit)
            return 0
    # no systemd: run it here
    return cmd_upgrade_now(packages)


def cmd_refresh():
    return run(["apt-get", "-q"] + APT_OPTIONS + ["update"]).returncode


def cmd_repair():
    code = run(["dpkg", "--configure", "-a"]).returncode
    if code == 0:
        code = run(["apt-get", "-y", "-q"] + APT_OPTIONS + ["-f", "install"]).returncode
    return code


def systemd():
    return bool(shutil.which("systemctl")) and os.path.isdir("/run/systemd/system")


def own_service(cgroup_file="/proc/self/cgroup"):
    """systemd service of fhempy: sudo and this helper run in its cgroup"""
    try:
        with open(cgroup_file) as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    for line in lines:
        path = line.split(":", 2)[-1]
        if not path.startswith("/system.slice/"):
            continue
        for part in reversed(path.split("/")):
            if SERVICE.match(part) and not part.startswith(UNIT_PREFIX):
                return part
    return None


def stop_order(service):
    """fhempy first, then FHEM. If FHEM runs fhempy, FHEM stops it first."""
    if service and service != FHEM_SERVICE:
        return [service, FHEM_SERVICE]
    return [FHEM_SERVICE]


def reboot_now():
    if shutil.which("systemctl"):
        return run(["systemctl", "reboot"]).returncode
    return run(["reboot"]).returncode


def cmd_clean_reboot(services):
    """runs as its own systemd unit: stops fhempy and FHEM cleanly (each
    service gets its usual stop timeout), then reboots"""
    bad = [s for s in services if not SERVICE.match(s)]
    if bad:
        sys.exit("invalid service names: " + " ".join(bad))
    ensure_state_dir()
    with open(REBOOT_LOG, "w") as log:
        share(REBOOT_LOG)
        for service in services:
            active = output(["systemctl", "is-active", service]).strip()
            log.write(f"{time.strftime('%F %T')} {service}: {active}\n")
            log.flush()
            if active in ("active", "activating", "reloading"):
                code = run(["systemctl", "stop", service]).returncode
                log.write(f"{time.strftime('%F %T')} stopped {service} ({code})\n")
                log.flush()
        log.write(f"{time.strftime('%F %T')} reboot\n")
    return reboot_now()


def cmd_reboot():
    """clean reboot: fhempy can't stop itself and reboot afterwards, a
    systemd unit outside of fhempy does it"""
    if systemd():
        services = stop_order(own_service())
        unit = f"{UNIT_PREFIX}-reboot-{int(time.time())}"
        result = run(
            ["systemd-run", "--quiet", "--collect", "--unit", unit]
            # this file: the installed helper, or helper.py if fhempy runs as root
            + [sys.executable, "-I", os.path.realpath(__file__), "clean-reboot"]
            + services
        )
        if result.returncode == 0:
            print(f"started {unit}, stopping {' '.join(services)}, then reboot")
            return 0
    return reboot_now()


def cmd_install(user):
    if not USER.match(user):
        sys.exit(f"invalid user name {user}")
    try:
        user = pwd.getpwnam(user).pw_name
    except KeyError:
        sys.exit(f"user {user} does not exist")
    source = os.path.realpath(__file__)
    if source != INSTALL_PATH:
        tmp = INSTALL_PATH + ".new"
        shutil.copyfile(source, tmp)
        os.chown(tmp, 0, 0)
        os.chmod(tmp, 0o700)
        os.replace(tmp, INSTALL_PATH)
    line = f"{user} ALL=(root) NOPASSWD: {INSTALL_PATH}\n"
    fd, tmp = tempfile.mkstemp(dir="/etc/sudoers.d", prefix=".fhempy")
    with os.fdopen(fd, "w") as f:
        f.write(line)
    os.chmod(tmp, 0o440)
    if run(["visudo", "-cqf", tmp]).returncode != 0:
        os.remove(tmp)
        sys.exit("visudo rejected the sudoers line, nothing changed")
    os.replace(tmp, SUDOERS_PATH)
    ensure_state_dir(pwd.getpwnam(user).pw_gid)
    print(f"Installed {INSTALL_PATH}, {user} may run it with sudo.")
    return 0


def cmd_uninstall():
    for path in (SUDOERS_PATH, INSTALL_PATH):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
    print("Removed the system_update helper.")
    return 0


def main(argv):
    if not argv:
        sys.exit("usage: version|refresh|upgrade PKG...|repair|reboot|install USER")
    cmd, args = argv[0], argv[1:]
    if cmd == "version":
        print(HELPER_VERSION)
        return 0
    if os.geteuid() != 0:
        sys.exit("must run as root (sudo)")
    commands = {
        "refresh": cmd_refresh,
        "repair": cmd_repair,
        "reboot": cmd_reboot,
        "uninstall": cmd_uninstall,
    }
    if cmd in commands and not args:
        return commands[cmd]()
    if cmd == "upgrade":
        return cmd_upgrade(args)
    if cmd == "upgrade-now":
        return cmd_upgrade_now(args)
    if cmd == "clean-reboot":
        return cmd_clean_reboot(args)
    if cmd == "install" and len(args) == 1:
        return cmd_install(args[0])
    sys.exit(f"unknown command {' '.join(argv)}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
