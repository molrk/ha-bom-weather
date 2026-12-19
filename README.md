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

## Add the rain radar

Add a **Picture entity** card and pick **BOM Weather Radar**. Or in YAML:

```yaml
type: picture-entity
entity: image.bom_weather_radar
show_name: false
show_state: false
```

It shows the last hour of rain from the closest working radar, as a loop, and refreshes every 5 minutes. If that radar is down, the next closest one takes over. The view is 128, 256 or 512 km, depending on how far away the radar is. The time printed on the image is UTC. Some remote areas, such as Birdsville, are out of radar range.

## Individual values

Each value is also its own sensor, for tiles, gauges, graphs and automations. Find them under **Settings > Devices & services > BOM Weather**:

- **Live from the station:** temperature, feels like, dew point, humidity, pressure, wind speed, wind gust, wind direction, rain since 9am
- **Today's forecast:** chance of rain, forecast high, forecast summary
- **Air quality (NSW only):** air quality rating, PM2.5

```yaml
type: entities
entities:
  - sensor.bom_weather_temperature
  - sensor.bom_weather_humidity
  - sensor.bom_weather_rain_since_9am
  - sensor.bom_weather_chance_of_rain
```

## Air quality (NSW only)

BOM doesn't publish air quality, so homes in NSW also get two sensors from the [NSW Government's monitors](https://www.airquality.nsw.gov.au/):

- `sensor.bom_weather_air_quality`: the official rating, such as Good, Fair or Poor. NSW uses ratings instead of an AQI number.
- `sensor.bom_weather_pm2_5`: the hourly average in µg/m³.

Each uses the closest monitor within 50 km that has data from the last 3 hours, and names it in the `station` attribute. They update every 30 minutes and can take a minute to appear after a restart. With no monitor in range, such as in Canberra, they show "Unknown". If you move to or from NSW, reload the integration.

## Good to know

- A sensor shows "Unknown" when your station doesn't measure that value or BOM briefly leaves it out.

- The home location comes from **Settings > System > General**. It must be in Australia.
- Weather refreshes every 15 minutes from BOM's public FTP feed, so Home Assistant needs outgoing FTP access.
- The current condition (sunny, rainy and so on) is today's forecast. Temperature, wind and humidity are live station readings.
- Late in the day BOM stops publishing today's high and low, so the card shows a dash and the forecast high sensor shows "Unknown".

Not affiliated with or endorsed by the Bureau of Meteorology. Weather data is © Commonwealth of Australia, Bureau of Meteorology. Air quality data is © State of New South Wales, used under a Creative Commons Attribution licence.
