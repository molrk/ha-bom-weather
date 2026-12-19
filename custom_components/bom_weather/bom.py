"""Read forecasts and observations from the Bureau of Meteorology's public FTP feed."""

from datetime import datetime, timedelta, timezone
from ftplib import FTP
from math import asin, cos, radians, sin, sqrt
import struct
import xml.etree.ElementTree as ET

HOST = "ftp.bom.gov.au"
TOWNS = "/anon/home/adfd/spatial/IDM00013.dbf"
FORECASTS = {
    "NSW": "IDN11060",  # includes the ACT
    "NT": "IDD10207",
    "QLD": "IDQ11295",
    "SA": "IDS10044",
    "TAS": "IDT16710",
    "VIC": "IDV10753",
    "WA": "IDW14199",
}
MAX_KM = 1000
MAX_AGE = timedelta(hours=2)  # some stations report only once or twice a day


class NotInAustralia(Exception):
    """No forecast town is anywhere near the home location."""


def to_number(value):
    """Convert a feed value such as "20.5" or "5%"; None stays None."""
    return None if value is None else float(value.rstrip("%"))


def distance_km(a, b):
    """Great-circle distance between two (latitude, longitude) pairs."""
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 12742 * asin(sqrt(h))


def parse_towns(dbf):
    """Return {area code: (name, (latitude, longitude))} for towns with a forecast."""
    count, header_size, row_size = struct.unpack("<IHH", dbf[4:12])
    fields = []
    for pos in range(32, header_size - 1, 32):
        if dbf[pos] == 0x0D:
            break
        fields.append((dbf[pos : pos + 11].split(b"\0")[0].decode(), dbf[pos + 16]))
    towns = {}
    for i in range(count):
        pos = header_size + i * row_size + 1  # the first byte is a deletion flag
        row = {}
        for name, size in fields:
            row[name] = dbf[pos : pos + size].decode("latin-1").strip()
            pos += size
        if row["PRECIS_FLG"] == "1":
            towns[row["AAC"]] = (row["PT_NAME"], (float(row["LAT"]), float(row["LON"])))
    return towns


def nearest_town(towns, home):
    """Return the area code of the forecast town closest to home."""
    code = min(towns, key=lambda c: distance_km(home, towns[c][1]))
    if distance_km(home, towns[code][1]) > MAX_KM:
        raise NotInAustralia
    return code


def parse_forecast(xml, code, now):
    """Return one dict per unfinished forecast day, with the feed's own element names as keys."""
    return [
        {"start": period.get("start-time-utc"), **{e.get("type"): e.text for e in period}}
        for period in ET.fromstring(xml).iterfind(f".//area[@aac='{code}']/forecast-period")
        # BOM keeps yesterday in the feed until its early morning issue.
        if datetime.fromisoformat(period.get("end-time-utc")) > now
    ]


def parse_observation(xml, home, now):
    """Return readings from the closest station with a recent temperature."""
    # shortcut: only searches the town's own state, search neighbours if border homes need it
    stations = []
    for station in ET.fromstring(xml).iterfind(".//station"):
        if now - datetime.fromisoformat(station.find("period").get("time-utc")) > MAX_AGE:
            continue
        readings = {e.get("type"): e.text for e in station.iterfind("period/level/element")}
        if readings.get("air_temperature"):
            where = (float(station.get("lat")), float(station.get("lon")))
            stations.append((distance_km(home, where), station.get("description"), readings))
    if not stations:
        return {}
    _, name, readings = min(stations, key=lambda s: s[0])
    return {"station": name, **readings}


class BomClient:
    """Blocking client that only downloads files that changed since the last call."""

    def __init__(self):
        self._files = {}

    def _get(self, ftp, path):
        modified = ftp.voidcmd(f"MDTM {path}")
        if self._files.get(path, (None,))[0] != modified:
            chunks = []
            ftp.retrbinary(f"RETR {path}", chunks.append)
            self._files[path] = (modified, b"".join(chunks))
        return self._files[path][1]

    def fetch(self, home):
        """Return the town, forecast and observation closest to home."""
        with FTP(HOST, timeout=30) as ftp:
            ftp.login()
            towns = parse_towns(self._get(ftp, TOWNS))
            code = nearest_town(towns, home)
            product = FORECASTS[code.split("_")[0]]
            forecast = self._get(ftp, f"/anon/gen/fwo/{product}.xml")
            observation = self._get(ftp, f"/anon/gen/fwo/{product[:3]}60920.xml")
        now = datetime.now(timezone.utc)
        return {
            "state": code.split("_")[0],
            "town": towns[code][0],
            "forecast": parse_forecast(forecast, code, now),
            "observation": parse_observation(observation, home, now),
        }
