"""Install packages on the router: opkg until OpenWrt 24.10 (also GL.iNet),
apk from 25.x."""

import shlex


def install_script(*packages, optional=()):
    """shell script which installs the packages (and tries the optional ones)"""
    names = " ".join(shlex.quote(p) for p in packages)
    extra = " ".join(shlex.quote(p) for p in optional)
    script = [
        "set -e",
        "if command -v apk >/dev/null; then",
        f"  apk update; apk add {names}",
    ]
    if extra:
        script.append(f"  apk add {extra} || true")
    script += ["else", f"  opkg update; opkg install {names}"]
    if extra:
        script.append(f"  opkg install {extra} || true")
    script.append("fi")
    return "sh -c " + shlex.quote("\n".join(script))
