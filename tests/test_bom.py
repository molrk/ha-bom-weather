"""Parser checks. Run with: python3 tests/test_bom.py"""

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
import struct
import sys
from types import ModuleType

from PIL import Image

# Load the folder as a bare package, so its __init__.py doesn't need Home Assistant.
package = ModuleType("bom_weather")
package.__path__ = [str(Path(__file__).parent.parent / "custom_components/bom_weather")]
sys.modules["bom_weather"] = package
from bom_weather import bom, nsw_air, radar

NOW = datetime(2026, 12, 19, 14, 0, tzinfo=timezone.utc)  # 1 am in Sydney
SYDNEY, MELBOURNE = (-33.87, 151.21), (-37.81, 144.96)


def make_dbf(rows):
    fields = [("AAC", 12), ("PT_NAME", 20), ("LON", 19), ("LAT", 19), ("PRECIS_FLG", 10)]
    out = b"".join(
        n.encode().ljust(11, b"\0") + b"C" + bytes(4) + bytes([s]) + bytes(15) for n, s in fields
    )
    head = struct.pack("<4xIHH20x", len(rows), 33 + len(out), 1 + sum(s for _, s in fields))
    body = b"".join(
        b" " + b"".join(str(v).encode().ljust(s) for v, (_, s) in zip(r, fields)) for r in rows
    )
    return head + out + b"\r" + body


towns = bom.parse_towns(
    make_dbf(
        [
            ("NSW_PT131", "Sydney", 151.2, -33.86, 1),
            ("VIC_PT042", "Melbourne", 144.97, -37.8, 1),
            ("NSW_PT999", "No forecast", 151.21, -33.87, 0),
        ]
    )
)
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
<forecast-period start-time-utc="2026-12-19T05:00:00Z" end-time-utc="2026-12-19T13:00:00Z"/>
<forecast-period start-time-utc="2026-12-19T13:00:00Z" end-time-utc="2026-12-20T13:00:00Z"><element type="forecast_icon_code">3</element>
<text type="probability_of_precipitation">20%</text></forecast-period></area></p>"""
assert bom.parse_forecast(forecast, "NSW_PT131", NOW) == [
    {
        "start": "2026-12-19T13:00:00Z",
        "forecast_icon_code": "3",
        "probability_of_precipitation": "20%",
    }
]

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
