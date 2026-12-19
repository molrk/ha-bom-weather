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

## Good to know

- The home location comes from **Settings > System > General**. It must be in Australia.
- Data refreshes every 15 minutes from BOM's public FTP feed, so Home Assistant needs outgoing FTP access.
- The current condition (sunny, rainy and so on) is today's forecast. Temperature, wind and humidity are live station readings.
- Late in the day BOM stops publishing today's high and low, so the card shows a dash for them.

Not affiliated with or endorsed by the Bureau of Meteorology. Weather data is © Commonwealth of Australia, Bureau of Meteorology.
