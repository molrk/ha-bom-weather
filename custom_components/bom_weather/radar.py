"""Build an animated rain radar loop from BOM's public FTP feed."""

from datetime import datetime, timedelta, timezone
from ftplib import FTP
from io import BytesIO

from PIL import Image

from .bom import HOST, BomClient, distance_km

FRAMES = "/anon/gen/radar"
LAYERS = "/anon/gen/radar_transparencies"
LOOP = timedelta(hours=1)
# (furthest home in km, last digit of the product id, range in km), with room around the home
RANGES = [(100, "3", 128), (200, "2", 256), (500, "1", 512)]
# The feed has no radar positions. Each number was checked against the name BOM prints on its image.
RADARS = {
    "02": ("Melbourne (Laverton)", (-37.86, 144.76)),
    "03": ("Wollongong (Appin)", (-34.26, 150.87)),
    "04": ("Newcastle (Lemon Tree Passage)", (-32.73, 152.03)),
    "06": ("Geraldton", (-28.8, 114.7)),
    "07": ("Wyndham", (-15.45, 128.12)),
    "08": ("Gympie (Mt Kanigan)", (-25.96, 152.58)),
    "14": ("Mt Gambier", (-37.75, 140.77)),
    "16": ("Port Hedland", (-20.37, 118.63)),
    "17": ("Broome", (-17.95, 122.23)),
    "19": ("Cairns (Saddle Mountain)", (-16.82, 145.68)),
    "22": ("Mackay (Mt Bassett)", (-21.12, 149.22)),
    "23": ("Gladstone", (-23.86, 151.26)),
    "24": ("Bowen (Abbot Point)", (-19.88, 148.08)),
    "25": ("Alice Springs", (-23.82, 133.9)),
    "26": ("Perth Airport", (-31.93, 115.98)),
    "27": ("Woomera", (-31.16, 136.8)),
    "28": ("Grafton", (-29.62, 152.97)),
    "29": ("Learmonth", (-22.1, 114)),
    "31": ("Albany", (-34.94, 117.8)),
    "32": ("Esperance", (-33.83, 121.89)),
    "33": ("Ceduna", (-32.13, 133.7)),
    "36": ("Mornington Island", (-16.67, 139.17)),
    "37": ("Hobart Airport", (-42.83, 147.51)),
    "38": ("Newdegate", (-33.1, 119.01)),
    "39": ("Halls Creek", (-18.23, 127.66)),
    "40": ("Canberra (Captain's Flat)", (-35.66, 149.51)),
    "41": ("Willis Island", (-16.29, 149.97)),
    "42": ("Katherine (Tindal)", (-14.51, 132.45)),
    "44": ("Giles", (-25.03, 128.3)),
    "46": ("Adelaide (Sellicks Hill)", (-35.33, 138.5)),
    "48": ("Kalgoorlie-Boulder", (-30.79, 121.45)),
    "49": ("Yarrawonga", (-36.03, 146.03)),
    "50": ("Marburg", (-27.61, 152.54)),
    "52": ("West Takone", (-41.18, 145.58)),
    "53": ("Moree", (-29.5, 149.85)),
    "55": ("Wagga Wagga", (-35.17, 147.47)),
    "56": ("Longreach", (-23.43, 144.29)),
    "58": ("South Doodlakine", (-31.78, 117.95)),
    "62": ("Norfolk Island", (-29.03, 167.93)),
    "63": ("Darwin (Berrimah)", (-12.46, 130.93)),
    "64": ("Adelaide (Buckland Park)", (-34.62, 138.47)),
    "66": ("Brisbane (Mt Stapylton)", (-27.72, 153.24)),
    "67": ("Warrego", (-26.44, 147.35)),
    "68": ("Bairnsdale", (-37.89, 147.56)),
    "69": ("Namoi (Blackjack Mountain)", (-31.02, 150.19)),
    "70": ("Perth (Serpentine)", (-32.39, 115.87)),
    "71": ("Sydney (Terrey Hills)", (-33.7, 151.21)),
    "72": ("Emerald", (-23.55, 148.24)),
    "74": ("Greenvale", (-18.99, 144.99)),
    "75": ("Mount Isa", (-20.71, 139.56)),
    "76": ("Hobart (Mt Koonya)", (-43.11, 147.81)),
    "77": ("Warruwi", (-11.65, 133.38)),
    "78": ("Weipa", (-12.67, 141.92)),
    "79": ("Watheroo", (-30.36, 116.29)),
    "93": ("Brewarrina", (-29.96, 146.81)),
    "94": ("Hillston", (-33.55, 145.52)),
    "95": ("Rainbow", (-35.99, 142.01)),
    "96": ("Yeoval", (-32.74, 148.7)),
    "97": ("Mildura", (-34.28, 141.59)),
    "98": ("Taroom", (-25.7, 149.9)),
    "106": ("Townsville (Hervey Range)", (-19.41, 146.77)),
    "107": ("Richmond", (-20.75, 143.14)),
    "108": ("Toowoomba", (-27.27, 151.99)),
    "111": ("Karratha", (-20.99, 116.87)),
    "112": ("Gove", (-12.27, 136.82)),
    "114": ("Carnarvon", (-24.88, 113.67)),
}


class NoRadar(Exception):
    """No radar that covers the home location has recent images."""


def covering_radars(home):
    """Yield (product id, name, range in km) of radars that cover home, closest first."""
    by_distance = sorted(
        (distance_km(home, where), number, name) for number, (name, where) in RADARS.items()
    )
    for km, number, name in by_distance:
        for furthest, digit, range_km in RANGES:
            if km <= furthest:
                yield f"IDR{number}{digit}", name, range_km
                break


def frame_time(path):
    """Return when a frame such as IDR713.T.202612190754.png was taken."""
    return datetime.strptime(path.split(".")[-2], "%Y%m%d%H%M").replace(tzinfo=timezone.utc)


def recent_frames(paths, now):
    """Return the frames from the last hour, oldest first."""
    return sorted((p for p in paths if now - frame_time(p) <= LOOP), key=frame_time)


def build_loop(legend, below, frames, above):
    """Stack the map layers around each frame and return an animated GIF."""

    def load(data):
        return Image.open(BytesIO(data)).convert("RGBA")

    below, above = [load(b) for b in below], [load(a) for a in above]
    base = Image.new("RGBA", load(legend).size, "white")
    base.alpha_composite(load(legend))
    images = []
    for frame in frames:
        image = base.copy()
        for layer in (*below, load(frame), *above):
            image.alpha_composite(layer)
        images.append(image.convert("RGB"))
    out = BytesIO()
    images[0].save(
        out,
        "GIF",
        save_all=True,
        append_images=images[1:],
        duration=[300] * (len(images) - 1) + [1500],
        loop=0,
    )
    return out.getvalue()


class RadarClient(BomClient):
    """Blocking client that keeps the current loop's files between calls."""

    def fetch(self, home):
        """Return the loop from the closest working radar."""
        now = datetime.now(timezone.utc)
        with FTP(HOST, timeout=30) as ftp:
            ftp.login()
            for product, name, range_km in covering_radars(home):
                paths = recent_frames(ftp.nlst(f"{FRAMES}/{product}.T.*.png"), now)
                if paths:
                    break
            else:
                raise NoRadar
            legend = self._get(ftp, f"{LAYERS}/IDR.legend.0.png")
            below = [
                self._get(ftp, f"{LAYERS}/{product}.{layer}.png")
                for layer in ("background", "topography")
            ]
            above = [
                self._get(ftp, f"{LAYERS}/{product}.{layer}.png") for layer in ("locations", "range")
            ]
            frames = [self._get(ftp, path) for path in paths]
        self._files = {
            path: file
            for path, file in self._files.items()
            if path.startswith(LAYERS) or path in paths
        }
        return {
            "radar": name,
            "range_km": range_km,
            "time": frame_time(paths[-1]),
            "gif": build_loop(legend, below, frames, above),
        }
