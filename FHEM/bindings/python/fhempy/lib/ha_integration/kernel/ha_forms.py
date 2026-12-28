"""Setup dialogs (config flows) of integrations as plain JSON for the browser."""

import json
import os
import re

import probatio
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv

SECRET_NAMES = re.compile(r"password|passwd|token|secret|api_key|(?:^pin$)")
# selectors a browser input can stand in for
TEXT_SELECTORS = ("text", "template", "date", "time", "datetime", "icon", "object")


class Texts:
    """Translations of an integration, English where a text is missing."""

    def __init__(self, component_dir, language):
        self._data = [
            self._load(component_dir, lang) for lang in dict.fromkeys((language, "en"))
        ]

    @staticmethod
    def _load(component_dir, language):
        path = os.path.join(component_dir, "translations", f"{language}.json")
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def get(self, *path, placeholders=None, default=""):
        for data in self._data:
            for key in path:
                data = data.get(key) if isinstance(data, dict) else None
            if isinstance(data, str) and data:
                return self._fill(data, placeholders)
        return default

    @staticmethod
    def _fill(text, placeholders):
        for key, value in (placeholders or {}).items():
            text = text.replace("{" + key + "}", str(value))
        return text.replace("Home Assistant", "FHEM")


def _options(texts, options, translation_key=None):
    """[value, label] pairs"""
    if isinstance(options, dict):
        options = list(options.items())
    result = []
    for option in options:
        if isinstance(option, dict):
            value, label = option["value"], option.get("label") or option["value"]
        elif isinstance(option, (list, tuple)):
            value, label = option[0], option[-1]
        else:
            value = label = option
        if translation_key:
            label = texts.get(
                "selector", translation_key, "options", str(value), default=label
            )
        result.append([value, str(label)])
    return result


def _from_selector(texts, kind, config):
    config = config or {}
    if kind == "select":
        return {
            "type": "select",
            "options": _options(
                texts, config.get("options", []), config.get("translation_key")
            ),
            "multiple": bool(config.get("multiple")),
            "custom": bool(config.get("custom_value")),
        }
    if kind == "country":
        from homeassistant.generated.countries import COUNTRIES

        countries = config.get("countries") or sorted(COUNTRIES)
        # the page shows the names of the codes
        return {
            "type": "select",
            "options": _options(texts, countries),
            "countries": True,
        }
    if kind == "number":
        return {
            "type": "number",
            **{key: config[key] for key in ("min", "max", "step") if key in config},
        }
    if kind == "boolean":
        return {"type": "boolean"}
    if kind in TEXT_SELECTORS:
        if config.get("type") == "password":
            return {"type": "password"}
        return {"type": "text", "multiline": bool(config.get("multiline"))}
    return {"type": "unsupported", "selector": kind}


def _from_type(texts, item):
    kind = item.get("type")
    if kind in ("select", "multi_select"):
        return {
            "type": "select",
            "options": _options(texts, item.get("options", [])),
            "multiple": kind == "multi_select",
        }
    if kind == "boolean":
        return {"type": "boolean"}
    if kind in ("integer", "float"):
        bounds = {"valueMin": "min", "valueMax": "max"}
        return {
            "type": "number",
            "step": 1 if kind == "integer" else "any",
            **{new: item[old] for old, new in bounds.items() if old in item},
        }
    if kind == "constant":
        return {"type": "constant", "value": item.get("value")}
    return {"type": "text"}


def field(texts, item, step, section=None):
    """One input of the dialog"""
    name = item["name"]
    base = ("config", "step", step) + (("sections", section) if section else ())
    if item.get("type") == "expandable":
        return {
            "name": name,
            "type": "section",
            "label": texts.get(*base, "sections", name, "name", default=name),
            "expanded": bool(item.get("expanded")),
            "fields": [field(texts, sub, step, name) for sub in item["schema"]],
        }
    if "selector" in item:
        ((kind, config),) = item["selector"].items()
        result = _from_selector(texts, kind, config)
    else:
        result = _from_type(texts, item)
    if result["type"] == "text" and SECRET_NAMES.search(name.lower()):
        result["type"] = "password"
    label = name.replace("_", " ").capitalize()
    result.update(
        name=name,
        required=bool(item.get("required")),
        label=texts.get(*base, "data", name, default=label),
        help=texts.get(*base, "data_description", name),
    )
    suggested = (item.get("description") or {}).get("suggested_value")
    default = suggested if suggested is not None else item.get("default")
    if default is not None:
        result["default"] = default
    return result


def _description(texts, key, step, placeholders):
    return texts.get(key, "step", step, "description", placeholders=placeholders)


class _OptionTexts:
    """The texts of an options dialog are below "options" instead of "config"."""

    def __init__(self, texts):
        self._texts = texts

    def get(self, *path, **kwargs):
        if path[0] == "config":
            path = ("options", *path[1:])
        return self._texts.get(*path, **kwargs)


def dialog(result, texts, options=False, schema_errors=None):
    """FlowResult -> JSON for the browser"""
    if options:
        texts = _OptionTexts(texts)
    kind = result["type"]
    step = result.get("step_id") or ""
    placeholders = result.get("description_placeholders") or {}
    answer = {"type": str(kind), "flow_id": result.get("flow_id"), "step": step}
    if step:
        answer["title"] = texts.get(
            "config", "step", step, "title", placeholders=placeholders
        )
        answer["description"] = _description(texts, "config", step, placeholders)
    if kind is FlowResultType.FORM:
        schema = result.get("data_schema")
        items = (
            []
            if schema is None
            else probatio.to_field_list(schema, custom_serializer=cv.custom_serializer)
        )
        answer["fields"] = [field(texts, item, step) for item in items]
        answer["errors"] = {
            name: texts.get(
                "config", "error", str(error), placeholders=placeholders, default=error
            )
            for name, error in (result.get("errors") or {}).items()
        }
        answer["errors"].update(schema_errors or {})
        answer["last"] = result.get("last_step")
    elif kind is FlowResultType.MENU:
        menu = result["menu_options"]
        if not isinstance(menu, dict):
            menu = {
                key: texts.get("config", "step", step, "menu_options", key, default=key)
                for key in menu
            }
        answer["menu"] = [[key, label] for key, label in menu.items()]
    elif kind is FlowResultType.SHOW_PROGRESS:
        answer["description"] = texts.get(
            "config",
            "progress",
            result.get("progress_action") or "",
            placeholders=placeholders,
            default=answer.get("description", ""),
        )
    elif kind is FlowResultType.EXTERNAL_STEP:
        answer["url"] = result.get("url")
    elif kind is FlowResultType.ABORT:
        reason = result["reason"]
        answer["reason"] = reason
        answer["description"] = texts.get(
            "config", "abort", reason, placeholders=placeholders, default=reason
        )
    elif kind is FlowResultType.CREATE_ENTRY:
        answer["title"] = result.get("title")
    return answer
