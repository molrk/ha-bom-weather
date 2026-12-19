"""Rain radar image for BOM Weather."""

from datetime import timedelta
from ftplib import all_errors
import logging

from homeassistant.components.image import ImageEntity
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from . import device_info
from .radar import NoRadar, RadarClient

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    """Add the radar image."""
    client = RadarClient()

    async def update():
        home = (hass.config.latitude, hass.config.longitude)
        try:
            return await hass.async_add_executor_job(client.fetch, home)
        except NoRadar as err:
            raise UpdateFailed("No radar near the home location has recent images") from err
        except all_errors as err:
            raise UpdateFailed(f"Could not read the BOM radar feed: {err}") from err

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name="BOM radar",
        update_method=update,
        update_interval=timedelta(minutes=5),
    )
    async_add_entities([BomRadar(hass, entry, coordinator)])
    # The first loop is over a dozen downloads, so don't hold up startup for it.
    entry.async_create_background_task(hass, coordinator.async_refresh(), "BOM radar")


class BomRadar(CoordinatorEntity, ImageEntity):
    """The last hour of rain from the closest radar."""

    _attr_attribution = "Radar images from the Australian Bureau of Meteorology"
    _attr_content_type = "image/gif"
    _attr_has_entity_name = True
    _attr_name = "Radar"

    def __init__(self, hass, entry, coordinator):
        """Set up the image."""
        CoordinatorEntity.__init__(self, coordinator)
        ImageEntity.__init__(self, hass)
        self._attr_unique_id = f"{entry.entry_id}_radar"
        self._attr_device_info = device_info(entry)

    @property
    def image_last_updated(self):
        """Return when the newest frame was taken, which tells dashboards to reload."""
        return self.coordinator.data and self.coordinator.data["time"]

    @property
    def extra_state_attributes(self):
        """Say which radar this is."""
        data = self.coordinator.data or {}
        return {"radar": data.get("radar"), "range_km": data.get("range_km")}

    async def async_image(self):
        """Return the animated loop."""
        return self.coordinator.data and self.coordinator.data["gif"]
