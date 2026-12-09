"""Answers of a fake FHEM to the device catalog (fhempy.lib.core.catalog)
from the device fixtures of the module tests."""

import json
import re

from fhempy.lib.core import catalog

TOP_ATTRS = ("alias", "room", "group", "genericDeviceType", "widgetOverride")


def is_catalog(cmd):
    return "attrlist =>" in str(cmd) or cmd == catalog.NAMES_CMD


def entry(name, info):
    attrs = {a: "" for a in catalog.ATTRS}
    attrlist = ""
    given = info.get("attrs")
    if isinstance(given, dict):
        attrs.update({k: str(v) for k, v in given.items()})
    elif isinstance(given, str):
        attrlist = given
    for key in TOP_ATTRS:
        if info.get(key):
            attrs[key] = info[key]
    readings = info.get("readings") or {}
    if isinstance(readings, list):
        readings = {r: "" for r in readings}
    return {
        "NAME": name,
        "TYPE": info.get("TYPE", ""),
        "FHEMPYTYPE": info.get("FHEMPYTYPE", ""),
        "STATE": info.get("STATE", ""),
        "IODev": info.get("IODev", ""),
        "readings": readings,
        "sets": info.get("sets", ""),
        "gets": info.get("gets", ""),
        "attrlist": attrlist,
        "attrs": attrs,
    }


def answer(cmd, devices):
    """JSON of the devices the catalog command asks for"""
    if cmd == catalog.NAMES_CMD:
        return json.dumps(sorted(devices))
    if "(keys %defs)" in cmd:
        names = list(devices)
    else:
        selection = cmd[cmd.index("foreach my $d (") :].split(")", 1)[0]
        names = re.findall(r"'((?:[^'\\]|\\.)*)'", selection)
    return json.dumps(
        {name: entry(name, devices[name]) for name in names if name in devices}
    )
