# BOM Weather for Home Assistant

Current conditions and the 7-day forecast from the Australian Bureau of Meteorology, for your Home Assistant home location. There is nothing to configure: it picks the closest forecast town and weather station, and follows along if you change your home location.

## Install

1. In HACS, open the three-dot menu > **Custom repositories**. Add `https://github.com/molrk/ha-bom-weather` with type **Integration**.
2. Download **BOM Weather**, then restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration**, choose **BOM Weather** and submit.

## Add the widget

Edit a dashboard, add a **Weather forecast** card and pick the `BOM <your town>` entity. Or in YAML:

```yaml
type: weather-forecast
entity: weather.bom_sydney
forecast_type: daily
```

## Individual values

Each value is also its own sensor, for tiles, gauges, graphs and automations. Find them under **Settings > Devices & services > BOM Weather**:

- **Live from the station:** temperature, feels like, dew point, humidity, pressure, wind speed, wind gust, wind direction, rain since 9am
- **Today's forecast:** chance of rain, forecast high, forecast summary

```yaml
type: entities
entities:
  - sensor.bom_weather_temperature
  - sensor.bom_weather_humidity
  - sensor.bom_weather_rain_since_9am
  - sensor.bom_weather_chance_of_rain
```

## Good to know

- A sensor shows "Unknown" when your station doesn't measure that value or BOM briefly leaves it out.

- The home location comes from **Settings > System > General**. It must be in Australia.
- Data refreshes every 15 minutes from BOM's public FTP feed, so Home Assistant needs outgoing FTP access.
- The current condition (sunny, rainy and so on) is today's forecast. Temperature, wind and humidity are live station readings.
- Late in the day BOM stops publishing today's high and low, so the card shows a dash and the forecast high sensor shows "Unknown".

Not affiliated with or endorsed by the Bureau of Meteorology. Weather data is © Commonwealth of Australia, Bureau of Meteorology.
