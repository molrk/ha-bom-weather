"""Read forecasts and observations from the Bureau of Meteorology's public FTP feed."""

from datetime import datetime, timedelta, timezone
from ftplib import FTP, all_errors, error_perm
from math import asin, cos, radians, sin, sqrt
import re
import struct
import xml.etree.ElementTree as ET

from .coasts import coast_of

HOST = "ftp.bom.gov.au"
TOWNS = "/anon/home/adfd/spatial/IDM00013.dbf"
PRODUCTS = "/anon/gen/fwo"
FORECASTS = {
    "NSW": "IDN11060",  # includes the ACT
    "NT": "IDD10207",
    "QLD": "IDQ11295",
    "SA": "IDS10044",
    "TAS": "IDT16710",
    "VIC": "IDV10753",
    "WA": "IDW14199",
}
FIRE = {
    "NSW": "IDN10016",
    "NT": "IDD10731",
    "QLD": "IDQ13016",
    "SA": "IDS10070",
    "TAS": "IDT13151",
    "VIC": "IDV18555",
    "WA": "IDW15100",
}
UV = {
    "NSW": "IDZ00107",
    "NT": "IDZ00108",
    "QLD": "IDZ00109",
    "SA": "IDZ00110",
    "TAS": "IDZ00111",
    "VIC": "IDZ00112",
    "WA": "IDZ00113",
}
CAP = "{urn:oasis:names:tc:emergency:cap:1.2}"  # the standard format for public warnings
# What a failed download or a broken file raises.
FEED_ERRORS = (
    *all_errors,
    ET.ParseError,
    struct.error,
    AttributeError,
    LookupError,
    TypeError,
    ValueError,
)
MAX_KM = 1000
MAX_AGE = timedelta(hours=2)  # some stations report only once or twice a day
MAX_FEED_AGE = timedelta(hours=1)  # observations are reissued about every 10 minutes
WARNING_KM = 25  # the closest town can be just over a district border, so look at the others too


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


def parse_dbf(dbf):
    """Return one {field: text} dict per row."""
    count, header_size, row_size = struct.unpack("<IHH", dbf[4:12])
    fields = []
    for pos in range(32, header_size - 1, 32):
        if dbf[pos] == 0x0D:
            break
        fields.append((dbf[pos : pos + 11].split(b"\0")[0].decode(), dbf[pos + 16]))
    rows = []
    for i in range(count):
        pos = header_size + i * row_size + 1  # the first byte is a deletion flag
        row = {}
        for name, size in fields:
            row[name] = dbf[pos : pos + size].decode("latin-1").strip()
            pos += size
        rows.append(row)
    return rows


def parse_towns(rows):
    """Return {area code: (name, (latitude, longitude))} for towns with a forecast."""
    return {
        row["AAC"]: (row["PT_NAME"], (float(row["LAT"]), float(row["LON"])))
        for row in rows
        if row["PRECIS_FLG"] == "1"
    }


def districts_near(rows, town, home):
    """Return (fire district, codes of every weather district that warnings may use) for home."""
    fire = next(row["AAC_FW"] for row in rows if row["AAC"] == town)
    codes = set()
    for row in rows:
        near = distance_km(home, (float(row["LAT"]), float(row["LON"]))) <= WARNING_KM
        if near or row["AAC"] == town:
            for field in ("AAC_PW", "AAC_FW", "AAC_ME"):  # weather, fire and metropolitan
                codes.update(row[field].split())
    return fire, codes | {f"{code.split('_')[0]}_FA001" for code in codes}  # whole states


def nearest_town(towns, home):
    """Return the area code of the forecast town closest to home."""
    code = min(towns, key=lambda c: distance_km(home, towns[c][1]))
    if distance_km(home, towns[code][1]) > MAX_KM:
        raise NotInAustralia
    return code


def parse_forecast(xml, code, now):
    """Return one dict per unfinished forecast day, with the feed's own element names as keys."""
    days = [
        {
            "start": period.get("start-time-utc"),
            "end": period.get("end-time-utc"),
            **{e.get("type"): e.text for e in period},
        }
        for period in ET.fromstring(xml).iterfind(f".//area[@aac='{code}']/forecast-period")
        # BOM keeps yesterday in the feed until its early morning issue.
        if datetime.fromisoformat(period.get("end-time-utc")) > now
        and period.get("index")  # without one, it is a summary of several days
    ]
    for day in days:
        # BOM leaves the amount out when rain is unlikely.
        if to_number(day.get("probability_of_precipitation", "100%")) < 30:
            day.setdefault("precipitation_range", "0 mm")
    return days


def is_today(day, now):
    """Return whether a forecast day has started. Unfinished ones are all that get parsed."""
    return datetime.fromisoformat(day["start"]) <= now


def zone_of(xml, code):
    """Return the town's current time zone, which Home Assistant's setting may not match."""
    period = ET.fromstring(xml).find(f".//area[@aac='{code}']/forecast-period[@start-time-local]")
    return None if period is None else datetime.fromisoformat(period.get("start-time-local")).tzinfo


def date_of(day, zone):
    """Return a forecast day's local date."""
    start, end = (datetime.fromisoformat(day[key]) for key in ("start", "end"))
    # UV days don't run from midnight to midnight, so go by the middle of the day.
    return (start + (end - start) / 2).astimezone(zone).date()


def day_on(days, now):
    """Return the forecast day for the local date of `now`, or {} if BOM left it out."""
    return next((day for day in days if date_of(day, now.tzinfo) == now.date()), {})


def keep_today(kept, value, town, now):
    """Return what to remember: BOM's value, or the last one it gave today for this town."""
    today = {"date": now.date().isoformat(), "town": town}
    if value is not None:
        return {**today, "value": value}
    # Version 1.2.1 saved no town.
    return kept if today.items() <= {"town": town, **kept}.items() else {}


def parse_uv(days):
    """Split BOM's sun protection sentence into values."""
    result = []
    for day in days:
        text = day.get("uv_alert") or ""
        index = re.search(r"reach (\d+)", text)
        times = re.search(r"from\s+(\S+ [ap]m) to\s+(\S+ [ap]m)", text)
        result.append(
            {
                "start": day["start"],
                "end": day["end"],
                "uv_index": index and index[1],
                "sun_protection": f"{times[1]} to {times[2]}"
                if times
                # Australia recommends sun protection from a UV index of 3.
                else ("Not needed" if index and int(index[1]) < 3 else None),
            }
        )
    return result


def parse_warnings(xml, state, codes, now):
    """Return the current warnings in a CAP file for any of these area codes."""
    alert = ET.fromstring(xml)
    if alert.findtext(f"{CAP}status") != "Actual" or alert.findtext(f"{CAP}msgType") == "Cancel":
        return []
    warnings = []
    for info in alert.iterfind(f"{CAP}info"):
        title = info.findtext(f"{CAP}headline", "").strip()
        expires = info.findtext(f"{CAP}expires")
        areas = {(e.text or "").strip() for e in info.iterfind(f".//{CAP}geocode/{CAP}value")}
        # Without districts, such as only "AU-NSW", it is for the whole state.
        districts = {a for a in areas if "_" in a} or {f"{state}_FA001"}
        if (
            districts & codes
            and datetime.fromisoformat(expires) > now
            and info.findtext(f"{CAP}responseType") != "AllClear"
            and not title.startswith("Cancellation")
        ):
            warnings.append(
                {
                    "title": title,
                    "event": info.findtext(f"{CAP}event"),
                    "severity": info.findtext(f"{CAP}severity"),
                    "starts": info.findtext(f"{CAP}effective"),
                    "expires": expires,
                }
            )
    return warnings


def is_stale(observations, now):
    """Return whether BOM's feed has stopped updating, going by its most frequent file."""
    issued = ET.fromstring(observations).findtext("amoc/issue-time-utc")
    try:
        return now - datetime.fromisoformat(issued) > MAX_FEED_AGE
    except (TypeError, ValueError):  # no usable time, so don't trust it
        return True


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
        self._last_days = {}

    def _get(self, ftp, path):
        modified = ftp.voidcmd(f"MDTM {path}")
        if self._files.get(path, (None,))[0] != modified:
            chunks = []
            ftp.retrbinary(f"RETR {path}", chunks.append)
            self._files[path] = (modified, b"".join(chunks))
        return self._files[path][1]

    def _days(self, ftp, product, area, now):
        """Return an extra product's forecast days, or none if BOM has withdrawn it."""
        try:
            days = parse_forecast(self._get(ftp, f"{PRODUCTS}/{product}.xml"), area, now)
        except (error_perm, ET.ParseError):
            return []
        # Afternoon issues can start at midnight, so keep today from the issue before.
        if days and not is_today(days[0], now):
            last = self._last_days.get((product, area), [])
            days = [
                day
                for day in last
                if is_today(day, now) and datetime.fromisoformat(day["end"]) > now
            ] + days
        self._last_days[product, area] = days
        return days

    def _warnings(self, ftp, now, districts, zone):
        """Return current (land, marine) warnings, or None for both if one can't be read."""
        found = [], []
        # Homes near a border need the neighbouring state's warnings too.
        states = sorted({code.split("_")[0] for code in districts})
        paths = [
            (state, path)
            for state in states
            for path in ftp.nlst(f"{PRODUCTS}/{FORECASTS[state][:3]}*.cap.xml")
        ]
        for state, path in paths:
            try:
                xml = self._get(ftp, path)
                for warnings, codes in zip(found, (districts, {zone}), strict=True):
                    warnings += parse_warnings(xml, state, codes, now)
            except error_perm:  # it ended since the listing
                continue
            except (ET.ParseError, TypeError, ValueError):
                return None, None  # "unknown" is safer than "no warnings"
        return found

    def fetch(self, home):
        """Return everything BOM has for the town, districts and coast closest to home."""
        now = datetime.now(timezone.utc)
        with FTP(HOST, timeout=30) as ftp:
            ftp.login()
            rows = parse_dbf(self._get(ftp, TOWNS))
            towns = parse_towns(rows)
            code = nearest_town(towns, home)
            state = code.split("_")[0]
            product = FORECASTS[state]
            forecast = self._get(ftp, f"{PRODUCTS}/{product}.xml")
            observation = self._get(ftp, f"{PRODUCTS}/{product[:3]}60920.xml")
            fire_district, districts = districts_near(rows, code, home)
            zone, coast_product = coast_of(code)
            fire = self._days(ftp, FIRE[state], fire_district, now)
            # A few towns have no UV forecast, so fall back to their neighbours.
            closest = sorted(towns, key=lambda c: distance_km(home, towns[c][1]))[:5]
            uv = next(filter(None, (self._days(ftp, UV[state], c, now) for c in closest)), [])
            coast = self._days(ftp, coast_product, zone, now) if zone else []
            warnings, marine_warnings = self._warnings(ftp, now, districts, zone)
            if is_stale(observation, now):
                # A new warning could be missing. Ones already found still count until they expire.
                warnings, marine_warnings = warnings or None, marine_warnings or None
        return {
            "state": state,
            "town": towns[code][0],
            "town_code": code,
            "zone": zone_of(forecast, code),
            "forecast": parse_forecast(forecast, code, now),
            "observation": parse_observation(observation, home, now),
            "fire": fire,
            "uv": parse_uv(uv),
            "is_coastal": zone is not None,
            "coast": coast,
            "warnings": warnings,
            "marine_warnings": marine_warnings,
        }
