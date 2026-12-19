# BOM Weather for Home Assistant

Weather from the Australian Bureau of Meteorology for your Home Assistant home location:

- Current conditions and a 7-day forecast
- Live rain radar
- Separate sensors for temperature, humidity, rain, wind and more
- Air quality and PM2.5 (NSW only)

It works Australia-wide and has no settings to fill in. It picks the closest forecast town, weather station and radar, and follows along if you change your home location.

## Installation

### Before you start

- You need [HACS](https://hacs.xyz/docs/use/) installed in Home Assistant.
- Check your home location under **Settings > System > General**. It must be in Australia.

### Step 1: Add the repository to HACS

[![Open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=molrk&repository=ha-bom-weather&category=integration)

Click the button, or do it by hand:

1. Open **HACS** from the sidebar.
2. Open the three-dot menu in the top right and choose **Custom repositories**.
3. Paste `https://github.com/molrk/ha-bom-weather` as the repository.
4. Choose **Integration** as the type, then select **Add**.

### Step 2: Download it

1. Search for **BOM Weather** in HACS and open it.
2. Select **Download** and confirm.

### Step 3: Restart Home Assistant

Go to **Settings > System**, open the power menu in the top right and choose **Restart Home Assistant**. The integration won't show up in the next step until you do this.

### Step 4: Add the integration

[![Add the integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=bom_weather)

Click the button, or do it by hand:

1. Go to **Settings > Devices & services** and select **Add integration**.
2. Search for **BOM Weather** and choose it.
3. Select **Submit**.

The radar and air quality can take up to a minute to appear. Now add them to a dashboard.

## Add it to your dashboard

For each card, open your dashboard, select the pencil icon to edit it, then select **Add card**.

### Weather forecast

Choose the **Weather forecast** card and pick the entity called `BOM` and your town. Or in YAML, with your own town's entity:

```yaml
type: weather-forecast
entity: weather.bom_sydney
forecast_type: daily
```

### Rain radar

Choose the **Picture entity** card and pick **BOM Weather Radar**. Or in YAML:

```yaml
type: picture-entity
entity: image.bom_weather_radar
show_name: false
show_state: false
```

It shows the last hour of rain from the closest working radar, as a loop, and refreshes every 5 minutes. If that radar is down, the next closest one takes over. The view is 128, 256 or 512 km, depending on how far away the radar is. The time printed on the image is UTC. Some remote areas, such as Birdsville, are out of radar range.

### Individual values

Each value is its own sensor, for tiles, gauges, graphs and automations. Find them under **Settings > Devices & services > BOM Weather**:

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

## Updating

When HACS shows an update for **BOM Weather**, select **Update**, then restart Home Assistant.

## Troubleshooting

| Problem | What to do |
|---|---|
| **BOM Weather** isn't in the **Add integration** list | Restart Home Assistant, then refresh your browser. |
| "Your Home Assistant home location is not near any Bureau of Meteorology forecast town" | Set your home location under **Settings > System > General**, then add the integration again. |
| "Could not read the Bureau of Meteorology FTP feed" | Your network or firewall is blocking outgoing FTP. Allow connections to `ftp.bom.gov.au`. |
| A sensor shows "Unknown" | Your station doesn't measure that value, or BOM briefly left it out. The forecast high is also unknown in the evening. |
| The radar is unavailable | Wait a few minutes. If it stays that way, no working radar covers your location. |

To remove it, delete **BOM Weather** under **Settings > Devices & services**, then remove it from HACS and restart.

## Good to know

- Weather refreshes every 15 minutes from BOM's public FTP feed, so Home Assistant needs outgoing FTP access.
- The current condition (sunny, rainy and so on) is today's forecast. Temperature, wind and humidity are live station readings.
- Late in the day BOM stops publishing today's high and low, so the card shows a dash and the forecast high sensor shows "Unknown".

Not affiliated with or endorsed by the Bureau of Meteorology. Weather data is © Commonwealth of Australia, Bureau of Meteorology. Air quality data is © State of New South Wales, used under a Creative Commons Attribution licence.
