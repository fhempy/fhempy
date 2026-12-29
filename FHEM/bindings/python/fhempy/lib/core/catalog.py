"""One list of all FHEM devices for all fhempy modules of this process.

search, doif_editor and home_organizer each read every FHEM device with its
set commands (getAllSets) on their own, after every change of any device
again. getAllSets of a fhempy device is a round trip to fhempy while FHEM
waits, so each of these scans blocked FHEM once per fhempy device.

The catalog reads all devices once and afterwards only the devices a global
event (DEFINED, MODIFIED, ATTR, ...) names. Callers get the same dict, it
must not be changed.

Global events only arrive while a fhempy device listens to "global" (search,
home_organizer, notifications, voice_assistant do). Without them max_age
limits how old the list is.
"""

import asyncio
import json
import logging
import time

from .. import fhem

logger = logging.getLogger(__name__)

ATTRS = (
    "alias",
    "room",
    "group",
    "genericDeviceType",
    "widgetOverride",
    "icon",
    "webCmd",
    "devStateIcon",
    "cmdIcon",
    "matterType",
    "disable",
)
# reading values are cut, the list is for overviews and pickers
VALUE_LENGTH = 80
CHANGES = ("DEFINED", "MODIFIED", "ATTR", "DELETEATTR")
DEFAULT_MAX_AGE = 300
# devices per FHEM command: FHEM evaluates a command in one go, all devices
# with their set/get lists took ~7s on a Raspberry Pi. Meanwhile FHEM
# answered no other command of fhempy, and the big answer could fill the
# socket buffer. Between the parts FHEM serves the other commands.
CHUNK_SIZE = 30
# Perl code for the set commands of the device $d with the hash $h. FileLog looks
# through all devices for the choices of "absorb", each time it is asked: with
# many FileLogs this took longer than all other devices together. The commands
# are always the same, so it isn't asked (same code in www/fhempy/fresh_ui.js).
SETS = (
    "($h->{TYPE} ne 'FileLog' ? (getAllSets($d) // '')"
    " : ($h->{REGEXP} // '') =~ /^(?:fakelog|\\Q$d\\E)$/ ? 'clear:noArg'"
    " : 'absorb addRegexpPart clear:noArg removeRegexpPart reopen:noArg')"
)
# Perl code which returns the names of all devices for the catalog
NAMES_CMD = (
    "my $catalog_names = 1;; to_json([grep { my $h = $defs{$_};; "
    "$h && !$h->{TEMPORARY} && !defined($h->{SNIPPET}) } sort keys %defs])"
)


def perl(names=None):
    """Perl code which returns the catalog entries of names (all: None)"""
    if names is None:
        selection = "(keys %defs)"
    else:
        selection = "(" + ",".join(fhem.perlString(n) for n in names) + ")"
    attrs = ",".join(fhem.perlString(a) for a in ATTRS)
    return (
        "my %r; my @a = (" + attrs + ");"
        " foreach my $d " + selection + " { my $h = $defs{$d};"
        " next if (!$h || $h->{TEMPORARY} || defined($h->{SNIPPET}));"
        " my %rd; foreach my $k (keys %{$h->{READINGS} // {}}) {"
        " next if ($k =~ /^\\./);"
        f" $rd{{$k}} = substr($h->{{READINGS}}{{$k}}{{VAL}} // '', 0, {VALUE_LENGTH}) }}"
        " $r{$d} = {NAME => $d, TYPE => $h->{TYPE},"
        " FHEMPYTYPE => ($h->{FHEMPYTYPE} // ''), STATE => ($h->{STATE} // ''),"
        " IODev => (ref($h->{IODev}) eq 'HASH' ? ($h->{IODev}{NAME} // '') : ''),"
        " readings => \\%rd,"
        " sets => " + SETS + ", gets => (getAllGets($d) // ''),"
        " attrlist => (getAllAttr($d) // ''),"
        " attrs => { map { $_ => AttrVal($d, $_, '') } @a } } }"
        " to_json(\\%r)"
    )


class Catalog:
    def __init__(self):
        self._devices = None
        self._time = 0.0
        self._dirty = set()
        self._connection = None
        self._task = None
        # number of reads of all devices / of single devices (tests, log)
        self.full_reads = 0
        self.partial_reads = 0

    def reset(self):
        self._devices = None
        self._dirty.clear()
        self.full_reads = 0
        self.partial_reads = 0

    def invalidate(self, names=None):
        """read these devices (all: None) again next time, for modules which
        changed them themselves"""
        if names is None:
            self.reset()
        else:
            self._dirty.update(names)

    def handle_global(self, device, reading, value):
        words = str(value).split(" ")
        if len(words) < 2 or self._devices is None:
            return
        if words[0] in CHANGES:
            self._dirty.add(words[1])
        elif words[0] == "DELETED":
            self._devices.pop(words[1], None)
            self._dirty.discard(words[1])
        elif words[0] == "RENAMED" and len(words) > 2:
            self._devices.pop(words[1], None)
            self._dirty.discard(words[1])
            self._dirty.add(words[2])

    async def devices(self, hash, max_age=DEFAULT_MAX_AGE):
        """{name: {NAME, TYPE, FHEMPYTYPE, STATE, IODev, readings, sets, gets,
        attrlist, attrs}} of all devices; {} if FHEM didn't answer"""
        if fhem.wsconnection is not self._connection:
            # another FHEM connection, everything might have changed
            self._connection = fhem.wsconnection
            self.reset()
        while True:
            task = self._task
            if task is None or task.done():
                break
            # one read at a time, the others wait for it
            await asyncio.shield(task)
        if self._devices is None or time.monotonic() - self._time > max_age:
            self._task = asyncio.create_task(self._read(hash, None))
        elif self._dirty:
            names, self._dirty = sorted(self._dirty), set()
            self._task = asyncio.create_task(self._read(hash, names))
        else:
            return self._devices
        await asyncio.shield(self._task)
        return self._devices if self._devices is not None else {}

    async def _read(self, hash, names):
        if names is None:
            self._dirty.clear()
        started = time.monotonic()
        found = await self._read_devices(hash, names)
        if found is None:
            if names is not None:
                self._dirty.update(names)
            return
        if names is None:
            self.full_reads += 1
            self._devices = found
            self._time = started
            return
        self.partial_reads += 1
        if self._devices is None:
            return
        for name in names:
            if name in found:
                self._devices[name] = found[name]
            else:
                self._devices.pop(name, None)

    async def _read_devices(self, hash, names):
        """{name: entry} of the devices (all: None) in parts of CHUNK_SIZE,
        None if FHEM didn't answer"""
        if names is None:
            names = _answer(await fhem.sendCommandHash(hash, NAMES_CMD), list)
            if names is None:
                return None
        found = {}
        # devices of a type mostly have the same commands and attributes, their
        # texts are several kB per device: one copy for all
        texts = {}
        for start in range(0, len(names), CHUNK_SIZE):
            part = _answer(
                await fhem.sendCommandHash(
                    hash, perl(names[start : start + CHUNK_SIZE])
                ),
                dict,
            )
            if part is None:
                return None
            for entry in part.values():
                for key in ("sets", "gets", "attrlist"):
                    text = entry.get(key)
                    if isinstance(text, str):
                        entry[key] = texts.setdefault(text, text)
            found.update(part)
        return found


def _answer(answer, kind):
    try:
        value = json.loads(answer)
    except (TypeError, ValueError):
        logger.error(f"Unexpected answer of FHEM: {str(answer)[:300]}")
        return None
    return value if isinstance(value, kind) else None


_catalog = Catalog()
fhem.register_event_listener("global", _catalog.handle_global)


def get():
    return _catalog


async def devices(hash, max_age=DEFAULT_MAX_AGE):
    return await _catalog.devices(hash, max_age)
