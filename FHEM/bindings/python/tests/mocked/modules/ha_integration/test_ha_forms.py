"""Setup dialogs of the kernel (kernel/ha_forms.py), without Home Assistant"""

import importlib.util
import pathlib
import sys
import types
from types import SimpleNamespace

import pytest

from fhempy.lib import ha_integration

KERNEL = pathlib.Path(ha_integration.__file__).parent / "kernel"


def entity(entity_id, name, **attributes):
    domain = entity_id.split(".")[0]
    return SimpleNamespace(
        entity_id=entity_id, name=name, domain=domain, attributes=attributes
    )


@pytest.fixture
def forms(monkeypatch):
    """The parts of Home Assistant ha_forms.py uses are not installed here"""

    def module(name, **content):
        stub = types.ModuleType(name)
        stub.__dict__.update(content)
        monkeypatch.setitem(sys.modules, name, stub)

    kinds = SimpleNamespace(
        FORM="form",
        MENU="menu",
        SHOW_PROGRESS="progress",
        EXTERNAL_STEP="external",
        ABORT="abort",
        CREATE_ENTRY="create_entry",
    )
    module("probatio", to_field_list=lambda schema, custom_serializer: schema)
    module("homeassistant")
    module("homeassistant.data_entry_flow", FlowResultType=kinds)
    module(
        "homeassistant.helpers",
        config_validation=SimpleNamespace(custom_serializer=None),
        entity_registry=None,
    )
    module("homeassistant.generated")
    module("homeassistant.generated.languages", LANGUAGES={"en", "de"})
    spec = importlib.util.spec_from_file_location("ha_forms", KERNEL / "ha_forms.py")
    ha_forms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ha_forms)
    return ha_forms


@pytest.fixture
def hass():
    states = [
        entity("zone.home", "Home"),
        entity("sensor.power", "Power", device_class="power"),
        entity("sensor.angle", "Angle"),
    ]
    entries = [SimpleNamespace(entry_id="1", title="Account")]
    return SimpleNamespace(
        config=SimpleNamespace(latitude=48.5, longitude=16.5),
        states=SimpleNamespace(async_all=lambda: states),
        config_entries=SimpleNamespace(async_entries=lambda domain: entries),
    )


def field(forms, hass, kind, config=None, **item):
    schema = [{"name": "x", "selector": {kind: config}, **item}]
    result = {"type": "form", "flow_id": "1", "step_id": "user", "data_schema": schema}
    texts = forms.Texts("missing", "en")
    return forms.dialog(result, texts, hass)["fields"][0]


def test_location_starts_with_the_house(forms, hass):
    result = field(forms, hass, "location", {"radius": True}, required=True)
    assert (result["type"], result["radius"]) == ("location", True)
    assert result["default"] == {"latitude": 48.5, "longitude": 16.5}
    # nothing is filled in if it isn't needed or FHEM doesn't know it
    assert "default" not in field(forms, hass, "location")
    hass.config = SimpleNamespace(latitude=0, longitude=0)
    assert "default" not in field(forms, hass, "location", required=True)


def test_languages(forms, hass):
    config = {"languages": ["pt_br", "de"]}
    result = field(forms, hass, "language", config, default="de")
    assert result["options"] == [["pt_br", "pt_br"], ["de", "de"]]
    assert (result["codes"], result["default"]) == ("language", "de")
    assert len(field(forms, hass, "language")["options"]) == 2


def test_entities_of_the_filter(forms, hass):
    def ids(config):
        return [o[0] for o in field(forms, hass, "entity", config)["options"]]

    assert ids({"domain": "zone"}) == ["zone.home"]
    assert ids({"domain": ["sensor"]}) == ["sensor.angle", "sensor.power"]
    assert ids({"filter": [{"device_class": "power"}]}) == ["sensor.power"]
    assert ids({"include_entities": ["sensor.angle"]}) == ["sensor.angle"]
    assert ids({"exclude_entities": ["sensor.angle", "zone.home"]}) == ["sensor.power"]


def test_other_selectors(forms, hass):
    assert field(forms, hass, "config_entry")["options"] == [["1", "Account"]]
    assert field(forms, hass, "duration", {"enable_day": True})["days"] is True
    assert field(forms, hass, "constant", {"value": 3})["value"] == 3
    assert field(forms, hass, "qr_code", {"data": "abc"})["data"] == "abc"
    text = field(forms, hass, "text", {"multiple": True})
    assert (text["type"], text["multiple"], text["multiline"]) == ("text", True, True)
    options = field(forms, hass, "select", {"options": ["b", "a"], "sort": True})
    assert options["options"] == [["a", "a"], ["b", "b"]]
    # the page says that the setup can't go on
    assert field(forms, hass, "media", required=True)["type"] == "unsupported"


def test_placeholders_in_all_texts(forms, hass):
    texts = {
        "title": "Set up {app}",
        "description": "For {app}",
        "data": {"x": "Language of {app}"},
        "data_description": {"x": "The {app} content"},
    }
    step = {"step": {"user": texts}, "error": {"bad": "{app} refused"}}
    source = forms.Texts("missing", "en")
    place = {"config_subentries": {"place": step}}
    source._data = [{"config": step, "options": step, **place}]
    result = {
        "type": "form",
        "flow_id": "1",
        "step_id": "user",
        "data_schema": [{"name": "x", "selector": {"text": None}}],
        "description_placeholders": {"app": "Cooking"},
        "errors": {"base": "bad"},
    }
    for base in (("config",), ("options",), ("config_subentries", "place")):
        dialog = forms.dialog(result, source, hass, base)
        assert dialog["title"] == "Set up Cooking"
        assert dialog["description"] == "For Cooking"
        assert dialog["errors"] == {"base": "Cooking refused"}
        (x,) = dialog["fields"]
        assert (x["label"], x["help"]) == ("Language of Cooking", "The Cooking content")
