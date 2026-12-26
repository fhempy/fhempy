import pytest
import yaml

from fhempy.lib.pkg_installer import check_and_install_dependencies


async def write(conf_file):
    await check_and_install_dependencies("zigbee2mqtt")
    from fhempy.lib.zigbee2mqtt import zigbee2mqtt as z2m_module

    return z2m_module.write_default_config(str(conf_file))


@pytest.mark.asyncio
async def test_new_installation_gets_its_own_network_key(tmp_path):
    conf_file = tmp_path / "data" / "configuration.yaml"
    assert await write(conf_file)
    config = yaml.safe_load(conf_file.read_text())
    assert config["advanced"] == {
        "network_key": "GENERATE",
        "pan_id": "GENERATE",
        "ext_pan_id": "GENERATE",
    }
    # autodiscovery finds the devices
    assert config["homeassistant"] == {"enabled": True}
    assert config["frontend"] == {"enabled": True, "port": 8080}


@pytest.mark.asyncio
async def test_existing_configuration_is_kept(tmp_path):
    conf_file = tmp_path / "configuration.yaml"
    conf_file.write_text("mine: true\n")
    assert not await write(conf_file)
    assert conf_file.read_text() == "mine: true\n"


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["database.db", "coordinator_backup.json"])
async def test_paired_devices_keep_their_network(tmp_path, name):
    """only the configuration is lost: a new key would lock the devices out"""
    (tmp_path / name).write_text("{}")
    conf_file = tmp_path / "configuration.yaml"
    assert await write(conf_file)
    assert "advanced" not in yaml.safe_load(conf_file.read_text())
