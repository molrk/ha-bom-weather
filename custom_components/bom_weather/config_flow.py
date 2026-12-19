"""Config flow for BOM Weather."""

from ftplib import all_errors

from homeassistant.config_entries import ConfigFlow

from .bom import BomClient, NotInAustralia


class BomWeatherConfigFlow(ConfigFlow, domain="bom_weather"):
    """Confirm, then use the Home Assistant home location."""

    async def async_step_user(self, user_input=None):
        """Check that the home location has a forecast."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        home = (self.hass.config.latitude, self.hass.config.longitude)
        try:
            await self.hass.async_add_executor_job(BomClient().fetch, home)
        except NotInAustralia:
            return self.async_abort(reason="not_in_australia")
        except all_errors:
            return self.async_abort(reason="cannot_connect")
        return self.async_create_entry(title="BOM Weather", data={})
