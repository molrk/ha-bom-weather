"""Parser checks. Run with: python3 tests/test_bom.py"""

import asyncio
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatch
from ftplib import FTP, error_perm
from io import BytesIO
import logging
from pathlib import Path
import struct
import sys
from types import ModuleType

from PIL import Image

# Load the folder as a bare package, so its __init__.py doesn't need Home Assistant.
package = ModuleType("bom_weather")
package.__path__ = [str(Path(__file__).parent.parent / "custom_components/bom_weather")]
sys.modules["bom_weather"] = package
from bom_weather import air_quality, bom, coasts, nsw_air, radar

NOW = datetime(2026, 12, 19, 14, 0, tzinfo=timezone.utc)  # 1 am in Sydney
SYDNEY, MELBOURNE = (-33.87, 151.21), (-37.81, 144.96)


def make_dbf(rows):
    fields = [("AAC", 12), ("PT_NAME", 20), ("LON", 19), ("LAT", 19), ("PRECIS_FLG", 10)]
    fields += [("AAC_PW", 12), ("AAC_FW", 12), ("AAC_ME", 60)]
    out = b"".join(
        n.encode().ljust(11, b"\0") + b"C" + bytes(4) + bytes([s]) + bytes(15) for n, s in fields
    )
    head = struct.pack("<4xIHH20x", len(rows), 33 + len(out), 1 + sum(s for _, s in fields))
    body = b"".join(
        b" " + b"".join(str(v).encode().ljust(s) for v, (_, s) in zip(r, fields)) for r in rows
    )
    return head + out + b"\r" + body


TOWN_FILE = make_dbf(
    [
        ("NSW_PT131", "Sydney", 151.2, -33.86, 1, "NSW_PW005", "NSW_FW004", "NSW_ME001 NSW_ME008"),
        ("VIC_PT042", "Melbourne", 144.97, -37.8, 1, "VIC_PW007", "VIC_FW007", ""),
        ("NSW_PT999", "No forecast", 151.21, -33.87, 0, "NSW_PW006", "NSW_FW005", ""),
    ]
)
town_rows = bom.parse_dbf(TOWN_FILE)
towns = bom.parse_towns(town_rows)
assert set(towns) == {"NSW_PT131", "VIC_PT042"}
assert bom.nearest_town(towns, SYDNEY) == "NSW_PT131"
assert bom.nearest_town(towns, MELBOURNE) == "VIC_PT042"
assert 700 < bom.distance_km(SYDNEY, MELBOURNE) < 725
try:
    bom.nearest_town(towns, (52.37, 4.89))
except bom.NotInAustralia:
    pass
else:
    raise AssertionError("Amsterdam should be rejected")

forecast = """<p><area aac="X"><forecast-period end-time-utc="2026-12-20T13:00:00Z"/></area><area aac="NSW_PT131">
<forecast-period index="0" start-time-utc="2026-12-19T05:00:00Z" end-time-utc="2026-12-19T13:00:00Z"/>
<forecast-period index="0" start-time-utc="2026-12-19T13:00:00Z" end-time-utc="2026-12-20T13:00:00Z"><element type="forecast_icon_code">3</element>
<text type="probability_of_precipitation">20%</text></forecast-period></area></p>"""
assert bom.parse_forecast(forecast, "NSW_PT131", NOW) == [
    {
        "start": "2026-12-19T13:00:00Z",
        "end": "2026-12-20T13:00:00Z",
        "forecast_icon_code": "3",
        "probability_of_precipitation": "20%",
        "precipitation_range": "0 mm",
    }
]
# Some coast files start with a summary of several days, which must not pass for today.
summary = forecast.replace(' index="0"', "")
assert bom.parse_forecast(summary, "NSW_PT131", NOW) == []
for chance, rain in (("0%", "0 mm"), ("30%", None), ("80%", None)):
    day = bom.parse_forecast(forecast.replace("20%", chance), "NSW_PT131", NOW)[0]
    assert day.get("precipitation_range") == rain, chance

assert bom.districts_near(town_rows, "VIC_PT042", MELBOURNE) == (
    "VIC_FW007",
    {"VIC_FA001", "VIC_PW007", "VIC_FW007"},
)
fire_district, districts = bom.districts_near(town_rows, "NSW_PT131", SYDNEY)
assert fire_district == "NSW_FW004"
assert {"NSW_PW005", "NSW_ME008", "NSW_PW006"} <= districts  # the neighbouring district too

assert coasts.coast_of("NSW_PT131") == ("NSW_MW009", "IDN11013")
assert coasts.coast_of("NSW_PT221") == (None, None)  # well inland

uv = [
    "Sun protection recommended from  8:30 am to  5:10 pm, UV Index predicted to reach 13 [Extreme]",
    "Sun protection not recommended, UV Index predicted to reach 2 [Low]",
    "UV forecast not available",
    None,
]
assert [
    (d["uv_index"], d["sun_protection"])
    for d in bom.parse_uv([{"start": "", "end": "", "uv_alert": text} for text in uv])
] == [("13", "8:30 am to 5:10 pm"), ("2", "Not needed"), (None, None), (None, None)]


AEDT, AWST = timezone(timedelta(hours=11)), timezone(timedelta(hours=8))
uv_days = [
    {"start": f"2026-12-{d}T15:00:00Z", "end": f"2026-12-{d + 1}T15:00:00Z"} for d in (18, 19, 20)
]
for now, expected in (
    (datetime(2026, 12, 20, 0, 30, tzinfo=AEDT), uv_days[1]),  # before its period starts at 2 am
    (datetime(2026, 12, 20, 12, 0, tzinfo=AEDT), uv_days[1]),
    (datetime(2026, 12, 20, 23, 30, tzinfo=AWST), uv_days[1]),  # after its period ends at 11 pm
    (datetime(2026, 12, 25, 12, 0, tzinfo=AEDT), {}),
):
    assert bom.day_on(uv_days, now) == expected, now
rest_of_today = {"start": "2026-12-20T05:00:00Z", "end": "2026-12-20T13:00:00Z"}
assert bom.day_on([rest_of_today], datetime(2026, 12, 20, 18, 0, tzinfo=AEDT)) == rest_of_today
assert bom.day_on([rest_of_today], datetime(2026, 12, 21, 0, 0, 5, tzinfo=AEDT)) == {}

evening = datetime(2026, 12, 20, 20, 0, tzinfo=AEDT)
kept = bom.keep_today({}, "High", "NSW_PT131", evening)
assert bom.keep_today(kept, None, "NSW_PT131", evening) == kept
assert bom.keep_today(kept, "Extreme", "NSW_PT131", evening)["value"] == "Extreme"
assert bom.keep_today(kept, None, "VIC_PT042", evening) == {}  # moved home
assert bom.keep_today(kept, None, "NSW_PT131", evening + timedelta(hours=4)) == {}  # midnight
from_1_2_1 = {"date": "2026-12-20", "value": 29}
assert bom.keep_today(from_1_2_1, None, "NSW_PT131", evening) == from_1_2_1
local = forecast.replace("start-time-utc=", 'start-time-local="2026-12-20T00:00:00+11:00" start-time-utc=')
assert bom.zone_of(local, "NSW_PT131") == AEDT
assert bom.zone_of(forecast, "NSW_PT131") is None
assert bom.date_of(uv_days[1], AWST).isoformat() == "2026-12-20"  # starts at 11 pm on the 19th


def cap(areas, title="Severe heatwave warning", status="Actual", kind="Alert", response="Prepare"):
    codes = "".join(f"<geocode><value>{a}</value></geocode>" for a in areas.split())
    return f"""<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><status>{status}</status>
<msgType>{kind}</msgType><info><event>Extreme Heat</event><responseType>{response}</responseType>
<severity>Severe</severity><effective>2026-12-19T10:00:00+00:00</effective>
<expires>2026-12-19T15:00:00+00:00</expires><headline>{title}</headline>
<area>{codes}</area></info></alert>"""


def warned(xml, now=NOW):
    return bool(bom.parse_warnings(xml, "NSW", districts, now))


assert warned(cap("AU-NSW NSW_PW001 NSW_PW005"))
assert not warned(cap("AU-NSW NSW_PW001"))  # names other districts, so not state-wide
assert warned(cap("AU-NSW"))
assert warned(cap("NSW_FA001"))
assert warned(cap("NSW_PW005").replace("<area>", "<area><geocode><value/></geocode>"))
assert not warned(cap("NSW_PW005"), datetime(2026, 12, 19, 15, 0, tzinfo=timezone.utc))  # expired
assert not warned(cap("NSW_PW005", status="Test"))
assert not warned(cap("NSW_PW005", kind="Cancel"))
assert not warned(cap("NSW_PW005", response="AllClear"))
assert not warned(cap("NSW_PW005", title="Cancellation of Fire Weather Warning"))


class FakeFtp:
    """Serves warning files. None is a file that has gone since it was listed."""

    def __init__(self, files):
        self.files = files

    def nlst(self, pattern):
        return [path for path in self.files if fnmatch(path, pattern)]

    def voidcmd(self, command):
        if self.files[command.split()[1]] is None:
            raise error_perm("550")
        return "now"

    def retrbinary(self, command, write):
        write(self.files[command.split()[1]].encode())


def warnings_from(files):
    client = bom.BomClient()
    return client._warnings(FakeFtp(files), NOW, districts | {"VIC_PW005"}, "NSW_MW009")


A, B, C = (f"/anon/gen/fwo/IDN{n}.cap.xml" for n in "123")
VICTORIA = "/anon/gen/fwo/IDV1.cap.xml"
land, marine = warnings_from({A: None, B: cap("NSW_PW005"), C: cap("NSW_MW009", "Wind")})
assert [w["title"] for w in land] == ["Severe heatwave warning"]
assert [w["title"] for w in marine] == ["Wind"]
assert warnings_from({VICTORIA: cap("VIC_PW005")})[0]  # home is near the border
assert warnings_from({}) == ([], [])
assert warnings_from({A: cap("NSW_PW005"), B: "<alert"}) == (None, None)
assert bom.BomClient()._days(FakeFtp({"/anon/gen/fwo/X.xml": None}), "X", "Y", NOW) == []


def fire_file(*days):
    periods = "".join(
        f"""<forecast-period index="0" start-time-utc="2026-12-{d}T13:00:00Z" end-time-utc="2026-12-{d + 1}T13:00:00Z">
<text type="fire_danger">{rating}</text></forecast-period>"""
        for d, rating in days
    )
    return {"/anon/gen/fwo/F.xml": f"<p><area aac='Y'>{periods}</area></p>"}


# The afternoon issue leaves out today, so today's rating must survive until midnight.
client = bom.BomClient()
client._days(FakeFtp(fire_file((19, "Extreme"), (20, "High"))), "F", "Y", NOW)
client._files.clear()
for hour, expected in ((12, ["Extreme", "Moderate"]), (14, ["Moderate"])):
    later = datetime(2026, 12, 20, hour, tzinfo=timezone.utc)
    days = client._days(FakeFtp(fire_file((20, "Moderate"))), "F", "Y", later)
    assert [d["fire_danger"] for d in days] == expected

station = """<station lat="{}" lon="{}" description="{}"><period time-utc="{}"><level>
<element type="{}">20.0</element></level></period></station>"""
observation = (
    "<p>"
    + station.format(-33.87, 151.21, "No temperature", "2026-12-19T13:50:00+00:00", "rainfall")
    + station.format(-33.87, 151.21, "Old", "2026-12-19T11:50:00+00:00", "air_temperature")
    + station.format(-33.86, 151.20, "Near", "2026-12-19T13:50:00+00:00", "air_temperature")
    + station.format(-35.31, 149.20, "Far", "2026-12-19T13:50:00+00:00", "air_temperature")
    + "</p>"
)
assert bom.parse_observation(observation, SYDNEY, NOW) == {
    "station": "Near",
    "air_temperature": "20.0",
}
assert bom.parse_observation("<p/>", SYDNEY, NOW) == {}


def feed(issued):
    return f"<p><amoc><issue-time-utc>2026-12-19T{issued}:00+00:00</issue-time-utc></amoc></p>"


assert not bom.is_stale(feed("13:05"), NOW)
assert bom.is_stale(feed("12:55"), NOW)
assert bom.is_stale("<p/>", NOW) and bom.is_stale(feed("broken"), NOW)


class FrozenFtp(FakeFtp):
    """Serves a whole feed that stopped updating, for fetch()."""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def login(self):
        pass

    def retrbinary(self, command, write):
        data = self.files[command.split()[1]]
        write(data if isinstance(data, bytes) else data.encode())


def fetched_warnings(issued, **files):
    folder = "/anon/gen/fwo/"
    served = {folder + name + ".xml": "<p/>" for name in ("IDN11060", "IDN10016", "IDZ00107", "IDN11013")}
    served |= {folder + "IDN60920.xml": feed(issued), bom.TOWNS: TOWN_FILE}
    served |= {f"{folder}{name}.cap.xml": xml for name, xml in files.items()}
    bom.FTP = lambda *args, **kwargs: FrozenFtp(served)
    bom.datetime = FixedDatetime
    try:
        result = bom.BomClient().fetch(SYDNEY)
    finally:
        bom.FTP, bom.datetime = FTP, datetime
    return result["warnings"], result["marine_warnings"]


class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


assert fetched_warnings("13:50") == ([], [])
assert fetched_warnings("12:50") == (None, None)  # frozen, so "no warnings" can't be trusted
land, marine = fetched_warnings("12:50", IDN1=cap("NSW_PW005"))
assert len(land) == 1 and marine is None  # a known warning stays on
assert [bom.to_number(v) for v in ("5%", "-1.5", None)] == [5, -1.5, None]

sites = [
    {"Site_Id": i, "SiteName": name, "Latitude": lat, "Longitude": lon}
    for i, name, lat, lon in [
        (1, "FAR", -32.93, 151.76),
        (2, "SECOND", -33.93, 151.24),
        (3, "CLOSEST", -33.87, 151.21),
        (4, "NO PLACE", None, None),
    ]
]
near = nsw_air.nearest_sites(sites, SYDNEY)
assert near == [(3, "CLOSEST"), (2, "SECOND")]

midnight = datetime(2026, 12, 19, 14, 30, tzinfo=timezone.utc)  # 12:30 am on the 20th, AEST
query = nsw_air.build_query(near, midnight)
assert (query["StartDate"], query["EndDate"]) == ("2026-12-19", "2026-12-21")


def row(site, code, hour, value=None, category=None):
    return {
        "Site_Id": site,
        "Parameter": {"ParameterCode": code},
        "Date": "2026-12-19",
        "Hour": hour,
        "Value": value,
        "AirQualityCategory": category,
    }


rows = [
    row(3, "PM2.5", 24, 7.5, "GOOD"),  # hour 24 ends at midnight, newest wins in any order
    row(3, "PM2.5", 23, 99.0, "POOR"),
    row(2, "PM2.5", 24, 50.0, "FAIR"),
    row(3, "AQC", 24, category="N/A"),
    row(3, "AQC", 20, category="POOR"),  # too old
    row(2, "AQC", 23, category="FAIR"),
]
assert nsw_air.latest_readings(rows, near, midnight) == {
    "PM2.5": (7.5, "CLOSEST"),
    "AQC": ("FAIR", "SECOND"),
}
assert nsw_air.latest_readings([], near, midnight) == {}

assert air_quality.rating({"PM2.5": 12.54}) == "Good"  # compared to one decimal place
assert air_quality.rating({"PM2.5": 12.6, "PM10": 20}) == "Fair"
assert air_quality.rating({"PM2.5": 3, "PM10": 601}) == "Extremely poor"  # dust storm

BRISBANE, HOBART, CIVIC = (-27.47, 153.03), (-42.88, 147.33), (-35.28, 149.13)


def measured(station, parameter, hour, value):
    return {
        "station_id": station,
        "parameter_id": parameter,
        "date_measured": f"2026-12-19T{hour}:00:00.000Z",
        "mvalue": value,
    }


RESPONSES = {
    "get_SiteDetails": sites,
    "get_Observations": rows,
    "/stations": [
        {"station_id": i, "station_name": i.upper(), "latitude": lat, "longitude": 153.03}
        for i, lat in (("near", -27.47), ("next", -27.6), ("far", -20.0))
    ],
    "/31/measurements": [
        measured("near", 31, "09", 99),  # too old
        measured("near", 31, "14", None),
        measured("near", 31, "13", -9999),  # broken monitor
        measured("next", 31, "13", 99),
        measured("next", 31, "14", 5),
    ],
    "/131/measurements": [measured("far", 131, "14", 1)],
    "/18/measurements": [measured("next", 18, "14", 150), measured("near", 18, "14", 1)],
    "94a5-zqnn.json": [
        {
            "name": "Civic",
            "gps": {"latitude": "-35.285", "longitude": "149.131"},
            "datetime": "2026-12-20T01:00:00.000",  # daylight saving, so 14:00 UTC
            "pm2_5_1_hr": "30",
        }
    ],
    # Created just after midnight, so the first station's reading is from the day before.
    "particle_data.txt": """# File production initiated at YYYYMMDD:20261220, HHMMSS: 002706 (AEST).
    HT, 235007,   1,   4, -42.855, 147.315,  11, Hobart
    GO, 999999, -99, -99,     -99,     -99, NaN, Glenorchy
    MT, 002006, -99,   5, -42.88,  147.33, 106, Old Beach
""",
    "air-quality-api.open-meteo.com/v1/air-quality": {"current": {"pm2_5": 4.2, "pm10": 5.0}},
}


async def request(method, url, **kwargs):
    return next(RESPONSES[end] for end in RESPONSES if url.endswith(end))


def monitors(state, home):
    return asyncio.run(air_quality.from_monitors(request, {}, state, home, midnight))


assert monitors("NSW", SYDNEY) == {
    "PM2.5": (7.5, "CLOSEST", "the NSW Government"),
    "AQC": ("Fair", "SECOND", "the NSW Government"),
}
assert monitors("QLD", BRISBANE) == {
    "PM2.5": (5, "NEXT", "the Queensland Government"),
    "AQC": ("Poor", "NEXT", "the Queensland Government"),
}
assert monitors("NSW", CIVIC)["AQC"] == ("Poor", "Civic", "the ACT Government")
assert monitors("TAS", HOBART)["PM2.5"] == (1, "Hobart", "EPA Tasmania")

# A monitor reading without an official rating must not be paired with the estimate's rating.
RESPONSES["get_Observations"] = [row(3, "PM2.5", 24, 80.0)]
assert monitors("NSW", SYDNEY)["AQC"] == ("Very poor", "CLOSEST", "the NSW Government")
RESPONSES["get_Observations"] = [row(3, "PM2.5", 24, 5.0), row(3, "PM10", 24, 700.0)]
assert monitors("NSW", SYDNEY) == {
    "PM2.5": (5.0, "CLOSEST", "the NSW Government"),
    "AQC": ("Extremely poor", "CLOSEST", "the NSW Government"),  # dust storm
}
# The closest dust monitor has no PM2.5, so the rating needs the second one's own dust.
RESPONSES["get_Observations"] = [
    row(3, "PM10", 24, 5.0), row(2, "PM2.5", 24, 5.0), row(2, "PM10", 24, 700.0)
]
assert monitors("NSW", SYDNEY)["AQC"] == ("Extremely poor", "SECOND", "the NSW Government")
RESPONSES["get_Observations"] = [row(3, "PM2.5", 24, 5.0), row(2, "PM10", 24, 700.0)]
assert monitors("NSW", SYDNEY)["AQC"][0] == "Good"  # another monitor's dust isn't mixed in

# A bad station list must not be kept, or the monitors stay off until a restart.
for bad in ({"error": "busy"}, []):
    kept_sites = {}
    try:
        asyncio.run(
            air_quality.station_list(lambda *args: asyncio.sleep(0, bad), kept_sites, "NSW", "")
        )
        raise AssertionError("a bad station list must be rejected")
    except ValueError:
        assert kept_sites == {}


def fetch(request, state, home):
    return asyncio.run(air_quality.fetch(request, {}, state, home, midnight))


async def monitors_down(method, url, **kwargs):
    if "open-meteo" not in url:
        raise OSError("down")
    return await request(method, url)


async def model_down(method, url, **kwargs):
    if "open-meteo" in url:
        raise OSError("down")
    return await request(method, url)


logging.disable()
assert fetch(monitors_down, "QLD", BRISBANE)["PM2.5"][1] == "Modelled estimate"
assert fetch(model_down, "QLD", BRISBANE) == monitors("QLD", BRISBANE)
try:
    fetch(model_down, "VIC", MELBOURNE)
    raise AssertionError("a failure with nothing to show must be reported")
except OSError:
    pass
logging.disable(logging.NOTSET)

assert monitors("QLD", MELBOURNE) == monitors("VIC", MELBOURNE) == {}
assert asyncio.run(air_quality.from_model(request, MELBOURNE)) == {
    "PM2.5": (4.2, "Modelled estimate", "Open-Meteo and CAMS"),
    "AQC": ("Good", "Modelled estimate", "Open-Meteo and CAMS"),
}

assert next(radar.covering_radars(SYDNEY)) == ("IDR713", "Sydney (Terrey Hills)", 128)
assert next(radar.covering_radars((-36.75, 144.28)))[::2] == ("IDR022", 256)  # Bendigo
assert not list(radar.covering_radars((52.37, 4.89)))

frames = [f"/anon/gen/radar/IDR713.T.{t}.png" for t in ("202612191359", "202612191259", "202612191304")]
assert radar.recent_frames(frames, NOW) == [frames[2], frames[0]]  # oldest first, none over an hour


def png(size, colour):
    out = BytesIO()
    Image.new("RGBA", size, colour).save(out, "PNG")
    return out.getvalue()


clear, land = png((4, 4), (0, 0, 0, 0)), png((4, 4), "green")
loop = Image.open(
    BytesIO(radar.build_loop(png((4, 6), "blue"), [land], [clear, png((4, 4), "red")], [clear]))
)
assert (loop.size, loop.n_frames) == ((4, 6), 2)
assert loop.convert("RGB").getpixel((0, 0)) == (0, 128, 0)  # no rain, so the map shows
loop.seek(1)
assert loop.convert("RGB").getpixel((0, 0)) == (255, 0, 0)  # rain covers the map
assert loop.convert("RGB").getpixel((0, 5)) == (0, 0, 255)  # legend below the map
print("ok")
