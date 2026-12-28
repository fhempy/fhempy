import pytest

from fhempy.lib.pkg_installer import check_and_install_dependencies


@pytest.mark.asyncio
async def test_energy_readings():
    await check_and_install_dependencies("alphaesscloud")
    from fhempy.lib.alphaesscloud.alphaesscloud import alphaesscloud

    data = {"ppv": 1500.4, "pload": 400, "pgrid": -900, "soc": 80.0, "pbat": -200}
    assert alphaesscloud.energy_readings(data) == {
        "pv_power": 1500,
        "load_power": 400,
        "grid_power": -900,
        "battery_soc": 80,
    }
    assert alphaesscloud.energy_readings({"ppv": None}) == {}
