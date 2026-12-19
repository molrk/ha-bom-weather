"""Individual sensors for BOM Weather."""

from datetime import timedelta
import logging

from aiohttp import ClientError, ClientTimeout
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
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from . import nsw_air
from .bom import to_number

_LOGGER = logging.getLogger(__name__)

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
# Keys are the NSW air quality API's parameter codes.
AIR_QUALITY = [
    SensorEntityDescription(key="AQC", name="Air quality", icon="mdi:air-filter"),
    _measurement("PM2.5", "PM2.5", "µg/m³", SensorDeviceClass.PM25),
]


async def async_setup_entry(hass, entry, async_add_entities):
    """Add the sensors."""
    async_add_entities(BomSensor(entry, description) for description in OBSERVED + TODAY)
    if entry.runtime_data.data["state"] != "NSW":  # includes the ACT
        return

    sites = []

    async def update_air_quality():
        session = async_get_clientsession(hass)
        timeout = ClientTimeout(total=120)
        home = (hass.config.latitude, hass.config.longitude)
        now = dt_util.utcnow()
        try:
            if not sites:
                async with session.get(
                    f"{nsw_air.URL}get_SiteDetails", timeout=timeout, raise_for_status=True
                ) as response:
                    sites.extend(await response.json())
            if not (near := nsw_air.nearest_sites(sites, home)):
                return {}
            async with session.post(
                f"{nsw_air.URL}get_Observations",
                json=nsw_air.build_query(near, now),
                timeout=timeout,
                raise_for_status=True,
            ) as response:
                rows = await response.json()
        except (ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Could not read NSW air quality: {err!r}") from err
        if not isinstance(rows, list):  # the API reports errors as an object
            raise UpdateFailed(f"NSW air quality API error: {rows}")
        return nsw_air.latest_readings(rows, near, now)

    air_quality = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name="NSW air quality",
        update_method=update_air_quality,
        update_interval=timedelta(minutes=30),
    )
    async_add_entities(AirQualitySensor(entry, description, air_quality) for description in AIR_QUALITY)
    # The API can take half a minute, so don't hold up startup for it.
    entry.async_create_background_task(hass, air_quality.async_refresh(), "NSW air quality")


class BomSensor(CoordinatorEntity, SensorEntity):
    """One value from the closest station or from today's forecast."""

    _attr_attribution = "Data from the Australian Bureau of Meteorology"
    _attr_has_entity_name = True

    def __init__(self, entry, description, coordinator=None):
        """Set up the sensor."""
        super().__init__(coordinator or entry.runtime_data)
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


class AirQualitySensor(BomSensor):
    """One reading from the closest NSW Government monitor."""

    _attr_attribution = "Data from the NSW Government air quality monitoring network"

    @property
    def _reading(self):
        return (self.coordinator.data or {}).get(self.entity_description.key, (None, None))

    @property
    def native_value(self):
        """Return the value, or None when no close monitor has recent data."""
        value = self._reading[0]
        if isinstance(value, str):
            return value.capitalize()
        # Monitors read slightly below zero in very clean air.
        return None if value is None else max(value, 0)

    @property
    def extra_state_attributes(self):
        """Name the monitor, because it can be some distance away."""
        return {"station": self._reading[1]}
