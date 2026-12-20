"""Bureau of Meteorology weather for the Home Assistant home location."""

from datetime import timedelta
from ftplib import all_errors
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .bom import BomClient, NotInAustralia

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.IMAGE, Platform.SENSOR, Platform.WEATHER]


def device_info(entry: ConfigEntry) -> DeviceInfo:
    """Return the device that groups the sensors and radar."""
    return DeviceInfo(
        identifiers={("bom_weather", entry.entry_id)},
        name="BOM Weather",
        entry_type=DeviceEntryType.SERVICE,
    )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up BOM Weather."""
    client = BomClient()

    async def update():
        # Read the home location every time, so a change in Home Assistant is picked up.
        home = (hass.config.latitude, hass.config.longitude)
        try:
            return await hass.async_add_executor_job(client.fetch, home)
        except NotInAustralia as err:
            raise UpdateFailed("Home location is not near a BOM forecast town") from err
        except all_errors as err:
            raise UpdateFailed(f"Could not read the BOM feed: {err}") from err

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name="BOM Weather",
        update_method=update,
        update_interval=timedelta(minutes=15),
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload BOM Weather."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
