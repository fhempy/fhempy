"""Download of diagnostics, only the helper to hide secrets exists."""

REDACTED = "**REDACTED**"


def async_redact_data(data, to_redact):
    if hasattr(data, "as_dict"):
        data = data.as_dict()
    if isinstance(data, list):
        return [async_redact_data(value, to_redact) for value in data]
    if not hasattr(data, "items"):
        return data
    return {
        key: (
            REDACTED
            if key in to_redact and value not in (None, "")
            else async_redact_data(value, to_redact)
        )
        for key, value in data.items()
    }


async def async_setup(hass, config):
    return True
