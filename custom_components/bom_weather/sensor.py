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
    UV_INDEX,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.restore_state import RestoredExtraData, RestoreEntity
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from . import air_quality, device_info
from .bom import date_of, day_on, keep_today, to_number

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
    SensorEntityDescription(
        key="precipitation_range", name="Expected rain", icon="mdi:weather-pouring"
    ),
]
FIRE = [SensorEntityDescription(key="fire_danger", name="Fire danger", icon="mdi:fire-alert")]
UV = [
    SensorEntityDescription(
        key="uv_index",
        name="UV index",
        native_unit_of_measurement=UV_INDEX,
        suggested_display_precision=0,
        icon="mdi:sun-wireless",
    ),
    SensorEntityDescription(
        key="sun_protection", name="Sun protection", icon="mdi:sunglasses"
    ),
]
COAST = [
    SensorEntityDescription(key="forecast_winds", name="Coastal wind", icon="mdi:windsock"),
    SensorEntityDescription(key="forecast_seas", name="Coastal seas", icon="mdi:waves"),
    SensorEntityDescription(key="forecast_swell1", name="Coastal swell", icon="mdi:wave"),
]
# Keys are the NSW air quality API's parameter codes, used for every source.
AIR_QUALITY = [
    SensorEntityDescription(key="AQC", name="Air quality", icon="mdi:air-filter"),
    _measurement("PM2.5", "PM2.5", "µg/m³", SensorDeviceClass.PM25),
]


async def async_setup_entry(hass, entry, async_add_entities):
    """Add the sensors."""
    async_add_entities(
        (KeepToday if description.key == "air_temperature_maximum" else BomSensor)(
            entry, description
        )
        for description in OBSERVED + TODAY
    )
    daily = {"fire": FIRE, "uv": UV}
    if entry.runtime_data.data["is_coastal"]:
        daily["coast"] = COAST
    async_add_entities(
        DailySensor(entry, description, source)
        for source, descriptions in daily.items()
        for description in descriptions
    )

    session = async_get_clientsession(hass)
    sites = {}

    async def request(method, url, **kwargs):
        # The NSW API can take half a minute.
        async with session.request(
            method, url, timeout=ClientTimeout(total=120), raise_for_status=True, **kwargs
        ) as response:
            if response.content_type == "text/plain":
                return await response.text()
            # Queensland labels its JSON as HTML.
            return await response.json(content_type=None)

    async def update_air_quality():
        home = (hass.config.latitude, hass.config.longitude)
        state = entry.runtime_data.data["state"]
        try:
            return await air_quality.fetch(request, sites, state, home, dt_util.utcnow())
        except (ClientError, TimeoutError, ValueError) as err:
            # The full error has the home's rounded location in its URL, so keep it out of the log.
            raise UpdateFailed(f"Could not read air quality: {type(err).__name__}") from err

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name="Air quality",
        update_method=update_air_quality,
        update_interval=timedelta(minutes=30),
    )
    async_add_entities(AirQualitySensor(entry, description, coordinator) for description in AIR_QUALITY)
    # Don't hold up startup for a slow API.
    entry.async_create_background_task(hass, coordinator.async_refresh(), "Air quality")


class BomSensor(CoordinatorEntity, SensorEntity):
    """One value from the closest station or from today's forecast."""

    _attr_attribution = "Data from the Australian Bureau of Meteorology"
    _attr_has_entity_name = True

    def __init__(self, entry, description, coordinator=None):
        """Set up the sensor."""
        super().__init__(coordinator or entry.runtime_data)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = device_info(entry)

    def _now(self):
        """Return the time at home."""
        return dt_util.utcnow().astimezone(self.coordinator.data["zone"])

    @property
    def native_value(self):
        """Return the value, or None when BOM leaves it out."""
        data = self.coordinator.data
        if self.entity_description in TODAY:
            values = day_on(data["forecast"], self._now())
        else:
            values = data["observation"]
        value = values.get(self.entity_description.key)
        if self.entity_description.native_unit_of_measurement:
            return to_number(value)
        return value


class KeepToday(BomSensor, RestoreEntity):
    """Today's value, kept until midnight because BOM stops publishing some of them earlier."""

    _kept = {}

    async def async_added_to_hass(self):
        """Pick up today's value from before a restart."""
        await super().async_added_to_hass()
        if last := await self.async_get_last_extra_data():
            self._kept = last.as_dict()

    @property
    def extra_restore_state_data(self):
        """Save the value with its date and town, so it is never shown for another."""
        return RestoredExtraData(self._kept)

    def _from_bom(self):
        """Return the value BOM gives now, or None when it leaves it out."""
        return super().native_value

    @property
    def native_value(self):
        """Return BOM's value, or the last one it gave today."""
        town = self.coordinator.data["town_code"]
        self._kept = keep_today(self._kept, self._from_bom(), town, self._now())
        return self._kept.get("value")


class DailySensor(KeepToday):
    """Today's value from one of BOM's other daily forecasts."""

    _unrecorded_attributes = frozenset({"forecast"})

    def __init__(self, entry, description, source):
        """Set up the sensor."""
        super().__init__(entry, description)
        self._source = source

    def _from_bom(self):
        today = day_on(self.coordinator.data[self._source], self._now())
        value = today.get(self.entity_description.key)
        if self.entity_description.native_unit_of_measurement:
            return to_number(value)
        # Home Assistant rejects longer states. The attribute has the full text.
        return value if value is None or len(value) <= 255 else f"{value[:254]}…"

    @property
    def extra_state_attributes(self):
        """Return every day's value."""
        key = self.entity_description.key
        zone = self.coordinator.data["zone"]
        return {
            "forecast": [
                {
                    "date": date_of(day, zone).isoformat(),
                    "start": day["start"],
                    "value": day.get(key),
                }
                for day in self.coordinator.data[self._source]
            ]
        }


class AirQualitySensor(BomSensor):
    """One reading from the closest government monitor, or a modelled estimate."""

    @property
    def _reading(self):
        return (self.coordinator.data or {}).get(self.entity_description.key, (None, None, None))

    @property
    def native_value(self):
        """Return the value, or None when there is no reading."""
        value = self._reading[0]
        # Monitors read slightly below zero in very clean air.
        return max(value, 0) if isinstance(value, (int, float)) else value

    @property
    def attribution(self):
        """Credit whoever supplied this reading."""
        source = self._reading[2]
        return f"Air quality data from {source}" if source else None

    @property
    def extra_state_attributes(self):
        """Name the monitor, because it can be some distance away."""
        return {"station": self._reading[1]}
