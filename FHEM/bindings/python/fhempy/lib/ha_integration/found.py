"""Connects autodiscovery with the integrations: it finds their devices, the
integration sets them up."""

# integration -> its FHEM device (Hub)
hubs = {}
# integration -> {id: {"title": ..., "source": "zeroconf", "data": ...}}: devices the
# user chose in autodiscovery, until they are set up
chosen = {}


def is_known(reason):
    """The integration refused a found device because it has it already. Something
    like already_in_progress only says that a dialog for it is open."""
    reason = reason or ""
    return reason != "already_in_progress" and (
        "already" in reason or reason == "single_instance_allowed"
    )


def choose(domain, number, title, source, data):
    chosen.setdefault(domain, {})[number] = {
        "title": title,
        "source": source,
        "data": data,
    }


def done(domain, number):
    chosen.get(domain, {}).pop(number, None)
