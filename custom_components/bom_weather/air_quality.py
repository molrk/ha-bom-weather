"""Air quality from the closest government monitor, or a modelled estimate without one.

Every reading is {sensor key: (value, station, source)}. `request` is an async function that
takes a method, a URL and aiohttp arguments, and returns the decoded JSON or text.
"""

from datetime import datetime, timedelta, timezone
import logging
from zoneinfo import ZoneInfo

from . import nsw_air
from .bom import distance_km
from .nsw_air import AEST, MAX_AGE, MAX_KM

_LOGGER = logging.getLogger(__name__)

QLD_URL = "https://airquality.des.qld.gov.au/v1/stations"
QLD_PARAMETERS = {31: "PM2.5", 131: "PM2.5", 18: "PM10"}  # 131 is the smoke sensor network
ACT_URL = "https://www.data.act.gov.au/resource/94a5-zqnn.json"
CANBERRA = (-35.28, 149.13)
TAS_URL = "https://epa.tas.gov.au/air/live/epa_tas_latest_particle_data.txt"
MODEL_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

# Queensland's hourly limits in µg/m³, which follow the current national guidelines.
RATINGS = ("Good", "Fair", "Poor", "Very poor", "Extremely poor")
LIMITS = {"PM2.5": (12.5, 25, 50, 150), "PM10": (50, 100, 200, 600)}


def rating(values):
    """Return the worst rating among hourly particle values."""
    return RATINGS[
        max(
            sum(round(value, 1) > limit for limit in LIMITS[code])
            for code, value in values.items()
        )
    ]


def nearest_reading(rows, home, now, source):
    """Pick the closest monitor with recent PM2.5 from (name, place, time, values) rows."""
    recent = [
        (distance_km(home, place), now - time, name, values)
        for name, place, time, values in rows
        if "PM2.5" in values and timedelta(0) <= now - time <= MAX_AGE
    ]
    if not recent:
        return {}
    km, _, name, values = min(recent, key=lambda row: row[:2])
    if km > MAX_KM:
        return {}
    return {"PM2.5": (values["PM2.5"], name, source), "AQC": (rating(values), name, source)}


def parse_qld(stations, measurements):
    """Return rows from the Queensland API's station and measurement lists."""
    places = {
        s["station_id"]: (s["station_name"], (s["latitude"], s["longitude"])) for s in stations
    }
    grouped = {}
    for m in measurements:
        # Broken monitors report codes such as -9999. Real readings only dip just below zero.
        if m["mvalue"] is not None and m["mvalue"] > -100 and m["station_id"] in places:
            values = grouped.setdefault((m["station_id"], m["date_measured"]), {})
            values[QLD_PARAMETERS[m["parameter_id"]]] = float(m["mvalue"])
    return [
        (*places[station], datetime.fromisoformat(time), values)
        for (station, time), values in grouped.items()
    ]


def parse_act(records):
    """Return rows from the ACT open data portal, which leaves missing values out."""
    return [
        (
            r["name"],
            (float(r["gps"]["latitude"]), float(r["gps"]["longitude"])),
            datetime.fromisoformat(r["datetime"]).replace(tzinfo=ZoneInfo("Australia/Canberra")),
            {
                code: float(r[key])
                for code, key in (("PM2.5", "pm2_5_1_hr"), ("PM10", "pm10_1_hr"))
                if key in r
            },
        )
        for r in records
    ]


def parse_tas(text):
    """Return rows from EPA Tasmania's text table. Its times have no date, only the header does."""
    created = None
    rows = []
    for line in text.splitlines():
        if "YYYYMMDD:" in line:
            day = line.split("YYYYMMDD:")[1][:8]
            clock = line.split("HHMMSS:")[1].split()[0]
            created = datetime.strptime(day + clock, "%Y%m%d%H%M%S").replace(tzinfo=AEST)
        if line.startswith("#") or not line.strip():
            continue
        _, clock, pm25, pm10, lat, lon, _, name = (part.strip() for part in line.split(",", 7))
        if clock == "999999":  # offline
            continue
        time = datetime.combine(
            created.date(), datetime.strptime(clock, "%H%M%S").time(), tzinfo=AEST
        )
        if time > created:  # measured just before midnight
            time -= timedelta(days=1)
        values = {"PM2.5": float(pm25), "PM10": float(pm10)}
        rows.append(
            (name, (float(lat), float(lon)), time, {k: v for k, v in values.items() if v != -99})
        )
    return rows


async def station_list(request, sites, state, url):
    """Return a state's stations, keeping only a usable list for next time."""
    if state not in sites:
        stations = await request("GET", url)
        if not stations or not isinstance(stations, list):
            raise ValueError(f"{state} air quality station list error: {stations}")
        sites[state] = stations
    return sites[state]


async def nsw_observations(request, query):
    """Return the NSW API's rows for a query."""
    rows = await request("POST", f"{nsw_air.URL}get_Observations", json=query)
    if not isinstance(rows, list):  # the API reports errors as an object
        raise ValueError(f"NSW air quality API error: {rows}")
    return rows


async def from_monitors(request, sites, state, home, now):
    """Return readings from the state's own monitors. `sites` keeps the station lists."""
    if state == "NSW" and distance_km(home, CANBERRA) > MAX_KM:
        stations = await station_list(request, sites, state, f"{nsw_air.URL}get_SiteDetails")
        if not (near := nsw_air.nearest_sites(stations, home)):
            return {}
        rows = await nsw_observations(request, nsw_air.build_query(near, now))
        source = "the NSW Government"
        readings = {
            code: (value.capitalize() if code == "AQC" else value, name, source)
            for code, (value, name) in nsw_air.latest_readings(rows, near, now).items()
        }
        if "PM2.5" in readings and "AQC" not in readings:
            name = readings["PM2.5"][1]
            monitor = [site for site in near if site[1] == name]
            # The API is slow, so only ask for dust when it's needed.
            query = nsw_air.build_query(monitor, now, LIMITS)
            rows = await nsw_observations(request, query)
            values = nsw_air.latest_readings(rows, monitor, now, LIMITS)
            readings["AQC"] = (rating({c: v for c, (v, _) in values.items()}), name, source)
        return readings
    if state == "NSW":  # BOM counts the ACT as NSW
        records = await request(
            "GET", ACT_URL, params={"$order": "datetime DESC", "$limit": "20"}
        )
        return nearest_reading(parse_act(records), home, now, "the ACT Government")
    if state == "QLD":
        stations = await station_list(request, sites, state, QLD_URL)
        start = (now - MAX_AGE).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        measurements = []
        for parameter in QLD_PARAMETERS:
            measurements += await request(
                "GET",
                f"{QLD_URL}/parameters/{parameter}/measurements",
                params={"start_date": start},
            )
        rows = parse_qld(stations, measurements)
        return nearest_reading(rows, home, now, "the Queensland Government")
    if state == "TAS":
        return nearest_reading(
            parse_tas(await request("GET", TAS_URL)), home, now, "EPA Tasmania"
        )
    # shortcut: VIC needs an API key, SA and WA block automated clients, and the NT site is
    # unreachable. Add them here if that changes.
    return {}


async def from_model(request, home):
    """Return Open-Meteo's estimate for the current hour."""
    data = await request(
        "GET",
        MODEL_URL,
        params={
            # About 10 km is plenty for this model, and keeps the exact home location private.
            "latitude": f"{home[0]:.1f}",
            "longitude": f"{home[1]:.1f}",
            "current": "pm2_5,pm10",
        },
    )
    values = {
        code: data["current"][key]
        for code, key in (("PM2.5", "pm2_5"), ("PM10", "pm10"))
        if data["current"][key] is not None
    }
    if "PM2.5" not in values:
        return {}
    where = ("Modelled estimate", "Open-Meteo and CAMS")
    return {"PM2.5": (values["PM2.5"], *where), "AQC": (rating(values), *where)}


async def fetch(request, sites, state, home, now):
    """Return monitor readings, with the estimate for anything they don't cover."""
    try:
        readings = await from_monitors(request, sites, state, home, now)
    except Exception as err:  # whatever goes wrong with a state's feed, the estimate still works
        _LOGGER.warning("Could not read %s air quality monitors: %r", state, err)
        readings = {}
    if len(readings) == 2:
        return readings
    try:
        return {**await from_model(request, home), **readings}
    except Exception:
        if readings:
            return readings
        raise
