"""Devices a module creates in FHEM for what it found."""

import re

from .. import fhem, utils


async def create(hash, title, definition, fallback):
    """define <name of title> <definition>, the title becomes the alias.
    fallback: used if a name can't be made of the title. Returns an error"""
    name = re.sub(r"[^A-Za-z0-9_.]", "_", utils.gen_fhemdev_name(title)).strip("_")
    name = name or fallback
    if not re.match(r"[A-Za-z]", name):
        name = f"{fallback}_{name}"
    base, number = name, 2
    while await fhem.InternalVal(name, "NAME", "") not in ("", None):
        name = f"{base}_{number}"
        number += 1
    error = await fhem.CommandDefine(hash, f"{name} {definition}")
    if error:
        return f"Failed to create {name}: {error}"
    if name != title:
        await fhem.CommandAttr(hash, f"{name} alias {title}")
    return ""
