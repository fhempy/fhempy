"""Jinja templates belong to Home Assistant's automations.

FHEM automates itself, so only texts without a template are supported: they are
returned as they are. This keeps Jinja and the template functions out.
"""

from homeassistant.exceptions import TemplateError

_MARKERS = ("{{", "{%", "{#")


class ResultWrapper:
    """Marks a rendered result, never created here."""


def async_setup(hass):
    return True


def is_template_string(maybe_template):
    return any(marker in maybe_template for marker in _MARKERS)


def is_complex(value):
    if isinstance(value, Template):
        return True
    if isinstance(value, list):
        return any(is_complex(val) for val in value)
    if isinstance(value, dict):
        return any(is_complex(val) for val in value.values())
    return False


def render_complex(value, variables=None, limited=False, parse_result=True):
    if isinstance(value, list):
        return [render_complex(item, variables, limited) for item in value]
    if isinstance(value, dict):
        return {
            render_complex(key, variables, limited): render_complex(
                item, variables, limited
            )
            for key, item in value.items()
        }
    if isinstance(value, Template):
        return value.async_render(variables)
    return value


def result_as_boolean(template_result):
    if isinstance(template_result, str):
        return template_result.strip().lower() in ("1", "true", "yes", "on", "enable")
    return bool(template_result)


class Template:
    """Text which may be a template."""

    def __init__(self, template, hass=None):
        if not isinstance(template, str):
            raise TypeError("Expected template to be a string")
        self.template = template.strip()
        self.hass = hass
        self.is_static = not is_template_string(self.template)

    def ensure_valid(self):
        if not self.is_static:
            raise TemplateError(ValueError("fhempy doesn't support templates"))

    def render(self, variables=None, parse_result=True, limited=False, **kwargs):
        return self.async_render(variables)

    def async_render(
        self, variables=None, parse_result=True, limited=False, **kwargs
    ):
        self.ensure_valid()
        return self.template

    def __eq__(self, other):
        return type(other) is type(self) and self.template == other.template

    def __hash__(self):
        return hash(self.template)

    def __repr__(self):
        return f"Template<template=({self.template})>"
