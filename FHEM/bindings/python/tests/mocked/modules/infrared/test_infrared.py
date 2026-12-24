import asyncio
import json
import logging

import pytest
from tests.utils import mock_fhem

from fhempy.lib.core import esphome_discovery
from fhempy.lib.infrared import codes, discovery
from fhempy.lib.pkg_installer import check_and_install_dependencies

logger = logging.getLogger(__name__)

# a NEC code as an IR receiver reports it: timings vary a bit
NEC_RECEIVED = [9050, -4470]
for _bit in (
    codes._bits(0x04, 8)
    + codes._bits(0xFB, 8)
    + codes._bits(0x08, 8)
    + codes._bits(0xF7, 8)
):
    NEC_RECEIVED += [580, -(1670 if _bit else 540)]
NEC_RECEIVED += [590]


def test_nec_round_trip():
    timings = codes.nec_encode(0x04, 0x08)
    assert timings[:2] == [9000, -4500]
    assert len(timings) == 67
    assert codes.decode(timings) == {"protocol": "nec", "address": 4, "command": 8}
    assert codes.decode(NEC_RECEIVED) == {"protocol": "nec", "address": 4, "command": 8}
    # extended NEC: 16 bit address
    assert codes.decode(codes.nec_encode(0x1234, 0x56))["address"] == 0x1234


def test_samsung_and_sony():
    assert codes.decode(codes.samsung_encode(0x07, 0x02)) == {
        "protocol": "samsung",
        "address": 7,
        "command": 2,
    }
    sony = codes.sony_encode(1, 21)
    assert sum(abs(t) for t in sony) == codes.SONY_FRAME
    assert codes.decode(sony) == {
        "protocol": "sony",
        "address": 1,
        "command": 21,
        "bits": 12,
    }
    assert codes.decode(codes.sony_encode(0x1A, 0x3F, 15))["bits"] == 15
    with pytest.raises(codes.CodeError):
        codes.sony_encode(40, 1)


def test_pronto_and_raw():
    # NEC 0x04/0x08 as Pronto hex (38 kHz, 109 = 0x6D)
    period = 1_000_000 / round(1_000_000 / (0x6D * 0.241246))
    words = [round(abs(t) / period) for t in codes.nec_encode(4, 8)] + [1000]
    pronto = "0000 006D %04X 0000 " % (len(words) // 2) + " ".join(
        "%04X" % w for w in words
    )
    carrier, timings = codes.pronto_decode(pronto)
    assert 37500 < carrier < 38500
    assert codes.decode(timings) == {"protocol": "nec", "address": 4, "command": 8}
    assert codes.parse_raw("9000, -4500 560,-560") == [9000, -4500, 560, -560]
    assert codes.parse_raw([-100, 500, 200, -300]) == [700, -300]
    for wrong in ("0000 006D", "0100 006D 0001 0000 0001 0001", "abc"):
        with pytest.raises(codes.CodeError):
            codes.pronto_decode(wrong)
    with pytest.raises(codes.CodeError):
        codes.parse_raw("12")


def test_make_code_and_same():
    code = codes.make_code("nec", ["0x04", "0x08"])
    assert code["carrier"] == 38000 and codes.text_of(code) == "nec 0x04 0x08"
    assert codes.same(code, NEC_RECEIVED)
    assert not codes.same(codes.make_code("nec", ["4", "9"]), NEC_RECEIVED)
    sony = codes.make_code("sony", ["1", "21"])
    assert sony["repeat"] == 3 and sony["carrier"] == 40000
    raw = codes.make_code(
        "raw", ["3000,-1000,500,-500,500,-1500,500,-500,500,-1500,500"]
    )
    assert codes.text_of(raw) == "ir raw 11"
    assert codes.same(
        raw, [3100, -950, 520, -480, 490, -1550, 510, -500, 500, -1450, 480]
    )
    assert not codes.same(
        raw, [3100, -950, 520, -480, 490, -550, 510, -500, 500, -1450, 480]
    )
    rf = codes.make_code(
        "raw", ["350,-1050,1050,-350"], kind="rf", frequency=868_300_000
    )
    assert rf["kind"] == "rf" and rf["carrier"] == 868_300_000
    with pytest.raises(codes.CodeError):
        codes.make_code("rc6", ["1", "2"])


def test_discovery_yaml(tmp_path):
    (tmp_path / "secrets.yaml").write_text(
        "api_key: c2VjcmV0c2VjcmV0c2VjcmV0c2VjcmV0c2VjcmV0MTI=\n"
    )
    (tmp_path / "ir-wohnzimmer.yaml").write_text(
        "esphome:\n  name: ir-wohnzimmer\napi:\n  encryption:\n    key: !secret api_key\n"
        "infrared:\n  - platform: ir_rf_proxy\n    remote_transmitter_id: tx\n"
    )
    (tmp_path / "plug.yaml").write_text(
        'esphome:\n  name: plug\napi:\n  encryption:\n    key: "abc="\n'
    )
    (tmp_path / "ir2.yaml").write_text(
        "esphome:\n  name: ir-two\napi:\ninfrared:\n  - platform: ir_rf_proxy\n"
    )
    proxies = discovery.config_proxies(str(tmp_path))
    assert proxies["ir-wohnzimmer"] == "c2VjcmV0c2VjcmV0c2VjcmV0c2VjcmV0c2VjcmV0MTI="
    assert proxies["ir-two"] == "" and "ir2" in proxies
    assert "plug" not in proxies
    assert (
        esphome_discovery.yaml_key('api:\n  encryption:\n    key: "abc="\n') == "abc="
    )


async def session(cli):
    from fhempy.lib.core.esphome_api import Session

    entities, services = await cli.list_entities_services()
    return Session(cli, await cli.device_info(), entities, services)


class FakeCli:
    def __init__(self, receiver=True, rf=False):
        from aioesphomeapi.model import InfraredInfo, RadioFrequencyInfo

        self.sent = []
        self.receive = None
        self.infos = [
            InfraredInfo(key=1, name="IR transmitter", object_id="tx", capabilities=1),
        ]
        if receiver:
            self.infos.append(
                InfraredInfo(key=2, name="IR receiver", object_id="rx", capabilities=2)
            )
        if rf:
            self.infos.append(
                RadioFrequencyInfo(
                    key=3,
                    name="RF",
                    object_id="rf",
                    capabilities=3,
                    frequency_min=433_920_000,
                    frequency_max=433_920_000,
                )
            )

    async def device_info(self):
        from aioesphomeapi import DeviceInfo

        return DeviceInfo(
            name="ir-proxy", model="esp32dev", esphome_version="2026.11.2"
        )

    async def list_entities_services(self):
        return self.infos, []

    def subscribe_infrared_rf_receive(self, callback):
        self.receive = callback
        return lambda: None

    def infrared_rf_transmit_raw_timings(self, key, carrier, timings, repeat_count=1):
        self.sent.append(("ir", key, carrier, list(timings), repeat_count))

    def radio_frequency_transmit_raw_timings(
        self, key, frequency, timings, repeat_count=1
    ):
        self.sent.append(("rf", key, frequency, list(timings), repeat_count))

    async def disconnect(self):
        return


async def make_device(mocker, tmp_path, cli):
    monkey = pytest.MonkeyPatch()
    monkey.chdir(tmp_path)
    mock_fhem.mock_module(mocker)
    await check_and_install_dependencies("infrared")
    from fhempy.lib.infrared import infrared as module

    mocker.patch.object(module.infrared, "_start")
    mock_fhem.readings.pop("ir", None)
    dev = module.infrared(logger)
    hash = {"NAME": "ir", "FHEMPYTYPE": "infrared"}
    assert (
        await dev.Define(hash, ["ir", "fhempy", "infrared", "ir-proxy.local"], {})
        is None
    )
    dev._cli = cli
    await dev._on_connect(await session(cli))
    return dev, hash, monkey


@pytest.mark.asyncio
async def test_learn_send_and_receive(mocker, tmp_path):
    await check_and_install_dependencies("infrared")
    cli = FakeCli()
    dev, hash, monkey = await make_device(mocker, tmp_path, cli)
    readings = mock_fhem.readings["ir"]
    assert readings["state"] == "connected"
    assert readings["ir"] == "send,receive" and readings["rf"] == "none"

    assert await dev.Set(hash, ["ir", "learn", "tv_power"], {}) == ""
    assert readings["state"] == "learning tv_power"
    cli.receive(mocker.Mock(key=2, timings=NEC_RECEIVED))
    await asyncio.sleep(0.05)
    assert readings["state"] == "learned tv_power"
    assert readings["codes"] == 1
    # the code is a set command now
    assert "tv_power:noArg" in await dev.Set(hash, ["ir", "?"], {})
    assert await dev.Set(hash, ["ir", "tv_power"], {}) == ""
    kind, key, carrier, timings, repeat = cli.sent[-1]
    assert (kind, key, carrier, repeat) == ("ir", 1, 38000, 1)
    assert codes.decode(timings)["command"] == 8
    assert readings["state"] == "tv_power"

    # received again: recognized, e.g. to use an old remote in DOIF
    cli.receive(mocker.Mock(key=2, timings=NEC_RECEIVED))
    await asyncio.sleep(0.05)
    assert readings["received"] == "nec 0x04 0x08"
    assert readings["received_code"] == "tv_power"

    # add, send directly, rename, delete
    assert await dev.Set(hash, ["ir", "add", "mute", "samsung", "7", "15"], {}) == ""
    assert (
        await dev.Set(hash, ["ir", "add", "learn", "nec", "1", "2"], {})
    ).startswith("learn is a command")
    assert "nec <address> <command>" in (
        await dev.Set(hash, ["ir", "add", "x", "nec", "1"], {})
    )
    assert await dev.Set(hash, ["ir", "send_sony", "1", "21"], {}) == ""
    assert cli.sent[-1][2] == 40000 and cli.sent[-1][4] == 3
    assert await dev.Set(hash, ["ir", "send_raw", "9000,-4500,560"], {}) == ""
    assert await dev.Set(hash, ["ir", "rename", "mute", "tv_mute"], {}) == ""
    assert await dev.Set(hash, ["ir", "delete", "tv_mute"], {}) == ""
    stored = json.loads((tmp_path / ".fhempy" / "infrared" / "ir.json").read_text())
    assert list(stored["codes"]) == ["tv_power"]

    # stored codes are back after a restart
    await dev.Undefine(hash)
    dev2, hash2, _ = await make_device(mocker, tmp_path, FakeCli())
    assert "tv_power" in dev2._codes
    monkey.undo()


@pytest.mark.asyncio
async def test_without_receiver_and_rf(mocker, tmp_path):
    await check_and_install_dependencies("infrared")
    cli = FakeCli(receiver=False, rf=True)
    dev, hash, monkey = await make_device(mocker, tmp_path, cli)
    readings = mock_fhem.readings["ir"]
    assert readings["ir"] == "send" and readings["rf"] == "send,receive"
    assert "no receiver" not in await dev.Set(hash, ["ir", "learn", "x"], {})
    await dev.Set(hash, ["ir", "cancel"], {})
    assert (
        await dev.Set(
            hash, ["ir", "add", "socket_on", "rf", "raw", "350,-1050,1050,-350"], {}
        )
        == ""
    )
    assert await dev.Set(hash, ["ir", "socket_on"], {}) == ""
    assert cli.sent[-1][:3] == ("rf", 3, 433_920_000)
    cli.infos = cli.infos[:1]
    await dev._on_connect(await session(cli))
    assert "no receiver" in await dev.Set(hash, ["ir", "learn", "y"], {})
    assert await dev.Set(hash, ["ir", "socket_on"], {}) == (
        "the ESPHome device has no RF transmitter"
    )
    monkey.undo()


@pytest.mark.asyncio
async def test_discovery_search(mocker, tmp_path):
    mocker.patch.object(discovery, "_probed", {})
    mocker.patch.object(discovery, "config_proxies", return_value={"ir-built": "a2V5"})
    mocker.patch.object(
        discovery,
        "devices",
        mocker.AsyncMock(
            return_value=[
                {
                    "device": "ir-built",
                    "ip": "10.0.0.2",
                    "port": 6053,
                    "txt": {"mac": "aa"},
                },
                {
                    "device": "ir-open",
                    "ip": "10.0.0.3",
                    "port": 6053,
                    "txt": {"friendly_name": "IR Kitchen", "mac": "bb"},
                },
                {
                    "device": "plug",
                    "ip": "10.0.0.4",
                    "port": 6053,
                    "txt": {"mac": "cc"},
                },
                {
                    "device": "secret",
                    "ip": "10.0.0.5",
                    "port": 6053,
                    "txt": {"mac": "dd"},
                },
            ]
        ),
    )
    probe = mocker.patch.object(
        discovery,
        "has_ir_entities",
        mocker.AsyncMock(
            side_effect=lambda ip, port: {"10.0.0.3": True, "10.0.0.4": False}.get(ip)
        ),
    )
    found = []
    ctx = mocker.Mock(logger=logger, found=lambda **v: found.append(v))
    await discovery.search(ctx)
    assert [(f["host"], f["key"], f["title"]) for f in found] == [
        ("ir-built.local", "a2V5", "IR remote ir-built"),
        ("ir-open.local", "", "IR remote IR Kitchen"),
    ]
    # devices without IR aren't asked again every time, encrypted ones are
    await discovery.search(ctx)
    asked = [c.args[0] for c in probe.call_args_list]
    assert asked.count("10.0.0.4") == 1 and asked.count("10.0.0.5") == 2
