"""Individual sensors for BOM Weather."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .bom import to_number

CELSIUS = (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE)
KMH = (UnitOfSpeed.KILOMETERS_PER_HOUR, SensorDeviceClass.WIND_SPEED)


def _measurement(key, name, unit, device_class=None, icon=None):
    return SensorEntityDescription(
        key=key,
        name=name,
        native_unit_of_measurement=unit,
        device_class=device_class,
        state_class=SensorStateClass.MEASUREMENT,
        icon=icon,
        # BOM gives percentages and wind in whole numbers.
        suggested_display_precision=0 if unit in (PERCENTAGE, KMH[0]) else 1,
    )


# Keys are the BOM feed's own element names.
OBSERVED = [
    _measurement("air_temperature", "Temperature", *CELSIUS),
    _measurement("apparent_temp", "Feels like", *CELSIUS),
    _measurement("dew_point", "Dew point", *CELSIUS),
    _measurement("rel-humidity", "Humidity", PERCENTAGE, SensorDeviceClass.HUMIDITY),
    _measurement(
        "msl_pres", "Pressure", UnitOfPressure.HPA, SensorDeviceClass.ATMOSPHERIC_PRESSURE
    ),
    _measurement("wind_spd_kmh", "Wind speed", *KMH),
    _measurement("gust_kmh", "Wind gust", *KMH),
    SensorEntityDescription(key="wind_dir", name="Wind direction", icon="mdi:compass-outline"),
    _measurement(
        "rainfall",
        "Rain since 9am",
        UnitOfPrecipitationDepth.MILLIMETERS,
        SensorDeviceClass.PRECIPITATION,
    ),
]
TODAY = [
    _measurement(
        "probability_of_precipitation", "Chance of rain", PERCENTAGE, icon="mdi:weather-rainy"
    ),
    SensorEntityDescription(
        key="air_temperature_maximum",
        name="Forecast high",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        suggested_display_precision=0,
    ),
    SensorEntityDescription(key="precis", name="Forecast", icon="mdi:text"),
]


async def async_setup_entry(hass, entry, async_add_entities):
    """Add the sensors."""
    async_add_entities(BomSensor(entry, description) for description in OBSERVED + TODAY)


class BomSensor(CoordinatorEntity, SensorEntity):
    """One value from the closest station or from today's forecast."""

    _attr_attribution = "Data from the Australian Bureau of Meteorology"
    _attr_has_entity_name = True

    def __init__(self, entry, description):
        """Set up the sensor."""
        super().__init__(entry.runtime_data)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={("bom_weather", entry.entry_id)},
            name="BOM Weather",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self):
        """Return the value, or None when BOM leaves it out."""
        data = self.coordinator.data
        if self.entity_description in TODAY:
            values = data["forecast"][0] if data["forecast"] else {}
        else:
            values = data["observation"]
        value = values.get(self.entity_description.key)
        if self.entity_description.native_unit_of_measurement:
            return to_number(value)
        return value
