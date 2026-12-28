"""History, FHEM writes its own (DbLog, FileLog, timeline)."""

DOMAIN = "recorder"


class Recorder:
    """Runs what would read the database, see statistics.py."""

    def __init__(self, hass):
        self.hass = hass

    async def async_add_executor_job(self, target, *args):
        return await self.hass.async_add_executor_job(target, *args)


def get_instance(hass):
    return Recorder(hass)


async def async_setup(hass, config):
    return True
