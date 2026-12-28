import asyncio
import pathlib
import re

import pytest

from fhempy.lib import fhem
from fhempy.lib.core import catalog
from tests.utils import catalog_fake

DEVICES = {
    "lamp": {"TYPE": "dummy", "alias": "Lamp", "sets": "on off"},
    "door": {"TYPE": "dummy", "room": "Hall", "readings": {"state": "closed"}},
    "plug": {"TYPE": "fhempy", "FHEMPYTYPE": "tuya", "sets": "on off"},
}


class Fake:
    def __init__(self):
        self.devices = {k: dict(v) for k, v in DEVICES.items()}
        self.commands = []

    async def send(self, hash, cmd):
        self.commands.append(cmd)
        await asyncio.sleep(0.01)
        return catalog_fake.answer(cmd, self.devices)


@pytest.mark.asyncio
async def test_one_read_for_all_modules_then_only_changes(mocker):
    fake = Fake()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    cat = catalog.get()
    # search, doif_editor and home_organizer ask at the same time
    results = await asyncio.gather(
        *(catalog.devices({"NAME": n}) for n in ("search", "rules", "rooms"))
    )
    # the names, then the devices
    assert len(fake.commands) == 2 and cat.full_reads == 1
    assert fake.commands[0] == catalog.NAMES_CMD
    assert all(r is results[0] for r in results)
    assert results[0]["lamp"]["attrs"]["alias"] == "Lamp"
    assert results[0]["door"]["readings"] == {"state": "closed"}

    # nothing changed: no read at all
    await catalog.devices({"NAME": "search"})
    assert len(fake.commands) == 2

    # attr of one device: only this device is read
    fake.devices["lamp"]["room"] = "Kitchen"
    await fhem.dispatch_event("global", "ATTR lamp room Kitchen")
    devices = await catalog.devices({"NAME": "rules"})
    assert devices["lamp"]["attrs"]["room"] == "Kitchen"
    assert "foreach my $d ('lamp')" in fake.commands[-1]
    assert cat.full_reads == 1 and cat.partial_reads == 1

    # deleted and renamed devices
    del fake.devices["door"]
    fake.devices["socket"] = fake.devices.pop("plug")
    await fhem.dispatch_event("global", "DELETED door")
    await fhem.dispatch_event("global", "RENAMED plug socket")
    devices = await catalog.devices({"NAME": "rules"})
    assert sorted(devices) == ["lamp", "socket"]
    assert "foreach my $d ('socket')" in fake.commands[-1]

    # too old: everything again
    devices = await catalog.devices({"NAME": "rules"}, max_age=0)
    assert cat.full_reads == 2


@pytest.mark.asyncio
async def test_no_json_is_read_again(mocker):
    answers = ["Exception: busy"]

    async def send(hash, cmd):
        return answers.pop(0) if answers else catalog_fake.answer(cmd, DEVICES)

    mocker.patch.object(fhem, "sendCommandHash", send)
    assert await catalog.devices({"NAME": "x"}) == {}
    assert sorted(await catalog.devices({"NAME": "x"})) == ["door", "lamp", "plug"]


@pytest.mark.asyncio
async def test_other_fhem_connection_reads_everything(mocker):
    fake = Fake()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    await catalog.devices({"NAME": "x"})
    mocker.patch.object(fhem, "wsconnection", object())
    await catalog.devices({"NAME": "x"})
    assert len(fake.commands) == 4 and fake.commands[-2] == catalog.NAMES_CMD


@pytest.mark.asyncio
async def test_all_devices_are_read_in_parts(mocker):
    """FHEM evaluates a command in one go: all devices at once blocked it for
    seconds on a Raspberry Pi and gave a huge answer"""
    fake = Fake()
    fake.devices = {f"dev{i:03d}": {"TYPE": "dummy"} for i in range(70)}
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "wsconnection", object())
    devices = await catalog.devices({"NAME": "x"})
    assert len(devices) == 70
    assert fake.commands[0] == catalog.NAMES_CMD
    parts = fake.commands[1:]
    assert len(parts) == 3
    assert [len(re.findall(r"'dev\d", cmd)) for cmd in parts] == [30, 30, 10]


@pytest.mark.asyncio
async def test_failed_part_reads_everything_again(mocker):
    fake = Fake()
    mocker.patch.object(fhem, "sendCommandHash", fake.send)
    mocker.patch.object(fhem, "wsconnection", object())
    answers = [None, "Exception: busy"]

    async def send(hash, cmd):
        if answers and answers.pop(0) is not None:
            return "Exception: busy"
        return await fake.send(hash, cmd)

    mocker.patch.object(fhem, "sendCommandHash", send)
    assert await catalog.devices({"NAME": "x"}) == {}
    assert sorted(await catalog.devices({"NAME": "x"})) == ["door", "lamp", "plug"]


def test_filelog_is_not_asked_for_its_commands():
    """each FileLog looks through all devices for its list of set commands"""
    commands = "absorb addRegexpPart clear:noArg removeRegexpPart reopen:noArg"
    assert commands in catalog.SETS
    assert catalog.SETS in catalog.perl(["log"])
    # Fresh UI reads the lists on its own, with the same rule
    root = pathlib.Path(__file__).resolve().parents[5]
    page = (root / "www" / "fhempy" / "fresh_ui.js").read_text(encoding="utf-8")
    assert commands in page
