"""Parser checks. Run with: python3 tests/test_bom.py"""

from datetime import datetime, timezone
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).parent.parent / "custom_components/bom_weather"))
import bom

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
print("ok")
