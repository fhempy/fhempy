"""OpenWrt's configuration (UCI): reads the output of ``uci -X show`` and
builds the input of ``uci batch``. fhempy only touches sections whose names
start with its own prefixes (fhvpn, fhwg<n>, fhhs), everything else on the
router stays as it is."""

import re
import shlex

SECTION_NAME = re.compile(r"^[A-Za-z0-9_]{1,40}$")
OPTION_NAME = re.compile(r"^[A-Za-z0-9_]{1,40}$")
CONFIG_NAME = re.compile(r"^[a-z][a-z0-9_-]{0,30}$")
TYPE_NAME = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


class UciError(ValueError):
    pass


def parse_show(text):
    """{config: {section: {".type": type, option: value or [values]}}} of
    the output of uci -X show (named sections, anonymous ones as cfgXXXX)"""
    result = {}
    for line in text.splitlines():
        if "=" not in line:
            continue
        path, raw = line.split("=", 1)
        parts = path.split(".")
        try:
            values = shlex.split(raw)
        except ValueError:
            continue
        if len(parts) == 2:
            config, section = parts
            result.setdefault(config, {}).setdefault(section, {})[".type"] = (
                values[0] if values else ""
            )
        elif len(parts) == 3:
            config, section, option = parts
            entry = result.setdefault(config, {}).setdefault(section, {})
            # uci show quotes every value, a list has several quoted values
            # (a list with one value looks like an option, see as_list)
            entry[option] = values[0] if len(values) == 1 else values
    return result


def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def quote(value):
    """value for uci batch: single quotes, ' as '\\''"""
    text = str(value)
    if "\n" in text or "\r" in text or "\0" in text:
        raise UciError("line breaks are not possible in a setting")
    return "'" + text.replace("'", "'\\''") + "'"


def check_name(config, section, option=None):
    if not CONFIG_NAME.match(config) or not SECTION_NAME.match(section):
        raise UciError(f"invalid UCI name {config}.{section}")
    if option is not None and not OPTION_NAME.match(option):
        raise UciError(f"invalid UCI option {option}")


class Batch:
    """lines for uci batch"""

    def __init__(self):
        self.lines = []

    def section(self, config, name, kind, /, **options):
        """(re)creates a named section with exactly these options"""
        check_name(config, name)
        if not TYPE_NAME.match(kind):
            raise UciError(f"invalid UCI section type {kind}")
        self.lines.append(f"set {config}.{name}={kind}")
        for option, value in options.items():
            self.option(config, name, option, value)
        return self

    def option(self, config, name, option, value):
        check_name(config, name, option)
        if value is None:
            return self
        if isinstance(value, (list, tuple)):
            self.lines.append(f"delete {config}.{name}.{option}")
            for item in value:
                self.lines.append(f"add_list {config}.{name}.{option}={quote(item)}")
        else:
            if isinstance(value, bool):
                value = "1" if value else "0"
            self.lines.append(f"set {config}.{name}.{option}={quote(value)}")
        return self

    def delete(self, config, name, option=None):
        check_name(config, name, option)
        target = f"{config}.{name}" + (f".{option}" if option else "")
        self.lines.append(f"delete {target}")
        return self

    def reorder(self, config, name, position):
        """moves a section to this index among all sections of the config
        (uci takes the section out first, then inserts it there)"""
        check_name(config, name)
        self.lines.append(f"reorder {config}.{name}={int(position)}")
        return self

    def delete_prefix(self, state, config, prefix):
        """deletes every section named prefix or prefix_*"""
        for name in sorted(state.get(config, {})):
            if name == prefix or name.startswith(prefix + "_"):
                self.delete(config, name)
        return self

    def text(self):
        return "\n".join(self.lines) + "\n"

    def __bool__(self):
        return bool(self.lines)


def owned(state, config, prefix):
    """sections of fhempy with this prefix"""
    return {
        name: section
        for name, section in state.get(config, {}).items()
        if name == prefix or name.startswith(prefix + "_")
    }


def sections_of_type(state, config, kind):
    return {
        name: section
        for name, section in state.get(config, {}).items()
        if section.get(".type") == kind
    }
