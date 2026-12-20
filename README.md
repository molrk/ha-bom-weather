<div align="center">

<img src="https://raw.githubusercontent.com/molrk/ha-bom-weather/main/docs/logo.png" alt="Pixel art sun behind a rain cloud" width="160">

# BOM Weather for Home Assistant

**Live Australian weather from the Bureau of Meteorology, for your home location.**

[![Validate](https://github.com/molrk/ha-bom-weather/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/molrk/ha-bom-weather/actions/workflows/validate.yml) [![Home Assistant 2025.1+](https://img.shields.io/badge/Home%20Assistant-2025.1%2B-5b8db8)](https://www.home-assistant.io) [![HACS: custom repository](https://img.shields.io/badge/HACS-custom-f9b233)](https://hacs.xyz) [![Licence: MIT](https://img.shields.io/badge/licence-MIT-41698f)](https://github.com/molrk/ha-bom-weather/blob/main/LICENSE)

[Installation](#installation) &nbsp;•&nbsp; [Dashboard](#add-it-to-your-dashboard) &nbsp;•&nbsp; [Warnings](#warnings) &nbsp;•&nbsp; [Air quality](#air-quality) &nbsp;•&nbsp; [Updating](#updating) &nbsp;•&nbsp; [Troubleshooting](#troubleshooting)

</div>

<br>

| | What you get |
|:---:|---|
| ⛅ | **Forecast:** current conditions and a 7-day forecast |
| 🌧️ | **Radar:** live rain radar |
| 🌡️ | **Sensors:** separate sensors for temperature, humidity, rain, wind and more |
| ⚠️ | **Warnings:** heatwave, fire weather, marine wind and other BOM warnings for your area |
| 🔥 | **Fire danger:** the official rating for your fire district |
| 🧴 | **UV:** today's UV index and when to use sun protection |
| 🌊 | **Coast:** wind, seas and swell, if you live near the water |
| 🍃 | **Air quality:** rating and PM2.5 for every state and territory ([estimated](#victoria-sa-wa-and-the-nt) in Victoria, SA, WA and the NT) |

It works Australia-wide and has no settings to fill in. It picks the closest forecast town, weather station and radar, and follows along if you change your home location.

<br>

## Installation

> [!IMPORTANT]
> **Before you start**
>
> - Check your home location under **Settings > System > General**. It must be in Australia.
> - You need a free [GitHub](https://github.com) account. Home Assistant asks you to connect it when you add a repository by link.
> - Check your Home Assistant version under **Settings > About**. From 2026.11, use the built-in Marketplace. On older versions, use HACS.

### Step 1: Install it

#### Home Assistant 2026.11 or later (Marketplace)

<div align="center">

[![Open this repository in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=molrk&repository=ha-bom-weather&category=integration)

</div>

Click the button, or do it by hand:

1. Go to **Settings > Marketplace**. The first time, read and accept the warning.
2. Select **Add from link** in the upper-right corner.
3. If you're asked to connect GitHub, select **Continue**, open the link and enter the code shown.
4. Under **GitHub link**, paste `https://github.com/molrk/ha-bom-weather`, then select **Add**.
5. Open **BOM Weather** from the list, select **Install**, then select **Install** again to confirm.

The setup page usually opens by itself. If Home Assistant asks for a restart, do that first.

<details>
<summary><b>Older versions (HACS)</b></summary>

<br>

You need [HACS](https://hacs.xyz/docs/use/) installed.

1. Open **HACS** from the sidebar.
2. Open the three-dot menu in the top right and choose **Custom repositories**.
3. Paste `https://github.com/molrk/ha-bom-weather` as the repository.
4. Choose **Integration** as the type, then select **Add**.
5. Search for **BOM Weather**, open it, select **Download** and confirm.
6. Go to **Settings > System**, open the power menu in the top right and choose **Restart Home Assistant**. The integration won't show up in the next step until you do this.

</details>

### Step 2: Add the integration

<div align="center">

[![Add the integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=bom_weather)

</div>

Click the button, or do it by hand:

1. Go to **Settings > Devices & services** and select **Add integration**.
2. Search for **BOM Weather** and choose it.
3. Select **Submit**.

The radar and air quality can take up to a minute to appear. Now add them to a dashboard.

<br>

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
- **Today's forecast:** chance of rain, expected rain, forecast high, forecast summary
- **Fire danger and UV:** fire danger rating, UV index, sun protection times
- **Coast (homes near the water only):** coastal wind, seas and swell
- **Air quality:** air quality rating, PM2.5

```yaml
type: entities
entities:
  - sensor.bom_weather_temperature
  - sensor.bom_weather_humidity
  - sensor.bom_weather_rain_since_9am
  - sensor.bom_weather_chance_of_rain
```

The fire, UV and coast sensors also list the next few days in their `forecast` attribute. The list doesn't always start with today, so match entries by their `date`.

<br>

## Warnings

> [!CAUTION]
> Don't rely on this for your safety. Warnings can arrive up to 15 minutes late, or not at all. Use [BOM's warnings page](http://www.bom.gov.au/australia/warnings/), your state's emergency app and ABC local radio. In an emergency, call **000**.

- `binary_sensor.bom_weather_warning` turns on while BOM has a current warning for your area.
- `binary_sensor.bom_weather_marine_warning` does the same for wind warnings on your stretch of water. You only get it if you live near the coast.

Both list each warning's title, severity, start and end times in the `warnings` attribute. A warning counts from when BOM issues it, which can be the day before it starts. If BOM's warnings can't be read, or its weather observations haven't updated for over an hour (a sign its feed is stuck), the sensors show "Unknown" rather than "Safe". If BOM's feed can't be reached at all, they show "Unavailable". If the feed is stuck, a warning already found stays on until it expires. If only the warning files are stuck, the sensors can't tell.

To get a phone alert for each new warning, use your own phone's notify action here:

```yaml
alias: BOM warning alert
triggers:
  - trigger: state
    entity_id: binary_sensor.bom_weather_warning
    attribute: warnings
conditions:
  - condition: state
    entity_id: binary_sensor.bom_weather_warning
    state: "on"
  # Only when there is a title that wasn't there before.
  - condition: template
    value_template: >
      {% set before = (trigger.from_state.attributes.get('warnings', [])
         if trigger.from_state else []) | map(attribute='title') | list %}
      {{ trigger.to_state.attributes.warnings | map(attribute='title')
         | reject('in', before) | list | count > 0 }}
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: BOM warning
      message: >
        {{ state_attr('binary_sensor.bom_weather_warning', 'warnings')
           | map(attribute='title') | join(', ') }}
```

After a restart or a failed update, you may get a current warning again. That way you don't miss one that was issued in between. If BOM reissues a warning with the same title before the old one ends, you don't get a second alert.

**What's covered:** heatwave, fire weather and marine wind warnings have been tested with live data. Severe storm warnings should work the same way if BOM includes them in its free feed, but none were current when this was tested (December 2026). **Flood and tropical cyclone warnings aren't covered.**

**How your area is picked:** you get warnings for every BOM district with a town within 25 km of home, so near a border you may get your neighbours' too. The fire danger rating is for the closest town's fire district, which can be the wrong one if you live near a boundary. Check your state fire service for your official rating and any total fire bans.

<br>

## Air quality

BOM doesn't publish air quality, so these two sensors use other sources:

- `sensor.bom_weather_air_quality`: a rating, from Good, Fair, Poor and Very poor to Extremely poor. Australia uses ratings instead of an AQI number.
- `sensor.bom_weather_pm2_5`: fine particles (smoke, for example) in µg/m³.

| Where you live | Source |
|---|---|
| NSW | [NSW Government monitors](https://www.airquality.nsw.gov.au/) |
| ACT | [ACT Government monitors](https://www.data.act.gov.au/Environment/Air-Quality-Monitoring-Data/94a5-zqnn) |
| Queensland | [Queensland Government monitors](https://apps.des.qld.gov.au/air-quality/) |
| Tasmania | [EPA Tasmania monitors](https://epa.tas.gov.au/) |
| Victoria, SA, WA and the NT | Modelled estimate from [Open-Meteo](https://open-meteo.com/en/docs/air-quality-api) |

Monitor readings come from the closest one within 50 km that has data from the last 3 hours. If there isn't one, or the government site is down, you get the modelled estimate instead. The `station` attribute names the monitor, or says "Modelled estimate".

In NSW, the rating is the official one when there is one. Otherwise it's worked out from the closest monitor's PM2.5, and its PM10 (dust) if it measures that, using [Queensland's hourly limits](https://www.qld.gov.au/environment/management/monitoring/air/air-monitoring/air-quality-categories), so it doesn't count ozone or other gases.

The sensors update every 30 minutes and can take a minute to appear after a restart. For the modelled estimate, your location is sent to Open-Meteo rounded to about 10 km. Open-Meteo's free service is for non-commercial use.

### Victoria, SA, WA and the NT

> [!WARNING]
> Readings here are modelled estimates, not measurements. They cover a wide area and can miss local smoke or dust. Don't rely on them for health decisions: check the official site below.

These places do have government monitors, but this integration can't read them:

| Where | Why it's an estimate | Official readings |
|---|---|---|
| Victoria | The data feed needs a personal API key | [EPA Victoria AirWatch](https://www.epa.vic.gov.au/airwatch) |
| SA | The data feed blocks Home Assistant | [EPA South Australia](https://www.epa.sa.gov.au/environmental_info/air_quality/new-air-quality-monitoring) |
| WA | The website blocks automated access | [WA air quality index](https://www.der.wa.gov.au/your-environment/air/air-quality-index) |
| NT | The monitoring site didn't respond when last checked (December 2026) | [NT EPA air quality](https://ntepa.nt.gov.au/your-environment/air-quality/air-quality-monitoring) |

The warning also applies in other states whenever `station` says "Modelled estimate".

<br>

## Updating

Updates appear under **Settings > Updates**. Install the **BOM Weather** update, then restart Home Assistant. Keep GitHub connected, because Home Assistant needs it to check for new versions.

<br>

## Troubleshooting

| Problem | What to do |
|---|---|
| The Marketplace or HACS won't add the repository | Connect your GitHub account, then try again. |
| **BOM Weather** isn't in the **Add integration** list | Restart Home Assistant, then refresh your browser. |
| "Your Home Assistant home location is not near any Bureau of Meteorology forecast town" | Set your home location under **Settings > System > General**, then add the integration again. |
| "Could not read the Bureau of Meteorology FTP feed" | Your network or firewall is blocking outgoing FTP. Allow connections to `ftp.bom.gov.au`. |
| A sensor shows "Unknown" | Your station doesn't measure that value, or BOM briefly left it out. The forecast high, fire danger and UV can also be unknown if you first install this or move home in the evening. |
| The radar is unavailable | Wait a few minutes. If it stays that way, BOM's feed may be down, or no working radar covers your location. |

To remove it, delete **BOM Weather** under **Settings > Devices & services**, then uninstall it from the Marketplace (or remove it from HACS) and restart.

<br>

## Good to know

- Weather refreshes every 15 minutes from BOM's public FTP feed, so Home Assistant needs outgoing FTP access.
- The current condition (sunny, rainy and so on) is today's forecast. Temperature, wind and humidity are live station readings.
- Home Assistant only adds the coast sensors when the integration loads. If you move to or from the coast, reload it.
- BOM's later fire danger and UV updates can leave out the current day. The sensors keep today's values until midnight, even if you restart Home Assistant.
- Late in the day BOM stops publishing today's high and low, so the card shows a dash. The forecast high sensor keeps today's value until midnight.

---

<div align="center">

Not affiliated with or endorsed by the Bureau of Meteorology. Weather data is © Commonwealth of Australia, Bureau of Meteorology. Air quality data is © State of New South Wales, Australian Capital Territory, State of Queensland and EPA Tasmania, and from Open-Meteo and the Copernicus Atmosphere Monitoring Service (CAMS), used under Creative Commons licences.

</div>
