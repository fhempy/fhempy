"""define <name> fhempy ha_integration: the integrations to choose from, and
the "Add integration to my Home Assistant" buttons of web pages.

These buttons open my.home-assistant.io. It forwards to the address the user
entered there once, only protocol, host and port of it are kept:
http://fhem:8083/_my_redirect/config_flow_start?domain=wled
FHEMWEB doesn't know this path. Its attribute redirectTo sends such requests to
/fhem/fhempy_ha/..., where FWEXT_CODE forwards them to the page of the device.
The page asks before it installs anything, so a foreign link alone does nothing.
"""

import re

from .. import fhem
from ..core import page_answers
from ..home_organizer.home_organizer import dumps, page_html, page_language
from . import installer

REDIRECT = "fhempy_ha"
FWEXT_KEY = "/" + REDIRECT

# Everything but a link of my.home-assistant.io goes to the start page, as
# FHEMWEB does it without the attribute
FWEXT_CODE = (
    "$data{FWEXT}{%(key)s}{FUNC} = sub { my ($arg) = @_; my $to = $FW_ME; "
    # found by its definition, the user may rename it
    "my ($d) = devspec2array('TYPE=fhempy:FILTER=DEF=ha_integration'); "
    "if ($d && $defs{$d} && $arg =~ m{^/fhempy_ha/_my_redirect/([a-z_]+)/?(?:\\?([\\w.%%&=+-]*))?$}) { "
    "$to .= '?detail=' . $d . '&ha_my=' . $1 . ($2 ? '&' . $2 : ''); } "
    "FW_redirect($to); return (undef, undef); }; 'ok'"
)
FWEXT_REMOVE = "delete $data{FWEXT}{%(key)s}; 'ok'"

# FHEMWEB devices: <name> <value of redirectTo or ->
INSTANCES = (
    "join(' ', map { $_ . ' ' . (AttrVal($_, 'redirectTo', '') ne '' "
    "? (AttrVal($_, 'redirectTo', '') eq '" + REDIRECT + "' ? 'on' : 'other') "
    ": 'off') } devspec2array('TYPE=FHEMWEB:FILTER=TEMPORARY!=1'))"
)


async def instances(hash):
    """{FHEMWEB device: "on", "off" or "other" (redirectTo is in use)}"""
    words = str(await fhem.sendCommandHash(hash, INSTANCES) or "").split()
    return {
        name: state
        for name, state in zip(words[::2], words[1::2], strict=False)
        if state in ("on", "off", "other")
    }


async def switch_buttons(hash, enable):
    """Returns an error text or None"""
    states = await instances(hash)
    if enable and not {"on", "off"} & set(states.values()):
        return "The attribute redirectTo of FHEMWEB is already used"
    for name, state in states.items():
        if enable and state == "off":
            error = await fhem.CommandAttr(hash, f"{name} redirectTo {REDIRECT}")
        elif not enable and state == "on":
            error = await fhem.CommandDeleteAttr(hash, f"{name} redirectTo")
        else:
            continue
        if error:
            return error
    return None


async def remove(hash):
    """The user deleted the overview"""
    await switch_buttons(hash, False)
    key = fhem.perlString(FWEXT_KEY)
    await fhem.sendCommandHash(hash, FWEXT_REMOVE % {"key": key})


class Overview:
    """The integrations to choose from"""

    def __init__(self, module, hubs):
        self.module = module
        self.hubs = hubs
        self._answers = page_answers.PageAnswers(module)

    async def define(self):
        module = self.module
        await module.set_attr_config(
            {
                "language": {
                    "default": "",
                    "options": ",DE,EN",
                    "help": "Language of the page, default from attr global language.",
                }
            }
        )
        await module.set_set_config(
            {
                "add": {
                    "args": ["integration"],
                    "options": ",".join(sorted(installer.catalog())),
                    "help": "Creates the device of an integration.",
                },
                "my_button": {
                    "args": ["state"],
                    "options": "on,off",
                    "help": "Accepts the 'Add integration to my Home Assistant'"
                    " buttons of web pages (attribute redirectTo of FHEMWEB).",
                },
            }
        )
        await module.set_get_config(
            {
                "status": {"help": "The integrations as JSON."},
                "page": {"help": "The page (used by FHEMWEB)."},
            }
        )
        await module.set_icon("it_server")
        key = fhem.perlString(FWEXT_KEY)
        await fhem.sendCommandHash(module.hash, FWEXT_CODE % {"key": key})
        await fhem.readingsSingleUpdateIfChanged(module.hash, "state", "ready", 1)
        return None

    async def undefine(self):
        """nothing runs here"""

    def page(self):
        return page_html(
            self.module.hash["NAME"], "fhempyHaOverview", "ha_integration.js"
        )

    async def status(self):
        return await self._answers.get("status", self._status)

    async def _status(self):
        hash = self.module.hash
        return dumps(
            {
                "lang": await page_language(
                    hash, getattr(self.module, "_attr_language", "")
                ),
                "integrations": [
                    {
                        "domain": domain,
                        "title": info["title"],
                        "device": self._device(domain),
                        "state": self.hubs[domain].phase
                        if domain in self.hubs
                        else None,
                    }
                    for domain, info in installer.catalog().items()
                ],
                "web": await instances(hash),
            }
        )

    def _device(self, domain):
        hub = self.hubs.get(domain)
        return hub.name if hub and hub.defined else None

    async def add(self, domain):
        """Returns an error text or None"""
        if domain not in installer.catalog():
            return f"{domain} is not supported"
        if domain in self.hubs:
            return None
        hash = self.module.hash
        base = name = "ha_" + re.sub(r"\W", "_", domain)
        number = 2
        while await fhem.InternalVal(name, "NAME", "") not in ("", None):
            name = f"{base}_{number}"
            number += 1
        error = await fhem.CommandDefine(hash, f"{name} fhempy ha_integration {domain}")
        if error:
            return error
        title = installer.catalog()[domain]["title"]
        await fhem.CommandAttr(hash, f"{name} alias {title}")
        room = await fhem.AttrVal(hash["NAME"], "room", "")
        if room:
            await fhem.CommandAttr(hash, f"{name} room {room}")
        return None

    async def my_button(self, state):
        return await switch_buttons(self.module.hash, state == "on")
