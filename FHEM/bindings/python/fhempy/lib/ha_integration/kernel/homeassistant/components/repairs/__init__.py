"""Repair dialogs of Home Assistant."""

from homeassistant import data_entry_flow

RepairsFlowResult = data_entry_flow.FlowResult


class RepairsFlow(data_entry_flow.FlowHandler):
    """Base class of repair dialogs."""

    issue_id = ""
    data = None


class ConfirmRepairFlow(RepairsFlow):
    """Repair dialog which only asks for a confirmation."""

    async def async_step_init(self, user_input=None):
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data={})
        return self.async_show_form(step_id="confirm")


async def async_setup(hass, config):
    return True
