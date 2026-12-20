"""Pick readings from the NSW Government air quality monitors."""

from datetime import datetime, timedelta, timezone

from .bom import distance_km

URL = "https://data.airquality.nsw.gov.au/api/Data/"
AEST = timezone(timedelta(hours=10))  # the API ignores daylight saving
MAX_KM = 50
MAX_SITES = 5  # the API takes about 4 seconds per site
MAX_AGE = timedelta(hours=3)  # an hour's reading appears well after that hour ends


def nearest_sites(sites, home):
    """Return [(id, name)] of the closest monitors, closest first."""
    near = []
    for site in sites:
        if site["Latitude"] and site["Longitude"]:
            km = distance_km(home, (site["Latitude"], site["Longitude"]))
            if km <= MAX_KM:
                near.append((km, site["Site_Id"], site["SiteName"]))
    return [(site_id, name) for _, site_id, name in sorted(near)[:MAX_SITES]]


def build_query(near, now, parameters=("PM2.5", "AQC")):
    """Return the request body for the recent hours of these monitors."""
    now = now.astimezone(AEST)
    return {
        "Parameters": list(parameters),
        "Sites": [site_id for site_id, _ in near],
        "StartDate": (now - MAX_AGE).date().isoformat(),
        "EndDate": (now + timedelta(days=1)).date().isoformat(),  # not included in the result
        "Categories": ["Averages", "Site AQC"],
        "SubCategories": ["Hourly"],
        "Frequency": ["Hourly average"],
    }


def latest_readings(rows, near, now, parameters=("PM2.5", "AQC")):
    """Return {parameter: (value, monitor name)} from the closest monitor with recent data."""
    latest = {}
    for row in rows:
        code = row["Parameter"]["ParameterCode"]
        value = row["AirQualityCategory"] if code == "AQC" else row["Value"]
        hour_end = datetime.fromisoformat(row["Date"]).replace(tzinfo=AEST) + timedelta(
            hours=row["Hour"]
        )
        if value in (None, "N/A") or not timedelta(0) <= now - hour_end <= MAX_AGE:
            continue
        key = (code, row["Site_Id"])
        if key not in latest or hour_end > latest[key][0]:
            latest[key] = (hour_end, value)
    readings = {}
    for code in parameters:
        for site_id, name in near:
            if (code, site_id) in latest:
                readings[code] = (latest[code, site_id][1], name)
                break
    return readings
