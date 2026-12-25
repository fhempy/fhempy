"""Storage which runs low, on the computer fhempy runs on.

A full disk is the worst case for FHEM: it can't save its configuration and
state any more. Blocking functions, doctor.py runs them in a thread.
"""

import os

from ..system_monitor import sysinfo
from . import checks

GB = 1024**3
# low: less than this share and less than this size is free (10 % of a big
# disk are plenty)
DISK_PERCENT = 10
DISK_FREE = 3 * GB
# once low, it has to get better by this factor until it's fine again
RELAX = 1.2
SAMPLE_INTERVAL = 300
TOP = 5
# read only images and the boot partition are full by design
SKIP_TYPES = {"squashfs", "iso9660", "erofs"}


def _low(total, free, percent, size, was_low):
    factor = RELAX if was_low else 1
    return free < total * percent / 100 * factor and free < size * factor


def disk_paths(root="/", cwd=None):
    """mount points of local disks and the folder of FHEM"""
    paths = {}
    lines = (sysinfo.read_text(root, "proc/self/mounts") or "").splitlines()
    for parts in (line.split() for line in lines):
        if len(parts) < 4 or not parts[0].startswith("/dev/"):
            # no network drives, they may hang
            continue
        path = parts[1].replace("\\040", " ")
        if (
            parts[2] in SKIP_TYPES
            or "ro" in parts[3].split(",")
            or path == "/boot"
            or path.startswith("/boot/")
        ):
            continue
        paths.setdefault(parts[0], path)
    result = list(paths.values())
    cwd = cwd or os.getcwd()
    try:
        devices = {os.stat(p).st_dev for p in result if os.path.isdir(p)}
        if os.stat(cwd).st_dev not in devices:
            # e.g. the file system of a container
            result.append(cwd)
    except OSError:
        pass
    return result


def low_disks(before=(), root="/", cwd=None):
    """{path: (total, free)} of the disks which are almost full"""
    result = {}
    for path in disk_paths(root, cwd):
        values = sysinfo.filesystem(path)
        if values and _low(
            values[0], values[2], DISK_PERCENT, DISK_FREE, path in before
        ):
            result[path] = (values[0], values[2])
    return result


def _folder_size(path, device):
    total = 0
    for folder, folders, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(folder, name)).st_blocks * 512
            except OSError:
                pass
        # stay on the disk
        folders[:] = [f for f in folders if _device(os.path.join(folder, f)) == device]
    return total


def _device(path):
    try:
        return os.lstat(path).st_dev
    except OSError:
        return None


def biggest_folders(cwd=None):
    """[(folder, bytes)] what takes the space in the folder of FHEM"""
    cwd = cwd or os.getcwd()
    device = _device(cwd)
    sizes = []
    for base in ("", ".fhempy"):
        try:
            names = os.listdir(os.path.join(cwd, base))
        except OSError:
            continue
        for name in names:
            path = os.path.join(cwd, base, name)
            if name == ".fhempy" or os.path.islink(path) or _device(path) != device:
                continue
            if os.path.isdir(path):
                size = _folder_size(path, device)
            else:
                size = os.lstat(path).st_blocks * 512
            sizes.append((os.path.join(base, name), size))
    return sorted(sizes, key=lambda s: -s[1])[:TOP]


class Watch:
    """disks which are low now and the biggest folders of FHEM"""

    def __init__(self):
        self.disks = {}
        self.folders = []

    def sample(self):
        """returns whether a disk started or stopped being low"""
        before = set(self.disks)
        self.disks = low_disks(self.disks)
        if set(self.disks) == before:
            return False
        self.folders = biggest_folders() if self.disks else []
        return True


def findings(watch, lang):
    """errors, so they also appear as notification"""
    size = checks.size_text
    folders = "\n".join(f"{size(used):>8}  {name}" for name, used in watch.folders)
    return [
        {
            "id": f"disk:{path}",
            "level": "error",
            "kind": "disk",
            "title": checks.text(lang, "disk", p=path, f=size(free)),
            "detail": checks.text(lang, "disk_detail", f=size(free), t=size(total))
            + f"\n{folders}",
            "help": checks.text(lang, "disk_help"),
            "fixes": [],
        }
        for path, (total, free) in sorted(watch.disks.items())
    ]
