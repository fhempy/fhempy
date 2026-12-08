import asyncio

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
    assert len(fake.commands) == 1 and cat.full_reads == 1
    assert all(r is results[0] for r in results)
    assert results[0]["lamp"]["attrs"]["alias"] == "Lamp"
    assert results[0]["door"]["readings"] == {"state": "closed"}

    # nothing changed: no read at all
    await catalog.devices({"NAME": "search"})
    assert len(fake.commands) == 1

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
    assert len(fake.commands) == 2 and "(keys %defs)" in fake.commands[-1]
