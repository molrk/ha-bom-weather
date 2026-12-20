"""Warning sensors for BOM Weather."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import device_info


async def async_setup_entry(hass, entry, async_add_entities):
    """Add the warning sensors."""
    sensors = [BomWarning(entry, "warnings", "Warning")]
    if entry.runtime_data.data["is_coastal"]:
        sensors.append(BomWarning(entry, "marine_warnings", "Marine warning"))
    async_add_entities(sensors)


class BomWarning(CoordinatorEntity, BinarySensorEntity):
    """On while BOM has a current warning for the home's districts or coast."""

    _attr_attribution = "Data from the Australian Bureau of Meteorology"
    _attr_device_class = BinarySensorDeviceClass.SAFETY
    _attr_has_entity_name = True

    def __init__(self, entry, key, name):
        """Set up the sensor."""
        super().__init__(entry.runtime_data)
        self._key = key
        self._attr_name = name
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = device_info(entry)

    @property
    def is_on(self):
        """Return whether there is a warning, or None when BOM's warnings can't be read."""
        warnings = self.coordinator.data[self._key]
        return None if warnings is None else bool(warnings)

    @property
    def extra_state_attributes(self):
        """List the warnings."""
        return {"warnings": self.coordinator.data[self._key] or []}
