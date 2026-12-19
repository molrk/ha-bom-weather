"""Weather entity for BOM Weather."""

from homeassistant.components.weather import (
    Forecast,
    SingleCoordinatorWeatherEntity,
    WeatherEntityFeature,
)
from homeassistant.const import UnitOfLength, UnitOfPressure, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers.sun import is_up

# http://www.bom.gov.au/info/forecast_icons.shtml
CONDITIONS = {
    "1": "sunny",
    "2": "sunny",  # "clear", the night version of sunny
    "3": "partlycloudy",
    "4": "cloudy",
    "6": "fog",  # hazy
    "8": "rainy",
    "9": "windy",
    "10": "fog",
    "11": "rainy",
    "12": "rainy",
    "13": "exceptional",  # dusty
    "14": "sunny",  # frost
    "15": "snowy",
    "16": "lightning-rainy",
    "17": "rainy",
    "18": "pouring",
    "19": "exceptional",  # tropical cyclone
}


def _number(value):
    return None if value is None else float(value)


async def async_setup_entry(hass, entry, async_add_entities):
    """Add the weather entity."""
    async_add_entities([BomWeather(entry.runtime_data, entry.entry_id)])


class BomWeather(SingleCoordinatorWeatherEntity):
    """Closest station's readings with the closest town's 7-day forecast."""

    _attr_attribution = "Data from the Australian Bureau of Meteorology"
    _attr_native_precipitation_unit = UnitOfLength.MILLIMETERS
    _attr_native_pressure_unit = UnitOfPressure.HPA
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_visibility_unit = UnitOfLength.KILOMETERS
    _attr_native_wind_speed_unit = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_supported_features = WeatherEntityFeature.FORECAST_DAILY

    def __init__(self, coordinator, unique_id):
        """Set up the entity."""
        super().__init__(coordinator)
        self._attr_unique_id = unique_id
        self._read()

    @callback
    def _handle_coordinator_update(self):
        self._read()
        super()._handle_coordinator_update()

    def _read(self):
        data = self.coordinator.data
        now = data["observation"]
        self._attr_name = f"BOM {data['town']}"
        self._attr_native_temperature = _number(now.get("air_temperature"))
        self._attr_native_apparent_temperature = _number(now.get("apparent_temp"))
        self._attr_native_dew_point = _number(now.get("dew_point"))
        self._attr_humidity = _number(now.get("rel-humidity"))
        self._attr_native_pressure = _number(now.get("msl_pres"))
        self._attr_native_visibility = _number(now.get("vis_km"))
        self._attr_native_wind_speed = _number(now.get("wind_spd_kmh"))
        self._attr_native_wind_gust_speed = _number(now.get("gust_kmh"))
        self._attr_wind_bearing = _number(now.get("wind_dir_deg"))
        self._attr_extra_state_attributes = {"station": now.get("station")}

    @property
    def condition(self):
        """Today's forecast condition, because stations rarely report one."""
        if not (days := self.coordinator.data["forecast"]):
            return None
        condition = CONDITIONS.get(days[0].get("forecast_icon_code"))
        if condition == "sunny" and not is_up(self.hass):
            return "clear-night"
        return condition

    @callback
    def _async_forecast_daily(self):
        return [
            Forecast(
                datetime=day["start"],
                condition=CONDITIONS.get(day.get("forecast_icon_code")),
                native_temperature=_number(day.get("air_temperature_maximum")),
                native_templow=_number(day.get("air_temperature_minimum")),
                precipitation_probability=int(
                    day.get("probability_of_precipitation", "0%").rstrip("%")
                ),
            )
            for day in self.coordinator.data["forecast"]
        ]
