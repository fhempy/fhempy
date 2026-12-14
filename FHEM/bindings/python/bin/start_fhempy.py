#!/usr/bin/env python3

# This script is only installed by FHEM updates, it's NOT part of the fhempy package!

import base64
import csv
import hashlib
import importlib.metadata
import logging
import os
import re
import sys
import time
from subprocess import PIPE, Popen

logging.basicConfig(
    format="%(asctime)s - %(levelname)-8s - %(name)s: %(message)s", level=logging.INFO
)

# 0x030703F0 = Python 3.7.3 releaselevel=final, serial=0
MIN_PYTHON_VERSION_HEX = 0x030703F0
MIN_PYTHON_VERSION_STR = "3.7.3"

if sys.hexversion < MIN_PYTHON_VERSION_HEX:
    logging.getLogger(__name__).error(
        "fhempy requires Python " + MIN_PYTHON_VERSION_STR
    )
    logging.getLogger(__name__).error(
        "You are running: " + sys.version.replace("\n", "")
    )
    time.sleep(60)
    logging.getLogger(__name__).error("Exiting now")
    sys.exit(1)

# Python 3 can start here
from pathlib import Path


def version_compare(v1, v2):
    # This will split both the versions by '.'
    arr1 = v1.split(".")
    arr2 = v2.split(".")
    n = len(arr1)
    m = len(arr2)

    # converts to integer from string
    arr1 = [int(i) for i in arr1]
    arr2 = [int(i) for i in arr2]

    # compares which list is bigger and fills
    # smaller list with zero (for unequal delimiters)
    if n > m:
        for i in range(m, n):
            arr2.append(0)
    else:
        if m > n:
            for i in range(n, m):
                arr1.append(0)

    # returns 1 if version 1 is bigger and -1 if
    # version 2 is bigger and 0 if equal
    for i in range(len(arr1)):
        if arr1[i] > arr2[i]:
            return 1
        else:
            if arr2[i] > arr1[i]:
                return -1
    return 0


def is_virtual_env():
    """Return if we run in a virtual environment."""
    # Check supports venv && virtualenv
    return getattr(sys, "base_prefix", sys.prefix) != sys.prefix or hasattr(
        sys, "real_prefix"
    )


def is_container_env():
    if Path("/.dockerenv").exists():
        """Return True if we run in a docker env."""
        container = True
    elif Path("/var/run/secrets/kubernetes.io").exists():
        """Return True if we run in a Kubernetes env."""
        container = True
    else:
        container = False
    return container


def pip_kwargs(config_dir):
    """Return keyword arguments for PIP install."""
    is_container = is_container_env()
    kwargs = {
        # "constraints": os.path.join(os.path.dirname(__file__), CONSTRAINT_FILE),
        "no_cache_dir": is_container,
    }
    if "WHEELS_LINKS" in os.environ:
        kwargs["find_links"] = os.environ["WHEELS_LINKS"]
    if not (config_dir is None or is_virtual_env()) and not is_docker:
        kwargs["target"] = os.path.join(config_dir, "deps")
    return kwargs


def install_command(package, upgrade, no_cache_dir, use_uv, reinstall=None):
    """Return the command to install package.

    Uses uv if bin/fhempy provided it (FHEMPY_UV), pip otherwise.
    Package indexes from pip.conf are passed to uv by bin/fhempy.
    package might be a list of packages. reinstall lists the packages that are
    installed again even if they are installed already (damaged files).
    """
    packages = [package] if isinstance(package, str) else list(package)
    uv = os.environ.get("FHEMPY_UV") if use_uv and is_virtual_env() else None
    if uv:
        cmd = [uv, "pip", "install", "--python", sys.executable, "--quiet", *packages]
        for pkg in packages:
            name = re.match(r"[A-Za-z0-9._-]+", pkg)
            if upgrade and name:
                # upgrade only the package itself like pip --upgrade
                cmd += ["--upgrade-package", name.group(0)]
        for name in reinstall or []:
            cmd += ["--reinstall-package", name]
        if no_cache_dir:
            cmd.append("--no-cache")
        return cmd
    cmd = [sys.executable, "-m", "pip", "install", "--quiet", *packages]
    if upgrade:
        cmd.append("--upgrade")
    if reinstall:
        # only the damaged packages, their dependencies are checked separately
        cmd += ["--force-reinstall", "--no-deps"]
    if no_cache_dir:
        cmd.append("--no-cache-dir")
    return cmd


def install_package(
    package,
    upgrade=True,
    target=None,
    constraints=None,
    find_links=None,
    no_cache_dir=False,
    reinstall=None,
):
    """Install a package on PyPi. Accepts pip compatible package strings.
    Return boolean if install successful.
    """
    # Not using 'import pip; pip.main([])' because it breaks the logger
    log = logging.getLogger(__name__)
    if not isinstance(package, str):
        package = " ".join(package)
    log.info("Attempting install of %s", package)
    env = os.environ.copy()
    for use_uv in (True, False):
        args = install_command(
            package.split(" "), upgrade, no_cache_dir, use_uv, reinstall
        )
        if args[0] == sys.executable and os.environ.get("FHEMPY_NO_PIWHEELS"):
            # bin/fhempy found piwheels wheels unsuitable for this Python
            env["PIP_CONFIG_FILE"] = os.devnull
            env.pop("PIP_EXTRA_INDEX_URL", None)
            for url in os.environ.get("UV_EXTRA_INDEX_URL", "").split():
                args += ["--extra-index-url", url]
        if constraints is not None:
            args += ["--constraint", constraints]
        if find_links is not None:
            args += ["--find-links", find_links]
        process = Popen(args, stdin=PIPE, stdout=PIPE, stderr=PIPE, env=env)
        _, stderr = process.communicate()
        error = stderr.decode("utf-8").strip()
        if process.returncode == 0:
            log.info("Successfully installed " + package)
            return True
        if args[0] == sys.executable:
            break
        log.warning("uv failed to install %s, retry with pip: %s", package, error)

    log.error("Unable to install package %s: %s", package, error)
    return False


def report_install_step(step):
    """Report an installation step to FHEM (parsed by 10_fhempyServer.pm)."""
    print(f"fhempy-install: {step}", flush=True)


class FhempyTooOld(ImportError):
    """The installed fhempy is older than this start script supports."""


def file_hash(path):
    """Return the hash of a file like it's written to RECORD (sha256=<base64>)."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return base64.urlsafe_b64encode(digest.digest()).rstrip(b"=").decode("ascii")


def damaged_files(dist):
    """Return the files of an installed distribution that differ from its RECORD.

    A crash or power loss can leave files empty or truncated, the import of
    such a module fails in strange ways (e.g. a module without attributes).
    """
    damaged = []
    prefix = os.path.join(os.path.realpath(sys.prefix), "")
    # dist.files leaves out missing files, read RECORD directly
    for row in csv.reader((dist.read_text("RECORD") or "").splitlines()):
        if len(row) < 3 or not row[1].startswith("sha256=") or not row[2].isdigit():
            continue
        path = os.path.realpath(dist.locate_file(row[0]))
        if not path.startswith(prefix):
            # only files within this Python environment
            continue
        try:
            if os.path.getsize(path) != int(row[2]) or file_hash(path) != row[1][7:]:
                damaged.append(path)
        except OSError:
            damaged.append(path)
    return damaged


def damaged_distributions():
    """Return {"name==version": [damaged files]} of all packages of this Python.

    Packages outside of the virtual environment aren't touched.
    """
    damaged = {}
    prefix = os.path.realpath(sys.prefix)
    for dist in importlib.metadata.distributions():
        name = dist.metadata["Name"]
        if not name or not dist.version:
            continue
        location = os.path.realpath(dist.locate_file(""))
        if is_virtual_env() and not location.startswith(prefix):
            continue
        files = damaged_files(dist)
        if files:
            damaged[f"{name}=={dist.version}"] = files
    return damaged


def repair_damaged_packages(log, **kwargs):
    """Reinstall packages with damaged files.

    Return True if damaged packages were reinstalled.
    """
    log.info("Checking the installed packages for damaged files...")
    damaged = damaged_distributions()
    if not damaged:
        log.info("No damaged files found")
        return False
    for package, files in damaged.items():
        log.error(
            "%s has %d damaged file(s), e.g. %s",
            package,
            len(files),
            ", ".join(files[:3]),
        )
    report_install_step("3/4 repairing damaged fhempy installation")
    packages = sorted(damaged)
    names = [package.split("==")[0] for package in packages]
    kwargs["no_cache_dir"] = True
    if not install_package(packages, upgrade=False, reinstall=names, **kwargs):
        return False
    log.info("Damaged packages reinstalled, loading fhempy again")
    return True


def forget_modules(known):
    """Remove the modules imported since known from sys.modules, the next
    import loads them again from the repaired files."""
    for name in set(sys.modules) - known:
        del sys.modules[name]
    importlib.invalidate_caches()


def load_fhempy():
    import fhempy.lib.fhem_pythonbinding as fpb

    if version_compare(fpb.version.__version__, "0.1.462") < 0:
        raise FhempyTooOld(
            f"fhempy version {fpb.version.__version__} too old, installing new one"
        )
    return fpb


def exit_failed(step, message):
    report_install_step(step)
    logging.getLogger(__name__).error(message)
    time.sleep(60)
    sys.exit(1)


def main():
    log = logging.getLogger(__name__)
    kwargs = pip_kwargs(None)
    installed = False
    known_modules = set(sys.modules)

    try:
        fpb = load_fhempy()
    except Exception as err:
        if isinstance(err, ModuleNotFoundError) and err.name == "fhempy":
            log.info("fhempy is not installed yet")
        elif isinstance(err, FhempyTooOld):
            log.info(str(err))
        else:
            log.exception("Failed to load fhempy")
            # empty or truncated files after a crash: reinstall and load again
            if repair_damaged_packages(log, **kwargs):
                forget_modules(known_modules)
                return start(load_or_exit(log), True)
            if not isinstance(err, ImportError):
                exit_failed(
                    "failed: loading fhempy failed, see fhempy log",
                    "Failed to load fhempy, exit now...",
                )
        report_install_step("3/4 installing fhempy")
        if install_package("fhempy>=0.1.462", **kwargs) is False:
            exit_failed(
                "failed: installing fhempy failed, see fhempy log",
                "Failed to install fhempy, exit now...",
            )
        fpb = load_or_exit(log)
        installed = True

    start(fpb, installed)


def load_or_exit(log):
    try:
        import fhempy.lib.fhem_pythonbinding as fpb
    except Exception:
        log.exception("Failed to import fhempy")
        exit_failed(
            "failed: loading fhempy failed, see fhempy log",
            "Failed to import fhempy, exit now...",
        )
    return fpb


def start(fpb, installed):
    if installed:
        report_install_step("4/4 starting fhempy")
    fpb.run()


if __name__ == "__main__":
    main()
